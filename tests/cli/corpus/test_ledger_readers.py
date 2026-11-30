from chitragupta.cli.draft import gate, references

from tests.conftest import content_draft


class TestTheGateStillRuns:
    def test_a_citation_free_draft_passes_with_no_ledger(self, isolated_config, capsys):
        path = content_draft(isolated_config, "drafts/plain.md")
        path.write_text("No citations here.\n", encoding="utf-8")
        assert gate.main([str(path)]) == 0
        assert "No ledger at" in capsys.readouterr().err
        assert not isolated_config.LEDGER_PATH.exists()

    def test_a_cited_key_fails_closed_with_no_ledger(self, isolated_config, capsys):
        path = content_draft(isolated_config, "drafts/cited.md")
        path.write_text("Claim [@fabricated_2024].\n", encoding="utf-8")
        assert gate.main([str(path)]) == 1
        captured = capsys.readouterr()
        assert "fabricated_2024" in captured.out
        assert "Every citekey will be reported as unknown" in captured.err
        assert not isolated_config.LEDGER_PATH.exists()


class TestCommandsRefuseByName:
    def test_references_reports_it_like_a_missing_citekey(self, isolated_config, capsys):
        path = content_draft(isolated_config, "draft.md")
        path.write_text("See [@smith_2024].\n", encoding="utf-8")
        assert references.main([str(path)]) == 1
        assert "[error] No ledger at" in capsys.readouterr().err


class TestAnUnreadableLedgerIsRefusedNotATraceback:
    def test_references_reports_it(self, hot_ledger, isolated_config, capsys):
        path = content_draft(isolated_config, "draft.md")
        path.write_text("See [@smith_2024].\n", encoding="utf-8")
        assert references.main([str(path)]) == 1
        assert "[error] The ledger at" in capsys.readouterr().err
