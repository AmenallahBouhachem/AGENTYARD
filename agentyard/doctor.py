"""Does the cluster really isolate? Checked by trying, because a network policy that is ignored gives no error."""

import json
import time
import uuid
from contextlib import suppress
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from agentyard.kube import NAMESPACE, KubeError, kubectl, run


@dataclass(frozen=True)
class Result:
    name: str
    ok: bool
    detail: str


def examine() -> list[Result]:
    """Take one sandbox from the warm pool, look at it from the inside, and give it back."""
    results = [_cgroup()]
    claim = f"doctor-{uuid.uuid4().hex[:8]}"
    try:
        for pool in ("warm", "open"):
            _wait_until_full(pool)
        before = _sandboxes()
        started = time.monotonic()
        name = _claim("warm", claim)
        seconds = time.monotonic() - started
        pod = _sandboxes().get(name, {}).get("pod", name)
        results += [_warm(name, before, seconds), _gvisor(pod), _network(pod, before)]
    except KubeError as e:
        done = {result.name for result in results}
        results += [Result(check, False, str(e)) for check in ("warm pool", "gVisor", "network policy") if check not in done]
    finally:
        with suppress(KubeError):
            kubectl("delete", "sandboxclaim", claim, "-n", NAMESPACE, "--ignore-not-found", "--wait=false")
    return results


def docker_info() -> str:
    return run("docker", "info", "--format", "{{.CgroupVersion}} {{.KernelVersion}}", timeout=30).strip()


def _cgroup() -> Result:
    try:
        version, _, kernel = docker_info().partition(" ")
    except KubeError as e:
        return Result("cgroup v2", False, str(e))
    return Result("cgroup v2", version == "2", f"cgroup v{version}, kernel {kernel}")


def _warm(name: str, before: dict, seconds: float) -> Result:
    warm = before.get(name, {}).get("pool") == "warm"
    return Result(
        "warm pool", warm, f"{name} claimed in {seconds:.1f} s, " + ("already running" if warm else "but it was started for this claim")
    )


def _gvisor(pod: str) -> Result:
    kernel = _inside(pod, "uname -r")
    return Result("gVisor", "gvisor" in kernel, f"the pod sees kernel {kernel}")


def _network(pod: str, before: dict) -> Result:
    """The same connection from a sandbox without a policy must work. Otherwise a blocked one proves nothing."""
    control = next((box["pod"] for box in before.values() if box["pool"] == "open"), None)
    if control is None:
        raise KubeError("the pool without a network policy is empty")
    dns = _get("pods", "-n", "kube-system", "-l", "k8s-app=kube-dns")["items"][0]["status"]["podIP"]
    probe = f"timeout 5 bash -c '</dev/tcp/{dns}/53' 2>/dev/null && echo open || echo closed"
    without, with_policy = _inside(control, probe), _inside(pod, probe)
    ok = (without, with_policy) == ("open", "closed")
    return Result("network policy", ok, f"cluster DNS is {without} without the policy and {with_policy} with it")


def _wait_until_full(pool: str, seconds: float = 300) -> None:
    deadline = time.monotonic() + seconds
    while True:
        state = _get("sandboxwarmpool", pool, "-n", NAMESPACE)
        ready, wanted = state.get("status", {}).get("readyReplicas", 0), state["spec"]["replicas"]
        if ready >= wanted:
            return
        if time.monotonic() > deadline:
            raise KubeError(f"only {ready} of {wanted} sandboxes of pool {pool} are ready after {seconds:g} s")
        time.sleep(2)


def _claim(pool: str, name: str) -> str:
    expires = (datetime.now(UTC) + timedelta(minutes=10)).strftime("%Y-%m-%dT%H:%M:%SZ")
    claim = {
        "apiVersion": "extensions.agents.x-k8s.io/v1beta1",
        "kind": "SandboxClaim",
        "metadata": {"name": name, "namespace": NAMESPACE},
        "spec": {"warmPoolRef": {"name": pool}, "lifecycle": {"shutdownTime": expires, "shutdownPolicy": "Delete"}},
    }
    kubectl("create", "-f", "-", stdin=json.dumps(claim))
    kubectl("wait", f"sandboxclaim/{name}", "-n", NAMESPACE, "--for=condition=Ready", "--timeout=120s")
    return _get("sandboxclaim", name, "-n", NAMESPACE)["status"]["sandbox"]["name"]


def _sandboxes() -> dict[str, dict]:
    """Every sandbox: which pool or claim owns it, and its pod."""
    return {
        item["metadata"]["name"]: {
            "pool": (item["metadata"].get("ownerReferences") or [{}])[0].get("name"),
            "pod": item["metadata"].get("annotations", {}).get("agents.x-k8s.io/pod-name", item["metadata"]["name"]),
        }
        for item in _get("sandboxes", "-n", NAMESPACE)["items"]
    }


def _get(*what) -> dict:
    return json.loads(kubectl("get", *what, "-o", "json"))


def _inside(pod: str, command: str) -> str:
    return kubectl("exec", pod, "-n", NAMESPACE, "-c", "sandbox", "--", "sh", "-c", command, timeout=60).strip()
