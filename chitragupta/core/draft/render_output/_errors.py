"""The two failures this stage reports. Its own module so every other module here can raise them
without importing the package root, which imports everything else.
"""

from chitragupta.core import config
from chitragupta.core import programs
from chitragupta.core.refusals import Refusal, ToolMissing


class MissingBinary(ToolMissing, RuntimeError):
    pass


class ConversionError(Refusal, RuntimeError):
    pass


# Re-exported for `core/review/citation_provenance.py`. It lives in config because citation_gate.py
# and references.py raise it too, and a home in either would close an import cycle.
OutsideContentDir = config.OutsideContentDir


def require_binary(binary: str) -> None:
    if programs.resolve_program(binary) is None:
        raise MissingBinary(
            f"'{binary}' is not on PATH. This stage needs Pandoc + TeX Live, "
            "which need root to install (apt) and aren't available here. "
            "Use the Docker target (docker/Dockerfile installs both)."
        )
