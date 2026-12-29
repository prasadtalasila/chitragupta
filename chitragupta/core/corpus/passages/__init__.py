"""Where a citekey's supporting text comes from, and whether it may be quoted.

One ladder, best first: the enrichment layer's Docling sidecar, the corpus layer's own, the parsed
text split on form feeds, then `pdftotext -layout` on the PDF. The two sidecars are separate files
because each layer must be able to invalidate its own.
`pdftotext -layout` splices two-column pages line by line, a collage when quoted, so a page-level
`Passage` carries `text=None`: the guarantee is structural, not advisory.
"""

import math
import subprocess
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Literal

from chitragupta.core import config
from chitragupta.core import ledger_paths, programs
from chitragupta.core.citekey_safety import citekey_path, citekey_problem

# Re-exported; `__all__` marks the imports as used.
from chitragupta.core.corpus.passages._records import PASSAGE_LABELS, passage_records
from chitragupta.core.corpus.passages._sidecar import (
    SidecarUnreadable,
    clear_enrichment_sidecar,
    clear_sidecar,
    read_records,
    sidecar_path,
    sidecar_state,
    write_sidecar,
)
from chitragupta.core.corpus.passages._words import distinctive

__all__ = [
    "Passage",
    "PASSAGE_LABELS",
    "SidecarUnreadable",
    "Source",
    "clear_enrichment_sidecar",
    "clear_sidecar",
    "corpus_passages",
    "distinctive",
    "passage_records",
    "read_records",
    "sidecar_path",
    "sidecar_state",
    "source_passages",
    "write_sidecar",
]


Source = Literal["docling", "pages"]


@dataclass
class Passage:
    """`text` is None when the source couldn't be read in reading order: the passage stands for a
    whole page and must not be quoted.
    """

    page: int | None
    words: set[str]
    text: str | None = None
    label: str | None = None
    # For display only: tests/core/draft/test_page_text_readers.py fails when another module reads
    # it.
    page_text: str | None = None
    # Left, top, right, bottom, in PDF points from the page's bottom-left corner.
    box: list[float] | None = None

    @property
    def quotable(self) -> bool:
        return self.text is not None

    @property
    def source(self) -> Source:
        return "docling" if self.text is not None else "pages"


def _page_number(raw) -> int | None:
    """The sidecar may be hand-edited, so anything that is not a page a reader could turn to becomes
    None. `bool` is excluded explicitly, or `True` would read as page 1.
    """
    if isinstance(raw, bool) or not isinstance(raw, int) or raw < 1:
        return None
    return raw


def _box(raw) -> list[float] | None:
    if not isinstance(raw, list) or len(raw) != 4:
        return None
    if not all(isinstance(side, (int, float)) and math.isfinite(side) for side in raw):
        return None
    return raw


def _ledger_row(con, citekey: str) -> Any:
    row = con.execute(
        "SELECT parsed_path, pdf_path, title, status FROM items WHERE citekey = ?", (citekey,)
    ).fetchone()
    return row


# Asked before any rung: a dropped key keeps its sidecars and a failed re-parse keeps old text, so
# only a `parsed` row's files are current.
def _not_current(row) -> str | None:
    """None if they may."""
    if row is None:
        return "not found in the corpus"
    if row[3] != "parsed":
        return f"status is {row[3]} -- no current parsed text"
    return None


def _from_sidecar(path: Path) -> list[Passage] | None:
    try:
        records = read_records(path)
    except SidecarUnreadable:
        # Page-level costs nothing lasting: `sync` re-parses a document with an unreadable sidecar.
        return None
    if not records:
        return None
    found = []
    for rec in records:
        if not isinstance(rec, dict):
            continue
        text = rec.get("text")
        text = text.strip() if isinstance(text, str) else ""
        if not text:
            continue
        label = rec.get("label")
        found.append(
            Passage(
                page=_page_number(rec.get("page")),
                words=distinctive(text),
                text=text,
                label=label if isinstance(label, str) else None,
                box=_box(rec.get("bbox")),
            )
        )
    return found or None


def _from_pages(raw: str) -> list[Passage]:
    """Not quotable. A blank page is dropped but keeps its number, so pages match what a reader
    turns to.
    """
    return [
        Passage(page=i, words=distinctive(page), page_text=page.strip("\r\n"))
        for i, page in enumerate(raw.split("\f"), 1)
        if page.strip()
    ]


def structural_passages(citekey: str) -> list[Passage] | None:
    """The two sidecars only, or None if neither is there to read: a whole-page fallback would
    wrongly read as "no abstract" to a caller that needs structure.
    """
    if citekey_problem(citekey):
        return None
    # Rung 1 first: the richer parse.
    for path in (
        citekey_path(config.DOCLING_DIR, citekey, ".passages.json"),
        sidecar_path(citekey),
    ):
        sidecar = _from_sidecar(path)
        if sidecar:
            return sidecar
    return None


def corpus_passages(citekey: str) -> list[Passage] | None:
    """What *this* layer's own parse recorded, for callers that must not move when
    `chitragupta.enrich` runs.
    """
    return _from_sidecar(sidecar_path(citekey))


def source_passages(con, citekey: str) -> tuple[list[Passage], str | None]:
    """Also returns a reason, set when there are none."""
    # Citekeys may come from a draft, where a citation accepts nearly anything, so the stem is
    # validated before it is a path.
    problem = citekey_problem(citekey)
    if problem:
        return [], f"citekey is unsafe as a filename stem: {problem}"
    row = _ledger_row(con, citekey)
    stale = _not_current(row)
    if stale:
        return [], stale
    sidecar = structural_passages(citekey)
    if sidecar:
        return sidecar, None

    # Both columns are confined before either is opened: the PDF path is handed to `pdftotext`, so
    # an unconfined row would run a subprocess over an arbitrary host file.
    parsed_path = ledger_paths.parsed_file(row[0])
    pdf_path = ledger_paths.pdf_file(row[1])
    single_page: list[Passage] = []
    if parsed_path and parsed_path.exists():
        raw = parsed_path.read_text(encoding="utf-8", errors="replace")
        found = _from_pages(raw)
        # No form feeds yields one "page", every hit p.1: try the PDF.
        if len(found) > 1:
            return found, None
        # Held, not discarded: one page at p.1 beats none when rung 4 cannot do better.
        single_page = found

    if pdf_path and pdf_path.exists():
        return _from_pdf(str(pdf_path), single_page)

    if single_page:
        return single_page, None
    return [], "no parsed text with page breaks and no readable PDF"


def _from_pdf(pdf_path: str, single_page: list[Passage]) -> tuple[list[Passage], str | None]:
    """Falls back to `single_page`, rung 3's held result."""
    try:
        # Explicit encoding and errors: strict handling would raise on one bad byte and end the
        # whole report.
        out = subprocess.run(
            [programs.require_program("pdftotext"), "-layout", pdf_path, "-"],
            capture_output=True,
            check=True,
            encoding="utf-8",
            errors="replace",
            # A malformed PDF can hang poppler; a timeout takes the same fallback.
            timeout=config.PARSER_DOCUMENT_TIMEOUT,
        )
    except (OSError, subprocess.CalledProcessError, subprocess.TimeoutExpired) as exc:
        if single_page:
            return single_page, None
        return [], f"couldn't run pdftotext on the PDF ({exc})"
    from_pdf = _from_pages(out.stdout)
    if from_pdf:
        return from_pdf, None
    if single_page:
        return single_page, None
    return [], "the PDF has no extractable text layer -- it may be scanned images"
