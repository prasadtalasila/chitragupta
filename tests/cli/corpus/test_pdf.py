import pytest

from chitragupta.cli.corpus import pdf as cli
from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus.paper_pdf import NO_PDF
from tests.cli._same_dict import assert_same_dict
from tests.conftest import add_item

OVERVIEW = "sample_dt_overview_2024"


@pytest.fixture
def paper(isolated_config):
    path = config.BIB_FILE_PATH.parent / "files" / f"{OVERVIEW}.pdf"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"%PDF-1.7")
    add_item(OVERVIEW, pdf_path=f"files/{path.name}")
    return path


def test_it_prints_the_path_alone(paper, capsys):
    assert cli.main([OVERVIEW]) == 0
    assert capsys.readouterr() == (f"{paper.resolve()}\n", "")


def test_it_prints_the_reason_when_there_is_none(isolated_config, capsys):
    add_item(OVERVIEW)
    assert cli.main([OVERVIEW]) == 0
    assert capsys.readouterr() == (f"{NO_PDF}\n", "")


def test_a_changed_pdf_adds_a_line(paper, capsys):
    con = ledger.connect()
    con.execute("UPDATE items SET pdf_hash = 'older', pdf_size = 1, pdf_mtime_ns = 1")
    con.commit()
    con.close()
    assert cli.main([OVERVIEW]) == 0
    out = capsys.readouterr().out.splitlines()
    assert out[0] == str(paper.resolve())
    assert "changed since the last sync" in out[1]


def test_json_carries_the_same_answer(paper, capsys):
    document = assert_same_dict("corpus pdf", [OVERVIEW], capsys)
    assert document["path"] == str(paper.resolve())


def test_a_citekey_not_in_the_corpus_exits_with_the_reason(paper, capsys):
    assert cli.main(["sample_dt_sync_2023"]) != 0
    assert "not in the corpus" in "".join(capsys.readouterr())
