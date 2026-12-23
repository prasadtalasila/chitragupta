"""Feeding one worker pool with whole documents and the pieces of long ones."""

import shutil
import tempfile
from collections import deque
from collections.abc import Callable, Iterable
from concurrent.futures import Future
from concurrent.futures.process import BrokenProcessPool
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from chitragupta.core.corpus import pdf_text
from chitragupta.core.corpus.pdf_split._book import Book, LongPdf, Pages
from chitragupta.core.corpus.pdf_split._deadline import piece_limit
from chitragupta.core.corpus.pdf_split._join import Joined
from chitragupta.core.corpus.pdf_split._piece import PieceJob, PieceResult, parse_piece


@dataclass(frozen=True)
class Layer:
    """What `sync` and enrichment do differently. The first three run in a worker, so they are
    pickled.
    """

    whole: Callable[[Any], Any]
    finish: Callable[[tuple[Any, Joined]], Any]
    converter_for: Callable[[int | None], Any]
    key: Callable[[Any], str]
    failed: Callable[[str, Exception], Any]
    say: Callable[[str], None]


@dataclass(frozen=True)
class _Running:
    key: str
    book: Book | None = None
    piece: Pages | None = None


class Dispatch:
    """Without a book every job is submitted at once. With one, only as many as there are workers,
    since a piece's size is decided when it is cut. Books go first, or `books_last` when one may be
    what killed the last pool.
    """

    def __init__(
        self,
        executor: Any,
        workers: int,
        jobs: Iterable[Any],
        books: list[Book],
        layer: Layer,
        *,
        books_last: bool = False,
    ) -> None:
        self.broken: BrokenProcessPool | None = None
        self._executor = executor
        self._overran = False
        self._books_last = books_last
        self._layer = layer
        self._books = sorted(books, key=lambda book: -book.pages)
        self._window = workers if books else None
        self._ready: deque = deque()
        self._jobs = deque(jobs)
        self._running: dict[Future, _Running] = {}
        self._directory = Path(tempfile.mkdtemp(prefix="chitragupta-split-")) if books else None
        for index, book in enumerate(self._books):
            book.directory = self._directory / str(index)
            book.directory.mkdir()

    def close(self) -> None:
        """Before the executor's `shutdown`, which forgets its processes."""
        if self._overran:
            # A stage docling abandoned may still be running, and would keep its worker, and so this
            # process, from exiting.
            pdf_text.terminate_workers(self._executor)
        if self._directory is not None:
            shutil.rmtree(self._directory, ignore_errors=True)

    def _next(self) -> tuple[_Running, Callable, Any] | None:
        if self._ready:
            return self._ready.popleft()
        if self._books_last:
            return self._next_whole() or self._next_piece()
        return self._next_piece() or self._next_whole()

    def _next_piece(self) -> tuple[_Running, Callable, Any] | None:
        for book in self._books:
            piece = book.next_piece()
            if piece is not None:
                return _Running(book.key, book, piece), parse_piece, self._piece_job(book, piece)
        return None

    def _next_whole(self) -> tuple[_Running, Callable, Any] | None:
        if not self._jobs:
            return None
        job = self._jobs.popleft()
        return _Running(self._layer.key(job)), self._layer.whole, job

    def _piece_job(self, book: Book, piece: Pages) -> PieceJob:
        return PieceJob(
            key=book.key,
            pdf_path=book.pdf_path,
            piece=piece,
            path=book.directory / f"{piece[0]}.json",
            threads=book.threads,
            limit=book.limit,
            converter_for=self._layer.converter_for,
        )

    def top_up(self) -> list[Future]:
        submitted: list[Future] = []
        while self.broken is None and (self._window is None or len(self._running) < self._window):
            following = self._next()
            if following is None:
                break
            running, work, argument = following
            try:
                future = self._executor.submit(work, argument)
            except BrokenProcessPool as exc:
                self.broken = exc
                break
            self._running[future] = running
            submitted.append(future)
        return submitted

    def land(self, future: Future) -> Any:
        """A document's result, or None while a book has pieces left. A dead pool is recorded, not
        raised, and leaves its documents without a result.
        """
        running = self._running.pop(future)
        try:
            result = future.result()
        except BrokenProcessPool as exc:
            self.broken = exc
            return None
        except Exception as exc:  # noqa: BLE001 -- this document's failure, not the batch's
            error = pdf_text.document_failure(exc)
            if running.piece is None:
                return self._layer.failed(running.key, error)
            result = PieceResult(0.0, error)
        if running.piece is None:
            if running.book is not None:
                shutil.rmtree(running.book.directory, ignore_errors=True)
            return result
        return self._piece_landed(running.book, running.piece, result)

    def _piece_landed(self, book: Book, piece: Pages, result: PieceResult) -> Any:
        self._overran = self._overran or result.overran
        if book.failed:
            return None
        pages = f"page {piece[0]}" if piece[0] == piece[1] else f"pages {piece[0]}-{piece[1]}"
        if result.error is not None:
            return self._give_up(book, pages, result.error)
        if not result.demoted:
            # For an overrun this is a lower bound, but it is what makes the next pieces smaller.
            book.timed(piece, result.seconds)
        if result.overran:
            if not book.halve(piece):
                return self._give_up(book, pages, _page_overran(book.limit, result.demoted))
            self._layer.say(
                f"  {book.key}: {pages} of {book.pages} ran past the {book.limit:.0f}s limit "
                "for one piece -- trying each half"
            )
            return None
        book.landed(piece, book.directory / f"{piece[0]}.json")
        self._layer.say(f"  {book.key}: {pages} of {book.pages} parsed in {result.seconds:.0f}s")
        if book.complete:
            joined = Joined(book.files, book.pages, book.stamp)
            self._ready.append((_Running(book.key, book), self._layer.finish, (book.job, joined)))
        return None

    def _give_up(self, book: Book, pages: str, error: Exception) -> Any:
        book.failed = True
        shutil.rmtree(book.directory, ignore_errors=True)
        if not isinstance(error, pdf_text.BackendUnavailable):
            named = pdf_text.ExtractionError(f"{pages} of {book.pages}: {error}")
            named.__dict__.update(error.__dict__)
            error = named
        return self._layer.failed(book.key, error)


def _page_overran(limit: float | None, demoted: bool) -> pdf_text.ExtractionError:
    error = pdf_text.ExtractionError(
        f"ran past {limit:.0f}s, the limit for one piece of a long PDF: a quarter of the smaller "
        "of [parser].stall_timeout and document_timeout -- raise that setting"
    )
    # On a worker that lost its GPU, the machine is the cause: retried next run, not recorded as a
    # setting to raise.
    if demoted:
        error.transient = True
    else:
        error.timed_out = True
    return error


def new_book(key: str, job: Any, pdf_path: str, threads: int | None, pdf: LongPdf) -> Book:
    return Book(key, job, pdf_path, pdf.pages, threads, piece_limit(), stamp=pdf.stamp)
