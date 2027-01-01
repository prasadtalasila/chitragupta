"""Vale's spelling rule over a draft's text, less the words the project knows."""

import json
from pathlib import Path

# The one patch point for this module's launches.
from subprocess import run as _run

from chitragupta.core import config, install, programs
from chitragupta.core.draft.style.spelling import words
from chitragupta.core.draft.style.spelling.mask import mask
from chitragupta.core.draft.style import exceptions as style_exceptions
from chitragupta.core.markup.citekeys import is_latex
from chitragupta.core.refusals import ToolMissing

SPELLING_RULE = words.RULE


class SpellingUnavailable(ToolMissing, RuntimeError):
    """Reported to the caller as a warning, never raised past the CLI."""


def _vale(masked: str, latex: bool) -> list[dict]:
    vale = programs.resolve_program("vale")
    if vale is None:
        raise SpellingUnavailable(
            "vale is not on PATH, so spelling was not checked. Install it with "
            f"{install.remedy('os-deps')}."
        )
    result = _run(
        [
            vale,
            f"--config={config.SPELLING_CONFIG_PATH}",
            "--no-global",
            "--output=JSON",
            "--no-exit",
            f"--ext={'.tex' if latex else '.md'}",
        ],
        input=masked,
        capture_output=True,
        text=True,
        encoding="utf-8",
        check=False,
        cwd=config.PROJECT_ROOT,
    )
    try:
        if result.returncode != 0 and not result.stdout.strip():
            raise ValueError(result.stderr.strip() or f"it exited {result.returncode}")
        payload = json.loads(result.stdout or "{}")
    except ValueError as exc:
        raise SpellingUnavailable(f"vale failed, so spelling was not checked: {exc}") from exc
    return [finding for found in payload.values() for finding in found]


def _as_written(finding: dict, lines: list[str]) -> dict | None:
    """None where the span does not read the word, since an underline there would be a lie. The
    match is the draft's own text, as Vale rewrites a curly apostrophe.
    """
    number, (start, end) = finding["Line"], finding["Span"]
    match = lines[number - 1][start - 1 : end] if number <= len(lines) else ""
    if words.fold(match) != words.fold(finding["Match"]):
        return None
    return {
        "Check": SPELLING_RULE,
        "Match": match,
        "Line": number,
        "Span": [start, end],
        "Message": f"'{match}' may be misspelt.",
        "Severity": "warning",
    }


def findings(text: str, draft: Path | None) -> list[dict]:
    """Shaped like Vale's own, for `style.occurrences.group`."""
    latex = draft is not None and is_latex(draft)
    found = _vale(mask(text, latex), latex)
    if not found:
        return []
    known = words.known_words(draft)
    lines = text.split("\n")
    kept = (_as_written(each, lines) for each in style_exceptions.drop_exempt(found, text))
    return [each for each in kept if each and not words.is_known(each["Match"], known)]
