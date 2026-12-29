"""A bundle's `authorship/` folders: recorded before they leave this machine, and joined, never
overwritten, where they arrive. `chitragupta.core.draft.authorship` imports this package, so it is
imported inside each function.
"""

import tarfile
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath

from chitragupta.core import _file_lock, config, events
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.dossier import _runs
from chitragupta.core.draft.dossier_files import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._versions_figures import _as_read_text
from chitragupta.core.policy.scope import DRAFT_SUFFIXES
from chitragupta.core.printable import printable

_BUSY = "another command is recording it"


def a_draft(relative: PurePosixPath) -> bool:
    return relative.suffix in DRAFT_SUFFIXES and "figures" not in relative.parts


def _is_draft(name: str) -> bool:
    root, _, relative = PurePosixPath(name).as_posix().partition("/")
    return root == "drafts" and a_draft(PurePosixPath(relative))


def of_this_machine(name: str) -> bool:
    """`name` is the file's inside an archive. A draft may be called `authorship`."""
    from chitragupta.core.draft import authorship

    parts = PurePosixPath(name).parts
    inside = parts[0] == "dossiers" and parts[3:] and parts[-2] == authorship.AUTHORSHIP_DIR
    return bool(inside) and any(fnmatchcase(parts[-1], one) for one in authorship.MACHINE_FILES)


def record_authors(members: list[tuple[Path, str]]) -> None:
    """Unrecorded text would elsewhere be credited to whoever records next."""
    from chitragupta.core.draft import authorship

    for path, name in members:
        if _is_draft(name) and authorship.journal_files(path):
            authorship.at_snapshot(path, _runs.run_session(), ends_run=False)


def is_journal(name: str) -> bool:
    from chitragupta.core.draft import authorship

    parts = PurePosixPath(name).parts
    inside = parts[-3:-1] == (authorship.AUTHORSHIP_DIR, "journal")
    return parts[0] == "dossiers" and inside and name.endswith(".jsonl")


def _live(member: tarfile.TarInfo) -> Path:
    return config.CONTENT_DIR / member.name


def _record_of(draft: Path) -> Path:
    from chitragupta.core.draft import authorship

    return dossier_dir(draft) / authorship.AUTHORSHIP_DIR


def _busy(folders: set[Path]) -> set[Path]:
    """Waited for once here, so no later step waits for the same dossier again."""
    from chitragupta.core.draft import authorship

    found = set()
    for folder in sorted(folders):
        try:
            with authorship.lock_waited(folder):
                pass
        except _file_lock.Busy:
            found.add(folder)
        except OSError:
            continue  # The step that needs it says why.
    return found


def _join(
    tar: tarfile.TarFile,
    journals: list[tarfile.TarInfo],
    joined: list[Path],
    busy: set[Path],
) -> None:
    """A journal that is new here is unpacked; one already here only gains lines. Adds to `busy`."""
    from chitragupta.core.draft import authorship

    new = [member for member in journals if _live(member) not in joined]
    tar.extractall(config.CONTENT_DIR, members=new, filter="data")
    for member in journals:
        path = _live(member)
        if path not in joined:
            continue
        folder, why = path.parent.parent, None
        try:
            if folder not in busy:
                authorship.join_lines(path, tar.extractfile(member).read())
        except _file_lock.Busy:
            busy.add(folder)
        except OSError as error:
            why = error
        if folder in busy:
            why = _BUSY
        if why:
            events.note(
                f"[warning] {printable(draft_relpath(path))} was not joined with the backup's: "
                f"{why}"
            )


def _texts(tar: tarfile.TarFile, drafts: list[tarfile.TarInfo]) -> dict[Path, str]:
    found = {}
    for member in drafts:
        path = _live(member)
        try:
            found[path] = _as_read_text(tar.extractfile(member).read())
        except UnicodeDecodeError:
            events.note(
                f"[warning] authorship of {printable(path.name)} was not recorded: the backup's "
                "copy is not UTF-8"
            )
    return found


def _in_turn(texts: dict[Path, str], busy: set[Path]) -> tuple[dict[Path, str], list[Path]]:
    """Those to record around their own return, and those to record after it: an absent draft would
    be recorded as deleted, and a second draft of one dossier would wait for the first one's lock.
    """
    here: dict[Path, str] = {}
    after = []
    held = set()
    for path, text in texts.items():
        folder = _record_of(path)
        if folder in busy:
            events.note(f"[warning] authorship of {printable(path.name)} was not recorded: {_BUSY}")
        elif path.is_file() and folder not in held:
            held.add(folder)
            here[path] = text
        else:
            after.append(path)
    return here, after


def _keep(labels: dict[Path, bytes]) -> None:
    for path, raw in labels.items():
        try:
            write_atomically(path, raw)
        except OSError as error:
            events.note(
                f"[warning] The text was restored, but {printable(draft_relpath(path))} could "
                f"not be written: {error}"
            )


def unpack(
    tar: tarfile.TarFile, members: list[tarfile.TarInfo], joined: list[Path], kept: set[str]
) -> None:
    """Each restored text is recorded as a return to it, never left for the next writer's step.
    `kept`: the files to leave as they are here.
    """
    from chitragupta.core.draft import authorship

    config.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    known = [
        member
        for member in members
        if member.isfile() and _is_draft(member.name) and authorship.journal_files(_live(member))
    ]
    texts = _texts(tar, known)
    journals = [member for member in members if member.isfile() and is_journal(member.name)]
    # First: `join_lines` takes the lock that `undoing` holds, and a return needs the entry it
    # returns to.
    busy = _busy({_record_of(path) for path in texts} | {path.parent.parent for path in joined})
    _join(tar, journals, joined, busy)
    here, after = _in_turn(texts, busy)
    with authorship.undoing(here) as labels:
        others = [each for each in members if each not in journals and each.name not in kept]
        tar.extractall(config.CONTENT_DIR, members=others, filter="data")
        _keep(labels)
    authorship.person_step(*after)
