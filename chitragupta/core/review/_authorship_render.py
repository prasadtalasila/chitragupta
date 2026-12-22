"""How an authorship report reads: its JSON payload and its Markdown."""

from bisect import bisect_right
from collections import Counter
from pathlib import Path
from typing import TypedDict

from chitragupta.core import review
from chitragupta.core.draft.authorship import PERSON, Labelled
from chitragupta.core.draft.authorship._units import CODE, EQUATION, FIGURE, WORD, Unit

AGENTS = "agents"

COUNTED = (
    "Units written and kept, not contribution: a word, a displayed equation, a code block "
    "and a figure each count as one, and an equation, code block or figure stays with "
    "whoever created it. A change is an agent's only when its run's start and end were "
    "both recorded; everything else counts as the person's, including agent edits made "
    "outside a skill and corpus-reviser runs, which mark no start. Text typed in another "
    "editor while a run is open counts as that run's."
)
NO_RUNS = (
    "No agent run is on record for this draft. A skill records one when it opens and "
    "when it closes with `draft tokens mark`, and the webapp records each agent turn."
)
RUN_OPEN = (
    "An agent run is open: what changed since it started counts as the person's until it ends."
)


class AuthorRow(TypedDict):
    author: str
    words: int
    equations: int
    code: int
    figures: int
    written: int
    kept: int
    share: int


class TintRange(TypedDict):
    line: int
    start: int
    end: int
    kind: str
    skill: str
    text: str


def _percent(part: int, whole: int) -> int:
    return round(part * 100 / whole) if whole else 0


def _row(author: str, found: Labelled) -> AuthorRow:
    def its_own(who: str) -> bool:
        return (who == PERSON) == (author == PERSON)

    kinds = Counter(
        unit.kind
        for unit, who in zip(found.units, found.labels.authors, strict=True)
        if its_own(who)
    )
    return AuthorRow(
        author=author,
        words=kinds[WORD],
        equations=kinds[EQUATION],
        code=kinds[CODE],
        figures=kinds[FIGURE],
        written=sum(count for who, count in found.labels.written.items() if its_own(who)),
        kept=kinds.total(),
        share=_percent(kinds.total(), len(found.units)),
    )


def _doer(run: dict) -> str:
    return run.get("skill") or f"webapp turn ({run.get('harness', 'unknown harness')})"


def _place(unit: Unit, text: str) -> int:
    """Where the unit is drawn: an equation's fence, not the markers above it."""
    if unit.kind == EQUATION and unit.text.lstrip(" \t>").startswith("<!--"):
        return text.index("```", unit.start)
    return unit.start


def _tint(found: Labelled) -> list[TintRange]:
    text = found.text
    starts = [0] + [i + 1 for i, char in enumerate(text) if char == "\n"]
    ranges: list[TintRange] = []
    last: tuple[str, int] | None = None
    for unit, who in zip(found.units, found.labels.authors, strict=True):
        at = _place(unit, text)
        line = bisect_right(starts, at)
        first = starts[line - 1]
        word = unit.kind == WORD
        if who == PERSON:
            last = None
        elif word and last == (who, line):
            ranges[-1]["end"] = unit.end - first
            ranges[-1]["text"] = text[first + ranges[-1]["start"] : unit.end]
        else:
            whole = (text + "\n").index("\n", at)
            ranges.append(
                TintRange(
                    line=line,
                    start=at - first,
                    end=(unit.end if word else whole) - first,
                    kind=unit.kind,
                    skill=_doer(found.labels.agents[who]),
                    text=text[at : unit.end] if word else "",
                )
            )
            last = (who, line) if word else None
    return ranges


def payload(path: Path, command: str, found: Labelled) -> dict:
    return {
        **review.envelope(path, "authorship", command),
        "rows": [_row(PERSON, found), _row(AGENTS, found)],
        "units": len(found.units),
        "tint": _tint(found),
        "counted": COUNTED,
    }


def table(rows: list[AuthorRow]) -> list[str]:
    lines = ["author   words  equations  code  figures  written  kept  share"]
    return lines + [
        f"{row['author']:<8} {row['words']:>5} {row['equations']:>10} {row['code']:>5} "
        f"{row['figures']:>8} {row['written']:>8} {row['kept']:>5} {row['share']:>5}%"
        for row in rows
    ]


def render_markdown(report: dict, command: str) -> str:
    lines = review.header(Path(report["draft"]), "authorship", command)
    lines += ["```text", *table(report["rows"]), "```", "", report["counted"], ""]
    return "\n".join(lines)
