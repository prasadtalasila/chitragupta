import io
import json
import shutil
import tarfile
import time
from datetime import UTC, datetime, timedelta

import pytest

from chitragupta.core.draft import snapshots
from chitragupta.core import _file_lock, config
from chitragupta.core.journal import journal_dir
from chitragupta.core.journal._steps import _relative
from chitragupta.core.draft import authorship
from chitragupta.core.draft.authorship import (
    Claim,
    Run,
    _files,
    _store,
    declare,
    finish,
    journal_upto,
    labelled,
    person_step,
    saved,
    start,
)
from chitragupta.core.draft.dossier import _versions, dossier_dir, draft_relpath
from chitragupta.core.draft.dossier import archive as _archive
from chitragupta.core.draft.dossier.archive import _authorship
from tests.core.draft.authorship.helpers import (
    TEN,
    add_lines,
    by_author,
    journal,
    make_draft,
    shares_of,
    tree,
    write,
    writing_as,
)

NAME = "book/ch"
HALF = "one two three four five sixty seventy eighty ninety hundred\n"
DROPPED = (
    "This backup leaves out a declaration of who wrote words of 001-first: it was made after "
    "that version, or follows changes its text does not show. Restored elsewhere, those words "
    "show the author recorded before it."
)
LEFT_OUT = (
    "The authorship record does not hold the text of 001-first, so this backup leaves it out."
)


@pytest.fixture
def bundle(tmp_path):
    return tmp_path / "b.tar.gz"


def _by_agent(draft, text):
    start(draft, Run("codex", "s1"))
    write(draft, text)
    finish(draft, Run("codex", "s1", skill="survey-writer"))


def _snap(draft, label="first"):
    return _versions.take(draft, trigger=snapshots.MANUAL, label=label, with_dossier=True)


def _by_person(draft, text):
    write(draft, text)
    person_step(draft)


def _agents_draft(name="ch.md"):
    draft = make_draft(name=name)
    _by_agent(draft, f"{TEN}\n")
    return draft


@pytest.fixture
def draft(isolated_config):
    path = _agents_draft()
    _snap(path)
    return path


def _members(archive):
    with tarfile.open(archive) as tar:
        return {member.name: tar.extractfile(member).read() for member in tar if not member.isdir()}


def _packed(archive, members):
    with tarfile.open(archive, "w:gz") as tar:
        for name, data in members.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))


def _journal_name(name="person"):
    return f"dossiers/{NAME}/authorship/journal/{name}.jsonl"


def _kinds(draft):
    return [entry["kind"] for entry in _store.load(draft).entries]


def test_a_versions_backup_carries_no_word_written_after_it(draft, bundle, notes):
    _by_person(draft, f"{TEN} zebra\n")
    _snap(draft, "second")
    out, count = _archive.export([NAME], bundle, at="1")

    held = _members(out)
    assert not [name for name, data in held.items() if b"zebra" in data]
    assert b"three" in held[_journal_name()]
    assert count == len(held)
    assert [name for name in held if "authorship" in name] == [_journal_name()]
    assert notes == []


def test_nor_a_word_only_another_line_of_work_or_a_cut_text_holds(draft, bundle):
    _by_person(draft, f"{TEN} zebra\n")
    _snap(draft, "second")
    _by_person(draft, f"{TEN}\n")
    _snap(draft, "third")
    out, _ = _archive.export([NAME], bundle, at="3")
    shutil.rmtree(config.CONTENT_DIR)
    _archive.restore(out, force=True)

    assert not [name for name, data in _members(out).items() if b"zebra" in data]
    assert shares_of(draft) == (0, 10)
    assert not labelled(draft, []).unrecorded


def test_nor_a_co_authors_version_with_an_earlier_number(draft, bundle):
    base = _store.load(draft).entries
    _by_person(draft, f"{TEN} here\n")
    _snap(draft, "here")
    ours = journal(draft)
    shutil.rmtree(_files.folder(draft))
    add_lines(draft, "person", base)
    write(draft, f"{TEN} zebra\n")
    with writing_as("ana"):
        _snap(draft, "there")
    versions = dossier_dir(draft) / "versions"
    (versions / "003-there").rename(versions / "002-there")
    manifest = versions / "002-there" / "snapshot.json"
    manifest.write_text(manifest.read_text("utf-8").replace('"number": 3', '"number": 2'), "utf-8")
    add_lines(draft, "person", ours[len(base) :])

    out, _ = _archive.export([NAME], bundle, at="here")
    held = _members(out)
    assert b"here" in held[f"drafts/{NAME}.md"]
    assert not [name for name, data in held.items() if b"zebra" in data]


def test_every_authors_lines_up_to_the_version_come_from_their_own_file(draft):
    with writing_as("ana"):
        _by_person(draft, f"{TEN} eleven\n")
    snap = _snap(draft, "second")
    whole = {path.name: path.read_bytes() for path in _files.journal_files(draft)}
    with writing_as("ben"):
        _by_person(draft, f"{TEN} zebra\n")
    with (_files.folder(draft) / "journal" / "ana.jsonl").open("ab") as handle:
        handle.write(b'{"id": "to')

    assert journal_upto(draft, snap) == whole


def test_a_line_that_repeats_an_id_is_never_a_way_in(draft):
    snap = snapshots.resolve(draft, "1")
    first = journal(draft)[0]
    held = journal_upto(draft, snap)
    add_lines(draft, "zed", [first | {"ops": [["i", "zebra"]]}])

    assert journal_upto(draft, snap) == held


def _moved(draft, **ahead):
    """The last entry, as if written that much later."""
    path = _files.journal_path(draft)
    *held, last = journal(draft)
    last["at"] = (datetime.now(UTC) + timedelta(**ahead)).strftime("%Y-%m-%dT%H:%M:%SZ")
    path.unlink()
    add_lines(draft, "person", [*held, last])


def _back_on_an_empty_project(bundle, ref="1"):
    out, _ = _archive.export([NAME], bundle, at=ref)
    shutil.rmtree(config.CONTENT_DIR)
    _archive.restore(out, force=True)


@pytest.fixture(params=["XXX9", "XXX0", "XXX-9"])
def zone(request, monkeypatch):
    if not hasattr(time, "tzset"):
        pytest.skip("this system sets no time zone for one process")
    monkeypatch.setenv("TZ", request.param)
    time.tzset()
    yield
    monkeypatch.undo()
    time.tzset()


def test_a_declaration_made_before_the_version_comes_back(isolated_config, zone, bundle, notes):
    draft = make_draft(f"{TEN}\n")
    declare(draft, Claim("ana"))
    declare(draft, Claim("ben"))
    _snap(draft)
    _back_on_an_empty_project(bundle)

    assert by_author(labelled(draft, [])) == {"declared:ben": 10}
    assert _kinds(draft) == ["edit", "declare", "declare"]
    assert notes == []


def test_a_declaration_made_after_the_version_is_left_out(isolated_config, zone, bundle, notes):
    draft = make_draft(f"{TEN}\n")
    _snap(draft)
    declare(draft, Claim("ana"))
    _moved(draft, minutes=1)
    _back_on_an_empty_project(bundle)

    assert by_author(labelled(draft, [])) == {"person": 10}
    assert _kinds(draft) == ["edit"]
    assert notes == [DROPPED]


def _in_zone(monkeypatch, name):
    if not hasattr(time, "tzset"):
        pytest.skip("this system sets no time zone for one process")
    monkeypatch.setenv("TZ", name)
    time.tzset()


@pytest.mark.parametrize("old", [False, True])
def test_a_version_exported_in_another_zone_keeps_the_declaration(
    isolated_config, zone, bundle, notes, monkeypatch, old
):
    _in_zone(monkeypatch, "XXX-9")
    draft = make_draft(f"{TEN}\n")
    declare(draft, Claim("ana"))
    snap = _snap(draft)
    if old:
        held = json.loads(snap.manifest.read_text(encoding="utf-8"))
        held["taken_at"] = held["taken_at"][:19]
        snap.manifest.write_text(json.dumps(held), encoding="utf-8")
    _in_zone(monkeypatch, "XXX-12")
    _back_on_an_empty_project(bundle)

    assert by_author(labelled(draft, [])) == {"declared:ana": 10}
    assert notes == []


def test_two_machines_declarations_come_back_with_what_joins_them(isolated_config, bundle, notes):
    draft = make_draft(f"{TEN}\n")
    person_step(draft)
    base = _store.load(draft).entries
    declare(draft, Claim("ana"))
    theirs = journal(draft)[len(base) :]
    shutil.rmtree(_files.folder(draft))
    add_lines(draft, "person", base)
    declare(draft, Claim("ben"))
    add_lines(draft, "zed", theirs)
    declare(draft, Claim("cal"))
    _snap(draft)
    _back_on_an_empty_project(bundle)

    assert by_author(labelled(draft, [])) == {"declared:cal": 10}
    assert _kinds(draft) == ["edit", "declare", "declare", "merge", "declare"]
    assert notes == []


def test_a_declaration_past_words_that_were_cut_is_left_out_and_said(
    isolated_config, bundle, notes
):
    draft = make_draft(f"{TEN}\n")
    person_step(draft)
    _by_person(draft, f"{TEN} zebra\n")
    _by_person(draft, f"{TEN}\n")
    declare(draft, Claim("ana"))
    _snap(draft)
    out, _ = _archive.export([NAME], bundle, at="1")

    assert not [name for name, data in _members(out).items() if b"zebra" in data]
    assert notes == [DROPPED]


def test_a_manifest_with_no_readable_time_keeps_the_declaration(isolated_config, bundle):
    draft = make_draft(f"{TEN}\n")
    declare(draft, Claim("ana"))
    snap = _snap(draft)
    held = json.loads(snap.manifest.read_text(encoding="utf-8"))
    snap.manifest.write_text(json.dumps(held | {"taken_at": "then"}), encoding="utf-8")
    _back_on_an_empty_project(bundle)

    assert by_author(labelled(draft, [])) == {"declared:ana": 10}


def test_a_draft_with_no_journal_says_nothing(draft, bundle, notes):
    shutil.rmtree(_files.folder(draft))
    out, _ = _archive.export([NAME], bundle, at="1")

    assert notes == []
    assert not [name for name in _members(out) if "authorship" in name]


def test_a_journal_without_that_text_is_left_out_and_said(draft, bundle, notes):
    shutil.rmtree(_files.folder(draft))
    write(draft, "zebra\n")
    shutil.move(dossier_dir(draft) / "versions", config.CONTENT_DIR / "kept")
    person_step(draft)
    shutil.move(config.CONTENT_DIR / "kept", dossier_dir(draft) / "versions")
    out, _ = _archive.export([NAME], bundle, at="1")

    assert notes == [LEFT_OUT]
    assert not [name for name in _members(out) if "authorship" in name]


@pytest.mark.parametrize(
    ("entry", "said"),
    [
        ({"v": 1, "kind": "edit"}, "is damaged: KeyError('id') in an entry."),
        ({"v": 9, "kind": "edit"}, "was written by a newer version of chitragupta."),
    ],
)
def test_a_journal_that_cannot_be_read_is_left_out_and_said(draft, bundle, notes, entry, said):
    add_lines(draft, "zed", [entry])
    out, _ = _archive.export([NAME], bundle, at="1")

    assert _members(out)[f"drafts/{NAME}.md"] == f"{TEN}\n".encode()
    assert not [name for name in _members(out) if "authorship" in name]
    named = f"The authorship journal of {draft_relpath(draft)}"
    assert notes == [f"{named} {said} This backup leaves it out."]


def test_restoring_a_version_keeps_its_authors(draft, bundle, notes):
    was = shares_of(draft)
    _by_person(draft, HALF)
    out, _ = _archive.export([NAME], bundle, at="1")
    _archive.restore(out, force=True)

    assert was == shares_of(draft) == (0, 10)
    assert _kinds(draft) == ["edit", "edit", "restore"]
    assert not labelled(draft, []).unrecorded
    assert notes == []


def test_the_next_agent_is_not_credited_with_a_restore(draft, bundle):
    out, _ = _archive.export([NAME], bundle, at="1")
    _by_person(draft, HALF)
    start(draft, Run("codex", "s2"))
    _archive.restore(out, force=True)
    write(draft, f"{TEN} eleven\n")
    finish(draft, Run("codex", "s2"))

    assert sorted(by_author(labelled(draft, [])).values()) == [1, 10]


def test_words_not_yet_recorded_are_recorded_before_they_go(draft, bundle):
    out, _ = _archive.export([NAME], bundle, at="1")
    write(draft, f"{TEN} eleven\n")
    _archive.restore(out, force=True)

    assert _kinds(draft) == ["edit", "edit", "restore"]
    assert "eleven" in json.dumps(journal(draft)[1])


def test_a_restore_that_changes_no_text_records_nothing(draft, bundle):
    out, _ = _archive.export([NAME], bundle, at="1")
    before = _files.journal_path(draft).read_bytes()
    _archive.restore(out, force=True)

    assert _files.journal_path(draft).read_bytes() == before


def test_restoring_it_where_there_is_no_draft_keeps_its_authors(draft, bundle):
    _by_person(draft, HALF)
    out, _ = _archive.export([NAME], bundle, at="1")
    shutil.rmtree(dossier_dir(draft))
    draft.unlink()
    _archive.restore(out, force=True)

    assert shares_of(draft) == (0, 10)
    assert _kinds(draft) == ["edit"]


def test_a_deleted_draft_comes_back_to_the_journal_it_left(draft, bundle):
    _by_person(draft, HALF)
    out, _ = _archive.export([NAME], bundle, at="1")
    draft.unlink()
    _archive.restore(out, force=True)

    assert shares_of(draft) == (0, 10)
    assert _kinds(draft) == ["edit", "edit", "restore"]


def test_a_draft_here_with_no_journal_takes_the_archives(draft, bundle):
    out, _ = _archive.export([NAME], bundle, at="1")
    shutil.rmtree(_files.folder(draft))
    write(draft, HALF)
    _archive.restore(out, force=True)

    assert shares_of(draft) == (0, 10)
    assert _kinds(draft) == ["edit"]


def test_restoring_a_whole_backup_keeps_its_authors(draft, bundle):
    _by_person(draft, f"{TEN} eleven\n")
    was = shares_of(draft)
    out, _ = _archive.export([NAME], bundle)
    _by_person(draft, HALF)
    _archive.restore(out, force=True)

    assert shares_of(draft) == was == (1, 10)
    assert draft.read_text(encoding="utf-8") == f"{TEN} eleven\n"


def test_a_co_authors_new_journal_is_there_before_the_return(draft, bundle):
    with writing_as("ana"):
        _by_person(draft, f"{TEN} eleven\n")
    out, _ = _archive.export([NAME], bundle)
    (_files.folder(draft) / "journal" / "ana.jsonl").unlink()
    _by_person(draft, HALF)
    _archive.restore(out, force=True)

    assert by_author(labelled(draft, []))["ana"] == 1
    assert _kinds(draft)[-1] == "restore"


def test_a_backup_with_no_journal_is_the_restoring_persons_edit(draft, bundle):
    _packed(bundle, {f"drafts/{NAME}.md": b"brand new words\n"})
    _archive.restore(bundle, force=True)

    assert shares_of(draft) == (3, 0)
    assert _kinds(draft) == ["edit", "edit"]


def test_a_backup_from_an_older_release_leaves_its_label_caches_behind(draft, bundle):
    was = shares_of(draft)
    out, _ = _archive.export([NAME], bundle)
    folder = f"dossiers/{NAME}/authorship"
    caches = {f"{folder}/{name}": b"stale" for name in ("labels.json", "head.md", "open.json")}
    _packed(bundle, _members(out) | caches)
    _by_person(draft, HALF)
    plan = _archive.restore(out, force=True)

    assert shares_of(draft) == was
    assert not [path for path in tree(config.CONTENT_DIR) if path.endswith("open.json")]
    assert not {"labels.json", "head.md"} & {path.name for path in plan.new + plan.overwrite}
    assert (_files.folder(draft) / "head.md").read_text(encoding="utf-8") == f"{TEN}\n"


def test_no_backup_holds_a_machines_own_files(draft, bundle):
    named = make_draft("text\n", name="authorship/head.md")
    (config.DOSSIERS_DIR / "authorship").mkdir()
    (config.DOSSIERS_DIR / "authorship" / "head.md").write_bytes(b"mine")
    start(draft, Run("codex", "s1"))
    out, _ = _archive.export([], bundle)
    held = _members(out)

    assert {path.name for path in _files.folder(draft).glob("*.*")} >= {"labels.json", "head.md"}
    assert not [name for name in held if name.endswith(("labels.json", "open.json", ".lock"))]
    assert f"dossiers/{NAME}/authorship/head.md" not in held
    assert held["dossiers/authorship/head.md"] == b"mine"
    assert held[f"drafts/{named.relative_to(config.DRAFTS_DIR).as_posix()}"] == b"text\n"


def test_a_dry_run_writes_nothing(draft, bundle):
    out, _ = _archive.export([NAME], bundle, at="1")
    _by_person(draft, HALF)
    write(draft, "unrecorded\n")
    before = tree(config.CONTENT_DIR)
    _archive.restore(out)

    assert tree(config.CONTENT_DIR) == before


def test_every_draft_in_the_archive_keeps_its_own(isolated_config, bundle, notes):
    drafts = [_agents_draft(f"{name}.md") for name in "abc"]
    out, _ = _archive.export([], bundle)
    for draft in drafts:
        _by_person(draft, HALF)
    add_lines(drafts[1], "zed", [{"v": 9, "kind": "edit"}])
    drafts[2].unlink()
    _archive.restore(out, force=True)

    assert [draft.read_text(encoding="utf-8") for draft in drafts] == [f"{TEN}\n"] * 3
    assert [shares_of(drafts[0]), shares_of(drafts[2])] == [(0, 10)] * 2
    assert len(notes) == 1
    assert notes[0].startswith("[warning] authorship of b.md was not recorded: ")
    assert notes[0].endswith("was written by a newer version of chitragupta.")


def test_a_damaged_journal_here_never_stops_the_text(draft, bundle, notes):
    out, _ = _archive.export([NAME], bundle, at="1")
    _by_person(draft, HALF)
    add_lines(draft, "zed", [{"v": 1}])
    before = _files.journal_path(draft).read_bytes()
    assert _archive.restore(out, force=True).performed

    assert draft.read_text(encoding="utf-8") == f"{TEN}\n"
    assert _files.journal_path(draft).read_bytes() == before
    assert len(notes) == 1 and "is damaged" in notes[0]


def test_a_journal_a_carry_still_has_to_place_is_left_alone(draft, bundle, notes):
    _by_person(draft, HALF)
    path = _files.journal_path(draft)
    before = path.read_bytes()
    _packed(bundle, {f"drafts/{NAME}.md": f"{TEN}\n".encode()})
    journal_dir().mkdir(parents=True)
    steps = {"steps": [{"path": _relative(path)}]}
    (journal_dir() / "t1.committed.json").write_text(json.dumps(steps), encoding="utf-8")
    _archive.restore(bundle, force=True)

    assert draft.read_text(encoding="utf-8") == f"{TEN}\n"
    assert path.read_bytes() == before
    assert len(notes) == 1 and "an unfinished carry, Undo or rollback" in notes[0]


def test_a_journal_another_command_is_writing_is_not_joined_and_said(
    draft, bundle, notes, monkeypatch
):
    monkeypatch.setattr(_files, "WAIT_SECONDS", 0)
    out, _ = _archive.export([NAME], bundle, at="1")
    _by_person(draft, HALF)
    before = _files.journal_path(draft).read_bytes()
    with _file_lock.held(_files.folder(draft) / ".lock"):
        _archive.restore(out, force=True)

    assert draft.read_text(encoding="utf-8") == f"{TEN}\n"
    assert _files.journal_path(draft).read_bytes() == before
    assert notes == [
        f"[warning] {draft_relpath(_files.journal_path(draft))} was not joined with the "
        "backup's: another command is recording it",
        "[warning] authorship of ch.md was not recorded: another command is recording it",
    ]


@pytest.fixture
def waits(monkeypatch):
    found = []
    monkeypatch.setattr(_files, "WAIT_SECONDS", -1)
    monkeypatch.setattr(_file_lock, "_pause", lambda: found.append(1))
    return found


@pytest.mark.parametrize("gone", [(), (".md",), (".tex",), (".md", ".tex")])
def test_two_drafts_of_one_dossier_never_wait_on_each_other(draft, bundle, notes, waits, gone):
    paper = draft.with_suffix(".tex")
    _by_agent(paper, "alpha beta\n")
    out, _ = _archive.export([], bundle)
    _by_person(draft, HALF)
    _by_person(paper, "alpha gamma\n")
    for suffix in gone:
        draft.with_suffix(suffix).unlink()
    _archive.restore(out, force=True)

    assert (draft.read_text("utf-8"), paper.read_text("utf-8")) == (f"{TEN}\n", "alpha beta\n")
    assert _kinds(draft)[-2:] == ["restore", "restore"]
    assert (shares_of(draft), shares_of(paper)) == ((0, 10), (0, 2))
    assert (notes, waits) == ([], [])


def test_a_lock_that_cannot_be_opened_never_stops_the_text(draft, bundle, notes):
    out, _ = _archive.export([NAME], bundle, at="1")
    _by_person(draft, HALF)
    lock = _files.folder(draft) / ".lock"
    lock.unlink()
    lock.mkdir()
    _archive.restore(out, force=True)

    assert draft.read_text(encoding="utf-8") == f"{TEN}\n"
    assert len(notes) == 2
    assert "was not joined with the backup's: " in notes[0]
    assert "authorship of ch.md was not recorded: " in notes[1]


def test_a_busy_dossier_is_waited_for_once(draft, bundle, notes, waits):
    with writing_as("ana"):
        _by_person(draft, f"{TEN} eleven\n")
    _by_person(draft.with_suffix(".tex"), "alpha beta\n")
    out, _ = _archive.export([], bundle)
    with _file_lock.held(_files.folder(draft) / ".lock"):
        _archive.restore(out, force=True)

    assert len(waits) == 1
    assert [note.split(": ")[-1] for note in notes] == ["another command is recording it"] * 4


def test_a_dossier_that_turns_busy_is_waited_for_once(draft, bundle, notes, monkeypatch):
    with writing_as("ana"):
        _by_person(draft, f"{TEN} eleven\n")
    out, _ = _archive.export([], bundle)
    asked = []

    def busy(path, incoming):
        asked.append(path)
        raise _file_lock.Busy

    monkeypatch.setattr(authorship, "join_lines", busy)
    _archive.restore(out, force=True)

    assert len(asked) == 1
    assert len(notes) == 3


def test_a_journal_that_cannot_be_joined_never_stops_the_text(draft, bundle, notes, monkeypatch):
    out, _ = _archive.export([NAME], bundle, at="1")
    _by_person(draft, HALF)

    def full(path, incoming):
        raise OSError("disk full")

    monkeypatch.setattr(authorship, "join_lines", full)
    _archive.restore(out, force=True)

    assert draft.read_text(encoding="utf-8") == f"{TEN}\n"
    assert shares_of(draft) == (0, 10)
    named = draft_relpath(_files.journal_path(draft))
    assert notes == [f"[warning] {named} was not joined with the backup's: disk full"]


def test_a_journal_another_command_lets_go_of_is_joined(draft, bundle, notes, monkeypatch):
    out, _ = _archive.export([NAME], bundle)
    path = _files.journal_path(draft)
    path.write_bytes(b"")
    lock = _file_lock.held(path.parent.parent / ".lock")
    lock.__enter__()
    monkeypatch.setattr(_file_lock.time, "sleep", lambda _: lock.__exit__(None, None, None))
    monkeypatch.setattr(_file_lock, "_pause", lambda: None)
    _archive.restore(out, force=True)

    assert _kinds(draft)[0] == "edit"
    assert shares_of(draft) == (0, 10)
    assert notes == []


def test_a_draft_that_is_no_text_is_restored_and_said(draft, bundle, notes):
    _packed(bundle, {f"drafts/{NAME}.md": b"\xff\xfe"})
    before = _files.journal_path(draft).read_bytes()
    _archive.restore(bundle, force=True)

    assert draft.read_bytes() == b"\xff\xfe"
    assert _files.journal_path(draft).read_bytes() == before
    assert notes == [
        "[warning] authorship of ch.md was not recorded: the backup's copy is not UTF-8"
    ]


def test_labels_that_cannot_be_written_never_hide_the_restore(draft, bundle, notes, monkeypatch):
    out, _ = _archive.export([NAME], bundle, at="1")
    _by_person(draft, HALF)

    def full(path, data):
        raise OSError("disk full")

    monkeypatch.setattr(_authorship, "write_atomically", full)
    assert _archive.restore(out, force=True).performed

    assert draft.read_text(encoding="utf-8") == f"{TEN}\n"
    assert shares_of(draft) == (0, 10)
    assert notes[0] == (
        f"[warning] The text was restored, but {draft_relpath(_files.journal_path(draft))} could "
        "not be written: disk full"
    )


def test_clashing_version_numbers_are_both_kept(draft, bundle):
    write(draft, f"{TEN} there\n")
    there = _snap(draft, "there")
    out, _ = _archive.export([NAME], bundle)
    shutil.rmtree(there.path)
    write(draft, f"{TEN} here\n")
    _snap(draft, "here")
    _archive.restore(out, force=True)

    names = [snap.path.name for snap in snapshots.list_versions(draft)]
    assert names == ["001-first", "002-here", "002-there"]


def test_a_waiting_save_is_recorded_before_the_return(draft, bundle):
    out, _ = _archive.export([NAME], bundle, at="1")
    after = f"{TEN} saved\n"
    with writing_as("ana"), saved(draft, draft.read_bytes(), after.encode()):
        write(draft, after)
    _archive.restore(out, force=True)

    assert _files.pending_files(draft) == []
    assert shares_of(draft) == (0, 10)
    assert _kinds(draft) == ["edit", "edit", "restore"]
