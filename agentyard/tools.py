"""The three things a model can do. Each happens in the sandbox, and each problem comes back as text it can react to."""

import json
import shlex

from agentyard.sandbox import Output, Sandbox, inside

TIMEOUT = 60


def _tool(name: str, description: str, required: list[str], **properties) -> dict:
    schema = {"type": "object", "properties": properties, "required": required, "additionalProperties": False}
    return {"type": "function", "function": {"name": name, "description": description, "parameters": schema}}


TEXT = {"type": "string"}
DEFINITIONS = [
    _tool(
        "run_python",
        "Run Python code in /workspace and return what it prints. Variables are not kept between calls; files are.",
        ["code"],
        code=TEXT,
    ),
    _tool("shell", f"Run a bash command in /workspace. It is stopped after {TIMEOUT} seconds.", ["command"], command=TEXT),
    _tool(
        "files",
        "Read, write or list files under /workspace. `content` is needed for write.",
        ["action", "path"],
        action={"type": "string", "enum": ["read", "write", "list"]},
        path=TEXT,
        content=TEXT,
    ),
]
_SCHEMAS = {tool["function"]["name"]: tool["function"]["parameters"] for tool in DEFINITIONS}


def call(sandbox: Sandbox, name: str, arguments: str) -> str:
    """Raises only when the sandbox itself is unusable."""
    try:
        checked = _checked(name, arguments)
        return _ACTIONS[name](sandbox, **checked)
    except (ValueError, FileNotFoundError) as e:
        return f"error: {e}"


def _checked(name: str, arguments: str) -> dict:
    if name not in _SCHEMAS:
        raise ValueError(f"there is no tool called {name}; use one of {', '.join(_SCHEMAS)}")
    try:
        given = json.loads(arguments or "{}")
    except json.JSONDecodeError as e:
        raise ValueError(f"the arguments are not valid JSON: {e}") from None
    schema = _SCHEMAS[name]
    if not isinstance(given, dict):
        raise ValueError("the arguments must be a JSON object")  # noqa: TRY004 - it is the model's mistake, like the others
    if unknown := set(given) - set(schema["properties"]):
        raise ValueError(f"unknown argument {', '.join(sorted(unknown))}")
    for key, wanted in schema["properties"].items():
        if key not in given:
            if key in schema["required"]:
                raise ValueError(f"the argument {key} is missing")
        elif not isinstance(given[key], str):
            raise ValueError(f"the argument {key} must be text")
        elif given[key] not in wanted.get("enum", [given[key]]):
            raise ValueError(f"the argument {key} must be one of {', '.join(wanted['enum'])}")
    return given


def _show(output: Output) -> str:
    end = f"[stopped after {output.seconds:.0f} s, the limit]" if output.timed_out else f"[exit code {output.exit_code}]"
    return output.text + ("\n" if output.text and not output.text.endswith("\n") else "") + end


def _python(sandbox: Sandbox, code: str) -> str:
    return _show(sandbox.run(f"python -c {shlex.quote(code)}", TIMEOUT))


def _shell(sandbox: Sandbox, command: str) -> str:
    return _show(sandbox.run(command, TIMEOUT))


def _files(sandbox: Sandbox, action: str, path: str, content: str | None = None) -> str:
    if action != "list" and inside(path) == "/":
        raise ValueError(f"{path} is a folder, not a file; use the action list")
    if action == "write":
        if content is None:
            raise ValueError("the argument content is missing")
        sandbox.write(path, content)
        return f"wrote {len(content.encode())} bytes to {path}"
    if action == "read":
        return sandbox.read(path).decode(errors="replace")
    return (
        "\n".join(f"{entry.name}{'/' if entry.type == 'directory' else f'  {entry.size} bytes'}" for entry in sandbox.list(path))
        or "(empty)"
    )


_ACTIONS = {"run_python": _python, "shell": _shell, "files": _files}
