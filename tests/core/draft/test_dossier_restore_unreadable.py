import io
import tarfile

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import DossierError, _archive
from chitragupta.core.draft.dossier._archive import build_dossier_restore
from chitragupta.core.refusals import EnvironmentRefused, NotFound
from tests.archive_kit import cut, nested, tar_of, wrong_sum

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

    monkeypatch.setattr(tarfile, "open", denied)
    with pytest.raises(EnvironmentRefused, match="Check that you may read"):
        build_dossier_restore(str(archive))


def test_an_archive_that_has_gone_is_not_found(isolated_config, tmp_path):
    with pytest.raises(NotFound, match="^No such archive: "):
        _archive.restore(tmp_path / "gone.tar.gz")


def test_a_name_no_file_can_have_refuses_the_whole_archive(archive, draft):
    named = tarfile.TarInfo("drafts/ab.md")
    named.pax_headers = {"path": "drafts/a\0b.md"}
    tar_of(archive, "drafts/topic/survey.md", named)
    with pytest.raises(DossierError, match=r"'drafts/a\\x00b.md' is not a file name"):
        build_dossier_restore(str(archive), force=True)
    assert draft.read_bytes() == b"two\n"


def test_a_token_line_nested_too_deeply_refuses_the_whole_archive(archive, draft):
    line = b'{"draft":' + b"[" * 200_000
    with tarfile.open(archive, "w:gz") as tar:
        for name, data in (("drafts/topic/survey.md", b"x"), ("tokens.jsonl", line)):
            info = tarfile.TarInfo(name)
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
    with pytest.raises(DossierError, match="tokens.jsonl line 1 in the archive is not a token"):
        build_dossier_restore(str(archive), force=True)
    assert draft.read_bytes() == b"two\n"
