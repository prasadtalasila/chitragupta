"""The parse-dispatch engine: fan documents out across a worker pool and collect each one's result.
No ledger or bib awareness.
"""

import logging
import os
from collections.abc import Callable, Iterator
from concurrent.futures import ProcessPoolExecutor, ThreadPoolExecutor
from concurrent.futures.process import BrokenProcessPool
from typing import Literal, TypedDict

from chitragupta.core import config, events
from chitragupta.core.corpus import pdf_text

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


def _drain_pool(executor, jobs, stalled, on_landed: OnLanded) -> tuple[dict, Exception | None]:
    """Returns what was collected plus the pool's break, if any. Not `map()`, which yields in input
    order and would lose finished work to a break. Not `with executor`, whose shutdown(wait=True)
    makes Ctrl+C drain the whole queue. A future raising something other than a broken pool is that
    document's failure, not the batch's.
    """
    results = {}
    broken = None
    done = 0
    try:
        with pdf_text.interrupt_guard(executor, lambda: f"{done}/{len(jobs)} document(s) parsed"):
            futures = {executor.submit(pdf_text.extract_one, job): job[1] for job in jobs}
            for future in pdf_text.as_they_land(futures, executor, stalled, logger.warning):
                try:
                    citekey, out_path, exc = future.result()
                except BrokenProcessPool as pool_exc:
                    broken = pool_exc
                    continue
                except Exception as unexpected:  # noqa: BLE001 -- see the docstring
                    citekey, out_path = futures[future], None
                    exc = pdf_text.document_failure(unexpected)
                results[citekey] = (out_path, exc)
                on_landed(citekey, out_path, exc)
                done += 1
                _progress(done, len(jobs), citekey, exc)
    except BrokenProcessPool as pool_exc:
        # submit() itself raises once the pool is already known-broken.
        broken = pool_exc
    except KeyboardInterrupt:
        # terminate_workers before shutdown (see pdf_text.as_they_land, #698).
        pdf_text.terminate_workers(executor)
        executor.shutdown(wait=False, cancel_futures=True)
        logger.warning(
            "interrupted after %d/%d document(s) -- work already finished "
            "is kept; re-run to continue.",
            done,
            len(jobs),
        )
        raise
    finally:
        executor.shutdown(wait=False)
    return results, broken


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


def _parse_parallel(
    refs, workers: int, threads: int | None, on_landed: OnLanded
) -> Iterator[_ParseResult]:
    """Submitted biggest-file-first, so the largest document does not start last. File size, as
    counting pages needs a PDF library.
    """
    jobs = [
        (r.pdf_path, r.citekey, threads) for r in sorted(refs, key=lambda r: -_pdf_size(r.pdf_path))
    ]
    stalled = []
    executor = _executor_for(workers)
    results, broken = _drain_pool(executor, jobs, stalled, on_landed)
    _account_for_unfinished(refs, results, broken, stalled, on_landed)
    return ((ref.citekey, *results[ref.citekey]) for ref in refs)
