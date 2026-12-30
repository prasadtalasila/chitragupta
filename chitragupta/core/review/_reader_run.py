"""When each part of a read-through was read: the report itself holds no date."""

from collections.abc import Mapping
from pathlib import Path

from chitragupta.core.review import _run_record

# A part, as its card, its section and which of the headings with that title.
Part = tuple[str, str | None, int | None]


def record(
    draft: Path, read: Mapping[Part, str], replaced: Mapping[Part, int | None] | None = None
) -> None:
    """`replaced`: of a reading that found nothing, how many open findings it took the place of."""
    rows = [
        {"card": card, "section": section, "nth": nth, "at": at}
        | (
            {"replaced": count}
            if (count := (replaced or {}).get((card, section, nth))) is not None
            else {}
        )
        for (card, section, nth), at in read.items()
    ]
    _run_record.write(draft, "reader", {"read": rows})


def _rows(draft: Path) -> list[dict]:
    rows = _run_record.read(draft, "reader").get("read")
    return [
        row
        for row in (rows if isinstance(rows, list) else [])
        if isinstance(row, dict)
        and isinstance(row.get("card"), str)
        and isinstance(row.get("section"), (str, type(None)))
        and isinstance(row.get("nth"), (int, type(None)))
        and isinstance(row.get("at"), str)
    ]


def last(draft: Path) -> dict[Part, str]:
    return {(row["card"], row.get("section"), row.get("nth")): row["at"] for row in _rows(draft)}


def emptied(draft: Path, card: str, at: str) -> int | None:
    """What the reading of `card` at `at` took the place of; None when it found something."""
    found = (row.get("replaced") for row in _rows(draft) if (row["card"], row["at"]) == (card, at))
    return next((count for count in found if isinstance(count, int)), None)
