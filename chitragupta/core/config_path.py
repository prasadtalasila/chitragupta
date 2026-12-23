"""Path containment: is a path inside `content/`, and where does one `content/` subtree's path land
under another.

`config` is imported inside the functions: `config.py` imports this module, and `isolated_config`
patches `config.CONTENT_DIR`.
"""

import os
from collections.abc import Iterable
from pathlib import Path
from chitragupta.core import events
from chitragupta.core.refusals import NotFound, OutsideProject


class OutsideContentDir(OutsideProject, RuntimeError):
    """Raised, not worked around: `content/` being the whole record of the work is what makes a
    `dossier export` complete.
    """


def resolves_inside(path: Path, root: Path) -> bool:
    """Both are resolved, so symlinks and `..` answer for where they land.
    A symlink loop is not inside anything: `realpath` stops at it on every Python version, where
    `Path.resolve()` differs. A NUL byte raises `ValueError` here, since Windows `realpath` would
    not.
    """
    if "\0" in os.fspath(path):
        raise ValueError(f"embedded null byte in {os.fspath(path)!r}")
    resolved = Path(os.path.realpath(path))
    if resolved.is_symlink():
        return False  # pragma: no cover-windows
    return resolved.is_relative_to(Path(os.path.realpath(root)))


def confined_path(value: "str | Path | None", root: Path) -> "Path | None":
    """`value` as a path, or `None`, with a note, when it does not land inside `root`.
    Ledger and bib paths are written by other tools: unconfined, `~/.ssh/id_rsa` becomes quotable
    corpus evidence. Returns rather than raises so one refused row does not stop a bulk read.
    """
    if not value:
        return None
    path = Path(value)
    try:
        if resolves_inside(path, root):
            return path
    except (OSError, ValueError):
        pass
    events.note(
        f"  WARNING refusing {value}: it does not land inside {root}. A path read "
        "out of the ledger or out of a bib `file` field names a host file, so "
        "this pipeline opens one only inside the corpus (issue 821)."
    )
    return None


def mirrored_dir(path: Path, source_root: Path, target_root: Path) -> "Path | None":
    """`target_root` carrying `path`'s own place under `source_root`, or `None` when it is not under
    it.
    The caller must still confine the result to `target_root`. One rule for drafts, renders,
    dossiers and reviews, or two `survey.md` drafts would share one report.
    """
    try:
        relative = Path(path).resolve().relative_to(Path(source_root).resolve())
    except ValueError:
        return None
    return Path(target_root) / relative.parent


def require_inside_content(path: Path, what: str = "draft") -> Path:
    from chitragupta.core import config

    if not resolves_inside(path, config.CONTENT_DIR):
        raise OutsideContentDir(
            f"{path} resolves to {Path(path).resolve()}, outside the content "
            f"directory {config.CONTENT_DIR.resolve()}. This pipeline reads and writes "
            f"only under content/, so that one directory is the whole record of "
            f"the work -- move the {what} under content/drafts/ (where the genre "
            f"skills save one, and the only place whose path is mirrored into "
            f"content/rendered/), or point [content].dir in config.toml at the "
            f"tree you are really working in."
        )
    return Path(path)


def require_files(verb: str, paths: "Iterable[str | Path]") -> None:
    """Refuses, with exit code 2, every path that names no file, before the command does any
    work.
    """
    problems = [problem for problem in (_not_a_file(verb, path) for path in paths) if problem]
    if problems:
        raise NotFound("\n".join(problems), exit_code=2)


def _not_a_file(verb: str, path: "str | Path") -> str:
    if Path(path).is_dir():
        return f"{verb}: is a directory: {path}"
    if not Path(path).exists():
        return f"{verb}: no such file: {path}"
    return ""
