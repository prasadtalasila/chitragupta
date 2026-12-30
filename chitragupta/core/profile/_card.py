"""The reader card's text: parsed, checked, changed and compared. Nothing here opens a file."""

import hashlib
import json
import re
from collections import Counter
from typing import NamedTuple, TypedDict

HEADINGS = (
    "Reader",
    "Use freely",
    "Remind in one clause",
    "Explain at first use",
    "Say which meaning is intended",
    "Start from",
    "Wrong beliefs",
    "By chapter",
)
MAX_PROBLEMS = 200
_LISTS = HEADINGS[1:4]
_BULLETS = HEADINGS[4:7]
_TITLE = re.compile(r"# (\S.*)")


class Problem(NamedTuple):
    line: int
    text: str


class Term(NamedTuple):
    term: str
    group: str | None
    line: int


class Section(NamedTuple):
    heading: str
    line: int
    end: int


class Card(NamedTuple):
    title: str
    reader: str
    free: tuple[Term, ...]
    remind: tuple[Term, ...]
    explain: tuple[Term, ...]
    meanings: tuple[str, ...]
    start: tuple[str, ...]
    beliefs: tuple[str, ...]
    chapters: str


class Basis(TypedDict):
    text: str
    free: list[str]
    remind: list[str]
    explain: list[str]


def term_key(term: str) -> str:
    return " ".join(term.split()).casefold()


def _split(text: str) -> list[str]:
    return [line.removesuffix("\r") for line in text.removeprefix("﻿").split("\n")]


def _heading_name(line: str) -> str | None:
    return line[3:].strip() if line.startswith("## ") else None


def _title(lines: list[str], problems: list[Problem]) -> tuple[str, int]:
    for no, line in enumerate(lines, 1):
        if line.strip():
            if match := _TITLE.fullmatch(line.strip()):
                return match[1].strip(), no
            problems.append(Problem(no, "a card starts with its title, `# Name`"))
            return "", no - 1
    problems.append(Problem(1, "a card starts with its title, `# Name`"))
    return "", len(lines)


def _open(name: str, no: int, bodies: dict, problems: list[Problem]) -> str:
    if name not in HEADINGS:
        problems.append(Problem(no, f"`{name}` is not a heading of a card"))
        return ""
    if name in bodies:
        problems.append(Problem(no, f"`{name}` comes twice"))
        return ""
    bodies[name] = []
    return name


def _bodies(lines: list[str], first: int, problems: list[Problem]) -> dict:
    bodies: dict[str, list[tuple[int, str]]] = {}
    current: str | None = None
    for no, line in enumerate(lines[first:], first + 1):
        if (name := _heading_name(line)) is not None:
            current = _open(name, no, bodies, problems)
        elif current:
            bodies[current].append((no, line))
        elif current is None and line.strip():
            problems.append(Problem(no, "this line is under no heading"))
    return bodies


def _text(body: list[tuple[int, str]]) -> str:
    return "\n".join(line for _, line in body).strip()


def _terms(body: list[tuple[int, str]], problems: list[Problem], grouped: bool) -> tuple[Term, ...]:
    group, found = None, []
    for no, line in body:
        text = line.strip()
        if grouped and text.startswith("### "):
            group = text[4:].strip() or None
        elif text.startswith("- ") and text[2:].strip():
            found.append(Term(text[2:].strip(), group, no))
        elif text:
            problems.append(Problem(no, f"`{text}` is not a bullet, `- term`"))
    return tuple(found)


def _repeats(lists: list[tuple[Term, ...]]) -> list[Problem]:
    seen: dict[str, list[tuple[str, Term]]] = {}
    for heading, terms in zip(_LISTS, lists, strict=True):
        for term in terms:
            seen.setdefault(term_key(term.term), []).append((heading, term))
    problems = []
    for found in seen.values():
        if len(found) > 1:
            counts = Counter(heading for heading, _ in found)
            for heading, term in found:
                others = sorted(
                    other for other, count in counts.items() if count - (other == heading) > 0
                )
                problems += [Problem(term.line, f"`{term.term}` is also under {o}") for o in others]
    return problems


def _listed(problems: list[Problem]) -> list[Problem]:
    if len(problems) <= MAX_PROBLEMS:
        return problems
    last = problems[MAX_PROBLEMS - 1][0]
    more = len(problems) - MAX_PROBLEMS + 1
    return [*problems[: MAX_PROBLEMS - 1], Problem(last, f"{more} more problems are not listed")]


def parse(text: str) -> tuple[Card, list[Problem]]:
    lines = _split(text)
    problems: list[Problem] = []
    title, first = _title(lines, problems)
    bodies = _bodies(lines, first, problems)
    free, remind, explain = lists = [
        _terms(bodies.get(heading, []), problems, True) for heading in _LISTS
    ]
    said = [
        tuple(t.term for t in _terms(bodies.get(heading, []), problems, False))
        for heading in _BULLETS
    ]
    reader = _text(bodies.get("Reader", []))
    if not reader:
        problems.append(Problem(1, "the card has no Reader"))
    if not any(lists):
        problems.append(Problem(1, f"the card needs a term under one of {', '.join(_LISTS)}"))
    problems += _repeats(lists)
    card = Card(title, reader, free, remind, explain, *said, _text(bodies.get("By chapter", [])))
    return card, _listed(sorted(problems))


def sections(text: str) -> list[Section]:
    lines = _split(text)
    starts = [
        (no, name) for no, line in enumerate(lines, 1) if (name := _heading_name(line)) is not None
    ]
    ends = [no - 1 for no, _ in starts[1:]] + [len(lines)] * bool(starts)
    return [Section(name, no, end) for (no, name), end in zip(starts, ends, strict=True)]


def _free_end(lines: list[str], at: int) -> int:
    end = at + 1
    for i in range(at + 1, len(lines)):
        if _heading_name(lines[i]) is not None:
            break
        if lines[i].strip():
            end = i + 1
    return end


def _placement(lines: list[str], bullet: str) -> tuple[int, list[str]]:
    free = next((i for i, line in enumerate(lines) if _heading_name(line) == HEADINGS[1]), None)
    if free is not None:
        return _free_end(lines, free), [bullet]
    later = next((i for i, line in enumerate(lines) if _heading_name(line) in HEADINGS[2:]), None)
    block = [f"## {HEADINGS[1]}", bullet]
    if later is not None:
        block.append("")
        return later, ([""] + block if later and lines[later - 1].strip() else block)
    return max((i for i, line in enumerate(lines) if line.strip()), default=-1) + 1, ["", *block]


def with_known(text: str, term: str) -> str:
    card = parse(text)[0]
    key = term_key(term)
    if any(term_key(t.term) == key for t in card.free):
        return text
    found = [t for t in card.remind + card.explain if term_key(t.term) == key]
    word = found[0].term if found else " ".join(term.split())
    raw, gone = text.split("\n"), {t.line - 1 for t in found}
    index, block = _placement(_split(text), f"- {word}")
    added = [f"{new}\r" if "\r\n" in text else new for new in block]
    out: list[str] = []
    for i, line in enumerate(raw):
        if i == index:
            out += added
        if i not in gone:
            out.append(line)
    if index == len(raw):
        out[-1] += "\r" if added[0].endswith("\r") else ""
        out += added
    return "\n".join(out).removesuffix("\r")


def _digest(card: Card) -> str:
    parts = [card.title, card.reader, card.meanings, card.start, card.beliefs, card.chapters]
    return hashlib.sha256(json.dumps(parts).encode()).hexdigest()


def basis(card: Card) -> Basis:
    return {
        "text": _digest(card),
        "free": [term_key(t.term) for t in card.free],
        "remind": [term_key(t.term) for t in card.remind],
        "explain": [term_key(t.term) for t in card.explain],
    }


def changed(was: Basis, now: Basis) -> bool:
    free = set(now["free"])
    return not (
        was["text"] == now["text"]
        and set(was["free"]) <= free
        and {k for k in was["remind"] if k not in free} == set(now["remind"])
        and {k for k in was["explain"] if k not in free} == set(now["explain"])
    )
