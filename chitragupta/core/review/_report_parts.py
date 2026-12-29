"""What more than one report prints the same way. A report's other sections stay in its own module:
they differ in their order, their headings and their blank lines.
"""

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
