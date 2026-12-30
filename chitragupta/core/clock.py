"""The time as this program's files record it."""

from datetime import UTC, datetime


def utc_now() -> str:
    """With its `+00:00`: a reader subtracts it from an aware time, which a naive one would fail."""
    return datetime.now(UTC).isoformat(timespec="seconds")


def utc_instant() -> str:
    """To the microsecond, for a time that others are held against."""
    return datetime.now(UTC).isoformat(timespec="microseconds")


def seconds_of(when: str) -> float:
    """As a file's own times are given."""
    return datetime.fromisoformat(when).timestamp()
