"""Prose conformance for a draft, checked against docs/WRITING-STANDARDS.md by Vale and the
Python-side checks.

Advisory, exiting 0 whatever it finds, never a gate beside citation_gate.py. Dialect rules are
exclusive and picked by `--filter`: a second config section makes Vale drop `BasedOnStyles`. An
unrecorded dialect gets no dialect rules, and is told so.
"""

import json

# The one patch point for this module's launches.
from subprocess import run as _run
from pathlib import Path
from typing import Literal, NotRequired, TypedDict

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.style.spelling import check as spelling
from chitragupta.core.draft.style import (
    _dismissed,
    _preference_store,
    _profile_check,
    _vendored,
    exceptions as style_exceptions,
    latex as style_latex,
    profile as style_profile,
    quotes as style_quotes,
)
from chitragupta.core import config
from chitragupta.core import install, programs, results
from chitragupta.core.config_path import require_files
from chitragupta.core.draft.style.language import resolve_language, rule_filter, rules_left_out
from chitragupta.core.draft.style.occurrences import Occurrence, group
from chitragupta.core.draft.style._rules import PYTHON_CHECKS, with_repair
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import ToolMissing, UsageRefused

_DIALECTS = ("en-GB", "en-US")


class MissingBinary(ToolMissing, RuntimeError):
    """Reported to the caller as a warning, never raised past the CLI."""


def _vale_argv(
    vale: str, draft: Path | None, language: str | None, vale_config: Path | None = None
) -> list[str]:
    # `draft` None is prose on stdin as Markdown.
    return [
        vale,
        f"--config={vale_config or config.VALE_CONFIG_PATH}",
        "--output=JSON",
        "--no-exit",  # findings are not this command's exit code
        f"--filter={rule_filter(language)}",
        # Resolved: vale runs with cwd=config.PROJECT_ROOT to find its config, so a caller-relative
        # path would fail there. A `.tex` draft goes on stdin, blanked, with its extension so `tex
        # = md` still applies.
        "--ext=.md"
        if draft is None
        else "--ext=.tex"
        if citation_gate.is_latex(draft)
        else str(Path(draft).resolve()),
    ]


def run_vale(draft: Path, language: str | None) -> list[dict]:
    """A `.tex` draft goes on stdin blanked by `style_latex.for_vale`."""
    text = Path(draft).read_text(encoding="utf-8")
    latex = citation_gate.is_latex(draft)
    return _vale_findings(draft, language, style_latex.for_vale(text) if latex else None, text)


def run_vale_text(text: str, language: str | None) -> list[dict]:
    """Under the shipped `vale.ini`, so a dialect measured from papers never depends on a house
    `vale_config`.
    """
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
            "vale is not on PATH, so no prose or spelling check ran. Install it with "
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
    # `--no-exit` reserves a nonzero exit for vale failing to run, whose empty stdout would
    # otherwise parse as a clean "{}".
    if result.returncode != 0 and not result.stdout.strip():
        raise MissingBinary(
            f"vale exited {result.returncode} without checking the draft "
            f"({result.stderr.strip() or 'no stderr output'}). The draft is "
            "unaffected -- this check is advisory."
        )
    # A parse failure is a broken vendored config, raised rather than turned into a reassuringly
    # empty list.
    try:
        payload = json.loads(result.stdout or "{}")
    except json.JSONDecodeError as exc:
        raise MissingBinary(
            f"vale produced output this command could not read ({exc}). "
            f"Check {vale_config or config.VALE_CONFIG_PATH}.\n{result.stderr}"
        ) from exc
    flattened = [finding for findings in payload.values() for finding in findings]
    latex = draft is not None and citation_gate.is_latex(draft)
    kept = style_quotes.drop_quoted(
        style_exceptions.drop_exempt(flattened, text), text, latex=latex
    )
    return _vendored.reconcile(kept)


def _dialect_total(findings: list[dict]) -> int:
    return sum(1 for f in findings if f.get("Check", "").startswith("chitragupta.Dialect"))


def dialect_counts(text: str) -> dict[str, int]:
    return {tag: _dialect_total(run_vale_text(text, tag)) for tag in _DIALECTS}


def dialect_of(counts: dict[str, int]) -> tuple[str, dict[str, int]] | None:
    """None on a tie."""
    best, worst = sorted(counts, key=lambda tag: counts[tag])
    if counts[best] == counts[worst]:
        return None
    return best, counts


def propose_language(draft: Path) -> tuple[str, dict[str, int]] | None:
    """Only a suggestion: it writes nothing. None when too close to call."""
    # Dialect findings only: the rest fire identically either way and would bury the signal.
    return dialect_of({tag: _dialect_total(run_vale(draft, tag)) for tag in _DIALECTS})


class StyleFinding(TypedDict):
    rule: str
    match: str
    line: int
    message: str
    severity: str
    # Occurrences not dismissed; `dismissed` counts the rest.
    count: int
    dismissed: int
    id: str
    occurrences: list[Occurrence]
    # `_acronym_drift` stamps none.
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
    # Set where Vale ran for the prose rules and failed for spelling.
    spelling_error: str | None
    profile_warnings: list[str]
    # Dismissals whose sentence changed, so the occurrence id no longer occurs.
    lapsed: list[_dismissed.DismissedRow]
    # Live occurrences the preferences left out of `findings`.
    silenced: int


def _spelled(text: str, draft: Path) -> tuple[list[dict], str | None]:
    try:
        return spelling.findings(text, draft), None
    except spelling.SpellingUnavailable as exc:
        return [], str(exc)


def _not_run(language: str | None, spelling_error: str | None) -> list[str]:
    return rules_left_out(language) + ([spelling.SPELLING_RULE] if spelling_error else [])


def check(draft: Path, override: str | None = None, propose: bool = True) -> StyleReport:
    """`propose=False` skips `propose_language`'s two extra Vale runs."""
    # Python-side findings first, so they survive a missing Vale, which is reported as `vale_error`
    # rather than raised.
    language, source = resolve_language(draft, override)
    text = Path(draft).read_text(encoding="utf-8")
    findings = group([found for rule in PYTHON_CHECKS for found in rule(draft)], text)
    vale_error, proposal, profile_warnings, spelling_error = None, None, [], None
    try:
        findings = with_repair(group(run_vale(draft, language), text), source) + findings
    except MissingBinary as exc:
        vale_error = str(exc)
    else:
        try:
            profiled, profile_warnings = _profile_check.profile_findings(draft)
        except style_profile.ProfileValeMissing as exc:
            profile_warnings = [str(exc)]
        else:
            findings += group(profiled, text)
        misspelt, spelling_error = _spelled(text, draft)
        # A name or a term is not a mistake, and only its author knows which: never unattended.
        findings += [{**found, "repair": "review"} for found in group(misspelt, text)]
    # Not attempted without Vale: the proposal is measured by running it.
    proposed = (
        propose_language(draft) if propose and language is None and vale_error is None else None
    )
    if proposed:
        proposal = {"language": proposed[0], "findings_by_language": proposed[1]}
    rows = _dismissed.read(draft)
    shown, silenced = _preference_store.silence(_dismissed.apply(findings, rows))
    return {
        "draft": str(draft),
        "language": language,
        "language_source": source,
        "findings": shown,
        "proposed_language": proposal,
        "vale_error": vale_error,
        "spelling_error": spelling_error,
        "profile_warnings": profile_warnings,
        # Without Vale every Vale dismissal would read as lapsed.
        "lapsed": []
        if vale_error
        else _dismissed.lapsed(findings, rows, _not_run(language, spelling_error)),
        "silenced": silenced,
    }


class StylePayload(Envelope, results.Noted):
    notice: str
    view: Literal["live", "dismissed"]
    drafts: list[StyleReport]
    warnings: list[str]


INVOCATION = Invocation(
    "draft style",
    Positional("drafts", kind="path"),
    Option("language", "--language"),
    Flag("dismissed", "--dismissed"),
)


@results.command(INVOCATION)
def build_style(
    drafts: list[str], language: str | None = None, dismissed: bool = False
) -> StylePayload:
    """Any finding, with or without Vale, is a result. A broken `style_exceptions.toml` or
    `preferences.json` raises `UsageRefused`: loading it as empty would silently report again what
    a person set aside. A path that names no file is refused before any draft is checked.
    """
    require_files("style", drafts)
    payloads, warnings = [], []
    for name in drafts:
        draft = Path(name)
        try:
            payloads.append(check(draft, language))
        except OSError as exc:
            warnings.append(f"{draft}: {exc}")
        except UnicodeDecodeError:
            raise
        except ValueError as exc:
            raise UsageRefused(str(exc)) from exc
    for error in ("vale_error", "spelling_error"):
        warnings += sorted({payload[error] for payload in payloads} - {None})
    return StylePayload(
        notice="Review aid, not a gate.",
        view="dismissed" if dismissed else "live",
        drafts=payloads,
        warnings=warnings,
    )
