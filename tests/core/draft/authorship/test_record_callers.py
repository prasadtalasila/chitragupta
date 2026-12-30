import pytest

from chitragupta.core.draft.authorship import _files, _store
from chitragupta.core.draft.authorship._read import labelled
from chitragupta.core.draft.dossier import _retrieval, session
from chitragupta.core.draft.dossier._runs import mark_run
from chitragupta.core.draft.dossier._retrieval import mark_revision
from chitragupta.core.draft.dossier._rollback import (
    rollback,
    take_bind_snapshot,
    take_cli_snapshot,
    take_webapp_snapshot,
)
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MANUAL, list_versions
from chitragupta.core.draft.dossier._versions_commands import build_dossier_snapshot
from tests.core.draft.authorship.helpers import (
    by_author,
    make_draft,
    old_checkpoint,
    shares_of,
    write,
)

HERE = ("codex", "s1")


@pytest.fixture
def shell(monkeypatch):
    def be(where):
        for module in (session, _retrieval):
            monkeypatch.setattr(module, "run_session", lambda environ=None: where)

    be(HERE)
    return be


def _snapshot(draft, label="kept"):
    return take(draft, trigger=MANUAL, label=label, with_dossier=True)


def test_marked_runs_record(isolated_config, shell):
    draft = make_draft("one\n")
    mark_run(draft, "start", None, HERE)
    write(draft, "one two\n")
    mark_run(draft, "end", "survey-writer", HERE)

    assert shares_of(draft) == (1, 1)


def test_a_run_outside_a_session_records_nothing(isolated_config):
    draft = make_draft("one\n")
    mark_run(draft, "start", None, None)

    assert not _files.folder(draft).exists()


@pytest.mark.parametrize("snapshotted_before", [False, True])
def test_mark_revision_in_a_session_starts_a_run(isolated_config, shell, snapshotted_before):
    draft = make_draft("one\n")
    if snapshotted_before:
        shell(None)
        mark_revision(draft, "first")
        shell(HERE)
    mark_revision(draft, "again")
    write(draft, "one two\n")
    mark_run(draft, "end", "draft-reviser", HERE)

    assert shares_of(draft) == (1, 1)


def test_mark_revision_by_hand_ends_a_run(isolated_config, shell):
    draft = make_draft("one\n")
    mark_run(draft, "start", None, HERE)
    shell(None)
    mark_revision(draft, "mine")
    write(draft, "one two\n")
    mark_run(draft, "end", "draft-reviser", HERE)

    assert shares_of(draft) == (2, 0)


def test_the_agents_own_snapshot_keeps_the_run(isolated_config, shell):
    draft = make_draft("one\n")
    mark_run(draft, "start", None, HERE)
    write(draft, "one two\n")
    _snapshot(draft)
    write(draft, "one two three\n")
    mark_run(draft, "end", "survey-writer", HERE)

    assert shares_of(draft) == (1, 2)


def test_a_snapshot_with_a_new_revision_starts_no_run(isolated_config, shell):
    draft = make_draft("one\n")
    build_dossier_snapshot(str(draft), "kept", new_revision=True)
    assert _store.read_open(draft) is None
    write(draft, "one two\n")
    mark_run(draft, "end", "draft-reviser", HERE)

    assert shares_of(draft) == (2, 0)


def test_a_snapshot_with_a_new_revision_keeps_the_sessions_open_run(isolated_config, shell):
    draft = make_draft("one\n")
    mark_run(draft, "start", None, HERE)
    write(draft, "one two\n")
    build_dossier_snapshot(str(draft), "kept", new_revision=True)
    write(draft, "one two three\n")
    mark_run(draft, "end", "survey-writer", HERE)

    assert shares_of(draft) == (1, 2)


def test_a_snapshot_by_hand_ends_a_run_that_began_with_nothing_changed(isolated_config, shell):
    draft = make_draft("one\n")
    shell(None)
    build_dossier_snapshot(str(draft), "sent to Ana")
    shell(HERE)
    mark_revision(draft, "again")
    assert len(list_versions(draft)) == 1 and _store.read_open(draft) is not None

    shell(None)
    assert build_dossier_snapshot(str(draft), "before mine")["taken"] is True
    assert _store.read_open(draft) is None
    write(draft, "one two three\n")
    mark_run(draft, "end", "draft-reviser", HERE)

    assert shares_of(draft) == (3, 0)


@pytest.mark.parametrize(
    ("taken", "shares"),
    [
        (take_bind_snapshot, (3, 0)),
        (lambda draft: take_webapp_snapshot(draft, "edit"), (3, 0)),
        (lambda draft: take_webapp_snapshot(draft, "edit", records=False), (1, 2)),
        (lambda draft: take_cli_snapshot(draft, "style-fix"), (1, 2)),
    ],
)
def test_the_webapps_snapshots_are_never_the_runs(isolated_config, shell, taken, shares):
    draft = make_draft("one\n")
    mark_run(draft, "start", None, HERE)
    write(draft, "one two\n")
    taken(draft)
    write(draft, "one two three\n")
    mark_run(draft, "end", "survey-writer", HERE)

    assert shares_of(draft) == shares


def test_rollback_in_the_agents_shell_is_the_persons(isolated_config, shell):
    draft = make_draft("mine again\n")
    shell(None)
    _snapshot(draft)
    write(draft, "base\n")
    shell(HERE)
    mark_run(draft, "start", None, HERE)
    write(draft, "base agent\n")

    rollback(draft, "kept")

    assert shares_of(draft) == (2, 0)
    write(draft, "mine again later\n")
    mark_run(draft, "end", "survey-writer", HERE)
    assert shares_of(draft) == (2, 1)
    assert _store.load(draft).entries[-2]["kind"] == "restore"


def test_a_rollback_brings_an_agents_words_back_as_its_own(isolated_config, shell):
    draft = make_draft("one\n")
    mark_run(draft, "start", None, HERE)
    write(draft, "one two three\n")
    mark_run(draft, "end", "survey-writer", HERE)
    shell(None)
    _snapshot(draft)
    write(draft, "gone\n")

    rollback(draft, "kept")

    assert shares_of(draft) == (1, 2)


def test_rollback_on_an_old_draft_converts_it_first(isolated_config, shell, monkeypatch):
    draft = make_draft("one\n")
    old_checkpoint(draft, "start")
    write(draft, "one two three\n")
    ref = old_checkpoint(draft, "end", "survey-writer").ref
    write(draft, "gone\n")
    assert not _files.folder(draft).exists()
    shell(None)

    rollback(draft, ref)

    assert by_author(labelled(draft, [])) == {"person": 1, f"snapshot-{ref}": 2}
    entries = _store.load(draft).entries
    assert [entry.get("inferred") for entry in entries] == [True, True, True, None]
