from pathlib import Path

import cluster
import pytest
import yaml

DEPLOY = Path(cluster.__file__).parent
SANDBOX = list(yaml.safe_load_all((DEPLOY / "sandbox.yaml").read_text(encoding="utf-8")))
KIND = yaml.safe_load((DEPLOY / "kind.yaml").read_text(encoding="utf-8"))


def by(kind, name, objects):
    return next(o for o in objects if o["kind"] == kind and o["metadata"]["name"] == name)


def test_calico_gets_the_pod_network_of_the_cluster():
    text = '            # - name: CALICO_IPV4POOL_CIDR\n            #   value: "192.168.0.0/16"\n            - name: X\n'
    env = yaml.safe_load(cluster.with_pod_network(text, "10.244.0.0/16"))
    assert env == [{"name": "CALICO_IPV4POOL_CIDR", "value": "10.244.0.0/16"}, {"name": "X"}]


def test_a_changed_calico_manifest_is_noticed():
    with pytest.raises(ValueError, match="CALICO_IPV4POOL_CIDR"):
        cluster.with_pod_network("nothing here", "10.244.0.0/16")


def test_sandboxes_are_locked_down():
    spec = by("SandboxTemplate", "sandbox", SANDBOX)["spec"]
    pod, box = spec["podTemplate"]["spec"], spec["podTemplate"]["spec"]["containers"][0]
    assert spec["networkPolicy"]["egress"] == []
    assert {port["port"] for rule in spec["networkPolicy"]["ingress"] for port in rule["ports"]} == {8080, 9090}
    assert pod["runtimeClassName"] == "gvisor"
    assert "@sha256:" in box["image"]
    assert pod["automountServiceAccountToken"] is False
    assert pod["securityContext"]["runAsNonRoot"] is True
    assert box["securityContext"] == {"allowPrivilegeEscalation": False, "readOnlyRootFilesystem": True, "capabilities": {"drop": ["ALL"]}}
    assert {"cpu", "memory", "ephemeral-storage"} <= set(box["resources"]["limits"])
    assert all("sizeLimit" in volume["emptyDir"] for volume in pod["volumes"])


def test_the_control_template_differs_only_in_its_network_policy():
    objects = cluster.with_controls(SANDBOX)
    locked, opened = (by("SandboxTemplate", name, objects)["spec"] for name in ("sandbox", "sandbox-open"))
    assert opened["networkPolicyManagement"] == "Unmanaged"
    assert opened["podTemplate"] == locked["podTemplate"]
    assert set(locked) ^ set(opened) == {"networkPolicy", "networkPolicyManagement"}


def test_the_template_for_measuring_differs_only_in_its_runtime():
    objects = cluster.with_controls(SANDBOX)
    isolated, plain = (by("SandboxTemplate", name, objects)["spec"] for name in ("sandbox", "sandbox-runc"))
    assert isolated["podTemplate"]["spec"] == plain["podTemplate"]["spec"] | {"runtimeClassName": "gvisor"}
    assert isolated["networkPolicy"] == plain["networkPolicy"]
    assert by("SandboxWarmPool", "runc", objects)["spec"]["replicas"] == 0


def test_three_waiting_sandboxes_fit_on_a_small_ci_machine():
    """Two processors, of which the cluster itself reserves about 1.2."""
    pod = by("SandboxTemplate", "sandbox", SANDBOX)["spec"]["podTemplate"]["spec"]
    asked = sum(int(c["resources"]["requests"]["cpu"].removesuffix("m")) for c in pod["containers"])
    assert 3 * asked <= 400


def test_the_node_registers_gvisor_and_limits_processes():
    assert "runtimes.runsc" in KIND["containerdConfigPatches"][0]
    assert KIND["networking"]["disableDefaultCNI"] is True
    assert "@sha256:" in KIND["nodes"][0]["image"]
    assert yaml.safe_load(KIND["kubeadmConfigPatches"][0])["podPidsLimit"] == 1024


def test_every_file_of_the_router_is_checked_and_local():
    """kubectl would fetch an address by itself: once, and without a checksum."""
    used = yaml.safe_load((cluster.DEPLOY / "router" / "kustomization.yaml").read_text(encoding="utf-8"))["resources"]
    assert set(used) == set(cluster.ROUTER_SHA256)
    assert all("/" not in name for name in used)


def test_a_stopped_node_is_started_again(monkeypatch):
    calls = []
    monkeypatch.setattr(cluster, "tool", lambda name: name)
    monkeypatch.setattr(cluster, "run", lambda *command, **options: calls.append(command[:2]) or "agentyard other\n")
    cluster.create_node()
    assert calls == [("kind", "get"), ("docker", "start")]
