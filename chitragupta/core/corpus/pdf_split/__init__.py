"""Splitting a long PDF across the docling worker pool and joining its pieces, for `sync` and the
enrichment layer. Imports `pdf_text`, never the reverse.
"""

from chitragupta.core.corpus.pdf_split._book import Book, job_count, long_pdfs
from chitragupta.core.corpus.pdf_split._deadline import piece_limit
from chitragupta.core.corpus.pdf_split._dispatch import Dispatch, Layer, new_book
from chitragupta.core.corpus.pdf_split._join import Joined

__all__ = [
    "Book",
    "Dispatch",
    "Joined",
    "Layer",
    "job_count",
    "long_pdfs",
    "new_book",
    "piece_limit",
]
