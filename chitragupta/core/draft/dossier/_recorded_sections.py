"""The sections `sections.md` holds, by the names `dossier brief --section` finds."""

from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft.dossier._citekeys import section_rows


class RecordedSection(TypedDict):
    title: str
    # What `brief --section` cannot give of it; null when it gives all.
    note: str | None


def normalised(title: str) -> str:
    return " ".join(title.split()).casefold()


def recorded_sections(dossier: Path) -> list[RecordedSection]:
    """Each section `_match_section` can find, once."""
    rows: dict[str, list[str]] = {}
    for title, _ in section_rows(dossier):
        if title:
            rows.setdefault(normalised(title), []).append(title)
    return [
        RecordedSection(
            title=titles[0],
            note=None
            if len(titles) == 1
            else f"sections.md has {len(titles)} rows for this section, and the papers of only "
            "one of them are read. Merge them.",
        )
        for titles in rows.values()
    ]
