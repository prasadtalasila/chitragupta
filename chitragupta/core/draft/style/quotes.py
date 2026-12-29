"""Quotations are exempt from the prose rules; `vale.ini` can exempt only Markdown's block ones.

Done on Vale's findings, not as a `TokenIgnores` pattern, which applies to every rule and loses real
findings. `chitragupta.Acronyms` is never dropped. A quotation never crosses a blank line, so an
unclosed mark cannot silence the next paragraph.
"""

import re

from chitragupta.core.markup import quote_spans

# The verbatim scan does not read these. An apostrophe inside ("it's") does not close it, and a
# blank line does. Neither pattern scans past a second opener, or a run of unclosed ones would cost
# quadratic time.
LATEX_QUOTED = re.compile(r"``(?:[^'`\n]|`(?!`)|'(?!')|\n(?![ \t]*\n))+''")
_LATEX_BLOCK = re.compile(
    r"(?s)\\begin\{(quote|quotation|displayquote)\}(?:(?!\\begin\{\1\}).)*?\\end\{\1\}"
)

# To the next blank line, as `vale.ini`'s `BlockIgnores` reads it: a wrapped line needs no `>`.
_MARKDOWN_BLOCK = re.compile(r"(?m)^[ \t]*>.*(?:\n(?![ \t]*$).+)*")


def spans(text: str, *, latex: bool) -> list[tuple[int, int]]:
    """Every quotation, inline or block, marks included, for the Python-side checks. `text` must be
    code-blanked: a quote mark or a `>` in a code sample is not a quotation.
    """
    patterns = [LATEX_QUOTED, _LATEX_BLOCK]
    if not latex:
        patterns.append(_MARKDOWN_BLOCK)
    found = [match.span() for pattern in patterns for match in pattern.finditer(text)]
    return found + quote_spans.double_quoted(text, latex=latex)


def inside(offset: int, quotes: list[tuple[int, int]]) -> bool:
    return any(start <= offset < end for start, end in quotes)


def drop_quoted(findings: list[dict], text: str, *, latex: bool) -> list[dict]:
    """Only those lying wholly inside a quotation. Vale's `Span` columns are 1-based and
    inclusive.
    """
    starts = [0]
    for line in text.split("\n"):
        starts.append(starts[-1] + len(line) + 1)
    quotes = quote_spans.double_quoted(text, latex=latex)
    # Narrowed by one each side, so a finding must start after both backticks.
    quotes += [(m.start() + 1, m.end() - 1) for m in LATEX_QUOTED.finditer(text)]
    quotes += [m.span() for m in _LATEX_BLOCK.finditer(text)]
    return [f for f in findings if not _quoted(f, starts, quotes)]


def _quoted(finding: dict, starts: list[int], quotes: list[tuple[int, int]]) -> bool:
    number, span = finding.get("Line", 0), finding.get("Span")
    if finding.get("Check") == "chitragupta.Acronyms" or not span:
        return False
    if not 1 <= number < len(starts):
        return False
    start = starts[number - 1] + span[0] - 1
    end = starts[number - 1] + span[1]
    return any(open_at < start and end < close_at for open_at, close_at in quotes)
