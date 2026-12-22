"""What a `--section` or `--blocks` selection is, where `--after`,
`--before` or `--end` puts it, and the line edits that carry it.

Lines are `str.splitlines(keepends=True)`, the split `_sections.sections`
numbers by, so a heading's line number indexes these lines and joining
them gives back the text byte for byte.
"""

import re
from collections.abc import Callable
from dataclasses import dataclass

from chitragupta.core.draft.carry import CarryRefused
from chitragupta.core.draft.dossier._sections import Section, sections
from chitragupta.core.refusals import UsageRefused

_FENCE = re.compile(r"^\s*(?:```|~~~)")
_DOLLARS = re.compile(r"^\s*\$\$\s*$")
_TABLE_CAPTION = re.compile(r"^[ \t]*:[ \t]*\S")
_RANGE = re.compile(r"^\s*(\d+)\s*-\s*(\d+)\s*$")
_LINE = re.compile(r"([^\n]*?)(\r?\n|$)")


@dataclass(frozen=True)
class Span:
    start: int
    end: int


@dataclass(frozen=True)
class Selected:
    span: Span
    chunk: list[str]
    snapped: bool


def lines_of(text: str) -> list[str]:
    return text.splitlines(keepends=True)


def lf(text: str) -> str:
    """`text` as the renderer reads a file, every line ending `\n`: its
    patterns anchor at `$`, which a `\r` before the `\n` defeats."""
    return text.replace("\r\n", "\n").replace("\r", "\n")


def offsets(text: str, span: Span) -> tuple[int, int]:
    """Where `span` begins and ends in `lf(text)`."""
    lines = lines_of(text)
    start = len(lf("".join(lines[: span.start - 1])))
    return start, start + len(lf("".join(lines[span.start - 1 : span.end])))


def by_line(change: Callable[[str], str]) -> Callable[[str], str]:
    """`change` applied to each line without its ending, the ending kept."""

    def changed(text: str) -> str:
        return _LINE.sub(lambda m: change(m.group(1)) + m.group(2), text)

    return changed


def newline(text: str, fallback: str = "\n") -> str:
    """The ending of `text`'s first line, which every line a carry adds to
    that file takes; `fallback` when no line ends."""
    first = lines_of(text)[:1]
    if not first or not first[0].endswith(("\n", "\r")):
        return fallback
    return "\r\n" if first[0].endswith("\r\n") else "\n"


def relined(text: str, ending: str) -> str:
    """`text` with every line ending `ending`."""
    return "".join(line.rstrip("\r\n") + ending for line in lines_of(text))


def _blank(line: str) -> bool:
    return not line.strip()


def _joined_captions(lines: list[str], found: list[Span]) -> list[Span]:
    """A table's `: caption` paragraph is one block with the table above it."""
    joined: list[Span] = []
    for span in found:
        caption = _TABLE_CAPTION.match(lines[span.start - 1])
        if joined and caption and lines[joined[-1].end - 1].lstrip().startswith("|"):
            joined[-1] = Span(joined[-1].start, span.end)
        else:
            joined.append(span)
    return joined


def blocks(lines: list[str]) -> list[Span]:
    """Blank-line-separated blocks; a blank line inside a code fence or a
    `$$` display does not end one."""
    found: list[Span] = []
    start: int | None = None
    fenced = dollars = False
    for number, line in enumerate(lines, 1):
        if _blank(line) and not (fenced or dollars):
            if start is not None:
                found.append(Span(start, number - 1))
            start = None
            continue
        if start is None:
            start = number
        if _FENCE.match(line):
            fenced = not fenced
        elif not fenced and _DOLLARS.match(line):
            dollars = not dollars
    if start is not None:
        found.append(Span(start, len(lines)))
    return _joined_captions(lines, found)


def _heading(outline: list[Section], heading: str, name: str) -> Section:
    wanted = heading.strip().lstrip("#").strip()
    matches = [section for section in outline if section.title == wanted]
    if not matches:
        raise CarryRefused(f"{name} has no heading {heading!r}. Name it as the draft writes it.")
    if len(matches) > 1:
        raise CarryRefused(
            f"{name} has {len(matches)} headings {heading!r}; select by line instead "
            "with --blocks A-B."
        )
    return matches[0]


def section_span(text: str, heading: str, name: str) -> Span:
    """The heading's line to the line before the next heading of the same or
    a higher level, so its subsections come with it."""
    outline = sections(text)
    found = _heading(outline, heading, name)
    later = [s for s in outline if s.start > found.start and s.level <= found.level]
    return Span(found.start, later[0].start - 1 if later else len(lines_of(text)))


def _bounds(spec: str, count: int) -> tuple[int, int]:
    match = _RANGE.match(spec)
    if match is None:
        raise UsageRefused(f"--blocks takes a line range A-B, not {spec!r}.")
    first, last = int(match.group(1)), int(match.group(2))
    if not 1 <= first <= last <= count:
        raise UsageRefused(f"--blocks {spec} is not a range inside lines 1-{count}.")
    return first, last


def blocks_span(lines: list[str], spec: str) -> Span:
    """Lines `A-B`, widened to the edges of every block they touch."""
    first, last = _bounds(spec, len(lines))
    touched = [span for span in blocks(lines) if span.start <= last and span.end >= first]
    if not touched:
        raise CarryRefused(f"Lines {first}-{last} hold only blank lines; nothing to carry.")
    return Span(touched[0].start, touched[-1].end)


def select(text: str, name: str, section: str | None, block_range: str | None) -> Selected:
    lines = lines_of(text)
    if (section is None) == (block_range is None):
        raise UsageRefused("Give exactly one of --section and --blocks.")
    if block_range is None:
        span = section_span(text, section, name)  # type: ignore[arg-type]
        snapped = False
    else:
        span = blocks_span(lines, block_range)
        snapped = (span.start, span.end) != _bounds(block_range, len(lines))
    chunk = lines[span.start - 1 : span.end]
    while _blank(chunk[-1]):
        chunk.pop()
    return Selected(span, chunk, snapped)


def insertion(text: str, name: str, after: str | None, before: str | None) -> int:
    """The 0-based line index the carried lines go in front of."""
    if after is not None and before is not None:
        raise UsageRefused("Give at most one of --after, --before and --end.")
    if after is not None:
        return section_span(text, after, name).end
    if before is not None:
        return section_span(text, before, name).start - 1
    return len(lines_of(text))


def _newline(lines: list[str]) -> str:
    return newline("".join(lines[:1]))


def inserted(lines: list[str], at: int, chunk: list[str]) -> list[str]:
    """`chunk` placed at `at`, with one blank line on each side it touches text."""
    newline = _newline(lines)
    head, tail, body = lines[:at], lines[at:], list(chunk)
    if head and not head[-1].endswith(("\n", "\r")):
        head[-1] += newline
    if not body[-1].endswith(("\n", "\r")):
        body[-1] += newline
    before = [newline] if head and not _blank(head[-1]) else []
    after = [newline] if tail and not _blank(tail[0]) else []
    return head + before + body + after + tail


def removed(lines: list[str], span: Span) -> list[str]:
    """`lines` without `span`, leaving no doubled blank line where it was."""
    kept = lines[: span.start - 1] + lines[span.end :]
    at = span.start - 1
    if at == len(kept):
        while kept and _blank(kept[-1]):
            kept.pop()
    elif at == 0:
        while kept and _blank(kept[0]):
            kept.pop(0)
    elif _blank(kept[at - 1]) and _blank(kept[at]):
        del kept[at]
    return kept
