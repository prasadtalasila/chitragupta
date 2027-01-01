"""What a prose-conformance report looks like. Every header line names what was checked and on whose
authority, because a report that omits findings nobody enabled looks like a clean draft.
"""

from pathlib import Path

from chitragupta.core.progname import prog_for
from chitragupta.core.draft.style._rules import DIALECT_RULES


def _dialect_lines(payload: dict) -> list[str]:
    language, source = payload["language"], payload["language_source"]
    if language and language in DIALECT_RULES:
        return [f"  dialect: {language} (from {source})"]
    if language:
        return [
            f"  dialect: {language} (from {source}) -- no rules for that tag "
            "in this style, so nothing was checked"
        ]
    lines = [
        "  dialect: not checked -- no `language:` in scope.md and no "
        "[style].language in config.toml (WRITING-STANDARDS.md section 8)"
    ]
    proposal = payload.get("proposed_language")
    if proposal:
        measured = sorted(proposal["findings_by_language"].items())
        counts = ", ".join(f"{tag}: {n}" for tag, n in measured)
        lines.append(f"  it reads as {proposal['language']} ({counts}). To record that:")
        lines.append(
            f"    {prog_for('draft')} dossier set-language "
            f"{proposal['language']} {payload['draft']}"
        )
    return lines


def _places(occurrences: list[dict]) -> str:
    return "   ".join(f"line {o['line']}  {o['id']}" for o in occurrences)


def _heading(finding: dict, times: str, dismissed: str) -> str:
    tag = " [profile]" if finding.get("source") == "profile" else ""
    return (
        f"  {finding['line']:>5}  {finding['severity']:<10} {finding['message']}"
        f"{times} {finding['id']}{dismissed}{tag}"
    )


def _live(findings: list[dict]) -> list[str]:
    lines = []
    for finding in findings:
        live = [o for o in finding["occurrences"] if "dismissed" not in o]
        times = "" if finding["count"] == 1 else f" (x{finding['count']})"
        dismissed = f" ({finding['dismissed']} dismissed)" if finding["dismissed"] else ""
        lines += [_heading(finding, times, dismissed), f"           {_places(live)}"]
    return lines


def _dismissal(when: dict) -> str:
    return f"dismissed {when['date']}" + (f": {when['reason']}" if when["reason"] else "")


def _dismissed(findings: list[dict], lapsed: list[dict]) -> list[str]:
    lines = []
    for finding in findings:
        lines.append(_heading(finding, "", ""))
        lines += [
            f"           line {o['line']}  {o['id']}  {_dismissal(o['dismissed'])}"
            for o in finding["occurrences"]
            if "dismissed" in o
        ]
    return lines + [
        f"  {row['id']}  {row['rule']} '{row['match']}': no longer in the draft ({_dismissal(row)})"
        for row in lapsed
    ]


def not_shown(silenced: int) -> str:
    """Said wherever findings are counted, so a clean report is never taken for a clean draft."""
    if not silenced:
        return ""
    return f"{silenced} finding{'' if silenced == 1 else 's'} not shown: your preferences"


def report(draft: Path, payload: dict, view: str = "live") -> list[str]:
    """Includes what was *not* checked. The `dismissed` view lists only what a person dismissed."""
    lines = [f"{draft}"] + _dialect_lines(payload)
    if payload.get("vale_error"):
        # An unexplained short report reads as a clean draft, so say why findings are missing.
        lines.append(
            "  prose rules and spelling: not checked -- vale is not installed. The "
            "glossary and table findings below still ran."
        )
    if payload.get("spelling_error"):
        lines.append("  spelling: not checked -- vale failed.")
    lines += [f"  profile: {warning}" for warning in payload.get("profile_warnings", [])]
    if view == "dismissed":
        findings = [f for f in payload["findings"] if f["dismissed"]]
        lapsed = payload.get("lapsed", [])
        total = sum(f["dismissed"] for f in findings) + len(lapsed)
        return (
            lines
            + _dismissed(findings, lapsed)
            + [f"  {total} dismissed. `draft style restore <draft> <id>` brings one back."]
        )
    findings = [f for f in payload["findings"] if f["count"]]
    hidden = not_shown(payload.get("silenced", 0))
    last = [f"  {hidden}."] if hidden else []
    if not findings:
        return [*lines, "  no findings.", *last]
    closing = f"  {len(findings)} finding(s). A review aid, not a gate: nothing here blocks"
    return [*lines, *_live(findings), f"{closing} the draft.", *last]
