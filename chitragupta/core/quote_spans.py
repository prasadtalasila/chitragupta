"""Where a draft quotes a source inline: its double-quoted spans, shared so the verbatim scan and
the prose check agree.

A quotation of one character or none is a span: a minimum length would let a closing mark open a
span to the next quotation, hiding the words between.
"""

import re

# Double quotes only: single quotes double as apostrophes. A double quote straight after a digit is
# an inch mark, and a span may not cross a blank line, or a stray quote would hide reuse up to the
# next quotation. Mixed straight and curly delimiters are tolerated.
_BODY = r'(?:(?!\n[ \t]*\n)[^"”])'
DOUBLE_QUOTED = re.compile(rf'(?<![0-9])["“]{_BODY}*["”]')


# LaTeX writes an umlaut as `\"u`. Taken in pairs from the left, so the mark after a line break,
# `\\"`, still opens a quotation.
_LATEX_ESCAPED = re.compile(r'\\[\\"]')


def double_quoted(text: str, *, latex: bool) -> list[tuple[int, int]]:
    """Quote marks included."""
    if latex:
        text = _LATEX_ESCAPED.sub("__", text)
    return [(m.start(), m.end()) for m in DOUBLE_QUOTED.finditer(text)]
