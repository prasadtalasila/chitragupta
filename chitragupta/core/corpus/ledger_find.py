"""`corpus ledger --find`, `--author`, `--sort` and `--grouped` over the
rows a ledger view has already read. Standard library only, like
`ledger_view`, so the command keeps its bare-python3 rung."""

from collections import Counter
from collections.abc import Callable, Iterable, Mapping
from typing import Any, TypedDict

FIELDS = ("all", "citekey", "author", "title")
SORTS = ("match", "citekey", "title", "authors", "year", "status")
DEFAULT_LIMIT = 5

Row = Mapping[str, Any]


class FoundAuthor(TypedDict):
    name: str
    papers: int


class FoundCounts(TypedDict):
    citekeys: int
    authors: int
    titles: int


def folded(text: str) -> str:
    return text.replace("{", "").replace("}", "").casefold()


def words(text: str | None) -> list[str]:
    return folded(text or "").split()


def _citekey(row: Row) -> list[str]:
    return [folded(row["citekey"])]


def _title(row: Row) -> list[str]:
    return [folded(row["title"] or "")]


def _authors(row: Row) -> list[str]:
    return [folded(name) for name in row["authors"]]


def _every_word_in_one(values: list[str], wanted: list[str]) -> bool:
    return any(all(word in value for word in wanted) for value in values)


def _each_word_in_any(values: list[str], wanted: list[str]) -> bool:
    return all(any(word in value for value in values) for word in wanted)


def _matches(row: Row, wanted: list[str], field: str) -> bool:
    if field == "all":
        values = _citekey(row) + _title(row) + _authors(row)
        return _each_word_in_any(values, wanted)
    return _every_word_in_one(_FIELD_VALUES[field](row), wanted)


_FIELD_VALUES: dict[str, Callable[[Row], list[str]]] = {
    "citekey": _citekey,
    "title": _title,
    "author": _authors,
}


def find(rows: Iterable[Row], text: str, field: str) -> list[Any]:
    """The rows where every word of `text` is a substring of `field`, after
    case folding and with braces removed; `all` takes each word from any."""
    wanted = words(text)
    return [row for row in rows if _matches(row, wanted, field)]


def by_author(rows: Iterable[Row], name: str) -> list[Any]:
    return [row for row in rows if name in row["authors"]]


def _rank(row: Row, query: str) -> int:
    citekey = folded(row["citekey"])
    if citekey == query:
        return 0
    if citekey.startswith(query):
        return 1
    if query in folded(row["title"] or ""):
        return 2
    if any(query in name for name in _authors(row)):
        return 3
    return 4


def sort_value(row: Row, sort: str) -> str | None:
    if sort == "authors":
        return folded(", ".join(row["authors"])) or None
    value = row.get(sort)
    return None if value is None else folded(str(value))


def resolved_sort(sort: str | None, text: str | None) -> str:
    return sort or ("match" if words(text) else "citekey")


def ordered(rows: Iterable[Row], sort: str, desc: bool, text: str | None) -> list[Any]:
    """Ascending ties fall to the citekey and `desc` reverses that order; a
    missing value sorts last either way."""
    by_key = sorted(rows, key=lambda row: row["citekey"])
    if sort == "match":
        query = " ".join(words(text))
        present, missing = sorted(by_key, key=lambda row: _rank(row, query)), []
    else:
        present = sorted(
            (row for row in by_key if sort_value(row, sort) is not None),
            key=lambda row: sort_value(row, sort),
        )
        missing = [row for row in by_key if sort_value(row, sort) is None]
    return (present[::-1] if desc else present) + missing


def _found_authors(rows: list[Row], wanted: list[str]) -> list[FoundAuthor]:
    papers = Counter(name for row in rows for name in dict.fromkeys(row["authors"]))
    named = [name for name in papers if _every_word_in_one([folded(name)], wanted)]
    named.sort(key=lambda name: (-papers[name], name))
    return [FoundAuthor(name=name, papers=papers[name]) for name in named]


def grouped(rows: Iterable[Row], text: str, limit: int) -> dict[str, Any]:
    """Quick-find's three groups, each in rank order and cut to `limit`;
    `counts` holds each group's full size."""
    rows = list(rows)
    citekeys = ordered(find(rows, text, "citekey"), "match", False, text)
    titles = ordered(find(rows, text, "title"), "match", False, text)
    authors = _found_authors(rows, words(text))
    counts = FoundCounts(citekeys=len(citekeys), authors=len(authors), titles=len(titles))
    return {
        "citekeys": citekeys[:limit],
        "authors": authors[:limit],
        "titles": titles[:limit],
        "counts": counts,
    }
