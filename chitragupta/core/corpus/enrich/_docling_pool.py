"""The process-pool leg of Docling parsing. `parse_doc` and `_build_converter` are imported inside
the functions that need them: `docling_parse.py` imports this module, so a top-level import would be
circular. `parse_one` is pickled into spawned workers, so it must stay a plain module-level
one-tuple function.
"""

import logging
import os
from concurrent.futures import ProcessPoolExecutor
from typing import Any, Literal, TypedDict

from chitragupta.core import config, events
from chitragupta.core.corpus import logging_setup, pdf_split, pdf_text
from chitragupta.core.corpus.enrich._docling_cache import _save_cache
from chitragupta.core.corpus.enrich.corpus import CorpusDoc

logger = logging.getLogger("chitragupta.enrich.docling_parse")

STAGE = "docling"


class StageProgress(TypedDict):
    kind: Literal["progress"]
    stage: str
    done: int
    total: int
    item: str


def progress(done: int, total: int, citekey: str) -> None:
    """`cli/` prints it from the event; the log keeps the record `say()` wrote."""
    events.emit(StageProgress(kind="progress", stage=STAGE, done=done, total=total, item=citekey))
    logging_setup.log_only(logger, f"  [{done}/{total}] {citekey}")


class _LazyConverter:
    """One converter for the whole corpus, built on first actual use, so a fully-cached re-run never
    loads the models. Keep the reuse even where a build looks cheap: that cost belongs to the
    installed docling. Rebuilt when the process falls back to the CPU: the device is fixed at build.
    """

    def __init__(self) -> None:
        self._converter = None
        self._device = None

    def convert(self, pdf_path) -> Any:
        device = pdf_text.worker_device()
        if self._converter is None or self._device != device:
            from chitragupta.core.corpus.enrich.docling_parse import _build_converter

            self._converter = _build_converter()
            self._device = device
        return self._converter.convert(pdf_path)


# One converter per worker *process*, not per document: the pipeline cache lives on the instance,
# so per-document builds reload every model. Keyed on everything that changes what a converter
# *is*.
_WORKER_CONVERTER = None
_WORKER_CONVERTER_KEY = None


def _worker_converter(threads: int | None) -> Any:
    global _WORKER_CONVERTER, _WORKER_CONVERTER_KEY
    from chitragupta.core.corpus.enrich.docling_parse import _build_converter

    # Not the image settings: the converter generates no bitmaps (`_docling_crops` applies the
    # scale). `_docling_cache` still records both because they change the outputs.
    key = (
        threads,
        pdf_text.worker_device(),
        config.PARSER_OCR,
        config.PARSER_DOCUMENT_TIMEOUT,
    )
    if _WORKER_CONVERTER is None or _WORKER_CONVERTER_KEY != key:
        _WORKER_CONVERTER = _build_converter(threads)
        _WORKER_CONVERTER_KEY = key
    return _WORKER_CONVERTER


class _WorkerConverter:
    """`_worker_converter`, asked per call so a retry after the worker falls
    back to the CPU gets the rebuilt one."""

    def __init__(self, threads: int | None) -> None:
        self._threads = threads

    def convert(self, pdf_path) -> Any:
        return _worker_converter(self._threads).convert(pdf_path)


def _reset_worker_converter() -> None:
    global _WORKER_CONVERTER, _WORKER_CONVERTER_KEY
    _WORKER_CONVERTER = None
    _WORKER_CONVERTER_KEY = None


def parse_one(job: tuple, converter: Any = None) -> tuple:
    """(doc, threads) in, (citekey, status, cache) out. Exception-free so both sides pickle. The
    cache dict travels back so the *parent* owns every cache write, using the fingerprint parse_doc
    took *before* converting (a PDF replaced mid-parse isn't recorded against old text).
    `converter` stands in for docling's when a split PDF's pieces are already parsed.
    """
    from chitragupta.core.corpus.enrich.docling_parse import parse_doc

    doc, threads = job
    cache: dict = {}
    try:
        out_path = parse_doc(doc, cache=cache, converter=converter or _WorkerConverter(threads))
        return doc.citekey, f"ok: {out_path}", cache
    except Exception as exc:  # noqa: BLE001  # report per-doc, don't abort the batch
        return _failed(doc.citekey, exc)


def _failed(citekey: str, exc: Exception) -> tuple:
    return citekey, f"error: {exc}", {}


def _parse_joined(work: tuple) -> tuple:
    job, joined = work
    return parse_one(job, joined)


def _say(message: str) -> None:
    logging_setup.say(logger, message)


def _layer() -> pdf_split.Layer:
    return pdf_split.Layer(
        whole=parse_one,
        finish=_parse_joined,
        converter_for=_worker_converter,
        key=lambda job: job[0].citekey,
        failed=_failed,
        say=_say,
    )


def _warn(message: str) -> None:
    logging_setup.say(logger, message, level=logging.WARNING)


def _executor_for(workers: int) -> ProcessPoolExecutor:
    """Kept as the seam the docling-parse tests monkeypatch."""
    return pdf_text.docling_process_pool(workers, _warn)


def _pdf_size(path: str | None) -> int:
    """Bytes, or 0 if it can't be stat'd: only used to order work."""
    try:
        return os.path.getsize(path)
    except (OSError, TypeError):
        return 0


def _adopt_cached(
    docs: list[CorpusDoc], pending: list[CorpusDoc], cache: dict, status: dict[str, str]
) -> None:
    """Parsed serially in the parent rather than sent to a worker. Filtered by a citekey set, not `d
    not in pending`, to avoid a quadratic dataclass scan.
    """
    from chitragupta.core.corpus.enrich.docling_parse import _failure_status, parse_doc

    pending_keys = {d.citekey for d in pending}
    for doc in docs:
        if doc.citekey in pending_keys:
            continue
        try:
            status[doc.citekey] = f"ok: {parse_doc(doc, cache=cache)}"
        except Exception as exc:  # noqa: BLE001 -- as below
            # _failure_status, not `f"error: {exc}"`: a PDF-less document lands here too (#586).
            status[doc.citekey] = _failure_status(doc, exc)


def _books(
    jobs: list[tuple], workers: int, long: dict[str, int]
) -> tuple[list[pdf_split.Book], list[tuple]]:
    """The jobs to split, and the rest."""
    if workers == 1:
        return [], jobs
    books: list[pdf_split.Book] = []
    whole = []
    for job in jobs:
        doc, threads = job
        if doc.citekey not in long:
            whole.append(job)
            continue
        try:
            books.append(
                pdf_split.new_book(
                    doc.citekey,
                    job,
                    doc.pdf_path,
                    long[doc.citekey],
                    threads,
                    pdf_split.piece_limit(),
                )
            )
        except OSError:
            # Parsed whole instead, which meets the same fault and reports it.
            whole.append(job)
    return books, whole


def _drain(
    executor,
    whole: list[tuple],
    books: list[pdf_split.Book],
    cache: dict,
    status: dict[str, str],
    stalled: list,
    workers: int,
) -> Exception | None:
    """Returns the pool's break (if any); mutates `status` and `cache` in place, and `stalled` when
    the pool went silent.

    As they land, not map(), which yields in input order and so prints nothing until the largest
    lands (#50). Each fingerprint is saved immediately, since interrupt_guard's os._exit skips any
    `finally`. Not `with executor`: it would drain the whole corpus on Ctrl+C.
    """
    done = 0
    total = len(whole) + len(books)
    dispatch = pdf_split.Dispatch(executor, workers, whole, books, _layer())
    try:
        with pdf_text.interrupt_guard(
            executor, lambda: f"{done}/{total} document(s) parsed", dispatch.close
        ):
            futures = dispatch.top_up()
            for future in pdf_text.as_they_land(futures, executor, stalled, _warn, dispatch.top_up):
                landed = dispatch.land(future)
                if landed is None:
                    continue
                citekey, doc_status, worker_cache = landed
                status[citekey] = doc_status
                if worker_cache:
                    cache.update(worker_cache)
                    _save_cache(cache)
                done += 1
                progress(done, total, citekey)
    except KeyboardInterrupt:
        # Before shutdown, which sets executor._processes = None, leaving nothing to kill: a wedged
        # worker would hang interpreter exit (#698).
        pdf_text.terminate_workers(executor)
        executor.shutdown(wait=False, cancel_futures=True)
        logging_setup.say(
            logger,
            f"\n  interrupted after {done}/{total} document(s) -- "
            "parsed output is kept; re-run to continue.",
            level=logging.WARNING,
        )
        raise
    finally:
        dispatch.close()
        executor.shutdown(wait=False)
    return dispatch.broken


# Pool builds before giving up on what is left: a BrokenProcessPool doesn't name the fatal PDF, so
# an unbounded loop feeds it to fresh pools forever (#584).
_MAX_POOL_REBUILDS = 2


def _account_for_unfinished(
    jobs: list[tuple], status: dict[str, str], broken, stalled: list
) -> None:
    """A killed worker (realistically the OOM killer) takes the pool down; its unparsed documents
    must not vanish from `status` (#509).
    """
    from chitragupta.core.corpus.enrich.docling_parse import POOL_DEATH_ERROR, STALL_ERROR

    if broken is not None:
        # States the policy, not a count of attempts this run spent.
        logging_setup.say(
            logger,
            f"WARNING a parse worker died ({broken}) -- the pool is rebuilt up to "
            f"{_MAX_POOL_REBUILDS} more time(s), narrower and smallest-first; what "
            "still did not parse is below. A lower [parser].workers is the usual fix.",
            level=logging.WARNING,
        )
    for doc, _threads in jobs:
        status[doc.citekey] = (
            f"{STALL_ERROR}{pdf_text.stall_reason()}" if stalled else POOL_DEATH_ERROR
        )


def _parse_with_pool(
    docs: list[CorpusDoc],
    pending: list[CorpusDoc],
    cache: dict,
    status: dict[str, str],
    workers: int,
    long: dict[str, int] | None = None,
) -> None:
    """Mutates `status` and `cache` in place."""
    threads = pdf_text.docling_threads(workers)
    # Biggest-file-first: a huge document picked up last would define the wall clock alone.
    jobs = [(d, threads) for d in sorted(pending, key=lambda d: -_pdf_size(d.pdf_path))]
    _adopt_cached(docs, pending, cache, status)
    remaining = jobs
    stalled: list = []
    for attempt in range(_MAX_POOL_REBUILDS + 1):
        landed_before = len(status)
        books, whole = _books(remaining, workers, long or {})
        broken = _drain(_executor_for(workers), whole, books, cache, status, stalled, workers)
        remaining = [job for job in remaining if job[0].citekey not in status]
        # `attempt and` exempts the first round, which legitimately lands nothing if the largest
        # document kills it; a *rebuilt* pool that lands nothing will do so again. A stall is not
        # rebuilt: it already cost a whole stall_timeout.
        if stalled or broken is None or not remaining or (attempt and len(status) == landed_before):
            break
        # Smallest-first from here: the likely killer was submitted first (the largest), so the
        # rebuilt pool banks everything else first.
        remaining.reverse()
        # Narrower too, since memory pressure is the realistic cause; bottoms out at 1.
        workers = max(1, workers // 2)
    _account_for_unfinished(remaining, status, broken, stalled)
