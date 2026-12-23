"""The `python -m chitragupta.draft style` finding that compares paragraphs:
two in one section making the same point with the same citation (#1485,
WRITING-STANDARDS.md §4). The author decides, so nothing repairs it
unattended.

`OVERLAP` was measured with these steps, in this order, and means nothing
under others (plans/1485-paragraph-findings-design.md).
"""

import re
from dataclasses import dataclass
from functools import cached_property
from itertools import combinations
from pathlib import Path

from chitragupta.core import sentences
from chitragupta.core.draft import (
    citation_gate,
    dossier,
    style_edits,
    style_elements,
)
from chitragupta.core.draft.style_profile_scan import Block, draft_blocks
from chitragupta.core.overlap_index_doc import _norm
from chitragupta.core.overlap_skipgram import stem_filter

RULES = {"labored-point": "chitragupta.LaboredPoint"}

OVERLAP = 0.2
_FEWEST_WORDS = 12
_MATCH_WORDS = 6

_NOT_PROSE = re.compile(r"(?:[-*+]|\d+[.)])\s|\||:|!\[|<|\$\$|\\\[|Table:|Figure:|\[\^")
_WORD = re.compile(r"[A-Za-z]{2,}")
_HEADING_LEVEL = re.compile(r"\s*(?:(#+)|\\((?:sub)*)section)")
_ENVIRONMENT = re.compile(r"\\(begin|end)\{(?!document\})[^}]*\}")

_MESSAGE = (
    "this paragraph and a later one in its section make the same point with the same "
    "citation. Keep the fuller one and trim the other to what it adds "
    "(WRITING-STANDARDS.md §4). For the author to decide; do not edit for this unasked."
)


@dataclass(frozen=True)
class Sentence:
    text: str
    line: int
    keys: tuple[str, ...]
    # Citations removed, as every comparison here reads it.
    said: str

    @cached_property
    def stems(self) -> frozenset[str]:
        return frozenset(stem_filter(_norm(self.said))[0])


@dataclass(frozen=True)
class Pair:
    """Two paragraphs and the sentence of each that says the same."""

    earlier: tuple[Sentence, ...]
    later: tuple[Sentence, ...]
    first: Sentence
    repeat: Sentence


def _uncited(text: str) -> str:
    kept, position = [], 0
    for start, end in sorted(style_edits.citation_spans(text)):
        kept.append(text[position:start])
        position = max(position, end)
    return " ".join("".join([*kept, text[position:]]).split())


def _sentences(raw: str, line: int, *, latex: bool) -> tuple[Sentence, ...]:
    return tuple(
        Sentence(
            text=" ".join(raw[start:end].split()),
            line=line + raw.count("\n", 0, start),
            keys=tuple(citation_gate.extract_citekeys_from_line(raw[start:end], latex=latex)),
            said=_uncited(raw[start:end]),
        )
        for start, end in sentences.spans(raw)
    )


def _inside_environments(lines: list[str]) -> set[int]:
    """The 1-based lines a LaTeX environment covers: a table or a figure
    reads as prose once its commands are blanked."""
    inside, depth = set(), 0
    for number, line in enumerate(lines, 1):
        marks = [match.group(1) for match in _ENVIRONMENT.finditer(line)]
        if depth or marks:
            inside.add(number)
        depth = max(0, depth + marks.count("begin") - marks.count("end"))
    return inside


def _level(line: str) -> int:
    hashes, subs = _HEADING_LEVEL.match(line).groups()  # type: ignore[union-attr]
    return len(hashes) if hashes else 2 + len(subs) // len("sub")


def _is_prose(text: str) -> bool:
    return not _NOT_PROSE.match(text) and len(_WORD.findall(text)) >= _FEWEST_WORDS


def _sections(draft: Path) -> list[list[tuple[Sentence, ...]]]:
    """The draft's paragraphs, by section, subsections with their section."""
    text, latex = draft.read_text(encoding="utf-8"), citation_gate.is_latex(draft)
    lines = text.splitlines()
    skipped = _inside_environments(lines) if latex else set()
    found: list[list[tuple[Sentence, ...]]] = [[]]
    for block in draft_blocks(draft):
        if block.kind == "heading":
            if _level(lines[block.line - 1]) <= 2:
                found.append([])
        elif block.line not in skipped and _is_prose(block.text):
            found[-1].append(_sentences(_raw(block, lines), block.line, latex=latex))
    return found


def _raw(block: Block, lines: list[str]) -> str:
    """The block as the file has it: `draft_blocks` blanks a `.tex` citation."""
    return "\n".join(lines[block.line - 1 : block.line + block.text.count("\n")])


def _alike(one: Sentence, other: Sentence) -> float:
    if not set(one.keys) & set(other.keys):
        return 0.0
    return len(one.stems & other.stems) / max(1, len(one.stems | other.stems))


def pairs(draft: Path) -> list[Pair]:
    """Each two paragraphs of a section with a repeat, at their closest
    pair of sentences."""
    found = []
    for paragraphs in _sections(draft):
        cited = [p for p in paragraphs if any(s.keys for s in p)]
        for earlier, later in combinations(cited, 2):
            compared = [(first, repeat) for first in earlier for repeat in later]
            first, repeat = max(compared, key=lambda two: _alike(*two))
            if _alike(first, repeat) >= OVERLAP:
                found.append(Pair(earlier, later, first, repeat))
    return found


def _trim(pair: Pair) -> dict:
    others = [s for s in (*pair.earlier, *pair.later) if s is not pair.repeat]
    held = {key for sentence in others for key in sentence.keys}
    words = _norm(pair.repeat.said)
    stems, places = stem_filter(words)
    new = [words[at] for stem, at in zip(stems, places) if stem not in pair.first.stems]
    return {
        "source": "rule",
        "kind": "trim",
        "text": f"Trim the repeat at line {pair.repeat.line}.",
        "line": pair.repeat.line,
        "keep_citations": [key for key in dict.fromkeys(pair.repeat.keys) if key not in held],
        "new_words": list(dict.fromkeys(new)),
    }


def _exempt(draft: Path) -> bool:
    """A digest's body is the papers' own words."""
    try:
        return dossier.recorded_genre(dossier.dossier_dir(draft)) == "digest"
    except dossier.DossierError:
        return False


def findings(draft: Path) -> "list[dict]":
    if _exempt(draft):
        return []
    return [
        {
            **style_elements.finding(
                RULES,
                "labored-point",
                " ".join(pair.first.said.split()[:_MATCH_WORDS]),
                pair.first.line,
                _MESSAGE,
                repair="review",
            ),
            "basis": f"{pair.first.said}\n{pair.repeat.said}",
            "places": [{"line": s.line, "text": s.text} for s in (pair.first, pair.repeat)],
            "suggestions": [_trim(pair)],
        }
        for pair in pairs(draft)
    ]
