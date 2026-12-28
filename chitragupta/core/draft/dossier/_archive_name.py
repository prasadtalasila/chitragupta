"""A backup's name, never one already taken: a backup must not replace an earlier one."""

import fnmatch
import os
import re
import secrets
import stat
import time
from datetime import date
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.draft.dossier._archive_version import one_name, version_of
from chitragupta.core.draft.dossier._versions import label_slug

SUFFIX = ".tar.gz"
PATTERN = f"drafts-*{SUFFIX}"
_PLAIN = re.compile(r"drafts-[A-Za-z0-9._-]{1,100}\.tar\.gz")
_HELD = re.compile(r"\.upload-[0-9a-f]{32}\.tmp")
_ABANDONED = 86_400  # Seconds: no upload takes a day.
_ENDING = re.compile(r"\.(tar\.gz|tgz|gz)$", re.IGNORECASE)


def names_a_backup(name: str) -> bool:
    return fnmatch.fnmatch(name, PATTERN)


def free_path(path: Path) -> Path:
    """`path` itself, else with -2, -3 and so on before `.tar.gz`."""
    stem = path.name.removesuffix(SUFFIX)
    found, count = path, 1
    # `exists` misses a dangling symlink, which a write would follow.
    while os.path.lexists(found):
        count += 1
        found = path.with_name(f"{stem}-{count}{SUFFIX}")
    return found


def free_archive_name(names: list[str], at: str | None = None, folder: Path = Path()) -> Path:
    label = "-".join(name.replace("/", "-") for name in names) or "all"
    if at is not None:
        label = f"{label}-v{version_of(one_name(names), at).ref}"
    return free_path(folder / f"drafts-{label}-{date.today().isoformat()}{SUFFIX}")


def _name_for(sent: str) -> str:
    """`sent` is someone's text, never a path."""
    if _PLAIN.fullmatch(sent):
        return sent
    slug = label_slug(_ENDING.sub("", sent)).removeprefix("drafts-")[:100].strip("-")
    return f"drafts-{slug or 'backup'}{SUFFIX}"


def _claimed(path: Path) -> Path:
    while True:
        found = free_path(path)
        try:
            # Exclusive: a file made since the look is never replaced.
            found.open("xb").close()
            return found
        except FileExistsError:
            continue


def keep_upload(held: str, sent: str) -> str:
    """Moves the checked file `held` to a free backup name in the project folder."""
    kept = _claimed(config.PROJECT_ROOT / _name_for(sent))
    try:
        os.replace(held, kept)
    except OSError:
        kept.unlink()
        raise
    return kept.name


def upload_holder(folder: Path | None = None) -> Path:
    """Where one upload, or one backup being written, is held until it is whole."""
    return (folder or config.PROJECT_ROOT) / f".upload-{secrets.token_hex(16)}.tmp"


def sweep_uploads() -> None:
    """Removes what a killed webapp left behind of an upload."""
    for path in config.PROJECT_ROOT.iterdir():
        if _HELD.fullmatch(path.name):
            facts = path.lstat()
            if stat.S_ISREG(facts.st_mode) and time.time() - facts.st_mtime > _ABANDONED:
                path.unlink()
