import sqlite3

from chitragupta.cli.corpus import discover
from chitragupta.core.corpus.ledger_refusals import UnreadableLedger


def test_a_damaged_ledger_met_by_the_paper_search_is_a_line(isolated_config, monkeypatch, capsys):
    def damaged(*_args, **_kwargs):
        raise UnreadableLedger(isolated_config.LEDGER_PATH, sqlite3.DatabaseError("planted"))

    monkeypatch.setattr(discover, "build_discover", damaged)
    assert discover.main(["a phrase"]) == 1
    assert "could not be read" in capsys.readouterr().err
