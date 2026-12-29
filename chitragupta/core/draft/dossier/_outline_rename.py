"""`dossier rename-heading`: `outline.md`'s heading made the draft's, for a person to allow.

It never writes the draft, and changes no byte but the heading's.
"""

import re
import secrets
from datetime import datetime
from pathlib import Path

from chitragupta.core import results
from chitragupta.core.journal import Unplaced, Write, read_held, run, unchanged
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier_files import EVIDENCE_MD, OUTLINE_MD, dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._outline_add import (
    _HEADING,
    _live,
    _section,
    existing_outline,
    read_outline,
)
from chitragupta.core.draft.dossier._sections import sections
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import Conflict, NotFound

NOT_IN_DRAFT = "{draft} has no heading `{new}`. The outline takes a heading the draft has."
TAKEN = "The outline already has a section `{new}`."
_NAMES = (OUTLINE_MD, EVIDENCE_MD)


class DossierRenameHeadingPayload(Envelope, results.Noted):
    """`figures` counts the `figures (<old>):` lines of `evidence.md` that follow. `unplaced` names
    a file the write committed and could not place yet: the next write to it, or the next webapp
    start, places it.
    """

    draft: str
    outline: str
    old: str
    new: str
    applied: bool
    figures: int
    unplaced: list[Unplaced]


RENAME_HEADING = Invocation(
    "draft dossier rename-heading",
    Positional("draft", kind="path"),
    Option("old", "--from"),
    Option("new", "--to"),
    Flag("apply", "--apply"),
)


def renamed(text: str, old: str, new: str) -> str:
    lines = text.splitlines(keepends=True)
    live = _live(lines)
    at, _ = _section(live, old)
    if any((match := _HEADING.match(line)) and match.group(2) == new for line in live):
        raise Conflict(TAKEN.format(new=new))
    start, end = _HEADING.match(live[at]).span(2)  # type: ignore[union-attr]
    lines[at] = lines[at][:start] + new + lines[at][end:]
    return "".join(lines)


def figures_renamed(text: str, old: str, new: str) -> tuple[str, int]:
    """Spacing in the name is folded, as `draft figures --section` reads it."""
    name = r"\s+".join(map(re.escape, old.split()))
    line = re.compile(rf"^(-?\s*figures \(\s*){name}(?=\s*\):(?:\s|$))")
    lines, count = text.splitlines(keepends=True), 0
    for at, live in enumerate(_live(lines)):
        found = line.match(live)
        if found:
            lines[at] = found.group(1) + new + lines[at][found.end() :]
            count += 1
    return "".join(lines), count


def _write(changed: dict[Path, str], held: dict[Path, bytes | None]) -> list[Unplaced]:
    # One transaction: neither file is left naming a heading the other no longer has.
    stamp = datetime.now().strftime("%Y%m%d-%H%M%S")
    outcome = run(
        f"rename-{stamp}-{secrets.token_hex(2)}",
        "The rename",
        [Write(path.absolute(), text.encode("utf-8")) for path, text in changed.items()],
        guard=lambda _path: None,
        before_commit=lambda: unchanged({path: held[path] for path in changed}),
    )
    return outcome.unplaced


def plan_rename(path: Path, old: str, new: str) -> tuple[dict[Path, str], int]:
    """Each file's new text, and how many `figures` lines follow; a refusal, and nothing written."""
    if not path.is_file():
        raise NotFound(f"No such draft: {path}")
    outline = existing_outline(path)
    text = path.read_text(encoding="utf-8")
    if new not in [section.title for section in sections(text, latex=is_latex(path))]:
        raise NotFound(NOT_IN_DRAFT.format(draft=draft_relpath(path), new=new))
    changed, figures = {outline: renamed(read_outline(outline), old, new)}, 0
    evidence = dossier_dir(path) / EVIDENCE_MD
    if evidence.is_file():
        text, figures = figures_renamed(read_outline(evidence), old, new)
        if figures:
            changed[evidence] = text
    return changed, figures


@results.command(RENAME_HEADING)
def build_dossier_rename_heading(
    draft: str, old: str, new: str, *, apply: bool = False
) -> DossierRenameHeadingPayload:
    path = Path(draft)
    held = {dossier_dir(path) / name: read_held(dossier_dir(path) / name) for name in _NAMES}
    changed, figures = plan_rename(path, old, new)
    return DossierRenameHeadingPayload(
        draft=draft_relpath(path),
        outline=draft_relpath(existing_outline(path)),
        old=old,
        new=new,
        applied=apply,
        figures=figures,
        unplaced=_write(changed, held) if apply else [],
    )
