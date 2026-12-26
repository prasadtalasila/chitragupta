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
from chitragupta.core.draft.dossier import DossierError, draft_relpath


def _refused(path: Path, why: str) -> DossierError:
    inside = os.path.relpath(path, config.CONTENT_DIR)
    shown = Path(draft_relpath(config.CONTENT_DIR), inside).as_posix()
    return DossierError(f"{shown} {why}. Nothing was restored.")


def _refuse_link_out(path: Path) -> None:
    if not config.resolves_inside(path, config.CONTENT_DIR):
        content = draft_relpath(config.CONTENT_DIR)
        raise _refused(path, f"leads out of {content} through a link")


def _check_above(folder: Path, checked: set[Path]) -> None:
    """The nearest thing that exists from `folder` up must be a folder inside content/."""
    while folder not in checked and not os.path.lexists(folder):
        checked.add(folder)
        folder = folder.parent
    if folder in checked:
        return
    checked.add(folder)
    if not os.path.isdir(folder):
        raise _refused(folder, "is a file here, and a folder in the backup")
    if folder.is_relative_to(config.CONTENT_DIR):
        _refuse_link_out(folder)


def _kind_here(target: Path) -> int | None:
    try:
        return target.stat().st_mode
    except FileNotFoundError:
        return None
    except OSError as error:
        if error.errno != errno.ENAMETOOLONG:
            raise
        raise _refused(target, "is too long a path for this disk") from error


def refuse_blocked(members: Iterable[tarfile.TarInfo]) -> None:
    checked: set[Path] = set()
    for member in members:
        target = config.CONTENT_DIR / member.name
        _check_above(target.parent, checked)
        here = _kind_here(target)
        if target.is_symlink():
            _refuse_link_out(target)
        if here is None or stat.S_ISDIR(here) == member.isdir():
            continue
        is_here, sent = ("folder", "file") if member.isfile() else ("file", "folder")
        raise _refused(target, f"is a {is_here} here, and a {sent} in the backup")
