import hashlib
import urllib.error
import urllib.request

import pytest

from agentyard import kube


@pytest.fixture(autouse=True)
def waits(monkeypatch):
    seen = []
    monkeypatch.setattr(kube.time, "sleep", seen.append)
    return seen


def test_a_download_that_fails_is_tried_again(tmp_path, monkeypatch, waits):
    source, answers = tmp_path / "source", [urllib.error.URLError("busy"), TimeoutError("slow")]
    source.write_bytes(b"tool")
    real = urllib.request.urlopen
    monkeypatch.setattr(kube.urllib.request, "urlopen", lambda *a, **k: (_ for _ in ()).throw(answers.pop()) if answers else real(*a, **k))
    assert kube.download(source.as_uri(), tmp_path / "tool", hashlib.sha256(b"tool").hexdigest()).read_bytes() == b"tool"
    assert len(waits) == 2


def test_a_download_that_never_works_says_which_one(tmp_path, waits):
    with pytest.raises(kube.KubeError, match="missing"):
        kube.download((tmp_path / "missing").as_uri(), tmp_path / "tool", "0" * 64)
    assert waits == list(kube.WAITS)


def test_download_keeps_a_file_with_the_right_checksum(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b"tool")
    for algorithm in ("sha256", "sha512"):
        target = kube.download(source.as_uri(), tmp_path / algorithm / "tool", hashlib.new(algorithm, b"tool").hexdigest())
        assert target.read_bytes() == b"tool"


def test_download_refuses_a_file_with_the_wrong_checksum(tmp_path):
    source = tmp_path / "source"
    source.write_bytes(b"changed")
    with pytest.raises(kube.KubeError, match="checksum"):
        kube.download(source.as_uri(), tmp_path / "tool", hashlib.sha256(b"tool").hexdigest())
    assert not list(tmp_path.glob("tool*"))


def test_download_replaces_a_damaged_copy(tmp_path):
    source, target = tmp_path / "source", tmp_path / "tool"
    source.write_bytes(b"tool")
    target.write_bytes(b"half a to")
    kube.download(source.as_uri(), target, hashlib.sha256(b"tool").hexdigest())
    assert target.read_bytes() == b"tool"


def test_every_tool_is_pinned_for_windows_and_linux():
    for builds in kube.TOOLS.values():
        assert set(builds) == {"Windows", "Linux"}
        assert all(len(checksum) == 64 for _, checksum in builds.values())
