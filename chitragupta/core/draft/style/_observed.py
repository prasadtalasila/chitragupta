"""What the drafting skill wrote in `style.md`, as data. `## Observed` is free Markdown, so an entry
of another shape is given as written and never refused.
"""

import re
from typing import TypedDict

from chitragupta.core.markup.structure import COMMENT
from chitragupta.core.citekey_safety import citekey_problem

_MARK = r"(?:[-*+]|\d{1,3}[.)])\s+"
_BULLET = re.compile(rf"^{_MARK}")
_START = re.compile(rf"\s*(?:{_MARK}|pattern:)", re.IGNORECASE)
_SEEN = re.compile(rf"(?:{_MARK})?seen-in:(.*)$", re.IGNORECASE)
_PATTERN = re.compile(r"^pattern:\s*", re.IGNORECASE)


class ObservedPattern(TypedDict):
    """`seen_in` is empty for an entry that names no papers in the documented form."""

    pattern: str
    seen_in: list[str]


class StyleConflict(TypedDict):
    """`what` is a measured feature or an observed pattern. The standard wins."""

    what: str
    standard: str
    found_by: str


def _entries(text: str) -> list[list[str]]:
    """A bullet nested deeper than its entry's first line belongs to that entry."""
    entries: list[list[str]] = []
    after_blank, depth = True, 0
    for line in COMMENT.sub("", text).splitlines():
        if not line.strip():
            after_blank = True
            continue
        indent = len(line) - len(line.lstrip())
        starts = _START.match(line) and indent <= depth or after_blank and not indent
        if not entries or (starts and not _SEEN.match(line.strip())):
            entries.append([])
            depth = indent
        entries[-1].append(line)
        after_blank = False
    return entries


def _papers(value: str) -> list[str]:
    """Empty unless every word between the commas can be a citekey."""
    keys = [key for key in (part.strip().strip("`") for part in value.split(",")) if key]
    return [] if any(citekey_problem(key) or len(key.split()) > 1 for key in keys) else keys


def _observed(lines: list[str]) -> ObservedPattern:
    first, *rest = [line.strip() for line in lines]
    words = [_PATTERN.sub("", _BULLET.sub("", first)), *rest]
    seen = _SEEN.match(words[-1]) if words[0] and rest else None
    # A second `seen-in:` or bullet leaves it open which words the papers belong to.
    mixed = "seen-in:" in " ".join(words[:-1]).lower() or any(map(_BULLET.match, rest[:-1]))
    papers = _papers(seen.group(1)) if seen and not mixed else []
    if papers:
        return ObservedPattern(pattern=" ".join(words[:-1]), seen_in=papers)
    shown = words if words[0] else [line.rstrip() for line in lines]
    return ObservedPattern(pattern="\n".join(shown), seen_in=[])


def observed_patterns(text: str) -> list[ObservedPattern]:
    return [_observed(lines) for lines in _entries(text)]


def conflicts_of(found: list[dict[str, str]]) -> list[StyleConflict]:
    return [
        StyleConflict(
            what=conflict.get("feature") or conflict.get("pattern", ""),
            standard=conflict.get("standard", ""),
            found_by=conflict.get("found-by", ""),
        )
        for conflict in found
    ]
