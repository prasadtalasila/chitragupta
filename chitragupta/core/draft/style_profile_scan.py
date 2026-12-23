"""Where a draft's headings and paragraphs are, for `style_profile` (#1181)
and `style_paragraphs`.

A heading is what a repair edits unattended, so a commented `\\section`,
a `#` with no space and anything in a code fence are never one.
"""

import re
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

from chitragupta.core.draft import citation_gate, style_latex

_TEX_HEADING = re.compile(r"\\(?:sub){0,2}section\*?\s*(?:\[[^\]]*\])?\s*\{")
_TEX_COMMAND = re.compile(r"\\[A-Za-z]+\*?\s*")
_MD_HEADING = re.compile(r"#{1,6} +(.*)")
_FENCE = re.compile(r"\s{0,3}(```|~~~)")
_REFERENCES = re.compile(
    r"^(?:[\d.]+\s+)?(?:References|Further reading|Bibliography|Works cited)\b"
)


@dataclass(frozen=True)
class Block:
    kind: Literal["heading", "paragraph"]
    text: str
    line: int


def tex_title(line: str) -> str | None:
    """The title of a `\\section`-family line, braces balanced, with the
    text of any inner command kept; None for a comment or no heading."""
    stripped = line.lstrip()
    match = None if stripped.startswith("%") else _TEX_HEADING.match(stripped)
    if match is None:
        return None
    depth, start = 1, match.end()
    for position in range(start, len(stripped)):
        depth += {"{": 1, "}": -1}.get(stripped[position], 0)
        if depth == 0:
            title = _TEX_COMMAND.sub("", stripped[start:position])
            return " ".join(title.replace("{", "").replace("}", "").split())
    return None


def markdown_entries(lines: list[str]) -> list[tuple[str | None, str]]:
    entries: list[tuple[str | None, str]] = []
    fence = None
    for line in lines:
        marker = _FENCE.match(line)
        if fence is None and marker:
            fence = marker.group(1)
            entries.append((None, ""))
        elif fence is not None:
            if marker and marker.group(1) == fence:
                fence = None
            entries.append((None, ""))
        elif heading := _MD_HEADING.fullmatch(line):
            entries.append((heading.group(1).strip(), ""))
        else:
            entries.append((None, line))
    return entries


def _scan(entries: list[tuple[str | None, str]]) -> list[Block]:
    """Blocks from `(heading title, body line)` pairs, one per source line.

    The references heading ends the text, and a block quote is dropped to
    its blank line: what `vale.ini`'s `BlockIgnores` skips.
    """
    blocks: list[Block] = []
    pending: list[str] = []
    start = 0

    def flush() -> None:
        if pending and not pending[0].startswith(">"):
            blocks.append(Block("paragraph", "\n".join(pending), start))
        pending.clear()

    for number, (title, body) in enumerate(entries, 1):
        if title is not None:
            flush()
            if _REFERENCES.match(title):
                return blocks
            blocks.append(Block("heading", title, number))
        elif body.strip():
            if not pending:
                start = number
            pending.append(body.strip())
        else:
            flush()
    flush()
    return blocks


def draft_blocks(draft: Path) -> list[Block]:
    """The headings and paragraphs of a `.md` or `.tex` draft, each at its
    own line. A heading is what a repair edits unattended, so a commented
    `\\section`, a `#` with no space and anything in a code fence are
    never one."""
    text = Path(draft).read_text(encoding="utf-8")
    lines = text.splitlines()
    if not citation_gate.is_latex(draft):
        return _scan(markdown_entries(lines))
    entries: list[tuple[str | None, str]] = []
    for original, plain in zip(lines, style_latex.for_vale(text).splitlines()):
        title = tex_title(original)
        if title is not None:
            entries.append((title, ""))
        else:
            entries.append((None, "" if original.lstrip().startswith("%") else plain))
    return _scan(entries)
