import json

import pytest

from chitragupta.core.draft.authorship import (
    Run,
    _files,
    _store,
    drain,
    finish,
    labelled,
    person_step,
    saved,
    start,
)
from chitragupta.core.draft.authorship._origin import origin_of
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MANUAL
from tests.core.draft.authorship.helpers import (
    TEN,
    by_author,
    journal,
    make_draft,
    write,
    writing_as,
)

RUN = Run("codex", "s1", skill="survey-writer")


def _save(draft, text):
    before = draft.read_bytes() if draft.is_file() else b""
    with saved(draft, before, text.encode("utf-8")):
        write(draft, text)


def _pending(draft):
    [path] = (_files.folder(draft) / "pending").glob("*.json")
    return path


def test_a_person_writes_under_their_own_name(isolated_config):
    draft = make_draft()
    with writing_as("ana"):
        _save(draft, "one two\n")
        drain(str(draft))

    [entry] = journal(draft, "ana")
    assert entry["by"] == {"person": "ana"}
    assert "inferred" not in entry


def test_a_run_says_who_it_ran_for(isolated_config):
    draft = make_draft()
    with writing_as("ana"):
        start(draft, RUN)
        write(draft, "one two\n")
        finish(draft, RUN)

    [entry] = journal(draft, "ana")
    assert entry["by"]["for"] == "ana"


def test_a_name_changed_midway_is_one_line_of_work(isolated_config):
    draft = make_draft("one two\n")
    person_step(draft)
    write(draft, "one two three\n")
    with writing_as("ana"):
        person_step(draft)
        found = labelled(draft, [])

    [before], [after] = journal(draft), journal(draft, "ana")
    assert after["prev"] == [before["id"]]
    assert after["kind"] == "edit"
    assert by_author(found) == {"person": 2, "ana": 1}


def test_unrecorded_words_in_a_recorded_draft_are_the_configured_persons(isolated_config):
    draft = make_draft("one two\n")
    with writing_as("ana"):
        person_step(draft)
        write(draft, "one two three\n")
        assert by_author(labelled(draft, [])) == {"person": 2, "ana": 1}
        assert [run[0] for run in origin_of(draft).runs] == ["person", "person", "ana"]


def test_text_never_recorded_is_nobodys_by_name(isolated_config):
    draft = make_draft("one two\n")
    take(draft, trigger=MANUAL, label="old", with_dossier=True, records=False)
    write(draft, "one two three\n")
    with writing_as("ana"):
        assert by_author(labelled(draft, [])) == {"person": 3}
        assert [run[0] for run in origin_of(draft).runs] == ["person"] * 3
        _save(draft, "one two three four\n")
        drain(str(draft))
        assert by_author(labelled(draft, [])) == {"person": 3, "ana": 1}

    entries = journal(draft, "ana")
    assert [entry.get("inferred", False) for entry in entries] == [True, True, False]


def _worked_out(name, text, who):
    draft = make_draft(text, name=name)
    take(draft, trigger=MANUAL, label="old", with_dossier=True, records=False)
    write(draft, f"{text}{TEN}\n")
    with writing_as(who):
        person_step(draft)
    return [entry["id"] for entry in journal(draft, who)]


def test_worked_out_entries_have_the_same_id_everywhere(isolated_config):
    ids = _worked_out("a.md", "one two\n", "ana")

    assert len(set(ids)) == 2
    assert _worked_out("b.md", "one two\n", "ben") == ids


def test_that_id_does_not_depend_on_the_operations(isolated_config, monkeypatch):
    ids = _worked_out("a.md", "one two\n", "ana")

    def rewritten(old, new):
        ops = [["d", len(old)]] if old else []
        return [*ops, ["i", " ".join(unit.text for unit in new)]]

    monkeypatch.setattr(_store, "operations", rewritten)
    assert _worked_out("b.md", "one two\n", "ben") == ids


def test_a_waiting_save_keeps_its_person(isolated_config):
    draft = make_draft("one\n")
    person_step(draft)
    write(draft, "one two\n")
    with writing_as("ana"):
        _save(draft, "one two three\n")
    with writing_as("ben"):
        drain(str(draft))

    assert [entry["by"]["person"] for entry in journal(draft, "ben")] == ["ana", "ana"]


@pytest.mark.parametrize("held", [None, 7, "agents", "r0123456789ab", "../x", "```\n#"])
def test_a_waiting_save_with_no_usable_name_is_the_configured_persons(isolated_config, held):
    draft = make_draft()
    with writing_as("ana"):
        _save(draft, "one two\n")
    raw = json.loads(_pending(draft).read_text(encoding="utf-8"))
    del raw["person"]
    if held is not None:
        raw["person"] = held
    _pending(draft).write_text(json.dumps(raw), encoding="utf-8")
    with writing_as("ben"):
        drain(str(draft))

    assert by_author(labelled(draft, [])) == {"ben": 2}


def test_a_carry_in_flight_on_any_journal_file_stops_recording(isolated_config, monkeypatch):
    draft = make_draft("one\n")
    person_step(draft)
    asked = []
    monkeypatch.setattr(_files, "paths_in_flight", lambda paths: asked.extend(paths) or [])
    with writing_as("ana"), _files.locked(draft):
        assert sorted(path.name for path in asked) == ["ana.jsonl", "person.jsonl"]


def test_a_person_who_recorded_nothing_has_no_journal_file(isolated_config):
    draft = make_draft("one\n")
    person_step(draft)
    (_files.folder(draft) / "labels.json").unlink()
    with writing_as("ana"):
        person_step(draft)

    assert (_files.folder(draft) / "labels.json").is_file()
    assert [path.name for path in _files.journal_files(draft)] == ["person.jsonl"]
