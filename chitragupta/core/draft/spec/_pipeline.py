"""`spec status --pipeline` and `--all`: a book's five stops, each stop's state the core's to
decide.
"""

from collections.abc import Callable
from pathlib import Path

from chitragupta.core import _file_lock, config
from chitragupta.core.draft.book._status import read_status, status_path
from chitragupta.core.draft.book._types import LOCK, AssembleStatus
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.spec import SPEC_MD, signoff_path, spec_path
from chitragupta.core.draft.spec._next import BookFacts, stop_nexts
from chitragupta.core.draft.spec._read import SpecProblems
from chitragupta.core.draft.unit import UNITS_DIRNAME, draft_path
from chitragupta.core.draft.spec._status_types import (
    BookEntry,
    PipelineStop,
    SpecBooksPayload,
    SpecPipelinePayload,
    SpecStatusPayload,
    StopId,
    StopState,
)
from chitragupta.core.draft.unit._commands import UnitStatusPayload, build_unit_status

# `build_spec_status`, passed in by its module, which imports this one. It adds the envelope that
# each nested payload carries.
ReadStatus = Callable[[str], SpecStatusPayload]

LABELS: dict[StopId, str] = {
    "spec": "Spec",
    "signoff_1": "Sign-off 1",
    "chapters": "Chapters",
    "assemble": "Assemble",
    "signoff_2": "Sign-off 2",
}
SIGNOFF_2 = (
    "Not recorded: reading the assembled book is your own judgement, and no command records it."
)


def _stop(stop_id: StopId, state: StopState, detail: str | None = None) -> PipelineStop:
    return PipelineStop(id=stop_id, label=LABELS[stop_id], state=state, detail=detail, next=None)


def _signoff(spec: SpecStatusPayload) -> PipelineStop:
    if spec["state"] == "signed":
        return _stop("signoff_1", "done", f"Signed at digest {spec['recorded']}.")
    if spec["state"] == "unsigned":
        return _stop("signoff_1", "pending", "Nobody has signed this outline.")
    moved = spec["chapters"]["moved"] if spec["chapters"] else []
    named = f": {', '.join(moved)}" if moved else ""
    return _stop("signoff_1", "changed", f"Changed since sign-off{named}.")


def book_tex(book: Path) -> Path:
    mirrored = config.mirrored_dir(book / "book.tex", config.DRAFTS_DIR, config.RENDERED_DIR)
    return (mirrored or config.RENDERED_DIR) / "book.tex"


def _inputs(book: Path, units: UnitStatusPayload) -> list[Path]:
    records = spec_path(book).parent / UNITS_DIRNAME
    drafts = [draft_path(book, row["id"]) for row in units["units"]]
    return drafts + [records / f"{row['id']}.json" for row in units["units"]]


def _changed_since_run(book: Path, units: UnitStatusPayload | None, folder: Path) -> bool:
    ran = status_path(folder)
    if units is None or not ran.is_file():
        return False
    held = [*_inputs(book, units), spec_path(book), signoff_path(book)]
    at = ran.stat().st_mtime
    return any(path.is_file() and path.stat().st_mtime > at for path in held)


def _assemble(book: Path, units: UnitStatusPayload, signed: bool) -> PipelineStop:
    if not signed or units["accepted"] < len(units["units"]) or not units["units"]:
        return _stop("assemble", "blocked", "Waits for a signed outline and every unit accepted.")
    tex = book_tex(book)
    name = draft_relpath(tex)
    if not tex.is_file():
        return _stop("assemble", "ready", f"No {name} yet.")
    newer = [path for path in _inputs(book, units) if path.stat().st_mtime > tex.stat().st_mtime]
    if newer:
        return _stop("assemble", "stale", f"{name} is older than {draft_relpath(newer[0])}.")
    last = read_status(tex.parent)
    if last is None:
        return _stop("assemble", "ready", "No record of an assembly; run it.")
    if last["state"] != "done":
        return _stop("assemble", "ready", f"The last assembly {last['state']}; run it again.")
    return _stop("assemble", "assembled", f"{name} is newer than every unit.")


def _stops(
    book: Path, spec: SpecStatusPayload | None, units: UnitStatusPayload | None
) -> list[PipelineStop]:
    if spec is None or units is None:
        return [
            _stop("signoff_1", "pending", "The outline does not parse."),
            _stop("chapters", "pending", "0 / 0"),
            _stop("assemble", "blocked", "Waits for an outline that parses."),
        ]
    signed = spec["state"] == "signed"
    total, accepted = len(units["units"]), units["accepted"]
    chapters = "done" if total and accepted == total else "current" if signed else "pending"
    return [
        _signoff(spec),
        _stop("chapters", chapters, f"{accepted} / {total}"),
        _assemble(book, units, signed),
    ]


def pipeline(book: str, read: ReadStatus) -> SpecPipelinePayload:
    try:
        spec, problem = read(book), None
        units = build_unit_status(book)
    except SpecProblems as exc:
        spec, units, problem = None, None, str(exc)
    stops = [
        _stop("spec", "problems", problem) if problem else _stop("spec", "done"),
        *_stops(Path(book), spec, units),
        _stop("signoff_2", "unrecorded", SIGNOFF_2),
    ]
    folder = book_tex(Path(book)).parent
    assembly = read_status(folder)
    assemble = next(stop["state"] for stop in stops if stop["id"] == "assemble")
    facts = BookFacts(
        problem=problem,
        spec=spec,
        units=units,
        assemble=assemble,
        assembly=assembly,
        running=_running(folder, assembly),
        changed_since_run=_changed_since_run(Path(book), units, folder),
    )
    nexts = stop_nexts(facts)
    for stop in stops:
        stop["next"] = nexts[stop["id"]]
    return SpecPipelinePayload(
        view="pipeline",
        book=draft_relpath(Path(book)),
        title=spec["title"] if spec else None,
        spec=spec,
        units=units,
        stops=stops,
        current=next(
            (s["id"] for s in stops if s["state"] not in ("done", "assembled")), "signoff_2"
        ),
    )


def _running(folder: Path, assembly: AssembleStatus | None) -> bool:
    says_so = assembly is not None and assembly["state"] == "running"
    return says_so and _file_lock.is_held(folder / LOCK)


def _entry(spec_file: Path, read: ReadStatus) -> BookEntry:
    book = config.DRAFTS_DIR / spec_file.parent.relative_to(config.SPECS_DIR)
    try:
        spec = read(str(book))
    except SpecProblems:
        return BookEntry(book=draft_relpath(book), title=None, state="problems")
    return BookEntry(book=draft_relpath(book), title=spec["title"], state=spec["state"])


def books(read: ReadStatus) -> SpecBooksPayload:
    found = sorted(config.SPECS_DIR.rglob(SPEC_MD)) if config.SPECS_DIR.is_dir() else []
    return SpecBooksPayload(view="books", books=[_entry(path, read) for path in found])
