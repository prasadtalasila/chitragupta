import errno
import shutil
import tarfile
from datetime import date

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.authorship import person_step
from chitragupta.core.draft.dossier import DossierError, _archive, _archive_saved
from chitragupta.core.draft.dossier._archive import build_dossier_restore, export
from chitragupta.core.draft.dossier._backups import build_dossier_backups, check_upload
from tests.archive_kit import tar_of

SAVED = f"drafts-before-restore-{date.today().isoformat()}.tar.gz"
PLANNED = "What is here now of {} is saved first, in a new backup file in the project folder."
DONE = "What was here of {} was saved first, in {}."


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


@pytest.mark.parametrize("beside", [True, False])
def test_a_figure_is_saved_unless_a_snapshot_keeps_the_drafts_beside_it(draft, beside):
    figure = draft.parent / "figures" / "loop.tex"
    figure.parent.mkdir()
    figure.write_text("old", encoding="utf-8")
    export([], config.PROJECT_ROOT / "drafts-old.tar.gz")
    figure.write_text("mine", encoding="utf-8")
    if not beside:
        draft.unlink()
        shutil.rmtree(dossier.dossier_dir(draft))
    saved = build_dossier_restore("drafts-old.tar.gz", force=True, snapshots=True)["saved"]
    assert saved == (None if beside else SAVED)
    assert beside or _held(SAVED) == {"drafts/topic/figures/loop.tex": b"mine"}


def test_several_drafts_go_into_one_file_and_each_is_named(archive, draft):
    other = draft.with_name("other.md")
    other.write_text("# Other\n", encoding="utf-8")
    dossier.init(other, "survey")
    export([], config.PROJECT_ROOT / "drafts-both.tar.gz")
    draft.unlink()
    payload = build_dossier_restore("drafts-both.tar.gz", force=True)
    assert payload["notes"] == [DONE.format("topic/other, topic/survey", SAVED)]
    assert {"drafts/topic/other.md", "dossiers/topic/survey/scope.md"} <= set(_held(SAVED))


def test_nothing_to_overwrite_saves_nothing(archive, draft):
    shutil.rmtree(config.CONTENT_DIR)
    payload = build_dossier_restore(archive, force=True)
    assert (payload["saved"], payload["notes"], _backups()) == (None, [], [archive])


def test_a_dry_run_says_what_would_be_saved_and_writes_nothing(archive, draft):
    draft.unlink()
    before = _files()
    payload = build_dossier_restore(archive)
    assert (payload["saved"], payload["notes"]) == (None, [PLANNED.format("topic/survey")])
    assert (_files(), _backups()) == (before, [archive])


def test_the_saved_file_never_takes_a_name_in_use(archive, draft):
    shutil.copy(archive, SAVED)
    held = (config.PROJECT_ROOT / SAVED).read_bytes()
    payload = build_dossier_restore(SAVED, force=True)
    assert payload["saved"] == SAVED.replace(".tar.gz", "-2.tar.gz")
    assert (config.PROJECT_ROOT / SAVED).read_bytes() == held


@pytest.mark.parametrize(
    ("failure", "said"),
    [
        (OSError(errno.ENOSPC, "No space left", "x"), "The disk is full"),
        (OSError("odd"), "odd"),
        (DossierError("a is a symlink."), "a is a symlink."),
    ],
)
def test_a_save_that_fails_refuses_the_restore_and_leaves_all_as_it_was(
    archive, draft, monkeypatch, failure, said
):
    _changed(draft)
    before = _files()

    def full(_names, out, **_):
        out.write_bytes(b"half")
        raise failure

    monkeypatch.setattr(_archive, "export", full)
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


def test_only_what_an_export_can_hold_is_promised(isolated_config):
    path = config.DOSSIERS_DIR / "topic" / "feedback.json"
    path.parent.mkdir(parents=True)
    path.write_text("{}", encoding="utf-8")
    assert _archive_saved.names_to_save([path], False) == []


def test_a_file_with_a_dossier_alone_is_listed_with_its_draft_and_can_be_sent(archive, draft):
    draft.unlink()
    build_dossier_restore(archive, force=True)
    everything = build_dossier_backups()["backups"]
    assert [each["holds"] for each in everything if each["archive"] == SAVED] == ["dossier only"]
    mine = build_dossier_backups(str(draft))["backups"]
    assert [each["holds"] for each in mine if each["archive"] == SAVED] == ["dossier only"]
    check_upload(SAVED, str(draft))


def test_two_dossiers_alone_are_counted(draft):
    names = ("dossiers/a/scope.md", "dossiers/a/versions/001/scope.md", "dossiers/b/c/x.md")
    tar_of(config.PROJECT_ROOT / "drafts-a.tar.gz", *names)
    assert build_dossier_backups()["backups"][0]["holds"] == "2 dossiers only"
