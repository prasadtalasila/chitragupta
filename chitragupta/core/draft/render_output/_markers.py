"""Which table, figure and equation markers are live. One shown inside code is an example: it is
left as written and takes no number, as the citation gate and the style checks read it.
"""

import re
from collections.abc import Callable

from chitragupta.core.draft import citation_gate


def live(pattern: "re.Pattern[str]", text: str, latex: "bool | None") -> "list[re.Match[str]]":
    """`latex=None` keeps every match, for a caller that blanked the code itself: blanking twice
    is not the same as blanking once.
    """
    found = list(pattern.finditer(text))
    if latex is None:
        return found
    blanked = citation_gate._blank_code(text, latex=latex)
    return [m for m in found if blanked.startswith("<!--", m.start() + m.group().index("<!--"))]


def sub_live(
    pattern: "re.Pattern[str]",
    replace: "Callable[[re.Match[str]], str]",
    text: str,
    latex: "bool | None",
) -> str:
    alive = {m.start() for m in live(pattern, text, latex)}
    return pattern.sub(lambda m: replace(m) if m.start() in alive else m.group(), text)
