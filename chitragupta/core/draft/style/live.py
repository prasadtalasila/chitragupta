"""The typing checks of a draft's unsaved text. It writes nothing: no report, journal entry or
snapshot.
"""

from collections.abc import Callable
from pathlib import Path
from typing import NotRequired, TypedDict

from chitragupta.core.checks_table import CHECKS
from chitragupta.core.draft.style import _dismissed, _preference_store
from chitragupta.core.draft.style.occurrences import Fix, group
from chitragupta.core.draft.style.spelling import check as spelling
from chitragupta.core.refusals import UsageRefused


class LiveFinding(TypedDict):
    # `draft style`'s occurrence id for the same text, so a dismissal holds for both.
    id: str
    check: str
    rule: str
    severity: str
    message: str
    match: str
    # No line: a card only. A line and no column: the whole line. Columns as `Occurrence`'s.
    line: NotRequired[int]
    column: NotRequired[int]
    end_line: NotRequired[int]
    end_column: NotRequired[int]
    fix: NotRequired[Fix]


class LivePayload(TypedDict):
    draft: str
    findings: list[LiveFinding]
    warnings: list[str]


def _spelling(text: str, draft: Path) -> list[dict]:
    return spelling.findings(text, draft)


# One per typing check of the table.
ADAPTERS: dict[str, Callable[[str, Path], list[dict]]] = {"spelling": _spelling}


def _placed(check: str, text: str, draft: Path, found: list[dict]) -> list[LiveFinding]:
    """Dismissals and preferences apply as `draft style` applies them."""
    grouped = _dismissed.apply(group(found, text), _dismissed.read(draft))
    shown, _silenced = _preference_store.silence(grouped)
    live = []
    for finding in shown:
        for place in finding["occurrences"]:
            if "dismissed" in place:
                continue
            one = LiveFinding(
                id=place["id"],
                check=check,
                rule=finding["rule"],
                severity=finding["severity"],
                message=finding["message"],
                match=finding["match"],
            )
            if place["line"]:
                one["line"] = one["end_line"] = place["line"]
            if "column" in place:
                one["column"], one["end_column"] = place["column"], place["end_column"]
            if "fix" in place:
                one["fix"] = place["fix"]
            live.append(one)
    return live


def build_style_live(draft: str, text: str) -> LivePayload:
    path = Path(draft)
    text = text.replace("\r\n", "\n")
    findings: list[LiveFinding] = []
    warnings = []
    try:
        for name, check in CHECKS.items():
            if check.timing != "typing":
                continue
            try:
                found = ADAPTERS[name](text, path)
            except spelling.SpellingUnavailable as exc:
                warnings.append(str(exc))
                continue
            findings += _placed(name, text, path, found)
    except UnicodeDecodeError:
        raise
    except ValueError as exc:
        raise UsageRefused(str(exc)) from exc
    findings.sort(key=lambda f: (f.get("line", 0), f.get("column", 0)))
    return LivePayload(draft=draft, findings=findings, warnings=warnings)
