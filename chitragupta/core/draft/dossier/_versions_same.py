"""Whether a version already holds a draft, its figures and its dossier's files."""

from pathlib import Path
from typing import TYPE_CHECKING

from chitragupta.core.journal import journal_debris
from chitragupta.core.draft.dossier_files import HANDED_OVER, RETRIEVAL_MD, dossier_dir
from chitragupta.core.draft.dossier._versions_figures import figure_files
from chitragupta.core.failures import as_read_text

if TYPE_CHECKING:
    from chitragupta.core.draft.dossier._versions import Snapshot

# `draft diff` never opens it.
DOSSIER_COPY = "dossier"


# Never `versions/`, never a symlink, which a rollback would write back as the file it points
# at, and never a carry's staged temp.
def dossier_files(folder: Path) -> list[Path]:
    return sorted(
        child
        for child in folder.iterdir()
        if child.is_file() and not child.is_symlink() and not journal_debris(child)
        if child.name not in HANDED_OVER
    )


def _dossier_files(folder: Path) -> dict[str, bytes]:
    # `mark-revision` appends to the retrieval log after each snapshot, so it never matches.
    return {
        child.name: child.read_bytes()
        for child in dossier_files(folder)
        if child.name != RETRIEVAL_MD
    }


def _same_dossier(snap: "Snapshot", draft: Path) -> bool:
    copied = snap.path / DOSSIER_COPY
    return copied.is_dir() and _dossier_files(copied) == _dossier_files(dossier_dir(draft))


def _figures(draft: Path, text: str) -> dict[str, bytes]:
    return {ref: figure.read_bytes() for ref, figure in figure_files(draft, text)}


def holds(
    snap: "Snapshot", draft: Path, raw: bytes, fingerprint: str, *, with_dossier: bool
) -> bool:
    """Any doubt, such as a copy that cannot be read, is a no: a needless version costs less than
    a missing one.
    """
    if (snap.draft_name, snap.fingerprint) != (draft.name, fingerprint):
        return False
    text = as_read_text(raw, draft)
    try:
        return (
            snap.source.read_bytes() == raw
            and _figures(snap.source, text) == _figures(draft, text)
            and (not with_dossier or _same_dossier(snap, draft))
        )
    except OSError:
        return False
