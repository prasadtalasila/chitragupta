"""Putting a split PDF's pieces back together as one docling document."""

import types
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from chitragupta.core.corpus import pdf_text
from chitragupta.core.corpus.pdf_split._book import fingerprint
from chitragupta.core.corpus.pdf_split._mend import mend


def _check_pages(found: list[int], pages: int) -> None:
    if found != list(range(1, pages + 1)):
        missing = sorted(set(range(1, pages + 1)) - set(found))
        raise pdf_text.ExtractionError(
            f"the joined parse does not hold each of the PDF's {pages} pages once"
            + (f" (missing: {', '.join(map(str, missing[:10]))})" if missing else "")
        )


def join(files: list[tuple[int, Path]], pages: int) -> Any:
    from docling_core.types.doc import DoclingDocument

    pieces = [
        DoclingDocument.model_validate_json(path.read_text(encoding="utf-8"))
        for _first, path in sorted(files)
    ]
    # Checked before joining: `concatenate` renumbers pages to follow on, which would hide a gap.
    _check_pages([page for piece in pieces for page in sorted(piece.pages)], pages)
    joined = DoclingDocument.concatenate(pieces)
    joined.name = pieces[0].name
    mend(joined, [max(piece.pages) for piece in pieces[:-1]])
    return joined


@dataclass(frozen=True)
class Joined:
    """Stands in for a docling converter, so each layer writes a split PDF's outputs with the code
    that writes a whole one's.
    """

    files: list[tuple[int, Path]]
    pages: int
    stamp: tuple[int, int]

    def convert(self, pdf_path: str) -> Any:
        if fingerprint(pdf_path) != self.stamp:
            error = pdf_text.ExtractionError("the PDF changed while it was being parsed")
            error.transient = True
            raise error
        return types.SimpleNamespace(
            document=join(self.files, self.pages), status=types.SimpleNamespace(name="SUCCESS")
        )
