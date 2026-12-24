"""Where a draft is: the `- stage:` line of `scope.md`'s header, and the snapshots a skeleton is
compared with. No line means a draft from before the line existed, or one still being written.
"""

import re
from pathlib import Path
from typing import Literal, cast, get_args

from chitragupta.core.draft.dossier import SCOPE_MD
from chitragupta.core.draft.dossier._versions import Snapshot, label_slug, list_versions

Stage = Literal["skeleton-planned", "skeleton", "expanding", "draft", "revised"]

SKELETON_GENRES = ("survey", "thesis-chapter", "textbook-chapter")

SKELETON_LABEL = "skeleton"
EDITED_LABEL = "skeleton-edited"

_LINE = re.compile(r"^-[ \t]*stage:([^\r\n]*)", re.MULTILINE)
_SECTION = re.compile(r"^## ", re.MULTILINE)


def _header_end(text: str) -> int:
    found = _SECTION.search(text)
    return found.start() if found else len(text)


def stage_of(dossier: Path) -> Stage | None:
    """None for no file, no line or a value that is no stage."""
    scope = dossier / SCOPE_MD
    if not scope.is_file():
        return None
    text = scope.read_text(encoding="utf-8")
    line = _LINE.search(text, 0, _header_end(text))
    value = line.group(1).strip() if line else ""
    return cast(Stage, value) if value in get_args(Stage) else None


def _newest(draft: Path, label: str) -> Snapshot | None:
    # Exactly the label, or one numbered because it was taken: `skeleton-edited` is no `skeleton`.
    wanted = re.compile(rf"{label}(?:-\d+)?")
    found = [snap for snap in list_versions(draft) if wanted.fullmatch(label_slug(snap.label))]
    return found[-1] if found else None


def newest_skeleton(draft: Path) -> Snapshot | None:
    return _newest(draft, SKELETON_LABEL)


def newest_edited(draft: Path) -> Snapshot | None:
    """The author's version of the newest skeleton; an older skeleton's does not count."""
    skeleton, edited = newest_skeleton(draft), _newest(draft, EDITED_LABEL)
    if skeleton is None or edited is None or edited.number < skeleton.number:
        return None
    return edited
