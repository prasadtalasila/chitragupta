"""Which occurrences an id's fix reaches, and the edits `draft style`
attached to them (#1479). Pure: the caller reads and writes the draft.

A group fix runs only on `repair="edit"` groups: a person fixing one
occurrence is its reviewer, an agent fixing a whole group is not.
"""

from typing import TYPE_CHECKING, NamedTuple

from chitragupta.core.draft import style_dismissed, style_edits
from chitragupta.core.draft.style_edits import FixEdit
from chitragupta.core.draft.style_occurrences import Occurrence
from chitragupta.core.refusals import UsageRefused

if TYPE_CHECKING:
    from chitragupta.core.draft.style_check import StyleFinding


class Edit(NamedTuple):
    finding: "StyleFinding"
    occurrence: Occurrence
    edit: FixEdit


class Skipped(NamedTuple):
    id: str
    reason: str


class _Skip(Exception):
    pass


def _chosen(occ: Occurrence, with_: str | None) -> FixEdit:
    fix = occ.get("fix")
    if fix is None:
        raise _Skip("it has no fix; edit it by hand")
    offered = fix.get("replacements", [])
    if with_ is not None:
        if with_ not in offered:
            raise _Skip(f"it does not offer {with_!r}")
        return fix["edits"][offered.index(with_)]
    if fix["kind"] == "remove" or len(offered) == 1:
        return fix["edits"][0]
    raise _Skip(f"it offers {', '.join(map(repr, offered))}; pick one with --with")


def _edit(finding: "StyleFinding", occ: Occurrence, with_: str | None) -> Edit:
    return Edit(finding, occ, _chosen(occ, with_))


def _one(findings: "list[StyleFinding]", ident: str, with_: str | None) -> Edit:
    finding, occ = style_dismissed.find(findings, ident)
    offered = occ.get("fix", {}).get("replacements", [])
    if with_ is not None and with_ not in offered:
        raise UsageRefused(f"{ident} does not offer {with_!r}; it offers {offered or 'removal'}.")
    try:
        return _edit(finding, occ, with_)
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
        ids = " ".join(
            o["id"] for o in finding["occurrences"] if "fix" in o and "dismissed" not in o
        )
        tail = f"it is fixed one occurrence at a time: {ids}" if ids else "none has a fix"
        raise UsageRefused(f"{ident} needs a person's review, so {tail}.")
    return finding


def _meets(before: FixEdit, after: FixEdit) -> bool:
    return before["line"] == after["line"] and after["column"] <= before["end_column"] + 1


def _apart(edits: list[Edit]) -> tuple[list[Edit], list[Skipped]]:
    """`edits` less each whose range overlaps or touches the one kept
    before it on its line: made together, the later range would be stale."""
    kept: list[Edit] = []
    met: list[Skipped] = []
    for edit in sorted(edits, key=lambda e: (e.edit["line"], e.edit["column"])):
        if kept and _meets(kept[-1].edit, edit.edit):
            reason = f"its edit meets {kept[-1].occurrence['id']}'s; fix it again after this"
            met.append(Skipped(edit.occurrence["id"], reason))
        else:
            kept.append(edit)
    return kept, met


def plan(
    findings: "list[StyleFinding]", ident: str, with_: str | None = None
) -> tuple[list[Edit], list[Skipped]]:
    """The edits fixing `ident`, an occurrence id or a group id, and the
    live occurrences of a group it leaves, each with why."""
    if "." in ident:
        return [_one(findings, ident, with_)], []
    finding = _group(findings, ident)
    edits, skipped = [], []
    for occ in finding["occurrences"]:
        if "dismissed" in occ:
            continue
        try:
            edits.append(_edit(finding, occ, with_))
        except _Skip as exc:
            skipped.append(Skipped(occ["id"], str(exc)))
    edits, met = _apart(edits)
    skipped += met
    if not edits:
        reasons = "; ".join(f"{s.id}: {s.reason}" for s in skipped) or "every one is dismissed"
        raise UsageRefused(f"Nothing in {ident} can be fixed ({reasons}).")
    return edits, skipped


def applied(text: str, edits: list[Edit]) -> str:
    return style_edits.applied(text, [edit.edit for edit in edits])
