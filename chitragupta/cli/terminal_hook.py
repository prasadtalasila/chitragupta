"""The terminal policy hook: answers one harness call, and refuses on any failure (#1332)."""

import json
import os
import sys
import threading
from collections.abc import Mapping
from pathlib import Path

DEADLINE = 5.0
HARNESSES = ("claude", "codex", "opencode")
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


def refuse(why: str) -> None:
    try:
        fail(why)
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


def main(argv: list[str] | None = None) -> None:
    args = sys.argv[1:] if argv is None else argv
    timer = threading.Timer(DEADLINE, refuse, ("it reached its deadline",))
    timer.daemon = True
    timer.start()
    try:
        root = chosen_root(args, os.environ)
        if root is not None:
            os.environ["CHITRAGUPTA_PROJECT"] = str(root)
        from chitragupta.core import terminal_hook

        out, err, code = terminal_hook.decide(args[0], json.loads(sys.stdin.read()), os.environ)
        if out:
            sys.stdout.write(out + "\n")
            sys.stdout.flush()
        if err:
            sys.stderr.write(err + "\n")
            sys.stderr.flush()
    except BaseException as exc:  # noqa: BLE001
        timer.cancel()
        try:
            if isinstance(exc, OtherProject):
                sys.stderr.write(ELSEWHERE.format(exc))
                sys.stderr.flush()
            else:
                fail(type(exc).__name__)
        finally:
            sys.exit(2)
    timer.cancel()
    sys.exit(code)
