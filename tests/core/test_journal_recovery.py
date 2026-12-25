import json
import os
import pathlib

import pytest

from chitragupta.core import _journal, _journal_recovery, config, events
from chitragupta.core._file_lock import held
from chitragupta.core._journal import Delete, Outcome, Write, journal_dir, recover, run
from chitragupta.core.refusals import Conflict

REAL_REPLACE = os.replace
REAL_WRITE = _journal._write_file
BOUNDARIES = ["intent", "stage-1", "stage-all", "commit", "place-1", "place-all"]


def _steps(folder):
    return [
        Write(folder / "a.md", b"new a"),
        Write(folder / "b.md", b"new b"),
        Write(folder / "fresh" / "deep" / "c.md", b"new c"),
        Delete(folder / "gone.md"),
    ]


def _ok(_path):
    pass


def _nothing():
    pass


def _crash():
    raise SystemExit("crashed")


def _live():
    return {
        path.relative_to(config.CONTENT_DIR).as_posix(): path.read_bytes()
        for path in config.CONTENT_DIR.rglob("*")
        if path.is_file() and ".journal" not in path.parts
    }


def _originals():
    return {"drafts/t/a.md": b"old a", "drafts/t/b.md": b"old b", "drafts/t/gone.md": b"doomed"}


def _placed():
    return {
        "drafts/t/a.md": b"new a",
        "drafts/t/b.md": b"new b",
        "drafts/t/fresh/deep/c.md": b"new c",
    }


def _journals():
    return sorted(path.name for path in journal_dir().iterdir() if path.name != ".lock")


def _staged_temps():
    return [path for path in config.CONTENT_DIR.rglob("*.jtmp") if path.parent != journal_dir()]


def _crash_at(monkeypatch, boundary):
    monkeypatch.setattr(_journal._Transaction, "roll_back", lambda self: None)
    if boundary == "intent":
        monkeypatch.setattr(_journal._Transaction, "stage", lambda self: _crash())
    elif boundary == "stage-1":

        def write(path, data):
            REAL_WRITE(path, data)
            if path.suffix == ".jtmp" and path.parent != journal_dir():
                _crash()

        monkeypatch.setattr(_journal, "_write_file", write)
    elif boundary == "commit":
        _after_replace(monkeypatch, lambda dst: dst.endswith(".committed.json"))
    elif boundary == "place-1":
        _after_replace(monkeypatch, lambda dst: dst.endswith("a.md"))
    elif boundary == "place-all":
        monkeypatch.setattr(_journal._Transaction, "finish", lambda self, outcome: _crash())


def _after_replace(monkeypatch, when):
    def replace(src, dst):
        REAL_REPLACE(src, dst)
        if when(str(dst)):
            _crash()

    monkeypatch.setattr(os, "replace", replace)


def _abandon(folder, monkeypatch, boundary, txid="tx", steps=None):
    with monkeypatch.context() as patched:
        _crash_at(patched, boundary)
        before_commit = _crash if boundary == "stage-all" else _nothing
        with pytest.raises(SystemExit):
            run(txid, "The carry", steps or _steps(folder), guard=_ok, before_commit=before_commit)


@pytest.mark.parametrize("boundary", BOUNDARIES)
def test_crash_after_each_step_recovers_to_all_or_nothing(journal_files, monkeypatch, boundary):
    _abandon(journal_files, monkeypatch, boundary)
    assert _journals()
    found = recover()
    assert [txid for txid, _ in found] == ["tx"]
    if BOUNDARIES.index(boundary) < BOUNDARIES.index("commit"):
        assert _live() == _originals()
        assert not (journal_files / "fresh").exists()
    else:
        assert _live() == _placed()
    assert found[0][1] == Outcome(overwritten=[], unplaced=[])
    assert list(config.CONTENT_DIR.rglob("*.jtmp")) == []
    assert _journals() == []


def test_recovery_twice_is_a_no_op(journal_files, monkeypatch):
    _abandon(journal_files, monkeypatch, "place-1")
    recover()
    assert recover() == []
    assert _live() == _placed()
    assert _journals() == []


def test_a_destination_edited_before_its_temp_is_placed_is_overwritten_and_named(
    journal_files, monkeypatch
):
    _abandon(journal_files, monkeypatch, "commit")
    (journal_files / "a.md").write_bytes(b"edited")
    assert recover() == [("tx", Outcome(overwritten=["content/drafts/t/a.md"], unplaced=[]))]
    assert _live() == _placed()


def test_a_destination_edited_after_it_was_placed_is_left_alone_and_named(
    journal_files, monkeypatch
):
    _abandon(journal_files, monkeypatch, "place-1")
    (journal_files / "a.md").write_bytes(b"edited")
    changed = {"path": "content/drafts/t/a.md", "reason": "changed after it was placed"}
    assert recover() == [("tx", Outcome(overwritten=[], unplaced=[changed]))]
    assert _live() == {**_placed(), "drafts/t/a.md": b"edited"}
    assert _journals() == []


def test_a_file_put_back_to_its_old_bytes_after_it_was_placed_is_left_alone_and_named(
    journal_files, monkeypatch
):
    _abandon(journal_files, monkeypatch, "place-1")
    (journal_files / "a.md").write_bytes(b"old a")
    changed = {"path": "content/drafts/t/a.md", "reason": "changed after it was placed"}
    assert recover() == [("tx", Outcome(overwritten=[], unplaced=[changed]))]
    assert _live() == {**_placed(), "drafts/t/a.md": b"old a"}


def test_a_deleted_file_recreated_after_the_delete_is_left_alone_and_named(
    journal_files, monkeypatch
):
    with monkeypatch.context() as patched:
        patched.setattr(_journal._Transaction, "finish", lambda self, outcome: _crash())
        with pytest.raises(SystemExit):
            run("tx", "The carry", _steps(journal_files), guard=_ok, before_commit=_nothing)
    (journal_files / "gone.md").write_bytes(b"mine")
    changed = {"path": "content/drafts/t/gone.md", "reason": "changed after it was placed"}
    assert recover() == [("tx", Outcome(overwritten=[], unplaced=[changed]))]
    assert _live() == {**_placed(), "drafts/t/gone.md": b"mine"}
    assert _journals() == []


def test_a_live_journal_is_not_touched(journal_files, monkeypatch):
    _abandon(journal_files, monkeypatch, "commit")
    before = _live()
    with held(journal_dir() / "tx.lock"):
        assert recover() == []
    assert _journals() == ["tx.committed.json", "tx.lock"]
    assert _live() == before


def test_an_unreadable_pending_journal_is_cleaned_by_temp_names(journal_files, monkeypatch):
    _abandon(journal_files, monkeypatch, "stage-all")
    (journal_dir() / "tx.pending.json").write_text("{trunc", encoding="utf-8")
    (journal_dir() / ".tx.pending.json.tx.jtmp").write_text("{", encoding="utf-8")
    (journal_files / ".a.md.other.jtmp").write_bytes(b"someone else's")
    assert recover() == [("tx", Outcome(overwritten=[], unplaced=[]))]
    assert list(config.CONTENT_DIR.rglob("*.tx.jtmp")) == []
    assert (journal_files / ".a.md.other.jtmp").exists()
    assert _live() == {**_originals(), "drafts/t/.a.md.other.jtmp": b"someone else's"}
    assert _journals() == []


@pytest.mark.parametrize(
    "body", ["{trunc", '{"steps": [{"op": "write"}]}', '{"steps": [{"op": "move", "path": "x"}]}']
)
def test_an_unreadable_committed_journal_is_kept_and_reported(journal_files, monkeypatch, body):
    _abandon(journal_files, monkeypatch, "commit")
    (journal_dir() / "tx.committed.json").write_text(body, encoding="utf-8")
    before = _live()
    unread = {"path": "content/.journal/tx.committed.json", "reason": "unreadable"}
    assert recover() == [("tx", Outcome(overwritten=[], unplaced=[unread]))]
    assert (journal_dir() / "tx.committed.json").read_text(encoding="utf-8") == body
    assert _live() == before


def test_recover_only_touches_journals_naming_those_paths(journal_files, monkeypatch):
    _abandon(journal_files, monkeypatch, "commit", "one", [Write(journal_files / "a.md", b"new a")])
    _abandon(journal_files, monkeypatch, "commit", "two", [Write(journal_files / "b.md", b"new b")])
    assert recover(only=[journal_files / "b.md"]) == [("two", Outcome(overwritten=[], unplaced=[]))]
    assert _journals() == ["one.committed.json"]
    assert (journal_files / "a.md").read_bytes() == b"old a"
    assert (journal_files / "b.md").read_bytes() == b"new b"


def test_recover_without_a_journal_folder_creates_nothing(journal_project):
    assert recover() == []
    assert not journal_dir().exists()


def test_recover_while_another_holds_the_journal_lock_does_nothing(journal_files, monkeypatch):
    _abandon(journal_files, monkeypatch, "commit")
    with held(journal_dir() / ".lock"):
        assert recover() == []
    assert _journals() == ["tx.committed.json"]


def test_a_lone_lock_is_deleted_unless_held(journal_files):
    journal_dir().mkdir()
    (journal_dir() / "dead.lock").write_bytes(b"")
    (journal_dir() / "live.lock").write_bytes(b"")
    with held(journal_dir() / "live.lock"):
        assert recover() == []
        assert _journals() == ["live.lock"]
    assert recover(only=[journal_files / "a.md"]) == []
    assert _journals() == ["live.lock"]


def test_a_committed_journal_that_still_cannot_be_placed_is_kept(journal_files, monkeypatch):
    _abandon(journal_files, monkeypatch, "commit")

    def replace(src, dst):
        if pathlib.Path(dst) == journal_files / "b.md":
            raise OSError("locked")
        REAL_REPLACE(src, dst)

    monkeypatch.setattr(os, "replace", replace)
    found = recover()
    assert found == [
        (
            "tx",
            Outcome(
                overwritten=[], unplaced=[{"path": "content/drafts/t/b.md", "reason": "locked"}]
            ),
        )
    ]
    assert _journals() == ["tx.committed.json"]


def test_a_pending_journal_that_cannot_be_cleaned_is_kept(journal_files, monkeypatch):
    _abandon(journal_files, monkeypatch, "stage-all")
    real_unlink = pathlib.Path.unlink

    def unlink(path, missing_ok=False):
        if path.name == ".b.md.tx.jtmp":
            raise PermissionError("read-only")
        real_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(pathlib.Path, "unlink", unlink)
    assert recover() == []
    assert _journals() == ["tx.pending.json"]


def test_a_pending_journal_never_reaches_outside_the_content_folder(journal_files, journal_project):
    outside = config.PROJECT_ROOT / "keep"
    outside.mkdir()
    (config.PROJECT_ROOT / ".x.md.tx.jtmp").write_bytes(b"not ours")
    journal_dir().mkdir()
    body = '{"steps": [{"op": "write", "path": "x.md"}], "made": ["keep"]}'
    (journal_dir() / "tx.pending.json").write_text(body, encoding="utf-8")
    assert recover() == []
    assert outside.is_dir()
    assert (config.PROJECT_ROOT / ".x.md.tx.jtmp").exists()
    assert _journals() == ["tx.pending.json"]


def test_a_made_folder_holding_files_is_kept(journal_files, monkeypatch):
    _abandon(journal_files, monkeypatch, "stage-all")
    (journal_files / "fresh" / "mine.md").write_bytes(b"mine")
    recover()
    assert (journal_files / "fresh" / "mine.md").exists()
    assert not (journal_files / "fresh" / "deep").exists()


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_temps_behind_a_symlinked_drafts_folder_are_found(journal_files, monkeypatch, tmp_path):
    disk = tmp_path / "disk"
    (config.CONTENT_DIR / "drafts").rename(disk)
    (config.CONTENT_DIR / "drafts").symlink_to(disk, target_is_directory=True)
    _abandon(journal_files, monkeypatch, "stage-all")
    (journal_dir() / "tx.pending.json").write_text("{trunc", encoding="utf-8")
    recover()
    assert list(disk.rglob("*.jtmp")) == []


def test_a_carry_finishes_an_abandoned_journal_on_its_paths_first(journal_files, monkeypatch):
    _abandon(journal_files, monkeypatch, "commit", "old", [Write(journal_files / "a.md", b"older")])
    assert (
        run("tx", "The carry", _steps(journal_files), guard=_ok, before_commit=_nothing)
        == Outcome()
    )
    assert _live() == _placed()
    assert _journals() == []


def test_a_carry_is_refused_while_an_abandoned_journal_on_its_paths_is_unfinished(
    journal_files, monkeypatch
):
    _abandon(journal_files, monkeypatch, "commit", "old", [Write(journal_files / "a.md", b"older")])
    (journal_dir() / "old.committed.json").write_text(
        '{"steps": [{"op": "write", "path": "content/drafts/t/a.md"}]}', encoding="utf-8"
    )
    with pytest.raises(Conflict) as raised:
        run("tx", "The carry", _steps(journal_files), guard=_ok, before_commit=_nothing)
    assert str(raised.value) == (
        "The carry was refused: transaction old is unfinished on content/drafts/t/a.md and "
        "recovery could not finish it. Check those files, then remove "
        "content/.journal/old.committed.json to go on. Nothing was changed."
    )
    assert raised.value.http_status == 409
    assert _staged_temps() == [journal_files / ".a.md.old.jtmp"]
    assert _journals() == ["old.committed.json"]


def _listed_as(monkeypatch, name):
    monkeypatch.setattr(
        _journal_recovery, "_journals", lambda: iter([("tx", journal_dir() / name)])
    )


def test_a_journal_committed_after_it_was_listed_pending_is_rolled_forward(
    journal_files, monkeypatch
):
    _abandon(journal_files, monkeypatch, "commit")
    _listed_as(monkeypatch, "tx.pending.json")
    assert recover() == [("tx", Outcome(overwritten=[], unplaced=[]))]
    assert _live() == _placed()
    assert _journals() == []


@pytest.mark.parametrize("name", ["tx.committed.json", "tx.pending.json"])
def test_a_journal_finished_after_it_was_listed_is_left_alone(journal_files, monkeypatch, name):
    _listed_as(monkeypatch, name)
    journal_dir().mkdir()
    (journal_files / ".a.md.tx.jtmp").write_bytes(b"not staged by a pending journal")
    assert recover() == []
    assert (journal_files / ".a.md.tx.jtmp").exists()
    assert _live() == {**_originals(), "drafts/t/.a.md.tx.jtmp": b"not staged by a pending journal"}


def test_a_journal_vanishing_while_read_is_not_reported(journal_files, monkeypatch):
    for boundary, name in (("commit", "tx.committed.json"), ("stage-all", "tx.pending.json")):
        _abandon(journal_files, monkeypatch, boundary)
        real_body = _journal_recovery._body

        def body(journal, real_body=real_body):
            journal.unlink()
            return real_body(journal)

        with monkeypatch.context() as patched:
            patched.setattr(_journal_recovery, "_body", body)
            assert recover() == []
        assert _journals() == []
        for temp in _staged_temps():
            temp.unlink()


def test_a_journal_named_with_a_dot_is_not_recovered(journal_files):
    journal_dir().mkdir()
    (journal_dir() / "a.b.pending.json").write_text("{trunc", encoding="utf-8")
    (journal_dir() / "a.b.lock").write_bytes(b"")
    (journal_files / ".x.md.b.jtmp").write_bytes(b"kept")
    assert recover() == []
    assert _journals() == ["a.b.lock", "a.b.pending.json"]
    assert (journal_files / ".x.md.b.jtmp").exists()


@pytest.mark.parametrize("txid", ["a.b", "", "x/y", "tx "])
def test_a_transaction_id_outside_letters_digits_dash_underscore_is_a_value_error(
    journal_files, txid
):
    with pytest.raises(ValueError, match="not a transaction id"):
        run(txid, "The carry", _steps(journal_files), guard=_ok, before_commit=_nothing)
    assert not journal_dir().exists()


def test_a_pending_journal_naming_a_nul_path_is_kept_and_recovery_goes_on(
    journal_files, monkeypatch
):
    _abandon(
        journal_files, monkeypatch, "commit", "good", [Write(journal_files / "a.md", b"new a")]
    )
    body = {"steps": [{"op": "write", "path": "content/drafts/t/x\u0000.md"}]}
    (journal_dir() / "bad.pending.json").write_text(json.dumps(body), encoding="utf-8")
    assert recover() == [("good", Outcome(overwritten=[], unplaced=[]))]
    assert _journals() == ["bad.pending.json"]
    assert (journal_files / "a.md").read_bytes() == b"new a"


def _carried_over(folder, before_commit=_nothing):
    notes = []
    with events.sink(lambda event: notes.append(event["text"])):
        run(
            "next",
            "The carry",
            [Write(folder / "b.md", b"newer b")],
            guard=_ok,
            before_commit=before_commit,
        )
    return notes


def test_a_run_names_what_recovery_found_in_the_journal_it_finished(journal_files, monkeypatch):
    _abandon(journal_files, monkeypatch, "place-1")
    (journal_files / "a.md").write_bytes(b"mine")
    (journal_files / "b.md").write_bytes(b"edited")
    assert _carried_over(journal_files) == [
        "[warning] Carry, Undo or rollback tx was finished over an edit made since to "
        "content/drafts/t/b.md.",
        "[warning] Carry, Undo or rollback tx was finished, leaving alone content/drafts/t/a.md: "
        "changed after it was placed.",
    ]


def test_a_run_that_recovers_a_journal_with_nothing_to_tell_says_nothing(
    journal_files, monkeypatch
):
    _abandon(journal_files, monkeypatch, "place-1")
    assert _carried_over(journal_files) == []


def test_a_refused_run_names_what_recovery_found_in_the_refusal(journal_files, monkeypatch):
    def stale():
        raise Conflict("Plan it again.")

    _abandon(journal_files, monkeypatch, "place-1")
    (journal_files / "a.md").write_bytes(b"mine")
    with pytest.raises(Conflict) as raised:
        _carried_over(journal_files, stale)
    assert str(raised.value) == (
        "Plan it again. Carry, Undo or rollback tx was finished, leaving alone "
        "content/drafts/t/a.md: "
        "changed after it was placed."
    )


def test_an_interrupted_run_still_notes_what_recovery_found(journal_files, monkeypatch):
    _abandon(journal_files, monkeypatch, "place-1")
    (journal_files / "a.md").write_bytes(b"mine")
    notes = []
    with (
        events.sink(lambda event: notes.append(event["text"])),
        pytest.raises(SystemExit),
    ):
        run(
            "next",
            "The carry",
            [Write(journal_files / "b.md", b"newer b")],
            guard=_ok,
            before_commit=_crash,
        )
    assert len(notes) == 1
