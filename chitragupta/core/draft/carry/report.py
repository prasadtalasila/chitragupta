"""What a planned carry tells its reader: the `revisions.md` entry of each draft it writes, and the
warnings and checklist lines no single dossier edit owns.
"""

import re
from pathlib import Path
from typing import TYPE_CHECKING

from chitragupta.core.draft import citation_gate, registry
from chitragupta.core.draft.carry import dossier_edits, markers, refs
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.style_language import language_of

if TYPE_CHECKING:
    from chitragupta.core.draft.carry.plan import CarryPlan

PROVENANCE_JSON = "provenance.json"

_DEFINITION = re.compile(r"^ {0,3}\[([^\]\n]+)\]:", re.MULTILINE)
_REFERENCE = re.compile(r"\[([^\]\n]*)\]\[([^\]\n]*)\]")
_LINK = re.compile(r"\[[^\]\n]*\]\(#([A-Za-z0-9][A-Za-z0-9._:-]*)\)")


def _named(items: list[str]) -> str:
    return ", ".join(f"`{item}`" for item in items) or "none"


def _summary(plan: "CarryPlan") -> list[str]:
    lines = [f"Citekeys: {_named([key['citekey'] for key in plan.keys])}."]
    figures = [f["target"] for f in plan.files if f["action"] not in ("dropped", "omitted")]
    if figures:
        lines.append(f"Figures and images: {', '.join(figures)}.")
    if plan.glossary:
        lines.append(f"Glossary terms: {', '.join(plan.glossary)}.")
    if plan.math:
        lines.append(f"math.md rows: {_named(plan.math)}.")
    if plan.brought:
        brought = ", ".join(markers.named(ref) for ref in plan.brought)
        lines.append(f"Brought along, as the carried text cites them: {brought}.")
    for paper in plan.reopened:
        still = (
            f" Still rejected in an edited row: {', '.join(paper['still_rejected'])}."
            if paper["still_rejected"]
            else ""
        )
        reasons = "; ".join(paper["reasons"])
        lines.append(f"Reopened `{paper['citekey']}`, rejected earlier because: {reasons}.{still}")
    lines.append(
        "retrieval.md is not carried: re-grounding works from the carried evidence blocks only."
    )
    return lines


def _log(plan: "CarryPlan", draft: Path, title: str, lines: list[str]) -> None:
    path, text = dossier_edits.logged(draft, title, lines)
    plan.appends[path] = text


def logged(plan: "CarryPlan", pruned: list[str], math_gone: list[str]) -> None:
    what = f"{plan.selection['kind']} {plan.selection['value']!r}"
    kind = "move" if plan.move else "copy"
    source, target = draft_relpath(plan.source), draft_relpath(plan.target)
    _log(plan, plan.target, f"carried in ({kind}) from {source}: {what}", _summary(plan))
    if plan.move:
        lines = [f"Evidence blocks pruned: {_named(pruned)}."]
        if math_gone:
            lines.append(f"math.md rows removed: {_named(math_gone)}.")
        _log(plan, plan.source, f"carried out (move) to {target}: {what}", lines)


def _left_behind(chunk: str) -> list[str]:
    """A footnote or reference link whose definition is carried too is not one."""
    defined = {label.lower() for label in _DEFINITION.findall(chunk)}
    found = []
    for ref in refs.left_behind(chunk):
        link = _REFERENCE.fullmatch(ref)
        label = (link.group(2) or link.group(1)) if link else ref[1:-1]
        if label.lower() not in defined:
            found.append(ref)
    return found


def _dangling(chunk: str, new_source: str) -> list[str]:
    staying = citation_gate._blank_code(new_source)
    took = registry.labels(citation_gate._blank_code(chunk)) - registry.labels(staying)
    return [
        f"{new_source[m.start() : m.end()]} in the source links to `{m.group(1)}`, which the move "
        "took with it."
        for m in _LINK.finditer(staying)
        if m.group(1) in took
    ]


def notes(plan: "CarryPlan", chunk: str, new_source: str) -> None:
    if language_of(plan.source) != language_of(plan.target):
        plan.warnings.append("The two drafts declare different languages; nothing is converted.")
    if plan.selection["snapped"]:
        plan.warnings.append("The range began or ended inside a block; whole blocks are carried.")
    for found in _left_behind(chunk):
        plan.checklist.append(
            f"{found} is carried without its definition, which stays in the source."
        )
    if (dossier_dir(plan.target) / PROVENANCE_JSON).is_file():
        plan.checklist.append("The target's provenance.json is out of date: regenerate it.")
    if plan.move:
        plan.checklist += _dangling(chunk, new_source)
        for ref in sorted(set(refs.figure_markers(chunk)) - set(refs.figure_markers(new_source))):
            plan.checklist.append(f"{ref} is no longer used by the source; its files are kept.")
        cited = set(markers.cited(new_source))
        for ref in plan.brought:
            if ref not in cited:
                plan.checklist.append(
                    f"{markers.named(ref)} was brought along and stays in the source, "
                    "which no longer cites it."
                )
