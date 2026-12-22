"""The live draft's labels, for a report. Writes nothing: an entry written
here during an agent run would credit the run's words to the person."""

from dataclasses import dataclass
from pathlib import Path

from chitragupta.core.draft.authorship._backfill import from_snapshots
from chitragupta.core.draft.authorship._labels import Labels
from chitragupta.core.draft.authorship._files import PERSON, me, reading, text_of
from chitragupta.core.draft.authorship._store import load, read_open, step
from chitragupta.core.draft.authorship._units import Unit
from chitragupta.core.draft.citation_gate import is_latex


@dataclass(frozen=True)
class Labelled:
    units: list[Unit]
    labels: Labels
    text: str
    unrecorded: bool
    run_open: bool


def labelled(draft: Path, notes: list[str]) -> Labelled:
    with reading(draft):
        return _labelled(draft, notes)


def _labelled(draft: Path, notes: list[str]) -> Labelled:
    text = text_of(draft)
    state = load(draft)
    by = me()
    if not state.entries:
        state, by = from_snapshots(draft, state, notes), {"person": PERSON}
    state, entry = step(state, text, is_latex(draft), by)
    return Labelled(
        state.units, state.labels, text, entry is not None, read_open(draft) is not None
    )
