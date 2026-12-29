"""The time as this program's files record it."""

from datetime import UTC, datetime


def utc_now() -> str:
    """With its `+00:00`: a reader subtracts it from an aware time, which a naive one would fail."""
    return datetime.now(UTC).isoformat(timespec="seconds")
