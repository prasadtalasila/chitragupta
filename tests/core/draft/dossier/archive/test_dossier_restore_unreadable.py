import errno
import os
import shutil
import tarfile

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier import archive as _archive
from chitragupta.core.draft.dossier.archive import _checks, build_dossier_restore
from chitragupta.core.refusals import EnvironmentRefused, NotFound
from tests.archive_kit import cut, nested, tar_of, tar_with, wrong_sum

SAID = "The archive cannot be read, so nothing was restored: "


@pytest.fixture
def draft(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    path = config.DRAFTS_DIR / "topic" / "survey.md"
    path.parent.mkdir(parents=True)
    path.write_bytes(b"one\n")
    dossier.init(path, "survey")
    return path


@pytest.fixture
def archive(draft):
    out = _archive.export([], config.PROJECT_ROOT / "b.tar.gz")[0]
    draft.write_bytes(b"two\n")
    return out


def _no_gzip(path):
    path.write_bytes(b"this is not a gzip stream")


def _empty(path):
    path.write_bytes(b"")


def _spoilt(path):
    raw = bytearray(path.read_bytes())
    middle = len(raw) // 2
    raw[middle : middle + 40] = b"\xff" * 40
    path.write_bytes(raw)


def _files():
    return {path: path.read_bytes() for path in config.PROJECT_ROOT.rglob("*") if path.is_file()}


@pytest.mark.parametrize("force", [False, True])
@pytest.mark.parametrize(
    "damage, why",
    [
        (_no_gzip, "not a gzip file"),
        (_empty, "empty file"),
        (cut, "Compressed file ended before the end-of-stream marker was reached"),
        (wrong_sum, "CRC check failed"),
        (_spoilt, ""),
        (nested, "its headers are nested too deeply or need too much memory."),
    ],
)
def test_an_archive_that_cannot_be_read_is_one_refusal_and_writes_nothing(
    archive, damage, why, force
):
    damage(archive)
    before = _files()
    with pytest.raises(DossierError) as refused:
        build_dossier_restore(str(archive), force=force)
    assert str(refused.value).startswith(SAID + why)
    assert "\n" not in str(refused.value)
    assert _files() == before


def test_damage_after_the_last_file_is_found_before_the_first_is_replaced(archive, draft):
    whole = archive.read_bytes()
    with tarfile.open(archive, "r:gz") as tar:
        assert tar.getnames()
    archive.write_bytes(whole[:-4])
    with pytest.raises(DossierError, match="ended before"):
        build_dossier_restore(str(archive), force=True)
    assert draft.read_bytes() == b"two\n"


def test_a_whole_archive_is_still_restored(archive, draft):
    assert build_dossier_restore(str(archive), force=True)["performed"] is True
    assert draft.read_bytes() == b"one\n"


def test_an_archive_that_may_not_be_read_names_the_fix(archive, monkeypatch):
    def denied(*args, **kwargs):
        raise PermissionError(13, "Permission denied", str(archive))

    monkeypatch.setattr(_checks._BoundedTar, "open", denied)
    with pytest.raises(EnvironmentRefused, match="Check that you may read"):
        build_dossier_restore(str(archive))


def test_an_archive_that_has_gone_is_not_found(isolated_config, tmp_path):
    with pytest.raises(NotFound, match="^No such archive: "):
        _archive.restore(tmp_path / "gone.tar.gz")


def test_a_name_no_file_can_have_refuses_the_whole_archive(archive, draft):
    named = tarfile.TarInfo("drafts/ab.md")
    named.pax_headers = {"path": "drafts/a\0b.md"}
    tar_of(archive, "drafts/topic/survey.md", named)
    with pytest.raises(
        DossierError, match=r"'drafts/a\\x00b.md' has a control character in its name"
    ):
        build_dossier_restore(str(archive), force=True)
    assert draft.read_bytes() == b"two\n"


def test_a_token_line_nested_too_deeply_refuses_the_whole_archive(archive, draft):
    line = b'{"draft":' + b"[" * 200_000
    tar_with(archive, {"drafts/topic/survey.md": b"x", "tokens.jsonl": line})
    with pytest.raises(DossierError, match="tokens.jsonl line 1 in the archive is not a token"):
        build_dossier_restore(str(archive), force=True)
    assert draft.read_bytes() == b"two\n"


def _blocked(archive, force):
    before = _files()
    with pytest.raises(DossierError) as refused:
        build_dossier_restore(str(archive), force=force)
    assert _files() == before
    return str(refused.value)


@pytest.mark.parametrize("force", [False, True])
def test_a_file_where_a_folder_is_here_refuses_all_before_any_write(archive, force):
    (config.DRAFTS_DIR / "z" / "b").mkdir(parents=True)
    tar_with(archive, {"drafts/topic/survey.md": b"new", "drafts/z": b"x"})
    assert _blocked(archive, force) == (
        "content/drafts/z is a folder here, and a file in the backup. Nothing was restored."
    )


@pytest.mark.parametrize("force", [False, True])
@pytest.mark.parametrize("name", ["drafts/z/b.md", "drafts/z/y/x/b.md"])
def test_a_folder_where_a_file_is_here_refuses_all_before_any_write(archive, name, force):
    (config.DRAFTS_DIR / "z").write_bytes(b"mine")
    tar_with(archive, {"drafts/topic/survey.md": b"new", name: b"x"})
    assert _blocked(archive, force) == (
        "content/drafts/z is a file here, and a folder in the backup. Nothing was restored."
    )


def test_an_empty_folder_where_a_file_is_here_is_refused(archive):
    (config.DRAFTS_DIR / "z").write_bytes(b"mine")
    folder = tarfile.TarInfo("drafts/z")
    folder.type = tarfile.DIRTYPE
    tar_of(archive, folder)
    assert "content/drafts/z is a file here, and a folder" in _blocked(archive, True)


def test_a_folder_already_here_is_no_hindrance(archive):
    folder = tarfile.TarInfo("drafts/topic")
    folder.type = tarfile.DIRTYPE
    tar_of(archive, folder, "drafts/topic/new.md", "drafts/topic/more.md")
    assert build_dossier_restore(str(archive), force=True)["performed"]


def test_a_path_too_long_for_this_disk_refuses_all_before_any_write(archive, monkeypatch):
    tar_with(archive, {"drafts/topic/survey.md": b"new", "drafts/long.md": b"x"})
    stat = os.stat

    def short(path, **kwargs):
        if str(path).endswith("long.md"):
            raise OSError(errno.ENAMETOOLONG, "File name too long", str(path))
        return stat(path, **kwargs)

    monkeypatch.setattr(os, "stat", short)
    assert _blocked(archive, True) == (
        "content/drafts/long.md is too long a path for this disk. Nothing was restored."
    )


def test_a_place_that_may_not_be_looked_at_names_the_fix(archive, monkeypatch):
    stat = os.stat

    def closed(path, **kwargs):
        if str(path).endswith("survey.md"):
            raise PermissionError(errno.EACCES, "Permission denied", str(path))
        return stat(path, **kwargs)

    monkeypatch.setattr(os, "stat", closed)
    with pytest.raises(EnvironmentRefused, match="Check that you may read"):
        build_dossier_restore(str(archive))


def test_a_folder_that_links_out_of_content_refuses_all_before_any_write(archive, tmp_path_factory):
    try:
        (config.DRAFTS_DIR / "z").symlink_to(tmp_path_factory.mktemp("elsewhere"))
    except OSError:
        pytest.skip("links not supported here")
    tar_with(archive, {"drafts/topic/survey.md": b"new", "drafts/z/b.md": b"x"})
    assert _blocked(archive, True) == (
        "content/drafts/z leads out of content through a link. Nothing was restored."
    )


def test_a_file_that_links_out_of_content_refuses_all_before_any_write(archive, tmp_path_factory):
    outside = tmp_path_factory.mktemp("elsewhere") / "mine.md"
    outside.write_bytes(b"mine")
    try:
        (config.DRAFTS_DIR / "z.md").symlink_to(outside)
    except OSError:
        pytest.skip("links not supported here")
    tar_with(archive, {"drafts/topic/survey.md": b"new", "drafts/z.md": b"x"})
    assert "content/drafts/z.md leads out of content" in _blocked(archive, True)
    assert outside.read_bytes() == b"mine"


def test_a_project_with_no_content_yet_is_restored(archive, draft):
    shutil.rmtree(config.CONTENT_DIR)
    assert build_dossier_restore(str(archive), force=True)["performed"]
    assert draft.read_bytes() == b"one\n"


def test_long_non_ascii_names_sizes_and_times_come_back(draft):
    folder = config.DRAFTS_DIR / ("ü" * 60) / ("Ω" * 100)
    folder.mkdir(parents=True)
    path = folder / f"{'é' * 90}.md"
    path.write_bytes(b"long\n" * 300)
    os.utime(path, (1_700_000_000.25, 1_700_000_000.25))
    out = _archive.export([], config.PROJECT_ROOT / "b.tar.gz")[0]
    shutil.rmtree(folder)
    build_dossier_restore(str(out), force=True)
    assert path.read_bytes() == b"long\n" * 300
    assert path.stat().st_mtime == 1_700_000_000.25


def test_folders_that_are_not_here_are_looked_for_once(archive, monkeypatch):
    seen, lexists = [], os.path.lexists
    monkeypatch.setattr(os.path, "lexists", lambda path: seen.append(path) or lexists(path))
    tar_of(archive, "drafts/new/" + "x/" * 200 + "a.md")
    build_dossier_restore(str(archive))
    assert len(seen) == 3


def test_only_a_link_is_followed_among_the_folders_that_are_here(archive, monkeypatch):
    folder = config.DRAFTS_DIR / ("x/" * 40)
    folder.mkdir(parents=True)
    followed, resolves = [], config.resolves_inside
    monkeypatch.setattr(
        config, "resolves_inside", lambda *paths: followed.append(paths) or resolves(*paths)
    )
    tar_of(archive, "drafts/" + "x/" * 40 + "a.md")
    build_dossier_restore(str(archive))
    assert followed == []


def test_a_link_that_stays_in_content_is_no_hindrance_but_one_below_it_may_be(
    archive, tmp_path_factory
):
    try:
        (config.DRAFTS_DIR / "in").symlink_to(config.DRAFTS_DIR / "topic")
        (config.DRAFTS_DIR / "topic" / "out").symlink_to(tmp_path_factory.mktemp("elsewhere"))
    except OSError:
        pytest.skip("links not supported here")
    tar_with(archive, {"drafts/in/new.md": b"new"})
    assert build_dossier_restore(str(archive))["new"]
    tar_with(archive, {"drafts/in/out/new.md": b"new"})
    assert _blocked(archive, True) == (
        "content/drafts/in/out leads out of content through a link. Nothing was restored."
    )
