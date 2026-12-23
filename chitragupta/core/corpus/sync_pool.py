"""The parse-dispatch engine: fan documents out across a worker pool and collect each one's result.
No ledger or bib awareness.
"""

import logging
import os
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from typing import Literal, TypedDict

from chitragupta.core import config, events
from chitragupta.core.corpus import pdf_split, pdf_text
from chitragupta.core.draft import passages

logger = logging.getLogger("chitragupta.sync")

_ParseResult = tuple[str, str | None, Exception | None]

# Called the moment a result lands; `sync` writes the ledger row here (#961), so Ctrl+C or a pool
# failure keeps every finished parse.
OnLanded = Callable[[str, str | None, Exception | None], None]

Outcome = Literal["parsed", "failed", "backend_unavailable"]


class ParseProgress(TypedDict):
    kind: Literal["progress"]
    done: int
    total: int
    citekey: str
    outcome: Outcome


def _outcome(exc: Exception | None) -> Outcome:
    if exc is None:
        return "parsed"
    if isinstance(exc, pdf_text.BackendUnavailable):
        return "backend_unavailable"
    return "failed"


def _progress(done: int, total: int, citekey: str, exc: Exception | None) -> None:
    events.emit(
        ParseProgress(
            kind="progress", done=done, total=total, citekey=citekey, outcome=_outcome(exc)
        )
    )
    # On stderr, so stdout stays diffable.
    logger.info("[%d/%d] %s", done, total, citekey)


def _executor_for(workers: int) -> ProcessPoolExecutor | ThreadPoolExecutor:
    """Processes for docling, which holds the GIL; threads for pdftotext, a subprocess that releases
    it.
    """
    if config.PARSER == "docling":
        return pdf_text.docling_process_pool(workers, logger.warning)
    return ThreadPoolExecutor(max_workers=workers)


def _pdf_size(path: str) -> int:
    """0 if the file can't be stat'd; only used to sort, and the parse reports the real error."""
    try:
        return os.path.getsize(path)
    except OSError:
        return 0


def _parse_serial(refs, on_landed: OnLanded) -> Iterator[_ParseResult]:
    """No executor and no pickling."""
    for ref in refs:
        try:
            result = ref.citekey, str(pdf_text.extract_text(ref.pdf_path, ref.citekey)), None
        except (pdf_text.ExtractionError, pdf_text.BackendUnavailable) as exc:
            result = ref.citekey, None, exc
        except Exception as exc:  # noqa: BLE001 -- see pdf_text.document_failure
            result = ref.citekey, None, pdf_text.document_failure(exc)
        on_landed(*result)
        yield result


def _extract_joined(work: tuple) -> _ParseResult:
    job, joined = work
    return pdf_text.extract_one(job, converter=joined)


def _failed(citekey: str, exc: Exception) -> _ParseResult:
    return citekey, None, exc


def _layer() -> pdf_split.Layer:
    return pdf_split.Layer(
        whole=pdf_text.extract_one,
        finish=_extract_joined,
        converter_for=pdf_text._docling_converter,
        key=lambda job: job[1],
        failed=_failed,
        say=logger.info,
    )


def _drain_pool(
    executor, jobs, stalled, on_landed: OnLanded, *, workers: int = 1, books=()
) -> tuple[dict, Exception | None]:
    """Returns what was collected plus the pool's break, if any. Not `map()`, which yields in input
    order and would lose finished work to a break. Not `with executor`, whose shutdown(wait=True)
    makes Ctrl+C drain the whole queue.
    """
    results = {}
    done = 0
    total = len(jobs) + len(books)
    dispatch = pdf_split.Dispatch(executor, workers, jobs, list(books), _layer())
    try:
        with pdf_text.interrupt_guard(
            executor, lambda: f"{done}/{total} document(s) parsed", dispatch.close
        ):
            futures = dispatch.top_up()
            for future in pdf_text.as_they_land(
                futures, executor, stalled, logger.warning, dispatch.top_up
            ):
                landed = dispatch.land(future)
                if landed is None:
                    continue
                citekey, out_path, exc = landed
                results[citekey] = (out_path, exc)
                on_landed(citekey, out_path, exc)
                done += 1
                _progress(done, total, citekey, exc)
    except KeyboardInterrupt:
        # terminate_workers before shutdown (see pdf_text.as_they_land, #698).
        pdf_text.terminate_workers(executor)
        executor.shutdown(wait=False, cancel_futures=True)
        logger.warning(
            "interrupted after %d/%d document(s) -- work already finished "
            "is kept; re-run to continue.",
            done,
            total,
        )
        raise
    finally:
        dispatch.close()
        executor.shutdown(wait=False)
    return results, dispatch.broken


def _account_for_unfinished(refs, results: dict, broken, stalled, on_landed: OnLanded) -> None:
    """Transient, since they never got a fair attempt and must be retried. Mutates `results`."""
    if broken is not None:
        # Reported per document, so the run still writes its ledger and exits nonzero.
        logger.warning(
            "WARNING a parse worker died (%s) -- the documents it had not "
            "finished are reported as failures below. A lower "
            "[parser].workers is the usual fix.",
            broken,
        )
    unfinished = (
        pdf_text.stall_reason() if stalled else "parse worker died before this document was parsed"
    )
    for ref in refs:
        if ref.citekey not in results:
            error = pdf_text.ExtractionError(unfinished)
            error.transient = True
            results[ref.citekey] = (None, error)
            on_landed(ref.citekey, None, error)


def _books(refs, threads: int | None, long: dict[str, int]) -> list[pdf_split.Book]:
    books = []
    for ref in refs:
        if ref.citekey not in long:
            continue
        try:
            # As `extract_text` does, before the parse and not after it, so a book that fails keeps
            # no stale sentences.
            passages.clear_sidecar(ref.citekey)
            books.append(
                pdf_split.new_book(
                    ref.citekey,
                    (ref.pdf_path, ref.citekey, threads),
                    ref.pdf_path,
                    long[ref.citekey],
                    threads,
                    pdf_split.piece_limit(),
                )
            )
        except OSError:
            # Parsed whole instead, which meets the same fault and reports it.
            continue
    return books


def _parse_parallel(
    refs,
    workers: int,
    threads: int | None,
    on_landed: OnLanded,
    long: dict[str, int] | None = None,
) -> Iterator[_ParseResult]:
    """Submitted biggest-file-first, so the largest document does not start last; `long` ones, which
    are split, go before those.
    """
    books = _books(refs, threads, long or {})
    split = {book.key for book in books}
    jobs = [
        (r.pdf_path, r.citekey, threads)
        for r in sorted(refs, key=lambda r: -_pdf_size(r.pdf_path))
        if r.citekey not in split
    ]
    stalled = []
    executor = _executor_for(workers)
    results, broken = _drain_pool(executor, jobs, stalled, on_landed, workers=workers, books=books)
    _account_for_unfinished(refs, results, broken, stalled, on_landed)
    return ((ref.citekey, *results[ref.citekey]) for ref in refs)
