"""What a planned carry tells its reader: the `revisions.md` entry of each
draft it writes, and the warnings and checklist lines no single dossier
edit owns."""

from typing import TYPE_CHECKING

from chitragupta.core.draft.carry import dossier_edits, markers, refs
from chitragupta.core.draft.dossier import REVISIONS_MD, dossier_dir, draft_relpath
from chitragupta.core.draft.style_language import language_of

if TYPE_CHECKING:
    from chitragupta.core.draft.carry.plan import CarryPlan

PROVENANCE_JSON = "provenance.json"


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


def logged(plan: "CarryPlan", pruned: list[str], math_gone: list[str]) -> None:
    what = f"{plan.selection['kind']} {plan.selection['value']!r}"
    kind = "move" if plan.move else "copy"
    plan.appends[dossier_edits.unlinked(dossier_dir(plan.target) / REVISIONS_MD)] = (
        dossier_edits.entry(
            f"carried in ({kind}) from {draft_relpath(plan.source)}: {what}", _summary(plan)
        )
    )
    if plan.move:
        lines = [f"Evidence blocks pruned: {_named(pruned)}."]
        if math_gone:
            lines.append(f"math.md rows removed: {_named(math_gone)}.")
        plan.appends[dossier_edits.unlinked(dossier_dir(plan.source) / REVISIONS_MD)] = (
            dossier_edits.entry(
                f"carried out (move) to {draft_relpath(plan.target)}: {what}", lines
            )
        )


def notes(plan: "CarryPlan", chunk: str, new_source: str) -> None:
    if language_of(plan.source) != language_of(plan.target):
        plan.warnings.append("The two drafts declare different languages; nothing is converted.")
    if plan.selection["snapped"]:
        plan.warnings.append("The range began or ended inside a block; whole blocks are carried.")
    for found in refs.left_behind(chunk):
        plan.checklist.append(
            f"{found} is carried without its definition, which stays in the source."
        )
    if (dossier_dir(plan.target) / PROVENANCE_JSON).is_file():
        plan.checklist.append("The target's provenance.json is out of date: regenerate it.")
    if plan.move:
        for ref in sorted(set(refs.figure_markers(chunk)) - set(refs.figure_markers(new_source))):
            plan.checklist.append(f"{ref} is no longer used by the source; its files are kept.")
        cited = set(markers.cited(new_source))
        for ref in plan.brought:
            if ref not in cited:
                plan.checklist.append(
                    f"{markers.named(ref)} was brought along and stays in the source, "
                    "which no longer cites it."
                )
