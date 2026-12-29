import json
import sys

import pytest

from chitragupta.cli import draft
from chitragupta.cli import enrich as enrich_script
from chitragupta.cli import review as review_main
from chitragupta.cli.corpus import ledger as ledger_cli
from chitragupta.cli.draft import gate, references, render, retrieve
from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus import retrieval

from tests.conftest import content_draft
from tests.ledger_faults import damage_past_the_header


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

    def test_draft_dispatch_turns_the_refusal_into_an_error_line(self, isolated_config, capsys):
        assert draft.main(["tldr", "show", "smith_2024"]) == 1
        err = capsys.readouterr().err
        assert err.startswith("[error] No ledger at")
        assert "chitragupta.corpus sync" in err
        assert not isolated_config.LEDGER_PATH.exists()

    def test_review_dispatch_turns_the_refusal_into_an_error_line(self, isolated_config, capsys):
        path = config.DRAFTS_DIR / "topic" / "survey.md"
        path.parent.mkdir(parents=True)
        path.write_text("A claim [@smith_2024].\n", encoding="utf-8")
        assert review_main.main(["provenance", str(path)]) == 1
        assert capsys.readouterr().err.startswith("[error] No ledger at")
        assert not isolated_config.LEDGER_PATH.exists()

    def test_an_agenda_recheck_refuses_rather_than_filing_a_partial_agenda(
        self, isolated_config, capsys
    ):
        path = config.DRAFTS_DIR / "topic" / "survey.md"
        path.parent.mkdir(parents=True)
        path.write_text("A claim [@smith_2024].\n", encoding="utf-8")
        baseline = isolated_config.CONTENT_DIR / "baseline.json"
        baseline.write_text(json.dumps({"aid": "agenda", "items": []}), encoding="utf-8")
        assert review_main.main(["agenda", str(path), "--baseline", str(baseline)]) == 1
        assert capsys.readouterr().err.startswith("[error] No ledger at")
        assert not isolated_config.LEDGER_PATH.exists()

    def test_retrieve_refuses_a_ledger_needing_sync(self, stale_ledger, capsys):
        assert retrieve.main(["search", "digital twin"]) == 1
        assert "predates this version's schema" in capsys.readouterr().err

    def test_corpus_ledger_exits_0_for_a_ledger_needing_sync(self, stale_ledger, capsys):
        assert ledger_cli.main([]) == 0
        assert "chitragupta.corpus sync" in capsys.readouterr().out

    def test_enrich_refuses_rather_than_enriching_an_empty_corpus(
        self, isolated_config, monkeypatch, capsys
    ):
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--stages", "docling"])
        assert enrich_script.main() == 1
        assert "No ledger at" in capsys.readouterr().out
        assert not isolated_config.LEDGER_PATH.exists()


class TestAnUnreadableLedgerIsRefusedNotATraceback:
    def test_references_reports_it(self, hot_ledger, isolated_config, capsys):
        path = content_draft(isolated_config, "draft.md")
        path.write_text("See [@smith_2024].\n", encoding="utf-8")
        assert references.main([str(path)]) == 1
        assert "[error] The ledger at" in capsys.readouterr().err

    def test_the_gate_exits_3_through_the_draft_dispatch(self, hot_ledger, isolated_config, capsys):
        path = content_draft(isolated_config, "drafts/cited.md")
        path.write_text("Claim [@smith_2024].\n", encoding="utf-8")
        assert draft.main(["gate", str(path)]) == ledger.EXIT_UNREADABLE
        assert hot_ledger.name in capsys.readouterr().err

    def test_draft_dispatch_turns_it_into_an_error_line(self, hot_ledger, capsys):
        assert draft.main(["tldr", "show", "smith_2024"]) == 1
        err = capsys.readouterr().err
        assert err.startswith("[error] The ledger at")
        assert hot_ledger.name in err

    def test_review_dispatch_turns_it_into_an_error_line(self, hot_ledger, capsys):
        path = config.DRAFTS_DIR / "topic" / "survey.md"
        path.parent.mkdir(parents=True)
        path.write_text("A claim [@smith_2024].\n", encoding="utf-8")
        assert review_main.main(["provenance", str(path)]) == 1
        assert capsys.readouterr().err.startswith("[error] The ledger at")

    def test_retrieve_reports_it_exiting_3_as_corpus_ledger_does(self, hot_ledger, capsys):
        assert retrieve.main(["search", "digital twin"]) == ledger.EXIT_UNREADABLE
        assert hot_ledger.name in capsys.readouterr().err

    def test_retrieve_evidence_exits_3_as_search_does(self, hot_ledger, capsys):
        argv = ["evidence", "digital twin", "--citekey", "smith_2024"]
        assert retrieve.main(argv) == ledger.EXIT_UNREADABLE
        assert hot_ledger.name in capsys.readouterr().err

    def test_enrich_refuses(self, hot_ledger, monkeypatch, capsys):
        monkeypatch.setattr(sys, "argv", ["enrich.py", "--stages", "docling"])
        assert enrich_script.main() == 1
        assert hot_ledger.name in capsys.readouterr().out

    def test_corpus_ledger_exits_3_on_stderr(self, hot_ledger, capsys):
        assert ledger_cli.main([]) == ledger.EXIT_UNREADABLE
        captured = capsys.readouterr()
        assert captured.out == ""
        assert hot_ledger.name in captured.err

    def test_corpus_ledger_exits_3_on_damage_its_first_read_missed(self, isolated_config, capsys):
        ledger.connect().close()
        damage_past_the_header(isolated_config.LEDGER_PATH)
        assert ledger_cli.main([]) == ledger.EXIT_UNREADABLE
        assert "or it is damaged" in capsys.readouterr().err

    def test_render_refuses_a_citing_draft(self, hot_ledger, isolated_config, capsys):
        path = content_draft(isolated_config, "drafts/cited.md")
        path.write_text("See [@smith_2024].\n", encoding="utf-8")
        assert render.main([str(path), "--format", "md"]) == 1
        assert "[error] The ledger at" in capsys.readouterr().out


class TestLibraryReaders:
    def test_search_refuses_and_leaves_no_ledger_for_corpus_ledger_to_find(
        self, isolated_config, capsys
    ):
        with pytest.raises(ledger.NoLedger):
            retrieval.search("digital twin")
        assert not isolated_config.LEDGER_PATH.exists()
        assert ledger_cli.main([]) == 0
        assert "No ledger at" in capsys.readouterr().out


class TestRenderingNeedsALedgerOnlyToCite:
    def test_a_citation_free_draft_renders_to_markdown_with_no_ledger(self, isolated_config):
        path = content_draft(isolated_config, "drafts/plain.md")
        path.write_text("# Title\n\nNo citations here.\n", encoding="utf-8")
        assert render.main([str(path), "--format", "md"]) == 0
        assert not isolated_config.LEDGER_PATH.exists()

    def test_a_citing_draft_is_an_error_line_not_a_traceback(self, isolated_config, capsys):
        path = content_draft(isolated_config, "drafts/cited.md")
        path.write_text("See [@smith_2024].\n", encoding="utf-8")
        assert render.main([str(path), "--format", "md"]) == 1
        assert "[error] No ledger at" in capsys.readouterr().out
        assert not isolated_config.LEDGER_PATH.exists()
