"""One pod for one task: run commands in it, move files, and always give it back."""

import io
import posixpath
import re
import subprocess
import threading
import time
from collections.abc import Callable, Iterator
from concurrent.futures import ThreadPoolExecutor, wait
from contextlib import contextmanager
from dataclasses import dataclass

from k8s_agent_sandbox import SandboxClient
from k8s_agent_sandbox.connector import ConnectionStrategy
from k8s_agent_sandbox.exceptions import SandboxResponseTooLargeError
from k8s_agent_sandbox.models import SandboxdRouterTunnelConnectionConfig
from kubernetes import client, config

from agentyard.kube import KUBECONFIG, NAMESPACE, KubeError, tool

WORKSPACE = "/workspace"
KEEP = 6000  # bytes of output kept at each end
LOOK_EVERY = 2  # seconds between two looks at the pod while it works
LIFETIME = 120  # minutes until the cluster deletes a pod by itself, in case the program that took it was killed
DYING = 10  # seconds a pod may be out of reach before the cluster says that it is dead

# The output goes to a file: it can be longer than a reply may be, both ends are wanted, and it survives a timeout.
# One file may have 100 MB (the unit is 512 bytes), so a program that never stops printing ends with an error and does not fill the pod's disk.
_RUN = """cd /workspace && ulimit -S -f 204800
bash -c "$AGENTYARD_COMMAND" >/tmp/.output 2>&1 </dev/null
code=$?
"""
_SHOW = f"""size=$(stat -c %s /tmp/.output); echo "$size"
if [ "$size" -le {2 * KEEP} ]; then cat /tmp/.output; else head -c {KEEP} /tmp/.output; tail -c {KEEP} /tmp/.output >&2; fi
"""


class SandboxError(Exception):
    """The sandbox could not be used, and the agent is not to blame."""


class SandboxDied(SandboxError):
    """The pod was killed because of what ran in it, for example for using too much memory."""


@dataclass(frozen=True)
class Output:
    text: str
    exit_code: int
    timed_out: bool
    seconds: float
    removed: int = 0


class Sandbox:
    def __init__(self, box, claim_seconds: float, cause_of_death: Callable[[], str | None], pod: str = ""):
        self._box, self.claim_seconds, self._cause_of_death, self.pod = box, claim_seconds, cause_of_death, pod
        self.is_alive = True

    def run(self, command: str, timeout: float = 60) -> Output:
        """A command that fails or takes too long is a normal answer. Only a sandbox that is gone is an error."""
        started = time.monotonic()
        done = self._try(self._box.commands.run, _RUN + _SHOW + "exit $code", command_timeout=timeout, env={"AGENTYARD_COMMAND": command})
        shown = self._try(self._box.commands.run, _SHOW, command_timeout=30) if done.timed_out else done
        size, _, text = shown.stdout.partition("\n")
        removed = max(0, int(size or 0) - 2 * KEEP)
        if removed:
            text = f"{text}\n[... {removed} bytes removed ...]\n{shown.stderr}"
        return Output(text, done.exit_code, done.timed_out, time.monotonic() - started, removed)

    def read(self, path: str, limit: int = 1_000_000) -> bytes:
        content = io.BytesIO()
        self._try(self._box.files.read_to, inside(path), content, max_bytes=limit)
        return content.getvalue()

    def write(self, path: str, content: bytes | str) -> None:
        self._try(self._box.files.write, inside(path), content)

    def list(self, path: str = WORKSPACE) -> list:
        return self._try(self._box.files.list, inside(path))

    def unpack(self, folder: str, archive: bytes) -> None:
        self._try(self._box.files.extract, inside(folder), archive)

    def pack(self, limit: int = 20_000_000) -> bytes:
        """The whole workspace as an archive. ValueError if it is larger than `limit`."""
        packed = self.run("tar czf /tmp/.workspace.tgz -C /workspace . && mv /tmp/.workspace.tgz /workspace/.workspace.tgz", timeout=120)
        if packed.exit_code:
            raise ValueError(f"the workspace could not be packed: {packed.text[-200:]}")
        return self.read(".workspace.tgz", limit)

    def _try(self, action, *args, **options):
        try:
            return self._watched(action, *args, **options)
        except SandboxResponseTooLargeError as e:
            raise ValueError(str(e)) from e
        except (RuntimeError, OSError) as e:  # what the SDK raises, its own errors included
            if 400 <= (getattr(e, "status_code", None) or 0) < 500:
                raise ValueError(_reason(e)) from e  # a wrong path, for example: the caller's mistake
            deadline = time.monotonic() + DYING
            while not (cause := self._cause_of_death()) and time.monotonic() < deadline:
                time.sleep(0.5)
            if cause:
                self.is_alive = False
                raise SandboxDied(cause) from e
            raise SandboxError(str(e)) from e

    def _watched(self, action, *args, **options):
        """A pod that is killed does not hang up, so waiting for its answer would take until the time limit."""
        helper = ThreadPoolExecutor(1)
        answer = helper.submit(action, *args, **options)
        helper.shutdown(wait=False)
        while not wait([answer], timeout=LOOK_EVERY).done:
            if self._cause_of_death():
                raise RuntimeError("the pod stopped")
        return answer.result()


def _reason(e) -> str:
    try:
        return e.response.json()["message"]
    except (AttributeError, ValueError, KeyError, TypeError):
        return str(e)


def inside(path: str) -> str:
    """The path as seen from the workspace. The pod checks again, and also follows links."""
    full = posixpath.normpath(posixpath.join(WORKSPACE, path))
    if full != WORKSPACE and not full.startswith(WORKSPACE + "/"):
        raise ValueError(f"{path} is outside {WORKSPACE}")
    return full.removeprefix(WORKSPACE).lstrip("/") or "/"


class Tunnel(ConnectionStrategy):
    """One connection to the router for all sandboxes. The SDK would start a kubectl for each, and find an old one on Windows."""

    def __init__(self):
        self._process = None
        self._lock = threading.Lock()
        self.grpc_target = None

    def __enter__(self):
        self.connect()
        return self

    def __exit__(self, *_):
        if self._process:
            self._process.kill()
            self._process.wait()

    def connect(self) -> str:
        with self._lock:
            if self._process is None or self._process.poll() is not None:
                self._open()
        return f"http://{self.grpc_target}"

    def _open(self) -> None:
        command = [tool("kubectl"), "--kubeconfig", str(KUBECONFIG), "port-forward", "-n", "agent-sandbox-system"]
        command += ["service/sandbox-router-svc", ":8080", "--address", "127.0.0.1"]
        self._process = subprocess.Popen(command, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        said = []
        for line in self._process.stdout:
            said.append(line)
            if port := re.search(r"127\.0\.0\.1:(\d+) ->", line):
                self.grpc_target = f"127.0.0.1:{port[1]}"
                # it prints a line per connection, and would stop when nobody reads them
                threading.Thread(target=lambda: [None for _ in self._process.stdout], daemon=True).start()
                return
        raise SandboxError(f"no connection to the sandbox router: {''.join(said).strip()}")

    def close(self) -> None:
        """Called when one sandbox is given back. The others still need the tunnel."""

    def verify_connection(self) -> None:
        self.connect()

    def should_inject_router_headers(self) -> bool:
        return True


@contextmanager
def claim(tunnel: Tunnel, pool: str = "warm", minutes: float = LIFETIME) -> Iterator[Sandbox]:
    """Take a pod and delete it afterwards."""
    api = _api()
    sdk = _client(api)  # one for each claim: the SDK does not promise to be safe between threads
    started = time.monotonic()
    try:
        box = sdk.create_sandbox(warmpool=pool, namespace=NAMESPACE, shutdown_after_seconds=int(minutes * 60))
    except (RuntimeError, OSError, client.ApiException) as e:
        raise SandboxError(f"no sandbox from pool {pool}: {e}") from e
    try:
        box.connector.strategy = tunnel
        try:
            box.health()  # the router may hear of the claim a moment later than we do; this request is repeated until it does
        except (RuntimeError, OSError) as e:
            raise SandboxError(f"the sandbox cannot be reached: {e}") from e
        seconds, pod = time.monotonic() - started, box.get_pod_name()
        yield Sandbox(box, seconds, lambda: cause_of_death(api, pod), pod)
    finally:
        box.terminate()


def _api() -> client.ApiClient:
    settings = client.Configuration()
    try:
        config.load_kube_config(config_file=str(KUBECONFIG), client_configuration=settings)
    except config.ConfigException:
        raise KubeError("there is no cluster; create it with: uv run deploy/cluster.py up") from None
    return client.ApiClient(settings)


def _client(api: client.ApiClient) -> SandboxClient:
    return SandboxClient(SandboxdRouterTunnelConnectionConfig(), api_client=api)


def cause_of_death(api: client.ApiClient, pod: str) -> str | None:
    """Why the pod stopped, or None if it is still running."""
    try:
        status = client.CoreV1Api(api).read_namespaced_pod(pod, NAMESPACE).status
    except client.ApiException as e:
        return "the pod is gone" if e.status == 404 else None
    if status.phase == "Failed" and status.reason:
        return status.reason  # the cluster's own, such as Evicted
    for container in status.container_statuses or []:
        if container.state.terminated:
            return container.state.terminated.reason
    return status.phase if status.phase == "Failed" else None
