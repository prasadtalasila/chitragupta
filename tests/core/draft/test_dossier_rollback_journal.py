import os
import shutil

import pytest

from chitragupta.core import _journal, _journal_steps, config, events
from chitragupta.core._journal import Outcome, Unplaced, Write, recover
from chitragupta.core._journal_steps import journal_dir
from chitragupta.core.draft import dossier
from chitragupta.core.draft.authorship import _store
from chitragupta.core.draft.dossier import _rollback, _versions, dossier_dir
from chitragupta.core.refusals import Conflict, OutsideProject
from chitragupta.core._journal_steps import NotWritten
from tests.conftest import VERSIONED_DRAFT
from tests.conftest import versioned_draft as _draft
from tests.journal_named import unfinished

REAL_REPLACE = os.replace
REAL_WRITE = _journal_steps._write_file


class _Killed(BaseException):
    pass


def _figure(draft, body):
    for suffix in (".tex", ".txt"):
        path = draft.parent / "figures" / f"estimator-loop{suffix}"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{body}{suffix}\n", encoding="utf-8")


def _tree(draft):
    held = {
        path.relative_to(draft.parent).as_posix(): path.read_bytes()
        for path in draft.parent.rglob("*")
        if path.is_file()
    }
    folder = dossier_dir(draft)
    held.update(
        {f"dossier/{path.name}": path.read_bytes() for path in folder.iterdir() if path.is_file()}
    )
    return held


def _project():
    draft = _draft()
    _figure(draft, "bound")
    dossier.init(draft, "survey")
    (dossier_dir(draft) / "steering.md").write_text("bound steering\n", encoding="utf-8")
    snap = _rollback.take_bind_snapshot(draft)
    version = _tree(draft)
    draft.write_text(VERSIONED_DRAFT + "\nagent text\n", encoding="utf-8")
    shutil.rmtree(draft.parent / "figures")
    for name in ("steering.md", "evidence.md", "scope.md"):
        (dossier_dir(draft) / name).write_text(f"agent {name}\n", encoding="utf-8")
    return draft, snap.label, version, _tree(draft)


def _no_debris(draft):
    assert sorted(path.name for path in journal_dir().glob("*.json")) == []
    assert list(config.CONTENT_DIR.rglob("*.jtmp")) == []


def _counting(monkeypatch, kill_at):
    seen = []

    def tick(kind, name):
        seen.append((kind, name))
        if len(seen) == kill_at:
            raise _Killed

    def replace(src, dst):
        REAL_REPLACE(src, dst)
        tick("replace", str(dst))

    def write(path, data):
        REAL_WRITE(path, data)
        tick("write", str(path))

    real_run = _rollback.run

    def run(*args, **kwargs):
        if kill_at == 0:
            raise _Killed
        with monkeypatch.context() as inside:
            inside.setattr(os, "replace", replace)
            inside.setattr(_journal, "_write_file", write)
            inside.setattr(_journal_steps, "_write_file", write)
            return real_run(*args, **kwargs)

    monkeypatch.setattr(_journal._Transaction, "roll_back", lambda self: None)
    monkeypatch.setattr(_rollback, "run", run)
    return seen


def _boundaries(monkeypatch):
    draft, label, _, _ = _project()
    with monkeypatch.context() as patched:
        seen = _counting(patched, -1)
        _rollback.rollback(draft, label)
    commit = next(at for at, (_, name) in enumerate(seen, 1) if name.endswith(".committed.json"))
    return len(seen), commit


def test_a_rollback_killed_at_any_write_recovers_to_one_side(
    isolated_config, monkeypatch, tmp_path
):
    total, commit = _boundaries(monkeypatch)
    assert total > 10
    for kill_at in range(total + 1):
        root = tmp_path / str(kill_at)
        root.mkdir()
        with monkeypatch.context() as moved:
            moved.setattr(config, "CONTENT_DIR", root / "content")
            moved.setattr(config, "DRAFTS_DIR", root / "content" / "drafts")
            moved.setattr(config, "DOSSIERS_DIR", root / "content" / "dossiers")
            draft, label, version, before = _project()
            with monkeypatch.context() as patched:
                _counting(patched, kill_at)
                with pytest.raises(_Killed):
                    _rollback.rollback(draft, label)
            recover()
            assert _tree(draft) == (version if kill_at >= commit else before), kill_at
            _no_debris(draft)


@pytest.mark.parametrize("after_commit", [False, True])
def test_a_rollback_run_again_after_a_kill_lands_on_the_version(
    isolated_config, monkeypatch, after_commit
):
    total, commit = _boundaries(monkeypatch)
    draft, label, version, _ = _project()
    with monkeypatch.context() as patched:
        _counting(patched, commit + 1 if after_commit else commit - 1)
        with pytest.raises(_Killed):
            _rollback.rollback(draft, label)
    assert list(journal_dir().glob("*.json"))
    _rollback.rollback(draft, label)
    assert _tree(draft) == version
    _no_debris(draft)
    assert total > commit


def test_the_restored_text_is_the_person_s_step_in_the_same_transaction(
    isolated_config, monkeypatch
):
    draft, label, _, _ = _project()
    held = []
    real_run = _rollback.run

    def run(txid, what, steps, **kwargs):
        held.append((txid, what, [step.path for step in steps]))
        return real_run(txid, what, steps, **kwargs)

    monkeypatch.setattr(_rollback, "run", run)
    _rollback.rollback(draft, label)
    [(txid, what, paths)] = held
    assert txid.startswith("rollback-") and what == "The rollback"
    assert any("authorship" in path.parts for path in paths)
    assert _store.load(draft).entries[-1]["by"] == {"person": config.AUTHOR_ID}


@pytest.mark.parametrize(
    ("names", "said"),
    [(["steering.md"], "1 file is"), (["steering.md", "scope.md"], "2 files are")],
)
def test_a_file_not_placed_after_the_commit_is_a_warning_and_the_rest_lands(
    isolated_config, monkeypatch, names, said
):
    draft, label, version, _ = _project()
    paths = [dossier.draft_relpath(dossier_dir(draft) / name) for name in names]

    def run(*args, **kwargs):
        real_run(*args, **kwargs)
        return Outcome(unplaced=[Unplaced(path=path, reason="locked") for path in paths])

    real_run = _rollback.run
    monkeypatch.setattr(_rollback, "run", run)
    notes = []
    with events.sink(lambda event: notes.append(event["text"])):
        payload = _rollback.build_dossier_rollback(str(draft), label, force=True)
    assert payload["performed"]
    them = "it" if len(names) == 1 else "them"
    assert notes == [
        f"[warning] Rolled back, but {said} still to be placed: {', '.join(paths)}. The next "
        f"carry, Undo or rollback on the draft, or the next webapp start, places {them}."
    ]
    assert _tree(draft) == version


def _abandon(monkeypatch, path, after_commit):
    def replace(src, dst):
        REAL_REPLACE(src, dst)
        if str(dst).endswith(".committed.json"):
            raise _Killed

    def stage(self):
        raise _Killed

    with monkeypatch.context() as patched:
        patched.setattr(_journal._Transaction, "roll_back", lambda self: None)
        patched.setattr(os, "replace", replace)
        if not after_commit:
            patched.setattr(_journal._Transaction, "check", stage)
        with pytest.raises(_Killed):
            _journal.run(
                "old",
                "The carry",
                [Write(path.absolute(), b"abandoned\n")],
                guard=lambda _path: None,
                before_commit=lambda: None,
            )


@pytest.mark.parametrize("after_commit", [False, True])
def test_a_rollback_finishes_an_abandoned_journal_on_its_files_first(
    isolated_config, monkeypatch, after_commit
):
    draft, label, version, _ = _project()
    steering = dossier_dir(draft) / "steering.md"
    _abandon(monkeypatch, steering, after_commit)
    count = len(_versions.list_versions(draft))
    _rollback.rollback(draft, label)
    assert _tree(draft) == version
    assert len(_versions.list_versions(draft)) == count + 1
    _no_debris(draft)


def test_a_rollback_is_refused_while_a_journal_on_its_files_is_still_writing(isolated_config):
    from chitragupta.core._file_lock import held

    draft, label, _, before = _project()
    unfinished(dossier_dir(draft) / "steering.md", txid="live")
    count = len(_versions.list_versions(draft))
    with held(journal_dir() / "live.lock"), pytest.raises(Conflict, match="is writing"):
        _rollback.rollback(draft, label)
    assert _tree(draft) == before
    assert len(_versions.list_versions(draft)) == count


def test_a_step_outside_the_draft_s_folder_and_dossier_is_refused(isolated_config, tmp_path):
    draft, _, _, _ = _project()
    with pytest.raises(OutsideProject, match="nothing was rolled back"):
        _rollback._inside(draft, tmp_path / "elsewhere.md")


def test_a_recovery_that_cannot_read_the_journal_folder_writes_nothing(
    isolated_config, monkeypatch
):
    draft, label, _, before = _project()

    def unreadable(only=None):
        raise PermissionError("denied")

    monkeypatch.setattr(_rollback, "recover", unreadable)
    with pytest.raises(NotWritten, match="The rollback failed before anything was written"):
        _rollback.rollback(draft, label)
    assert _tree(draft) == before
