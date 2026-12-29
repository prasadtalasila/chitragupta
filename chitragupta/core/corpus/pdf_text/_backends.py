"""The two extraction backends, pdftotext and docling. Importing from the package `__init__` is
safe: the names are defined there before the import that reaches this module.
"""

import subprocess
from pathlib import Path
from typing import Any

from chitragupta.core import config
from chitragupta.core import programs
from chitragupta.core.corpus import passages
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.corpus.pdf_text import ExtractionError, write_failed
from chitragupta.core.corpus.pdf_text._converter import _docling_converter, check_docling_status
from chitragupta.core.corpus.pdf_text._worker import _demote_to_cpu, is_cuda_oom, worker_device


def _write_parsed(out_path: Path, data: bytes | str) -> None:
    """Whole or not at all (#894): the file's existence stands for a finished parse, so a truncated
    one would never be re-parsed. An `OSError` is a transient failure (#842), not a parse failure.
    """
    try:
        write_atomically(out_path, data)
    except OSError as exc:
        raise write_failed(out_path, exc) from exc


def _extract_pdftotext(pdf_path: str, out_path: Path, threads: int | None = None) -> None:
    # threads is ignored; it keeps _EXTRACTORS a uniform table. Returns None, not [], meaning "no
    # reading order": `-layout` spans can splice two columns, so must not be quoted. To stdout, not
    # `out_path`, so the write is atomic and a full disk is distinguishable from an unreadable PDF
    # (#894).
    try:
        completed = subprocess.run(
            [programs.require_program("pdftotext"), "-layout", pdf_path, "-"],
            check=True,
            capture_output=True,
            # A hard kill of an external process, unlike docling's cooperative between-stages
            # check.
            timeout=config.PARSER_DOCUMENT_TIMEOUT,
        )
    except subprocess.TimeoutExpired as exc:
        error = ExtractionError(
            f"pdftotext exceeded the {config.PARSER_DOCUMENT_TIMEOUT}s "
            "[parser].document_timeout and was killed"
        )
        # Marked, not just worded: sync reports timeouts separately without parsing the message.
        error.timed_out = True
        raise error from exc
    except subprocess.CalledProcessError as exc:
        stderr = exc.stderr.decode("utf-8", errors="replace") if exc.stderr else ""
        raise ExtractionError(stderr or str(exc)) from exc
    _write_parsed(out_path, completed.stdout)


def _extract_docling(
    pdf_path: str, out_path: Path, threads: int | None = None, converter: Any = None
) -> list[dict]:
    """Writes Markdown, and returns the passages (pages, boxes, labels) that Markdown can't carry. A
    form-feed page break gives the same shape as pdftotext. Docling breaks only *between* pages with
    items, so an item-less page shifts later page numbers; the sidecar is unaffected. `converter`
    stands in for docling's when a split PDF's pieces are already parsed.
    """
    converter = converter or _docling_converter(threads)
    try:
        result = converter.convert(pdf_path)
        check_docling_status(result)
    except ExtractionError:
        raise
    except Exception as exc:  # docling has no narrower common exception
        # The converter is deliberately kept: the failure is this PDF, not the models, and a reload
        # would cost the next document.
        if is_cuda_oom(exc) and worker_device() != "cpu":
            # Bounded: the retry runs on "cpu", where this branch can't be taken. `None` is
            # docling's AUTO, i.e. cuda:0.
            _demote_to_cpu()
            return _extract_docling(pdf_path, out_path, threads)
        error = ExtractionError(str(exc))
        if is_cuda_oom(exc):
            # The machine at this moment, not the PDF: retried next run.
            error.transient = True
        raise error from exc
    _write_parsed(out_path, result.document.export_to_markdown(page_break_placeholder="\f"))
    return passages.passage_records(result.document)
