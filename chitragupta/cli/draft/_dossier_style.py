"""`dossier style`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_lines import Line, out, stdout_of
from chitragupta.core.draft.dossier._style import DossierStylePayload


def _check_lines(payload: DossierStylePayload) -> Iterator[Line]:
    yield out(f"Checked {payload['path']}: {payload['source']}\n")
    for key, runs in payload["copied"].items():
        for run in runs:
            yield out(f"  [copied] {key}: {run}\n")
    for key, state in payload["note_states"].items():
        yield out(f"  [note {state}] {key}\n")
    for line in payload["unreadable"]:
        yield out(f"  [unreadable] {line}\n")


def style_lines(payload: DossierStylePayload) -> Iterator[Line]:
    if payload["check"]:
        yield from _check_lines(payload)
        return
    yield out(f"Wrote {payload['path']}: {payload['source']}\n")
    for row in payload["rows"]:
        yield out(f"  {row['feature']}: {row['low']} to {row['high']} ({row['papers']} papers)\n")
    for notice in payload["edited"]:
        yield out(f"  [kept] {notice}\n")


def render_style(payload: DossierStylePayload) -> str:
    return stdout_of(style_lines(payload))
