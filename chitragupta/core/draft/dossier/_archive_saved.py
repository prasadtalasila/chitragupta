"""What a restore would overwrite and nothing else keeps: saved in a backup file first."""

from collections.abc import Iterable
from datetime import date
from pathlib import Path, PurePosixPath

from chitragupta.core import config, events, failures
from chitragupta.core.draft.dossier import DossierError, _archive_authorship
from chitragupta.core.draft.dossier._archive_name import SUFFIX, keep_upload, upload_holder

# A sentence names at most this many.
NAMED = 20


def listed(names: list[str]) -> str:
    more = len(names) - NAMED
    named = ", ".join(names[:NAMED])
    return named if more <= 0 else f"{named} and {more} more"


def _under(root: str, names: Iterable[str]) -> set[PurePosixPath]:
    paths = map(PurePosixPath, names)
    return {path.relative_to(root) for path in paths if path.parts[0] == root}


def drafts_in(names: Iterable[str]) -> list[str]:
    """By `names` inside an archive. Each once: a draft may be there as both `.md` and `.tex`."""
    drafts = filter(_archive_authorship.a_draft, _under("drafts", names))
    return sorted({path.with_suffix("").as_posix() for path in drafts})


def dossiers_in(names: Iterable[str]) -> list[str]:
    folders = {path.parent for path in _under("dossiers", names)} - {PurePosixPath()}
    return sorted(each.as_posix() for each in folders if folders.isdisjoint(each.parents))


def _in_a_snapshot(name: str) -> bool:
    folder = config.DOSSIERS_DIR / name
    return folder.is_dir() and any(path.is_file() for path in folder.iterdir())


def names_to_save(overwrite: list[Path], snapshots: bool) -> list[str]:
    """As `export` takes them. `snapshots`: the caller takes one of each draft here that has a
    dossier.
    """
    from chitragupta.core.draft.dossier._archive import bundle_members

    names = [path.relative_to(config.CONTENT_DIR).as_posix() for path in overwrite]
    drafts = drafts_in(names)
    kept = {name for name in drafts if snapshots and _in_a_snapshot(name)}
    beside = {PurePosixPath(name).parent / "figures" for name in kept}
    others = {path for path in _under("drafts", names) if not _archive_authorship.a_draft(path)}
    figures = {path.as_posix() for path in others if beside.isdisjoint(path.parents)}
    found = sorted(({*drafts, *dossiers_in(names)} - kept) | figures)
    return found if found and bundle_members(found, False) else []


def will_save(names: list[str]) -> str:
    return (
        f"What is here now of {listed(names)} is saved first, in a new backup file in the project "
        "folder."
    )


def save(names: list[str]) -> str:
    """The new file's name. A failure refuses the restore and leaves no file."""
    from chitragupta.core.draft.dossier._archive import export

    held = upload_holder()
    try:
        # `unpack` records the text here. Twice, it would wait twice for a journal in use.
        export(names, held, record=False)
        name = keep_upload(str(held), f"drafts-before-restore-{date.today().isoformat()}{SUFFIX}")
    except (OSError, DossierError) as error:
        why = failures.explained(error) or error
        raise DossierError(
            f"Nothing was restored, since what is here now could not be saved first. {why}"
        ) from error
    finally:
        held.unlink(missing_ok=True)
    events.note(f"What was here of {listed(names)} was saved first, in {name}.")
    return name
