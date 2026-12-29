"""When the last filed full `review verbatim scan` ran and how long it took."""

from pathlib import Path

from chitragupta.core.clock import utc_now
from chitragupta.core.review import _run_record


def record(draft: Path, seconds: float) -> None:
    _run_record.record(draft, "verbatim", seconds, at=utc_now())


def last(draft: Path) -> tuple[str | None, float | None]:
    at = _run_record.read(draft, "verbatim").get("at")
    seconds = _run_record.last_seconds(draft, "verbatim")
    return (None, None) if not isinstance(at, str) or seconds is None else (at, seconds)
