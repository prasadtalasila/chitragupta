"""`corpus sync`'s work: bib file -> ledger -> parsed text, as a payload. Every line printed while
the run works leaves as an event.
"""

import logging
import time
from collections import Counter
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core import config, events, results, runlock
from chitragupta.core.corpus import (
    bib_reader,
    ledger,
    logging_setup,
    pdf_split,
    pdf_text,
    sync_decide,
    sync_pool,
    sync_report,
)
from chitragupta.core.corpus.ledger_view import LedgerFailures
from chitragupta.core.corpus.sync_pool import ParseProgress
from chitragupta.core.envelope import Envelope
from chitragupta.core.events import Interrupted, Notice, OnEvent, ignore
from chitragupta.core.invocation import Flag, Invocation

# A fixed name, not __name__: it is the string in every logs/pipeline.log line and in the grep
# docs/CLI.md gives schedulers.
logger = logging.getLogger("chitragupta.sync")

# Split by remedy (#696): a bibliography problem is not lost documents. 3, because 2 is
# EXIT_ALREADY_RUNNING.
EXIT_PARSE_FAILURE = 1
EXIT_BIB_INTEGRITY = 3


class BibReading(TypedDict):
    kind: Literal["bib_reading"]
    path: str


class BibFound(TypedDict):
    kind: Literal["bib_found"]
    count: int


class DocParsing(TypedDict):
    kind: Literal["parsing"]
    count: int
    workers: int


class DocParsed(TypedDict):
    kind: Literal["parsed"]
    citekey: str


class DocListed(TypedDict):
    kind: Literal["no_pdf", "stale", "pruned"]
    citekey: str
    detail: str


SyncEvent = (
    Notice
    | BibReading
    | BibFound
    | DocParsing
    | DocParsed
    | DocListed
    | ParseProgress
    | Interrupted
)


class SyncPayload(Envelope, results.Noted):
    bib_file: str
    found: int
    parsed: int
    failed: int
    skipped: int
    no_pdf: int
    backend_unavailable: int
    total_pages: int
    parse_elapsed: float
    workers: int
    parser: str
    document_timeout: float | None
    low_quality: list[str]
    timed_out: list[str]
    no_pdf_reasons: dict[str, int]
    bib_problems: dict[str, int]
    failures: LedgerFailures
    stale_count: int
    stale_label: str
    remove_stale: bool
    suspicious: bool
    ledger: str
    parsed_dir: str


@dataclass
class _Tally:
    parsed: int = 0
    failed: int = 0
    skipped: int = 0
    no_pdf: int = 0
    backend_unavailable: int = 0
    total_pages: int = 0
    parse_elapsed: float = 0.0
    workers: int = 1
    low_quality: list = field(default_factory=list)
    timed_out: list = field(default_factory=list)
    no_pdf_reasons: Counter = field(default_factory=Counter)
    bib_problems: dict = field(default_factory=dict)


INVOCATION = Invocation(
    "corpus sync",
    Flag("reparse", "--reparse"),
    Flag("remove_stale", "--remove-stale"),
    slow=True,
)


@results.command(INVOCATION, events=SyncEvent)
def build_sync(
    *,
    remove_stale: bool = False,
    reparse: bool = False,
    on_event: OnEvent = ignore,
    configure_logging: bool = False,
) -> SyncPayload:
    """Raises `runlock.AlreadyRunning` (2) and `ledger.PruneRefused` (1)."""
    with runlock.pipeline_lock():
        # Inside the lock: see logging_setup's module docstring.
        if configure_logging:
            logging_setup.configure()
        with events.sink(on_event):
            return _run(remove_stale, reparse)


def _run(remove_stale: bool, reparse: bool) -> SyncPayload:
    # Before the bib read, so a docling pool warms up during it.
    pdf_text.prestart_pool()

    events.emit(BibReading(kind="bib_reading", path=str(config.BIB_FILE_PATH)))
    library = bib_reader.read_library()
    references = library.references
    events.emit(BibFound(kind="bib_found", count=len(references)))
    sync_report.preflight_warnings(references)

    parser_available = _parser_available(reparse)
    tally = _Tally(bib_problems=library.integrity_problems)
    with ledger.connection() as con:
        had, to_parse = sync_decide._plan(con, references, reparse, parser_available, tally)
        _dispatch_and_apply(con, to_parse, tally)
        pruned, stale, suspicious = sync_decide._record_and_report(con, library, remove_stale, had)
        kinds = ledger.failure_counts(con)

    # A lossy bib read turns --remove-stale into a report (#841).
    pruning = remove_stale and not library.unread
    payload = _payload(tally, kinds, len(references), remove_stale, suspicious)
    payload["stale_count"] = len(pruned) if pruning else len(stale)
    payload["stale_label"] = "pruned" if pruning else "stale (not removed)"
    _log_summary(payload)
    return payload


def _payload(tally, kinds, found, remove_stale, suspicious) -> SyncPayload:
    return SyncPayload(
        bib_file=str(config.BIB_FILE_PATH),
        found=found,
        parsed=tally.parsed,
        failed=tally.failed,
        skipped=tally.skipped,
        no_pdf=tally.no_pdf,
        backend_unavailable=tally.backend_unavailable,
        total_pages=tally.total_pages,
        parse_elapsed=tally.parse_elapsed,
        workers=tally.workers,
        parser=config.PARSER,
        document_timeout=config.PARSER_DOCUMENT_TIMEOUT,
        low_quality=list(tally.low_quality),
        timed_out=list(tally.timed_out),
        no_pdf_reasons=dict(tally.no_pdf_reasons),
        bib_problems=dict(tally.bib_problems),
        failures=LedgerFailures(deterministic=kinds["deterministic"], transient=kinds["transient"]),
        stale_count=0,
        stale_label="",
        remove_stale=remove_stale,
        suspicious=suspicious,
        ledger=str(config.LEDGER_PATH),
        parsed_dir=str(config.PARSED_DIR),
    )


def _log_summary(payload: SyncPayload) -> None:
    """File only: stdout carries it."""
    logger.log(
        logging.WARNING if _parse_trouble(payload) else logging.INFO,
        "%s",
        sync_report.summary_line(payload),
        extra={"file_only": True},
    )


def _dispatch_and_apply(con, to_parse, tally) -> None:
    """`tally.workers` keeps the *resolved* count for the pages/s figure."""
    docling = config.PARSER == "docling"
    long = pdf_split.long_pdfs((r.citekey, r.pdf_path) for r in to_parse) if docling else {}
    workers, complaint = pdf_text.resolve_workers(
        pdf_split.job_count(len(to_parse), long), docling=docling
    )
    if complaint:
        logger.warning(complaint)
    tally.workers = workers
    parse_started = time.monotonic()

    def commit(citekey, out_path, exc) -> None:
        _commit_result(con, citekey, out_path, exc)

    if workers > 1:
        events.emit(DocParsing(kind="parsing", count=len(to_parse), workers=workers))
        threads = pdf_text.docling_threads(workers)
        results = sync_pool._parse_parallel(to_parse, workers, threads, commit, long)
    else:
        results = sync_pool._parse_serial(to_parse, commit)

    # Reported in bib order, so two identical runs print identically. The ledger already has each
    # row: `commit` wrote it on arrival (#961). The serial path is a generator, so each line
    # follows its own parse.
    for _ref, (citekey, out_path, exc) in zip(to_parse, results):
        _report_result(citekey, out_path, exc, tally)
    tally.parse_elapsed = time.monotonic() - parse_started


def _commit_result(con, citekey, out_path, exc) -> None:
    """Written the moment it lands."""
    if exc is None:
        ledger.mark_parsed(con, citekey, Path(out_path))
    elif not isinstance(exc, pdf_text.BackendUnavailable):
        # getattr: the pool, which knows the cause, sets the marker.
        ledger.mark_parse_failed(con, citekey, str(exc), transient=getattr(exc, "transient", False))


def _report_result(citekey, out_path, exc, tally) -> None:
    if exc is None:
        out_path = Path(out_path)
        tally.parsed += 1
        events.emit(DocParsed(kind="parsed", citekey=citekey))
        text = out_path.read_text(encoding="utf-8", errors="replace")
        tally.total_pages += pdf_text.page_count(text)
        warning = pdf_text.quality_warning(text)
        if warning:
            tally.low_quality.append(citekey)
            logger.warning("WARNING %s: %s", citekey, warning)
    elif isinstance(exc, pdf_text.BackendUnavailable):
        # The backend vanished after the up-front probe passed: count it like the up-front case
        # rather than crash.
        tally.backend_unavailable += 1
        logger.warning("no-%s  %s: %s", config.PARSER, citekey, exc)
    else:
        tally.failed += 1
        # Not marked transient: a timeout is a setting and would recur on every retry.
        if getattr(exc, "timed_out", False):
            tally.timed_out.append(citekey)
        logger.error("FAILED  %s: %s", citekey, exc)


def _parser_available(reparse: bool) -> bool:
    available = pdf_text.is_available()
    if not available:
        kept = " --reparse re-extracted nothing; parsed text is kept." if reparse else ""
        events.report(
            f"  WARNING: {pdf_text.unavailable_reason()} Parsing will be skipped "
            "for every item that needs it this run. Bibliographic metadata is "
            f"still synced to the ledger.{kept}"
        )
    return available


def _parse_trouble(payload: SyncPayload) -> bool:
    return bool(
        payload["failed"] or payload["backend_unavailable"] or payload["failures"]["deterministic"]
    )


# Nonzero until resolved, on every run: a deterministic failure is never retried, so `failed` is
# zero for it; `suspicious` (0 references against a non-empty ledger) must not read as clean; a PDF
# in `bib_reader.PDF_LOST_REASONS` is a hole in the corpus (#556), and the other no-PDF reasons are
# not; `bib_problems` are papers this run did not read (#841). A parse failure wins when both
# apply, so EXIT_BIB_INTEGRITY also asserts that every requested parse succeeded.
def sync_verdict(payload: SyncPayload) -> int:
    if _parse_trouble(payload):
        return EXIT_PARSE_FAILURE
    reasons = payload["no_pdf_reasons"]
    lost = any(reasons.get(reason) for reason in bib_reader.PDF_LOST_REASONS)
    if payload["suspicious"] or lost or payload["bib_problems"]:
        return EXIT_BIB_INTEGRITY
    return 0
