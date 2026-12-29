"""The terms no prose rule should report, from `content/style/style_exceptions.toml`.

Absent means no terms, but a malformed file raises ValueError: silently loading as empty would turn
suppressed findings back into unattended edits.
"""

import re
import tomllib
from pathlib import Path

from chitragupta.core.draft import _moved
from chitragupta.core import acronyms
from chitragupta.core import config


def exceptions_path() -> Path:
    return _moved.place(config.STYLE_EXCEPTIONS_PATH, config.OLD_STYLE_EXCEPTIONS_PATH)


def file_terms() -> tuple[str, ...]:
    """In file order; `()` when it is absent."""
    path = exceptions_path()
    if not path.exists():
        return ()
    try:
        with open(path, "rb") as f:
            data = tomllib.load(f)
    except tomllib.TOMLDecodeError as exc:
        raise ValueError(f"{path}: malformed TOML -- {exc}") from None
    except OSError as exc:
        raise ValueError(f"{path}: cannot read style exceptions -- {exc}") from None

    unknown = sorted(set(data) - {"terms"})
    if unknown:
        raise ValueError(f"{path}: unknown key(s) {unknown} -- expected only ['terms']")
    values = data.get("terms", [])
    if not isinstance(values, list) or not all(isinstance(v, str) and v.strip() for v in values):
        raise ValueError(f"{path}: 'terms' must be a list of non-empty strings")
    return tuple(v.strip() for v in values)


def terms() -> tuple[str, ...]:
    """File terms plus every acronym expansion, de-duplicated case-insensitively, longest first."""
    seen: dict[str, str] = {}
    for term in (*file_terms(), *acronyms.load_vocabulary().values()):
        seen.setdefault(term.lower(), term)
    return tuple(sorted(seen.values(), key=len, reverse=True))


def drop_exempt(findings: list[dict], text: str) -> list[dict]:
    """`findings` minus those lying wholly inside a declared term. Vale's `exceptions` are per-token
    and cannot see a multi-word name. `chitragupta.Acronyms` is never dropped: it asks whether an
    acronym was expanded, not about spelling. Vale's `Span` columns are 1-based, inclusive and in
    characters.
    """
    lines = text.split("\n")  # vale counts lines by "\n" only
    pattern = "|".join(re.escape(t) for t in terms())
    regex = re.compile(rf"(?<!\w)(?:{pattern})(?!\w)", re.IGNORECASE) if pattern else None
    kept = []
    for finding in findings:
        if (
            finding.get("Check") != "chitragupta.Acronyms"
            and regex
            and _inside(finding, lines, regex)
        ):
            continue
        kept.append(finding)
    return kept


def _inside(finding: dict, lines: list[str], regex: re.Pattern) -> bool:
    number = finding.get("Line", 0)
    if not 1 <= number <= len(lines):
        return False
    start, end = finding["Span"]
    return any(m.start() < start and end <= m.end() for m in regex.finditer(lines[number - 1]))
