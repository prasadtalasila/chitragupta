import json
from concurrent.futures import ThreadPoolExecutor

import pytest

from chitragupta.core import config, events
from chitragupta.core.draft.authorship import _files, _record, _store
from chitragupta.core.draft.authorship._read import labelled
from chitragupta.core.draft.authorship._record import (
    Run,
    at_snapshot,
    drain,
    finish,
    joined,
    person_step,
    saved,
    start,
)
from tests.conftest import run_python
from tests.core.draft.authorship.helpers import TEN, make_draft, old_checkpoint, shares_of, write

SESSION = Run("codex", "s1")
SKILL = Run("codex", "s1", skill="survey-writer")
OWN = ("codex", "s1")


@pytest.fixture
def notes(monkeypatch):
    found = []
    monkeypatch.setattr(events, "note", found.append)
    return found


def _authors(draft):
    return labelled(draft, []).labels.authors


def _entries(draft):
    return _store.load(draft).entries


def test_run_is_credited_and_person_edits_before_it_are_not(isolated_config, notes):
    draft = make_draft("one two\n")
    start(draft, SESSION)
    write(draft, "one two three four\n")
    finish(draft, SKILL)
    write(draft, "one two three four five\n")
    start(draft, SESSION)
    write(draft, "one two three four five six\n")
    finish(draft, SKILL)

    authors = _authors(draft)
    assert (authors[:2], authors[4]) == (["person", "person"], "person")
    assert authors[2] == authors[3] != authors[5]
    first, second = _store.load(draft).labels.agents.values()
    assert (
        first
        == second
        == {
            "skill": "survey-writer",
            "harness": "codex",
            "session": "s1",
            "for": "person",
        }
    )
    assert notes == []


def test_text_found_with_no_journal_is_inferred(isolated_config):
    draft = make_draft("one\n")
    start(draft, SESSION)
    write(draft, "one two\n")
    finish(draft, SKILL)

    assert [entry.get("inferred") for entry in _entries(draft)] == [True, None]


def test_a_draft_a_run_creates_is_the_runs(isolated_config):
    draft = make_draft()
    start(draft, SESSION)
    write(draft, f"{TEN}\n")
    finish(draft, SKILL)

    assert shares_of(draft) == (0, 10)
    assert "inferred" not in _entries(draft)[0]


def test_finish_without_a_start_is_the_persons(isolated_config):
    draft = make_draft("one\n")
    person_step(draft)
    write(draft, "one two\n")
    finish(draft, SKILL)

    assert shares_of(draft) == (2, 0)


def test_a_run_ended_from_another_session_is_the_persons(isolated_config):
    draft = make_draft("one\n")
    start(draft, SESSION)
    write(draft, "one two\n")
    finish(draft, Run("codex", "s2", skill="survey-writer"))

    assert shares_of(draft) == (2, 0)


def test_a_finished_run_is_closed(isolated_config):
    draft = make_draft("one\n")
    start(draft, SESSION)
    finish(draft, SKILL)
    write(draft, "one two\n")
    finish(draft, SKILL)

    assert shares_of(draft) == (2, 0)
    assert not labelled(draft, []).run_open


def test_a_run_that_never_ends_is_the_persons_at_the_next_start(isolated_config):
    draft = make_draft("one\n")
    start(draft, SESSION)
    write(draft, "one two\n")
    start(draft, SESSION)
    write(draft, "one two three\n")
    finish(draft, SKILL)

    assert shares_of(draft) == (2, 1)


def test_the_runs_own_snapshot_records_progress(isolated_config):
    draft = make_draft("one\n")
    start(draft, SESSION)
    write(draft, "one two\n")
    at_snapshot(draft, OWN, ends_run=True)
    write(draft, "one two three\n")
    finish(draft, SKILL)

    authors = _authors(draft)
    assert authors[1] == authors[2] != "person"
    assert len(_entries(draft)) == 3
    assert _store.load(draft).labels.agents[authors[1]]["skill"] == "survey-writer"


@pytest.mark.parametrize(("ends_run", "shares"), [(True, (3, 0)), (False, (2, 1))])
@pytest.mark.parametrize("where", [None, ("codex", "s2")])
def test_a_persons_snapshot_ends_the_run(isolated_config, where, ends_run, shares):
    draft = make_draft("one\n")
    start(draft, SESSION)
    write(draft, "one two\n")
    at_snapshot(draft, where, ends_run=ends_run)
    write(draft, "one two three\n")
    finish(draft, SKILL)

    assert shares_of(draft) == shares


def test_a_persons_step_leaves_the_run_open(isolated_config):
    draft = make_draft("one\n")
    start(draft, SESSION)
    write(draft, "one two\n")
    person_step(draft)
    write(draft, "one two three\n")
    finish(draft, SKILL)

    assert shares_of(draft) == (2, 1)


def _turn(session="s1", turn="t1"):
    return Run("codex", session, turn=turn)


def test_a_skill_inside_a_turn(isolated_config):
    draft = make_draft()
    start(draft, _turn())
    write(draft, "one\n")
    start(draft, SESSION)
    write(draft, "one two\n")
    finish(draft, SKILL)
    write(draft, "one two three\n")
    finish(draft, _turn())

    first, second, third = _authors(draft)
    agents = _store.load(draft).labels.agents
    assert first == third != second
    assert "skill" not in agents[first]
    assert agents[second]["skill"] == "survey-writer"
    assert not labelled(draft, []).run_open


def test_turn_with_a_late_session_id(isolated_config):
    draft = make_draft()
    start(draft, _turn(session=None))
    joined(draft, "t1", "s1")
    write(draft, "one\n")
    start(draft, SESSION)
    write(draft, "one two\n")
    finish(draft, SKILL)
    write(draft, "one two three\n")
    finish(draft, _turn())

    assert shares_of(draft) == (0, 3)


def test_a_turn_that_never_joins_still_finishes(isolated_config):
    draft = make_draft()
    start(draft, _turn(session=None))
    write(draft, "one\n")
    finish(draft, _turn())

    (run,) = _store.load(draft).labels.agents.values()
    assert run["session"] == "s1"


def test_an_unjoined_turn_matches_no_session(isolated_config):
    draft = make_draft()
    start(draft, _turn(session=None))
    write(draft, "one\n")
    finish(draft, Run("codex", None, skill="survey-writer"))

    assert shares_of(draft) == (1, 0)


def test_joined_fills_in_only_its_own_turn(isolated_config):
    draft = make_draft()
    joined(draft, "t1", "s1")
    assert _store.read_open(draft) is None

    start(draft, _turn(session=None, turn="t2"))
    joined(draft, "t1", "s1")
    assert _store.read_open(draft)["session"] is None


def test_a_turn_finishes_by_its_own_id(isolated_config):
    draft = make_draft()
    start(draft, _turn(turn="t1"))
    write(draft, "one\n")
    finish(draft, _turn(turn="t2"))

    assert shares_of(draft) == (1, 0)


def test_waiting_save_is_recorded_before_a_finish(isolated_config):
    draft = make_draft("one\n")
    start(draft, SESSION)
    with saved(draft, b"one\n", b"one mine\n"):
        pass
    write(draft, "one mine two\n")
    finish(draft, SKILL)

    assert _authors(draft)[:2] == ["person", "person"]
    assert shares_of(draft) == (2, 1)
    assert list((_files.folder(draft) / "pending").iterdir()) == []


def test_drain_records_every_waiting_save_in_order(isolated_config):
    draft = make_draft("one\n")
    with saved(draft, b"one\n", b"one two\n"):
        pass
    with saved(draft, b"one two\n", b"one two three\n"):
        pass
    write(draft, "one two three\n")

    drain(str(draft))

    entries = _entries(draft)
    assert [entry["ops"] for entry in entries] == [
        [["i", "one"]],
        [["k", 1], ["i", "two"]],
        [["k", 2], ["i", "three"]],
    ]
    assert [entry.get("inferred") for entry in entries] == [True, None, None]


def test_a_save_that_arrives_while_recording_is_kept(isolated_config, monkeypatch):
    draft = make_draft("one\n")
    real = _record.commit

    def slow(*args):
        real(*args)
        monkeypatch.setattr(_record, "commit", real)
        with saved(draft, b"one two\n", b"one two three\n"):
            pass

    monkeypatch.setattr(_record, "commit", slow)
    with saved(draft, b"one\n", b"one two\n"):
        pass

    drain(str(draft))
    drain(str(draft))

    assert len(_entries(draft)) == 3


def test_drain_with_nothing_waiting_writes_nothing(isolated_config):
    draft = make_draft("one\n")

    drain(str(draft))

    assert _entries(draft) == []


def test_a_save_left_after_its_entry_is_not_recorded_twice(isolated_config, monkeypatch):
    draft = make_draft("one\n")
    with saved(draft, b"", b"one\n"):
        pass
    (waiting,) = (_files.folder(draft) / "pending").iterdir()
    raw = waiting.read_bytes()
    drain(str(draft))
    waiting.write_bytes(raw)

    drain(str(draft))
    drain(str(draft))

    assert len(_entries(draft)) == 1


def test_crlf_empty_and_deleted_drafts(isolated_config, notes):
    draft = make_draft("one\n\ntwo\n")
    person_step(draft)
    write(draft, "one\r\n\r\ntwo\r\n")
    start(draft, SESSION)
    assert len(_entries(draft)) == 1

    write(draft, "")
    finish(draft, SKILL)
    assert _authors(draft) == []

    start(draft, SESSION)
    draft.unlink()
    finish(draft, SKILL)
    at_snapshot(draft, None, ends_run=True)
    assert notes == []


def test_no_dossier_no_record(isolated_config, notes):
    draft = config.DRAFTS_DIR / "loose.md"
    draft.parent.mkdir(parents=True, exist_ok=True)
    write(draft, "one\n")

    start(draft, SESSION)
    finish(draft, SKILL)
    person_step(draft)
    with saved(draft, b"", b"one\n"):
        pass
    at_snapshot(draft, None, ends_run=True)

    assert not _files.folder(draft).exists()
    assert notes == []


def test_a_draft_outside_the_project_is_left_alone(isolated_config, tmp_path, notes):
    person_step(tmp_path / "elsewhere.md")

    assert notes == []


def test_a_failure_is_a_note(isolated_config, monkeypatch, notes):
    draft = make_draft("one\n")

    def broken(*_args):
        raise OSError("disk full")

    monkeypatch.setattr(_record, "commit", broken)
    person_step(draft)
    monkeypatch.setattr(_record, "write_atomically", broken)
    with saved(draft, b"", b"one\n"):
        pass

    assert notes == ["[warning] authorship of ch.md was not recorded: disk full"] * 2


def test_a_damaged_journal_is_a_note(isolated_config, notes):
    draft = make_draft("one\n")
    person_step(draft)
    _files.journal_path(draft).write_text(json.dumps({"v": 9, "kind": "x"}) + "\n")

    person_step(draft)

    assert "newer version of chitragupta" in notes[0]


def test_a_busy_journal_is_a_note(isolated_config, monkeypatch, notes):
    draft = make_draft("one\n")
    monkeypatch.setattr(_files, "WAIT_SECONDS", 0.0)

    with _files.locked(draft):
        person_step(draft)

    assert notes == [
        "[warning] authorship of ch.md was not recorded: another command is recording it"
    ]


WORDS = ("left", "right")

CHILD = """
import sys
from pathlib import Path
from chitragupta.core.draft.authorship import saved, drain
draft = Path(sys.argv[1])
for number in range(5):
    text = " ".join([sys.argv[2]] * (number + 1)) + "\\n"
    with saved(draft, b"", text.encode()):
        pass
    drain(str(draft))
"""


def test_two_processes_record_in_turn(isolated_config):
    draft = make_draft("one\n")
    person_step(draft)
    code = f"from chitragupta.core import config; from pathlib import Path\n{_moved()}\n{CHILD}"

    with ThreadPoolExecutor(2) as pool:
        done = list(pool.map(lambda word: run_python("-c", code, str(draft), word), WORDS))

    assert [child.returncode for child in done] == [0, 0], [child.stderr for child in done]
    entries = _entries(draft)
    assert len(entries) == 21
    assert len({entry["id"] for entry in entries}) == 21


def _moved():
    names = ("PROJECT_ROOT", "DRAFTS_DIR", "DOSSIERS_DIR")
    return "\n".join(f"config.{name} = Path({str(getattr(config, name))!r})" for name in names)


def test_a_failed_finish_closes_the_run(isolated_config, monkeypatch, notes):
    draft = make_draft("one\n")
    start(draft, SESSION)
    write(draft, "one two\n")
    with monkeypatch.context() as patched:
        patched.setattr(_files, "WAIT_SECONDS", 0.0)
        with _files.locked(draft):
            finish(draft, SKILL)
    write(draft, "one two three\n")

    finish(draft, SKILL)

    assert shares_of(draft) == (3, 0)
    assert len(notes) == 1


def test_a_failed_finish_leaves_another_sessions_run(isolated_config, monkeypatch, notes):
    draft = make_draft("one\n")
    start(draft, SESSION)
    monkeypatch.setattr(_record, "commit", _broken)
    write(draft, "one two\n")

    finish(draft, Run("codex", "s2"))

    assert _store.read_open(draft)["session"] == "s1"


def _broken(*_args):
    raise OSError("disk full")


@pytest.mark.parametrize(
    "change",
    [
        {"ops": [["m", 99]]},
        {"ops": [["k", "x"]]},
        {"ops": [["i", 5]]},
        {"removed": 3},
        {"by": {}},
        {"kind": "restore", "labels_of": "nowhere"},
    ],
)
def test_a_malformed_entry_is_a_note_here_and_a_refusal_in_a_report(isolated_config, notes, change):
    draft = make_draft("one\n")
    person_step(draft)
    path = _files.journal_path(draft)
    entry = json.loads(path.read_text(encoding="utf-8")) | change
    path.write_text(json.dumps(entry) + "\n", encoding="utf-8")
    (_files.folder(draft) / "labels.json").unlink()
    write(draft, "one two\n")

    person_step(draft)

    assert "damaged" in notes[0]
    with pytest.raises(_files.JournalRefused, match="damaged"):
        labelled(draft, [])


@pytest.mark.parametrize("raw", ["{", "{}", "[]"])
def test_an_unreadable_waiting_save_is_dropped_with_a_note(isolated_config, notes, raw):
    draft = make_draft("one\n")
    with saved(draft, b"one\n", b"one two\n"):
        pass
    (waiting,) = (_files.folder(draft) / "pending").iterdir()
    waiting.write_text(raw, encoding="utf-8")

    person_step(draft)

    assert not waiting.exists()
    assert len(_entries(draft)) == 1
    assert "could not be read" in notes[0]


def test_nothing_escapes_a_recording(isolated_config, monkeypatch, notes):
    draft = make_draft("one\n")

    def odd(*_args):
        raise RuntimeError("odd")

    monkeypatch.setattr(_record, "commit", odd)

    person_step(draft)

    assert notes == ["[warning] authorship of ch.md was not recorded: odd"]


def test_a_save_that_was_not_written_is_withdrawn(isolated_config):
    draft = make_draft("one\n")

    with pytest.raises(OSError, match="disk full"):
        with saved(draft, b"one\n", b"one two\n"):
            raise OSError("disk full")

    assert list((_files.folder(draft) / "pending").iterdir()) == []


def test_a_missing_head_is_written_again_while_the_text_is_known(isolated_config):
    first = "$$\nx = 1\n$$\n\none two\n"
    draft = make_draft(first)
    person_step(draft)
    write(draft, first.replace("x = 1", "x = 2"))
    person_step(draft)
    for name in ("head.md", "labels.json"):
        (_files.folder(draft) / name).unlink()

    start(draft, SESSION)
    write(draft, "one two\n\n$$\nx = 2\n$$\n")
    finish(draft, SKILL)

    assert shares_of(draft) == (3, 0)


def test_an_unreadable_head_is_written_again(isolated_config):
    draft = make_draft("one\n")
    person_step(draft)
    head = _files.folder(draft) / "head.md"
    head.write_bytes(b"\xff\xfe")

    person_step(draft)

    assert head.read_text(encoding="utf-8") == "one\n"
    assert len(_entries(draft)) == 1


def test_a_long_conversion_is_announced(isolated_config, monkeypatch, notes):
    draft = make_draft("one\n")
    old_checkpoint(draft, "start")
    write(draft, "one two\n")
    old_checkpoint(draft, "end")
    monkeypatch.setattr(_record, "MANY_SNAPSHOTS", 2)

    person_step(draft)

    assert notes == ["Working out who wrote ch.md from its 2 snapshots. This happens once."]


def test_a_save_landing_while_a_finish_records_another_is_the_persons(isolated_config, monkeypatch):
    draft = make_draft("one\n")
    start(draft, SESSION)
    with saved(draft, b"one\n", b"one mine\n"):
        write(draft, "one mine\n")
    real = _record._Recorder._take

    def interrupted(self, waiting):
        real(self, waiting)
        monkeypatch.setattr(_record._Recorder, "_take", real)
        with saved(draft, b"one mine\n", b"one mine again\n"):
            write(draft, "one mine again\n")

    monkeypatch.setattr(_record._Recorder, "_take", interrupted)

    finish(draft, SKILL)
    drain(str(draft))

    assert _authors(draft) == ["person"] * 3
    assert _shares_written(draft) == {"person"}


def _shares_written(draft):
    return set(_store.load(draft).labels.written)


def test_a_failed_finish_never_reopens_a_run_that_ended_meanwhile(
    isolated_config, monkeypatch, notes
):
    draft = make_draft("one\n")
    start(draft, SESSION)
    written = []
    monkeypatch.setattr(_record, "commit", _broken)
    monkeypatch.setattr(_record, "write_open", lambda *args: written.append(args))
    write(draft, "one two\n")

    finish(draft, Run("codex", "s2"))

    assert written == []
