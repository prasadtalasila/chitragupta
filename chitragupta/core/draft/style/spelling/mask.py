"""What Vale is handed for a spelling run: everything that is not prose blanked to spaces, so each
finding's line and column are the draft's own.

Vale places a finding at the word's first occurrence in the line, even one inside a region it
skips, so nothing skipped may reach it.
"""

import re

from chitragupta.core.draft.style import latex as style_latex, quotes as style_quotes
from chitragupta.core.markup.citekeys import blank_code

_ARGUMENT = r"\{(?:[^{}]|\{(?:[^{}]|\{[^{}]*\})*\})*\}"
_BLOCK = r"(?:(?!\n[ \t]*\n).)"
_MATHS = "equation|align|alignat|flalign|gather|multline|eqnarray|displaymath|math"
_LATEX = (
    re.compile(rf"(?s)\\begin\{{({_MATHS})(\*?)\}}.*?\\end\{{\1\2\}}"),
    re.compile(rf"(?s)(?<!\\)\\\[{_BLOCK}*?\\\]"),
    re.compile(rf"(?s)(?<!\\)\\\({_BLOCK}*?\\\)"),
    re.compile(
        r"\\(?:label|ref|eqref|pageref|nameref|autoref|[cC]ref|url|href|texttt|includegraphics"
        r"|input|include|bibliography|bibliographystyle|usepackage|documentclass)\*?"
        rf"(?:\s*\[[^\]]*\])*\s*{_ARGUMENT}"
    ),
    re.compile(
        rf"\\begin\{{(?:tabular\*?|tabularx|longtable|array)\}}(?:\[[^\]]*\])?(?:{_ARGUMENT})+"
    ),
    re.compile(r"(?<=\})\[[htbpH!]+\]"),
    re.compile(r"\\(?:verb|lstinline)\*?([^A-Za-z*\s\[{])[^\n]*?\1"),
)
_DISPLAY = re.compile(rf"(?s)(?<!\\)\$\${_BLOCK}*?\$\$")
_MARKDOWN = (
    # Pandoc's inline maths: no space inside either `$`, and no digit after the closing one.
    re.compile(rf"(?s)(?<![\\$])\$(?=[^\s$]){_BLOCK}*?(?<=[^\s\\$])\$(?![\d$])"),
    re.compile(r"(?<=\])\([^()\s]*(?:\([^()\s]*\))?[^()\s]*(?:\s+\"[^\"\n]*\")?\)"),
    re.compile(r"(?:https?://|www\.)[^\s<>)\]]+"),
    re.compile(r"[\w.+-]*@[\w{][\w:.#$%&+?<>~/}-]*"),
)
# Vale reads words glued by a tie or a dash as one, and does not check braced words.
_JOINED = re.compile(r"(?<=[^\W\d_])(?:-{2,}|\u2014)(?=[^\W\d_])")
_LATEX_MARKS = re.compile(r"(?<!\\)[~{}]")
# Vale reads words glued by a tie or a dash as one, and does not check braced words.
_JOINED = re.compile(r"(?<=[^\W\d_])(?:-{2,}|\u2014)(?=[^\W\d_])")
_LATEX_MARKS = re.compile(r"(?<!\\)[~{}]")
_CODE_INDENT = re.compile(r"(?m)^(?: {4}| {0,3}\t)(?=[ \t]*\S)")


def _blanked(match: re.Match) -> str:
    return re.sub(r"[^\n]", " ", match.group(0))


def _apply(patterns: tuple[re.Pattern, ...], text: str) -> str:
    for pattern in patterns:
        text = pattern.sub(_blanked, text)
    return text


def mask(text: str, latex: bool) -> str:
    """Same length and line breaks as `text`."""
    shown = blank_code(text, latex=latex, prose_only=True)
    chars = list(shown)
    for start, end in style_quotes.spans(shown, latex=latex):
        chars[start:end] = [c if c == "\n" else " " for c in chars[start:end]]
    shown = _apply((_DISPLAY,), "".join(chars))
    # Arguments go first: `for_vale` blanks command names, which these patterns look for.
    if latex:
        shown = _apply((_LATEX_MARKS,), style_latex.for_vale(_apply(_LATEX, shown)))
    else:
        shown = _apply(_MARKDOWN, shown)
    shown = _apply((_JOINED,), shown)
    # Vale reads an indented line as a code block and would not check it.
    return _CODE_INDENT.sub(lambda found: "." + found.group(0)[1:], shown)
