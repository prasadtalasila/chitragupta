"""Who wrote each unit of the draft a carry takes text from. Writes nothing."""

from dataclasses import dataclass
from pathlib import Path

from chitragupta.core import events
from chitragupta.core.draft.authorship._backfill import RUN_PREFIX, from_snapshots
from chitragupta.core.draft.authorship._labels import Run, inferred
from chitragupta.core.draft.authorship._files import PERSON, me, reading, text_of
from chitragupta.core.draft.authorship._store import State, load, read_open, step
from chitragupta.core.draft.authorship._units import Unit, units
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier import draft_relpath


@dataclass(frozen=True)
class Origin:
    units: list[Unit]
    runs: list[Run]
    agents: dict[str, dict]


def _known(source: Path) -> State:
    """The source's labels as a report reads them. Writes nothing."""
    with reading(source):
        state = load(source)
        fresh = not state.entries
        if fresh:
            state = from_snapshots(source, state, [])
        # An open run may have written what no entry holds yet: a guess, not an observation.
        told = {"inferred": True} if fresh or read_open(source) is not None else None
        text, tex = text_of(source), is_latex(source)
        return step(state, text, tex, {"person": PERSON} if fresh else me(), told)[0]


def _named(who: str, source: Path) -> str:
    """A run worked out from a snapshot is named by its number, which another
    draft's snapshots share."""
    if who.startswith(RUN_PREFIX) and "@" not in who:
        return f"{who}@{draft_relpath(source)}"
    return who


def origin_of(source: Path) -> Origin:
    try:
        state = _known(source)
    except Exception as error:  # noqa: BLE001  # pylint: disable=broad-exception-caught
        # A damaged record never blocks a carry.
        events.note(
            f"[warning] who wrote the text in {source.name} could not be read, so the "
            f"carried words count as the person's: {error}"
        )
        found = units(text_of(source), is_latex(source))
        return Origin(found, [[PERSON, 1, True] for _ in found], {})
    marks = inferred(state.entries)
    runs = [
        [_named(who, source), 1, *([True] if mark else [])]
        for who, mark in zip(state.labels.authors, marks, strict=True)
    ]
    agents = {_named(who, source): told for who, told in state.labels.agents.items()}
    return Origin(state.units, runs, agents)
