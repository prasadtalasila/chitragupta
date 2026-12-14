"""The edit a style finding's fix makes, and which occurrences an id's fix
reaches (#1479). Pure: the caller reads and writes the draft.

A group fix runs only on `repair="edit"` groups: a person fixing one
occurrence is its reviewer, an agent fixing a whole group is not. No edit
may touch a citation, so a fix can never change what the gate checks.
"""

import re
from typing import TYPE_CHECKING, NamedTuple

from chitragupta.core.draft import _pandoc_cites, citation_gate, style_dismissed
from chitragupta.core.draft.style_occurrences import Occurrence
from chitragupta.core.refusals import UsageRefused

if TYPE_CHECKING:
    from chitragupta.core.draft.style_check import StyleFinding

_BRACKETED = re.compile(r"\[[^\[\]]*@[^\[\]]*\]")
_NOT_A_SENTENCE_START = re.compile(r"[\w,;]$")


class Edit(NamedTuple):
    finding: "StyleFinding"
    occurrence: Occurrence
    replacement: str | None


class Skipped(NamedTuple):
    id: str
    reason: str


class _Skip(Exception):
    pass


def _offsets(text: str, occ: Occurrence) -> tuple[int, int]:
    """`occ`'s span as offsets into `text`; a whole line without columns."""
    lines = text.split("\n")
    start = sum(len(line) + 1 for line in lines[: occ["line"] - 1])
    if "column" not in occ:
        return start, start + len(lines[occ["line"] - 1]) if occ["line"] <= len(lines) else start
    start += occ["column"] - 1
    return start, start + occ["end_column"] - occ["column"] + 1


def _span(text: str, occ: Occurrence, match: str) -> tuple[int, int]:
    if "column" not in occ:
        raise UsageRefused(f"{occ['id']} marks a whole line, with no columns to fix by.")
    start, end = _offsets(text, occ)
    if text[start:end] != match:
        raise UsageRefused(f"The text at {occ['id']} no longer reads {match!r}.")
    return start, end


def _capitalised(text: str, at: int) -> str:
    while at < len(text) and text[at] in " \t":
        at += 1
    return text[:at] + text[at : at + 1].upper() + text[at + 1 :]


def apply_fix(text: str, occ: Occurrence, match: str, replacement: str | None) -> str:
    """`text` with `match` at `occ` replaced, or removed when `replacement`
    is None: a replacement keeps the match's initial capital; a removal
    eats one adjacent space and capitalises the next word when the match
    began a sentence. Refuses text that no longer reads as `match`."""
    start, end = _span(text, occ, match)
    if replacement is not None:
        if match[:1].isupper():
            replacement = replacement[:1].upper() + replacement[1:]
        return text[:start] + replacement + text[end:]
    began = match[:1].isupper() and not _NOT_A_SENTENCE_START.search(text[:start].rstrip())
    if text[end : end + 1] == " ":
        end += 1
    elif start and text[start - 1] == " ":
        start -= 1
    text = text[:start] + text[end:]
    return _capitalised(text, start) if began else text


def _citation_spans(text: str) -> list[tuple[int, int]]:
    spans = [(start, end) for start, end, _ in _pandoc_cites.citations(text)]
    spans += [match.span() for match in _BRACKETED.finditer(text)]
    return spans + [m.span() for m in citation_gate._LATEX_CITE_RE.finditer(text)]  # pylint: disable=protected-access


def overlaps_citation(text: str, occ: Occurrence) -> bool:
    start, end = _offsets(text, occ)
    return any(start < high and low < end for low, high in _citation_spans(text))


def _replacement(occ: Occurrence, with_: str | None) -> str | None:
    fix = occ.get("fix")
    if fix is None:
        raise _Skip("it has no fix; edit it by hand")
    offered = fix.get("replacements", [])
    if fix["kind"] == "remove":
        return None
    if with_ in offered:
        return with_
    if len(offered) == 1:
        return offered[0]
    raise _Skip(f"it offers {', '.join(map(repr, offered))}; pick one with --with")


def _edit(finding: "StyleFinding", occ: Occurrence, text: str, with_: str | None) -> Edit:
    replacement = _replacement(occ, with_)
    if overlaps_citation(text, occ):
        raise _Skip("it overlaps a citation")
    return Edit(finding, occ, replacement)


def _one(findings: "list[StyleFinding]", ident: str, text: str, with_: str | None) -> Edit:
    finding, occ = style_dismissed.find(findings, ident)
    offered = occ.get("fix", {}).get("replacements", [])
    if with_ is not None and with_ not in offered:
        raise UsageRefused(f"{ident} does not offer {with_!r}; it offers {offered or 'removal'}.")
    try:
        return _edit(finding, occ, text, with_)
    except _Skip as exc:
        raise UsageRefused(f"{ident} cannot be fixed: {exc}.") from exc


def _group(findings: "list[StyleFinding]", ident: str) -> "StyleFinding":
    found = [finding for finding in findings if finding["id"] == ident]
    if not found:
        raise UsageRefused(f"No style finding has the id {ident}.")
    if len(found) > 1:
        raise UsageRefused(f"The id {ident} names {len(found)} groups; fix their occurrences.")
    finding = found[0]
    if finding.get("repair") == "review":
        ids = " ".join(o["id"] for o in finding["occurrences"] if "fix" in o) or "none"
        raise UsageRefused(
            f"{ident} needs a person's review, so it is fixed one occurrence at a time: {ids}."
        )
    return finding


def plan(
    findings: "list[StyleFinding]", ident: str, text: str, with_: str | None = None
) -> tuple[list[Edit], list[Skipped]]:
    """The edits fixing `ident`, an occurrence id or a group id, and the
    live occurrences of a group it leaves, each with why."""
    if "." in ident:
        return [_one(findings, ident, text, with_)], []
    finding = _group(findings, ident)
    edits, skipped = [], []
    for occ in finding["occurrences"]:
        if "dismissed" in occ:
            continue
        try:
            edits.append(_edit(finding, occ, text, with_))
        except _Skip as exc:
            skipped.append(Skipped(occ["id"], str(exc)))
    if not edits:
        reasons = "; ".join(f"{s.id}: {s.reason}" for s in skipped) or "every one is dismissed"
        raise UsageRefused(f"Nothing in {ident} can be fixed ({reasons}).")
    return edits, skipped


def applied(text: str, edits: list[Edit]) -> str:
    """`text` with every edit made, last first, so each span still holds."""
    last_first = sorted(edits, key=lambda e: _offsets(text, e.occurrence), reverse=True)
    for edit in last_first:
        text = apply_fix(text, edit.occurrence, edit.finding["match"], edit.replacement)
    return text
