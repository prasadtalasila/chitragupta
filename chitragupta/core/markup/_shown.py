"""A draft with what a reader of its headings must not see blanked, every offset kept: the reading
under `structure.py`. The citation gate's scan says what Markdown hides, and is only asked.
"""

import re
from functools import lru_cache

from chitragupta.core.markup import _markdown_inert, citekeys, code_regions

# Pandoc's metadata block opens the document or follows a blank line, which tells it from a
# heading's underline, and its next line is not blank, which tells it from a horizontal rule.
METADATA_BLOCK_RE = re.compile(
    r"(?:\A|\n[ \t]*\n)---[ \t]*\n(?=\S)(.*?)^(?:---|\.\.\.)[ \t]*$", re.M | re.S
)
_INERT_ENVS = ("verbatim", "lstlisting", "minted", "Verbatim", "comment")
_BEGIN = rf"\\begin\{{(?:{'|'.join(_INERT_ENVS)})\*?\}}"
_ENDS = {name: re.compile(rf"\\end\{{{name}\*?\}}") for name in _INERT_ENVS}
# The begin goes first, or the gate's pattern would take its backslash as an escape.
_TEX_INERT_RE = re.compile(rf"{_BEGIN}|{citekeys._LATEX_INERT_RE.pattern}")
_BEGIN_RE = re.compile(_BEGIN)


def _blanked(text: str, spans: "list[tuple[int, int]]") -> str:
    chars = list(text)
    for start, end in spans:
        chars[start:end] = [char if char == "\n" else " " for char in text[start:end]]
    return "".join(chars)


def tex_shown(text: str) -> str:
    """LaTeX with its comments and its verbatim and comment environments blanked, whichever opens
    first winning, as in TeX: a commented `\\begin{verbatim}` hides nothing. Offsets are kept.
    """
    spans, at, endless = [], 0, set()
    while token := _TEX_INERT_RE.search(text, at):
        at = token.end()
        if _BEGIN_RE.match(token.group()):
            name = token.group()[len("\\begin{") : -1].rstrip("*")
            end = None if name in endless else _ENDS[name].search(text, at)
            if end is None:
                endless.add(name)
                continue
            at = end.end()
        elif token.group("esc"):
            continue
        spans.append((token.start(), at))
    return _blanked(text, spans)


@lru_cache(maxsize=32)
def markdown_views(text: str) -> tuple[str, str]:
    """`text` with its code blanked, and with everything pandoc reads as no text of its own: code,
    comments, raw blocks and metadata.
    """
    plain = code_regions.blank_latex_verbatim(text)
    found = _markdown_inert._scan(plain)
    code = _blanked(plain, [(start, end) for start, end, is_code in found.spans if is_code])
    hidden = [(start, end) for start, end, _ in (*found.spans, *found.raw_tex)]
    hidden += [match.span() for match in METADATA_BLOCK_RE.finditer(code)]
    shown = _blanked(plain, hidden)
    for name in ("Verbatim", "comment"):
        if f"\\begin{{{name}" in shown:
            whole = rf"\\begin\{{{name}\*?\}}.*?{_ENDS[name].pattern}"
            shown = _blanked(shown, [m.span() for m in re.finditer(whole, shown, re.DOTALL)])
    return code, shown
