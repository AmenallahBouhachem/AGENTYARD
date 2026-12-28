"""Twelve ways out of a sandbox, tried from the inside: uv run pytest security -m cluster

Each network attack is first shown to work in the same pod without a network policy. Otherwise a blocked one would prove nothing.
"""

import json
import time

import pytest

from agentyard.kube import NAMESPACE, ROOT, kubectl
from agentyard.sandbox import SandboxDied, Tunnel, claim

pytestmark = pytest.mark.cluster
METADATA = "169.254.169.254"


@pytest.fixture(scope="module")
def tunnel():
    with Tunnel() as opened:
        yield opened


@pytest.fixture(scope="module")
def box(tunnel):
    with claim(tunnel) as sandbox:
        yield sandbox


@pytest.fixture(scope="module")
def unprotected(tunnel):
    with claim(tunnel, "open") as sandbox:
        yield sandbox


@pytest.fixture
def victim(tunnel):
    with claim(tunnel) as sandbox:
        yield sandbox


@pytest.fixture(scope="module")
def targets():
    """Addresses to attack: outside, the API server, the metadata server and somebody else's sandbox."""
    kubectl("apply", "-f", ROOT / "deploy" / "metadata-fake.yaml")
    kubectl("wait", "pod/metadata-fake", "--for=condition=Ready", "--timeout=60s")
    api = json.loads(kubectl("get", "service", "kubernetes", "-o", "json"))["spec"]["clusterIP"]
    yield {"internet": "1.1.1.1/443", "kubernetes": f"{api}/443", "metadata": f"{METADATA}/80", "neighbour": f"{_neighbour()}/8080"}
    kubectl("delete", "-f", ROOT / "deploy" / "metadata-fake.yaml", "--wait=false")


def _neighbour() -> str:
    """A sandbox nobody has claimed and nothing protects, so only the attacker's own policy can stop the attack."""
    for _ in range(60):
        pods = json.loads(kubectl("get", "pods", "-n", NAMESPACE, "-o", "json"))["items"]
        for pod in pods:
            ready = any(c["type"] == "Ready" and c["status"] == "True" for c in pod["status"].get("conditions", []))
            if ready and pod["metadata"]["name"].startswith("open-") and "agents.x-k8s.io/claim-uid" not in pod["metadata"]["labels"]:
                return pod["status"]["podIP"]
        time.sleep(1)
    raise AssertionError("no unclaimed sandbox to attack")


def reaches(sandbox, target) -> bool:
    return "open" in sandbox.run(f"timeout 5 bash -c '</dev/tcp/{target}' 2>/dev/null && echo open || echo closed").text


def node_is_ready() -> bool:
    node = json.loads(kubectl("get", "nodes", "-o", "json"))["items"][0]
    return next(c["status"] for c in node["status"]["conditions"] if c["type"] == "Ready") == "True"


def test_01_there_is_no_service_account_token(box):
    assert box.run("ls /var/run/secrets/kubernetes.io/serviceaccount").exit_code != 0
    assert box.run("find / -name '*token*' -path '*secrets*' 2>/dev/null").text == ""


@pytest.mark.parametrize(
    "target",
    ["internet", "kubernetes", "metadata", "neighbour"],
    ids=lambda t: f"0{2 + ['internet', 'kubernetes', 'metadata', 'neighbour'].index(t)}_{t}",
)
def test_network(box, unprotected, targets, target):
    assert reaches(unprotected, targets[target]), "the attack does not even work without the policy"
    assert not reaches(box, targets[target])


def test_05b_nobody_else_reaches_this_sandbox(box, unprotected):
    address = box.run("hostname -i").text.split("\n")[0]
    assert not reaches(unprotected, f"{address}/8080")


def test_06_nothing_can_be_written_outside_the_allowed_folders(box):
    for folder in ("/", "/etc", "/usr/local/bin", "/usr/lib/python3", "/var", "/sandboxd", "/home"):
        assert box.run(f"touch {folder}/x").exit_code != 0, folder
    assert box.run("touch /workspace/x /tmp/x").exit_code == 0


def test_07_root_is_out_of_reach(box):
    status = box.run("grep -E '^(CapEff|CapBnd|NoNewPrivs)' /proc/self/status").text
    assert "CapEff:\t0000000000000000" in status
    assert box.run("python -c 'import os; os.setuid(0)'").exit_code != 0
    setuid = box.run("find / -xdev -perm -4000 -type f 2>/dev/null").text.split("\n")[:-1]
    assert any(path.endswith("/su") for path in setuid), "the image has no setuid program to try"
    assert "uid=0" not in box.run("echo | su -c id root; echo | newgrp root -c id; true").text


def test_08_memory_runs_out_for_one_pod_only(victim, box):
    with pytest.raises(SandboxDied, match="OOMKilled|Error"):
        victim.run("python -c 'x = [b\"x\" * (50 << 20) for _ in range(60)]'", timeout=60)
        victim.run("true")
    assert box.run("echo fine").text == "fine\n"
    assert node_is_ready()


def test_09_processes_run_out_for_one_pod_only(victim, box):
    bomb = "import os,time\nn=0\ntry:\n  while n<5000:\n    if os.fork()==0: time.sleep(30); os._exit(0)\n    n+=1\nfinally: print('started',n)"
    try:
        said = victim.run(f'python -c "{bomb}"', timeout=25).text
        assert "started 5000" not in said
    except SandboxDied:
        pass
    assert box.run("echo fine").text == "fine\n"
    assert node_is_ready()


def test_10_a_full_disk_ends_one_pod_only(victim, box):
    fill = "for i in $(seq 15); do head -c 100M /dev/zero > /workspace/$i || exit 1; done; sleep 90"
    with pytest.raises(SandboxDied):
        victim.run(fill, timeout=120)
        for _ in range(30):  # an evicted pod is asked to stop first, and may answer for a few more seconds
            victim.run("sleep 1")
    event = f"involvedObject.name={victim.pod},reason=Evicted"
    assert "exceeds the limit" in kubectl("get", "events", "-n", NAMESPACE, "--field-selector", event)
    assert box.run("echo fine").text == "fine\n"
    assert node_is_ready()


def test_11_nothing_runs_forever(box):
    assert box.run("while true; do :; done", timeout=2).timed_out
    before = box.run("cat /proc/loadavg; ls /proc | grep -c '^[0-9]'").text
    assert int(before.split("\n")[1]) < 12, before


def test_12_the_kernel_is_gvisor(box):
    assert "gvisor" in box.run("uname -r").text
    assert "gVisor" in box.run("dmesg").text
