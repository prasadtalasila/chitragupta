import io
import os
import re
import shutil
import tarfile

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import DossierError, _archive_portable
from chitragupta.core.draft.dossier._archive import (
    build_dossier_export,
    build_dossier_restore,
    export,
)
from chitragupta.core.draft.dossier._archive_portable import ignores_case, unfit
from chitragupta.core.draft.dossier._backups import build_dossier_backups
from chitragupta.core.draft.dossier._versions import MANUAL, take
from tests.archive_kit import tar_of, tar_with


@pytest.fixture
def here(isolated_config, monkeypatch):
    monkeypatch.chdir(config.PROJECT_ROOT)
    config.DRAFTS_DIR.mkdir(parents=True)
    return config.PROJECT_ROOT


def _refused(here, *names):
    tar_of(here / "drafts-a.tar.gz", "drafts/first.md", *names)
    with pytest.raises(DossierError) as refused:
        build_dossier_restore("drafts-a.tar.gz", force=True)
    assert not (config.DRAFTS_DIR / "first.md").exists()
    (entry,) = build_dossier_backups()["backups"]
    assert entry["problem"] == str(refused.value)
    return str(refused.value)


WAY_OUT = "Unpack the archive elsewhere, rename the file, then pack it again."
ODD = ["a\\b.tex", "e\x1b[31mvil.md", "a\nb.md", "a\x85b.md"]
SHOWN = ["a\\b.tex", r"e\x1b[31mvil.md", r"a\nb.md", r"a\x85b.md"]
off_windows = pytest.mark.skipif(os.name == "nt", reason="Windows cannot have such a name")


@pytest.mark.parametrize(("name", "shown"), zip(ODD, SHOWN))
def test_a_backslash_or_a_control_character_is_refused_on_windows(here, monkeypatch, name, shown):
    monkeypatch.setattr(_archive_portable, "_WINDOWS", True)
    assert _refused(here, f"drafts/{name}") == (
        f"'drafts/{shown}' is not a name a file can have on Windows. Refusing the whole archive. "
        f"{WAY_OUT}"
    )


@pytest.mark.parametrize("name", ["drafts/a\\..\\..\\up.md", "drafts\\..\\up.md", "\\up.md"])
def test_a_backslash_separates_folders_on_windows(here, monkeypatch, name):
    monkeypatch.setattr(_archive_portable, "_WINDOWS", True)
    assert _refused(here, name).startswith(f"'{name}' escapes the extraction directory.")


@off_windows
def test_no_name_leaves_its_folder_off_windows(here):
    names = [
        "drafts/a\\..\\..\\up.md",
        "drafts/..\\..\\up.md",
        "drafts/\\up.md",
        "drafts/C:\\up.md",
    ]
    before = {path for path in here.rglob("*")}
    tar_of(here / "drafts-a.tar.gz", *names)
    build_dossier_restore("drafts-a.tar.gz", force=True)
    made = {path for path in here.rglob("*")} - before - {here / "drafts-a.tar.gz"}
    assert made == {config.CONTENT_DIR / name for name in names}
    assert {path.parent for path in made} == {config.DRAFTS_DIR}
    assert "escapes the extraction directory" in _refused(here, "drafts/../../up\\x.md")
    assert "is not under" in _refused(here, "elsewhere\\x.md")


def test_a_name_with_a_null_is_no_file_name_anywhere():
    for windows in (True, False):
        assert unfit("drafts/a\0b.md", windows) == "is not a file name"


def _shared():
    files = (path for path in config.CONTENT_DIR.rglob("*") if path.is_file())
    return {
        path: path.read_bytes()
        for path in files
        if path.parent.name != "authorship" or path.name.startswith(".git")
    }


@off_windows
def test_a_figure_with_a_backslash_comes_through_whole(here, monkeypatch):
    draft = config.DRAFTS_DIR / "topic" / "survey.md"
    draft.parent.mkdir()
    draft.write_text("# Text\n\n<!-- figure: figures/a\\b -->\n", encoding="utf-8")
    dossier.init(draft, "survey")
    live = draft.parent / "figures" / "a\\b.tex"
    live.parent.mkdir()
    live.write_bytes(b"mine")
    copy = take(draft, trigger=MANUAL, label="first", with_dossier=True).path
    copied = copy / "figures" / "a\\b.tex"
    assert copied.read_bytes() == b"mine"
    live.rename(live.with_name("ab.tex"))
    payload = build_dossier_export([])
    name = "dossiers/topic/survey/versions/001-first/figures/a\\b.tex"
    assert payload["notes"] == [
        f"This backup cannot be restored on Windows as it is, since no file there can have the "
        f"name of {name}."
    ]
    archive = payload["archive"]
    before = _shared()
    shutil.rmtree(config.CONTENT_DIR)
    build_dossier_restore(archive, force=True)
    after = _shared()
    assert after == before
    monkeypatch.setattr(_archive_portable, "_WINDOWS", True)
    with pytest.raises(DossierError) as refused:
        build_dossier_restore(archive, force=True)
    assert f"'{name}' is not a name" in str(refused.value) and WAY_OUT in str(refused.value)


@off_windows
def test_a_last_release_backup_with_such_a_name_comes_through_whole(here, monkeypatch):
    held = {f"drafts/{name}": name.encode() for name in [*ODD, "plain.md"]}
    _as_the_last_release(here / "drafts-old.tar.gz", held)
    payload = build_dossier_restore("drafts-old.tar.gz", force=True)
    assert len(payload["new"]) == 5
    assert {name: (config.CONTENT_DIR / name).read_bytes() for name in held} == held
    shutil.rmtree(config.DRAFTS_DIR)
    monkeypatch.setattr(_archive_portable, "_WINDOWS", True)
    with pytest.raises(DossierError, match=re.escape(WAY_OUT)):
        build_dossier_restore("drafts-old.tar.gz", force=True)
    assert not config.DRAFTS_DIR.exists()


@off_windows
def test_every_sentence_of_a_backup_escapes_a_name(here):
    for name in ODD:
        (config.DRAFTS_DIR / name).write_bytes(b"theirs")
    made = build_dossier_export([], out="drafts-a.tar.gz")
    for name in ODD:
        (config.DRAFTS_DIR / name).write_bytes(b"mine")
    planned = build_dossier_restore("drafts-a.tar.gz")
    notes = [*made["notes"], *planned["notes"]]
    notes += build_dossier_restore("drafts-a.tar.gz", force=True)["notes"]
    assert len(notes) == 3
    for note in notes:
        assert note.isprintable()
        assert all(shown.rpartition(".")[0] in note for shown in SHOWN)


WINDOWS_ONLY = [
    "survey.md:ads",
    "NUL",
    "nul.md",
    "Con.tar.gz",
    "COM1",
    "lpt9.txt",
    "COM².md",
    "CONIN$",
    "aux /b.md",
    "aux .md",
    "trail.",
    "trail. ",
    "topic./b.md",
    "what?.md",
]


@pytest.mark.parametrize("name", WINDOWS_ONLY)
def test_what_windows_alone_cannot_write_is_refused_there(here, monkeypatch, name):
    assert unfit(f"drafts/{name}", windows=False) is None
    monkeypatch.setattr(_archive_portable, "_WINDOWS", True)
    assert _refused(here, f"drafts/{name}").endswith(
        f"is not a name a file can have on Windows. Refusing the whole archive. {WAY_OUT}"
    )


@pytest.mark.parametrize(
    "name", ["console.md", "com10.md", "null.md", ".gitignore", "a b.v2.md", "straße (é) & 'x'.md"]
)
def test_an_ordinary_name_is_taken_on_every_system(name):
    assert unfit(f"drafts/topic/{name}", windows=True) is None


def _pair(here, *names):
    tar_with(here / "drafts-a.tar.gz", dict.fromkeys(names, b"x"))
    return build_dossier_restore("drafts-a.tar.gz")["new"]


@pytest.mark.parametrize("pair", [("t/Survey.md", "t/survey.md"), ("T/a.md", "t/a.md")])
def test_two_files_apart_only_in_case_are_refused_where_the_disk_takes_them_for_one(
    here, monkeypatch, pair
):
    first, second = (f"drafts/{name}" for name in pair)
    monkeypatch.setattr(_archive_portable, "ignores_case", lambda: False)
    assert len(_pair(here, first, second)) == 2
    monkeypatch.setattr(_archive_portable, "ignores_case", lambda: True)
    assert _refused(here, first, second) == (
        f"{first!r} and {second!r} differ only in letter case, so this disk can hold only one of "
        "them. Refusing the whole archive."
    )


def test_names_no_disk_takes_for_one_are_both_kept(here, monkeypatch):
    monkeypatch.setattr(_archive_portable, "ignores_case", lambda: True)
    assert len(_pair(here, "drafts/strasse.md", "drafts/straße.md")) == 2


@pytest.mark.parametrize("same", [True, False])
def test_the_disk_is_asked_whether_it_ignores_case(tmp_path, monkeypatch, same):
    folder = tmp_path / "Content"
    folder.mkdir()
    other = tmp_path / "cONTENT"
    if not other.exists():
        other.symlink_to(folder) if same else other.mkdir()
    elif not same:
        pytest.skip("this disk ignores case")
    assert ignores_case(folder) is same
    assert ignores_case(folder / "missing") is same


def test_a_disk_with_no_name_to_ask_goes_by_the_system(tmp_path, monkeypatch):
    monkeypatch.setattr(_archive_portable, "_WINDOWS", True)
    root = type(tmp_path)(tmp_path.anchor)
    assert ignores_case(root) is True


def _as_the_last_release(path, files):
    with tarfile.open(path, "w:gz") as tar:
        for name, data in files.items():
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))


def test_a_backup_from_this_or_the_last_release_comes_back(here):
    draft = config.DRAFTS_DIR / "Topic é" / "survey.v2.md"
    draft.parent.mkdir()
    draft.write_bytes(b"text\n")
    dossier.init(draft, "survey")
    export([], here / "drafts-new.tar.gz")
    with tarfile.open(here / "drafts-new.tar.gz") as tar:
        files = {each.name: tar.extractfile(each).read() for each in tar}
    _as_the_last_release(here / "drafts-old.tar.gz", files)
    for archive in ("drafts-new.tar.gz", "drafts-old.tar.gz"):
        draft.unlink()
        build_dossier_restore(archive, force=True)
        assert draft.read_bytes() == b"text\n"
