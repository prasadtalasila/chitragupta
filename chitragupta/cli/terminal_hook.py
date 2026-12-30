"""The terminal policy hook: answers one harness call, and refuses on any failure (#1332)."""

import json
import os
import sys
import threading
import time
import traceback
from collections.abc import Mapping
from pathlib import Path

DEADLINE = 5.0
LOG_WAIT = 0.5
HARNESSES = ("claude", "codex", "opencode")
RAN = "ran"
MARKER = "config.toml"
FAILED = "chitragupta: the terminal policy hook failed ({}); refused. Run chitragupta doctor.\n"
ELSEWHERE = (
    "chitragupta: the terminal policy hook names another project's root ({}); refused. "
    "Run chitragupta init in this project.\n"
)


class OtherProject(Exception):
    pass


def fail(why: str) -> None:
    sys.stderr.write(FAILED.format(why))
    sys.stderr.flush()


# Never raises: a failure is refused whether or not it can be logged.
def log_failure(harness: str, error: str, trace: str, started: float) -> None:
    try:
        root = os.environ.get("CHITRAGUPTA_PROJECT")
        if not root:
            return
        from chitragupta.core import security_log

        event = {
            "event": "hook_failed",
            "id": None,
            "harness": harness,
            "error": error,
            "traceback": trace[-security_log.MAX_FIELD :],
            "ms": round((time.monotonic() - started) * 1000),
        }
        security_log.write(Path(root), event)
    except BaseException:  # noqa: BLE001
        pass


def _main_stack() -> str:
    frame = sys._current_frames().get(threading.main_thread().ident)
    return "".join(traceback.format_stack(frame)) if frame is not None else ""


# The refusal is written first and the exit never waits on the log longer than LOG_WAIT: Claude
# Code and Codex treat a hook timeout as a pass.
def refuse(why: str, harness: str = "", started: float | None = None) -> None:
    try:
        fail(why)
        if started is not None:
            logger = threading.Thread(
                target=lambda: log_failure(harness, why, _main_stack(), started), daemon=True
            )
            logger.start()
            logger.join(LOG_WAIT)
    finally:
        os._exit(2)


def _project(path: str) -> Path | None:
    named = Path(path)
    return named if named.is_absolute() and (named / MARKER).is_file() else None


# Inside the root, with no project of its own on the way: a copy nested in
# the root carries its own config.toml.
def _inside(path: str, root: Path) -> bool:
    real, top = Path(os.path.realpath(path)), Path(os.path.realpath(root))
    folded = Path(os.path.normcase(real))
    if not folded.is_relative_to(Path(os.path.normcase(top))):
        return False
    nested = real.relative_to(top).parts
    return not any(
        (top.joinpath(*nested[:at]) / MARKER).is_file() for at in range(1, len(nested) + 1)
    )


# A copied project keeps the original's --root: judging it there would guard the wrong tree.
def _same_project(harness: str, root: Path, environ: Mapping[str, str]) -> None:
    named = environ.get("CLAUDE_PROJECT_DIR") if harness == "claude" else None
    if not _inside(os.getcwd(), root) or (named and not _inside(named, root)):
        raise OtherProject(str(root))


def chosen_root(args: list[str], environ: Mapping[str, str]) -> Path | None:
    if not args or args[0] not in HARNESSES:
        raise ValueError("harness")
    if len(args) == 3 and args[1] == "--root":
        root = _project(args[2])
        if root is None:
            raise ValueError("root")
        _same_project(args[0], root, environ)
        return root
    if len(args) != 1:
        raise ValueError("arguments")
    if args[0] == "claude" and environ.get("CLAUDE_PROJECT_DIR"):
        return _project(environ["CLAUDE_PROJECT_DIR"])
    return None


# The harness writes UTF-8 and Windows reads text in its code page, where a name or a curly quote
# becomes other letters, which the policy would judge.
def _call() -> dict:
    return json.loads(sys.stdin.buffer.read())


def _answer(args: list[str]) -> int:
    root = chosen_root(args, os.environ)
    if root is not None:
        os.environ["CHITRAGUPTA_PROJECT"] = str(root)
    from chitragupta.core import terminal_hook

    out, err, code = terminal_hook.decide(args[0], _call(), os.environ)
    for stream, text in ((sys.stdout, out), (sys.stderr, err)):
        if text:
            stream.write(text + "\n")
            stream.flush()
    return code


# After the tool ran, so it never blocks and always exits 0.
def ran(args: list[str]) -> None:
    try:
        root = chosen_root(args, os.environ)
        if root is not None:
            os.environ["CHITRAGUPTA_PROJECT"] = str(root)
        from chitragupta.core import terminal_hook

        terminal_hook.ran(args[0], _call(), os.environ)
    except BaseException:  # noqa: BLE001
        pass
    sys.exit(0)


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    if args[:1] == [RAN]:
        ran(args[1:])
    started = time.monotonic()
    harness = args[0] if args else ""
    timer = threading.Timer(DEADLINE, refuse, ("it reached its deadline", harness, started))
    timer.daemon = True
    timer.start()
    try:
        code = _answer(args)
    except BaseException as exc:  # noqa: BLE001
        timer.cancel()
        try:
            if isinstance(exc, OtherProject):
                sys.stderr.write(ELSEWHERE.format(exc))
                sys.stderr.flush()
            else:
                log_failure(harness, type(exc).__name__, traceback.format_exc(), started)
                fail(type(exc).__name__)
        finally:
            sys.exit(2)
    timer.cancel()
    sys.exit(code)
