"""Recording who changed a draft, at each moment one writer's changes end.

Unknown origin is the person's: a run is credited only with changes made
between its own start and its own end. A failure to record is a note, never
a refusal: the command that triggered it has its own work to finish.
"""

import json
import secrets
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from chitragupta.core import _file_lock, events
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.draft.authorship._backfill import from_snapshots
from chitragupta.core.draft.authorship._store import (
    PERSON,
    commit,
    folder,
    journal_path,
    load,
    locked,
    read_open,
    step,
    text_of,
    write_open,
)
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier import DossierError, dossier_dir
from chitragupta.core.draft.dossier._versions_figures import _as_read_text

Where = tuple[str, str]

_BY_PERSON = {"person": PERSON}


@dataclass(frozen=True)
class Run:
    """An agent run; `turn` is a webapp turn's own id, known before its session is."""

    harness: str
    session: str | None
    skill: str | None = None
    turn: str | None = None


def _pending(draft: Path) -> Path:
    return folder(draft) / "pending"


class _Recorder:
    """One recording: every waiting Save first, then the caller's step."""

    def __init__(self, draft: Path) -> None:
        self.draft = draft
        self.state = load(draft)
        self.held = len(self.state.entries)
        self.fresh = not self.state.entries
        self.text = ""
        if self.fresh:
            self.state = from_snapshots(draft, self.state, [])
        # Listed once: a Save that arrives meanwhile is the next recording's.
        folder_of = _pending(draft)
        self.saves = sorted(folder_of.glob("*.json")) if folder_of.is_dir() else []
        for waiting in self.saves:
            save = json.loads(waiting.read_text(encoding="utf-8"))
            if self.fresh:
                self.step(save["before"], _BY_PERSON)
                self.fresh = False
            self.step(save["after"], _BY_PERSON)

    def step(self, text: str, by: dict[str, Any]) -> None:
        inferred = self.fresh and "person" in by
        self.state, _ = step(self.state, text, is_latex(self.draft), by, inferred=inferred)
        self.text = text

    def commit(self) -> None:
        made = self.state.entries[self.held :]
        if made:
            commit(self.draft, self.state, made, self.text)
        for save in self.saves:
            save.unlink()


def _guarded(draft: Path, work: Callable[[], None]) -> None:
    try:
        if dossier_dir(draft).is_dir():
            work()
    except DossierError:
        return
    except (OSError, ValueError, _file_lock.Busy) as error:
        why = str(error) or "another command is recording it"
        events.note(f"[warning] authorship of {draft.name} was not recorded: {why}")


def _record(draft: Path, author: Callable[[dict[str, Any] | None], dict], after=None) -> None:
    """The text on disk as the step of `author(open run)`; `after(open run)`
    then says which run is open."""

    def work() -> None:
        with locked(draft):
            recorder = _Recorder(draft)
            held = read_open(draft)
            recorder.step(text_of(draft), author(held))
            recorder.commit()
            now = held if after is None else after(held)
            if now != held:
                write_open(draft, now)

    _guarded(draft, work)


def _same_session(held: dict[str, Any] | None, where: Where | None) -> bool:
    if held is None or where is None or not held["session"]:
        return False
    return (held["harness"], held["session"]) == where


def _by_run(run_id: str, harness: str, session: str | None, skill: str | None = None) -> dict:
    told = {"agent": run_id, "skill": skill, "harness": harness, "session": session, "for": PERSON}
    return {key: value for key, value in told.items() if value is not None}


def _by_open(held: dict[str, Any]) -> dict:
    return _by_run(held["id"], held["harness"], held["session"])


def _new_id() -> str:
    return f"r{secrets.token_hex(6)}"


def _where(run: Run) -> Where | None:
    return (run.harness, run.session) if run.session else None


def start(draft: Path, run: Run) -> None:
    def inside(held: dict[str, Any] | None) -> bool:
        return bool(run.turn is None and _same_session(held, _where(run)) and held["turn"])

    def opened(held: dict[str, Any] | None) -> dict[str, Any] | None:
        if inside(held):
            return held
        return {
            "id": _new_id(),
            "harness": run.harness,
            "session": run.session,
            "turn": run.turn,
        }

    _record(draft, lambda held: _by_open(held) if inside(held) else _BY_PERSON, opened)


def finish(draft: Path, run: Run) -> None:
    def own(held: dict[str, Any] | None) -> bool:
        if run.turn is not None:
            return held is not None and held["turn"] == run.turn
        return _same_session(held, _where(run))

    def author(held: dict[str, Any] | None) -> dict:
        if not own(held):
            return _BY_PERSON
        # A skill inside a webapp turn is a run of its own; the turn goes on after it.
        run_id = _new_id() if held["turn"] and run.turn is None else held["id"]
        return _by_run(run_id, run.harness, run.session, run.skill)

    def closed(held: dict[str, Any] | None) -> dict[str, Any] | None:
        return None if own(held) and (run.turn or not held["turn"]) else held

    _record(draft, author, closed)


def person_step(*drafts: Path) -> None:
    """After a write a person decided on, an agent's shell included."""
    for draft in drafts:
        _record(draft, lambda held: _BY_PERSON)


def at_snapshot(draft: Path, where: Where | None, *, ends_run: bool) -> None:
    """Before a snapshot, so its text is one the journal knows. `ends_run` is
    false for one taken before a write that records its own step."""
    if not draft.is_file():
        return
    _record(
        draft,
        lambda held: _by_open(held) if _same_session(held, where) else _BY_PERSON,
        lambda held: None if ends_run and not _same_session(held, where) else held,
    )


def saved(draft: Path, before: bytes, after: bytes) -> None:
    """A webapp Save, left for `drain`: a file, so no run that ends meanwhile
    can claim its words and no crash loses it. Never diffs."""

    def work() -> None:
        first = b"" if journal_path(draft).is_file() else before
        texts = {"before": _as_read_text(first), "after": _as_read_text(after)}
        path = _pending(draft) / f"{time.time_ns():020d}-{secrets.token_hex(3)}.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomically(path, json.dumps(texts).encode("utf-8"))

    _guarded(draft, work)


def drain(draft: str) -> None:
    path = Path(draft)

    def work() -> None:
        if not _pending(path).is_dir():
            return
        with locked(path):
            recorder = _Recorder(path)
            if recorder.saves:
                recorder.commit()

    _guarded(path, work)


def joined(draft: Path, turn: str, session: str) -> None:
    """The session of a webapp turn that started before its harness named one."""

    def work() -> None:
        with locked(draft):
            held = read_open(draft)
            if held is not None and held["turn"] == turn and not held["session"]:
                write_open(draft, {**held, "session": session})

    _guarded(draft, work)
