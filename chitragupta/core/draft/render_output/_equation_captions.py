"""An opt-in equation number (`<!-- equation: id -->` directly above the `<!-- math -->` marker),
and the `equationref` that reads it. Unmarked blocks are untouched.

Runs after `_math.substitute`, as the last pass in `_substitution.py`, so it sees `$$...$$` on every
format but `md`. On `md` the number is written as `**Equation N:**`.
"""

import itertools
import re
from typing import NamedTuple

from chitragupta.core.draft.render_output._markers import live, sub_live
from chitragupta.core.draft.render_output._tables import line_of

# A deliberate third copy of `_tables._LATEX_BOUND` (see that module).
_LATEX_BOUND = {"tex", "latex", "pdf"}

# The shape before `_math.substitute`, and the `md` path's. `block` captures marker-plus-fence
# whole so the `md` substitution reuses it byte-for-byte.
_EQUATION_ASCII_RE = re.compile(
    r"^(?P<indent>[ \t>]*)<!--[ \t]*equation:[ \t]*(?P<id>\S+)[ \t]*-->[ \t]*\n"
    r"(?P<block>(?P=indent)<!--[ \t]*math[ \t]*-->[ \t]*\n"
    r"(?P=indent)```[ \t]*\n.*?^(?P=indent)```[ \t]*)$",
    re.M | re.S,
)

# After `_math.substitute`: `latex` is the bare content for an `equation` environment; `block` is
# the whole `$$...$$` for other formats.
_EQUATION_DOLLAR_RE = re.compile(
    r"^(?P<indent>[ \t>]*)<!--[ \t]*equation:[ \t]*(?P<id>\S+)[ \t]*-->[ \t]*\n"
    r"(?P<block>(?P=indent)\$\$\n(?P<latex>.*?)\n(?P=indent)\$\$)[ \t]*$",
    re.M | re.S,
)

# A marker with no valid block after it, matched separately so it is reported as itself.
_MARKER_RE = re.compile(r"^[ \t>]*<!--[ \t]*equation:[ \t]*(?P<id>\S+)[ \t]*-->[ \t]*$", re.M)

_REF_RE = re.compile(r"<!--[ \t]*equationref:[ \t]*(?P<id>\S+?)[ \t]*-->")


class Equation(NamedTuple):
    id: str
    number: int
    line: int


def equations(text: str, latex: "bool | None" = None) -> "list[Equation]":
    """In document order. Matches the shape before substitution, shared by `style_equations.py` and
    the `md` path. `latex` is `_markers.live`'s: `None` filters nothing.
    """
    return [
        Equation(m.group("id"), number, line_of(text, m.start()))
        for number, m in enumerate(live(_EQUATION_ASCII_RE, text, latex), start=1)
    ]


def references(text: str) -> "list[tuple[str, int]]":
    """(id, 1-based line)."""
    return [(m.group("id"), line_of(text, m.start())) for m in _REF_RE.finditer(text)]


def _substitute_ascii(text: str, latex: bool) -> str:
    # Numbered by position, not a dict keyed on id, so two equations sharing an id do not both
    # render the last-written number.
    counter = itertools.count(1)

    def _replace(match: "re.Match[str]") -> str:
        indent = match.group("indent")
        number = next(counter)
        return f"{indent}**Equation {number}:**\n{match.group('block')}"

    return sub_live(_EQUATION_ASCII_RE, _replace, text, latex)


def _substitute_dollar(text: str, output_format: str, latex: bool) -> str:
    # Numbered by position as above. A shared id still makes a duplicate label, which `warnings`
    # reports.
    counter = itertools.count(1)

    def _replace(match: "re.Match[str]") -> str:
        indent = match.group("indent")
        number = next(counter)
        if output_format in _LATEX_BOUND:
            return (
                f"{indent}\\begin{{equation}}\n{match.group('latex')}\n"
                f"{indent}\\label{{eq:{match.group('id')}}}\n{indent}\\end{{equation}}"
            )
        return f"{indent}**Equation {number}:**\n{match.group('block')}"

    return sub_live(_EQUATION_DOLLAR_RE, _replace, text, latex)


def _reference_for(number: "int | None", eq_id: str, raw: str, output_format: str) -> str:
    """`raw` if the id is undeclared."""
    if number is None:
        return raw
    if output_format in _LATEX_BOUND:
        return f"`Equation~\\ref{{eq:{eq_id}}}`{{=latex}}"
    return f"Equation {number}"


def substitute(text: str, output_format: str, latex: bool = False) -> str:
    """Must run after mathematics substitution."""
    is_md = output_format == "md"
    pattern = _EQUATION_ASCII_RE if is_md else _EQUATION_DOLLAR_RE
    numbers = {m.group("id"): n for n, m in enumerate(live(pattern, text, latex), start=1)}
    if is_md:
        text = _substitute_ascii(text, latex)
    else:
        text = _substitute_dollar(text, output_format, latex)

    def _reference(match: "re.Match[str]") -> str:
        eq_id = match.group("id")
        return _reference_for(numbers.get(eq_id), eq_id, match.group(0), output_format)

    return sub_live(_REF_RE, _reference, text, latex)


def warnings(text: str, latex: bool = False) -> "list[str]":
    """None of these stops a render."""
    ids = [equation.id for equation in equations(text, latex)]
    declared_starts = {m.start() for m in _EQUATION_ASCII_RE.finditer(text)}
    found = [
        f"`{marker.group('id')}` names no `<!-- math -->` block directly below it, "
        "so nothing numbers it"
        for marker in live(_MARKER_RE, text, latex)
        if marker.start() not in declared_starts
    ]
    found += [
        f"`{eq_id}` is declared by more than one equation"
        for eq_id in sorted(set(ids))
        if ids.count(eq_id) > 1
    ]
    found += [
        f"`{ref}` is referred to but no equation declares it"
        for ref in sorted({m.group("id") for m in live(_REF_RE, text, latex)} - set(ids))
    ]
    return found
