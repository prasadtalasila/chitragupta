"""`dossier style`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_lines import Line, out, stdout_of
from chitragupta.core.draft.dossier._style import DossierStylePayload


def style_lines(payload: DossierStylePayload) -> Iterator[Line]:
    yield out(f"Wrote {payload['path']}: {payload['source']}\n")
    for row in payload["rows"]:
        yield out(f"  {row['feature']}: {row['low']} to {row['high']} ({row['papers']} papers)\n")
    for notice in payload["edited"]:
        yield out(f"  [kept] {notice}\n")


def render_style(payload: DossierStylePayload) -> str:
    return stdout_of(style_lines(payload))
