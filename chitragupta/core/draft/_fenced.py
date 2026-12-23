"""Quoted material in a prompt."""

import re

_BACKTICKS = re.compile("`+")


def fenced(text: str) -> str:
    """The fence is longer than any run inside, so no text can end its own quotation."""
    longest = max(map(len, _BACKTICKS.findall(text)), default=0)
    fence = "`" * max(3, longest + 1)
    return f"{fence}\n{text}\n{fence}"
