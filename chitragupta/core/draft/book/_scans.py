"""Step 10: the style check and the verbatim scan over each chapter. They report and never stop the
assembly.
"""

from pathlib import Path

from chitragupta.core.draft import unit as units
from chitragupta.core.draft.book._context import Context, Outcome
from chitragupta.core.draft.dossier._sections import build_dossier_sections
from chitragupta.core.draft.style.spelling.words import RULE as SPELLING_RULE
from chitragupta.core.draft.style.check import StyleReport, build_style
from chitragupta.core.draft.style.report import not_shown
from chitragupta.core.refusals import Refusal


def _counted(report: StyleReport) -> str:
    found = sum(
        1 for finding in report["findings"] if finding["count"] and finding["rule"] != SPELLING_RULE
    )
    hidden = not_shown(report["silenced"])
    return (
        f"Style: {Path(report['draft']).stem}: {found} finding(s){f', {hidden}' if hidden else ''}"
    )


def _style(ctx: Context) -> list[str]:
    lines: list[str] = []
    warnings: dict[str, None] = {}
    for entry in ctx.plan.units:
        try:
            payload = build_style([str(units.draft_path(ctx.book, entry.unit))])
        except Refusal as exc:
            lines.append(f"Style: {entry.unit}: not checked ({str(exc).splitlines()[0]})")
            continue
        lines += [_counted(each) for each in payload["drafts"]]
        warnings.update(dict.fromkeys(payload["warnings"]))
    return [*lines, *(f"Style: {warning}" for warning in warnings)]


def _verbatim(ctx: Context) -> list[str]:
    lines = []
    for entry in ctx.plan.units:
        draft = units.draft_path(ctx.book, entry.unit)
        try:
            build_dossier_sections(str(draft), citekeys=True, write=True)
            found = ctx.scan_verbatim(draft)["findings"]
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
