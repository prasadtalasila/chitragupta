"""`draft book status`: the last assembly of a book, as its status file holds it."""

from pathlib import Path

from chitragupta.core import results
from chitragupta.core.draft import spec
from chitragupta.core.draft.book._status import read_status
from chitragupta.core.draft.book._types import AssembleStatus
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.spec._pipeline import book_tex
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional

STATUS = Invocation("draft book status", Positional("book", kind="path"))


class BookStatusPayload(Envelope, results.Noted):
    book: str
    folder: str
    assembly: AssembleStatus | None


@results.command(STATUS)
def build_book_status(book: str) -> BookStatusPayload:
    spec.spec_dir(Path(book))
    folder = book_tex(Path(book)).parent
    return BookStatusPayload(
        book=draft_relpath(Path(book)), folder=draft_relpath(folder), assembly=read_status(folder)
    )
