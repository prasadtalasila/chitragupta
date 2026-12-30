"""An agent's `reader.json`: what it may hold, and which of its findings and glossary lines stay."""

import re
from collections import Counter
from typing import NamedTuple

from chitragupta.core.draft.dossier import READER_JSON
from chitragupta.core.draft.draft_diff._sections import cuts
from chitragupta.core.profile import Card, basis
from chitragupta.core.printable import printable
from chitragupta.core.profile.cards import MAX_NAME
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review._named import LeftOut
from chitragupta.core.review._reader_checks import (
    GlossaryLine,
    Place,
    ReaderFinding,
    checked,
    glossary_line,
    same,
)
from chitragupta.core.review._reader_report import Now, Part
from chitragupta.core.review._taught import fingerprints, nothing_taught
from chitragupta.core.review.feedback import lines_of
from chitragupta.core.wording import counted, one_line

MAX_WORDING = 20
MAX_CORRECTIONS = 200
MAX_GLOSSARY = 50
MAX_FILE = 400_000
# The webapp's agent stream cuts a command's output at 16 KiB.
MAX_REASONS = 60
MAX_REASON = 200
_MARK = re.compile(r"[0-9a-f]{12}")
_MOST = {"wording": MAX_WORDING, "correction": MAX_CORRECTIONS}


class Asked(NamedTuple):
    section: str | None
    line: int | None
    findings: list
    glossary: list
    # The mark of the text the reader started from; None when it handed none over.
    as_read: str | None


class Reading(NamedTuple):
    part: Part
    # The first and last line read; None for the whole draft.
    lines: tuple[int, int] | None
    findings: list[ReaderFinding]
    glossary: list[GlossaryLine]
    dropped: list[str]


def meant_for(name: str, raw: object) -> None:
    """A file left by a refused run is another card's. One that names no card is anyone's."""
    said = raw.get("card") if isinstance(raw, dict) else None
    if isinstance(said, str) and said.strip() not in ("", name):
        shown = printable(said[:MAX_NAME])
        raise UsageRefused(
            f"{READER_JSON} was written for the card `{shown}`, not `{name}`. Nothing was taken "
            f"in, and the file is still there: run this with --card {shown}, or delete the file."
        )


def asked_of(raw: object) -> Asked:
    if not isinstance(raw, dict):
        raise UsageRefused(f"{READER_JSON} holds one object.")
    section, line = raw.get("section"), raw.get("line")
    if not isinstance(raw.get("card"), (str, type(None))):
        raise UsageRefused("`card` is the name of the card the draft was read as.")
    if section is not None and not isinstance(section, str):
        raise UsageRefused("`section` is a heading's title, or null for the whole draft.")
    if line is not None and (not isinstance(line, int) or isinstance(line, bool)):
        raise UsageRefused("`line` is the heading's line number.")
    if not isinstance(raw.get("findings"), list):
        raise UsageRefused("`findings` is a list, empty when the reader found nothing.")
    if not isinstance(raw.get("glossary", []), list):
        raise UsageRefused("`glossary` is a list.")
    mark = raw.get("as_read")
    as_read = mark if isinstance(mark, str) and _MARK.fullmatch(mark) else None
    return Asked(section, line, raw["findings"], raw.get("glossary", []), as_read)


def _finding(said: object, at: Place, kept: list[ReaderFinding]) -> ReaderFinding:
    found = checked(said, at)
    # A repeat would get an id of its own, and reopen the one a person dismissed.
    if any(same(found, each) for each in kept):
        raise LeftOut("it says the same as one before it.")
    return found


def _findings(entries: list, at: Place) -> tuple[list[ReaderFinding], list[str]]:
    kept: list[ReaderFinding] = []
    dropped = []
    held, over = Counter(), Counter()
    for number, said in enumerate(entries, 1):
        kind = said.get("kind") if isinstance(said, dict) else None
        if isinstance(kind, str) and kind in _MOST and held[kind] >= _MOST[kind]:
            over[kind] += 1
            continue
        try:
            found = _finding(said, at, kept)
        except LeftOut as why:
            dropped.append(f"Finding {number} of those given was left out: {why}")
        else:
            kept.append(found)
            held[found["kind"]] += 1
    return kept, dropped + [
        f"{counted(count, f'more {kind} finding')} left out: a read keeps its first {_MOST[kind]}."
        for kind, count in over.items()
    ]


def _glossary(entries: list, alone: bool, at: Now) -> tuple[list[GlossaryLine], list[str]]:
    earlier = nothing_taught() if alone else at.earlier
    kept, dropped = [], []
    for number, said in enumerate(entries[:MAX_GLOSSARY], 1):
        try:
            kept.append(glossary_line(said, earlier, at.citable))
        except LeftOut as why:
            dropped.append(f"Glossary line {number} of those given was left out: {why}")
    over = len(entries) - MAX_GLOSSARY
    if over > 0:
        lines = counted(over, "more glossary line")
        dropped.append(f"{lines} left out: a read takes its first {MAX_GLOSSARY}.")
    return kept, dropped


def _none_kept(dropped: list[str], lines_lost: int) -> UsageRefused:
    whys = [printable(one_line(why)) for why in dropped]
    lines = [why if len(why) <= MAX_REASON else f"{why[:MAX_REASON]}..." for why in whys]
    more = len(lines) - MAX_REASONS
    lost = f"{counted(lines_lost, 'glossary line')} handed over with them "
    lost += "was not filed either." if lines_lost == 1 else "were not filed either."
    return UsageRefused(
        "\n  ".join(
            [
                "Every finding given was left out, so nothing was filed and no report was changed.",
                *([lost] if lines_lost else []),
                *lines[:MAX_REASONS],
                *([f"and {more} more"] if more > 0 else []),
            ]
        )
    )


def reading(asked: Asked, at: Now, name: str, card: Card, alone: bool) -> Reading:
    section, nth, lines = None, None, None
    place = Place(at.draft, at.text, name, at.citable)
    if asked.section is not None:
        lines = lines_of(at.text, at.draft.suffix, asked.section, asked.line)
        above = [cut for cut in cuts(at.text, at.draft.suffix) if cut.line <= lines[0]]
        section = above[-1].title
        nth = sum(cut.title == section for cut in above)
        place = Place(at.draft, at.text, name, at.citable, section, *lines, nth)
    findings, dropped = _findings(asked.findings, place)
    glossary, more = _glossary(asked.glossary, alone, at)
    if asked.findings and not findings:
        # Filed, it would take the place of the last reading and pass for a clean one.
        raise _none_kept(dropped + more, len(asked.glossary))
    part = Part(
        card=name,
        section=section,
        nth=nth,
        alone=alone,
        # Edited while it was read, the draft is not the text these findings are about.
        draft=asked.as_read or at.digest,
        basis=basis(card),
        taught={} if alone else fingerprints(at.earlier),
    )
    return Reading(part, lines, findings, glossary, dropped + more)
