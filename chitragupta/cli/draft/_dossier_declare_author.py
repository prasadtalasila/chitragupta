"""`dossier declare-author`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_command import Command, ERROR
from chitragupta.cli.draft._dossier_lines import Line, out
from chitragupta.core.draft.dossier._declare_author import (
    DossierDeclareAuthorPayload,
    build_dossier_declare_author,
)
from chitragupta.core.refusals import Refusal
from chitragupta.core.wording import counted


def declare_author_lines(payload: DossierDeclareAuthorPayload) -> Iterator[Line]:
    who, draft, snapshot = payload["author"], payload["draft"], payload["snapshot"]
    upto = "" if snapshot is None else f", up to snapshot {snapshot}"
    if payload["units"]:
        yield out(
            f"Declared {who} the author of {counted(payload['units'], 'unit')} of {draft}{upto}.\n"
        )
    else:
        steps = counted(payload["steps"], "step")
        yield out(
            f"Declared {who} the author of {steps} of {draft}{upto}. "
            "No word of the present text changes author.\n"
        )


COMMANDS = {
    "declare-author": Command(
        build_dossier_declare_author,
        lambda a: build_dossier_declare_author(a.draft, a.author, at=a.at, unrecorded=a.unrecorded),
        declare_author_lines,
        {Refusal: ERROR},
    ),
}
