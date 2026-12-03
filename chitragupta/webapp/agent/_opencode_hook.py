"""The webapp plugin's hook: OpenCode's `tool.execute.before` runs it under
`python -I`, with the package's directory appended to `sys.path`, and
`{tool, args}` on stdin, and it prints
`{"deny": <bool>, "message": <str>}`. It builds the call's actions as the
server does, and denies what `decide_all` denies; *ask* and *allow* pass,
for the channel to ask. Any exception, and its deadline, exit 2, which the
plugin reads as a refusal. Imports `core/policy/` and the actions only."""

import json
import os
import sys
import threading
from pathlib import Path

from chitragupta.core.policy import scope
from chitragupta.core.policy.actions import Layout
from chitragupta.core.policy.several import decide_all
from chitragupta.webapp.agent import _opencode_actions

DEADLINE = 5.0
LAYOUT_SUFFIX = ".layout.json"
_PATHS = (
    "root",
    "content",
    "papers",
    "bib",
    "ledger",
    "scope_dir",
    "drafts",
    "dossiers",
    "rendered",
    "review",
    "runtime_dir",
)
_OPTIONAL = ("codex_home", "home", "opencode_home")
_DIRS = ("codex_dirs", "opencode_dirs")


def layout_document(layout: Layout) -> dict:
    """What the server writes beside the scope file for this hook to read."""
    document: dict = {name: str(getattr(layout, name)) for name in _PATHS}
    for name in _OPTIONAL:
        value = getattr(layout, name)
        document[name] = None if value is None else str(value)
    for name in _DIRS:
        document[name] = [str(path) for path in getattr(layout, name)]
    return document


def read_layout(document: dict) -> Layout:
    paths = {name: Path(document[name]) for name in _PATHS}
    optional = {n: None if document[n] is None else Path(document[n]) for n in _OPTIONAL}
    dirs = {name: tuple(Path(path) for path in document[name]) for name in _DIRS}
    return Layout(**paths, **optional, **dirs)


def answer(call: dict, scope_file: str) -> dict:
    layout = read_layout(json.loads(Path(scope_file + LAYOUT_SUFFIX).read_text(encoding="utf-8")))
    found = _opencode_actions.actions(call["tool"], call["args"], layout.root, layout=layout)
    if isinstance(found, _opencode_actions.Refused):
        return {"deny": True, "message": found.message}
    decided = decide_all(found, scope.load(), layout)
    if decided.verdict == "deny":
        return {"deny": True, "message": decided.message}
    return {"deny": False}


def refuse(why: str) -> None:
    try:
        sys.stderr.write(f"chitragupta webapp: the policy hook failed ({why}); refused.\n")
        sys.stderr.flush()
    finally:
        os._exit(2)


def main(deadline: float = DEADLINE) -> None:
    timer = threading.Timer(deadline, refuse, ("it reached its deadline",))
    timer.daemon = True
    timer.start()
    try:
        # Unset, `scope.load()` would read no scope at all: refuse instead.
        scope_file = os.environ[scope.VARIABLE]
        call = json.loads(sys.stdin.read())
        sys.stdout.write(json.dumps(answer(call, scope_file)) + "\n")
        sys.stdout.flush()
    except BaseException as exc:  # noqa: BLE001
        refuse(type(exc).__name__)
    finally:
        timer.cancel()


if __name__ == "__main__":
    main()
