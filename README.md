# AgentYard

[![ci](https://github.com/AmenallahBouhachem/AGENTYARD/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/AmenallahBouhachem/AGENTYARD/actions/workflows/ci.yml)
[![cluster](https://github.com/AmenallahBouhachem/AGENTYARD/actions/workflows/cluster.yml/badge.svg?branch=main)](https://github.com/AmenallahBouhachem/AGENTYARD/actions/workflows/cluster.yml)

**An agent runtime on Kubernetes where all code written by a model runs in an isolated gVisor pod.**

A model's tool calls are code nobody has read. AgentYard never runs them on your machine: each task gets its own pod from a
warm pool, with its own kernel, no network, no credentials and hard limits. The pod is deleted when the task ends.

| What was measured | Result |
|---|---|
| Start of a sandbox, median of 50 | **0.06 s** from the warm pool, 0.92 s for a new pod |
| MiniCPM5-15B, pass@1 on 25 tasks | **76%** (95% interval 60% to 92%) |
| Nanbeige4.3-3B, pass@1 on the same tasks | **36%** (95% interval 16% to 56%) |
| A change that makes the agent worse | [red](https://github.com/AmenallahBouhachem/AGENTYARD/pull/3): -65 points (-85 to -43) |
| A change that does not matter | [green](https://github.com/AmenallahBouhachem/AGENTYARD/pull/2): -2 points (-10 to +7) |
| Attacks from inside a sandbox | 12 of 12 contained |

```
  agentyard run ──► agent loop ◄──► model (OpenAI-compatible, runs locally)
                       │ tool calls: run_python, shell, files
                       ▼
                 router ──► gVisor pod: no network, not root, read-only system, 1 CPU, 1 GB
                              ▲
                    warm pool of started pods (kubernetes-sigs/agent-sandbox)
```

The agent and the model stay outside. The pod only ever receives commands and files.

## Try it

You need Docker with cgroup v2 (on Windows: `wsl --update`) and [uv](https://docs.astral.sh/uv/). Everything else is downloaded
into this folder, pinned and checked, and the cluster has its own configuration file, so other clusters are not touched.

```
uv run deploy/cluster.py up        # about 3 minutes
uv run agentyard doctor            # does it really isolate?
uv run agentyard exec "uname -r"   # a command in a fresh sandbox
uv run deploy/cluster.py down
```

The workflow [`cluster`](.github/workflows/cluster.yml) does the same on a new Linux machine after every change, with all security tests and
the check of all 50 tasks.

With a model behind an OpenAI-compatible address, for example [TierServe](https://github.com/AmenallahBouhachem/TIERSERVE):

```
uv run agentyard run "Fix slug.py so that check_slug.py passes" --file examples/slug.py --file examples/check_slug.py
```

## Does the agent get better or worse?

50 tasks written for this project. 45 have one right result: data analysis, broken Python programs, file conversion and shell work. The
other 5 ask for a short report. Each try runs in a fresh pod.

**Right or wrong is decided by a script, not by a model.** The result is checked **in a second pod that the agent has never been in**, by a
script it never sees. The agent's code runs there only as a child process, so it can fail but it cannot declare itself right.

```
uv run agentyard tasks check                                   # solutions pass, doing nothing fails
uv run agentyard eval --name first --model minicpm5 --attempts 3
uv run agentyard report first
```

**Only the 5 reports go to an LLM judge,** because no script can tell whether a summary is good. It answers yes, no or unknown to each
point of a fixed list, and it does not see which model wrote the text. In a test, it accepted the 5 reference reports and noticed the one
planted error in each of 5 changed ones. That is a small test, and it has not been compared with human labels yet. So its score is shown apart
and cannot block a change. `label` and `agreement` are there for that comparison.

```
uv run agentyard judge runs/first                              # with the judge from models/judge.toml running
uv run agentyard label runs/first                              # label the same answers yourself, without seeing its opinion
uv run agentyard agreement runs/first
```

The workflow `full evaluation` runs all tasks with one of the models on GitHub's free machines, one machine for each task.

**On every pull request**, 10 quick tasks run on GitHub, three tries each, with the model on the machine itself. The change is red if
pass@1 drops by at least 10 points and the 95% interval of the difference excludes zero, or if it needs 30% more tokens. Too many
infrastructure failures give "inconclusive", never green. This finds large drops, not small ones: in a simulation it caught 97% of
30-point drops, 79% of 20-point drops and a third of 10-point drops, with 3 to 4% false alarms.

A try ends after 25 steps or 12,000 written tokens. A time limit would measure the machine: in the first baseline, some of GitHub's machines
were two to three times slower than others, and the clock ended 41 of 140 tries. Now it only catches a try that hangs.

Every rate comes with a 95% interval that resamples tasks, not tries: ten tries on one task are not ten tasks. Tries that fail because
of the infrastructure are repeated, listed separately and never counted against the agent. A failure of the agent is never repeated.

## What a sandbox cannot do

Twelve attacks run from inside a real pod (`uv run pytest security -m cluster`). Each network attack is first shown to work in the
same pod without the network policy, because a blocked attack proves nothing if it never worked.

| Attack | Result |
|---|---|
| Find a service account token | there is none |
| Reach the internet, the Kubernetes API, the metadata address or another sandbox | blocked |
| Write outside `/workspace` and `/tmp` | refused |
| Become root through a setuid program | refused |
| Use up memory, processes or disk | that pod is stopped, its neighbours and the node keep working |
| Run forever | stopped at the time limit |
| Reach the host's kernel | the pod talks to gVisor's |

## Results

25 of the 45 checked tasks, drawn at random within each category, one try each, with the same limits and the same 16K context for both models.
One try of MiniCPM5 was repeated, because a mistake in AgentYard had deleted its pod too early.

| | MiniCPM5-15B-A2.5B | Nanbeige4.3-3B |
|---|---|---|
| Solved | **19 of 25** | **9 of 25** |
| pass@1, 95% interval | 76%, 60% to 92% | 36%, 16% to 56% |
| Data analysis | 6 of 8 | 5 of 8 |
| Bug fixes | 5 of 7 | 2 of 7 |
| File conversion | 4 of 6 | 1 of 6 |
| Shell work | 4 of 4 | 1 of 4 |
| Tokens per try, read and written | 59,000 | 92,000 |
| The same at a price of $0.12 and $0.36 per million | $8.47 for 1,000 tries | $12.62 for 1,000 tries |
| Build | Q3_K_S | Q4_K_M |
| Machine | GitHub's free machines (4 processors, no GPU) | the laptop below, on its GPU with 4 GB |
| Time per try, median and p95 | 23 min and 55 min | 18 min and 28 min |

**MiniCPM5 is better by 40 points** (95% interval 20 to 60). It solved every task that Nanbeige solved, and 10 more.

**The times in this table cannot be compared,** because the machines differ. On the same laptop, over the 20 of these tasks that MiniCPM5 also
finished there, the median was 5 minutes for MiniCPM5 (build IQ3_XXS) and 18 minutes for Nanbeige.

The price is the median that [Artificial Analysis](https://artificialanalysis.ai/models/minicpm5-15b-a2-5b) compares MiniCPM5 with, used for both
models. Nobody was charged: the models ran locally. With so few tasks, only large differences between two models mean something.

**What went wrong**

| How the failed tries ended | MiniCPM5 | Nanbeige |
|---|---|---|
| The conversation filled the 16K context | 1 | 9 |
| 12,000 tokens written without finishing | 3 | 1 |
| 25 steps used up | 1 | 1 |
| A finished answer that was wrong | 1 | 5 |

In 6 of the 9 tries where Nanbeige filled its context, it was mostly with its own work: 16 to 24 steps of writing a program and correcting
it. In the other 3, a few long outputs were enough. A larger context might help it; that was not tried.

**The 5 report tasks, scored by the judge,** are not part of pass@1. A report met every point of its list in 1 of 5 tries by MiniCPM5 and in 3 of
10 by Nanbeige (two tries for each task, with a 12K context). That is too few to say which one writes better.

## What does the isolation cost?

Measured with `uv run agentyard bench` on a laptop: Intel Core i7-10750H, 16 GB of RAM, Windows 11, one kind node in Docker Desktop.

| 50 starts each, taking turns | Ready, median | Ready, p95 |
|---|---|---|
| From the warm pool | 0.06 s | 0.13 s |
| A new pod | 0.92 s | 1.71 s |

| The same work, median of 5 | runc | gVisor | |
|---|---|---|---|
| Computing in Python | 1.27 s | 1.36 s | 1.1x |
| Write, read and delete 3,000 small files | 0.18 s | 1.08 s | 6.0x |
| Start 200 programs | 0.10 s | 0.81 s | 7.7x |

runc measured against itself gives 1.0x, so the differences are not noise. For an agent they hardly matter: over 183 tries, the tool calls
took 0.1% of the time and the model the rest. Whole tries without a model (two pods, files in and out, the check) run at 48 per minute one
after the other and at 60 per minute four at a time, because a warm pool of two pods is soon empty.

## Found on the way

- **gVisor pods could use swap past their memory limit.** Kubernetes forbids swap for the container's cgroup, but gVisor runs in the
  pod's cgroup, where nothing forbids it. A pod limited to 1 GB could hold 2 GB. `cluster.py` closes this for the whole node.
- **kind's own network plugin allows everything when it cannot enforce a policy.** This happens without an error on older WSL
  kernels. So the cluster uses Calico, and `doctor` tests a blocked connection instead of trusting the configuration.

## Development

```
uv run pytest                        # no cluster and no model needed
uv run pytest tests -m cluster       # against the running cluster
uv run pytest security -m cluster    # the attacks
uv run pytest tests -m judge         # does the judge notice a planted error in each report?
```

Licence: [MIT](LICENSE).
