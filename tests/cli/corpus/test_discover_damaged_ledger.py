from chitragupta.cli.corpus import discover


def test_a_damaged_ledger_met_by_the_paper_search_is_a_line(isolated_config, capsys):
    ledger = isolated_config.LEDGER_PATH
    ledger.parent.mkdir(parents=True, exist_ok=True)
    ledger.write_text("not a database" * 100, encoding="utf-8")
    assert discover.main(["a phrase"]) == 1
    assert "could not be read" in capsys.readouterr().err
