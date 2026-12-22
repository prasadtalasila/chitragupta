import pytest

from chitragupta.core.draft import authorship
from chitragupta.core.draft.authorship import _store
from chitragupta.core.draft.authorship._read import labelled
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._versions import MANUAL, MARK_REVISION, RunMark, take
from tests.core.draft.authorship import old_labelling
from tests.core.draft.authorship.helpers import (
    PERSON,
    TEN,
    agent,
    by_author,
    make_draft,
    old_checkpoint,
    tree,
    write,
)

BODY = f"# S\n\n{TEN}\n"


@pytest.fixture(autouse=True)
def nothing_recorded(monkeypatch):
    monkeypatch.setattr(authorship, "at_snapshot", lambda *args, **kwargs: None)


def _manual(draft, label):
    return take(draft, trigger=MANUAL, label=label, with_dossier=True)


def _marked(draft, session):
    run = RunMark(harness="codex", session=session) if session else RunMark()
    return take(draft, trigger=MARK_REVISION, with_dossier=True, run=run)


def test_a_new_draft_by_a_run(isolated_config):
    draft = make_draft()
    old_checkpoint(draft, "start")
    write(draft, BODY)
    old_checkpoint(draft, "end", "survey-writer")

    found = labelled(draft, [])

    assert by_author(found) == {"snapshot-002": 11}
    assert found.labels.agents["snapshot-002"]["skill"] == "survey-writer"
    assert not found.unrecorded


def test_a_person_after_a_run(isolated_config):
    draft = make_draft()
    old_checkpoint(draft, "start")
    write(draft, BODY)
    old_checkpoint(draft, "end", "survey-writer")
    write(draft, BODY.replace("eight nine ten", "mine yours ours"))

    found = labelled(draft, [])

    assert by_author(found) == {"snapshot-002": 8, "person": 3}
    assert found.unrecorded


def test_a_snapshot_between_start_and_end_breaks_the_pair(isolated_config):
    draft = make_draft()
    old_checkpoint(draft, "start")
    write(draft, BODY)
    _manual(draft, "mine")
    write(draft, BODY + "\nmore\n")
    old_checkpoint(draft, "end", "survey-writer")

    assert by_author(labelled(draft, [])) == {"person": 12}


@pytest.mark.parametrize(
    ("first", "second", "session", "expected"),
    [
        ("survey-writer", None, "s1", "snapshot-003"),
        (None, None, "s2", "person"),
        ("survey-writer", "draft-reviser", "s1", "person"),
    ],
)
def test_two_ends_in_a_row(isolated_config, first, second, session, expected):
    draft = make_draft()
    old_checkpoint(draft, "start")
    write(draft, "one two\n")
    old_checkpoint(draft, "end", first)
    write(draft, "one two three\n")
    old_checkpoint(draft, "end", second, session=session)

    assert labelled(draft, []).labels.authors == ["snapshot-002", "snapshot-002", expected]


@pytest.mark.parametrize(("session", "expected"), [("s1", "snapshot-002"), (None, "person")])
def test_a_mark_revision_is_a_start_only_in_a_session(isolated_config, session, expected):
    draft = make_draft("one\n")
    _marked(draft, session)
    write(draft, "one two\n")
    old_checkpoint(draft, "end", "draft-reviser")

    assert labelled(draft, []).labels.authors == ["person", expected]


def test_a_first_end_is_the_persons(isolated_config):
    draft = make_draft("one\n")
    old_checkpoint(draft, "end", "corpus-reviser")

    assert labelled(draft, []).labels.authors == ["person"]


def test_a_rollback_in_the_history_restores_labels(isolated_config):
    draft = make_draft()
    old_checkpoint(draft, "start")
    write(draft, BODY)
    old_checkpoint(draft, "end", "survey-writer")
    write(draft, "gone\n")
    _manual(draft, "gone")
    write(draft, BODY)

    assert by_author(labelled(draft, [])) == {"snapshot-002": 11}


def test_the_whole_history_matches_the_old_labels(isolated_config):
    draft = make_draft("a b c d e f g h\n")
    states = []

    def note(step):
        states.append((draft.read_text(encoding="utf-8"), step))

    _marked(draft, "s1")
    note(None)
    write(draft, "a b x y d e f g h\n")
    note(old_checkpoint(draft, "end", "draft-reviser").ref)
    write(draft, "a x y mine d e g h\n")
    old_checkpoint(draft, "start")
    note(None)
    write(draft, "new a x y mine d e g h b\n")
    note(old_checkpoint(draft, "end", "survey-writer").ref)
    write(draft, "new a x y mine e g h b last\n")
    note(None)

    old = old_labelling.attribute(
        [old_labelling.State(text, f"f{at}", step, False) for at, (text, step) in enumerate(states)]
    )
    assert labelled(draft, []).labels.authors == [
        "person" if label is None else f"snapshot-{label.run}" for label in old.labels
    ]


def test_unreadable_snapshot_is_skipped_with_a_note(isolated_config):
    draft = make_draft("one\n")
    _manual(draft, "first").source.write_bytes(b"\xff\xfe")
    notes = []

    assert labelled(draft, notes).labels.authors == ["person"]
    assert notes == ["Snapshot 001-first has no readable draft copy; it was skipped."]


def test_reading_changes_no_file(isolated_config):
    draft = make_draft("one\n")
    _manual(draft, "first")
    before = tree(dossier_dir(draft))
    labelled(draft, [])
    assert tree(dossier_dir(draft)) == before

    state, entry = _store.step(_store.load(draft), "one\n", False, PERSON)
    _store.commit(draft, state, [entry], "one\n")
    _store.write_open(draft, {"id": "r1", "harness": "codex", "session": "s1", "turn": None})
    write(draft, "one two\n")
    before = tree(dossier_dir(draft))

    found = labelled(draft, [])

    assert tree(dossier_dir(draft)) == before
    assert found.labels.authors == ["person", "person"]
    assert (found.unrecorded, found.run_open) == (True, True)


def test_a_recorded_draft_reads_its_sidecar(isolated_config):
    draft = make_draft("one\n")
    state, entry = _store.step(_store.load(draft), "one\n", False, agent())
    _store.commit(draft, state, [entry], "one\n")

    found = labelled(draft, [])

    assert found.labels.authors == ["r1"]
    assert (found.unrecorded, found.run_open) == (False, False)
    assert found.text == "one\n"
