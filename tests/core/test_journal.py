import contextlib
import json
import os
import pathlib
import signal
import sys
import threading
import types

import pytest

from chitragupta.core import _journal, config
from chitragupta.core._file_lock import held
from chitragupta.core._journal import (
    Delete,
    NotWritten,
    Outcome,
    Write,
    journal_dir,
    paths_in_flight,
    run,
)
from chitragupta.core.refusals import Conflict, Refusal

REAL_REPLACE = os.replace
REAL_WRITE = _journal._write_file


@pytest.fixture
def project(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    config.CONTENT_DIR.mkdir()
    return config.CONTENT_DIR


@pytest.fixture
def files(project):
    folder = project / "drafts" / "t"
    folder.mkdir(parents=True)
    for name, body in (("a.md", b"old a"), ("b.md", b"old b"), ("gone.md", b"doomed")):
        (folder / name).write_bytes(body)
    return folder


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


def _carry(folder, **kwargs):
    options = {"guard": _ok, "before_commit": _nothing, **kwargs}
    return run("tx", "The carry", _steps(folder), **options)


def _live():
    return {
        path.relative_to(config.CONTENT_DIR).as_posix(): path.read_bytes()
        for path in config.CONTENT_DIR.rglob("*")
        if path.is_file() and ".journal" not in path.parts
    }


def _placed():
    return {
        "drafts/t/a.md": b"new a",
        "drafts/t/b.md": b"new b",
        "drafts/t/fresh/deep/c.md": b"new c",
    }


def _clean():
    assert list(config.CONTENT_DIR.rglob("*.jtmp")) == []
    assert sorted(path.name for path in journal_dir().iterdir()) == [".lock"]


def _journal_naming(name, paths):
    steps = [{"op": "write", "path": f"content/{path}"} for path in paths]
    journal_dir().mkdir(exist_ok=True)
    (journal_dir() / name).write_text(json.dumps({"steps": steps}), encoding="utf-8")


def _failing_replace(monkeypatch, target, times):
    left = [times]

    def replace(src, dst):
        if pathlib.Path(dst) == target and left[0]:
            left[0] -= 1
            raise OSError("locked")
        REAL_REPLACE(src, dst)

    monkeypatch.setattr(os, "replace", replace)


def _on_commit(monkeypatch, then):
    def replace(src, dst):
        REAL_REPLACE(src, dst)
        if str(dst).endswith(".committed.json"):
            then()

    monkeypatch.setattr(os, "replace", replace)


def test_a_transaction_places_every_write_and_delete_in_order(files):
    outcome = _carry(files)
    assert outcome == Outcome(overwritten=[], unplaced=[])
    assert _live() == _placed()
    _clean()


def test_an_oserror_while_staging_deletes_temps_and_raises_not_written(files, monkeypatch):
    before = _live()
    staged = []

    def write(path, data):
        if path.suffix == ".jtmp" and path.parent != journal_dir():
            staged.append(path)
            if len(staged) == 3:
                raise OSError("disk full")
        REAL_WRITE(path, data)

    monkeypatch.setattr(_journal, "_write_file", write)
    with pytest.raises(NotWritten, match="disk full") as raised:
        _carry(files)
    assert str(raised.value) == (
        "The carry failed before anything was written: disk full. Nothing was changed."
    )
    assert (raised.value.REASON, raised.value.http_status, raised.value.exit_code) == (
        "not_written",
        500,
        1,
    )
    assert _live() == before
    assert not (files / "fresh").exists()
    _clean()


def test_a_refusal_from_before_commit_leaves_nothing(files):
    before = _live()
    refusal = Conflict("someone else got there")

    def before_commit():
        raise refusal

    with pytest.raises(Conflict) as raised:
        _carry(files, before_commit=before_commit)
    assert raised.value is refusal
    assert _live() == before
    assert not (files / "fresh").exists()
    _clean()


def test_an_interrupt_before_the_commit_leaves_nothing(files):
    before = _live()

    def before_commit():
        raise KeyboardInterrupt

    with pytest.raises(KeyboardInterrupt):
        _carry(files, before_commit=before_commit)
    assert _live() == before
    _clean()


def test_a_guard_refusal_at_intent_writes_nothing(files):
    before = _live()
    seen = []

    def guard(path):
        seen.append(path)
        if path.name == "gone.md":
            raise Refusal("outside the draft")

    with pytest.raises(Refusal, match="outside the draft"):
        _carry(files, guard=guard)
    assert [path.name for path in seen] == ["a.md", "b.md", "c.md", "gone.md"]
    assert _live() == before
    _clean()


def test_a_destination_changed_before_the_commit_is_refused(files):
    def before_commit():
        (files / "b.md").write_bytes(b"edited")

    with pytest.raises(Conflict, match="drafts/t/b.md changed"):
        _carry(files, before_commit=before_commit)
    assert (files / "a.md").read_bytes() == b"old a"
    assert (files / "b.md").read_bytes() == b"edited"
    _clean()


def test_a_failure_after_commit_retries_once_then_reports_unplaced(files, monkeypatch):
    _failing_replace(monkeypatch, files / "b.md", 2)
    outcome = _carry(files)
    assert outcome.unplaced == [{"path": "content/drafts/t/b.md", "reason": "locked"}]
    assert outcome.overwritten == []
    assert (journal_dir() / "tx.committed.json").exists()
    assert _live() == {**_placed(), "drafts/t/b.md": b"old b", "drafts/t/.b.md.tx.jtmp": b"new b"}


def test_a_placement_failing_once_is_retried(files, monkeypatch):
    _failing_replace(monkeypatch, files / "b.md", 1)
    assert _carry(files) == Outcome(overwritten=[], unplaced=[])
    assert _live() == _placed()
    _clean()


def test_a_destination_edited_after_the_commit_is_overwritten_and_named(files, monkeypatch):
    def edit():
        (files / "a.md").write_bytes(b"edited")
        (files / "gone.md").write_bytes(b"edited too")

    _on_commit(monkeypatch, edit)
    outcome = _carry(files)
    assert outcome.overwritten == ["content/drafts/t/a.md", "content/drafts/t/gone.md"]
    assert _live() == _placed()
    _clean()


def test_a_step_already_done_after_the_commit_is_left_alone(files, monkeypatch):
    def edit():
        (files / ".b.md.tx.jtmp").unlink()
        (files / "b.md").write_bytes(b"edited by hand")
        (files / "gone.md").unlink()

    _on_commit(monkeypatch, edit)
    assert _carry(files) == Outcome(overwritten=[], unplaced=[])
    assert _live() == {**_placed(), "drafts/t/b.md": b"edited by hand"}
    _clean()


def test_a_live_transaction_on_the_same_path_is_refused_409(files):
    before = _live()
    _journal_naming("other.committed.json", ["drafts/t/b.md"])
    with held(journal_dir() / "other.lock"):
        with pytest.raises(Conflict, match="other") as raised:
            _carry(files)
    assert raised.value.http_status == 409
    assert _live() == before
    assert list(config.CONTENT_DIR.rglob("*.jtmp")) == []
    assert not (journal_dir() / "tx.pending.json").exists()


def test_an_abandoned_or_unrelated_journal_does_not_refuse(files):
    _journal_naming("dead.pending.json", ["drafts/t/a.md"])
    _journal_naming("elsewhere.committed.json", ["drafts/u/x.md"])
    with held(journal_dir() / "elsewhere.lock"):
        assert _carry(files) == Outcome(overwritten=[], unplaced=[])
    assert _live() == _placed()


@pytest.mark.parametrize("lock", [".lock", "tx.lock"])
def test_a_busy_journal_lock_is_refused_409(files, lock):
    before = _live()
    with held(journal_dir() / lock):
        with pytest.raises(Conflict, match=lock):
            _carry(files)
        assert (journal_dir() / lock).exists()
    assert _live() == before


def test_a_failing_roll_back_keeps_the_pending_journal(files, monkeypatch):
    real_unlink = pathlib.Path.unlink

    def unlink(path, missing_ok=False):
        if path.suffix == ".jtmp":
            raise OSError("read-only")
        real_unlink(path, missing_ok=missing_ok)

    def before_commit():
        raise OSError("disk full")

    monkeypatch.setattr(pathlib.Path, "unlink", unlink)
    with pytest.raises(NotWritten, match="disk full"):
        _carry(files, before_commit=before_commit)
    assert (journal_dir() / "tx.pending.json").exists()


def test_keyboard_interrupt_while_placing_is_deferred_until_placed(files, monkeypatch):
    def replace(src, dst):
        if str(src).endswith(".jtmp") and pathlib.Path(src).parent != journal_dir():
            signal.raise_signal(signal.SIGINT)
        REAL_REPLACE(src, dst)

    monkeypatch.setattr(os, "replace", replace)
    with pytest.raises(KeyboardInterrupt):
        _carry(files)
    assert _live() == _placed()
    _clean()


@pytest.mark.skipif(sys.platform == "win32", reason="SIGUSR1 stands in for SIGBREAK")
def test_ctrl_break_while_placing_is_deferred_too(files, monkeypatch):
    monkeypatch.setattr(signal, "SIGBREAK", signal.SIGUSR1, raising=False)

    def replace(src, dst):
        if str(src).endswith(".jtmp") and pathlib.Path(src).parent != journal_dir():
            signal.raise_signal(signal.SIGUSR1)
        REAL_REPLACE(src, dst)

    monkeypatch.setattr(os, "replace", replace)
    ignored = signal.signal(signal.SIGUSR1, signal.SIG_IGN)
    try:
        with pytest.raises(KeyboardInterrupt):
            _carry(files)
    finally:
        signal.signal(signal.SIGUSR1, ignored)
    assert _live() == _placed()


def test_a_transaction_off_the_main_thread_places_everything(files):
    found = []
    worker = threading.Thread(target=lambda: found.append(_carry(files)))
    worker.start()
    worker.join()
    assert found == [Outcome(overwritten=[], unplaced=[])]
    assert _live() == _placed()


def test_paths_in_flight_names_the_journal_holding_a_path(files):
    _journal_naming("x.pending.json", ["drafts/t/a.md"])
    _journal_naming("y.committed.json", ["drafts/t/b.md"])
    (journal_dir() / "z.pending.json").write_text("{trunc", encoding="utf-8")
    (journal_dir() / "notes.txt").write_text("not a journal", encoding="utf-8")
    listed = sorted(journal_dir().iterdir())
    assert paths_in_flight([files / "a.md"]) == ["x"]
    assert paths_in_flight([files / "b.md", files / "a.md"]) == ["x", "y"]
    assert paths_in_flight([files / "gone.md"]) == []
    assert sorted(journal_dir().iterdir()) == listed


def test_paths_in_flight_without_a_journal_folder_is_empty(files):
    assert paths_in_flight([files / "a.md"]) == []
    assert not journal_dir().exists()


def test_a_folder_is_not_synced_on_windows(tmp_path, monkeypatch):
    def refuse(*_args):
        raise AssertionError("opened")

    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setattr(os, "open", refuse)
    _journal._sync_folder(tmp_path)


def test_a_failing_fsync_after_the_commit_still_places_everything(files, monkeypatch):
    real_sync = _journal._sync_folder

    def sync(folder):
        if folder == journal_dir() and (journal_dir() / "tx.committed.json").exists():
            raise OSError("fsync failed")
        real_sync(folder)

    monkeypatch.setattr(_journal, "_sync_folder", sync)
    assert _carry(files) == Outcome(overwritten=[], unplaced=[])
    assert _live() == _placed()
    _clean()


def test_an_interrupt_right_after_the_commit_is_deferred_until_placed(files, monkeypatch):
    _on_commit(monkeypatch, lambda: signal.raise_signal(signal.SIGINT))
    with pytest.raises(KeyboardInterrupt):
        _carry(files)
    assert _live() == _placed()
    _clean()


def test_a_failing_commit_rename_rolls_back(files, monkeypatch):
    before = _live()

    def replace(src, dst):
        if str(dst).endswith(".committed.json"):
            raise OSError("rename failed")
        REAL_REPLACE(src, dst)

    monkeypatch.setattr(os, "replace", replace)
    with pytest.raises(NotWritten, match="rename failed"):
        _carry(files)
    assert _live() == before
    _clean()


def test_made_folders_and_a_new_journal_folder_are_synced_before_the_commit(files, monkeypatch):
    synced = []
    real_sync = _journal._sync_folder

    def sync(folder):
        if not (journal_dir() / "tx.committed.json").exists():
            synced.append(folder)
        real_sync(folder)

    monkeypatch.setattr(_journal, "_sync_folder", sync)
    _carry(files)
    for folder in (config.CONTENT_DIR, files, files / "fresh", files / "fresh" / "deep"):
        assert folder in synced


def test_an_existing_journal_folder_does_not_sync_the_content_folder(files, monkeypatch):
    journal_dir().mkdir()
    synced = []
    monkeypatch.setattr(_journal, "_sync_folder", synced.append)
    _carry(files)
    assert config.CONTENT_DIR not in synced


@pytest.mark.parametrize("lock", [".lock", "tx.lock"])
def test_an_oserror_taking_a_lock_is_not_written(files, monkeypatch, lock):
    real_open = _journal.held

    def take(path):
        if path.name == lock:
            raise PermissionError("read-only file system")
        return real_open(path)

    monkeypatch.setattr(_journal, "held", take)
    with pytest.raises(NotWritten, match="read-only file system"):
        _carry(files)


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlink_swapped_in_after_the_commit_is_not_written_through(files, monkeypatch):
    real = files.parent / "real"

    def swap():
        files.rename(real)
        files.symlink_to(real, target_is_directory=True)

    _on_commit(monkeypatch, swap)
    outcome = _carry(files)
    assert [item["path"] for item in outcome.unplaced] == [
        "content/drafts/t/a.md",
        "content/drafts/t/b.md",
        "content/drafts/t/fresh/deep/c.md",
        "content/drafts/t/gone.md",
    ]
    assert all("content/drafts/t is a symbolic link" in item["reason"] for item in outcome.unplaced)
    assert (real / "a.md").read_bytes() == b"old a"
    assert (real / "gone.md").exists()
    assert (journal_dir() / "tx.committed.json").exists()


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlinked_content_drafts_folder_is_placed_through(files, tmp_path):
    disk = tmp_path / "disk"
    (config.CONTENT_DIR / "drafts").rename(disk)
    (config.CONTENT_DIR / "drafts").symlink_to(disk, target_is_directory=True)
    assert _carry(files) == Outcome(overwritten=[], unplaced=[])
    assert (disk / "t" / "fresh" / "deep" / "c.md").read_bytes() == b"new c"
    assert not (disk / "t" / "gone.md").exists()


def test_a_path_outside_the_content_folder_is_never_placed(files):
    outside = config.PROJECT_ROOT / "elsewhere.md"
    outcome = run("tx", "The carry", [Write(outside, b"x")], guard=_ok, before_commit=_nothing)
    assert outcome.unplaced == [
        {"path": "elsewhere.md", "reason": "elsewhere.md is outside the content folder"}
    ]
    assert not outside.exists()


def test_the_guard_is_asked_again_before_each_placement(files):
    asked = []

    def guard(path):
        asked.append(path.name)
        if path.name == "b.md" and asked.count("b.md") > 1:
            raise Refusal("b.md left the draft")

    outcome = _carry(files, guard=guard)
    assert asked.count("a.md") == 2 and asked.count("b.md") == 3
    assert outcome.unplaced == [{"path": "content/drafts/t/b.md", "reason": "b.md left the draft"}]


def test_an_edit_overwritten_on_the_retry_is_named_once(files, monkeypatch):
    left = [1]

    def replace(src, dst):
        if pathlib.Path(dst) == files / "a.md" and left[0]:
            left[0] -= 1
            raise OSError("locked")
        REAL_REPLACE(src, dst)
        if str(dst).endswith(".committed.json"):
            (files / "a.md").write_bytes(b"edited")

    monkeypatch.setattr(os, "replace", replace)
    assert _carry(files) == Outcome(overwritten=["content/drafts/t/a.md"], unplaced=[])
    assert _live() == _placed()


def test_a_failed_placement_is_not_named_overwritten(files, monkeypatch):
    def replace(src, dst):
        if pathlib.Path(dst) == files / "a.md":
            raise OSError("locked")
        REAL_REPLACE(src, dst)
        if str(dst).endswith(".committed.json"):
            (files / "a.md").write_bytes(b"edited")

    monkeypatch.setattr(os, "replace", replace)
    assert _carry(files).overwritten == []


def test_the_lock_file_is_gone_while_its_owner_still_works(files):
    seen = []

    def before_commit():
        seen.append((journal_dir() / "tx.lock").exists())

    _carry(files, before_commit=before_commit)
    assert seen == [True]
    assert not (journal_dir() / "tx.lock").exists()


class FakeMsvcrt(types.ModuleType):
    LK_NBLCK = 2

    def __init__(self):
        super().__init__("msvcrt")

    def locking(self, fd, mode, nbytes):
        pass


def _logged_lock(monkeypatch, log):
    real_held = _journal.held
    real_unlink = pathlib.Path.unlink

    @contextlib.contextmanager
    def logged(path):
        with real_held(path):
            yield
        log.append(f"release {path.name}")

    def unlink(path, missing_ok=False):
        log.append(f"unlink {path.name}")
        real_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(_journal, "held", logged)
    monkeypatch.setattr(pathlib.Path, "unlink", unlink)


def test_on_windows_the_lock_file_is_deleted_after_release(files, monkeypatch):
    log = []
    monkeypatch.setattr(sys, "platform", "win32")
    monkeypatch.setitem(sys.modules, "msvcrt", FakeMsvcrt())
    _logged_lock(monkeypatch, log)
    assert _carry(files) == Outcome(overwritten=[], unplaced=[])
    locks = [line for line in log if line.endswith("tx.lock")]
    assert locks == ["release tx.lock", "unlink tx.lock"]
    assert _live() == _placed()


@pytest.mark.skipif(sys.platform == "win32", reason="an open file cannot be deleted there")
def test_on_posix_the_lock_file_is_deleted_while_held(files, monkeypatch):
    log = []
    _logged_lock(monkeypatch, log)
    _carry(files)
    assert [line for line in log if line.endswith("tx.lock")] == [
        "unlink tx.lock",
        "release tx.lock",
    ]


def test_a_lock_file_that_cannot_be_deleted_is_left(files, monkeypatch):
    real_unlink = pathlib.Path.unlink

    def unlink(path, missing_ok=False):
        if path.name == "tx.lock":
            raise PermissionError("busy")
        real_unlink(path, missing_ok=missing_ok)

    monkeypatch.setattr(pathlib.Path, "unlink", unlink)
    assert _carry(files) == Outcome(overwritten=[], unplaced=[])
    assert (journal_dir() / "tx.lock").exists()


def test_a_path_named_twice_is_a_value_error(files):
    steps = [Write(files / "a.md", b"1"), Delete(files / "a.md")]
    with pytest.raises(ValueError, match="drafts/t/a.md"):
        run("tx", "The carry", steps, guard=_ok, before_commit=_nothing)
    assert not journal_dir().exists()
