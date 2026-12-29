"""Which draft section each recorded retrieval query belongs to. Tried in order: the query's logged
`section` cell, the `outline.md` section declaring it, a heading equal to it, then the best BM25
fit, placed only when that score clearly beats the runner-up. Anything else belongs to the whole
draft.
"""

import math
import re
from collections import Counter
from dataclasses import dataclass
from typing import Literal

from chitragupta.core import config
from chitragupta.core.corpus import _tokens
from chitragupta.core.draft.dossier._outline import Outline
from chitragupta.core.markup import structure

Method = Literal["exact", "outline", "heading", "text", "none"]

RATIO = 1.2

# Report apparatus a query never belongs to, by genre; `References` for all. deep-research's list
# must match its skill's report template.
APPARATUS: dict[str, frozenset[str]] = {
    "deep-research": frozenset(
        {
            "Summary",
            "Synthesis Briefing",
            "Contradiction Map",
            "Peer Review & Reliability Scorecard",
            "References",
        }
    ),
}
_ALWAYS = frozenset({"References"})

# As far as the last brace of the line, a label's included, and nothing may follow it.
_TEX_TITLE = re.compile(r"(.+)\}\s*$")


@dataclass(frozen=True)
class Heading:
    title: str
    line: int


@dataclass(frozen=True)
class Placement:
    heading: Heading | None
    method: Method


_NUMBER = re.compile(r"^(?:chapter\s+)?(?:\d+(?:\.\d+)*|[ivx]+)[.:)]?\s+")


def fold(title: str) -> str:
    """Case, punctuation and any leading section number set aside."""
    folded = re.sub(r"[^a-z0-9.]+", " ", title.casefold()).strip()
    return re.sub(r"[^a-z0-9]+", " ", _NUMBER.sub("", folded)).strip()


def _title(each: structure.Heading, lines: list[str], text: str) -> str | None:
    """None for a heading this reads as prose: an underlined one, a LaTeX chapter or paragraph, and
    a LaTeX one with words after it.
    """
    if each.kind == "hash":
        return each.title or None
    if each.kind == "underlined" or each.command in ("chapter", "paragraph") or not each.closed:
        return None
    if each.last > each.line:
        return each.title
    line_end = each.start - (text.rfind("\n", 0, each.start) + 1)
    found = _TEX_TITLE.match(lines[each.line - 1], line_end)
    return found.group(1) if found else None


def _skips(title: str, skipped: set[str]) -> bool:
    return fold(title) in skipped or structure.is_reference_title(title)


def draft_headings(
    text: str, genre: str | None, *, latex: bool = False
) -> list[tuple[Heading, str]]:
    """Each level-two heading with its section's text, apparatus left out. A heading-shaped line
    inside a code block is not a heading.
    """
    skipped = {fold(t) for t in APPARATUS.get(genre or "", _ALWAYS) | _ALWAYS}
    lines = text.splitlines()
    headings = structure.read(text, latex=latex)
    titles = {
        each.line: title
        for each in headings
        if each.level == 2 and (title := _title(each, lines, text)) is not None
    }
    wrapped = {row for each in headings for row in range(each.line + 1, each.last + 1)}
    found: list[tuple[Heading, list[str]]] = []
    for number, line in enumerate(lines, 1):
        if number in titles:
            found.append((Heading(titles[number], number), [titles[number]]))
        elif found and number not in wrapped and not line.startswith("# "):
            found[-1][1].append(line)
    return [(h, "\n".join(body)) for h, body in found if not _skips(h.title, skipped)]


def _only(headings: list[Heading], title: str) -> Heading | None:
    matches = [h for h in headings if fold(h.title) == fold(title)]
    return matches[0] if len(matches) == 1 else None


def _scores(query: str, docs: list[Counter[str]]) -> list[float]:
    terms = set(_tokens.words(query, _tokens.INDEX))
    k1, b = config.RETRIEVAL_K1, config.RETRIEVAL_B
    lengths = [sum(doc.values()) for doc in docs]
    average = (sum(lengths) / len(docs)) or 1.0
    scores = []
    for doc, length in zip(docs, lengths):
        score = 0.0
        for term in terms & doc.keys():
            df = sum(term in other for other in docs)
            idf = math.log(1 + (len(docs) - df + 0.5) / (df + 0.5))
            tf = doc[term]
            score += idf * tf * (k1 + 1) / (tf + k1 * (1 - b + b * length / average))
        scores.append(score)
    return scores


def _by_text(query: str, headings: list[Heading], docs: list[Counter[str]]) -> Heading | None:
    if not docs:
        return None
    scores = _scores(query, docs)
    ranked = sorted(range(len(docs)), key=lambda i: scores[i], reverse=True)
    best = scores[ranked[0]]
    second = scores[ranked[1]] if len(ranked) > 1 else 0.0
    return headings[ranked[0]] if best > 0 and best >= RATIO * second else None


def place_queries(
    text: str,
    queries: list[str],
    *,
    genre: str | None,
    outline: Outline | None,
    logged: dict[str, str],
    latex: bool = False,
) -> dict[str, Placement]:
    sections = draft_headings(text, genre, latex=latex)
    headings = [heading for heading, _ in sections]
    docs = [Counter(_tokens.words(body, _tokens.INDEX)) for _, body in sections]
    declared = {
        query: section.heading
        for section in (outline.sections.values() if outline else ())
        for query in section.queries
    }
    placed: dict[str, Placement] = {}
    for query in queries:
        tries: list[tuple[str | None, Method]] = [
            (logged.get(query), "exact"),
            (declared.get(query), "outline"),
            (query, "heading"),
        ]
        found = next(
            (
                Placement(h, method)
                for title, method in tries
                if title and (h := _only(headings, title))
            ),
            None,
        )
        if found is None:
            heading = _by_text(query, headings, docs)
            found = Placement(heading, "text" if heading else "none")
        placed[query] = found
    return placed
