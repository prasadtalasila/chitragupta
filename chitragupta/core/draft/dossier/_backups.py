"""`dossier backups`: the backup files in the project folder, and what each one holds."""

import os
import re
import stat
import time
from collections.abc import Callable
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import TypedDict

from chitragupta.core import config, results
from chitragupta.core.draft.dossier import (
    DossierError,
    dossier_dir,
    draft_name,
)
from chitragupta.core.draft.dossier._archive_checks import (
    UNREADABLE,
    file_names,
    why_unreadable,
)
from chitragupta.core.draft.dossier._archive_name import names_a_backup
from chitragupta.core.draft.dossier._archive_saved import dossiers_in, drafts_in, listed
from chitragupta.core.draft.dossier._archive_version import VERSION_HEADER
from chitragupta.core.draft.dossier._versions import SNAPSHOT_JSON, VERSIONS_DIR
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.printable import printable
from chitragupta.core.refusals import NotFound

# As `Snapshot.ref` writes it.
_VERSION = re.compile(r"(?!000)[0-9]{3}|[1-9][0-9]{3,8}")
_VERSION_FOLDER = re.compile(
    rf"dossiers/((?s:.+))/{VERSIONS_DIR}/[0-9]{{3,}}(?:-[^/]*)?/{re.escape(SNAPSHOT_JSON)}"
)
# Whatever shape a file someone sent has, one that is kept was checked within this many seconds.
_IN_TIME = 60
_SLOW = (
    f"This file took more than {_IN_TIME} seconds to check, so it was not kept. In a terminal, "
    "`draft dossier restore` has no time limit."
)


class BackupEntry(TypedDict):
    archive: str
    size: int
    made_at: str
    drafts: list[str]
    version: str | None
    holds: str
    problem: str | None


class DossierBackupsPayload(Envelope, results.Noted):
    name: str | None
    backups: list[BackupEntry]


def _counted(count: int, what: str) -> str:
    return f"{count} {what}{'s' if count > 1 else ''}"


def _holds(
    drafts: list[str],
    dossiers: list[str],
    version: str | None,
    versioned: set[str],
    others: list[str],
    name: str | None,
) -> str:
    if version:
        return f"version {version} only"
    if not drafts:
        of = [f"files of {_counted(len(dossiers), 'dossier')}"] if dossiers else []
        other = [_counted(len(others), "other file")] if others else []
        return ", ".join(["no drafts", *of, *other])
    if name is None:
        return _counted(len(drafts), "draft")
    if name not in drafts:
        return f"this draft's dossier and {_counted(len(drafts), 'draft')}"
    more = len(drafts) - 1
    if more:
        return f"this draft and {_counted(more, 'other')}"
    return "the draft and all its versions" if name in versioned else "the draft"


def _others(names: list[str], name: str | None) -> list[str]:
    """What a backup of no draft holds beside dossiers, as one saved before a restore may. With
    `name`: the reports of that draft and the files in the `figures/` beside it.
    """
    found = [each for each in names if each.startswith(("drafts/", "review/"))]
    if name is None:
        return found
    beside = f"drafts/{PurePosixPath(name).parent / 'figures'}/"
    report = f"review/{name}."
    return [each for each in found if each.startswith((beside, report))]


def _entry(path: Path, facts: os.stat_result, name: str | None) -> BackupEntry | None:
    """None when the file has gone since it was found, or holds nothing of `name`."""
    # A file's name need not be text, and one that is not can be neither sent nor given back.
    shown = os.fsencode(path.name).decode("utf-8", "backslashreplace")
    entry = BackupEntry(
        archive=shown,
        size=facts.st_size,
        made_at=datetime.fromtimestamp(facts.st_mtime).isoformat(timespec="seconds"),
        drafts=[],
        version=None,
        holds="",
        problem=None,
    )
    if shown != path.name:
        problem = "Its file name is not valid UTF-8 text. Rename the file to use it."
        return {**entry, "problem": problem}
    try:
        names, headers = file_names(path)
    except FileNotFoundError:
        return None
    except DossierError as unsafe:
        return {**entry, "problem": str(unsafe)}
    except UNREADABLE as error:
        return {**entry, "problem": f"It cannot be read: {why_unreadable(error)}"}
    drafts, dossiers = drafts_in(names), dossiers_in(names)
    mine = drafts + dossiers
    if name is not None and name not in mine and (mine or not _others(names, name)):
        return None
    versioned = {found[1] for each in names if (found := _VERSION_FOLDER.fullmatch(each))}
    header = headers.get(VERSION_HEADER, "")
    # The header is believed only where the names bear it out.
    alone = len(drafts) == 1 and not versioned
    version = header if alone and _VERSION.fullmatch(header) else None
    holds = _holds(drafts, dossiers, version, versioned, _others(names, None), name)
    return {**entry, "drafts": drafts, "version": version, "holds": holds}


def _found() -> list[tuple[Path, os.stat_result]]:
    """Newest first. In the root only, where `restore` takes them from; never through a link."""
    found = []
    for path in config.PROJECT_ROOT.iterdir():
        if not names_a_backup(path.name):
            continue
        try:
            facts = path.lstat()
        except FileNotFoundError:
            continue
        if stat.S_ISREG(facts.st_mode):
            found.append((path, facts))
    return sorted(found, key=lambda each: (each[1].st_mtime_ns, each[0].name), reverse=True)


def check_upload(
    archive: str, draft: str | None, *, clock: Callable[[], float] = time.monotonic
) -> None:
    """Refuses a file sent from the author's computer that is no backup, or that lacks `draft`."""
    end = clock() + _IN_TIME

    def tick() -> None:
        if clock() > end:
            raise DossierError(_SLOW)

    try:
        names = file_names(Path(archive), check_log=True, tick=tick)[0]
    except UNREADABLE as error:
        raise DossierError(
            f"This file cannot be read as a backup: {why_unreadable(error)}"
        ) from error
    drafts = sorted({*drafts_in(names), *dossiers_in(names)})
    tick()
    name = None if draft is None else draft_name(Path(draft))
    if not drafts:
        if not _others(names, None):
            raise DossierError("This backup holds no drafts.")
        if not _others(names, name):
            raise DossierError(f"This backup holds nothing of {name}.")
    elif name is not None and name not in drafts:
        held = listed([printable(each) for each in drafts])
        raise DossierError(f"This backup does not hold {name}. It holds: {held}.")


BACKUPS = Invocation("draft dossier backups", Positional("draft", kind="path"), slow=True)


@results.command(BACKUPS)
def build_dossier_backups(draft: str | None = None) -> DossierBackupsPayload:
    """With a draft, only the backups that hold it, and those that cannot be read."""
    name = None
    if draft is not None:
        if not Path(draft).is_file():
            raise NotFound(f"No such draft: {draft}")
        dossier_dir(Path(draft))  # Refuses a file outside the drafts folder.
        name = draft_name(Path(draft))
    entries = [_entry(path, facts, name) for path, facts in _found()]
    return DossierBackupsPayload(
        name=name,
        backups=[entry for entry in entries if entry],
    )
