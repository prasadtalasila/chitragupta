"""What a restore would overwrite and nothing else keeps: saved in a backup file first."""

import contextlib
import filecmp
import re
import tarfile
from collections.abc import Iterable, Iterator, Mapping
from datetime import date
from pathlib import Path, PurePosixPath

from chitragupta.core import config, events, failures
from chitragupta.core.draft.dossier import (
    FIGURE_CONVENTIONS_MD,
    FILES,
    OUTLINE_MD,
    PAPER_MD,
    STYLE_DISMISSED_MD,
    STYLE_FIXED_MD,
    STYLE_MD,
    DossierError,
    _archive_authorship,
    _archive_write,
)
from chitragupta.core.draft.dossier._archive_name import SUFFIX, keep_upload
from chitragupta.core.draft.dossier._archive_checks import UNREADABLE
from chitragupta.core.printable import printable
from chitragupta.core.refusals import Refusal

# A sentence names at most this many.
NAMED = 20
_CHUNK = 1 << 20
_OWN = {
    *FILES,
    OUTLINE_MD,
    PAPER_MD,
    STYLE_MD,
    STYLE_DISMISSED_MD,
    STYLE_FIXED_MD,
    FIGURE_CONVENTIONS_MD,
}
_VERSION = re.compile(r"/versions/[0-9]{3,}(?:-[^/]*)?(?:/|$)")
_AUTHORSHIP = re.compile(r"/authorship(?:/journal)?$")


def listed(names: list[str]) -> str:
    """For a person to read, so each name is escaped here and by no caller."""
    more = len(names) - NAMED
    named = ", ".join(map(printable, names[:NAMED]))
    return named if more <= 0 else f"{named} and {more} more"


def _under(root: str, names: Iterable[str]) -> list[str]:
    return [name[len(root) + 1 :] for name in names if name.startswith(f"{root}/")]


def drafts_in(names: Iterable[str]) -> list[str]:
    """By `names` inside an archive. Each once: a draft may be there as both `.md` and `.tex`."""
    paths = map(PurePosixPath, _under("drafts", names))
    return sorted(
        {str(path.with_suffix("")) for path in filter(_archive_authorship.a_draft, paths)}
    )


def dossiers_in(names: Iterable[str]) -> list[str]:
    """A folder under another one is a dossier of its own only if it holds a dossier's own files:
    `t/s` may be of `t/s.md`, or something kept in the dossier of `t.md`.
    """
    own: set[str] = set()
    folders: set[str] = set()
    for name in _under("dossiers", names):
        folder, _, file = name.rpartition("/")
        version = _VERSION.search(folder)
        if version is None and file in _OWN:
            own.add(folder)
        folders.add(folder[: version.start()] if version else folder)
    folders = {each if each in own else _AUTHORSHIP.sub("", each) for each in folders} - {""}
    found, top = [], None
    # Sorted so that what a folder holds comes right after it.
    for folder in sorted(folders, key=lambda each: each.replace("/", "\0")):
        inside = top is not None and folder.startswith(f"{top}/")
        top = top if inside else folder
        if not inside or folder in own:
            found.append(folder)
    return sorted(found)


def _differs(tar: tarfile.TarFile, member: tarfile.TarInfo, path: Path) -> bool:
    if path.stat().st_size != member.size:
        return True
    sent = tar.extractfile(member)
    with path.open("rb") as here:
        while chunk := here.read(_CHUNK):
            if chunk != sent.read(_CHUNK):
                return True
    return False


def changed(
    tar: tarfile.TarFile, members: list[tarfile.TarInfo], overwrite: list[Path]
) -> dict[str, Path]:
    """Of the files here, those the backup has with other bytes, by their name inside it."""
    # The last of two with one name is the one that stays.
    sent = {config.CONTENT_DIR / member.name: member for member in members if member.isfile()}
    return {
        sent[path].name: path
        for path in dict.fromkeys(overwrite)
        if _differs(tar, sent[path], path)
    }


def _in_the_next_snapshot(draft: Path) -> set[Path]:
    from chitragupta.core.draft.dossier import _rollback, dossier_dir

    folder = dossier_dir(draft)
    taken = folder.is_dir() and any(path.is_file() for path in folder.iterdir())
    return _rollback.live_files(draft) if taken else set()


def _in_the_last_snapshot(draft: Path) -> set[Path]:
    from chitragupta.core.draft.dossier import _rollback, _versions

    mine = [each for each in _versions.list_versions(draft) if each.draft_name == draft.name]
    held = _rollback.held_files(mine[-1], draft) if mine else {}
    return {
        live for live, copy in held.items() if live.is_file() and filecmp.cmp(live, copy, False)
    }


def _in_snapshots(overwrite: list[Path], taken: bool) -> set[Path]:
    """What a snapshot of each draft here holds, resolved. `taken`: it was taken just now, and is
    asked for its files; else those it would copy are.
    """
    found: set[Path] = set()
    for path in overwrite:
        if not path.is_relative_to(config.DRAFTS_DIR):
            continue
        if _archive_authorship.a_draft(PurePosixPath(path.relative_to(config.DRAFTS_DIR))):
            # One that cannot be asked holds nothing.
            with contextlib.suppress(Refusal, UnicodeDecodeError):
                found |= _in_the_last_snapshot(path) if taken else _in_the_next_snapshot(path)
    return {path.resolve() for path in found}


def to_save(
    differing: Mapping[str, Path], overwrite: list[Path], *, snapshots: bool, taken: bool
) -> list[str]:
    """Every file here whose bytes would be lost, by its name inside the backup. Renders can be
    made again. `snapshots`: the caller takes one of each draft here that has a dossier.
    """
    held = _in_snapshots(overwrite, taken) if snapshots else set()
    return sorted(
        name
        for name, path in differing.items()
        if not name.startswith("rendered/") and path.resolve() not in held
    )


def _named(files: list[str]) -> str:
    """The drafts, by their text or dossier, then every other file by its own name."""
    drafts = _archive_authorship.a_draft
    rest = {
        name.removeprefix("drafts/")
        for name in files
        if not name.startswith("dossiers/")
        and not (name.startswith("drafts/") and drafts(PurePosixPath(name)))
    }
    return listed([*sorted({*drafts_in(files), *dossiers_in(files)}), *sorted(rest)])


def will_save(files: list[str]) -> str:
    return (
        f"What is here now of {_named(files)} is saved first, in a new backup file in the project "
        "folder."
    )


def _cause(error: BaseException) -> str:
    lines = str(failures.explained(error) or error).split("\n")
    return "\n".join(map(printable, lines))


def save(files: list[str]) -> str:
    """The new file's name. A failure refuses the restore and leaves no file."""
    name = f"drafts-before-restore-{date.today().isoformat()}{SUFFIX}"
    members = [(config.CONTENT_DIR / file, file) for file in files]
    try:
        with _archive_write.held_for(config.PROJECT_ROOT / name) as held:
            with _archive_write.packed(held, members, {}):
                pass
            name = keep_upload(str(held), name)
    except OSError as error:
        raise DossierError(
            "Nothing was restored, since what is here now could not be saved first. "
            f"{_cause(error)}"
        ) from error
    events.note(f"What was here of {_named(files)} was saved first, in {name}.")
    return name


@contextlib.contextmanager
def told_if_stopped(saved: str | None, snapshots: bool) -> Iterator[None]:
    """A restore that stops once it has begun to write says so, and where what was here is."""
    said = "The restore stopped before it was done, so some files may already be the backup's."
    if saved:
        said += f" What was here is in {saved}."
    if snapshots:
        said += " Each draft here that has a dossier is in the snapshot just taken of it."
    try:
        yield
    except (*UNREADABLE, Refusal) as error:
        raise DossierError(f"{said} {_cause(error)}") from error
    except BaseException:
        events.note(f"[warning] {said}")
        raise
