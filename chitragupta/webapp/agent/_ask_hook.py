"""The webapp session's `PreToolUse` hook: it answers *ask* for every call,
so each one reaches the server's `decide`. It holds no logic and imports no
chitragupta module; any exception, and its deadline, exit 2, which blocks
the call. Claude Code runs it as `python -I -S _ask_hook.py`."""

import json
import os
import sys
import threading

DEADLINE = 5.0
ASK = {
    "hookSpecificOutput": {
        "hookEventName": "PreToolUse",
        "permissionDecision": "ask",
        "permissionDecisionReason": "The chitragupta webapp decides every call.",
    }
}


def refuse(why: str) -> None:
    # The model sees only stderr; with none it reads "No stderr output".
    try:
        sys.stderr.write(f"chitragupta webapp: the approval hook failed ({why}); refused.\n")
        sys.stderr.flush()
    finally:
        os._exit(2)


def main(deadline: float = DEADLINE) -> None:
    timer = threading.Timer(deadline, refuse, ("it reached its deadline",))
    timer.daemon = True
    timer.start()
    try:
        sys.stdin.read()
        sys.stdout.write(json.dumps(ASK) + "\n")
        sys.stdout.flush()
    except BaseException as exc:  # noqa: BLE001
        refuse(type(exc).__name__)
    finally:
        timer.cancel()


if __name__ == "__main__":
    main()
