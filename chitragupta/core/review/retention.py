"""How much of each agent run's text is still in the draft, per section.

Reads the draft's snapshots in order (`dossier versions --all` lists them)
and the live draft, carrying a label for every word (`_retention_attribute`).
A continuous aid (R3): a person reads it; no agenda, baseline or loop acts
on it. Deterministic, no model.

Usage:
    python -m chitragupta.review retention content/drafts/<topic>/<draft>.md
    python -m chitragupta.review retention content/drafts/<topic>/<draft>.md --write
"""

from collections.abc import Sequence
from pathlib import Path
from typing import TypedDict

from chitragupta.core import results, review
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier._versions import (
    AGENT_RUN,
    MARK_REVISION,
    Snapshot,
    list_versions,
)
from chitragupta.core.draft.dossier._versions_figures import _as_read_text
from chitragupta.core.draft.spec import digest
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _retention_render
from chitragupta.core.review._retention_render import NO_RUNS
from chitragupta.core.review._retention_attribute import PERSON, Attributed, State, attribute


class RetentionRow(TypedDict):
    section: str
    run: str
    skill: str
    written: int
    kept: int
    percent: int


class RetentionTotal(TypedDict):
    written: int
    kept: int
    percent: int


class RetentionRun(TypedDict):
    run: str
    skill: str
    taken_at: str


class TintRange(TypedDict):
    line: int
    start: int
    end: int
    run: str
    text: str


class RetentionReport(review.AidEnvelope):
    rows: list[RetentionRow]
    total: RetentionTotal
    runs: list[RetentionRun]
    tint: list[TintRange]
    counted: str


class RetentionPayload(RetentionReport, results.Noted):
    written: dict[str, str]


def _is_start(before: Snapshot, end: Snapshot) -> bool:
    if before.trigger == AGENT_RUN and before.phase == "start":
        return True
    if before.trigger == AGENT_RUN:
        # Only a webapp turn's own end follows a skill's end with nothing between: each
        # turn opens with a start, while a later skill in a terminal session may follow
        # edits made in an editor, which no snapshot saw.
        return end.skill is None and bool(end.session) and before.session == end.session
    return before.trigger == MARK_REVISION and before.session is not None


def step_of(versions: list[Snapshot], index: int) -> str | None:
    snap = versions[index]
    if snap.trigger != AGENT_RUN or snap.phase != "end" or index == 0:
        return PERSON
    return snap.ref if _is_start(versions[index - 1], snap) else PERSON


def _text(path: Path) -> str | None:
    try:
        return _as_read_text(path.read_bytes())
    except (OSError, UnicodeDecodeError):
        return None


def states(draft: Path, notes: list[str]) -> tuple[list[State], list[Snapshot]]:
    tex = is_latex(draft)
    versions = list_versions(draft)
    live = _text(draft)
    if live is None:
        raise UsageRefused(f"{draft} is not readable UTF-8 text, so its words cannot be counted.")
    found = []
    for i, snap in enumerate(versions):
        text = _text(snap.source)
        if text is None:
            notes.append(f"Snapshot {snap.path.name} has no readable draft copy; it was skipped.")
        else:
            found.append(State(text, snap.fingerprint, step_of(versions, i), tex))
    return [*found, State(live, digest(live), PERSON, tex)], versions


def compute(draft: Path, notes: list[str]) -> tuple[Attributed, State, list[Snapshot]]:
    found, versions = states(draft, notes)
    return attribute(found), found[-1], versions


INVOCATION = Invocation(
    "review retention",
    Positional("draft", kind="path"),
    Flag("write", "--write"),
    Option("formats", "--formats", kind="csv", default=review.FORMATS),
)


@results.command(INVOCATION)
def build_retention(
    draft: Path,
    *,
    formats: Sequence[str] = review.FORMATS,
    write: bool = False,
    envelope: Envelope,
    notes: list[str],
) -> RetentionPayload:
    path = review.reviewable(draft)
    attributed, live, versions = compute(path, notes)
    if not any(snap.trigger == AGENT_RUN for snap in versions):
        notes.append(NO_RUNS)
    command = envelope["command"]
    report = _retention_render.payload(path, command, attributed, live, versions)
    payload = review.placed(envelope, report)
    written = review.show_then_file(
        path,
        "retention",
        payload,
        lambda: _retention_render.render_markdown(report, command),
        formats,
        filing=write,
        notes=notes,
    )
    return RetentionPayload(**payload, written=written)
