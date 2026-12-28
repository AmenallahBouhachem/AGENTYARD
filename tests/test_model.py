import json

import httpx
import pytest

from agentyard import model
from agentyard.model import ContextFull, Model, ModelError, OutOfTime

GOOD = {
    "model": "small.gguf",
    "choices": [{"finish_reason": "stop", "message": {"role": "assistant", "content": "hi", "reasoning_content": "hm"}}],
    "usage": {"prompt_tokens": 12, "completion_tokens": 3},
    "timings": {"cache_n": 4},
}


def served(*replies, monkeypatch, **options):
    asked, waits = [], []
    monkeypatch.setattr(model.time, "sleep", waits.append)
    left = list(replies)

    def answer(request):
        asked.append(json.loads(request.content))
        reply = left.pop(0)
        if isinstance(reply, Exception):
            raise reply
        return reply

    return Model("http://test/v1", transport=httpx.MockTransport(answer), **options), asked, waits


def test_the_message_is_kept_as_it_came(monkeypatch):
    served_model, asked, _ = served(httpx.Response(200, json=GOOD), monkeypatch=monkeypatch, options={"temperature": 1.0})
    reply = served_model.ask([{"role": "user", "content": "hello"}], [])
    assert reply.message == GOOD["choices"][0]["message"]
    assert (reply.finish, reply.tokens_in, reply.tokens_out, reply.tokens_reused, reply.model) == ("stop", 12, 3, 4, "small.gguf")
    assert asked[0]["temperature"] == 1.0
    assert "tools" not in asked[0]


def test_a_busy_or_restarting_server_is_asked_again(monkeypatch):
    replies = (
        httpx.Response(429, headers={"Retry-After": "7"}),
        httpx.Response(502),
        httpx.ConnectError("no"),
        httpx.Response(200, json=GOOD),
    )
    served_model, asked, waits = served(*replies, monkeypatch=monkeypatch)
    assert served_model.ask([], []).message["content"] == "hi"
    assert (len(asked), waits[0]) == (4, 7)


def test_running_out_of_time_is_not_a_failure_of_the_model(monkeypatch):
    with pytest.raises(OutOfTime):
        served(httpx.ReadTimeout("slow"), monkeypatch=monkeypatch)[0].ask([], [], timeout=1)


def test_other_failures_are_reported(monkeypatch):
    full = httpx.Response(400, json={"error": {"type": "exceed_context_size_error", "message": "too long"}})
    with pytest.raises(ContextFull):
        served(full, monkeypatch=monkeypatch)[0].ask([], [])
    with pytest.raises(ModelError, match="bad template"):
        served(httpx.Response(400, json={"error": {"message": "bad template"}}), monkeypatch=monkeypatch)[0].ask([], [])
    with pytest.raises(ModelError):
        served(*[httpx.Response(503)] * 20, monkeypatch=monkeypatch)[0].ask([], [])


def test_each_model_file_has_request_settings():
    for name in ("minicpm5", "nanbeige"):
        assert "temperature" in model.request_options(name)
    with pytest.raises(ModelError):
        model.request_options("missing")
