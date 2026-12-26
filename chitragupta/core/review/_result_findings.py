"""Each filed finding in one shape, in its report's own order: where it is in the draft, the draft's
words where the report holds them, and the aid's words about them.
"""

from collections.abc import Callable
from typing import TypedDict

from chitragupta.core.review._coverage_findings import UNCITED_CANDIDATES
from chitragupta.core.review._digest_render import _excerpt
from chitragupta.core.review._quotation_render import _near
from chitragupta.core.review._result_words import author, share
from chitragupta.core.review.verbatim_check._scan_notes import (
    _flags,
    _page_range,
    _tier_note,
    _words_note,
)


class CheckFinding(TypedDict):
    id: str
    # In the draft as it was when the report was filed.
    line: int | None
    section: str | None
    citekey: str | None
    # The draft's own words, or empty where the report holds none. Coverage gives the paper's
    # title and authorship the author.
    text: str
    # What the report says of it, in the aid's words.
    note: str | None


def _finding(row: dict, text: str, note: str, citekey: str | None = None) -> CheckFinding:
    return CheckFinding(
        id=row["id"],
        line=row.get("line"),
        section=row.get("section"),
        citekey=citekey or row.get("citekey"),
        text=text,
        note=note,
    )


def _provenance(row: dict) -> CheckFinding:
    page = (row["passage"] or {}).get("page")
    match = f"best match on p.{page}" if page else "best match on an unknown page"
    note = f"{row['band']}: {match if row['passage'] else 'no passage shares its words'}"
    if row["note"] is not None:
        note = f"source unavailable: {row['note']}"
    return _finding(row, row["claim"], note)


def _support(row: dict) -> CheckFinding:
    note = f"scored {row['score']:.0%}" if row["note"] is None else f"not scored: {row['note']}"
    return _finding(row, row["claim"], note)


def _quotation(row: dict) -> CheckFinding:
    return _finding(row, row["quote"], f"not found verbatim; {_near(row)}")


def _coverage(row: dict) -> CheckFinding:
    note = "cited, but none of these searches found it"
    if row["status"] == UNCITED_CANDIDATES:
        # A report from before the queries were kept beside each paper has none.
        queries = [hit["query"] for hit in row.get("queries") or ()]
        note = f"not cited; found by: {'; '.join(queries)}" if queries else "not cited"
    return _finding(row, row["title"] or "", note)


def _verbatim(row: dict) -> CheckFinding:
    note = ", ".join([_words_note(row), _page_range(row), _tier_note(row), *_flags(row)])
    return _finding(row, row["draft_text"], note)


def _uncited(row: dict) -> CheckFinding:
    block = "cites a paper elsewhere" if row["block_cites"] else "cites nothing"
    return _finding(row, row["sentence"], f"its paragraph {block}")


def _synthesis(row: dict) -> CheckFinding:
    keys = [str(key) for key in row["citekeys"]]
    note = f"this {row['unit']} rests on one paper"
    if row["kind"] == "single_key_run":
        run = row["longest_run"]
        note = (
            f"{run} paragraphs in a row on one paper, in a {row['unit']} citing {', '.join(keys)}"
        )
    if row["declared"]:
        note += f"; declared: {row['declared']}"
    return _finding(row, "", note, keys[0] if len(keys) == 1 else None)


def _digest(row: dict) -> CheckFinding:
    text = str(row["detail"].get("text", ""))
    # The summary opens with the sentence, which `text` already gives in full.
    said = row["summary"].removeprefix(f'"{_excerpt(text)}" -- ')
    keys = [str(key) for key in row["citekeys"]]
    return _finding(row, text, f"{row['class']}: {said}", keys[0] if keys else None)


def _union(row: dict) -> CheckFinding:
    note = "cited outside any unit"
    if row["status"] == "dropped":
        note = f"lost in assembly with {', '.join(str(unit) for unit in row['units'])}"
    return _finding(row, "", note)


_KINDS = (
    ("words", "word"),
    ("equations", "equation"),
    ("code", "code block"),
    ("figures", "figure"),
)


def _authorship(rows: list[dict]) -> list[CheckFinding]:
    return [_author(row, rows) for row in rows if row["kept"]]


def _author(row: dict, rows: list[dict]) -> CheckFinding:
    counts = [(row[name], noun) for name, noun in _KINDS if row[name]]
    held = ", ".join(f"{count} {noun}{'' if count == 1 else 's'}" for count, noun in counts)
    declared = f"; {row['declared']} declared, not recorded" if row["declared"] else ""
    name = author(row["author"], rows)
    return _finding(
        {"id": row["author"]},
        "You" if name == "you" else name,
        f"{share(row, rows)}: {held}{declared}",
    )


_ROW: dict[str, Callable[[dict], CheckFinding]] = {
    "provenance": _provenance,
    "support": _support,
    "quotation": _quotation,
    "coverage": _coverage,
    "verbatim": _verbatim,
    "uncited": _uncited,
    "synthesis": _synthesis,
    "digest": _digest,
    "union": _union,
}


def findings(aid: str, rows: list[dict]) -> list[CheckFinding]:
    return _authorship(rows) if aid == "authorship" else [_ROW[aid](row) for row in rows]
