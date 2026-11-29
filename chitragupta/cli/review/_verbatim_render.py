"""What `review verbatim`'s four modes print, each from its payload alone."""

from chitragupta.cli.review import _emit
from chitragupta.core.review.verbatim_check import (
    VerbatimLocatePayload,
    VerbatimOverlapPayload,
    VerbatimRecheckPayload,
    VerbatimScanPayload,
    VerbatimScanShown,
)
from chitragupta.core.review.verbatim_check._scan_notes import (
    _draft_position,
    _flags,
    _not_run_lines,
    _page_range,
    _tier_note,
    _words_note,
)


def render_overlap(payload: VerbatimOverlapPayload) -> str:
    citekey = payload["citekey"]
    if not payload["source_found"]:
        return f"no source text for {citekey}\n"
    lines = (
        [] if payload["runs"] else [f"{citekey}: no verbatim run of >= {payload['n']} words found"]
    )
    lines += [
        f"  [{run['words']} words, pdf p.{run['page']}] {run['fragment']}\n"
        f"      in: {run['context']}..."
        for run in payload["runs"]
    ]
    return "".join(f"{line}\n" for line in lines)


def render_locate(payload: VerbatimLocatePayload) -> str:
    lines = [f"{payload['citekey']}: {payload['pages']} pdf pages"]
    for found in payload["phrases"]:
        top = ", ".join(f"p.{hit['page']} ({hit['score']:.0%})" for hit in found["best"])
        lines.append(f"  {found['phrase']!r}\n      -> {top}")
    return "".join(f"{line}\n" for line in lines)


def _finding_lines(finding: dict) -> list[str]:
    flags = _flags(finding)
    flag_text = f" [{', '.join(flags)}]" if flags else ""
    position = _draft_position(finding)
    where = f", draft {position}" if position else ""
    lines = [
        f"  [{_words_note(finding)}, pdf {_page_range(finding)}{where}] "
        f"{finding['citekey']} ({_tier_note(finding)}){flag_text}"
    ]
    # "draft:" only where a source side is printed beside it.
    if finding["source_text"] is None:
        lines.append(f"      {finding['fragment']}")
    else:
        lines.append(f"      draft:  {finding['fragment']}")
        lines.append(f"      source: {finding['source_text']}")
    lines.append(f"      in: {finding['context']}...")
    return lines


def render_scan_report(report: VerbatimScanShown) -> str:
    findings = report["findings"]
    if not findings:
        text = f"no verbatim run of >= {report['min_run']} words found anywhere in the draft"
    else:
        text = "\n".join(line for finding in findings for line in _finding_lines(finding))
    if report["suppressed"]:
        text += (
            f"\n\n{report['suppressed']} finding(s) suppressed by the allowlist "
            f"({report['allowlist']})."
        )
    for line in _not_run_lines(report["tiers_not_run"]):
        text += f"\n\n{line}"
    return text + "\n"


def render_scan(payload: VerbatimScanPayload) -> str:
    return render_scan_report(payload) + _emit.written_lines(payload["written"])


def render_recheck(payload: VerbatimRecheckPayload) -> str:
    lines = [
        f"baseline: {payload['baseline']}",
        f"floor:    --min-run {payload['min_run']} --gap {payload['gap']} (from the baseline)",
        "",
    ]
    for label in ("resolved", "persisting", "new"):
        items = payload[label]
        lines.append(f"  {label} ({len(items)}):")
        if not items:
            lines.append("      -")
        for f in items:
            lines.append(
                f"      {f['id']}  [{f['span_words']} words, {f['severity']}] "
                f"{f['citekey']} {_page_range(f)}"
                + (f" -- draft {_draft_position(f)}" if _draft_position(f) else "")
            )
        lines.append("")
    before, after = payload["objective_before"], payload["objective_after"]
    lines.append(f"objective findings (long + short): {before} -> {after} ({after - before:+d})")
    for warning in payload["warnings"]:
        lines.append(f"\nwarning: {warning}")
    return "\n".join(lines) + "\n"
