"""Whether each file of a backup can go where `restore` puts it: looked at before the first is
written, since one that fails part-way leaves half a backup in place.
"""

import errno
import os
import stat
import tarfile
from collections.abc import Iterable
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft.dossier_files import DossierError, draft_relpath
from chitragupta.core.printable import printable


def _refused(path: str, why: str) -> DossierError:
    inside = os.path.relpath(path, config.CONTENT_DIR)
    shown = printable(Path(draft_relpath(config.CONTENT_DIR), inside).as_posix())
    return DossierError(f"{shown} {why}. Nothing was restored.")


def _refuse_link_out(path: str) -> None:
    if not config.resolves_inside(Path(path), config.CONTENT_DIR):
        content = draft_relpath(config.CONTENT_DIR)
        raise _refused(path, f"leads out of {content} through a link")


def _check_above(names: list[str], here: set[str]) -> None:
    """Down from content/ to the first folder that is not here: nothing below it can be in the way.
    `here` keeps only folders that exist, never a name that only the archive has.
    """
    folder = str(config.CONTENT_DIR)
    for name in ("", *names):
        folder = os.path.join(folder, name) if name else folder
        if folder in here:
            continue
        if not os.path.lexists(folder):
            return
        # What is above it was looked at, so only a link can lead out. To resolve each folder would
        # look at all those above it again.
        if os.path.isjunction(folder) or not stat.S_ISDIR(os.lstat(folder).st_mode):
            if not os.path.isdir(folder):
                raise _refused(folder, "is a file here, and a folder in the backup")
            _refuse_link_out(folder)
        here.add(folder)


def _kind_here(target: str) -> int | None:
    try:
        return os.stat(target).st_mode
    except FileNotFoundError:
        return None
    except OSError as error:
        if error.errno != errno.ENAMETOOLONG:
            raise
        raise _refused(target, "is too long a path for this disk") from error


def refuse_blocked(members: Iterable[tarfile.TarInfo]) -> None:
    folders: set[str] = set()
    for member in members:
        _check_above(member.name.split("/")[:-1], folders)
        target = os.path.join(config.CONTENT_DIR, member.name)
        here = _kind_here(target)
        if os.path.islink(target):
            _refuse_link_out(target)
        if here is None or stat.S_ISDIR(here) == member.isdir():
            continue
        is_here, sent = ("folder", "file") if member.isfile() else ("file", "folder")
        raise _refused(target, f"is a {is_here} here, and a {sent} in the backup")
