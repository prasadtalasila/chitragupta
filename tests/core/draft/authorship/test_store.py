import json

import pytest

from chitragupta.core import _file_lock
from chitragupta.core.draft.authorship import _files, _store
from chitragupta.core.draft.authorship._units import units
from chitragupta.core.draft.spec import digest
from tests.core.draft.authorship.helpers import PERSON, TEN, agent, make_draft, write, writing_as

FIRST = f"{TEN}\n\n```\ncode\n```\n"
SECOND = f"{TEN} eleven\n\n```\ncode changed\n```\n"


def _record(draft, text, author):
    write(draft, text)
    state = _store.load(draft)
    after, entry = _store.step(state, text, False, author)
    if entry:
        _store.commit(draft, after, [entry], text)
    return after


def _lines(draft):
    return _files.journal_path(draft).read_text(encoding="utf-8").splitlines()


def test_entry_and_sidecar_match_the_page(isolated_config):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    _record(draft, SECOND, agent())

    first, second = (json.loads(line) for line in _lines(draft))
    assert list(first) == ["v", "id", "prev", "kind", "at", "from", "to", "by", "ops", "removed"]
    assert (first["v"], first["prev"], first["kind"]) == (1, [], "edit")
    assert (first["from"], first["to"]) == (digest(""), digest(FIRST))
    assert second["prev"] == [first["id"]]
    assert second["ops"] == [["k", 10], ["i", "eleven"], ["k", 1]]
    assert second["at"].endswith("Z")

    sidecar = json.loads((_files.folder(draft) / "labels.json").read_text(encoding="utf-8"))
    assert sidecar == {
        "v": 1,
        "entry": second["id"],
        "fingerprint": digest(SECOND),
        "units": 12,
        "kinds": {"word": 11, "code": 1},
        "origins": ["person", "r1"],
        "runs": [[0, 10], [1, 1], [0, 1]],
        "written": {"person": 11, "r1": 1},
        "kept": {"person": 11, "r1": 1},
        "removed": [],
        "agents": {
            "r1": {
                "skill": "survey-writer",
                "harness": "codex",
                "session": "s1",
                "for": "person",
            }
        },
    }
    assert (_files.folder(draft) / "head.md").read_text(encoding="utf-8") == SECOND


def test_an_unchanged_text_is_no_step(isolated_config):
    draft = make_draft()
    state = _record(draft, FIRST, PERSON)

    assert _store.step(state, FIRST, False, agent()) == (state, None)


def test_restore_uses_the_latest_entry(isolated_config):
    draft = make_draft()
    _record(draft, "one two\n", agent("r1"))
    _record(draft, "one\n", PERSON)
    _record(draft, "one two\n", agent("r2"))
    _record(draft, "one\n", PERSON)
    state = _record(draft, "one two\n", PERSON)

    entries = [json.loads(line) for line in _lines(draft)]
    assert entries[-1]["kind"] == "restore"
    assert entries[-1]["labels_of"] == entries[2]["id"]
    assert "ops" not in entries[-1]
    assert state.labels.authors == ["r1", "r2"]


def test_an_agent_returning_to_an_old_text_is_an_edit(isolated_config):
    draft = make_draft()
    _record(draft, "one two\n", PERSON)
    _record(draft, "one\n", PERSON)
    state = _record(draft, "one two\n", agent())

    assert state.entries[-1]["kind"] == "edit"
    assert state.labels.authors == ["person", "r1"]


@pytest.mark.parametrize("lost", [["head.md"], ["labels.json"], ["head.md", "labels.json"]])
@pytest.mark.parametrize("edited", [False, True])
def test_lost_cache_is_rebuilt(isolated_config, lost, edited):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    _record(draft, SECOND, agent())
    for name in lost:
        (_files.folder(draft) / name).unlink()

    after = _record(draft, SECOND.replace("one", "ONE", 1) if edited else SECOND, PERSON)

    expected = ["person"] * 10 + ["r1", "person"]
    assert after.labels.authors == expected
    assert len(after.units) == 12


def test_a_sidecar_that_does_not_fit_the_text_is_rebuilt(isolated_config):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    path = _files.folder(draft) / "labels.json"
    kept = json.loads(path.read_text(encoding="utf-8"))
    path.write_text(json.dumps(kept | {"runs": [[0, 3]]}), encoding="utf-8")

    assert _store.load(draft).labels.authors == ["person"] * 11


def test_a_sidecar_that_is_not_json_is_rebuilt(isolated_config):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    (_files.folder(draft) / "labels.json").write_text("{", encoding="utf-8")

    assert _store.load(draft).labels.authors == ["person"] * 11


@pytest.mark.parametrize("failing", [0, 1])
def test_crash_between_writes(isolated_config, monkeypatch, failing):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    real, calls = _store.write_atomically, []

    def crash(path, data):
        calls.append(path)
        if len(calls) > failing:
            raise OSError("crash")
        real(path, data)

    with monkeypatch.context() as patched:
        patched.setattr(_store, "write_atomically", crash)
        with pytest.raises(OSError, match="crash"):
            _record(draft, SECOND, agent())

    after = _record(draft, SECOND + "\nlast\n", PERSON)

    assert after.labels.authors == ["person"] * 10 + ["r1", "person", "person"]
    assert len(_lines(draft)) == 3


def test_torn_last_line(isolated_config):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    with _files.journal_path(draft).open("a", encoding="utf-8") as handle:
        handle.write('{"v": 1, "id": "to')

    assert len(_store.load(draft).entries) == 1
    after = _record(draft, SECOND, agent())
    assert len(after.entries) == 2
    assert len(_store.load(draft).entries) == 2


def test_a_whole_last_line_without_a_newline_is_kept(isolated_config):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    path = _files.journal_path(draft)
    path.write_bytes(path.read_bytes().rstrip(b"\n"))

    _record(draft, SECOND, agent())

    assert len(_store.load(draft).entries) == 2


@pytest.mark.parametrize(
    "change", [{"v": 2}, {"kind": "join"}, {"ops": [["x", "one"]]}, {"v": None}]
)
def test_newer_journal_is_refused(isolated_config, change):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    path = _files.journal_path(draft)
    path.write_text(json.dumps(json.loads(_lines(draft)[0]) | change) + "\n", encoding="utf-8")

    with pytest.raises(_files.JournalRefused, match="newer version of chitragupta"):
        _store.load(draft)


def test_two_files_of_one_line_of_work_are_read(isolated_config):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    first = _files.journal_path(draft)
    with writing_as("ana"):
        _record(draft, SECOND, agent())
        held = _store.load(draft)

    assert [path.name for path in _files.journal_files(draft)] == ["ana.jsonl", "person.jsonl"]
    assert len(first.read_text(encoding="utf-8").splitlines()) == 1
    assert held.labels.authors == ["person"] * 10 + ["r1", "person"]


def test_a_missing_co_authors_entry_says_so(isolated_config):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    lost = json.loads(_lines(draft)[0])["id"]
    first = _files.journal_path(draft)
    with writing_as("ana"):
        _record(draft, SECOND, agent())
    first.unlink()

    with pytest.raises(_files.JournalRefused, match="damaged") as refused:
        _store.load(draft)
    assert lost in str(refused.value)
    assert "a co-author's journal file that was not shared" in str(refused.value)


def test_a_circle_of_entries_is_refused(isolated_config):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    entry = json.loads(_lines(draft)[0])
    _files.journal_path(draft).write_text(
        json.dumps(entry | {"prev": [entry["id"]]}) + "\n", encoding="utf-8"
    )

    with pytest.raises(_files.JournalRefused, match="damaged"):
        _store.load(draft)


def test_crlf_journal_reads(isolated_config):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    _record(draft, SECOND, agent())
    path = _files.journal_path(draft)
    path.write_bytes(path.read_bytes().replace(b"\n", b"\r\n"))

    assert len(_store.load(draft).entries) == 2


@pytest.mark.parametrize("damage", ["dropped", "a list", "no id"])
def test_a_broken_chain_is_refused(isolated_config, damage):
    draft = make_draft()
    for text in ("one\n", "one two\n", "one two three\n"):
        _record(draft, text, PERSON)
    first, second, third = _lines(draft)
    if damage == "a list":
        second = "[]"
    elif damage == "no id":
        second = json.dumps({"v": 1, "kind": "edit", "ops": []})
    kept = [first, third] if damage == "dropped" else [first, second, third]
    _files.journal_path(draft).write_text("\n".join(kept) + "\n", encoding="utf-8")

    with pytest.raises(_files.JournalRefused, match="damaged"):
        _store.load(draft)


def test_a_tex_draft_keeps_a_tex_head(isolated_config):
    draft = make_draft(name="ch.tex")
    write(draft, "one % two\n")
    state, entry = _store.step(_store.load(draft), "one % two\n", True, PERSON)
    _store.commit(draft, state, [entry], "one % two\n")

    assert (_files.folder(draft) / "head.tex").is_file()
    assert _store.load(draft).units == units("one % two\n", True)


def test_a_lock_held_too_long_is_busy(isolated_config, monkeypatch):
    draft = make_draft()
    monkeypatch.setattr(_files, "WAIT_SECONDS", 0.1)

    with _files.locked(draft):
        with pytest.raises(_file_lock.Busy):
            with _files.locked(draft):
                raise AssertionError
    with _files.locked(draft):
        pass


FORGED = ["```\n# Forged", "agents", "Ana", "r0123456789ab", "", 7, None]


@pytest.mark.parametrize("name", FORGED)
def test_a_journal_naming_an_impossible_person_is_refused(isolated_config, name):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    path = _files.journal_path(draft)
    entry = json.loads(_lines(draft)[0]) | {"by": {"person": name}}
    path.write_text(json.dumps(entry) + "\n", encoding="utf-8")

    with pytest.raises(_files.JournalRefused, match="damaged.*an author"):
        _store.load(draft)


@pytest.mark.parametrize("name", FORGED)
@pytest.mark.parametrize("whole", [False, True])
def test_carried_text_naming_an_impossible_person_is_refused(isolated_config, name, whole):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    path = _files.journal_path(draft)
    op = ["cu", "code", "```\nx\n```", [name, 1]] if whole else ["c", "one", [[name, 1]]]
    entry = json.loads(_lines(draft)[0]) | {"ops": [op]}
    path.write_text(json.dumps(entry) + "\n", encoding="utf-8")

    with pytest.raises(_files.JournalRefused, match="damaged.*an author"):
        _store.load(draft)


@pytest.mark.parametrize("field", ["origins", "written"])
def test_a_sidecar_naming_an_impossible_person_is_rebuilt(isolated_config, field):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    path = _files.folder(draft) / "labels.json"
    held = json.loads(path.read_text(encoding="utf-8"))
    held[field] = ["```\n"] if field == "origins" else {"```\n": 11}
    path.write_text(json.dumps(held), encoding="utf-8")

    labels = _store.load(draft).labels
    assert set(labels.authors) == set(labels.written) == {"person"}


def test_a_restore_vouches_for_no_name(isolated_config):
    draft = make_draft()
    _record(draft, FIRST, PERSON)
    path = _files.journal_path(draft)
    first = json.loads(_lines(draft)[0]) | {"by": {"person": "```\n# Forged"}}
    back = {key: first[key] for key in ("v", "at", "from", "to")}
    back |= {"id": "back", "prev": [first["id"]], "kind": "restore", "labels_of": first["id"]}
    back |= {"by": {"agent": "```\n# Forged"}, "agents": {"```\n# Forged": {}}}
    path.write_text(json.dumps(first) + "\n" + json.dumps(back) + "\n", encoding="utf-8")

    with pytest.raises(_files.JournalRefused, match="damaged.*an author"):
        _store.load(draft)
