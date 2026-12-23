"""Which ends of a path statement carry a head. Options are read as TikZ applies them: left to
right, later arrow specs replacing earlier ones, a style name standing for its body. Fails short
rather than wrong: `/.append style`, `/.style n args` and unknown tip names are not read.
"""

import functools
import re

from chitragupta.core import config
from chitragupta.core._tex_comments import strip_comments
from chitragupta.core.review.figure_layout._scan import NESTING, braced

# Closed, so a style called `Flow-Edge` is not read as a tip at each end.
_TIP_NAMES = (
    "Classical TikZ Rightarrow",
    "Straight Barb",
    "triangle 45",
    "Rectangle",
    "Triangle",
    "Stealth",
    "stealth",
    "Circle",
    "Square",
    "Latex",
    "latex",
    "Hooks",
    "Kite",
    "Bar",
    "To",
    "to",
)
_NAMES = "|".join(re.escape(name) for name in _TIP_NAMES)
_SIDE = rf"(?:[<>|X]+|(?:{_NAMES})X?)?"
_SPEC_RE = re.compile(rf"(?P<start>{_SIDE})-(?P<end>{_SIDE})")

# A name may hold spaces and hyphens and is not the tail of a longer word.
_STYLE_RE = re.compile(r"(?<![\w-])([A-Za-z][\w -]*?)\s*/\.style\s*=\s*(?=\{)")

_CLOSERS = {"{": "}", "[": "]"}

Heads = tuple[bool, bool]


def style_definitions(text: str) -> dict[str, str]:
    """The caller has stripped comments. A later definition wins."""
    styles = {}
    for match in _STYLE_RE.finditer(text):
        styles[_name(match.group(1))], _ = braced(text, match.end())
    return styles


@functools.cache
def house_styles() -> dict[str, str]:
    block = config.shipped("assets", "tikz", "cg-figstyle.tex")
    return style_definitions(strip_comments(block.read_text(encoding="utf-8")))


def tips(options: str, styles: dict[str, str]) -> Heads:
    return _walk(options, styles, (False, False), frozenset())


def _walk(options: str, styles: dict[str, str], heads: Heads, seen: frozenset[str]) -> Heads:
    for token in _split(options):
        key, value = _key(token)
        if key in styles and key not in seen:
            heads = _walk(styles[key], styles, heads, seen | {key})
        elif key == "arrows" and value is not None:
            heads = _spec(_unwrap(value)) or heads
        elif value is None:
            heads = _spec(token) or heads
    return heads


def _spec(token: str) -> Heads | None:
    """`None` if `token` is not an arrow spec."""
    match = _SPEC_RE.fullmatch(_blank(token.strip()))
    if match is None:
        return None
    return bool(match.group("start")), bool(match.group("end"))


def _split(options: str) -> list[str]:
    """At top-level commas, blank tokens dropped."""
    tokens, depth, start = [], 0, 0
    for i, char in enumerate(options):
        depth += NESTING.get(char, 0)
        if char == "," and not depth:
            tokens.append(options[start:i])
            start = i + 1
    tokens.append(options[start:])
    return [token for token in tokens if token.strip()]


def _key(token: str) -> tuple[str, str | None]:
    """Split at the first top-level `=`; the value is `None` where there is none."""
    depth = 0
    for i, char in enumerate(token):
        depth += NESTING.get(char, 0)
        if char == "=" and not depth:
            return _name(token[:i]), token[i + 1 :]
    return _name(token), None


def _blank(token: str) -> str:
    out, depth, opener = [], 0, ""
    for char in token:
        if depth:
            depth += (char == opener) - (char == _CLOSERS[opener])
            continue
        if char in _CLOSERS:
            depth, opener = 1, char
            out.append("X")
        else:
            out.append(char)
    return "".join(out)


def _unwrap(value: str) -> str:
    value = value.strip()
    if value.startswith("{"):
        inner, end = braced(value, 0)
        if end == len(value):
            return inner
    return value


def _name(text: str) -> str:
    return " ".join(text.split())
