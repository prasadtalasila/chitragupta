"""The Markdown report `scan --write` files: standing preamble prose plus the findings, grouped
into severity buckets.
"""

from pathlib import Path

from chitragupta.core import config
from chitragupta.core import review
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.review.passage_diff import annotate
from chitragupta.core.review.verbatim_check._scan import (
    BUCKET_ORDER,
    ScanResult,
    _bucket,
    _bucket_title,
)
from chitragupta.core.review.verbatim_check._scan_notes import (
    draft_position,
    finding_flags,
    page_range,
    tier_note,
    words_note,
)
from chitragupta.core.review.verbatim_check._scan_preamble import _how_to_read
from chitragupta.core.wording import one_line


def render_scan_markdown(draft: str | Path, result: ScanResult, command: str) -> str:
    """`command` is the envelope's, shared with `scan_payload` so header and envelope agree."""
    allowlist_path = config.VERBATIM_ALLOWLIST_PATH
    # Shown relative to the project: an absolute path would put the author's home directory into
    # every committed report (#1167).
    shown = draft_relpath(allowlist_path)
    if not allowlist_path.exists():
        allowlist_line = f"- Allowlist: none configured (`{shown}` not found)"
    else:
        allowlist_line = f"- Allowlist: `{shown}` ({result.suppressed} finding(s) suppressed)"

    lines = review.header(Path(draft), "verbatim", command)
    lines = lines[:-1] + [allowlist_line, ""]
    lines += _how_to_read(result.not_run) + ["## Findings", ""]

    if not result.findings:
        lines += [
            f"No verbatim run of {result.min_run} words or more was found anywhere in the draft.",
            "",
        ]
        return "\n".join(lines)

    lines += [f"{len(result.findings)} run(s), grouped most-damning-first.", ""]
    if result.limit is not None:
        lines += [
            f"This report was capped at `--limit {result.limit}` finding(s), taken from",
            "the longest-first list *before* grouping into the buckets below --",
            "a bucket may look emptier here than an uncapped scan would show, or",
            "be absent entirely, because its findings were cut before grouping.",
            "",
        ]

    return "\n".join(lines + _bucketed_lines(result.findings))


def _bucketed_lines(findings: list[dict]) -> list[str]:
    buckets = {key: [] for key in BUCKET_ORDER}
    for f in findings:
        buckets[_bucket(f)].append(f)

    lines = []
    for key in BUCKET_ORDER:
        bucket_findings = buckets[key]
        if not bucket_findings:
            continue
        lines += [f"### {_bucket_title(key)}", ""]
        for f in bucket_findings:
            flags = finding_flags(f)
            flag_text = f" -- **{', '.join(flags)}**" if flags else ""
            lines += [
                f"#### {words_note(f)} -- `{f['citekey']}` "
                f"{page_range(f)} ({tier_note(f)}){flag_text}",
                "",
            ]
            position = draft_position(f)
            if position:
                lines += [f"At draft {position}.", ""]
            lines += _passage_lines(f)
            lines += [
                f"In context: {f['context']}...",
                "",
            ]
    return lines


def _passage_lines(finding: dict) -> list[str]:
    """One blockquote where the two sides are the same words, two marked-up ones where they are not:
    the draft's words alone look like an uncaught lift.
    """
    if finding["source_text"] is None:
        return [f"> {finding['fragment']}", ""]
    draft, source = annotate(finding["fragment"], one_line(finding["source_text"]))
    return [
        "Draft:",
        "",
        f"> {draft}",
        "",
        "Source:",
        "",
        f"> {source}",
        "",
    ]
