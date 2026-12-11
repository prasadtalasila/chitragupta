#!/usr/bin/env python3
"""End-of-turn hook: append the session's running token total to content/tokens.jsonl.

Advisory class (docs/HOOKS.md). A Stop hook's stdout and exit status can
carry a decision, so this writes nothing to either stream and exits 0
whatever happens, including when `chitragupta` cannot be imported.
"""

import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent.parent
HARNESSES = ("claude-code", "codex", "opencode")


def record(text: str, argv: list[str], root: Path, environ) -> None:
    payload = json.loads(text)
    if not isinstance(payload, dict):
        return
    harness = argv[1] if len(argv) > 1 else payload.get("harness")
    session = payload.get("session_id")
    if harness not in HARNESSES or not session:
        return
    environ.setdefault("CHITRAGUPTA_PROJECT", str(root))
    # Appended, as session_start_hook.py does: an installed package wins.
    if str(root) not in sys.path:
        sys.path.append(str(root))
    from chitragupta import tokens  # pylint: disable=import-outside-toplevel,no-name-in-module

    tokens.checkpoint(harness, str(session), payload.get("transcript_path"), root)


def main() -> int:
    try:
        record(sys.stdin.read(), sys.argv, ROOT, os.environ)
    except BaseException:  # noqa: BLE001  # pylint: disable=broad-exception-caught
        pass
    return 0


if __name__ == "__main__":
    _NULL = os.open(os.devnull, os.O_WRONLY)
    os.dup2(_NULL, 1)
    os.dup2(_NULL, 2)
    raise SystemExit(main())
