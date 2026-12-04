"""Prose conformance for a draft, checked against docs/WRITING-STANDARDS.md.

`python -m chitragupta.draft style <draft>` reports the rules §9 marks
decidable; Vale does the matching against assets/vale/, and this module
picks which rules apply and builds the report. Python-side checks (such
as `style_acronym_drift`) cover what Vale cannot read.

Advisory, exiting 0 whatever it finds, never a gate: it measures against
a typed `language:` line that can be wrong (docs/ARCHITECTURE.md "Layer
4"), and DEVELOPER-AGENTS.md bars a gate beside citation_gate.py. Tier 1
with an optional `vale` binary, reported missing rather than assumed.

Learned on a 178,000-word book: dialect rules are exclusive and picked
by `--filter` (a second config section makes Vale drop
`BasedOnStyles`); findings collapse per (rule, match) with a count; and
an unrecorded dialect gets no dialect rules, and is told so.
"""

import json

# The one patch point for this module's launches (#854), so a test fakes
# only this module's subprocess.
from subprocess import run as _run
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

from chitragupta.core.draft import (
    citation_gate,
    style_exceptions,
    style_latex,
    style_profile,
    style_profile_check,
    style_quotes,
    style_vendored,
)
from chitragupta.core import config
from chitragupta.core import install, programs, results
from chitragupta.core.draft.style_language import resolve_language, rule_filter
from chitragupta.core.draft.style_rules import PYTHON_CHECKS, with_repair
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.refusals import ToolMissing, UsageRefused

_DIALECTS = ("en-GB", "en-US")


class MissingBinary(ToolMissing, RuntimeError):
    """Vale is not on PATH. Reported to the caller as a warning, as
    render_output does, never raised past the CLI."""


def _vale_argv(
    vale: str, draft: Path | None, language: str | None, vale_config: Path | None = None
) -> list[str]:
    # `draft` None is prose on stdin as Markdown.
    return [
        vale,
        f"--config={vale_config or config.VALE_CONFIG_PATH}",
        "--output=JSON",
        "--no-exit",  # findings are not this command's exit code; see the docstring
        f"--filter={rule_filter(language)}",
        # Resolved: vale runs with cwd=config.PROJECT_ROOT to find its
        # config, so a caller-relative path would fail there while the
        # Python checks passed (#495). A `.tex` draft goes on stdin,
        # blanked, with its extension so `tex = md` still applies.
        "--ext=.md"
        if draft is None
        else "--ext=.tex"
        if citation_gate.is_latex(draft)
        else str(Path(draft).resolve()),
    ]


def run_vale(draft: Path, language: str | None) -> list[dict]:
    """Vale's findings for `draft`, flattened out of its per-file JSON.
    A `.tex` draft goes on stdin blanked by `style_latex.for_vale`."""
    text = Path(draft).read_text(encoding="utf-8")
    latex = citation_gate.is_latex(draft)
    return _vale_findings(draft, language, style_latex.for_vale(text) if latex else None, text)


def run_vale_text(text: str, language: str | None) -> list[dict]:
    """Vale's findings for prose that is not a draft file, passed on
    stdin as Markdown, under the shipped `vale.ini` so a dialect measured
    from papers never depends on a house `vale_config`."""
    return _vale_findings(None, language, text, text, config.SHIPPED_VALE_CONFIG_PATH)


def _vale_findings(
    draft: Path | None,
    language: str | None,
    stdin: str | None,
    text: str,
    vale_config: Path | None = None,
) -> list[dict]:
    vale = programs.resolve_program("vale")
    if vale is None:
        raise MissingBinary(
            "vale is not on PATH, so no prose check ran. Install it with "
            f"{install.remedy('os-deps')}, or see "
            "assets/vale/README.md for the pinned version. The draft is "
            "unaffected -- this check is advisory."
        )
    result = _run(
        _vale_argv(vale, draft, language, vale_config),
        input=stdin,
        capture_output=True,
        text=True,
        # Not the locale's codec, which could refuse non-ASCII text.
        encoding="utf-8",
        check=False,
        cwd=config.PROJECT_ROOT,
    )
    # `--no-exit` reserves a nonzero exit for vale failing to run, whose
    # empty stdout would otherwise parse as a clean "{}" (#495).
    if result.returncode != 0 and not result.stdout.strip():
        raise MissingBinary(
            f"vale exited {result.returncode} without checking the draft "
            f"({result.stderr.strip() or 'no stderr output'}). The draft is "
            "unaffected -- this check is advisory."
        )
    # A parse failure is a broken vendored config, raised rather than
    # turned into a reassuringly empty list.
    try:
        payload = json.loads(result.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise MissingBinary(
            f"vale produced output this command could not read ({exc}). "
            f"Check {vale_config or config.VALE_CONFIG_PATH}.\n{result.stderr}"
        ) from exc
    flattened = [finding for findings in payload.values() for finding in findings]
    kept = style_quotes.drop_quoted(style_exceptions.drop_exempt(flattened, text), text)
    return style_vendored.reconcile(kept)


def collapse(findings: list[dict]) -> list[dict]:
    """One entry per (rule, matched text), carrying the first line it
    appears on and how many times it appears (a chapter never expanding
    "AI" gave 45 identical findings; the count keeps "throughout" visible).
    """
    collapsed: dict[tuple[str, str], dict] = {}
    for finding in sorted(findings, key=lambda f: (f.get("Line", 0), f.get("Check", ""))):
        key = (finding.get("Check", ""), finding.get("Match", ""))
        if key in collapsed:
            collapsed[key]["count"] += 1
            continue
        collapsed[key] = {
            "rule": key[0],
            "match": key[1],
            "line": finding.get("Line", 0),
            "message": finding.get("Message", ""),
            "severity": finding.get("Severity", ""),
            "count": 1,
        }
    return sorted(collapsed.values(), key=lambda f: (-f["count"], f["line"]))


def _dialect_total(findings: list[dict]) -> int:
    return sum(1 for f in findings if f.get("Check", "").startswith("chitragupta.Dialect"))


def dialect_counts(text: str) -> dict[str, int]:
    """Dialect findings in `text` under each dialect's rules."""
    return {tag: _dialect_total(run_vale_text(text, tag)) for tag in _DIALECTS}


def dialect_of(counts: dict[str, int]) -> tuple[str, dict[str, int]] | None:
    """The dialect with fewer findings and the counts; None on a tie."""
    best, worst = sorted(counts, key=lambda tag: counts[tag])
    if counts[best] == counts[worst]:
        return None
    return best, counts


def propose_language(draft: Path) -> tuple[str, dict[str, int]] | None:
    """Which dialect `draft` reads as, measured by checking it both ways.

    Only a suggestion when nobody declared one: it prints a command and
    writes nothing (docs/HOUSE-STYLE.md). None when too close to call.
    """
    # Dialect findings only: the rest fire identically either way and
    # would bury the signal.
    return dialect_of({tag: _dialect_total(run_vale(draft, tag)) for tag in _DIALECTS})


class StyleFinding(TypedDict):
    rule: str
    match: str
    line: int
    message: str
    severity: str
    count: int
    # `style_acronym_drift` stamps none.
    repair: NotRequired[Literal["edit", "review"]]
    source: NotRequired[Literal["profile"]]


class LanguageProposal(TypedDict):
    language: str
    findings_by_language: dict[str, int]


class StyleReport(TypedDict):
    draft: str
    language: str | None
    language_source: Literal["--language", "scope.md", "config.toml", "nothing"]
    findings: list[StyleFinding]
    proposed_language: LanguageProposal | None
    vale_error: str | None
    profile_warnings: list[str]


def check(draft: Path, override: str | None = None, propose: bool = True) -> StyleReport:
    """Everything one draft's report is built from, as data.

    `propose=False` skips `propose_language`'s two extra Vale runs, for a
    caller such as the agenda's `_read_style` (#495)."""
    # Python-side findings first, so they survive a missing Vale, which is
    # reported as `vale_error` rather than raised.
    language, source = resolve_language(draft, override)
    findings = [found for rule in PYTHON_CHECKS for found in rule(draft)]
    vale_error, proposal, profile_warnings = None, None, []
    try:
        findings = with_repair(collapse(run_vale(draft, language)), source) + findings
    except MissingBinary as exc:
        vale_error = str(exc)
    else:
        try:
            profiled, profile_warnings = style_profile_check.profile_findings(draft)
        except style_profile.ProfileValeMissing as exc:
            profile_warnings = [str(exc)]
        else:
            findings += profiled
    # Not attempted without Vale: the proposal is measured by running it.
    proposed = (
        propose_language(draft) if propose and language is None and vale_error is None else None
    )
    if proposed:
        proposal = {"language": proposed[0], "findings_by_language": proposed[1]}
    return {
        "draft": str(draft),
        "language": language,
        "language_source": source,
        "findings": findings,
        "proposed_language": proposal,
        "vale_error": vale_error,
        "profile_warnings": profile_warnings,
    }


class StylePayload(Envelope, results.Noted):
    notice: str
    drafts: list[StyleReport]
    warnings: list[str]


INVOCATION = Invocation(
    "draft style",
    Positional("drafts", kind="path"),
    Option("language", "--language"),
)


@results.command(INVOCATION)
def build_style(drafts: list[str], language: str | None = None) -> StylePayload:
    """Any finding, with or without Vale, is a result. Raises `UsageRefused`
    for a `ValueError`, including a broken `style_exceptions.toml` (#1187):
    loading it as empty would silently re-raise every declared term."""
    payloads, warnings = [], []
    for name in drafts:
        draft = Path(name)
        try:
            payloads.append(check(draft, language))
        except OSError as exc:
            warnings.append(f"{draft}: {exc}")
        except ValueError as exc:
            raise UsageRefused(str(exc)) from exc
    # Warned once, not per draft; every draft is still checked.
    warnings += sorted({payload["vale_error"] for payload in payloads} - {None})
    return StylePayload(notice="Review aid, not a gate.", drafts=payloads, warnings=warnings)
