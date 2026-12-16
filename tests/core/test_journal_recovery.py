import os
import pathlib

import pytest

from chitragupta.core import _journal, config
from chitragupta.core._file_lock import held
from chitragupta.core._journal import Delete, Outcome, Write, journal_dir, recover, run
from chitragupta.core.refusals import Conflict

REAL_REPLACE = os.replace
REAL_WRITE = _journal._write_file
BOUNDARIES = ["intent", "stage-1", "stage-all", "commit", "place-1", "place-all"]


@pytest.fixture
def project(journal_project):
    return journal_project


@pytest.fixture
def files(journal_files):
    return journal_files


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
def test_crash_after_each_step_recovers_to_all_or_nothing(files, monkeypatch, boundary):
    _abandon(files, monkeypatch, boundary)
    assert _journals()
    found = recover()
    assert [txid for txid, _ in found] == ["tx"]
    if BOUNDARIES.index(boundary) < BOUNDARIES.index("commit"):
        assert _live() == _originals()
        assert not (files / "fresh").exists()
    else:
        assert _live() == _placed()
    assert found[0][1] == Outcome(overwritten=[], unplaced=[])
    assert list(config.CONTENT_DIR.rglob("*.jtmp")) == []
    assert _journals() == []


def test_recovery_twice_is_a_no_op(files, monkeypatch):
    _abandon(files, monkeypatch, "place-1")
    recover()
    assert recover() == []
    assert _live() == _placed()
    assert _journals() == []


def test_a_destination_edited_before_its_temp_is_placed_is_overwritten_and_named(
    files, monkeypatch
):
    _abandon(files, monkeypatch, "commit")
    (files / "a.md").write_bytes(b"edited")
    assert recover() == [("tx", Outcome(overwritten=["content/drafts/t/a.md"], unplaced=[]))]
    assert _live() == _placed()


def test_a_destination_edited_after_it_was_placed_is_left_alone(files, monkeypatch):
    _abandon(files, monkeypatch, "place-1")
    (files / "a.md").write_bytes(b"edited")
    assert recover() == [("tx", Outcome(overwritten=[], unplaced=[]))]
    assert _live() == {**_placed(), "drafts/t/a.md": b"edited"}


def test_a_live_journal_is_not_touched(files, monkeypatch):
    _abandon(files, monkeypatch, "commit")
    before = _live()
    with held(journal_dir() / "tx.lock"):
        assert recover() == []
    assert _journals() == ["tx.committed.json", "tx.lock"]
    assert _live() == before


def test_an_unreadable_pending_journal_is_cleaned_by_temp_names(files, monkeypatch):
    _abandon(files, monkeypatch, "stage-all")
    (journal_dir() / "tx.pending.json").write_text("{trunc", encoding="utf-8")
    (journal_dir() / ".tx.pending.json.tx.jtmp").write_text("{", encoding="utf-8")
    (files / ".a.md.other.jtmp").write_bytes(b"someone else's")
    assert recover() == [("tx", Outcome(overwritten=[], unplaced=[]))]
    assert list(config.CONTENT_DIR.rglob("*.tx.jtmp")) == []
    assert (files / ".a.md.other.jtmp").exists()
    assert _live() == {**_originals(), "drafts/t/.a.md.other.jtmp": b"someone else's"}
    assert _journals() == []


@pytest.mark.parametrize(
    "body", ["{trunc", '{"steps": [{"op": "write"}]}', '{"steps": [{"op": "move", "path": "x"}]}']
)
def test_an_unreadable_committed_journal_is_kept_and_reported(files, monkeypatch, body):
    _abandon(files, monkeypatch, "commit")
    (journal_dir() / "tx.committed.json").write_text(body, encoding="utf-8")
    before = _live()
    unread = {"path": "content/.journal/tx.committed.json", "reason": "unreadable"}
    assert recover() == [("tx", Outcome(overwritten=[], unplaced=[unread]))]
    assert (journal_dir() / "tx.committed.json").read_text(encoding="utf-8") == body
    assert _live() == before


def test_recover_only_touches_journals_naming_those_paths(files, monkeypatch):
    _abandon(files, monkeypatch, "commit", "one", [Write(files / "a.md", b"new a")])
    _abandon(files, monkeypatch, "commit", "two", [Write(files / "b.md", b"new b")])
    assert recover(only=[files / "b.md"]) == [("two", Outcome(overwritten=[], unplaced=[]))]
    assert _journals() == ["one.committed.json"]
    assert (files / "a.md").read_bytes() == b"old a"
    assert (files / "b.md").read_bytes() == b"new b"


def test_recover_without_a_journal_folder_creates_nothing(project):
    assert recover() == []
    assert not journal_dir().exists()


def test_recover_while_another_holds_the_journal_lock_does_nothing(files, monkeypatch):
    _abandon(files, monkeypatch, "commit")
    with held(journal_dir() / ".lock"):
        assert recover() == []
    assert _journals() == ["tx.committed.json"]


def test_a_lone_lock_is_deleted_unless_held(files):
    journal_dir().mkdir()
    (journal_dir() / "dead.lock").write_bytes(b"")
    (journal_dir() / "live.lock").write_bytes(b"")
    with held(journal_dir() / "live.lock"):
        assert recover() == []
        assert _journals() == ["live.lock"]
    assert recover(only=[files / "a.md"]) == []
    assert _journals() == ["live.lock"]


def test_a_committed_journal_that_still_cannot_be_placed_is_kept(files, monkeypatch):
    _abandon(files, monkeypatch, "commit")

    def replace(src, dst):
        if pathlib.Path(dst) == files / "b.md":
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


def test_a_pending_journal_that_cannot_be_cleaned_is_kept(files, monkeypatch):
    _abandon(files, monkeypatch, "stage-all")
    real_unlink = pathlib.Path.unlink

    def unlink(path, missing_ok=False):
        if path.name == ".b.md.tx.jtmp":
            raise PermissionError("read-only")
        real_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(pathlib.Path, "unlink", unlink)
    assert recover() == []
    assert _journals() == ["tx.pending.json"]


def test_a_pending_journal_never_reaches_outside_the_content_folder(files, project):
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


def test_a_made_folder_holding_files_is_kept(files, monkeypatch):
    _abandon(files, monkeypatch, "stage-all")
    (files / "fresh" / "mine.md").write_bytes(b"mine")
    recover()
    assert (files / "fresh" / "mine.md").exists()
    assert not (files / "fresh" / "deep").exists()


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_temps_behind_a_symlinked_drafts_folder_are_found(files, monkeypatch, tmp_path):
    disk = tmp_path / "disk"
    (config.CONTENT_DIR / "drafts").rename(disk)
    (config.CONTENT_DIR / "drafts").symlink_to(disk, target_is_directory=True)
    _abandon(files, monkeypatch, "stage-all")
    (journal_dir() / "tx.pending.json").write_text("{trunc", encoding="utf-8")
    recover()
    assert list(disk.rglob("*.jtmp")) == []


def test_a_carry_finishes_an_abandoned_journal_on_its_paths_first(files, monkeypatch):
    _abandon(files, monkeypatch, "commit", "old", [Write(files / "a.md", b"older")])
    assert run("tx", "The carry", _steps(files), guard=_ok, before_commit=_nothing) == Outcome()
    assert _live() == _placed()
    assert _journals() == []


def test_a_carry_is_refused_while_an_abandoned_journal_on_its_paths_is_unfinished(
    files, monkeypatch
):
    _abandon(files, monkeypatch, "commit", "old", [Write(files / "a.md", b"older")])
    (journal_dir() / "old.committed.json").write_text(
        '{"steps": [{"op": "write", "path": "content/drafts/t/a.md"}]}', encoding="utf-8"
    )
    with pytest.raises(Conflict, match="transaction old is unfinished") as raised:
        run("tx", "The carry", _steps(files), guard=_ok, before_commit=_nothing)
    assert raised.value.http_status == 409
    assert _staged_temps() == [files / ".a.md.old.jtmp"]
    assert _journals() == ["old.committed.json"]
