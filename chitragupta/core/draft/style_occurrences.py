"""Where each `draft style` finding occurs, and the ids a person fixes
or dismisses one by (#1479).

Findings group per (rule, match), as a chapter never expanding "AI" gave
45 identical findings; each group lists its occurrences in draft order.
An occurrence id hashes the normalised sentence around it, not its line,
so an edit elsewhere keeps it and an edit to that sentence changes it.
Python-side findings have no columns, so their "sentence" is their whole
line, and line 0 (a finding about another file) hashes "".
"""

import hashlib
import re
from functools import cache
from typing import TYPE_CHECKING, Literal, NotRequired, TypedDict

from chitragupta.core.draft import style_edits
from chitragupta.core.draft.style_edits import FixEdit

if TYPE_CHECKING:
    from chitragupta.core.draft.style_check import StyleFinding

_SENTENCE_END = re.compile(r"[.?!](?=\s)")
_SHARED = ("rule", "match", "line", "message", "severity")
# A Python-side finding's own keys that belong to one occurrence, not its group.
_OWN = ("places", "suggestions")


class Fix(TypedDict):
    kind: Literal["replace", "remove"]
    replacements: NotRequired[list[str]]
    # One per choice, in `replacements` order; a removal has one.
    edits: list[FixEdit]


class Dismissal(TypedDict):
    reason: str | None
    date: str


class Place(TypedDict):
    line: int
    text: str


class Suggestion(TypedDict):
    source: Literal["rule"]
    kind: Literal["trim"]
    text: str
    line: int
    # Citekeys only the trimmed sentence holds in the places' paragraphs.
    keep_citations: list[str]
    new_words: list[str]


class Occurrence(TypedDict):
    id: str
    line: int
    # Vale's `Span`: 1-based, inclusive, in code points.
    column: NotRequired[int]
    end_column: NotRequired[int]
    fix: NotRequired[Fix]
    dismissed: NotRequired[Dismissal]
    # Every passage a finding about more than one compares, in draft order.
    places: NotRequired[list[Place]]
    suggestions: NotRequired[list[Suggestion]]


def _digest(text: str, length: int) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]


def group_id(rule: str, match: str) -> str:
    return _digest(f"{rule}\x00{match}", 7)


def occurrence_id(group: str, sentence: str, index: int) -> str:
    """`index` is the occurrence's place among its group's matches in
    `sentence`, so two in one sentence differ."""
    return f"{group}.{_digest(f'{sentence}\x00{index}', 4)}"


def sentence_at(text: str, line: int, column: int | None) -> str:
    """The normalised sentence holding `column` of `line` (both 1-based,
    lines split on "\\n" as Vale counts them): the whole line when
    `column` is None, "" for a line outside the text."""
    return _sentence(text.split("\n"), line, column)


def _sentence(lines: list[str], line: int, column: int | None) -> str:
    if not 1 <= line <= len(lines):
        return ""
    if column is None:
        return _normalised(lines[line - 1])
    first = last = line - 1
    while first > 0 and lines[first - 1].strip():
        first -= 1
    while last + 1 < len(lines) and lines[last + 1].strip():
        last += 1
    paragraph = "\n".join(lines[first : last + 1])
    offset = sum(len(text) + 1 for text in lines[first : line - 1]) + column - 1
    ends = list(_SENTENCE_END.finditer(paragraph))
    start = max((m.end() for m in ends if m.end() <= offset), default=0)
    end = min((m.end() for m in ends if m.start() >= offset), default=len(paragraph))
    return _normalised(paragraph[start:end])


def _normalised(text: str) -> str:
    return " ".join(text.split()).casefold()


def _kind(action: dict | None) -> tuple[str, list[str | None]] | None:
    """Vale's `replace` with its `Params`, or `remove`; None for `edit`,
    `suggest`, no action, or a replace with nothing to put in."""
    action = action or {}
    if action.get("Name") == "remove":
        return "remove", [None]
    if action.get("Name") == "replace" and action.get("Params"):
        return "replace", list(action["Params"])
    return None


def _fix(finding: dict, match: str, lines: list[str], spans) -> Fix | None:
    """The fix with its exact edits; None as well when the span no longer
    reads `match` or an edit would touch a citation."""
    kind, span = _kind(finding.get("Action")), finding.get("Span")
    line = finding.get("Line", 0)
    if not kind or not span or not 1 <= line <= len(lines):
        return None
    if lines[line - 1][span[0] - 1 : span[1]] != match:
        return None
    edits = [style_edits.edit_for(lines, line, span[0], span[1], match, r) for r in kind[1]]
    start = style_edits.line_start(lines, line)
    if any(
        style_edits.overlaps(spans(), start + e["column"] - 1, start + e["end_column"])
        for e in edits
    ):
        return None
    fix: Fix = {"kind": "remove", "edits": edits}
    if kind[0] == "replace":
        fix = {"kind": "replace", "replacements": [str(r) for r in kind[1]], "edits": edits}
    return fix


def _common(finding: dict) -> dict:
    """`finding` in the shared lower-case shape, from Vale's keys or a
    Python-side check's, which keeps its own extra keys (`repair`, ...)."""
    if "Check" not in finding and "rule" in finding:
        return {k: v for k, v in finding.items() if k != "count"}
    return {
        "rule": finding.get("Check", ""),
        "match": finding.get("Match", ""),
        "line": finding.get("Line", 0),
        "message": finding.get("Message", ""),
        "severity": finding.get("Severity", ""),
    }


def _occurrence(finding: dict, line: int, fix: Fix | None) -> dict:
    occurrence: dict = {"line": line}
    span = finding.get("Span")
    if span:
        occurrence["column"], occurrence["end_column"] = span[0], span[1]
    if fix:
        occurrence["fix"] = fix
    occurrence.update({key: finding[key] for key in _OWN if key in finding})
    return occurrence


def _place(finding: dict) -> tuple[int, int, str]:
    span = finding.get("Span") or (0, 0)
    return finding.get("Line", finding.get("line", 0)), span[0], _common(finding)["rule"]


def group(findings: list[dict], text: str) -> "list[StyleFinding]":
    """One `StyleFinding` per (rule, match), its `line` the first
    occurrence's, most-repeated first, then by line. `findings` are
    Vale's dicts or a Python-side check's; `text` is the draft's own."""
    lines = text.split("\n")
    spans = cache(lambda: style_edits.citation_spans(text))
    groups: dict[tuple[str, str], dict] = {}
    seen: dict[tuple[str, str, str], int] = {}
    for finding in sorted(findings, key=_place):
        common = _common(finding)
        key = (common["rule"], common["match"])
        entry = groups.setdefault(key, _start(common))
        place = _occurrence(finding, common["line"], _fix(finding, common["match"], lines, spans))
        # What a finding about two passages compared, so an edit to either changes its id.
        basis = finding.get("basis")
        sentence = (
            _normalised(basis) if basis else _sentence(lines, place["line"], place.get("column"))
        )
        index = seen.get((*key, sentence), 0)
        seen[(*key, sentence)] = index + 1
        entry["occurrences"].append({"id": occurrence_id(entry["id"], sentence, index), **place})
        entry["count"] += 1
    return sorted(groups.values(), key=lambda f: (-f["count"], f["line"]))


def _start(common: dict) -> dict:
    shared = {key: common.get(key, 0 if key == "line" else "") for key in _SHARED}
    extra = {k: v for k, v in common.items() if k not in (*_SHARED, *_OWN, "basis")}
    return {
        **shared,
        "count": 0,
        "dismissed": 0,
        "id": group_id(shared["rule"], shared["match"]),
        "occurrences": [],
        **extra,
    }
