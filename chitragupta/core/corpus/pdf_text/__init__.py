"""PDF text extraction: dispatches to config.PARSER's backend. Every backend writes
content/parsed/<citekey>.txt with form-feed page markers, so downstream consumers stay
backend-agnostic (docs/PDF-PARSER.md).
"""

import importlib.util
import re
from pathlib import Path
from typing import Any

from chitragupta.core import config
from chitragupta.core import install, programs
from chitragupta.core.corpus import passages
from chitragupta.core.citekey_safety import citekey_path


class BackendUnavailable(RuntimeError):
    pass


class MissingBinary(BackendUnavailable):
    pass


class MissingDependency(BackendUnavailable):
    pass


class ExtractionError(RuntimeError):
    """The backend ran but failed on this particular PDF."""


def write_failed(path: Path, exc: OSError) -> ExtractionError:
    """Disk full or permission denied is the machine, not the PDF (#842): marked transient, so it is
    retried.
    """
    error = ExtractionError(f"could not write {path}: {exc}")
    error.transient = True
    return error


def document_failure(exc: Exception) -> ExtractionError:
    """An exception no backend promised, as this one document's failure (#962). Deterministic,
    except an `OSError` or `MemoryError`, which is the machine (#842). A string, not the exception,
    so it pickles back from a pool worker whatever the original was.
    """
    error = ExtractionError(f"unexpected {type(exc).__name__}: {exc}")
    if isinstance(exc, (OSError, MemoryError)):
        error.transient = True
    return error


_INSTALL_HINT = {
    "pdftotext": (
        "'pdftotext' not found on PATH. Install poppler-utils "
        f"({install.remedy('os-deps')}) to extract PDF text with it."
    ),
    "docling": (
        "the 'docling' package isn't usable (not installed, or a "
        "transitive dependency is broken). To extract PDF text with it, run, "
        f"{install.enrich_remedy()}."
    ),
}


def unavailable_reason() -> str:
    """Also MissingDependency's message when a backend's import fails despite is_available() passing
    (a broken transitive dependency).
    """
    return _INSTALL_HINT[config.PARSER]


def is_available() -> bool:
    if config.PARSER == "pdftotext":
        return programs.resolve_program("pdftotext") is not None
    return importlib.util.find_spec(config.PARSER) is not None


# Letters only: digits and punctuation make long runs legitimately. `[^\W\d_]` is any Unicode
# letter; `[A-Za-z]` would split accented words, hiding real fusion on non-English documents.
_ALPHA_RUN = re.compile(r"[^\W\d_]+")


def run_together_ratio(text: str) -> tuple[float, int]:
    """Fraction of alphabetic tokens longer than config.PARSE_LONG_WORD_CHARS, plus the total token
    count. Fused words silently wreck retrieval, which tokenizes on whitespace.
    """
    tokens = _ALPHA_RUN.findall(text)
    if not tokens:
        return 0.0, 0
    long_tokens = sum(1 for tok in tokens if len(tok) > config.PARSE_LONG_WORD_CHARS)
    return long_tokens / len(tokens), len(tokens)


def quality_warning(text: str) -> str | None:
    """A warning, not an error: the text is usable and unusual documents can trip it
    legitimately.
    """
    ratio, total = run_together_ratio(text)
    if total < config.PARSE_MIN_TOKENS or ratio <= config.PARSE_LONG_WORD_RATIO:
        return None
    return (
        f"{ratio:.1%} of words are longer than {config.PARSE_LONG_WORD_CHARS} "
        f"characters ({total} words checked) -- the parser is probably losing "
        f"spaces between words, which degrades retrieval"
    )


def page_count(text: str) -> int:
    """pdftotext writes a form feed after every page, docling only between pages; `.rstrip()` before
    counting erases that difference. Docling undercounts pages with no extracted item, so this is
    not a page census.
    """
    return text.rstrip().count("\f") + 1


# Position is load-bearing: `_backends` imports the exceptions defined above, so this block must
# come after them, and before `_EXTRACTORS` and extract_text, which need these names.
# pylint: disable=wrong-import-position
from chitragupta.core.corpus.pdf_text._annotate import annotated_output
from chitragupta.core.corpus.pdf_text._backends import _extract_docling, _extract_pdftotext
from chitragupta.core.corpus.pdf_text._converter import (
    _docling_converter,
    _reset_docling_converter,
    check_docling_status,
)
from chitragupta.core.corpus.pdf_text._gpu import (
    _GPU_MIN_FREE_MIB,
    _parse_visible_devices,
    _visible_devices,
    cuda_is_initialised,
    gpu_count,
    usable_devices,
)
from chitragupta.core.corpus.pdf_text._interrupt import (
    _TERMINATE_GRACE_SECONDS,
    interrupt_guard,
    terminate_workers,
)
from chitragupta.core.corpus.pdf_text._pool import (
    docling_process_pool,
    drop_stdlib_shadowing_path_entries,
    process_pool_context,
)
from chitragupta.core.corpus.pdf_text._sizing import (
    allowed_cpus,
    docling_threads,
    resolve_workers,
    worker_ceiling,
)
from chitragupta.core.corpus.pdf_text._stall import as_they_land, stall_reason
from chitragupta.core.corpus.pdf_text._startup import (
    _PRELOAD_MODULES,
    preload_modules,
    prestart_pool,
    start_method,
)
from chitragupta.core.corpus.pdf_text._worker import (
    _demote_to_cpu,
    _reset_worker_device,
    init_worker,
    is_cuda_oom,
    worker_device,
)

_EXTRACTORS = {
    "pdftotext": _extract_pdftotext,
    "docling": _extract_docling,
}


def extract_text(
    pdf_path: str, citekey: str, threads: int | None = None, converter: Any = None
) -> Path:
    """Raises MissingBinary/MissingDependency if the backend isn't usable here, or ExtractionError
    if it fails on this PDF. The old passage sidecar is dropped *before* the parse, so a backend
    change, a failed parse or an edited PDF all end at "no sidecar" rather than stale sentences.
    """
    if not is_available():
        exc_cls = MissingBinary if config.PARSER == "pdftotext" else MissingDependency
        raise exc_cls(unavailable_reason())

    out_path = citekey_path(config.PARSED_DIR, citekey, ".txt")
    # Each disk write is guarded where it happens, so an OSError from anything else is not
    # misreported as one.
    try:
        config.PARSED_DIR.mkdir(parents=True, exist_ok=True)
        passages.clear_sidecar(citekey)
    except OSError as exc:
        raise write_failed(config.PARSED_DIR, exc) from exc
    # Only docling's extractor takes one.
    stand_in = {} if converter is None else {"converter": converter}
    # Annotated here so the serial path, which never reaches a pool worker, is covered too.
    with annotated_output(citekey):
        # pylint: disable=assignment-from-no-return
        records = _EXTRACTORS[config.PARSER](pdf_path, out_path, threads, **stand_in)
        # pylint: enable=assignment-from-no-return
    # `is not None`, so a reading-order backend that found no prose still writes an empty sidecar:
    # its presence is checked before a document is skipped as already parsed.
    if records is not None:
        try:
            passages.write_sidecar(citekey, records)
        except OSError as exc:
            raise write_failed(passages.sidecar_path(citekey), exc) from exc
    return out_path


def extract_one(
    job: tuple[str, str, int | None], **stand_in: Any
) -> tuple[str, str | None, Exception | None]:
    """Entry point for one pool worker. Module-level and returning the exception, because both must
    survive pickling; returning keeps its *type*, which the caller reports differently.
    """
    pdf_path, citekey, threads = job
    try:
        return citekey, str(extract_text(pdf_path, citekey, threads, **stand_in)), None
    except (ExtractionError, BackendUnavailable) as exc:
        return citekey, None, exc
    except Exception as exc:  # noqa: BLE001 -- the per-document boundary, see document_failure
        return citekey, None, document_failure(exc)
