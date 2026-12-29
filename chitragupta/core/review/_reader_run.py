"""When each part of a read-through was read: the report itself holds no date."""

from collections.abc import Mapping
from pathlib import Path

from chitragupta.core.review import _run_record

# A part, as its card and its section.
Part = tuple[str, str | None]


def record(draft: Path, read: Mapping[Part, str]) -> None:
    rows = [{"card": card, "section": section, "at": at} for (card, section), at in read.items()]
    _run_record.write(draft, "reader", {"read": rows})


def last(draft: Path) -> dict[Part, str]:
    rows = _run_record.read(draft, "reader").get("read")
    return {
        (row["card"], row.get("section")): row["at"]
        for row in (rows if isinstance(rows, list) else [])
        if isinstance(row, dict)
        and isinstance(row.get("card"), str)
        and isinstance(row.get("section"), (str, type(None)))
        and isinstance(row.get("at"), str)
    }
