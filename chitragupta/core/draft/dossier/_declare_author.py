"""`dossier declare-author`: a person says who wrote the text of a draft that
nothing recorded. A person's command, never an agent's: it says who gets
the credit."""

from pathlib import Path

from chitragupta.core import results
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional


class DossierDeclareAuthorPayload(Envelope, results.Noted):
    draft: str
    author: str
    snapshot: str | None
    units: int
    steps: int


def counted(number: int, noun: str) -> str:
    return f"{number} {noun}" if number == 1 else f"{number} {noun}s"


DECLARE_AUTHOR = Invocation(
    "draft dossier declare-author",
    Positional("draft", kind="path"),
    Option("author", "--author"),
    Option("at", "--at"),
    Flag("unrecorded", "--unrecorded"),
    # An old draft's history is worked out from every snapshot: seconds with many.
    slow=True,
)


@results.command(DECLARE_AUTHOR)
def build_dossier_declare_author(
    draft: str, author: str, *, at: str | None = None, unrecorded: bool = False
) -> DossierDeclareAuthorPayload:
    # Deferred: `core.draft.authorship` imports this package.
    from chitragupta.core.draft.authorship import Claim, declare

    told = declare(Path(draft), Claim(author, at, unrecorded))
    return DossierDeclareAuthorPayload(
        draft=draft_relpath(Path(draft)),
        author=author,
        snapshot=told.snapshot,
        units=told.units,
        steps=told.steps,
    )
