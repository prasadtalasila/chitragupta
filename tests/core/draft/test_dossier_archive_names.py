import io
import tarfile

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import DossierError, _archive_portable
from chitragupta.core.draft.dossier._archive import build_dossier_restore, export
from chitragupta.core.draft.dossier._archive_portable import ignores_case, unfit
from chitragupta.core.draft.dossier._backups import build_dossier_backups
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


@pytest.mark.parametrize("name", ["a\\..\\..\\up.md", "e\x1b[31mvil.md", "a\nb.md", "a\x85b.md"])
@pytest.mark.parametrize("windows", [True, False])
def test_a_backslash_or_a_control_character_is_refused_everywhere(here, monkeypatch, name, windows):
    monkeypatch.setattr(_archive_portable, "_WINDOWS", windows)
    assert _refused(here, f"drafts/{name}") == (
        f"{f'drafts/{name}'!r} has a backslash or a control character in it. Refusing the whole "
        "archive."
    )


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
        "is not a name a file can have on Windows. Refusing the whole archive."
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


@pytest.mark.parametrize("name", ["a\\b.md", "a\nb.md"])
def test_an_export_refuses_a_name_no_restore_would_take(here, name):
    try:
        (config.DRAFTS_DIR / name).write_bytes(b"x")
    except OSError:
        pytest.skip("this system cannot have such a name")
    if not (config.DRAFTS_DIR / name).is_file():
        pytest.skip("this system reads it as a path")
    with pytest.raises(DossierError, match="Rename the file, then export again") as refused:
        export([], here / "drafts-a.tar.gz")
    assert str(refused.value).startswith(repr(f"content/drafts/{name}"))
    assert not (here / "drafts-a.tar.gz").exists()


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
