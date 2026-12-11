"""Modification times as the page reads them: ISO 8601 UTC, to the second."""

from datetime import datetime, timezone
from pathlib import Path


def iso_at(path: Path) -> str:
    return datetime.fromtimestamp(path.stat().st_mtime, timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")


def iso_modified(paths: list[Path]) -> str | None:
    if not paths:
        return None
    return iso_at(max(paths, key=lambda path: path.stat().st_mtime))
