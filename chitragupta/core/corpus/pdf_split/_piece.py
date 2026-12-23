"""The worker's half of a split PDF: parse one page range and leave it on disk as docling JSON.
Everything here is pickled into spawned workers, so it stays module-level and plain.
"""

import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from chitragupta.core.corpus import pdf_text
from chitragupta.core.corpus.pdf_split._book import Pages
from chitragupta.core.corpus.pdf_split._deadline import Overran, within


@dataclass(frozen=True)
class PieceJob:
    key: str
    pdf_path: str
    piece: Pages
    path: Path
    threads: int | None
    limit: float | None
    # The calling layer's own cached builder, so a piece is parsed with that layer's settings and
    # shares its loaded models.
    converter_for: Callable[[int | None], Any]


@dataclass(frozen=True)
class PieceResult:
    seconds: float
    error: Exception | None = None
    overran: bool = False
    # The worker ran out of GPU memory and is on the CPU for the rest of the run, so its speed says
    # nothing about the PDF.
    demoted: bool = False


def _convert(job: PieceJob) -> tuple[Any, float]:
    from docling.datamodel.base_models import InputFormat

    try:
        converter = job.converter_for(job.threads)
        # Loading the models is not this piece's time.
        converter.initialize_pipeline(InputFormat.PDF)
        started = time.monotonic()
        result = within(job.limit, lambda: converter.convert(job.pdf_path, page_range=job.piece))
        seconds = time.monotonic() - started
    except pdf_text.BackendUnavailable:
        raise
    except Exception as exc:
        out_of_memory = pdf_text.is_cuda_oom(exc)
        if out_of_memory and pdf_text.worker_device() != "cpu":
            pdf_text._demote_to_cpu()
            return _convert(job)
        error = pdf_text.ExtractionError(str(exc))
        if out_of_memory:
            error.transient = True
        raise error from exc
    pdf_text.check_docling_status(result)
    return result.document, seconds


def _parse(job: PieceJob) -> float:
    document, seconds = _convert(job)
    try:
        job.path.write_text(document.model_dump_json(), encoding="utf-8")
    except OSError as exc:
        raise pdf_text.write_failed(job.path, exc) from exc
    return seconds


def parse_piece(job: PieceJob) -> PieceResult:
    seconds = job.limit or 0.0
    error: Exception | None = None
    overran = False
    try:
        with pdf_text.annotated_output(job.key):
            seconds = _parse(job)
    except Overran:
        overran = True
    except (pdf_text.ExtractionError, pdf_text.BackendUnavailable) as exc:
        error = exc
    except Exception as exc:  # noqa: BLE001 -- see pdf_text.document_failure
        error = pdf_text.document_failure(exc)
    return PieceResult(seconds, error, overran, demoted=pdf_text.worker_device() == "cpu")
