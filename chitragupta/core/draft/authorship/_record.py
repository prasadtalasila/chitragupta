"""Recording who changed a draft, at each moment one writer's changes end.

Unknown origin is the person's: a run is credited only with changes made
between its own start and its own end. A failure to record is a note, never
a refusal: the command that triggered it has its own work to finish.
"""

import contextlib
import json
import secrets
import time
from collections.abc import Callable, Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from chitragupta.core import _file_lock, config, events
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.config_author import is_author_id
from chitragupta.core.draft.authorship._accepted import Accepted, accepted_of, replays
from chitragupta.core.draft.authorship._backfill import from_snapshots
from chitragupta.core.draft.authorship._shared import write_git_files
from chitragupta.core.draft.authorship._files import PERSON, folder, locked, me, reading, text_of
from chitragupta.core.draft.authorship._store import (
    cached,
    commit,
    load,
    read_open,
    step,
    write_open,
)
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.dossier import DossierError, dossier_dir
from chitragupta.core.draft.dossier._versions import list_versions
from chitragupta.core.draft.dossier._versions_figures import _as_read_text
from chitragupta.core.draft.spec import digest

Where = tuple[str, str]

# From here on, working an old draft out takes long enough to say so.
MANY_SNAPSHOTS = 10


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
        # Before the waiting Saves are listed: a Save leaves its file first, so any Save this
        # text holds is among them, and one that lands later is not in this text.
        self.disk = text_of(draft)
        self.state = load(draft)
        self.held = len(self.state.entries)
        self.fresh = not self.state.entries
        self.text = ""
        if self.fresh:
            self._announce()
            self.state = from_snapshots(draft, self.state, [])
        # Listed once: a Save that arrives meanwhile is the next recording's.
        folder_of = _pending(draft)
        self.saves = sorted(folder_of.glob("*.json")) if folder_of.is_dir() else []
        for waiting in self.saves:
            self._take(waiting)

    def _announce(self) -> None:
        count = len(list_versions(self.draft))
        if count >= MANY_SNAPSHOTS:
            events.note(
                f"Working out who wrote {self.draft.name} from its {count} snapshots. "
                "This happens once."
            )

    def _take(self, waiting: Path) -> None:
        try:
            save = json.loads(waiting.read_text(encoding="utf-8"))
            before, after = str(save["before"]), str(save["after"])
            who, accepted = save.get("person"), accepted_of(save.get("accepted"))
        except (ValueError, KeyError, TypeError):
            events.note(f"[warning] a waiting Save of {self.draft.name} could not be read")
            return
        # Its entry is written already: a crash kept the file.
        if digest(after) == self.state.fingerprint:
            return
        by = {"person": who} if is_author_id(who) else me()
        self.step(before, by)
        self.fresh = False
        for one, text in replays(before, after, accepted):
            told = {"suggestion": one.id, "accepted_by": by["person"]}
            self.step(text, _by_run(one.run, one.harness, one.session), told)
        self.step(after, by)

    def step(self, text: str, by: dict[str, Any], told: dict[str, str] | None = None) -> None:
        inferred = self.fresh and "person" in by
        if inferred:
            by = {"person": PERSON}
        self.state, entry = step(self.state, text, is_latex(self.draft), by, inferred=inferred)
        if entry is not None:
            entry.update(told or {})
        self.text = text

    def commit(self) -> None:
        made = self.state.entries[self.held :]
        # A head another machine never had is written while the text it needs is at hand.
        if made or (self.state.entries and self.text and not cached(self.draft, self.state)):
            commit(self.draft, self.state, made, self.text)
        if self.state.entries:
            write_git_files(folder(self.draft))
        for save in self.saves:
            save.unlink()


def _guarded(draft: Path, work: Callable[[], None]) -> bool:
    try:
        if dossier_dir(draft).is_dir():
            work()
    except DossierError:
        return True
    except _file_lock.Busy:
        why = "another command is recording it"
    # Rollback and carry record after their own writes: nothing here may undo their success.
    except Exception as error:  # noqa: BLE001  # pylint: disable=broad-exception-caught
        why = str(error)
    else:
        return True
    events.note(f"[warning] authorship of {draft.name} was not recorded: {why}")
    return False


def _record(draft: Path, author: Callable[[dict[str, Any] | None], dict], after=None) -> bool:
    """The text on disk as the step of `author(open run)`; `after(open run)`
    then says which run is open."""

    def work() -> None:
        with locked(draft), reading(draft):
            recorder = _Recorder(draft)
            held = read_open(draft)
            recorder.step(recorder.disk, author(held))
            recorder.commit()
            now = held if after is None else after(held)
            if now != held:
                write_open(draft, now)

    return _guarded(draft, work)


def _same_session(held: dict[str, Any] | None, where: Where | None) -> bool:
    if held is None or where is None or not held["session"]:
        return False
    return (held["harness"], held["session"]) == where


def _by_run(run_id: str, harness: str, session: str | None, skill: str | None = None) -> dict:
    told = {
        "agent": run_id,
        "skill": skill,
        "harness": harness,
        "session": session,
        "for": config.AUTHOR_ID,
    }
    return {key: value for key, value in told.items() if value is not None}


def _by_open(held: dict[str, Any]) -> dict:
    return _by_run(held["id"], held["harness"], held["session"])


def _new_id() -> str:
    return f"r{secrets.token_hex(6)}"


def run_now(draft: Path, where: Where) -> dict[str, str]:
    """The run `where`'s session has open on the draft, or a new one's name."""
    held = read_open(draft)
    run_id = held["id"] if held is not None and _same_session(held, where) else _new_id()
    return {"id": run_id, "harness": where[0], "session": where[1]}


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

    _record(draft, lambda held: _by_open(held) if inside(held) else me(), opened)


def finish(draft: Path, run: Run) -> None:
    def own(held: dict[str, Any] | None) -> bool:
        if run.turn is not None:
            return held is not None and held["turn"] == run.turn
        return _same_session(held, _where(run))

    def author(held: dict[str, Any] | None) -> dict:
        if not own(held):
            return me()
        # A skill inside a webapp turn is a run of its own; the turn goes on after it.
        run_id = _new_id() if held["turn"] and run.turn is None else held["id"]
        return _by_run(run_id, run.harness, run.session, run.skill)

    def closed(held: dict[str, Any] | None) -> dict[str, Any] | None:
        return None if own(held) and (run.turn or not held["turn"]) else held

    if not _record(draft, author, closed):
        # Left open, the run would claim whatever is typed before the session's next end.
        held = read_open(draft)
        if held is not None and closed(held) is None:
            with contextlib.suppress(OSError):
                write_open(draft, None)


def person_step(*drafts: Path) -> None:
    """After a write a person decided on, an agent's shell included."""
    for draft in drafts:
        _record(draft, lambda held: me())


def at_snapshot(draft: Path, where: Where | None, *, ends_run: bool) -> None:
    """Before a snapshot, so its text is one the journal knows. `ends_run` is
    false for one taken before a write that records its own step."""
    if not draft.is_file():
        return
    _record(
        draft,
        lambda held: _by_open(held) if _same_session(held, where) else me(),
        lambda held: None if ends_run and not _same_session(held, where) else held,
    )


@contextlib.contextmanager
def saved(
    draft: Path, before: bytes, after: bytes, accepted: Sequence[Accepted] = ()
) -> Iterator[None]:
    """Around a webapp Save's own write: leaves the Save for `drain` in a file,
    first, so no run that ends meanwhile can claim its words and no crash loses
    it. Withdrawn if the write fails. Never diffs."""
    path = _pending(draft) / f"{time.time_ns():020d}-{secrets.token_hex(3)}.json"

    def work() -> None:
        texts: dict[str, Any] = {
            "before": _as_read_text(before),
            "after": _as_read_text(after),
            "person": config.AUTHOR_ID,
        }
        if accepted:
            texts["accepted"] = [one._asdict() for one in accepted]
        path.parent.mkdir(parents=True, exist_ok=True)
        write_atomically(path, json.dumps(texts).encode("utf-8"))

    _guarded(draft, work)
    try:
        yield
    except BaseException:
        path.unlink(missing_ok=True)
        raise


def drain(draft: str) -> None:
    path = Path(draft)

    def work() -> None:
        if not _pending(path).is_dir():
            return
        with locked(path), reading(path):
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
