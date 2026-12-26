"""An export's default name, never one already taken: a backup must not replace an earlier one."""

import fnmatch
import os
from datetime import date
from pathlib import Path

from chitragupta.core.draft.dossier._archive_version import one_name, version_of

SUFFIX = ".tar.gz"
PATTERN = f"drafts-*{SUFFIX}"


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
