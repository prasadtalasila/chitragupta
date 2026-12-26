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


def _refused(what: str, why: str) -> DossierError:
    return DossierError(f"{what} {why}. Nothing was restored.")


def _check_above(target: Path, folders: set[Path]) -> None:
    """The nearest thing that exists above `target` must be a folder. `folders` are known ones."""
    above = target.parent
    while above not in folders and not os.path.lexists(above):
        above = above.parent
    if above not in folders and not os.path.isdir(above):
        raise _refused(draft_relpath(above), "is a file here, and a folder in the backup")
    folders.add(above)


def _kind_here(target: Path, shown: str) -> int | None:
    try:
        return target.stat().st_mode
    except FileNotFoundError:
        return None
    except OSError as error:
        if error.errno != errno.ENAMETOOLONG:
            raise
        raise _refused(shown, "is too long a path for this disk") from error


def refuse_blocked(members: Iterable[tarfile.TarInfo]) -> None:
    content = draft_relpath(config.CONTENT_DIR)
    folders: set[Path] = set()
    for member in members:
        target, shown = config.CONTENT_DIR / member.name, f"{content}/{member.name}"
        _check_above(target, folders)
        here = _kind_here(target, shown)
        if not config.resolves_inside(target, config.CONTENT_DIR):
            raise _refused(shown, f"leads out of {content} through a link")
        if here is None or stat.S_ISDIR(here) == member.isdir():
            continue
        kinds = ("folder", "file") if member.isfile() else ("file", "folder")
        raise _refused(shown, "is a {} here, and a {} in the backup".format(*kinds))
