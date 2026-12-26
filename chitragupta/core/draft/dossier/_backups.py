"""`dossier backups`: the backup files in the project folder, and what each one holds."""

import os
import re
import stat
import tarfile
import zlib
from datetime import datetime
from pathlib import Path, PurePosixPath
from typing import TypedDict

from chitragupta.core import config, results
from chitragupta.core.draft.dossier import (
    DossierError,
    _archive_authorship,
    dossier_dir,
    draft_name,
)
from chitragupta.core.draft.dossier._archive_checks import checked_members
from chitragupta.core.draft.dossier._archive_name import names_a_backup
from chitragupta.core.draft.dossier._archive_version import VERSION_HEADER
from chitragupta.core.draft.dossier._versions import SNAPSHOT_JSON, VERSIONS_DIR
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.refusals import NotFound

# As `Snapshot.ref` writes it.
_VERSION = re.compile(r"(?!000)[0-9]{3}|[1-9][0-9]{3,8}")
_VERSION_FOLDER = re.compile(
    rf"dossiers/(.+)/{VERSIONS_DIR}/[0-9]{{3,}}(?:-[^/]*)?/{re.escape(SNAPSHOT_JSON)}"
)
_CHUNK = 1 << 20
_UNREADABLE = (OSError, EOFError, zlib.error, tarfile.TarError, ValueError)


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


def _names(path: Path) -> tuple[list[str], str]:
    """The archive's file names and its version header. Extracts nothing."""
    with tarfile.open(path, "r:gz") as tar:
        names = [
            PurePosixPath(member.name).as_posix()
            for member in checked_members(tar)
            if member.isfile()
        ]
        # The names alone do not show damage after the last of them: gzip checks its sum at the end.
        while tar.fileobj.read(_CHUNK):
            pass
        "".join(names).encode()  # A name that is no text could not be shown or sent.
        return names, tar.pax_headers.get(VERSION_HEADER, "")


def _drafts(names: list[str]) -> list[str]:
    """Each once: a draft may be there as both `.md` and `.tex`."""
    paths = [
        PurePosixPath(name).relative_to("drafts") for name in names if name.startswith("drafts/")
    ]
    return sorted(
        {path.with_suffix("").as_posix() for path in paths if _archive_authorship.a_draft(path)}
    )


def _counted(count: int) -> str:
    return "no drafts" if not count else f"{count} draft{'s' if count > 1 else ''}"


def _holds(drafts: list[str], version: str | None, versioned: set[str], name: str | None) -> str:
    if version:
        return f"version {version} only"
    if name is None:
        return _counted(len(drafts))
    others = len(drafts) - 1
    if others:
        return f"this draft and {others} other{'s' if others > 1 else ''}"
    return "the draft and all its versions" if name in versioned else "the draft"


def _entry(path: Path, facts: os.stat_result, name: str | None) -> BackupEntry | None:
    """None when the file has gone since it was found."""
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
        names, header = _names(path)
    except FileNotFoundError:
        return None
    except (RecursionError, MemoryError):
        problem = "It cannot be read: its headers are nested too deeply or need too much memory."
        return {**entry, "problem": problem}
    except DossierError as unsafe:
        return {**entry, "problem": str(unsafe)}
    except _UNREADABLE as error:
        # An OSError's own text names the full path.
        return {
            **entry,
            "problem": f"It cannot be read: {getattr(error, 'strerror', None) or error}",
        }
    drafts = _drafts(names)
    versioned = {found[1] for each in names if (found := _VERSION_FOLDER.fullmatch(each))}
    # The header is believed only where the names bear it out.
    alone = len(drafts) == 1 and not versioned
    version = header if alone and _VERSION.fullmatch(header) else None
    holds = _holds(drafts, version, versioned, name)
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
        backups=[
            entry
            for entry in entries
            if entry and (name is None or entry["problem"] or name in entry["drafts"])
        ],
    )
