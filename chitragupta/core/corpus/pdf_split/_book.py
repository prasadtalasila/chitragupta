"""Which pages of a long PDF to parse next, sized from how fast its earlier pieces went."""

import math
import os
import statistics
from collections.abc import Iterable
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

from chitragupta.core import config

START_PAGES = 10
MIN_PAGES = 2
MAX_PAGES = 20
SPLIT_ABOVE = 4 * START_PAGES

# What a piece aims for when no timeout is set, and so no limit to take half of.
_UNLIMITED_TARGET_SECONDS = 225.0

Pages = tuple[int, int]


@dataclass(frozen=True)
class LongPdf:
    pages: int
    # Taken before the count, so a PDF replaced after it is refused, not joined at the old length.
    stamp: tuple[int, int]


def fingerprint(pdf_path: str) -> tuple[int, int]:
    st = os.stat(pdf_path)
    return st.st_size, st.st_mtime_ns


def _page_count(pdf_path: str) -> int:
    import pypdfium2

    pdf = pypdfium2.PdfDocument(pdf_path)
    try:
        return len(pdf)
    finally:
        pdf.close()


def long_pdfs(items: Iterable[tuple[str, str]]) -> dict[str, LongPdf]:
    """The PDFs worth splitting; none without a pool to spread them over. One
    that cannot be counted is left out: docling parses it whole and reports the real fault.
    """
    found: dict[str, LongPdf] = {}
    if config.PARSER_WORKERS == 1:
        return found
    for key, pdf_path in items:
        try:
            stamp = fingerprint(pdf_path)
            pages = _page_count(pdf_path)
        except Exception:  # noqa: BLE001 -- see the docstring
            continue
        if pages > SPLIT_ABOVE:
            found[key] = LongPdf(pages, stamp)
    return found


def job_count(documents: int, long: dict[str, LongPdf]) -> int:
    """For `resolve_workers`: counted as one job, a book synced alone would get one worker."""
    return documents - len(long) + sum(math.ceil(pdf.pages / START_PAGES) for pdf in long.values())


@dataclass
class Book:
    key: str
    job: Any
    pdf_path: str
    pages: int
    threads: int | None
    limit: float | None
    stamp: tuple[int, int] = (0, 0)
    directory: Path = Path()
    failed: bool = False
    files: list[tuple[int, Path]] = field(default_factory=list)
    _uncut: int = 1
    _again: list[Pages] = field(default_factory=list)
    _parsed: int = 0
    _seconds_per_page: list[float] = field(default_factory=list)

    @property
    def complete(self) -> bool:
        return self._parsed == self.pages

    def _size(self) -> int:
        if not self._seconds_per_page:
            return START_PAGES
        target = self.limit / 2 if self.limit else _UNLIMITED_TARGET_SECONDS
        rate = max(statistics.median(self._seconds_per_page), 1e-3)
        return min(MAX_PAGES, max(MIN_PAGES, int(target / rate)))

    def next_piece(self) -> Pages | None:
        if self.failed:
            return None
        if self._again:
            return self._again.pop(0)
        if self._uncut > self.pages:
            return None
        first = self._uncut
        last = min(self.pages, first + self._size() - 1)
        self._uncut = last + 1
        return first, last

    def timed(self, piece: Pages, seconds: float) -> None:
        self._seconds_per_page.append(seconds / (piece[1] - piece[0] + 1))

    def landed(self, piece: Pages, path: Path) -> None:
        self._parsed += piece[1] - piece[0] + 1
        self.files.append((piece[0], path))

    def halve(self, piece: Pages) -> bool:
        """Queue its halves; False when it is one page and cannot be halved."""
        first, last = piece
        if first == last:
            return False
        middle = (first + last) // 2
        self._again += [(first, middle), (middle + 1, last)]
        return True
