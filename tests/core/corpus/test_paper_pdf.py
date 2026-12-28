import os

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger, ledger_upsert, paper_pdf
from chitragupta.core.corpus.paper_pdf import GONE, NO_PDF, OUTSIDE, UNREADABLE, build_pdf
from chitragupta.core.refusals import NotFound, UsageRefused
from tests.conftest import add_item

OVERVIEW = "sample_dt_overview_2024"
BYTES = b"%PDF-1.7 a paper"


def _record(**columns):
    con = ledger.connect()
    try:
        for name, value in columns.items():
            con.execute(f"UPDATE items SET {name} = ? WHERE citekey = ?", (value, OVERVIEW))
        con.commit()
    finally:
        con.close()


@pytest.fixture
def pdf(isolated_config):
    path = config.BIB_FILE_PATH.parent / "files" / f"{OVERVIEW}.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(BYTES)
    add_item(OVERVIEW, pdf_path=f"files/{path.name}")
    stat = path.stat()
    _record(
        pdf_hash=ledger_upsert.hash_pdf(str(path)),
        pdf_size=stat.st_size,
        pdf_mtime_ns=stat.st_mtime_ns,
    )
    return path


def test_a_synced_pdf_is_named_by_its_absolute_path(pdf):
    found = build_pdf(OVERVIEW)
    assert (found["path"], found["reason"], found["changed"]) == (str(pdf.resolve()), None, False)


def test_its_stamp_follows_the_file(pdf):
    first = build_pdf(OVERVIEW)["stamp"]
    assert first == build_pdf(OVERVIEW)["stamp"]
    pdf.write_bytes(BYTES + b" again")
    assert build_pdf(OVERVIEW)["stamp"] not in (first, None)
    pdf.unlink()
    assert build_pdf(OVERVIEW)["stamp"] is None


def _nothing(pdf):
    _record(pdf_path=None)


def _outside(pdf):
    _record(pdf_path="../../elsewhere.pdf")


def _moved(pdf):
    pdf.unlink()


@pytest.mark.parametrize(
    ("spoil", "reason"), [(_nothing, NO_PDF), (_outside, OUTSIDE), (_moved, GONE)]
)
def test_a_pdf_that_cannot_be_shown_says_why(pdf, spoil, reason):
    spoil(pdf)
    found = build_pdf(OVERVIEW)
    assert (found["path"], found["reason"], found["changed"]) == (None, reason, False)


def test_a_pdf_that_cannot_be_read_says_so(pdf, monkeypatch):
    def refuse(_path):
        raise PermissionError("no")

    os.utime(pdf, (1, 1))
    monkeypatch.setattr(paper_pdf, "hash_pdf", refuse)
    found = build_pdf(OVERVIEW)
    assert (found["path"], found["reason"]) == (None, UNREADABLE)


def test_a_touched_pdf_with_the_same_bytes_is_not_changed(pdf):
    os.utime(pdf, (1, 1))
    assert build_pdf(OVERVIEW)["changed"] is False


def test_new_bytes_are_changed(pdf):
    pdf.write_bytes(BYTES + b" again")
    assert build_pdf(OVERVIEW)["changed"] is True


def test_a_row_with_no_hash_is_not_changed(pdf):
    _record(pdf_hash=None, pdf_size=None, pdf_mtime_ns=None)
    assert build_pdf(OVERVIEW)["changed"] is False


def test_a_citekey_not_in_the_corpus_is_not_found(pdf):
    with pytest.raises(NotFound, match="not in the corpus"):
        build_pdf("sample_dt_sync_2023")


def test_an_unusable_citekey_is_refused(pdf):
    with pytest.raises(UsageRefused, match="not a usable citekey"):
        build_pdf("..")
