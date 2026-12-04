import json
import os
import sys
import threading

from chitragupta.core import terminal_hook

DEADLINE = 5.0
HARNESSES = ("claude", "codex", "opencode")
FAILED = "chitragupta: the terminal policy hook failed ({}); refused. Run chitragupta doctor.\n"


def refuse(why: str) -> None:
    try:
        sys.stderr.write(FAILED.format(why))
        sys.stderr.flush()
    finally:
        os._exit(2)


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    timer = threading.Timer(DEADLINE, refuse, ("it reached its deadline",))
    timer.daemon = True
    timer.start()
    try:
        if len(args) != 1 or args[0] not in HARNESSES:
            raise ValueError("harness")
        out, err, code = terminal_hook.decide(args[0], json.loads(sys.stdin.read()), os.environ)
    except BaseException as exc:  # noqa: BLE001
        timer.cancel()
        sys.stderr.write(FAILED.format(type(exc).__name__))
        sys.stderr.flush()
        sys.exit(2)
    timer.cancel()
    if out:
        sys.stdout.write(out + "\n")
        sys.stdout.flush()
    if err:
        sys.stderr.write(err + "\n")
        sys.stderr.flush()
    sys.exit(code)
