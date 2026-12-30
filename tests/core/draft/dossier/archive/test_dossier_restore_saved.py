import errno
import shutil
import tarfile
import time

import pytest

from chitragupta.core import config, events
from chitragupta.core.draft.dossier.known_words import known_words, mark_known
from chitragupta.core.draft import dossier
from chitragupta.core.draft.authorship import person_step
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier.archive import (
    _authorship,
    _saved,
    build_dossier_restore,
    export,
)
from chitragupta.core.draft.dossier.archive.backups import build_dossier_backups, check_upload
from chitragupta.core.draft.dossier.archive._saved import dossiers_in
from chitragupta.core.draft.dossier._rollback import take_webapp_snapshot
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import MANUAL
from tests.archive_kit import tar_of, tar_with
from tests.fixed_day import DAY, fix_day

SAVED = f"drafts-before-restore-{DAY}.tar.gz"
PLANNED = "What is here now of {} is saved first, in a new backup file in the project folder."
HOLDS = "no drafts, files of 1 dossier"
DONE = "What was here of {} was saved first, in {}."


@pytest.fixture(autouse=True)
def _one_day(monkeypatch):
    fix_day(monkeypatch, _saved)


@pytest.fixture
def draft(isolated_config, monkeypatch):
    path = config.DRAFTS_DIR / "topic" / "survey.md"
    path.parent.mkdir(parents=True)
    path.write_text("# A survey\n\nBefore.\n", encoding="utf-8")
    dossier.init(path, "survey")
    monkeypatch.chdir(config.PROJECT_ROOT)
    return path


@pytest.fixture
def archive(draft):
    export([], config.PROJECT_ROOT / "drafts-old.tar.gz")
    return "drafts-old.tar.gz"


def _changed(draft):
    evidence = dossier.dossier_dir(draft) / "evidence.md"
    evidence.write_text("## Written since\n", encoding="utf-8", newline="\n")
    (dossier.dossier_dir(draft) / "rejected.md").write_bytes(b"kept\r\nas it is \xff\n")


def _files(folder=None):
    folder = folder or config.CONTENT_DIR
    return {
        path.relative_to(folder).as_posix(): path.read_bytes()
        for path in folder.rglob("*")
        if path.is_file()
    }


def _backups():
    return sorted(path.name for path in config.PROJECT_ROOT.glob("*.t*") if "gz" in path.name)


def _held(name):
    with tarfile.open(config.PROJECT_ROOT / name) as tar:
        return {m.name: tar.extractfile(m).read() for m in tar.getmembers() if m.isfile()}


def test_a_dossier_whose_draft_is_gone_is_saved_and_comes_back_byte_for_byte(archive, draft):
    _changed(draft)
    draft.unlink()
    before = _files(dossier.dossier_dir(draft))
    payload = build_dossier_restore(archive, force=True)
    assert (payload["saved"], payload["notes"]) == (SAVED, [DONE.format("topic/survey", SAVED)])
    assert _files(dossier.dossier_dir(draft)) != before
    build_dossier_restore(SAVED, force=True)
    after = _files(dossier.dossier_dir(draft))
    assert {name: after[name] for name in before} == before


def test_the_words_its_reader_knows_go_out_and_come_back_with_the_dossier(archive, draft):
    mark_known(draft, "ece-me", "broker", "It reads from a broker.", False)
    draft.unlink()
    build_dossier_restore(archive, force=True)
    assert known_words(draft, "ece-me").words == []
    build_dossier_restore(SAVED, force=True)
    (word,) = known_words(draft, "ece-me").words
    assert (word.term, word.sentences) == ("broker", ("It reads from a broker.",))


def test_a_draft_that_is_here_is_saved_with_its_dossier(archive, draft):
    _changed(draft)
    draft.write_text("# Mine\n", encoding="utf-8")
    assert build_dossier_restore(archive, force=True)["saved"] == SAVED
    held = _held(SAVED)
    assert held["drafts/topic/survey.md"].decode().split() == ["#", "Mine"]
    assert held["dossiers/topic/survey/evidence.md"] == b"## Written since\n"


def test_a_draft_its_caller_keeps_as_a_snapshot_is_not_saved_again(archive, draft):
    payload = build_dossier_restore(archive, force=True, snapshots=True)
    assert (payload["saved"], payload["notes"], _backups()) == (None, [], [archive])


def test_a_draft_no_snapshot_can_keep_is_saved(archive, draft):
    shutil.rmtree(dossier.dossier_dir(draft))
    draft.write_text("# Mine\n", encoding="utf-8")
    assert build_dossier_restore(archive, force=True, snapshots=True)["saved"] == SAVED
    assert set(_held(SAVED)) == {"drafts/topic/survey.md"}


def _put(name, data):
    path = config.CONTENT_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(data)
    return path


def _edited(draft, *names, gone=()):
    """A backup, then each of `names` edited and each of `gone` deleted."""
    for name in names:
        _put(name, b"theirs")
    export([], config.PROJECT_ROOT / "drafts-old.tar.gz")
    for name in names:
        _put(name, b"mine!!")
    for path in gone:
        shutil.rmtree(path) if path.is_dir() else path.unlink()


LOOP = "drafts/topic/figures/loop"


@pytest.mark.parametrize("snapshots", [True, False])
@pytest.mark.parametrize(
    ("marker", "gone", "names"),
    [
        ("", "", [f"{LOOP}.tex", f"{LOOP}.png"]),
        ("", "draft and dossier", [f"{LOOP}.tex", f"{LOOP}.png"]),
        ("", "", ["review/topic/survey.accepted.json", "review/topic/survey.agenda.md"]),
        ("", "draft and dossier", ["review/topic/survey.accepted.json"]),
        ("", "", ["dossiers/topic/survey/versions/notes.txt"]),
        ("", "", ["dossiers/topic/survey/versions/001-first/dossier/scope.md"]),
        ("", "", ["dossiers/topic/survey/extra/deep/notes.md"]),
        ("\n<!-- figure: figures/loop -->\n", "", [f"{LOOP}.png"]),
    ],
)
def test_a_file_no_snapshot_holds_is_saved_and_comes_back(draft, snapshots, marker, gone, names):
    draft.write_text(f"# Text\n{marker}", encoding="utf-8")
    _put(f"{LOOP}.txt", b"same")
    take(draft, trigger=MANUAL, label="first", with_dossier=True)
    _edited(draft, *names, gone=(draft, dossier.dossier_dir(draft)) if gone else ())
    if snapshots and not gone:
        take_webapp_snapshot(draft, "test")
    saved = build_dossier_restore("drafts-old.tar.gz", force=True, snapshots=snapshots)["saved"]
    assert saved == SAVED and _held(SAVED) == dict.fromkeys(names, b"mine!!")
    build_dossier_restore(SAVED, force=True)
    files = _files()
    assert {files[name] for name in names} == {b"mine!!"}


def test_a_figure_the_snapshot_holds_is_not_saved_again(draft):
    draft.write_text("# Text\n\n<!-- figure: figures/loop -->\n", encoding="utf-8")
    _edited(draft, f"{LOOP}.tex")
    planned = build_dossier_restore("drafts-old.tar.gz", snapshots=True)
    assert planned["notes"] == []
    take_webapp_snapshot(draft, "test")
    payload = build_dossier_restore("drafts-old.tar.gz", force=True, snapshots=True)
    assert payload["saved"] is None


def test_a_snapshot_is_asked_what_it_holds_and_not_believed(draft):
    draft.write_text("# Text\n\n<!-- figure: figures/loop -->\n", encoding="utf-8")
    _edited(draft, f"{LOOP}.tex")
    snap = take_webapp_snapshot(draft, "test")
    (snap.path / "figures" / "loop.tex").write_bytes(b"other")
    build_dossier_restore("drafts-old.tar.gz", force=True, snapshots=True)
    assert _held(SAVED) == {f"{LOOP}.tex": b"mine!!"}


def test_a_snapshot_that_cannot_be_asked_holds_nothing(draft):
    _edited(draft, "drafts/topic/other.md")
    snap = take_webapp_snapshot(draft, "test")
    snap.manifest.write_bytes(b"not json")
    payload = build_dossier_restore("drafts-old.tar.gz", force=True, snapshots=True)
    assert (payload["saved"], set(_held(SAVED))) == (SAVED, {"drafts/topic/other.md"})


def test_both_drafts_of_one_dossier_are_in_their_own_snapshots(draft):
    names = ("drafts/topic/survey.md", "drafts/topic/survey.tex")
    _edited(draft, *names)
    for name in names:
        take_webapp_snapshot(config.CONTENT_DIR / name, "test")
    payload = build_dossier_restore("drafts-old.tar.gz", force=True, snapshots=True)
    assert payload["saved"] is None


def test_the_dossier_of_a_gone_draft_in_another_drafts_folder_is_saved(draft):
    inner = _put("drafts/topic/survey/s.md", b"inner\n")
    dossier.init(inner, "survey")
    scope = "dossiers/topic/survey/s/scope.md"
    _edited(draft, scope, gone=(inner,))
    take_webapp_snapshot(draft, "test")
    payload = build_dossier_restore("drafts-old.tar.gz", force=True, snapshots=True)
    assert _held(SAVED) == {scope: b"mine!!"}
    assert payload["notes"] == [DONE.format("topic/survey/s", SAVED)]


def test_renders_are_not_saved(draft):
    _put("rendered/topic/survey.pdf", b"theirs")
    export([], config.PROJECT_ROOT / "drafts-old.tar.gz", with_rendered=True)
    _put("rendered/topic/survey.pdf", b"mine")
    payload = build_dossier_restore("drafts-old.tar.gz", force=True)
    assert (payload["saved"], "content/rendered/topic/survey.pdf" in payload["overwrite"]) == (
        None,
        True,
    )


def test_what_a_backup_holds_of_feedback_is_not_unpacked(draft):
    name = "dossiers/topic/survey/feedback.json"
    mine = _put(name, b"mine")
    tar_with(config.PROJECT_ROOT / "drafts-old.tar.gz", {name: b"theirs"})
    payload = build_dossier_restore("drafts-old.tar.gz", force=True)
    assert (payload["overwrite"], payload["saved"], mine.read_bytes()) == ([], None, b"mine")


def test_the_last_of_two_files_with_one_name_is_compared(draft):
    first, last = tarfile.TarInfo("drafts/topic/survey.md"), "drafts/topic/survey.md"
    tar_of(config.PROJECT_ROOT / "drafts-old.tar.gz", first, last)
    draft.write_bytes(b"")
    assert build_dossier_restore("drafts-old.tar.gz", force=True)["saved"] is None


def test_a_file_behind_a_link_is_saved_and_comes_back(draft):
    kept = _put("kept.md", b"mine!!")
    figure = _put(f"{LOOP}.png", b"theirs")
    export([], config.PROJECT_ROOT / "drafts-old.tar.gz")
    figure.unlink()
    try:
        figure.symlink_to(kept)
    except OSError:
        pytest.skip("symlinks not supported here")
    build_dossier_restore("drafts-old.tar.gz", force=True)
    build_dossier_restore(SAVED, force=True)
    assert figure.read_bytes() == b"mine!!"


def test_several_drafts_go_into_one_file_and_each_is_named(draft):
    other = draft.with_name("other.md")
    other.write_text("# Other\n", encoding="utf-8")
    dossier.init(other, "survey")
    export([], config.PROJECT_ROOT / "drafts-both.tar.gz")
    other.write_text("# Mine\n", encoding="utf-8")
    _changed(draft)
    draft.unlink()
    payload = build_dossier_restore("drafts-both.tar.gz", force=True)
    assert payload["notes"] == [DONE.format("topic/other, topic/survey", SAVED)]
    assert {"drafts/topic/other.md", "dossiers/topic/survey/evidence.md"} <= set(_held(SAVED))


def test_nothing_to_overwrite_saves_nothing(archive, draft):
    shutil.rmtree(config.CONTENT_DIR)
    payload = build_dossier_restore(archive, force=True)
    assert (payload["saved"], payload["notes"], _backups()) == (None, [], [archive])


def test_a_restore_that_changes_no_byte_saves_nothing(archive, draft):
    payload = build_dossier_restore(archive, force=True)
    assert (payload["saved"], payload["notes"], _backups()) == (None, [], [archive])


def test_a_dry_run_says_what_would_be_saved_and_writes_nothing(archive, draft):
    _changed(draft)
    draft.unlink()
    before = _files()
    payload = build_dossier_restore(archive)
    assert (payload["saved"], payload["notes"]) == (None, [PLANNED.format("topic/survey")])
    assert (_files(), _backups()) == (before, [archive])


def test_the_saved_file_never_takes_a_name_in_use(archive, draft):
    shutil.copy(archive, SAVED)
    _changed(draft)
    held = (config.PROJECT_ROOT / SAVED).read_bytes()
    payload = build_dossier_restore(SAVED, force=True)
    assert payload["saved"] == SAVED.replace(".tar.gz", "-2.tar.gz")
    assert (config.PROJECT_ROOT / SAVED).read_bytes() == held


@pytest.mark.parametrize(
    ("failure", "said"),
    [
        (OSError(errno.ENOSPC, "No space left", "x"), "The disk is full"),
        (OSError("odd"), "odd"),
    ],
)
def test_a_save_that_fails_refuses_the_restore_and_leaves_all_as_it_was(
    archive, draft, monkeypatch, failure, said
):
    _changed(draft)
    before = _files()

    def full(_self, _path, arcname):
        raise failure

    monkeypatch.setattr(tarfile.TarFile, "add", full)
    with pytest.raises(DossierError, match="^Nothing was restored") as refused:
        build_dossier_restore(archive, force=True)
    assert said in str(refused.value)
    assert (_files(), _backups()) == (before, [archive])
    assert list(config.PROJECT_ROOT.glob(".upload-*")) == []


def test_a_draft_that_is_not_text_does_not_stop_its_restore(archive, draft):
    person_step(draft)
    draft.write_bytes(b"\xff\xfe\x00")
    assert build_dossier_restore(archive, force=True)["saved"] == SAVED
    assert _held(SAVED)["drafts/topic/survey.md"] == b"\xff\xfe\x00"
    assert "Before." in draft.read_text(encoding="utf-8")


def test_a_file_with_a_dossier_alone_is_listed_with_its_draft_and_can_be_sent(archive, draft):
    _changed(draft)
    draft.unlink()
    build_dossier_restore(archive, force=True)
    everything = build_dossier_backups()["backups"]
    assert [each["holds"] for each in everything if each["archive"] == SAVED] == [HOLDS]
    mine = build_dossier_backups(str(draft))["backups"]
    assert [each["holds"] for each in mine if each["archive"] == SAVED] == [HOLDS]
    check_upload(SAVED, str(draft))


def test_two_dossiers_alone_are_counted(draft):
    names = ("dossiers/a/scope.md", "dossiers/a/versions/001/scope.md", "dossiers/b/c/x.md")
    tar_of(config.PROJECT_ROOT / "drafts-a.tar.gz", *names)
    assert build_dossier_backups()["backups"][0]["holds"] == "no drafts, files of 2 dossiers"


def test_a_dossier_in_another_dossiers_folder_is_told_from_what_that_one_keeps():
    names = (
        "dossiers/t/scope.md",
        "dossiers/t/s/evidence.md",
        "dossiers/t/notes/x.md",
        "dossiers/t/versions/001-first/scope.md",
        "dossiers/t/authorship/journal/person.jsonl",
        "dossiers/u/authorship/scope.md",
        "dossiers/v/authorship/notes.json",
        "dossiers/w/versions/003/dossier/scope.md",
        "dossiers/w-x/scope.md",
        "dossiers/loose.md",
    )
    assert dossiers_in(names) == ["t", "t/s", "u/authorship", "v", "w", "w-x"]


def test_the_dossiers_of_the_largest_backup_are_found_in_one_pass():
    deep = "/".join("d" * 10)
    names = [f"dossiers/{number}/{deep}/scope.md" for number in range(100_000)]
    names += [f"dossiers/one/{number}/notes.txt" for number in range(100_000)]
    began = time.process_time()
    assert len(dossiers_in(names)) == 200_000
    assert time.process_time() - began < 5


@pytest.mark.parametrize(
    ("failure", "raised", "said"),
    [
        (OSError(errno.ENOSPC, "No space left", "x"), DossierError, "The disk is full: x"),
        (tarfile.ReadError("cut"), DossierError, "cut"),
        (KeyboardInterrupt(), KeyboardInterrupt, None),
    ],
)
@pytest.mark.parametrize("snapshots", [True, False])
@pytest.mark.parametrize("edited", [True, False])
def test_a_restore_that_stops_part_way_says_so_and_where_the_rest_is(
    archive, draft, monkeypatch, failure, raised, said, edited, snapshots
):
    if edited:
        _changed(draft)

    def stops(*_):
        draft.write_bytes(b"half")
        raise failure

    monkeypatch.setattr(_authorship, "unpack", stops)
    notes = []
    monkeypatch.setattr(events, "note", notes.append)
    with pytest.raises(raised) as stopped:
        build_dossier_restore(archive, force=True, snapshots=snapshots)
    told = str(stopped.value) if said else notes[-1]
    assert "stopped before it was done, so some files may already be the backup's." in told
    assert (f"What was here is in {SAVED}." in told) == edited
    assert ("in the snapshot just taken" in told) == snapshots
    assert said is None or said in told
