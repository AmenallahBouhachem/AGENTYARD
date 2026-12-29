"""The loop: ask the model, run its tool calls in the sandbox, repeat until it answers or a limit is reached."""

import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from enum import StrEnum

from agentyard import tools
from agentyard.model import ContextFull, Model, ModelError, OutOfTime
from agentyard.sandbox import Sandbox, SandboxDied, SandboxError

SYSTEM = """You solve tasks in a Linux sandbox. Your files are in /workspace. There is no internet access.
Look at the files before you change anything, and check your result before you finish.
When you are done, reply with a short final answer and without a tool call."""


class Stop(StrEnum):
    FINAL = "final"
    STEP_LIMIT = "step_limit"
    TIME_LIMIT = "time_limit"
    TOKEN_LIMIT = "token_limit"
    LENGTH = "length"  # the reply was cut off, or the conversation no longer fits
    SANDBOX_KILLED = "sandbox_killed"  # by what the agent ran, so it counts as its failure
    SANDBOX_ERROR = "sandbox_error"  # ours: says nothing about the agent
    MODEL_ERROR = "model_error"  # ours too


@dataclass(frozen=True)
class Limits:
    steps: int = 25
    seconds: float = 900
    tokens: int = 400_000  # read and written, over all steps
    written: int = 12_000  # over all steps. Unlike the clock, this is the same on a slow machine


@dataclass
class Result:
    stop: Stop = Stop.STEP_LIMIT
    answer: str = ""
    detail: str = ""
    model: str = ""
    steps: int = 0
    tokens_in: int = 0
    tokens_out: int = 0
    tokens_reused: int = 0
    seconds: float = 0
    model_seconds: float = 0
    tool_seconds: float = 0


def solve(
    prompt: str, model: Model, sandbox: Sandbox, limits: Limits | None = None, log: Callable[[dict], None] = lambda event: None
) -> Result:
    result, started = Result(), time.monotonic()
    messages = [{"role": "system", "content": SYSTEM}, {"role": "user", "content": prompt}]
    log({"event": "start", "messages": list(messages)})
    try:
        _loop(messages, model, sandbox, limits or Limits(), log, result, started)
    except ContextFull as e:
        result.stop, result.detail = Stop.LENGTH, str(e)
    except OutOfTime as e:
        result.stop, result.detail = Stop.TIME_LIMIT, str(e)
    except ModelError as e:
        result.stop, result.detail = Stop.MODEL_ERROR, str(e)
    except SandboxDied as e:
        result.stop, result.detail = Stop.SANDBOX_KILLED, str(e)
    except SandboxError as e:
        result.stop, result.detail = Stop.SANDBOX_ERROR, str(e)
    result.seconds = time.monotonic() - started
    log({"event": "end", **asdict(result)})
    return result


def _loop(messages, model, sandbox, limits, log, result, started) -> None:
    """`messages` is only ever added to, so the engine can reuse what it has already read."""
    while result.steps < limits.steps:
        left = limits.seconds - (time.monotonic() - started)
        if left <= 0:
            result.stop = Stop.TIME_LIMIT
            return
        room = limits.written - result.tokens_out
        if room <= 0 or result.tokens_in + result.tokens_out >= limits.tokens:
            result.stop = Stop.TOKEN_LIMIT
            return
        reply = model.ask(messages, tools.DEFINITIONS, timeout=left, more={"max_tokens": room})
        messages.append(reply.message)
        log({"event": "reply", **asdict(reply)})
        result.steps += 1
        result.model = reply.model
        result.tokens_in += reply.tokens_in
        result.tokens_out += reply.tokens_out
        result.tokens_reused += reply.tokens_reused
        result.model_seconds += reply.seconds
        wanted = reply.message.get("tool_calls") or []
        if reply.finish == "length":
            # Its last tool call may be incomplete, so none of them run.
            result.stop = Stop.TOKEN_LIMIT if result.tokens_out >= limits.written else Stop.LENGTH
            return
        if not wanted:
            result.stop, result.answer = Stop.FINAL, reply.message.get("content") or ""
            return
        for one in wanted:
            messages.append(_use(one, sandbox, log, result))
    result.stop = Stop.STEP_LIMIT


def _use(wanted: dict, sandbox: Sandbox, log, result: Result) -> dict:
    name, arguments = wanted["function"]["name"], wanted["function"]["arguments"]
    began = time.monotonic()
    try:
        content = tools.call(sandbox, name, arguments)
    finally:
        result.tool_seconds += time.monotonic() - began
    log({"event": "tool", "name": name, "arguments": arguments, "content": content, "seconds": time.monotonic() - began})
    return {"role": "tool", "tool_call_id": wanted["id"], "content": content}
