import os
import stat
from pathlib import Path

import pytest

from chitragupta.core.draft import spec, tldr
from chitragupta.core.draft.spec import _scaffold
from chitragupta.core.draft.spec._commands import build_spec_sign
from chitragupta.core.draft.unit import record_path
from chitragupta.core.draft.unit._commands import build_unit_accept
from chitragupta.core.refusals import EnvironmentRefused
from tests.conftest import add_item
from tests.core.draft import book_kit

BOOK_SPEC = book_kit.OUTLINE
COPYRIGHT = "\\copyright{} <year> A. Author. Prose of the author's own.\n"


@pytest.fixture(name="summary")
def fixture_summary(ledger_con):
    add_item("smith2024", "Parsed text.")
    path = tldr.write(ledger_con, "smith2024", "The author's summary.")
    return path, lambda: tldr.write(ledger_con, "smith2024", "A later one.")


@pytest.fixture(name="record")
def fixture_record(accepted_book):
    unit = book_kit.UNITS[0]
    record = record_path(accepted_book, unit)
    record.write_text("{}\n", encoding="utf-8")
    return record, lambda: build_unit_accept(str(accepted_book), unit, sources=[])


@pytest.fixture(name="signoff")
def fixture_signoff(signed_book):
    return spec.signoff_path(signed_book), lambda: build_spec_sign(str(signed_book), by="B")


@pytest.fixture(name="copyright_page")
def fixture_copyright_page(tmp_path):
    page = tmp_path / _scaffold.COPYRIGHT_TEX
    page.write_text(COPYRIGHT, encoding="utf-8")
    return page, lambda: _scaffold.stamp_year(tmp_path)


@pytest.fixture(name="authored", params=["summary", "record", "signoff", "copyright_page"])
def fixture_authored(request):
    return request.getfixturevalue(request.param)


def _torn(self, text, encoding=None):
    with open(self, "w", encoding=encoding) as handle:
        handle.write(text[:3])
    raise OSError(28, "No space left on device", str(self))


def test_a_full_disk_leaves_the_file_as_it_was(authored, monkeypatch):
    path, write = authored
    before, beside = path.read_bytes(), sorted(path.parent.iterdir())
    with monkeypatch.context() as full:
        full.setattr(Path, "write_text", _torn)
        with pytest.raises((OSError, EnvironmentRefused), match="No space left|disk is full"):
            write()
    assert path.read_bytes() == before
    assert sorted(path.parent.iterdir()) == beside


def test_a_write_replaces_the_text(authored):
    path, write = authored
    before = path.read_bytes()
    write()
    assert path.read_bytes() not in (before, b"")


def test_a_name_that_is_not_utf8_leaves_the_signoff_as_it_was(signed_book):
    before = spec.signoff_path(signed_book).read_bytes()
    with pytest.raises(UnicodeEncodeError):
        build_spec_sign(str(signed_book), by="\udcff")
    assert spec.signoff_path(signed_book).read_bytes() == before


@pytest.mark.skipif(getattr(os, "geteuid", lambda: 1)() == 0, reason="root writes a read-only file")
def test_a_file_the_author_made_read_only_is_refused(authored):
    path, write = authored
    before = path.read_bytes()
    path.chmod(stat.S_IREAD)
    try:
        with pytest.raises((OSError, EnvironmentRefused), match="Permission denied") as refused:
            write()
        assert path.name in str(refused.value)
        assert path.read_bytes() == before
    finally:
        path.chmod(stat.S_IREAD | stat.S_IWRITE)


@pytest.mark.skipif(os.name == "nt", reason="Windows keeps no such mode")
def test_a_private_file_stays_private(authored):
    path, write = authored
    path.chmod(0o600)
    write()
    assert stat.S_IMODE(path.stat().st_mode) == 0o600


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_linked_file_stays_a_link_and_its_target_is_written(authored):
    path, write = authored
    before, kept = path.read_bytes(), path.with_name("kept-elsewhere")
    path.rename(kept)
    path.symlink_to(kept)
    write()
    assert path.is_symlink()
    assert kept.read_bytes() not in (before, b"")
