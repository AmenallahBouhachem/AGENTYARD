"""The pinned kind and kubectl, and calls to the project's own cluster."""

import hashlib
import platform
import shutil
import ssl
import subprocess
import time
import urllib.request
from http.client import HTTPException
from pathlib import Path

import certifi

ROOT = Path(__file__).parents[1]
KUBECONFIG = ROOT / ".kube" / "config"  # never the user's own file, so no other cluster can be reached by accident
CACHE = ROOT / ".tools"
NAMESPACE = "agentyard"
WAITS = (2, 10, 30)  # seconds before a failed download is tried again

_KIND = "https://github.com/kubernetes-sigs/kind/releases/download/v0.33.0/kind-"
_KUBECTL = "https://dl.k8s.io/release/v1.37.4/bin/"
TOOLS = {
    "kind": {
        "Windows": (_KIND + "windows-amd64", "4b22adaa135368c5a465d56bbd8e520cbea87272a06ca00b6078e7b81515c9fc"),
        "Linux": (_KIND + "linux-amd64", "aee6151561422756b764a4ae28e7f44cda5af5a9eead3cc9985112b1de8d8e0d"),
    },
    "kubectl": {
        "Windows": (_KUBECTL + "windows/amd64/kubectl.exe", "f167b827e2592ab050128d6d73c6d369fad6e6092b89c27ef1c48b923688acee"),
        "Linux": (_KUBECTL + "linux/amd64/kubectl", "dbb78632a3ce9f64c5dbe98bf4200d3063ef67f806745cdf95caf0e1497f4ca8"),
    },
}


class KubeError(Exception):
    """Something about the cluster or its tools does not work."""


def download(url: str, target: Path, checksum: str) -> Path:
    """Fetch a file once. The length of the checksum tells SHA-256 from SHA-512."""
    algorithm = {64: "sha256", 128: "sha512"}[len(checksum)]

    def right(path):
        with path.open("rb") as file:
            return hashlib.file_digest(file, algorithm).hexdigest() == checksum

    if target.exists() and right(target):
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    partial = target.with_name(target.name + ".part")
    trusted = ssl.create_default_context(cafile=certifi.where())  # Windows' own list can hold expired copies of valid roots
    for wait in (*WAITS, None):
        try:
            with urllib.request.urlopen(url, timeout=60, context=trusted) as reply, partial.open("wb") as file:
                shutil.copyfileobj(reply, file, 1 << 20)
            problem = "" if right(partial) else "it does not have the expected checksum"  # also when the connection broke off
        except (OSError, HTTPException) as e:
            problem = str(e)
        if not problem:
            partial.replace(target)
            return target
        partial.unlink(missing_ok=True)
        if wait:
            time.sleep(wait)
    raise KubeError(f"{url} could not be downloaded: {problem}")


def tool(name: str) -> str:
    """Path of a pinned tool. Called by its path: Windows would find an older one in System32 first."""
    system = platform.system()
    if system not in TOOLS[name]:
        raise KubeError(f"no pinned {name} for {system}; use Linux or Windows")
    url, checksum = TOOLS[name][system]
    path = CACHE / (name + (".exe" if system == "Windows" else ""))
    if not path.exists():
        download(url, path, checksum).chmod(0o755)
    return str(path)


def run(*command, stdin: str | None = None, check: bool = True, timeout: float = 300) -> str:
    """Run a command and return what it printed. A failure carries the program's own message."""
    words = [str(word) for word in command]
    try:
        done = subprocess.run(
            words, check=False, input=stdin, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
        )
    except FileNotFoundError:
        raise KubeError(f"{words[0]} is not installed") from None
    except subprocess.TimeoutExpired:
        raise KubeError(f"no answer after {timeout:g} s: {' '.join(words[:6])}") from None
    if check and done.returncode:
        raise KubeError((done.stderr or done.stdout).strip() or f"exit code {done.returncode}: {' '.join(words[:6])}")
    return done.stdout


def kubectl(*args, **options) -> str:
    return run(tool("kubectl"), "--kubeconfig", KUBECONFIG, *args, **options)
