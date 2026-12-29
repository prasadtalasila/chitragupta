"""`dossier drop-pick`: one pick's line taken out of `outline.md`, for a person to allow. No other
line changes, and the draft is never written.
"""

import re
from pathlib import Path
from typing import NamedTuple

from chitragupta.core import results
from chitragupta.core._journal_steps import read_held, write_unchanged
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier_files import OUTLINE_MD, dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._citekeys import evidence_blocks
from chitragupta.core.draft.dossier._outline import (
    _BRIEF,
    _CLAIM,
    _PICKS_LABEL,
    _QUERIES_LABEL,
    PICK_ENTRY,
    parse,
    span_digest,
)
from chitragupta.core.draft.dossier._outline_add import (
    _live,
    _section,
    existing_outline,
    read_outline,
)
from chitragupta.core.draft.dossier._points import blocks
from chitragupta.core.draft.dossier._points_markers import marker
from chitragupta.core.draft.dossier._points_text import normal
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused

_DIGEST = re.compile(r"[0-9a-f]{12}")
NOT_A_DIGEST = "The digest is the 12 lowercase hex digits `dossier outline --json` gives the pick."
ABSENT = "The outline section `{heading}` has no pick of {citekey} with the digest {digest}."
TWICE = "The outline section `{heading}` holds that pick twice. Delete one of them by hand first."


class DossierDropPickPayload(Envelope, results.Noted):
    """`entry` is the line removed, and `label` whether its `picks:` goes with it. `prunable` is
    whether nothing uses the paper's `evidence.md` block any more.
    """

    draft: str
    outline: str
    heading: str
    citekey: str
    digest: str
    entry: str
    label: bool
    applied: bool
    prunable: bool


DROP_PICK = Invocation(
    "draft dossier drop-pick",
    Positional("draft", kind="path"),
    Option("heading", "--heading"),
    Option("citekey", "--citekey"),
    Option("digest", "--digest"),
    Flag("apply", "--apply"),
)


class Dropped(NamedTuple):
    text: str
    entry: str
    label: bool


def _pick_lines(live: list[str], start: int, end: int) -> dict[int, list[int]]:
    """Each `picks:` label's line, and the lines with anything on them under it."""
    found: dict[int, list[int]] = {}
    under: list[int] | None = None
    for at in range(start + 1, end):
        if _PICKS_LABEL.match(live[at]):
            under = found[at] = []
        elif any(label.match(live[at]) for label in (_BRIEF, _CLAIM, _QUERIES_LABEL)):
            under = None
        elif under is not None and live[at]:
            under.append(at)
    return found


def dropped(text: str, heading: str, citekey: str, digest: str) -> Dropped:
    lines = text.splitlines(keepends=True)
    live = _live(lines)
    held = _pick_lines(live, *_section(live, heading))
    chosen = [
        (label, at)
        for label, under in held.items()
        for at in under
        if (pick := PICK_ENTRY.match(live[at]))
        and (pick.group(1), span_digest(pick.group(3))) == (citekey, digest)
    ]
    if not chosen:
        raise NotFound(ABSENT.format(heading=heading, citekey=citekey, digest=digest))
    if len(chosen) > 1:
        raise Conflict(TWICE.format(heading=heading))
    ((label, at),) = chosen
    emptied = held[label] == [at]
    gone = {at, label} if emptied else {at}
    left = "".join(line for number, line in enumerate(lines) if number not in gone)
    return Dropped(left, live[at], emptied)


def _cited(draft: Path) -> set[str]:
    """Not by an `**Unused pick:**` entry, which goes with its pick."""
    if not draft.is_file():
        return set()
    text, latex = normal(draft.read_text(encoding="utf-8")), citation_gate.is_latex(draft)
    unused = {
        line
        for block in blocks(draft, text)
        if (opened := marker(block.lines[0], latex)) and opened[0] == "unused_pick"
        for line in range(block.line, block.line + len(block.lines))
    }
    cited = citation_gate.extract_citekeys(text, latex=latex)
    return {key for line, key in cited if line not in unused}


def _prunable(draft: Path, citekey: str, outline: str) -> bool:
    # The block holds the quote of every pick of the paper, so one still in the outline keeps it.
    picked = {pick.citekey for held in parse(outline).sections.values() for pick in held.picks}
    recorded = evidence_blocks(dossier_dir(draft))
    return citekey in recorded and citekey not in picked | _cited(draft)


def plan_drop(path: Path, heading: str, citekey: str, digest: str) -> Dropped:
    """A refusal, or what the drop leaves; nothing is written."""
    if not _DIGEST.fullmatch(digest):
        raise UsageRefused(NOT_A_DIGEST)
    return dropped(read_outline(existing_outline(path)), heading, citekey, digest)


@results.command(DROP_PICK)
def build_dossier_drop_pick(
    draft: str, heading: str, citekey: str, digest: str, *, apply: bool = False
) -> DossierDropPickPayload:
    path = Path(draft)
    held = read_held(dossier_dir(path) / OUTLINE_MD)
    after = plan_drop(path, heading, citekey, digest)
    outline = existing_outline(path)
    if apply:
        write_unchanged("The pick", outline, held, after.text.encode("utf-8"))
    return DossierDropPickPayload(
        draft=draft_relpath(path),
        outline=draft_relpath(outline),
        heading=heading,
        citekey=citekey,
        digest=digest,
        entry=after.entry,
        label=after.label,
        applied=apply,
        prunable=_prunable(path, citekey, after.text),
    )
