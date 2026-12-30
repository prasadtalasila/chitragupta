"""Each filed finding in one shape, in its report's own order: where it is in the draft, the draft's
words where the report holds them, and the aid's words about them.
"""

from collections.abc import Callable
from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.review.citation_coverage import UNCITED_CANDIDATES
from chitragupta.core.review.verbatim_digest import excerpt
from chitragupta.core.review._quotation_render import _near, which
from chitragupta.core.review.results_view._authors import declared, shown
from chitragupta.core.review.results_view._phrases import reason, top
from chitragupta.core.review.results_view._words import in_doubt, share
from chitragupta.core.review.figure_layout._report import finding_text
from chitragupta.core.review.verbatim_check import page_range


class CheckFinding(TypedDict):
    id: str
    # In the draft as it was when the report was filed.
    line: int | None
    section: str | None
    citekey: str | None
    # The draft's own words, or empty where the report holds none. Coverage gives the paper's
    # title and authorship the author.
    text: str
    # What the report says of it.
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
        note = f"source unavailable: {reason(row['note'])}"
    return _finding(row, row["claim"], note)


def _support(row: dict) -> CheckFinding:
    page = (row.get("passage") or {}).get("page")
    note = f"support score {row['score']:.0%}{f', from p.{page}' if page else ''}"
    if row["note"] is not None:
        note = f"not scored: {reason(row['note'])}"
    return _finding(row, row["claim"], note)


def _quotation(report: dict, rows: list[dict]) -> list[CheckFinding]:
    absent = [_finding(row, row["quote"], f"not found verbatim; {_near(row)}") for row in rows]
    return absent + [
        _finding({"id": each["id"], "citekey": each["citekey"]}, "", _unchecked(each))
        for each in report["quotes"]
        if each["verdict"] == "unverifiable"
    ]


def _unchecked(quote: dict) -> str:
    # A report from before prose quotations gives no origin: all its quotes are the dossier's.
    what = "quotation in the draft" if quote.get("origin") == "prose" else "quote in the dossier"
    why = reason(quote["reason"] or "no reason was filed")
    return f"{what}{which(quote['index'], quote['of'])} could not be checked: {why}"


def _coverage(report: dict, rows: list[dict]) -> list[CheckFinding]:
    return [_paper(row, top(report["k"])) for row in rows]


def _paper(row: dict, depth: str) -> CheckFinding:
    note = f"cited, but not in {depth} of any search"
    if row["status"] == UNCITED_CANDIDATES:
        # A report from before the queries were kept beside each paper has none.
        queries = [hit["query"] for hit in row.get("queries") or ()]
        where = "" if depth == "the top result" else "in "
        note = f"not cited; {where}{depth} of: {'; '.join(queries)}" if queries else "not cited"
    return _finding(row, row["title"] or "", note)


_LIKENESS = {"exact": "the same on", "skip-gram": "nearly the same on"}


def _verbatim(row: dict) -> CheckFinding:
    like = _LIKENESS.get(row["tier"], "close in meaning to")
    note = f"{row['span_words']} words, {like} {page_range(row)} of the paper"
    note += "" if row["cites_source"] else ", its paragraph does not cite the paper"
    note += ", touches quotation marks" if row["quoted"] else ""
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
    said = row["summary"].removeprefix(f'"{excerpt(text)}" -- ')
    keys = [str(key) for key in row["citekeys"]]
    if row["class"] == "unsupported-text":
        said = "few of its words are in any one passage of the paper it cites" if keys else said
        said = f"no support found: {said}"
    elif row["class"] == "copy-mismatch":
        said = f"nearly copied from {said.removeprefix('nearly on ')}"
    elif row["class"] == "unquoted-text":
        said = "not copied word for word"
    return _finding(row, text, said, keys[0] if keys else None)


def _union(report: dict, rows: list[dict]) -> list[CheckFinding]:
    return [_cited(row, in_doubt(report)) for row in rows]


def _cited(row: dict, doubt: bool) -> CheckFinding:
    note = "cited outside any chapter or section"
    if row["status"] == "dropped":
        units = ", ".join(str(unit) for unit in row["units"])
        note = f"cited by {units}, which the book leaves out"
        note += "; it may still be in a part not compared or read" if doubt else ""
    return _finding(row, "", note)


_KINDS = (
    ("words", "word"),
    ("equations", "equation"),
    ("code", "code block"),
    ("figures", "figure"),
)


def _authorship(_: dict, rows: list[dict]) -> list[CheckFinding]:
    return [_author(row, rows) for row in rows if row["kept"]]


def _author(row: dict, rows: list[dict]) -> CheckFinding:
    counts = [(row[name], noun) for name, noun in _KINDS if row[name]]
    held = ", ".join(f"{count} {noun}{'' if count == 1 else 's'}" for count, noun in counts)
    said = declared(row)
    return _finding(
        {"id": row["author"]},
        shown(row, rows),
        f"{share(row, rows)}: {held}{f'; {said}' if said else ''}",
    )


def _reader(row: dict) -> CheckFinding:
    # Its own section is the one that was asked to be read, which may hold the finding's.
    sense = ", a word known in another sense" if row["sense"] else ""
    said = f"{row['kind'].capitalize()}{sense}{row['found_by']}: {row['why']}"
    return _finding({**row, "section": None}, row["quote"], said)


def _figure(_: dict, rows: list[dict]) -> list[CheckFinding]:
    return [
        _finding({"id": str(index)}, draft_relpath(Path(row["figure"])), finding_text(row))
        for index, row in enumerate(rows)
    ]


_ROW: dict[str, Callable[[dict], CheckFinding]] = {
    "provenance": _provenance,
    "support": _support,
    "verbatim": _verbatim,
    "uncited": _uncited,
    "synthesis": _synthesis,
    "digest": _digest,
    "reader": _reader,
}


_WHOLE: dict[str, Callable[[dict, list[dict]], list[CheckFinding]]] = {
    "quotation": _quotation,
    "coverage": _coverage,
    "authorship": _authorship,
    "figure": _figure,
    "union": _union,
}


def findings(aid: str, report: dict, rows: list[dict]) -> list[CheckFinding]:
    if aid in _WHOLE:
        return _WHOLE[aid](report, rows)
    return [_ROW[aid](row) for row in rows]
