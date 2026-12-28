"""Create, repair or delete the test cluster: kind, gVisor, Calico, agent-sandbox and its router.

uv run deploy/cluster.py up
uv run deploy/cluster.py down
"""

import argparse
import copy
import json
import shutil
import sys
import tarfile
import time
from pathlib import Path

import yaml

from agentyard.kube import CACHE, KUBECONFIG, NAMESPACE, KubeError, download, kubectl, run, tool

DEPLOY = Path(__file__).parent
CLUSTER = "agentyard"
NODE = f"{CLUSTER}-control-plane"
GVISOR = "20261019.0"
GVISOR_SHA512 = (
    "7cbc2aeeee809dcccfb40e612504a1b76f2c119790cee59e482f7b35428cccc4f71705e7e322442d07d1f7d29b5d9e72e31319fc3088d6dcbec9fc7c1f0d8881"
)
CALICO = "https://raw.githubusercontent.com/projectcalico/calico/v3.33.1/manifests/calico.yaml"
CALICO_SHA256 = "3368e62807b949438842e31f46c9b6df741731b4c755d0a622dd062b2cb20495"
AGENT_SANDBOX = "https://github.com/kubernetes-sigs/agent-sandbox/releases/download/v1.0.15/sandbox-with-extensions.yaml"
AGENT_SANDBOX_SHA256 = "96f2fdcbb84597aebf74dfeff190cb14e1c73ac249f52f01e13d64e99c7ca360"
ROUTER = "https://raw.githubusercontent.com/kubernetes-sigs/agent-sandbox/v1.0.15/sandbox-router/deploy/"
ROUTER_SHA256 = {
    "serviceaccount.yaml": "c4e3cc5231e9dc04ae8a7cd7414fc25bd385410289311aa2908735f276111c65",
    "rbac.yaml": "5d96efd0ab305d614812ad2204bd53f250ffd0e8739281827fb5f9c4448be242",
    "deployment.yaml": "88162fce2a107cb987fd506937597a1ad8f71c16a3e576e1974d3cf05355f55a",
    "service.yaml": "e83393378f862434f473582b0a0053affccf74528b5159623207fb0066b3ce5c",
    "networkpolicy.yaml": "45742f8ef90fd8a52e33517e97f623d09dc39f2fcca5b320f33fb826c7fe5703",
}


def with_pod_network(manifest: str, cidr: str) -> str:
    """Calico's manifest has its pod network commented out, with another default."""
    commented = '            # - name: CALICO_IPV4POOL_CIDR\n            #   value: "192.168.0.0/16"\n'
    if manifest.count(commented) != 1:
        raise ValueError("CALICO_IPV4POOL_CIDR is not where it was in this version of Calico's manifest")
    return manifest.replace(commented, f'            - name: CALICO_IPV4POOL_CIDR\n              value: "{cidr}"\n')


def with_controls(objects: list[dict]) -> list[dict]:
    """Add the same sandbox without a network policy, to show that an attack works when nothing stops it, and the same sandbox
    without gVisor, to measure what gVisor costs. The agent never gets either of them."""
    original = next(o for o in objects if o["kind"] == "SandboxTemplate")
    template = copy.deepcopy(original)
    template["metadata"]["name"] = "sandbox-open"
    del template["spec"]["networkPolicy"]
    template["spec"]["networkPolicyManagement"] = "Unmanaged"
    pool = copy.deepcopy(next(o for o in objects if o["kind"] == "SandboxWarmPool"))
    pool["metadata"]["name"] = "open"
    pool["spec"] |= {"replicas": 1, "sandboxTemplateRef": {"name": "sandbox-open"}}
    plain, empty = copy.deepcopy(original), copy.deepcopy(pool)
    plain["metadata"]["name"] = "sandbox-runc"
    del plain["spec"]["podTemplate"]["spec"]["runtimeClassName"]
    empty["metadata"]["name"] = "runc"
    empty["spec"] |= {"replicas": 0, "sandboxTemplateRef": {"name": "sandbox-runc"}}
    return [*objects, template, pool, plain, empty]


def create_node() -> None:
    if CLUSTER in run(tool("kind"), "get", "clusters").split():
        run("docker", "start", NODE)  # it stays stopped after a restart of Docker
        return
    KUBECONFIG.parent.mkdir(exist_ok=True)
    run(tool("kind"), "create", "cluster", "--name", CLUSTER, "--config", DEPLOY / "kind.yaml", "--kubeconfig", KUBECONFIG, timeout=900)


def forbid_swap() -> None:
    """Kubernetes forbids swap for the container's cgroup, but gVisor runs in the pod's, where it could go past the memory limit."""
    run("docker", "exec", NODE, "systemctl", "set-property", "kubelet.slice", "MemorySwapMax=0")


def install_gvisor() -> None:
    if GVISOR in run("docker", "exec", NODE, "sh", "-c", "/usr/local/bin/runsc --version || true"):
        return
    url = f"https://storage.googleapis.com/gvisor/releases/release/{GVISOR}/x86_64/gvisor.tar.bz2"
    archive = download(url, CACHE / f"gvisor-{GVISOR}.tar.bz2", GVISOR_SHA512)
    files = CACHE / f"gvisor-{GVISOR}"
    if not files.exists():
        with tarfile.open(archive) as tar:
            tar.extractall(files, filter="data")
    names = ("runsc", "containerd-shim-runsc-v1", "gvisor-bin")
    targets = [f"/usr/local/bin/{name}" for name in names]
    run("docker", "exec", NODE, "rm", "-rf", *targets)
    for name, target in zip(names, targets, strict=True):
        run("docker", "cp", files / name, f"{NODE}:{target}")
    run("docker", "exec", NODE, "chmod", "-R", "0755", *targets)  # a copy from Windows has no such rights
    run("docker", "cp", DEPLOY / "runsc.toml", f"{NODE}:/etc/containerd/runsc.toml")


def install_network() -> None:
    cidr = yaml.safe_load((DEPLOY / "kind.yaml").read_text(encoding="utf-8"))["networking"]["podSubnet"]
    manifest = download(CALICO, CACHE / "calico.yaml", CALICO_SHA256).read_text(encoding="utf-8")
    apply(with_pod_network(manifest, cidr))
    kubectl("rollout", "status", "daemonset/calico-node", "-n", "kube-system", "--timeout=600s", timeout=620)
    kubectl("wait", "node", "--all", "--for=condition=Ready", "--timeout=180s")


def install_agent_sandbox() -> None:
    apply(download(AGENT_SANDBOX, CACHE / "agent-sandbox.yaml", AGENT_SANDBOX_SHA256).read_text(encoding="utf-8"))
    router = CACHE / "router"  # next to each other, because kustomize reads nothing outside its own folder
    for name, checksum in ROUTER_SHA256.items():
        download(ROUTER + name, router / name, checksum)
    shutil.copy(DEPLOY / "router" / "kustomization.yaml", router)
    apply(kubectl("kustomize", router))
    kubectl("wait", "deployment", "--all", "-n", "agent-sandbox-system", "--for=condition=Available", "--timeout=300s", timeout=320)


def install_sandboxes() -> None:
    kubectl("apply", "-f", DEPLOY / "runtimeclass.yaml")
    objects = with_controls(list(yaml.safe_load_all((DEPLOY / "sandbox.yaml").read_text(encoding="utf-8"))))
    apply(json.dumps({"apiVersion": "v1", "kind": "List", "items": objects}))


def apply(manifest: str) -> None:
    kubectl("apply", "--server-side", "--force-conflicts", "-f", "-", stdin=manifest)


STEPS = {
    "node": create_node,
    "no swap": forbid_swap,
    "gVisor": install_gvisor,
    "Calico": install_network,
    "agent-sandbox": install_agent_sandbox,
    f"sandboxes in namespace {NAMESPACE}": install_sandboxes,
}


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("up", "down"))
    try:
        if parser.parse_args().action == "down":
            run(tool("kind"), "delete", "cluster", "--name", CLUSTER, "--kubeconfig", KUBECONFIG)
            return 0
        for name, step in STEPS.items():
            started = time.monotonic()
            print(f"{name} ...", end=" ", flush=True)
            step()
            print(f"done in {time.monotonic() - started:.0f} s", flush=True)
    except KubeError as e:
        print(f"\nerror: {e}", file=sys.stderr)
        return 1
    print("next: uv run agentyard doctor")
    return 0


if __name__ == "__main__":
    sys.exit(main())
