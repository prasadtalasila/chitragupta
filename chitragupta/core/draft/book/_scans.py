"""Step 10: the style check and the verbatim scan over each chapter, when
asked for. Review aids: they report and never stop the assembly."""

from pathlib import Path

from chitragupta.core.draft import unit as units
from chitragupta.core.draft.book._context import Context, Outcome
from chitragupta.core.draft.dossier._sections import build_dossier_sections
from chitragupta.core.draft.style_check import build_style
from chitragupta.core.refusals import Refusal
from chitragupta.core.review.verbatim_check import build_verbatim_scan


def _style(ctx: Context) -> list[str]:
    drafts = [str(units.draft_path(ctx.book, entry.unit)) for entry in ctx.plan.units]
    payload = build_style(drafts)
    lines = [
        f"Style: {Path(each['draft']).stem}: {len(each['findings'])} finding(s)"
        for each in payload["drafts"]
    ]
    return [*lines, *(f"Style: {warning}" for warning in payload["warnings"])]


def _verbatim(ctx: Context) -> list[str]:
    lines = []
    for entry in ctx.plan.units:
        draft = units.draft_path(ctx.book, entry.unit)
        try:
            build_dossier_sections(str(draft), citekeys=True, write=True)
            found = build_verbatim_scan(draft)["findings"]
        except Refusal as exc:
            lines.append(f"Verbatim: {entry.unit}: not scanned ({str(exc).splitlines()[0]})")
            continue
        lines.append(f"Verbatim: {entry.unit}: {len(found)} finding(s)")
    return lines


def scan(ctx: Context) -> Outcome:
    options = ctx.status.doc["options"]
    if not (options["style"] or options["verbatim"]):
        return Outcome("skipped", "not selected")
    lines = [
        *(_style(ctx) if options["style"] else []),
        *(_verbatim(ctx) if options["verbatim"] else []),
    ]
    return Outcome("ok", f"{len(lines)} line(s)", lines)
