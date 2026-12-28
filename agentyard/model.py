"""Any model behind an OpenAI-compatible address: TierServe on the laptop, llama-server in CI."""

import time
import tomllib
from dataclasses import dataclass
from pathlib import Path

import httpx

TRIES = 6


class ModelError(Exception):
    """The model gave no usable reply."""


class ContextFull(ModelError):
    """The conversation no longer fits."""


class OutOfTime(ModelError):
    """The model was still writing when the time for the whole task was over."""


@dataclass(frozen=True)
class Reply:
    message: dict  # exactly as received, because it is sent back in the next request
    finish: str
    tokens_in: int
    tokens_out: int
    model: str
    seconds: float
    tokens_reused: int = 0  # part of tokens_in that the engine did not have to read again


def request_options(name: str) -> dict:
    """What to send with every request to this model: the [request] table of its file in models/."""
    path = Path(__file__).parents[1] / "models" / f"{name}.toml"
    if not path.exists():
        raise ModelError(f"there is no {path}")
    return tomllib.loads(path.read_text(encoding="utf-8")).get("request", {})


class Model:
    def __init__(self, url: str, name: str = "default", options: dict | None = None, transport=None):
        self._url, self._name, self._options = url.rstrip("/"), name, options or {}
        self._http = httpx.Client(transport=transport, trust_env=False)

    def ask(self, messages: list[dict], tools: list[dict], timeout: float = 600, more: dict | None = None) -> Reply:
        request = {"model": self._name, "messages": messages, **self._options, **(more or {})} | ({"tools": tools} if tools else {})
        started = time.monotonic()
        answer = self._send(request, timeout)
        choice, usage = answer["choices"][0], answer.get("usage", {})
        return Reply(
            message=choice["message"],
            finish=choice["finish_reason"],
            tokens_in=usage.get("prompt_tokens", 0),
            tokens_out=usage.get("completion_tokens", 0),
            model=answer.get("model", "unknown"),
            seconds=time.monotonic() - started,
            tokens_reused=answer.get("timings", {}).get("cache_n", 0),
        )

    def _send(self, request: dict, timeout: float) -> dict:
        """Wait while the server is busy or its engine restarts. Nothing has happened in the sandbox yet, so asking again is safe."""
        for attempt in range(1, TRIES + 1):
            try:
                reply = self._http.post(self._url + "/chat/completions", json=request, timeout=httpx.Timeout(timeout, connect=5))
            except httpx.TimeoutException as e:
                raise OutOfTime(f"no reply within {timeout:.0f} s") from e
            except httpx.TransportError as e:
                problem, wait = str(e) or type(e).__name__, 2 * attempt
            else:
                if reply.is_success:
                    return reply.json()
                problem, kind = _explain(reply)
                if "context" in kind:
                    raise ContextFull(problem)
                if reply.status_code != 429 and reply.status_code < 500:
                    raise ModelError(problem)
                wait = float(reply.headers.get("Retry-After", 2 * attempt))
            if attempt < TRIES:
                time.sleep(wait)
        raise ModelError(f"still failing after {TRIES} tries: {problem}")


def _explain(reply: httpx.Response) -> tuple[str, str]:
    try:
        error = reply.json()["error"]
        return error.get("message", "unknown error"), str(error.get("type", ""))
    except (ValueError, KeyError, TypeError, AttributeError):
        return f"HTTP {reply.status_code}", ""
