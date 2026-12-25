"""Citation verification gate: a citekey with no parsed row in the ledger is treated as fabricated
and blocks the draft.

Everything pandoc does not read as prose, and LaTeX's inert regions, are blanked before scanning
(see _blank_code).
"""

# Known over-reporting: a brace group adjacent to a citation reads as a multicite group, and a
# macro definition offers `#1`. Both fail a sound draft rather than pass a fabricated key.

import re
import sqlite3
from collections.abc import Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, NamedTuple, TypedDict

from chitragupta.core.progname import prog_for
from chitragupta.core import _code_regions
from chitragupta.core import config, events, failures, results
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import _latex_cites, _markdown_inert, _markdown_openers, _pandoc_cites
from chitragupta.core.draft import gate_liveness
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.ledger_citable import STALE, citability
from chitragupta.core.config_path import require_files

# Code is blanked, not deleted: offsets give line numbers. The regex scans LaTeX's inert regions
# left to right, so whichever opens first wins, as in TeX:
# - `\verb` first, or the escape pair eats the `\v`; its delimiter is any non-letter, non-space
# character.
# - `\url`/`\href` arguments and the verbatim arguments of `\lstinline`, `\mintinline`, `\path` and
# `\nolinkurl` are returned unchanged: `%` is literal there, and blanking to end of line would
# *hide* a following citation. Unchanged, not blanked: a `\cite` inside one is over-reported.
# - The escape pair tracks backslash parity, so `\%` is literal but `\\%` starts a comment; a
# one-character lookbehind lets a commented-out citekey through.
_OPTIONS = r"(?:\[[^\]\n]*\])?"
# In braces, one level nested, or between two of one delimiter; possessive, so one parse. Never a
# backslash, which would end the region inside `\%` and hide what follows, nor `(`: TikZ's `\path`
# takes `(a) -- (b)` and `[draw]`, and is not verbatim.
_VERBATIM = r"(?:\{(?:[^{}\n]|\{[^{}\n]*\})*+\}|(?P<%s>[^A-Za-z\s\[{(\\])[^\n]*?(?P=%s))"
_LATEX_INERT_RE = re.compile(
    r"\\verb\*?([^A-Za-z\s])[^\n]*?\1"
    r"|(?P<esc>\\(?:url|href|nolinkurl)\{[^}\n]*\}"  # a URL argument: `%` is ordinary there
    rf"|\\lstinline(?![A-Za-z]){_OPTIONS}{_VERBATIM % ('d', 'd')}"
    rf"|\\path(?![A-Za-z]){_VERBATIM % ('p', 'p')}"
    rf"|\\mintinline{_OPTIONS}\{{[^{{}}\n]*\}}{_VERBATIM % ('m', 'm')}"
    r"|\\[\s\S])"  # an escaped character: not a comment start
    r"|%[^\n]*"
)


def _blank_code(text: str, *, latex: bool = False, prose_only: bool = False) -> str:
    """Every offset is preserved.
    `prose_only=True` also blanks what pandoc does not read as prose, which citation extraction
    needs; other callers read image paths or markers there. `latex=True` applies LaTeX's inert
    regions and none of Markdown's: a backtick is an open quote in LaTeX, and the inline-code rule
    would blank citations between two quoted phrases, passing a fabricated key.
    """

    def _blank_match(m: re.Match) -> str:
        return re.sub(r"[^\n]", " ", m.group(0))

    def _blank_unless_escaped(m: re.Match) -> str:
        return m.group(0) if m.group("esc") else _blank_match(m)

    text = _code_regions.blank_latex_verbatim(text)
    if latex:
        return _LATEX_INERT_RE.sub(_blank_unless_escaped, text)
    return _markdown_inert.blank(text, code_only=not prose_only)


def markdown_prose(text: str) -> tuple[str, set[str]]:
    """Also returns the example-list labels the document defines. Labels are read after LaTeX
    verbatim blanking, so one inside a verbatim block cannot hide `@label` citations from the gate.
    """
    return _markdown_inert.prose(_code_regions.blank_latex_verbatim(text))


@dataclass
class GateResult:
    path: Path
    unknown: list[tuple[int, str]] = field(default_factory=list)  # (line_no, citekey)
    total_citations: int = 0
    # unresolved key -> status, for keys with a ledger row but no parsed PDF
    unparsed: dict[str, str] = field(default_factory=dict)

    @property
    def ok(self) -> bool:
        return not self.unknown


def is_latex(path: "str | Path") -> bool:
    """The one place the suffix rule lives; `tests/core/draft/test_citation_gate_pandoc.py` fails a
    caller that derives it.
    """
    return Path(path).suffix.lower() == ".tex"


def extract_citekeys_for(path: "str | Path", text: str) -> list[tuple[int, str]]:
    return extract_citekeys(text, latex=is_latex(path))


def extract_citekeys_from_line(line: str, *, latex: bool = False) -> list[str]:
    """For a fragment. Leading spaces and tabs are dropped first, or an indented continuation would
    read as code. A caller that splits a document into lines loses multi-line fences and wrapped
    citations; prefer extract_citekeys() when the whole document is available.
    """
    flush = "\n".join(part.lstrip(" \t") for part in line.split("\n"))
    return [key for _, key in extract_citekeys(flush, latex=latex)]


class CitationPlace(NamedTuple):
    line: int
    start: int
    end: int
    citekey: str


def extract_citekeys(text: str, *, latex: bool = False) -> list[tuple[int, str]]:
    """(1-based line number, key). Scans the whole document, so a citation wrapped across lines is
    still caught. Pass `latex=True` for `.tex` input.
    """
    return [(place.line, place.citekey) for place in citation_places(text, latex=latex)]


# What LaTeX drops around a key; any other space, a no-break space included, is part of the key.
_TEX_SPACE = " \t\r\n"


def _latex_places(text: str) -> Iterator[tuple[int, int, int, str]]:
    """(reported offset, start, end, key) for each key in each LaTeX cite command."""
    last = None
    for command, group in _latex_cites.key_groups(text):
        # The first group reports the command's own line; later groups take their own offset.
        reported = group.start(1) - 1 if command == last else command
        last = command
        cursor = group.start(1)
        for part in group.group(1).split(","):
            key = part.strip(_TEX_SPACE)
            if key:
                start = cursor + len(part) - len(part.lstrip(_TEX_SPACE))
                yield reported, start, start + len(key), key
            cursor += len(part) + 1


def citation_places(text: str, *, latex: bool = False) -> list[CitationPlace]:
    """In `extract_citekeys`' order. `text[start:end]` is the key as written: `@key` or `-@key`
    in Markdown, the bare key inside a LaTeX command. Blanking keeps offsets.
    """
    source = text
    if latex:
        text = _blank_code(text, latex=True, prose_only=True)
        readings = [(source, text, set())]
    else:
        text, labels = markdown_prose(text)
        readings = _readings(source, text, labels)

    matches = _merged([list(_latex_places(blanked)) for _, blanked, _ in readings], key=1)
    matches.extend(
        (start, start, end, key)
        for start, end, key in _merged(
            [_pandoc_cites.citations(b, marks, latex=latex, source=s) for s, b, marks in readings]
        )
    )
    matches.sort(key=lambda m: m[:2])

    # One forward sweep, not a count from 0 per match.
    places: list[CitationPlace] = []
    line_no = 1
    pos = 0
    for reported, start, end, key in matches:
        line_no += text.count("\n", pos, reported)
        pos = reported
        places.append(CitationPlace(line_no, start, end, key))
    return places


def _readings(source: str, blanked: str, labels: set[str]) -> list[tuple[str, str, set[str]]]:
    """(text, blanked, labels) of each reading: the first, and the second `comment_blocks_split`
    gives when it differs. A second reading only ever adds citations: one that drops a citation
    cannot cost a miss.
    """
    readings = [(source, blanked, labels)]
    split = _markdown_openers.comment_blocks_split(source)
    if split != source:
        readings.append((split, *markdown_prose(split)))
    return readings


def _merged(found: list[list[tuple]], key: int = 0) -> list[tuple]:
    """Every reading's matches, one per (offset, key), in order. `key` is the offset's index."""
    seen: set = set()
    merged = []
    for match in sorted(m for reading in found for m in reading):
        if (match[key], match[-1]) not in seen:
            seen.add((match[key], match[-1]))
            merged.append(match)
    return merged


def markdown_citations(source: str, blanked: str, labels: set[str]) -> list[tuple[int, int, str]]:
    """(start, end, key) of each pandoc citation in Markdown `source`, in order, given
    `markdown_prose(source)`, over every reading.
    """
    return _merged(
        [
            _pandoc_cites.citations(b, marks, source=s)
            for s, b, marks in _readings(source, blanked, labels)
        ]
    )


def check_text(
    path: Path, text: str, citable: set[str], unparsed: "dict[str, str] | None" = None
) -> GateResult:
    """`citable` holds keys whose PDF parsed; `unparsed` only explains why a key with a ledger row
    failed. `path` is not read here, so a caller gates and acts on the same bytes.
    """
    result = GateResult(path=path)
    for line_no, key in extract_citekeys_for(path, text):
        result.total_citations += 1
        if key not in citable:
            result.unknown.append((line_no, key))
            if unparsed and key in unparsed:
                result.unparsed[key] = unparsed[key]
    return result


def check_document(path: Path, citable: set[str], unparsed=None) -> GateResult:
    return check_text(path, path.read_text(encoding="utf-8"), citable, unparsed)


class GateKey(TypedDict):
    line: int
    citekey: str
    status: str | None  # set when it has a row but no parsed PDF, or has left the bib


class GateFile(TypedDict):
    path: str  # as given, as the report names it
    ok: bool
    citations: int
    unknown: list[GateKey]
    outside: str | None  # why a path outside content/ was not checked


class GatePayload(Envelope, results.Noted):
    problem: str | None  # why no citekey is citable, when none is
    files: list[GateFile]


CHECKED = "gate_checked"


class GateChecked(TypedDict):
    kind: Literal["gate_checked"]
    file: GateFile


def file_result(label: str, result: GateResult) -> GateFile:
    unknown = [
        GateKey(line=line_no, citekey=key, status=result.unparsed.get(key))
        for line_no, key in result.unknown
    ]
    return GateFile(
        path=label, ok=result.ok, citations=result.total_citations, unknown=unknown, outside=None
    )


INVOCATION = Invocation(
    "draft gate",
    Positional("paths", kind="path", help="A draft, or any file, whose citekeys to check"),
)


@results.command(INVOCATION)
def build_gate(paths: list[str]) -> GatePayload:
    """Raises `NotFound` before anything else when a path names no file, and `StaleLedger` or
    `UnreadableLedger` with exit code 3 before any draft, and exit code 3 for a draft it cannot
    read, so "I could not check" never shares the verdict's code 1.
    """
    require_files("gate", paths)
    # Only here can it be said whether the automatic gate runs at all (gate_liveness.py).
    gate_liveness.observe(paths)
    known, unparsed, problem = citable()
    if not known:
        events.note(f"WARNING: {problem} Every citekey will be reported as unknown.")
    files = []
    for p in paths:
        try:
            checked = _check(p, known, unparsed)
        except (OSError, UnicodeDecodeError) as exc:
            unread = failures.explained(exc)
            if unread is None:
                raise
            unread.exit_code = ledger.EXIT_UNREADABLE
            raise unread from exc
        events.emit(GateChecked(kind=CHECKED, file=checked))
        files.append(checked)
    return GatePayload(problem=None if known else problem, files=files)


def citable() -> tuple[set[str], dict[str, str], str]:
    # No ledger fails closed like an empty one; a citation-free draft still passes, which the
    # session-start probe relies on.
    try:
        with ledger.reading() as con:
            known, reasons = citability(con)
    except (ledger.StaleLedger, ledger.UnreadableLedger) as exc:
        exc.exit_code = ledger.EXIT_UNREADABLE
        raise
    except sqlite3.Error as exc:
        raise ledger.UnreadableLedger(
            config.LEDGER_PATH, exc, exit_code=ledger.EXIT_UNREADABLE
        ) from exc
    except ledger.NoLedger as exc:
        return set(), {}, " ".join(str(exc).split("\n"))
    # A key gone from the bib is named as that, whatever its row's status.
    if any(reason != STALE for reason in reasons.values()):
        problem = "the ledger holds no parsed source -- no PDF has been parsed yet."
    else:
        problem = f"ledger is empty -- run `{prog_for('corpus')} sync` first."
    return known, reasons, problem


def _check(p: str, known: set[str], unparsed: dict[str, str]) -> GateFile:
    try:
        checked = config.require_inside_content(Path(p))
    except config.OutsideContentDir as exc:
        # Per document, exit 1 not 2: one bad path must not hide the verdict on the rest.
        return GateFile(path=p, ok=False, citations=0, unknown=[], outside=str(exc))
    return file_result(p, check_document(checked, known, unparsed))


def gate_verdict(payload: GatePayload) -> int:
    return 0 if all(checked["ok"] for checked in payload["files"]) else 1
