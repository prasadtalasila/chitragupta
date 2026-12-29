"""The citekeys a draft cites, and where, read from its text alone: the reader the citation gate
decides with.

Everything pandoc does not read as prose, and LaTeX's inert regions, are blanked before scanning
(see _blank_code).
"""

# Known over-reporting: a brace group adjacent to a citation reads as a multicite group, and a
# macro definition offers `#1`. Both fail a sound draft rather than pass a fabricated key.

import re
from collections.abc import Iterator
from pathlib import Path
from typing import NamedTuple

from chitragupta.core import _code_regions
from chitragupta.core.markup import _latex_cites, _markdown_inert, _markdown_readings, _pandoc_cites

# Code is blanked, not deleted: offsets give line numbers. The regex scans LaTeX's inert regions
# left to right, so whichever opens first wins, as in TeX:
# - `\verb` first, or the escape pair eats the `\v`; its delimiter is any non-letter, non-space
# character.
# - `\url`/`\href` arguments and the verbatim arguments of `\lstinline`, `\mintinline`, `\path` and
# `\nolinkurl` are returned unchanged: `%` is literal there, and blanking to end of line would
# *hide* a following citation. Unchanged, not blanked: a `\cite` inside one is over-reported.
# - The escape pair tracks backslash parity, so `\%` is literal but `\\%` starts a comment; a
# one-character lookbehind lets a commented-out citekey through.
_OPTIONS = r"(?:\[[^\]\n]*\])?"
# In braces, one level nested, or between two of one delimiter; possessive, so one parse. Never a
# backslash, which would end the region inside `\%` and hide what follows, nor `(`: TikZ's `\path`
# takes `(a) -- (b)` and `[draw]`, and is not verbatim.
_VERBATIM = r"(?:\{(?:[^{}\n]|\{[^{}\n]*\})*+\}|(?P<%s>[^A-Za-z\s\[{(\\])[^\n]*?(?P=%s))"
_LATEX_INERT_RE = re.compile(
    r"\\verb\*?([^A-Za-z\s])[^\n]*?\1"
    r"|(?P<esc>\\(?:url|href|nolinkurl)\{[^}\n]*\}"  # a URL argument: `%` is ordinary there
    rf"|\\lstinline(?![A-Za-z]){_OPTIONS}{_VERBATIM % ('d', 'd')}"
    rf"|\\path(?![A-Za-z]){_VERBATIM % ('p', 'p')}"
    rf"|\\mintinline{_OPTIONS}\{{[^{{}}\n]*\}}{_VERBATIM % ('m', 'm')}"
    r"|\\[\s\S])"  # an escaped character: not a comment start
    r"|%[^\n]*"
)


def _blank_code(text: str, *, latex: bool = False, prose_only: bool = False) -> str:
    """Every offset is preserved.
    `prose_only=True` also blanks what pandoc does not read as prose, which citation extraction
    needs; other callers read image paths or markers there. `latex=True` applies LaTeX's inert
    regions and none of Markdown's: a backtick is an open quote in LaTeX, and the inline-code rule
    would blank citations between two quoted phrases, passing a fabricated key.
    """

    def _blank_match(m: re.Match) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))

    def _blank_unless_escaped(m: re.Match) -> str:
        return m.group(0) if m.group("esc") else _blank_match(m)

    text = _code_regions.blank_latex_verbatim(text)
    if latex:
        return _LATEX_INERT_RE.sub(_blank_unless_escaped, text)
    return _markdown_inert.blank(text, code_only=not prose_only)


def markdown_prose(text: str) -> tuple[str, set[str]]:
    """Also returns the example-list labels the document defines."""
    return _markdown_readings.prose(text)


def is_latex(path: "str | Path") -> bool:
    """The one place the suffix rule lives; `tests/core/draft/test_citation_gate_pandoc.py` fails a
    caller that derives it.
    """
    return Path(path).suffix.lower() == ".tex"


def extract_citekeys_for(path: "str | Path", text: str) -> list[tuple[int, str]]:
    return extract_citekeys(text, latex=is_latex(path))


def extract_citekeys_from_line(line: str, *, latex: bool = False) -> list[str]:
    """For a fragment. Leading spaces and tabs are dropped first, or an indented continuation would
    read as code. A caller that splits a document into lines loses multi-line fences and wrapped
    citations; prefer extract_citekeys() when the whole document is available.
    """
    flush = "\n".join(part.lstrip(" \t") for part in line.split("\n"))
    return [key for _, key in extract_citekeys(flush, latex=latex)]


class CitationPlace(NamedTuple):
    line: int
    start: int
    end: int
    citekey: str


def extract_citekeys(text: str, *, latex: bool = False) -> list[tuple[int, str]]:
    """(1-based line number, key). Scans the whole document, so a citation wrapped across lines is
    still caught. Pass `latex=True` for `.tex` input.
    """
    return [(place.line, place.citekey) for place in citation_places(text, latex=latex)]


# What LaTeX drops around a key; any other space, a no-break space included, is part of the key.
_TEX_SPACE = " \t\r\n"


def _latex_places(text: str) -> Iterator[tuple[int, int, int, str]]:
    """(reported offset, start, end, key) for each key in each LaTeX cite command."""
    last = None
    for command, group in _latex_cites.key_groups(text):
        # The first group reports the command's own line; later groups take their own offset.
        reported = group.start(1) - 1 if command == last else command
        last = command
        cursor = group.start(1)
        keys = group.group(1)
        for part in keys.split(","):
            key = part.strip(_TEX_SPACE)
            # An empty group cites the empty key: LaTeX looks it up, and no ledger row has it.
            if key or not keys.strip(_TEX_SPACE):
                start = cursor + len(part) - len(part.lstrip(_TEX_SPACE))
                yield reported, start, start + len(key), key
            cursor += len(part) + 1


def citation_places(text: str, *, latex: bool = False) -> list[CitationPlace]:
    """In `extract_citekeys`' order. `text[start:end]` is the key as written: `@key` or `-@key`
    in Markdown, the bare key inside a LaTeX command. Blanking keeps offsets.
    """
    source = text
    if latex:
        text = _blank_code(text, latex=True, prose_only=True)
        readings = [(source, text, set())]
    else:
        text, labels = markdown_prose(text)
        readings = _markdown_readings.readings(source, text, labels)

    matches = _merged([list(_latex_places(blanked)) for _, blanked, _ in readings], key=1)
    matches.extend(
        (start, start, end, key)
        for start, end, key in _merged(
            [_pandoc_cites.citations(b, marks, latex=latex, source=s) for s, b, marks in readings]
        )
    )
    matches.sort(key=lambda m: m[:2])

    # One forward sweep, not a count from 0 per match.
    places: list[CitationPlace] = []
    line_no = 1
    pos = 0
    for reported, start, end, key in matches:
        line_no += text.count("\n", pos, reported)
        pos = reported
        places.append(CitationPlace(line_no, start, end, key))
    return places


def _merged(found: list[list[tuple]], key: int = 0) -> list[tuple]:
    """Every reading's matches, one per (offset, key), in order. `key` is the offset's index."""
    seen: set = set()
    merged = []
    for match in sorted(m for reading in found for m in reading):
        if (match[key], match[-1]) not in seen:
            seen.add((match[key], match[-1]))
            merged.append(match)
    return merged


def markdown_citations(source: str, blanked: str, labels: set[str]) -> list[tuple[int, int, str]]:
    """(start, end, key) of each pandoc citation in Markdown `source`, in order, given
    `markdown_prose(source)`, over every reading.
    """
    return _merged(
        [
            _pandoc_cites.citations(b, marks, source=s)
            for s, b, marks in _markdown_readings.readings(source, blanked, labels)
        ]
    )
