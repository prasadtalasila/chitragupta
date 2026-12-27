"""What the drafting skill wrote in `style.md`, as data. `## Observed` is free Markdown, so an entry
of another shape is given as written and never refused.
"""

import re
from typing import TypedDict

from chitragupta.core.citekey_safety import citekey_problem

_COMMENT = re.compile(r"<!--.*?-->", re.DOTALL)
_BULLET = re.compile(r"^[-*]\s+")
_SEEN = re.compile(r"^(?:[-*]\s+)?seen-in:(.*)$", re.IGNORECASE)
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
    entries: list[list[str]] = []
    after_blank = True
    for line in _COMMENT.sub("", text).splitlines():
        if not line.strip():
            after_blank = True
            continue
        starts = _BULLET.match(line) or (after_blank and not line[0].isspace())
        if not entries or (starts and not _SEEN.match(line)):
            entries.append([])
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
    papers = _papers(seen.group(1)) if seen else []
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
