"""What more than one report prints the same way. A report's other sections stay in its own module:
they differ in their order, their headings and their blank lines.
"""

import re
from collections import Counter
from collections.abc import Iterable, Sequence


def summary(labels: Iterable[str], order: Sequence[str]) -> list[str]:
    """How many findings carry each label, in `order`; a label none carries is left out."""
    counts = Counter(labels)
    return [
        "## Summary",
        "",
        *(f"- {counts[label]} {label}" for label in order if counts[label]),
        "",
    ]


def inert(text: str, limit: "int | None" = None) -> str:
    r"""One inert line: the report's pdf goes through pandoc's `raw_tex` reader, which passes a bare
    `\word` to LaTeX.
    """
    text = " ".join(text.split())[:limit]
    if not text:
        return ""
    fence = "`" * (max((len(run) for run in re.findall("`+", text)), default=0) + 1)
    pad = " " if text.startswith("`") or text.endswith("`") else ""
    return f"{fence}{pad}{text}{pad}{fence}"
