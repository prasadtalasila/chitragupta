"""The times restored files get. A report or render counts as current while it is no older than its
draft, so a text that is new here must not come back with its old time.
"""

import glob
import tarfile
import time
from dataclasses import dataclass
from pathlib import Path, PurePosixPath

from chitragupta.core import config
from chitragupta.core.draft.dossier import _archive_authorship
from chitragupta.core.draft.dossier_files import EVIDENCE_MD, SECTIONS_MD
from chitragupta.core.draft.dossier._archive_match import match_target

FIGURES = "figures"
_STEP = 1e-6  # Seconds: keeps the order of the backup's reports.


def _left_here(member: tarfile.TarInfo, draft: PurePosixPath) -> bool:
    """Reports or renders of a draft that is gone: they may be of another text."""
    if not _archive_authorship.a_draft(draft) or (config.CONTENT_DIR / member.name).exists():
        return False
    pattern = f"{glob.escape(draft.stem)}.*"
    folders = (Path(root, draft.parent) for root in (config.REVIEW_DIR, config.RENDERED_DIR))
    return any(next(folder.glob(pattern), None) is not None for folder in folders)


# What a text, report or render is compared with: a kind, and a draft or its `figures/` folder.
Key = tuple[str, PurePosixPath]


def _source_key(root: str, path: PurePosixPath) -> Key | None:
    if root == "dossiers":
        return ("notes", path.parent) if path.name in (EVIDENCE_MD, SECTIONS_MD) else None
    if root != "drafts":
        return None
    if path.parent.name == FIGURES:
        return "figures", path.parent
    return ("text", path.with_suffix("")) if _archive_authorship.a_draft(path) else None


def _made_from(root: str, path: PurePosixPath) -> tuple[Key, ...]:
    """The keys of what a report or render is dated by."""
    if root == "review":
        stem = path.with_suffix("")  # `<stem>.<kind>.<format>`, of any kind.
        draft = stem.with_suffix("")
        figures = ("figures", draft.parent / FIGURES)
        return (("text", draft), figures) if stem.suffix == ".figure" else (("text", draft),)
    if root == "rendered":
        appendix = match_target(root, path)
        if appendix != path:
            return ("text", appendix), ("notes", appendix)
        return (("text", path.with_suffix("")),)
    return ()


@dataclass
class _File:
    member: tarfile.TarInfo
    root: str
    path: PurePosixPath
    # The time it has here, and None where it is new.
    here: float | None
    changed: bool


def _files(members: list[tarfile.TarInfo], changed: set[str]) -> list[_File]:
    found = []
    for member in members:
        if member.isfile():
            root, rest = member.name.split("/", 1)
            live = config.CONTENT_DIR / member.name
            here = live.stat().st_mtime if live.exists() else None
            found.append(_File(member, root, PurePosixPath(rest), here, member.name in changed))
    return found


@dataclass
class _Dates:
    """Of the sources with one key: the newest time in the backup, the newest after the restore,
    and whether one of them comes back with other bytes than were here.
    """

    sent: float
    after: float
    renewed: bool


def _date_sources(files: list[_File]) -> dict[Key, _Dates]:
    now = time.time()
    found: dict[Key, _Dates] = {}
    for file in files:
        key, was = _source_key(file.root, file.path), file.member.mtime
        if key is None:
            continue
        renewed = file.changed or _left_here(file.member, file.path)
        after = max(now, file.here or 0) if renewed else was if file.here is None else file.here
        file.member.mtime = after
        dates = found.setdefault(key, _Dates(was, after, renewed))
        dates.sent, dates.after = max(dates.sent, was), max(dates.after, after)
        dates.renewed |= renewed
    return found


def renew(members: list[tarfile.TarInfo], changed: set[str]) -> set[str]:
    """Sets the time each file will be given, and returns those to leave as they are. `changed`:
    those here with other bytes. No file gets an older time than it has, but for a report or render
    the backup had as stale: the backup's own stay as they were beside its text.
    """
    files = _files(members, changed)
    sources = _date_sources(files)
    order = {when: rank for rank, when in enumerate(sorted({each.member.mtime for each in files}))}
    kept = set()
    for file in files:
        member, was, keys = file.member, file.member.mtime, _made_from(file.root, file.path)
        beside = [sources[key] for key in keys if key in sources]
        due = max((each.after for each in beside), default=was)
        current = all(was >= each.sent for each in beside)
        if not current:
            member.mtime = min(was, due - _STEP)
        elif was < due:
            member.mtime = due + (order[was] + 1) * _STEP
        elif not keys:
            member.mtime = max(was, file.here or 0)
        # One that is the same here is dated anew only where its text comes back to it.
        back = current and any(each.renewed for each in beside)
        if file.here is not None and not file.changed and not back:
            kept.add(member.name)
    return kept
