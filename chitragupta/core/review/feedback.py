"""`review feedback`: an agent's comments on one section, checked and printed. The agent hands them
over in `feedback.json` in the draft's dossier, since the command policy lets no citation onto a
command line. The file is deleted as soon as it is read: a comment is kept nowhere. A person reads
the comments, and nothing acts on one.
"""

import json
from collections.abc import Mapping
from dataclasses import replace
from pathlib import Path
from typing import NamedTuple, TypedDict

from chitragupta.core import results, review
from chitragupta.core.draft import authorship, citation_gate, quotes
from chitragupta.core.draft.dossier import FEEDBACK_JSON, dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._runs import run_session
from chitragupta.core.draft.dossier._versions_figures import _as_read_text
from chitragupta.core.envelope import Envelope
from chitragupta.core.fingerprint import fingerprint
from chitragupta.core.invocation import Flag, Invocation, Positional
from chitragupta.core.refusals import NotFound, UsageRefused
from chitragupta.core.review import _feedback_checks
from chitragupta.core.review._claim_span import ClaimSpan, span_at
from chitragupta.core.review._feedback_checks import FeedbackComment, Said
from chitragupta.core.review._feedback_sections import lines_of
from chitragupta.core.review._rewrite_evidence import kept_for

MAX_COMMENTS = 20
MAX_TEXT = 2000
MAX_FILE = 100_000
# The webapp's agent stream cuts a command's output at 16 KiB, and a cut document shows no card.
MAX_PRINTED = 12_000


class FeedbackRun(TypedDict):
    id: str
    harness: str
    session: str


class FeedbackPayload(Envelope, results.Noted):
    draft: str
    section: str | None
    # The heading's line, which tells sections of one title apart.
    section_line: int
    fingerprint: str
    comments: list[FeedbackComment]
    dropped: list[str]
    # A rewrite could cite the draft's kept evidence too.
    ground: bool
    run: FeedbackRun | None


class FeedbackPlace(TypedDict):
    id: str
    line: int
    span: ClaimSpan
    quote: str


class FeedbackPlaced(TypedDict):
    fingerprint: str
    places: list[FeedbackPlace]


class Asked(NamedTuple):
    section: str | None
    line: int | None
    comments: list[Said]


class Checked(NamedTuple):
    section_line: int
    fingerprint: str
    comments: list[FeedbackComment]
    dropped: list[str]


def _said(raw: object, number: int) -> Said:
    if not isinstance(raw, dict):
        raise UsageRefused(f"Comment {number} is not an object.")
    if raw.get("kind") not in _feedback_checks.KINDS:
        raise UsageRefused(f"Comment {number}'s `kind` is question, note or rewrite.")
    for name in ("quote", "text"):
        value = raw.get(name)
        if not isinstance(value, str) or not value.strip() or len(value) > MAX_TEXT:
            raise UsageRefused(
                f"Comment {number}'s `{name}` is text, at most {MAX_TEXT} characters."
            )
    return Said(kind=raw["kind"], quote=raw["quote"], text=raw["text"])


def asked_of(raw: object) -> Asked:
    if not isinstance(raw, dict):
        raise UsageRefused(f"{FEEDBACK_JSON} holds one object.")
    section, line, comments = raw.get("section"), raw.get("line"), raw.get("comments")
    if section is not None and not isinstance(section, str):
        raise UsageRefused("`section` is a heading's title, or null for the text above the first.")
    if line is not None and (not isinstance(line, int) or isinstance(line, bool)):
        raise UsageRefused("`line` is the heading's line number.")
    if not isinstance(comments, list):
        raise UsageRefused("`comments` is a list.")
    if not comments:
        raise UsageRefused("Give at least one comment.")
    if len(comments) > MAX_COMMENTS:
        raise UsageRefused(f"Give at most {MAX_COMMENTS} comments.")
    return Asked(section, line, [_said(one, n) for n, one in enumerate(comments, 1)])


def _read(draft: Path) -> tuple[bytes, str]:
    """The text has the line ends the editor shows."""
    data = draft.read_bytes()
    try:
        return data, _as_read_text(data)
    except UnicodeDecodeError as exc:
        raise UsageRefused(f"{draft_relpath(draft)} is not UTF-8 text.") from exc


def check(draft: Path, asked: Asked, ground: bool = False) -> Checked:
    data, text = _read(draft)
    first, last = lines_of(text, draft.suffix, asked.section, asked.line)
    place = _feedback_checks.Place(draft, text, first, last, citation_gate.citable()[0])
    if ground:
        section = "\n".join(text.split("\n")[first - 1 : last])
        place = replace(place, also=frozenset(kept_for(draft, section, place.cited).blocks))
    kept: dict[str, FeedbackComment] = {}
    dropped = []
    for number, said in enumerate(asked.comments, 1):
        try:
            comment = _feedback_checks.checked(said, place)
        except _feedback_checks.LeftOut as why:
            dropped.append(f"Comment {number} of those given was left out: {why}")
        else:
            kept.setdefault(comment["id"], comment)
    return Checked(first, fingerprint([draft], {draft: data}), list(kept.values()), dropped)


def place(draft: Path, asked: Mapping[str, str]) -> FeedbackPlaced:
    """A quote not in the draft exactly once is left out."""
    data, text = _read(draft)
    places = []
    for ident, quote in asked.items():
        found = quotes.only(text, quote)
        if found is not None:
            span = span_at(text, *found)
            here = FeedbackPlace(
                id=ident, line=span["from_line"], span=span, quote=text[slice(*found)]
            )
            places.append(here)
    return FeedbackPlaced(fingerprint=fingerprint([draft], {draft: data}), places=places)


def _taken(draft: Path) -> object:
    """The file is gone before anything reads into its content."""
    path = dossier_dir(draft) / FEEDBACK_JSON
    if not path.is_file():
        where = draft_relpath(path.parent)
        raise NotFound(f"Write {FEEDBACK_JSON} in {where} first; --help shows its shape.")
    try:
        if path.stat().st_size > MAX_FILE:
            raise UsageRefused(f"{FEEDBACK_JSON} is too long: at most {MAX_FILE} bytes.")
        data = path.read_bytes()
    finally:
        path.unlink()
    try:
        return json.loads(data)
    except ValueError as exc:
        raise UsageRefused(f"{FEEDBACK_JSON} is not JSON: {exc}") from exc


INVOCATION = Invocation(
    "review feedback", Positional("draft", kind="path"), Flag("ground", "--ground")
)


@results.command(INVOCATION)
def build_feedback(draft: str, *, ground: bool = False) -> FeedbackPayload:
    path = review.reviewable(Path(draft))
    # Before the handoff is taken: a refusal here must not cost the comments.
    _read(path)
    asked = asked_of(_taken(path))
    found = check(path, asked, ground)
    where = run_session()
    payload = FeedbackPayload(
        draft=draft_relpath(path),
        section=asked.section,
        section_line=found.section_line,
        fingerprint=found.fingerprint,
        comments=found.comments,
        dropped=found.dropped,
        ground=ground,
        run=None if where is None else FeedbackRun(**authorship.run_now(path, where)),
    )
    if len(json.dumps(payload, indent=2)) > MAX_PRINTED:
        raise UsageRefused("The comments are too long to print. Give fewer, or shorter ones.")
    return payload
