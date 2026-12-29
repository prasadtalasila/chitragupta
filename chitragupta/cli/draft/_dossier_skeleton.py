"""`dossier skeleton`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_command import Command, ERROR
from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier._skeleton import DossierSkeletonPayload, build_dossier_skeleton
from chitragupta.core.refusals import Conflict, NotFound


def skeleton_lines(payload: DossierSkeletonPayload) -> Iterator[Line]:
    count = len(payload["sections"])
    yield out(f"Wrote {payload['outline']}: {payload['title']}, {count} headings.\n")
    for section in payload["sections"]:
        yield out(f"  {'#' * section['level']} {section['heading']}\n")


COMMANDS = {
    "skeleton": Command(
        build_dossier_skeleton,
        lambda a: build_dossier_skeleton(a.draft),
        skeleton_lines,
        {NotFound: ERROR, Conflict: ERROR, DossierError: ERROR},
    ),
}
