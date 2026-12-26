import gzip
import tarfile

import pytest

from chitragupta.core import config
from chitragupta.core.draft.dossier import _archive_checks
from chitragupta.core.draft.dossier._backups import build_dossier_backups
from tests.archive_kit import headers_only, huge, tar_of

TOO_LARGE = "It unpacks to more than 2 GB, so the rest was not read."
TOO_DEEP = "It cannot be read: its headers are nested too deeply or need too much memory."


@pytest.fixture
def archive(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    config.PROJECT_ROOT.mkdir(parents=True, exist_ok=True)
    return config.PROJECT_ROOT / "drafts-a.tar.gz"


def _problem():
    (entry,) = build_dossier_backups()["backups"]
    assert entry["problem"] is None or entry["drafts"] == []
    return entry["problem"]


def _trailing(archive, count):
    tar_of(archive, "drafts/a.md")
    whole = gzip.decompress(archive.read_bytes())
    archive.write_bytes(gzip.compress(whole + b"\0" * count))
    return len(whole)


def test_a_member_past_the_limit_is_not_read(archive):
    huge(archive)
    assert _problem() == TOO_LARGE


def test_what_follows_the_last_file_counts_too(archive, monkeypatch):
    size = _trailing(archive, 100_000)
    monkeypatch.setattr(_archive_checks, "UNPACKED_LIMIT", size + 99_999)
    assert _problem() == TOO_LARGE
    monkeypatch.setattr(_archive_checks, "UNPACKED_LIMIT", size + 100_000)
    assert _problem() is None


def test_a_sparse_file_counts_at_the_size_it_unpacks_to(archive):
    info = tarfile.TarInfo("drafts/a.md")
    info.pax_headers = {"GNU.sparse.map": "0,0", "GNU.sparse.size": str(3 << 30)}
    tar_of(archive, info)
    assert _problem() == TOO_LARGE


def test_a_sparse_file_counts_at_the_size_it_takes_in_the_archive(archive):
    info = tarfile.TarInfo("drafts/a.md")
    info.size = 3 << 30
    info.pax_headers = {"GNU.sparse.map": "0,0", "GNU.sparse.size": "0"}
    headers_only(archive, info)
    assert _problem() == TOO_LARGE


def test_many_small_files_may_not_fill_the_memory(archive, monkeypatch):
    names = [f"drafts/a{number}.md" for number in range(100)]
    tar_of(archive, *names)
    assert _problem() is None
    monkeypatch.setattr(_archive_checks, "_HEADERS_LIMIT", 50_000)
    assert _problem() == TOO_DEEP


def test_one_header_may_not_fill_the_memory(archive):
    info = tarfile.TarInfo("drafts/a.md")
    info.pax_headers = {"comment": "x" * 100_000}
    tar_of(archive, info)
    assert _problem() == TOO_DEEP


def test_a_global_header_that_every_file_would_copy_is_refused(archive):
    tar_of(archive, "drafts/a.md", header={f"k{number}": "x" for number in range(1000)})
    assert _problem() == TOO_DEEP
