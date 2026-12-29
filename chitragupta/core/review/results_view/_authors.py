"""The authorship report's rows with their numbers, named as its sentence names them."""

from typing import TypedDict

from chitragupta.core.review.results_view._words import author, share

_COUNTS = ("words", "equations", "code", "figures", "kept")


class CheckAuthor(TypedDict):
    # "You" for this reader; "no name set" for words recorded with no name.
    author: str
    words: int
    equations: int
    code: int
    figures: int
    kept: int
    # A percentage in words: "under 1%" for an author who has a word.
    share: str
    # How many of them were declared and not recorded.
    note: str | None


def declared(row: dict) -> str | None:
    return f"{row['declared']} declared, not recorded" if row["declared"] else None


def shown(row: dict, rows: list[dict]) -> str:
    name = author(row["author"], rows)
    return "You" if name == "you" else name


def authors(rows: list[dict]) -> list[CheckAuthor]:
    return [
        CheckAuthor(
            author=shown(row, rows),
            **{name: row[name] for name in _COUNTS},
            share=share(row, rows) if row["kept"] else "0%",
            note=declared(row),
        )
        for row in rows
    ]
