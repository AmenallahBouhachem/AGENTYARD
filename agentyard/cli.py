import argparse
import json
import os
import platform
import sys
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime
from pathlib import Path

from agentyard import bench, doctor
from agentyard import report as reports
from agentyard.agent import Stop, solve
from agentyard.evals import gate, judge, label, runner, tasks
from agentyard.kube import KubeError
from agentyard.model import Model, ModelError, request_options
from agentyard.sandbox import SandboxError, Tunnel, claim


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="agentyard", description="Run an agent whose tool calls all happen in isolated pods.")
    commands = parser.add_subparsers(required=True)
    commands.add_parser("doctor", help="check that the cluster really isolates").set_defaults(run=show_health)
    p = commands.add_parser("exec", help="run one command in a fresh sandbox")
    p.add_argument("command")
    p.add_argument("--pool", default="warm")
    p.add_argument("--timeout", type=float, default=60)
    p.set_defaults(run=execute)
    p = commands.add_parser("run", help="let the agent solve a task in a fresh sandbox")
    p.add_argument("prompt")
    p.add_argument("--file", action="append", default=[], help="copy this file into the workspace first (can be repeated)")
    p.add_argument("--model", default="nanbeige", help="its file in models/, for the request settings (default: nanbeige)")
    p.add_argument("--url", default="http://127.0.0.1:8080/v1", help="an OpenAI-compatible address (default: TierServe on this PC)")
    p.set_defaults(run=run_agent)
    p = commands.add_parser("tasks", help="check that each task can be solved, and is not solved by doing nothing")
    p.add_argument("action", choices=["check", "gate", "names"], help="gate, names: only list the tasks of the gate, or all, as JSON")
    p.add_argument("--only", nargs="+", metavar="TASK")
    p.add_argument("--parallel", type=int, default=2)
    p.set_defaults(run=check_tasks)
    p = commands.add_parser("eval", help="let a model try the tasks; started again with the same name, it continues")
    p.add_argument("--name", required=True, help="the folder in runs/ for the results")
    p.add_argument("--model", default="minicpm5", help="its file in models/ (default: minicpm5)")
    p.add_argument("--url", default="http://127.0.0.1:8080/v1")
    p.add_argument("--attempts", type=int, default=1)
    p.add_argument("--parallel", type=int, default=1)
    p.add_argument("--minutes", type=float, help="time for one try, for slow machines (default: what the task says)")
    p.add_argument("--only", nargs="+", metavar="TASK")
    p.set_defaults(run=evaluate)
    p = commands.add_parser("report", help="compare runs")
    p.add_argument("names", nargs="+", metavar="NAME")
    p.set_defaults(run=report)
    p = commands.add_parser("merge", help="make one run of parts that ran on different machines")
    p.add_argument("name", metavar="NAME")
    p.add_argument("folders", nargs="+", type=Path, metavar="FOLDER")
    p.set_defaults(run=merge)
    p = commands.add_parser(
        "gate", help="compare a run with the baseline: exit code 0 is green, 1 is red, 2 means that it could not be decided"
    )
    p.add_argument("folders", nargs="+", type=Path, metavar="FOLDER")
    p.add_argument("--baseline", type=Path, default=gate.BASELINE)
    p.set_defaults(run=judge_change)
    p = commands.add_parser("baseline", help="make a run the new baseline")
    p.add_argument("folders", nargs="+", type=Path, metavar="FOLDER")
    p.add_argument("--out", type=Path, default=gate.BASELINE)
    p.set_defaults(run=make_baseline)
    p = commands.add_parser("judge", help="let a strong model check the open answers of finished runs; the cluster is not needed")
    p.add_argument("folders", nargs="+", type=Path, metavar="FOLDER")
    p.add_argument("--model", default="judge", help="its file in models/ (default: judge)")
    p.add_argument("--url", default="http://127.0.0.1:8080/v1")
    p.set_defaults(run=judge_answers)
    p = commands.add_parser("label", help="check open answers yourself, without seeing who wrote them or what the judge said")
    p.add_argument("folders", nargs="+", type=Path, metavar="FOLDER")
    p.add_argument("--out", type=Path, default=Path("labels/human.jsonl"))
    p.set_defaults(run=label_answers)
    p = commands.add_parser("agreement", help="compare your labels with the judge: Cohen's kappa")
    p.add_argument("folders", nargs="+", type=Path, metavar="FOLDER")
    p.add_argument("--labels", type=Path, default=Path("labels/human.jsonl"))
    p.set_defaults(run=show_agreement)
    p = commands.add_parser("bench", help="measure what the warm pool saves and what gVisor costs; takes some minutes")
    p.add_argument("--starts", type=int, default=50, help="for each pool (default: 50)")
    p.add_argument("--rounds", type=int, default=5, help="of the same work with and without gVisor (default: 5)")
    p.add_argument("--machine", default=f"{platform.system()}, {os.cpu_count()} processors", help="how to name this machine in the result")
    p.add_argument("--out", type=Path, default=Path("runs/bench.json"))
    p.set_defaults(run=measure)
    args = parser.parse_args(argv)
    try:
        return args.run(args)
    except (KubeError, ModelError, SandboxError, ValueError, FileNotFoundError) as e:
        print(f"error: {e}", file=sys.stderr)
        return 1


def show_health(_) -> int:
    results = doctor.examine()
    for result in results:
        print(f"{'ok  ' if result.ok else 'FAIL'}  {result.name:15} {result.detail}")
    return 0 if all(result.ok for result in results) else 1


def execute(args) -> int:
    with Tunnel() as tunnel, claim(tunnel, args.pool) as sandbox:
        output = sandbox.run(args.command, args.timeout)
    print(output.text, end="")
    print(f"[exit code {output.exit_code}, {output.seconds:.2f} s, sandbox ready in {sandbox.claim_seconds:.2f} s]", file=sys.stderr)
    return output.exit_code


def run_agent(args) -> int:
    model = Model(args.url, args.model, request_options(args.model))
    log = Path("runs") / f"{datetime.now():%Y%m%d-%H%M%S}.jsonl"
    log.parent.mkdir(exist_ok=True)
    with log.open("w", encoding="utf-8") as file, Tunnel() as tunnel, claim(tunnel) as sandbox:

        def tell(event):
            file.write(json.dumps(event, ensure_ascii=False) + "\n")
            file.flush()
            if event["event"] == "tool":
                print(f"> {event['name']} {event['arguments'][:300]}\n{event['content'][:600]}\n", file=sys.stderr)

        for name in args.file:
            sandbox.write(Path(name).name, Path(name).read_bytes())
        result = solve(args.prompt, model, sandbox, log=tell)
    print(result.answer)
    spent = f"{result.steps} steps, {result.tokens_in} tokens read, {result.tokens_out} written, {result.seconds:.0f} s"
    print(f"[{result.stop}{': ' + result.detail if result.detail else ''}; {spent}; log: {log}]", file=sys.stderr)
    return 0 if result.stop is Stop.FINAL else 1


def check_tasks(args) -> int:
    if args.action != "check":
        print(json.dumps(gate.TASKS if args.action == "gate" else [task.id for task in tasks.load()]))
        return 0
    chosen, wrong = tasks.load(only=args.only), 0
    with Tunnel() as tunnel, ThreadPoolExecutor(args.parallel) as pool:
        tries = [
            (task, pool.submit(runner.persist, task, 1, runner.oracle, tunnel), pool.submit(runner.persist, task, 1, runner.null, tunnel))
            for task in chosen
        ]
        for task, solution, nothing in tries:
            solved, empty = solution.result()[-1], nothing.result()[-1]
            problems = [f"the solution does not pass: {solved['reason']}"] if solved["passed"] is False else []
            problems += (
                ["doing nothing passes"] if empty["passed"] else [f"could not be checked: {empty['reason']}"] if empty["error"] else []
            )
            wrong += bool(problems)
            print(f"{'FAIL' if problems else 'ok  '}  {task.id:26} {'; '.join(problems)}", flush=True)
    print(f"{len(chosen) - wrong} of {len(chosen)} tasks are valid")
    return 1 if wrong else 0


def evaluate(args) -> int:
    def say(row):
        mark = "ERROR " if row["error"] else "judge " if row["passed"] is None else "solved" if row["passed"] else "failed"
        print(
            f"{mark}  {row['task']:26} #{row['attempt']}  {row['steps']:2} steps {row['tokens']:7,} tokens {row['seconds']:4.0f} s  {row['stop']}  {row['reason'][:90]}",
            flush=True,
        )

    folder, model = Path("runs") / args.name, Model(args.url, args.model, request_options(args.model))
    if broken := [f"{result.name}: {result.detail}" for result in doctor.examine() if not result.ok]:
        raise KubeError("the cluster is not ready. " + "; ".join(broken))
    folder.mkdir(parents=True, exist_ok=True)
    with (folder / "made_with.jsonl").open("a", encoding="utf-8") as file:  # a line for each start: a run can be continued later
        file.write(json.dumps(runner.made_with(args.model, args.minutes)) + "\n")
    with Tunnel() as tunnel:
        runner.run(tasks.load(only=args.only), args.attempts, runner.with_model(model, args.minutes), tunnel, folder, args.parallel, say)
    print("\n" + reports.table({args.name: reports.read(folder)}))
    return 0


def report(args) -> int:
    print(reports.table({name: reports.read(Path("runs") / name) for name in args.names}))
    return 0


def merge(args) -> int:
    reports.merge(Path("runs") / args.name, args.folders)
    return 0


def judge_change(args) -> int:
    if not args.baseline.exists():
        print(f"There is no baseline in {args.baseline}, so nothing can be decided.")
        return 2
    baseline, change = json.loads(args.baseline.read_text(encoding="utf-8"))["rows"], gate.read(args.folders)
    decision = gate.decide(baseline, change)
    print(gate.explain(decision, baseline, change))
    return {gate.Verdict.GREEN: 0, gate.Verdict.RED: 1, gate.Verdict.INCONCLUSIVE: 2}[decision.verdict]


def make_baseline(args) -> int:
    rows = gate.read(args.folders)
    good = [row for row in rows if not row["error"]]
    if not good:
        raise ValueError("there are no results in these folders")
    gate.save_baseline(rows, args.out, model=Path(good[0]["model"]).stem, made=f"{datetime.now():%Y-%m-%d}", attempts=len(good))
    print(f"{len(good)} attempts at {len({row['task'] for row in good})} tasks are now the baseline in {args.out}")
    return 0


def judge_answers(args) -> int:
    model = Model(args.url, args.model, request_options(args.model))
    for folder in args.folders:
        print(folder.name)
        judge.judge_run(
            model, tasks.load(), folder, lambda row: print(f"  {row['task']} #{row['attempt']}: {' '.join(row['verdicts'])}", flush=True)
        )
    return 0


def label_answers(args) -> int:
    label.label(tasks.load(), args.folders, args.out)
    print(f"Saved in {args.out}. Start the same command again to continue.")
    return 0


def measure(args) -> int:
    chosen = [task for task in tasks.load() if not task.rubric][:12]
    with Tunnel() as tunnel:
        found = {"machine": args.machine, "starts": bench.starts(tunnel, args.starts), "costs": bench.costs(tunnel, args.rounds)}
        found["throughput"] = bench.throughput(tunnel, chosen)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(found, indent=1), encoding="utf-8")
    print(bench.tables(found))
    return 0


def show_agreement(args) -> int:
    for what, found in zip(("whole answers", "single points"), label.agreement(args.labels, args.folders), strict=True):
        print(f"kappa for {what}: {found.value:.2f} (95% interval {found.low:.2f} to {found.high:.2f})")
    return 0


if __name__ == "__main__":
    sys.exit(main())
