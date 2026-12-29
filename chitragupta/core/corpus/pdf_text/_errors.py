"""How an extraction fails, and what to say when its backend is not installed. It imports no other
module of this package.
"""

from pathlib import Path

from chitragupta.core import config, install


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
