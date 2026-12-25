r"""Labels and the page marker each chapter file gets, so the outline's ids resolve in the built
book and the PDF can be cut by chapter.
"""

import re

from chitragupta.core.draft import citation_gate

START = "cg-start-"
END = "cg-end-"

_CHAPTER = re.compile(r"\\chapter\*?(?:\[[^\]\n]*\])?\{")

# The short title is what pandoc writes for a heading with a footnote.
_SECTION = re.compile(r"(?m)^[ \t]*\\section\*?(?:\[[^\]]*\])?\{")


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
    r"""Both go after the first chapter command; or `text` unchanged and why it was left alone.
    `wrapped` is for a fragment pandoc wrote, which wraps a long title across lines.
    """
    found = _CHAPTER.search(text)
    if found is None:
        return text, r"it has no \chapter"
    opened = found.end() - 1
    line_end = text.find("\n", found.end())
    within = text if wrapped or line_end < 0 else text[:line_end]
    closed = _closing(within, opened)
    if closed is None:
        return text, r"its \chapter spans lines" if not wrapped else r"its \chapter never closes"
    scannable = citation_gate._blank_code(text, latex=True)
    missing = [name for name in labels if f"\\label{{{name}}}" not in scannable]
    inserted = "".join(f"\\label{{{name}}}" for name in missing) + f"\\zlabel{{{START}{unit}}}"
    return text[: closed + 1] + inserted + text[closed + 1 :], None


def place_section_labels(text: str, ids: list[str]) -> tuple[str, str | None]:
    r"""One outline section id per `\section`, in order: an accepted chapter's headings are the
    outline's sections, so their places match where their LaTeX spelling may not.
    """
    scannable = citation_gate._blank_code(text, latex=True)
    found = list(_SECTION.finditer(scannable))
    if len(found) != len(ids):
        return text, f"it has {len(found)} section(s) where the outline has {len(ids)}"
    ends = [_closing(scannable, each.end() - 1) for each in found]
    if None in ends:
        return text, r"a \section never closes"
    for name, closed in reversed(list(zip(ids, ends))):
        if f"\\label{{{name}}}" not in scannable:
            text = f"{text[: closed + 1]}\\label{{{name}}}{text[closed + 1 :]}"
    return text, None
