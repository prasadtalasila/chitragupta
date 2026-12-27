"""The times restored files get. A report or render counts as current while it is no older than its
draft, so a text that is new here must not come back with its old time.
"""

import glob
import tarfile
import time
from pathlib import Path, PurePosixPath

from chitragupta.core import config
from chitragupta.core.draft.dossier import EVIDENCE_MD, SECTIONS_MD, _archive_authorship
from chitragupta.core.draft.dossier._archive_match import match_target

FIGURES = "figures"
_STEP = 1e-6  # Seconds: keeps the order of the backup's reports.


def _left_here(member: tarfile.TarInfo, draft: PurePosixPath) -> bool:
    """Reports or renders of a draft that is gone: they may be of another text."""
    if not _archive_authorship.a_draft(draft) or (config.CONTENT_DIR / member.name).exists():
        return False
    pattern = f"{glob.escape(draft.stem)}.*"
    folders = (Path(root, draft.parent) for root in (config.REVIEW_DIR, config.RENDERED_DIR))
    return any(next(folder.glob(pattern), None) is not None for folder in folders)


def _source_key(root: str, path: PurePosixPath) -> PurePosixPath | None:
    """The draft it is the text, evidence or section list of, or the `figures/` folder it is in."""
    if root == "dossiers":
        return path.parent if path.name in (EVIDENCE_MD, SECTIONS_MD) else None
    if root != "drafts":
        return None
    return path.parent if path.parent.name == FIGURES else path.with_suffix("")


def _made_from(root: str, path: PurePosixPath) -> tuple[PurePosixPath, ...]:
    """The keys of what a report or render was made from."""
    if root == "review":
        draft = path.with_suffix("").with_suffix("")  # `<stem>.<kind>.<format>`, of any kind.
    elif root == "rendered":
        appendix = match_target(root, path)
        draft = path.with_suffix("") if appendix == path else appendix
    else:
        return ()
    return draft, draft.parent / FIGURES


def renew(members: list[tarfile.TarInfo], changed: set[str]) -> None:
    """Sets the time each file will be given. `changed`: those here with other bytes. The backup's
    own reports stay as current, or as old, as they were beside its text.
    """
    now = time.time()
    split = [(member, *member.name.split("/", 1)) for member in members if member.isfile()]
    paths = [(member, root, PurePosixPath(rest)) for member, root, rest in split]
    newest: dict[PurePosixPath, float] = {}
    sources = []
    for member, root, path in paths:
        key = _source_key(root, path)
        if key is None or not (member.name in changed or _left_here(member, path)):
            continue
        sources.append(member)
        newest[key] = max(newest.get(key, member.mtime), member.mtime)
    made = []
    for member, root, path in paths:
        found = [newest[key] for key in _made_from(root, path) if key in newest]
        if found and member.mtime >= max(found):
            made.append(member)
    order = {when: rank for rank, when in enumerate(sorted({each.mtime for each in made}))}
    for member in made:
        member.mtime = now + order[member.mtime] * _STEP
    for member in sources:
        member.mtime = now
