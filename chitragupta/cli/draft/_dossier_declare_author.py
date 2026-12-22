"""`dossier declare-author`'s text."""

from collections.abc import Iterator

from chitragupta.cli.draft._dossier_lines import Line, out, stdout_of
from chitragupta.core.draft.dossier._declare_author import DossierDeclareAuthorPayload


def _count(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


def declare_author_lines(payload: DossierDeclareAuthorPayload) -> Iterator[Line]:
    who, draft, snapshot = payload["author"], payload["draft"], payload["snapshot"]
    upto = "" if snapshot is None else f", up to snapshot {snapshot}"
    if payload["units"]:
        yield out(
            f"Declared {who} the author of {_count(payload['units'], 'unit')} of {draft}{upto}.\n"
        )
    else:
        steps = _count(payload["steps"], "earlier step")
        yield out(
            f"Declared {who} the author of {steps} of {draft}{upto}. "
            "No word of the present text changes author.\n"
        )


def render_declare_author(payload: DossierDeclareAuthorPayload) -> str:
    return stdout_of(declare_author_lines(payload))
