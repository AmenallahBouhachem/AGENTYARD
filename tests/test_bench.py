import json
from contextlib import contextmanager

import pytest

from agentyard import bench
from agentyard.sandbox import Output


class Pod:
    def __init__(self, pool, slow):
        self.claim_seconds, self.pool, self.slow = {"warm": 0.2, "cold": 2.5}.get(pool, 1.0), pool, slow

    def run(self, command, timeout=60):
        if command == "true":
            return Output("", 0, False, 0.05)
        seconds = 3.0 if self.pool == "cold" else 1.0
        return Output(json.dumps({"processor": seconds * self.slow, "files": seconds * 2, "programs": seconds * 4}), 0, False, 1)


@pytest.fixture
def claimed(monkeypatch):
    pools = []

    @contextmanager
    def claim(tunnel, pool="warm"):
        pools.append(pool)
        yield Pod(pool, slow=len(pools))

    monkeypatch.setattr(bench, "claim", claim)
    monkeypatch.setattr(bench, "wait_until_full", lambda pool: None)
    return pools


def test_warm_and_cold_take_turns_so_that_a_busy_minute_hits_both(claimed):
    rows = bench.starts(None, 3)
    assert claimed == ["warm", "cold"] * 3
    assert rows[0] == {"pool": "warm", "claim": 0.2, "command": 0.05}


def test_the_default_runtime_is_measured_twice_to_show_the_noise(claimed):
    rows = bench.costs(None, 2)
    assert sorted(claimed) == ["cold", "cold", "runc", "runc", "runc", "runc"]
    assert [row["what"] for row in rows[:3]] == ["gVisor", "runc", "runc again"]
    assert [row["what"] for row in rows[3:]] != ["gVisor", "runc", "runc again"], "the order changes, so nobody is always first"


def test_work_that_fails_is_no_measurement(claimed, monkeypatch):
    monkeypatch.setattr(Pod, "run", lambda *_, **__: Output("no space left", 1, False, 1))
    with pytest.raises(RuntimeError, match="no space left"):
        bench.costs(None, 1)


def test_the_tables():
    found = {
        "machine": "a laptop",
        "starts": [{"pool": p, "claim": c, "command": 0.1} for p, c in (("warm", 0.2), ("warm", 0.4), ("cold", 2.0), ("cold", 3.0))],
        "costs": [
            {"what": w, "processor": s, "files": 2 * s, "programs": 1.0} for w, s in (("gVisor", 3.0), ("runc", 1.0), ("runc again", 1.1))
        ],
        "throughput": [{"parallel": 1, "tries": 8, "seconds": 60.0}, {"parallel": 2, "tries": 8, "seconds": 30.0}],
    }
    shown = bench.tables(found)
    assert "a laptop" in shown
    assert "| warm | 2 | 0.30 s | 0.39 s | 0.10 s |" in shown
    assert "| processor | 1.00 s | 3.00 s | 3.0x | 1.1x |" in shown
    assert "| 2 | 16.0 |" in shown
