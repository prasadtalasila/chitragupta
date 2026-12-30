"""Where a draft is: the `- stage:` line of `scope.md`'s header, and the snapshots a skeleton is
compared with. No line means a draft from before the line existed, or one still being written.

The stage only moves forward; the way back is `dossier rollback`, which restores `scope.md` and so
this line.
"""

import re
from pathlib import Path
from typing import Literal, cast, get_args

from chitragupta.core.draft.dossier._language import header_end
from chitragupta.core.journal import write_unchanged
from chitragupta.core.failures import decoded
from chitragupta.core.progname import prog_for
from chitragupta.core.draft.dossier_files import (
    SCOPE_MD,
    _REVISION_MARKER_MODE,
    DossierError,
    dossier_dir,
    draft_relpath,
    recorded_genre,
)
from chitragupta.core.draft.dossier._points import has_body, marker_lines
from chitragupta.core.draft.dossier._retrieval_queries import _retrieval_rows
from chitragupta.core.draft.dossier._runs import mark_run
from chitragupta.core.draft.dossier.session import run_session
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import (
    SKELETON,
    SKELETON_EDITED,
    Snapshot,
    label_slug,
    list_versions,
)
from chitragupta.core.refusals import Conflict, NotFound

Stage = Literal["skeleton-planned", "skeleton", "expanding", "draft", "revised"]

UNWRITTEN: frozenset[Stage] = frozenset({"skeleton-planned", "skeleton", "expanding"})

SKELETON_GENRES = ("survey", "thesis-chapter", "textbook-chapter")

_LINE = re.compile(r"^-[ \t]*stage:([^\r\n]*)", re.MULTILINE)
_GENRE = re.compile(r"^[ \t]*- genre:[^\r\n]*", re.MULTILINE)
_SECTION = re.compile(r"^## ", re.MULTILINE)

_NEXT: dict[Stage, str] = {
    "skeleton-planned": "write its points, then run `{prog} dossier stage {draft} skeleton`",
    "skeleton": "cut and reorder its points, then run `{prog} dossier stage {draft} expanding`",
    "expanding": "write its prose, then run `{prog} dossier stamp {draft}`",
}


def stage_of(dossier: Path) -> Stage | None:
    """None for no file, no line or a value that is no stage."""
    scope = dossier / SCOPE_MD
    if not scope.is_file():
        return None
    text = scope.read_text(encoding="utf-8")
    line = _LINE.search(text, 0, header_end(text))
    value = line.group(1).strip() if line else ""
    return cast(Stage, value) if value in get_args(Stage) else None


def stage_of_draft(draft: Path) -> Stage | None:
    """None too for a draft outside `content/drafts/`, which has no dossier."""
    try:
        return stage_of(dossier_dir(draft))
    except DossierError:
        return None


def next_step(draft: str, stage: Stage) -> str | None:
    step = _NEXT.get(stage)
    return step and step.format(draft=draft, prog=prog_for("draft"))


def with_stage(text: str, stage: Stage) -> str:
    """`text` with one header line changed or added, and its line endings kept."""
    line, end = f"- stage: {stage}", header_end(text)
    held = _LINE.search(text, 0, end)
    if held:
        return text[: held.start()] + line + text[held.end() :]
    ending = "\r\n" if "\r\n" in text else "\n"
    genre = _GENRE.search(text, 0, end)
    if genre:
        return text[: genre.end()] + ending + line + text[genre.end() :]
    head, rest = text[:end].rstrip(), text[end:]
    return "".join([head, ending * 2 if head else "", line, ending, ending if rest else "", rest])


def read_scope(dossier: Path) -> str:
    # `read_text` would translate a CRLF file's line ends.
    return decoded((dossier / SCOPE_MD).read_bytes(), dossier / SCOPE_MD)


def set_stage(dossier: Path, stage: Stage, held: bytes | None = None) -> None:
    """`held`: the bytes of `scope.md` a caller read earlier, so an edit since then is refused."""
    kept = read_scope(dossier) if held is None else decoded(held, dossier / SCOPE_MD)
    text = with_stage(kept, stage)
    write_unchanged("The stage", dossier / SCOPE_MD, kept.encode("utf-8"), text.encode("utf-8"))


def _newest(draft: Path, trigger: str) -> Snapshot | None:
    found = [snap for snap in list_versions(draft) if snap.trigger == trigger]
    return next((snap for snap in reversed(found) if snap.source.is_file()), None)


def newest_skeleton(draft: Path) -> Snapshot | None:
    return _newest(draft, SKELETON)


def newest_edited(draft: Path) -> Snapshot | None:
    """The author's version of the newest skeleton; an older skeleton's does not count."""
    skeleton, edited = newest_skeleton(draft), _newest(draft, SKELETON_EDITED)
    if skeleton is None or edited is None or edited.number < skeleton.number:
        return None
    return edited


def authors_version(draft: Path) -> Snapshot | None:
    """The snapshot to read the author's points from, since from `expanding` on the draft file holds
    prose; None while the draft itself holds them.
    """
    written = stage_of(dossier_dir(draft)) in ("expanding", "draft", "revised")
    return newest_edited(draft) if written else None


def take_skeleton(draft: Path, trigger: str, *, in_session: bool = True) -> Snapshot:
    """With its dossier, for a rollback; the label gets a number when it is taken. The text of
    `skeleton-edited` is the author's, so an agent's run starts after it.
    """
    held = {label_slug(snap.label) for snap in list_versions(draft)}
    free, number = trigger, 1
    while free in held:
        number += 1
        free = f"{trigger}-{number}"
    where = run_session() if trigger == SKELETON_EDITED and in_session else None
    mark_run(draft, "start", None, where)
    snap = take(
        draft,
        trigger=trigger,
        label=free,
        with_dossier=True,
        in_session=in_session,
        records=where is None,
    )
    return cast(Snapshot, snap)


def expandable(draft: Path) -> tuple[Stage, Snapshot | None]:
    """The stage and the author's version saved so far, or a refusal."""
    name = draft_relpath(draft)
    stage, edited = stage_of(dossier_dir(draft)), newest_edited(draft)
    if stage not in ("skeleton", "expanding"):
        raise Conflict(f"{name} is not a skeleton, so there is nothing to expand.")
    if newest_skeleton(draft) is None or (stage == "expanding" and edited is None):
        lost = SKELETON if stage == "skeleton" else SKELETON_EDITED
        raise NotFound(
            f"{name} has no `{lost}` snapshot to compare with: `dossier versions` lists the ones "
            "it has. Nothing was written."
        )
    return stage, edited


def save_edited(draft: Path, *, in_session: bool = True) -> Snapshot:
    """The author's skeleton as a `skeleton-edited` snapshot, the one it already has when the text
    is the same. At `expanding` the draft may hold prose, so only the recorded one is returned.
    """
    stage, edited = expandable(draft)
    if edited and (stage == "expanding" or edited.source.read_bytes() == draft.read_bytes()):
        return edited
    return take_skeleton(draft, SKELETON_EDITED, in_session=in_session)


def check_genre(genre: str | None) -> None:
    if genre not in SKELETON_GENRES:
        raise DossierError(
            f"A skeleton is for a {', '.join(SKELETON_GENRES[:-1])} or {SKELETON_GENRES[-1]} "
            f"draft; this one is {genre or 'of no recorded genre'}. Nothing was changed."
        )


def check_plannable(draft: Path, genre: str) -> None:
    """Before `init --skeleton` writes anything; a recorded genre wins over the argument."""
    dossier = dossier_dir(draft)
    check_genre(recorded_genre(dossier) or genre)
    stage = stage_of(dossier)
    if stage not in (None, "skeleton-planned"):
        raise Conflict(f"{draft_relpath(draft)} is already at {stage}. Nothing was changed.")
    if draft.is_file() and has_body(draft, draft.read_text(encoding="utf-8")):
        raise Conflict(
            f"{draft_relpath(draft)} holds more than a title and headings, so it cannot become a "
            "skeleton. Nothing was changed."
        )


def results_left(draft: Path, text: str) -> list[int]:
    return [line for line, kind in marker_lines(draft, text) if kind == "result"]


def _check_written(draft: Path, text: str, stage: Stage) -> None:
    """A stamp says that the text is finished, and stamping points would make the author's cuts read
    as drift. What the author wrote instead of them is as good as an expansion.
    """
    name, at = draft_relpath(draft), f"is at {stage}"
    left = dict.fromkeys(str(at) for at, kind in marker_lines(draft, text) if kind != "result")
    if left:
        lines = f"line{'s' if len(left) > 1 else ''} {', '.join(left)}"
        problem = f"{name} {at} and still has skeleton markers on {lines}. Write each as prose or "
        problem += "delete it, then stamp again."
    elif not has_body(draft, text):
        problem = (
            f"{name} {at} and holds only a title and headings. Write its prose, then stamp it."
        )
    else:
        return
    # An expansion has no other way on.
    other = next_step(name, stage) if stage != "expanding" else None
    more = f" To go on with the skeleton instead, {other}." if other else ""
    raise Conflict(f"{problem}{more} Nothing was changed.")


def stamped_stage(draft: Path, text: str) -> Stage:
    """The stage a stamp writes, or a refusal."""
    dossier = dossier_dir(draft)
    stage = stage_of(dossier)
    if stage in UNWRITTEN:
        _check_written(draft, text, stage)
        return "draft"
    revised = any(row[1] == _REVISION_MARKER_MODE for row in _retrieval_rows(dossier))
    return "revised" if revised else "draft"
