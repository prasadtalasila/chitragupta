"""`dossier skeleton`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_lines import Line, out, stdout_of
from chitragupta.core.draft.dossier._skeleton import DossierSkeletonPayload


def skeleton_lines(payload: DossierSkeletonPayload) -> Iterator[Line]:
    count = len(payload["sections"])
    yield out(f"Wrote {payload['outline']}: {payload['title']}, {count} headings.\n")
    for section in payload["sections"]:
        yield out(f"  {'#' * section['level']} {section['heading']}\n")


def render_skeleton(payload: DossierSkeletonPayload) -> str:
    return stdout_of(skeleton_lines(payload))
