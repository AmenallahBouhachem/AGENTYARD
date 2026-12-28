"""What does the isolation cost, and what does the warm pool save? Every comparison takes turns, so a busy minute hits both sides."""

import json
import time
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from agentyard.doctor import wait_until_full
from agentyard.evals import runner
from agentyard.sandbox import claim

# Timed inside the pod, so the way to it does not count.
WORK = r"""
import json, os, subprocess, time
def timed(work):
    started = time.perf_counter(); work(); return time.perf_counter() - started
def processor():
    total = 0
    for number in range(12_000_000): total += number * number % 7
def files():
    os.makedirs("many", exist_ok=True)
    for number in range(3000):
        with open(f"many/{number}", "w") as file: file.write("x" * 1000)
    for number in range(3000):
        with open(f"many/{number}") as file: file.read()
        os.remove(f"many/{number}")
def programs():
    for _ in range(200): subprocess.run(["/bin/true"], check=True)
print(json.dumps({work.__name__: timed(work) for work in (processor, files, programs)}))
"""
KINDS = {"gVisor": "cold", "runc": "runc", "runc again": "runc"}  # both pools are empty, so every pod is new


def starts(tunnel, times: int) -> list[dict]:
    """How long until a sandbox is ready, and then until a first command is done?"""
    rows = []
    for _ in range(times):
        for pool in ("warm", "cold"):
            wait_until_full("warm")  # the pod that replaces the last one would slow down the next measurement
            with claim(tunnel, pool) as sandbox:
                rows.append({"pool": pool, "claim": sandbox.claim_seconds, "command": sandbox.run("true").seconds})
    return rows


def costs(tunnel, times: int) -> list[dict]:
    """The same work with gVisor and with the default runtime. Two rounds with the default runtime show how much is noise."""
    rows, kinds = [], list(KINDS)
    for number in range(times):
        for what in kinds[number % 3 :] + kinds[: number % 3]:
            with claim(tunnel, KINDS[what]) as sandbox:
                output = sandbox.run(f"python3 -c '{WORK}'", timeout=300)
            if output.exit_code:
                raise RuntimeError(f"the work failed in a pod with {what}: {output.text[-300:]}")
            rows.append({"what": what, **json.loads(output.text)})
    return rows


def throughput(tunnel, tasks: list, levels=(1, 2, 4)) -> list[dict]:
    """Whole tries with the reference solution instead of a model: two pods for each, files in and out, and the check."""
    rows = []
    for parallel in levels:
        started = time.monotonic()
        with ThreadPoolExecutor(parallel) as pool:
            tries = list(pool.map(lambda task: runner.persist(task, 1, runner.oracle, tunnel)[-1], tasks))
        if failed := [row["task"] for row in tries if row["error"]]:
            raise RuntimeError(f"no result for {', '.join(failed)}")
        rows.append({"parallel": parallel, "tries": len(tries), "seconds": time.monotonic() - started})
    return rows


def tables(found: dict) -> str:
    lines = [
        f"Measured on {found['machine']}.",
        "",
        "| Pool | Starts | Ready, median | Ready, p95 | First command, median |",
        "|---|---|---|---|---|",
    ]
    for pool in ("warm", "cold"):
        rows = [row for row in found["starts"] if row["pool"] == pool]
        ready = [row["claim"] for row in rows]
        lines.append(
            f"| {pool} | {len(rows)} | {np.median(ready):.2f} s | {np.quantile(ready, 0.95):.2f} s "
            f"| {np.median([row['command'] for row in rows]):.2f} s |"
        )
    lines += ["", "| Work in the pod | runc | gVisor | gVisor / runc | runc again / runc |", "|---|---|---|---|---|"]
    for work in ("processor", "files", "programs"):
        plain, isolated, again = (
            np.median([row[work] for row in found["costs"] if row["what"] == w]) for w in ("runc", "gVisor", "runc again")
        )
        lines.append(f"| {work} | {plain:.2f} s | {isolated:.2f} s | {isolated / plain:.1f}x | {again / plain:.1f}x |")
    lines += ["", "| Tries at the same time | Tries per minute |", "|---|---|"]
    lines += [f"| {row['parallel']} | {row['tries'] / row['seconds'] * 60:.1f} |" for row in found["throughput"]]
    return "\n".join(lines)
