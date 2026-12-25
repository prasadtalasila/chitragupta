"""Walk figure files and bring each one's house block up to date.

A walk takes only `*.tex` directly inside a `figures` directory: a draft's own `.tex` is not a
figure, and its listings must not be stamped. Read-only files are reported, since `os.replace` would
swap them. Symlinks are skipped, since writes would land outside the named tree.
"""

import difflib
import os
from dataclasses import dataclass
from pathlib import Path

from chitragupta.core import config
from chitragupta.core._journal_steps import write_draft_file
from chitragupta.core.figure._block import House, Region, State, classify, newer_than_install, stamp
from chitragupta.core.refusals import Conflict


@dataclass(frozen=True)
class Outcome:
    """`missing` and `stale` occur in check mode only. `detail` says why, or carries the diff."""

    path: Path
    action: str
    detail: str = ""


def figure_files(paths: list[Path]) -> list[Path]:
    """No paths means every `figures/*.tex` under the drafts directory; a named file is taken as
    given.
    """
    found: set[Path] = set()
    for path in paths or [config.DRAFTS_DIR]:
        if path.is_dir():
            found.update(p for p in path.rglob("*.tex") if p.parent.name == "figures")
        elif paths:
            found.add(path)
    return sorted(found)


def _diff(region: str, house: House, name: str) -> str:
    lines = difflib.unified_diff(
        house.text.splitlines(keepends=True),
        region.replace("\r\n", "\n").splitlines(keepends=True),
        fromfile=f"house block v{house.version}",
        tofile=name,
    )
    return "".join(lines)


def _read(path: Path) -> str | Outcome:
    if path.is_symlink():
        return Outcome(path, "skipped", "a symlink; sync the file it points to directly")
    try:
        return path.read_bytes().decode("utf-8")
    except UnicodeDecodeError:
        return Outcome(path, "skipped", "not UTF-8")
    except OSError as exc:
        return Outcome(path, "skipped", str(exc))


def _refusal(path: Path, text: str, region: Region, house: House) -> Outcome | None:
    if region.state is State.MALFORMED:
        return Outcome(path, "malformed", "markers unpaired or repeated; not touched")
    if region.state is State.MODIFIED:
        diff = _diff(text[region.start : region.end], house, path.name)
        if (region.marker_version or 0) > house.version:
            diff = newer_than_install(region, house) + "\n" + diff
        return Outcome(path, "modified", diff)
    return None


def sync_file(path: Path, house: House, *, check: bool) -> Outcome:
    """In check mode nothing is written."""
    text = _read(path)
    if isinstance(text, Outcome):
        return text
    region = classify(text, house)
    if region.state is State.CURRENT:
        return Outcome(path, "current")
    refusal = _refusal(path, text, region, house)
    if refusal is not None:
        return refusal
    new = stamp(text, house)
    if new is None:
        return Outcome(path, "no-picture", "no \\usetikzlibrary or tikzpicture to stamp above")
    if check:
        return Outcome(path, region.state.value)
    if not os.access(path, os.W_OK):
        return Outcome(path, "skipped", "read-only")
    try:
        write_draft_file("The figure sync", path, new.encode("utf-8"))
    except (OSError, Conflict) as exc:
        return Outcome(path, "skipped", str(exc))
    return Outcome(path, "stamped" if region.state is State.MISSING else "refreshed")


def run(paths: list[Path], house: House, *, check: bool) -> list[Outcome]:
    return [sync_file(path, house, check=check) for path in figure_files(paths)]
