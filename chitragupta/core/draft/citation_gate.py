"""Citation verification gate: a citekey with no parsed row in the ledger is treated as fabricated
and blocks the draft. `markup/citekeys.py` reads the keys.
"""

import sqlite3
from dataclasses import dataclass, field
from pathlib import Path
from typing import Literal, TypedDict

from chitragupta.core.progname import prog_for
from chitragupta.core import config, events, failures, results
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import gate_liveness
from chitragupta.core.draft.gate_sentence import said
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Positional
from chitragupta.core.ledger_citable import STALE, citability

# Re-exported; `__all__` marks the imports as used.
from chitragupta.core.markup.citekeys import (
    CitationPlace,
    _blank_code,
    citation_places,
    extract_citekeys,
    extract_citekeys_for,
    extract_citekeys_from_line,
    is_latex,
    markdown_citations,
    markdown_prose,
)
from chitragupta.core.config_path import require_files

__all__ = [
    "CitationPlace",
    "GateChecked",
    "GateFile",
    "GatePayload",
    "GateResult",
    "_blank_code",
    "build_gate",
    "check_document",
    "check_text",
    "citable",
    "citation_places",
    "extract_citekeys",
    "extract_citekeys_for",
    "extract_citekeys_from_line",
    "file_result",
    "gate_verdict",
    "is_latex",
    "markdown_citations",
    "markdown_prose",
]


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
    said: str  # the result as one sentence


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
        path=label,
        ok=result.ok,
        citations=result.total_citations,
        unknown=unknown,
        outside=None,
        said=said(result.total_citations, [key for _, key in result.unknown]),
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
        return GateFile(path=p, ok=False, citations=0, unknown=[], outside=str(exc), said=str(exc))
    return file_result(p, check_document(checked, known, unparsed))


def gate_verdict(payload: GatePayload) -> int:
    return 0 if all(checked["ok"] for checked in payload["files"]) else 1
