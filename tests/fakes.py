"""A model that follows a script and a sandbox that remembers what it was asked."""

import json

from agentyard.model import Reply
from agentyard.sandbox import Output


def says(text, finish="stop", tokens=(100, 10)):
    return Reply({"role": "assistant", "content": text}, finish, *tokens, model="fake", seconds=0.5)


def calls(*wanted, text=None, finish="tool_calls", tokens=(100, 10)):
    asked = [
        {"id": f"call-{i}", "type": "function", "function": {"name": n, "arguments": a if isinstance(a, str) else json.dumps(a)}}
        for i, (n, a) in enumerate(wanted)
    ]
    return Reply(
        {"role": "assistant", "content": text, "reasoning_content": "hm", "tool_calls": asked}, finish, *tokens, model="fake", seconds=0.5
    )


class FakeModel:
    def __init__(self, *replies):
        self.replies, self.seen, self.room = list(replies), [], []

    def ask(self, messages, tools, timeout=None, more=None):
        self.seen.append(json.loads(json.dumps(messages)))
        self.room.append((more or {}).get("max_tokens"))
        reply = self.replies.pop(0) if len(self.replies) > 1 else self.replies[0]  # the last one repeats
        if isinstance(reply, Exception):
            raise reply
        return reply


class FakeSandbox:
    def __init__(self, *outputs):
        self.outputs, self.commands, self.files = list(outputs), [], {}

    def run(self, command, timeout=60):
        self.commands.append(command)
        output = self.outputs.pop(0) if self.outputs else Output("", 0, False, 0.1)
        if isinstance(output, Exception):
            raise output
        return output

    def read(self, path, limit=0):
        return self.files[path]

    def write(self, path, content):
        self.files[path] = content.encode()
