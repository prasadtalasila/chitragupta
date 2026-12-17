r"""Labels and the page marker a chapter file gets right after its
`\chapter`, so the outline's ids resolve in the built book and the PDF can
be cut by chapter."""

import re

START = "cg-start-"
END = "cg-end-"

_CHAPTER = re.compile(r"\\chapter\*?(?:\[[^\]\n]*\])?\{")


def _closing(text: str, opened: int) -> int | None:
    depth = 0
    for position in range(opened, len(text)):
        char = text[position]
        if char == "{" and text[position - 1] != "\\":
            depth += 1
        elif char == "}" and text[position - 1] != "\\":
            depth -= 1
            if depth == 0:
                return position
    return None


def place_labels(
    text: str, unit: str, labels: list[str], *, wrapped: bool = False
) -> tuple[str, str | None]:
    r"""`text` with `\label{...}` for each label not already defined, and the
    unit's start marker, after the first `\chapter`; or `text` unchanged and
    why it was left alone. `wrapped` is for a fragment pandoc wrote, which
    wraps a long title across lines; an author's own `\chapter` is placed
    only when it is on one line."""
    found = _CHAPTER.search(text)
    if found is None:
        return text, r"it has no \chapter"
    opened = found.end() - 1
    line_end = text.find("\n", found.end())
    within = text if wrapped or line_end < 0 else text[:line_end]
    closed = _closing(within, opened)
    if closed is None:
        return text, r"its \chapter spans lines" if not wrapped else r"its \chapter never closes"
    missing = [name for name in labels if f"\\label{{{name}}}" not in text]
    inserted = "".join(f"\\label{{{name}}}" for name in missing) + f"\\zlabel{{{START}{unit}}}"
    return text[: closed + 1] + inserted + text[closed + 1 :], None
