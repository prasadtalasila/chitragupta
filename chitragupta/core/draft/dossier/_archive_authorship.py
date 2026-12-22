"""A bundle's `authorship/` folders: recorded before they leave this machine,
and joined, never overwritten, where they arrive.

`chitragupta.core.draft.authorship` imports this package, so it is imported
inside each function.
"""

import tarfile
from pathlib import Path, PurePosixPath

from chitragupta.core import config
from chitragupta.core.policy.scope import DRAFT_SUFFIXES


def a_draft(relative: PurePosixPath) -> bool:
    return relative.suffix in DRAFT_SUFFIXES and "figures" not in relative.parts


def of_this_machine(path: Path) -> bool:
    from chitragupta.core.draft import authorship

    held = path.parent.name == authorship.AUTHORSHIP_DIR
    return held and path.name in authorship.MACHINE_FILES


def record_authors(members: list[tuple[Path, str]]) -> None:
    """What is on disk and not yet recorded, before it leaves this machine:
    elsewhere it would be credited to whoever records next."""
    from chitragupta.core.draft import authorship
    from chitragupta.core.draft.dossier import _checkpoints

    for path, name in members:
        root, _, relative = name.partition("/")
        if root != "drafts" or not a_draft(PurePosixPath(relative)):
            continue
        if authorship.journal_files(path):
            authorship.at_snapshot(path, _checkpoints.run_session(), ends_run=False)


def is_journal(name: str) -> bool:
    from chitragupta.core.draft import authorship

    parts = PurePosixPath(name).parts
    inside = parts[-3:-1] == (authorship.AUTHORSHIP_DIR, "journal")
    return parts[0] == "dossiers" and inside and name.endswith(".jsonl")


def unpack(tar: tarfile.TarFile, members: list[tarfile.TarInfo], joined: list[Path]) -> None:
    from chitragupta.core.draft import authorship

    config.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    whole = [member for member in members if config.CONTENT_DIR / member.name not in joined]
    tar.extractall(config.CONTENT_DIR, members=whole, filter="data")
    for member in members:
        target = config.CONTENT_DIR / member.name
        if target in joined:
            authorship.join_lines(target, tar.extractfile(member).read())
