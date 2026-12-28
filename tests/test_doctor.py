import json

import pytest

from agentyard import doctor


class FakeCluster:
    """Answers the few kubectl calls that the doctor makes."""

    def __init__(self, kernel="4.19.0-gvisor", claimed="warm-a", reachable=("open",)):
        self.kernel, self.claimed, self.reachable, self.deleted = kernel, claimed, reachable, []

    def __call__(self, *args, stdin=None, check=True, timeout=0):
        words = " ".join(args)
        if args[0] == "delete":
            self.deleted.append(args[2])
        elif args[0] == "exec" and "uname" in words:
            return self.kernel
        elif args[0] == "exec":
            return "open" if any(name in args[1] for name in self.reachable) else "closed"
        elif "sandboxclaim" in words and args[0] == "get":
            return json.dumps({"status": {"sandbox": {"name": self.claimed}, "conditions": [{"type": "Ready", "status": "True"}]}})
        elif "sandboxwarmpool" in words:
            return json.dumps({"spec": {"replicas": 1}, "status": {"readyReplicas": 1}})
        elif "sandboxes" in words:
            names = ("warm-a", "warm-b", "open-x")
            return json.dumps({"items": [{"metadata": {"name": n, "ownerReferences": [{"name": n.split("-")[0]}]}} for n in names]})
        elif "pods" in words:
            return json.dumps({"items": [{"status": {"podIP": "10.244.0.9"}}]})
        return "{}"


def run(monkeypatch, cluster, docker="2 6.18.58.1"):
    monkeypatch.setattr(doctor, "kubectl", cluster)
    monkeypatch.setattr(doctor, "docker_info", lambda: docker)
    return {result.name: result for result in doctor.examine()}


def test_a_healthy_cluster_passes_and_the_claim_is_given_back(monkeypatch):
    cluster = FakeCluster()
    results = run(monkeypatch, cluster)
    assert all(result.ok for result in results.values()), results
    assert len(cluster.deleted) == 1


@pytest.mark.parametrize(
    ("cluster", "failed"),
    [
        (FakeCluster(kernel="6.18.58.1-microsoft-standard-WSL2"), "gVisor"),
        (FakeCluster(claimed="brand-new"), "warm pool"),
        (FakeCluster(reachable=("open", "warm")), "network policy"),
        (FakeCluster(reachable=()), "network policy"),  # nothing gets through, so a closed door proves nothing
    ],
)
def test_each_problem_is_reported(monkeypatch, cluster, failed):
    results = run(monkeypatch, cluster)
    assert [name for name, result in results.items() if not result.ok] == [failed]
    assert len(cluster.deleted) == 1


def test_cgroup_v1_is_reported(monkeypatch):
    assert not run(monkeypatch, FakeCluster(), docker="1 5.15.167.4")["cgroup v2"].ok


def test_a_broken_cluster_fails_every_check_instead_of_crashing(monkeypatch):
    def broken(*args, **options):
        raise doctor.KubeError("connection refused")

    results = run(monkeypatch, broken)
    assert not any(result.ok for name, result in results.items() if name != "cgroup v2")
