"""Where each `draft style` finding occurs, and the ids a person fixes or dismisses one by.

An occurrence id hashes the case-folded sentence around it, not its line, so an edit elsewhere keeps
it. Python-side findings have no columns, so their "sentence" is their whole line, and line 0 (a
finding about another file) hashes "".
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


class Fix(TypedDict):
    kind: Literal["replace", "remove"]
    replacements: NotRequired[list[str]]
    # One per choice, in `replacements` order; a removal has one.
    edits: list[FixEdit]


class Dismissal(TypedDict):
    reason: str | None
    date: str


# Lines from 1, columns from 0 in characters, `to_col` past the last one.
class SentenceSpan(TypedDict):
    from_line: int
    from_col: int
    to_line: int
    to_col: int


class Occurrence(TypedDict):
    id: str
    line: int
    # Vale's `Span`: 1-based, inclusive, in code points.
    column: NotRequired[int]
    end_column: NotRequired[int]
    # Absent for a finding about the whole draft.
    sentence: NotRequired[SentenceSpan]
    fix: NotRequired[Fix]
    dismissed: NotRequired[Dismissal]


def _digest(text: str, length: int) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:length]


def group_id(rule: str, match: str) -> str:
    return _digest(f"{rule}\x00{match}", 7)


def occurrence_id(group: str, sentence: str, index: int) -> str:
    """`index` is the occurrence's place among its group's matches in the case-folded `sentence`, so
    two in one sentence differ.
    """
    return f"{group}.{_digest(f'{sentence.casefold()}\x00{index}', 4)}"


def sentence_at(text: str, line: int, column: int | None) -> str:
    """As written, white space collapsed. The whole line when `column` is None, "" for a line
    outside the text. Lines split on the newline alone, as Vale counts them.
    """
    return sentence_in(text.split("\n"), line, column)


def sentence_in(lines: list[str], line: int, column: int | None) -> str:
    """`sentence_at` for a caller that has split the text."""
    return _words(lines, _sentence_span(lines, line, column))


def _words(lines: list[str], span: SentenceSpan | None) -> str:
    if span is None:
        return ""
    held = lines[span["from_line"] - 1 : span["to_line"]]
    held[-1] = held[-1][: span["to_col"]]
    held[0] = held[0][span["from_col"] :]
    return _collapsed("\n".join(held))


def _paragraph(lines: list[str], line: int) -> tuple[int, int]:
    first = last = line - 1
    while first > 0 and lines[first - 1].strip():
        first -= 1
    while last + 1 < len(lines) and lines[last + 1].strip():
        last += 1
    return first, last


def _sentence_span(lines: list[str], line: int, column: int | None) -> SentenceSpan | None:
    """None for a line outside the text, and where there are no words."""
    if not 1 <= line <= len(lines):
        return None
    first, last = (line - 1, line - 1) if column is None else _paragraph(lines, line)
    text = "\n".join(lines[first : last + 1])
    start, end = 0, len(text)
    if column is not None:
        offset = sum(len(row) + 1 for row in lines[first : line - 1]) + column - 1
        ends = [m.end() for m in _SENTENCE_END.finditer(text)]
        start = max((at for at in ends if at <= offset), default=0)
        end = min((at for at in ends if at > offset), default=len(text))
    held = text[start:end]
    if not held.strip():
        return None
    start += len(held) - len(held.lstrip())
    end -= len(held) - len(held.rstrip())
    return SentenceSpan(
        from_line=first + 1 + text.count("\n", 0, start),
        from_col=start - (text.rfind("\n", 0, start) + 1),
        to_line=first + 1 + text.count("\n", 0, end),
        to_col=end - (text.rfind("\n", 0, end) + 1),
    )


def _collapsed(text: str) -> str:
    return " ".join(text.split())


def _kind(action: dict | None) -> tuple[str, list[str | None]] | None:
    """None for `edit`, `suggest`, no action, or a replace with nothing to put in."""
    action = action or {}
    if action.get("Name") == "remove":
        return "remove", [None]
    if action.get("Name") == "replace" and action.get("Params"):
        return "replace", list(action["Params"])
    return None


def _fix(finding: dict, match: str, lines: list[str], spans) -> Fix | None:
    """None as well when the span no longer reads `match` or an edit would touch a citation."""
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
    """Accepts Vale's keys or a Python-side check's, which keeps its own extra keys."""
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
    return occurrence


def _place(finding: dict) -> tuple[int, int, str]:
    span = finding.get("Span") or (0, 0)
    return finding.get("Line", finding.get("line", 0)), span[0], _common(finding)["rule"]


def group(findings: list[dict], text: str) -> "list[StyleFinding]":
    """One per (rule, match), its `line` the first occurrence's, most-repeated first, then by
    line. One occurrence for a person makes the group theirs: the agenda acts on a whole group.
    """
    lines = text.split("\n")
    spans = cache(lambda: style_edits.citation_spans(text))
    groups: dict[tuple[str, str], dict] = {}
    seen: dict[tuple[str, str, str], int] = {}
    for finding in sorted(findings, key=_place):
        common = _common(finding)
        key = (common["rule"], common["match"])
        entry = groups.setdefault(key, _start(common))
        if common.get("repair") == "review" and entry["repair"] == "edit":
            entry["repair"], entry["message"] = "review", common["message"]
        place = _occurrence(finding, common["line"], _fix(finding, common["match"], lines, spans))
        span = _sentence_span(lines, place["line"], place.get("column"))
        sentence = _words(lines, span)
        if span is not None:
            place["sentence"] = span
        same = (*key, sentence.casefold())
        index = seen.get(same, 0)
        seen[same] = index + 1
        entry["occurrences"].append({"id": occurrence_id(entry["id"], sentence, index), **place})
        entry["count"] += 1
    return sorted(groups.values(), key=lambda f: (-f["count"], f["line"]))


def _start(common: dict) -> dict:
    shared = {key: common.get(key, 0 if key == "line" else "") for key in _SHARED}
    extra = {k: v for k, v in common.items() if k not in _SHARED}
    return {
        **shared,
        "count": 0,
        "dismissed": 0,
        "id": group_id(shared["rule"], shared["match"]),
        "occurrences": [],
        **extra,
    }
