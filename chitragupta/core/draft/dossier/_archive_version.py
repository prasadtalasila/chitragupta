"""`dossier export --at`: one version of one draft, at the paths its live files have."""

from pathlib import Path, PurePosixPath

from chitragupta.core import config
from chitragupta.core.draft.dossier import _archive_authorship
from chitragupta.core.draft.dossier._rollback import held_files
from chitragupta.core.draft.dossier._versions import Snapshot, VersionError, resolve
from chitragupta.core.refusals import UsageRefused

# In the tar's global header, never a member: `restore` refuses a member it does not know.
VERSION_HEADER = "CHITRAGUPTA.version"


def one_name(names: list[str]) -> str:
    if len(names) != 1:
        raise UsageRefused("--at backs up one draft, so name exactly one.")
    return names[0]


def _draft_of(name: str) -> Path:
    # A walk, not a path built from `name`, which may hold `..` or another case.
    found = {}
    for path in sorted(config.DRAFTS_DIR.rglob("*")):
        relative = PurePosixPath(path.relative_to(config.DRAFTS_DIR).as_posix())
        named = relative.with_suffix("").as_posix() == name
        if named and _archive_authorship.a_draft(relative) and path.is_file():
            found[relative.as_posix()] = path
    if not found:
        raise UsageRefused(
            f"--at backs up one draft, and {name} names none. Give its path under "
            "content/drafts/ without the suffix, such as my-topic/survey."
        )
    if len(found) > 1:
        raise UsageRefused(
            f"--at backs up one draft, and {name} names {' and '.join(found)}. Rename one of "
            "them, then export again."
        )
    return next(iter(found.values()))


def version_of(name: str, ref: str) -> Snapshot:
    return resolve(_draft_of(name), ref)


def _member_name(live: Path) -> str:
    in_dossier = live.is_relative_to(config.DOSSIERS_DIR)
    label, root = ("dossiers", config.DOSSIERS_DIR) if in_dossier else ("drafts", config.DRAFTS_DIR)
    return f"{label}/{live.relative_to(root).as_posix()}"


def version_members(name: str, ref: str) -> tuple[Snapshot, list[tuple[Path, str]]]:
    """(the snapshot's copy, the live file's name inside the archive)."""
    draft = _draft_of(name)
    snap = resolve(draft, ref)
    if snap.draft_name != draft.name:
        raise VersionError(
            f"{snap.path.name} is a snapshot of {snap.draft_name}, not of {draft.name}, so it "
            "cannot be backed up."
        )
    held = held_files(snap, draft, cannot="backed up")
    members = [(copy, _member_name(live)) for live, copy in held.items()]
    return snap, sorted(members, key=lambda member: member[1])
