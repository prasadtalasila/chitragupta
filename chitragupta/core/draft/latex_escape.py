"""Escaping plain text for a LaTeX argument."""

import re

_SPECIALS = {
    "\\": r"\textbackslash{}",
    "~": r"\textasciitilde{}",
    "^": r"\textasciicircum{}",
    **{char: "\\" + char for char in "#%&_${}"},
}
_SPECIAL_RE = re.compile("[" + re.escape("".join(_SPECIALS)) + "]")


def escape_latex(text: str) -> str:
    return _SPECIAL_RE.sub(lambda m: _SPECIALS[m.group()], text)
