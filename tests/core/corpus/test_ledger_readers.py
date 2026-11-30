import sqlite3

import pytest

from chitragupta.core.draft import retrieval
from chitragupta.core import overlap_index_ledger
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier, render_output
from chitragupta.core.corpus.discover import _data as discover_data

from tests.conftest import content_draft


class TestLibraryReaders:
    def test_corpus_rows_is_none_for_a_ledger_needing_sync(self, stale_ledger):
        assert dossier._corpus_rows() is None

    def test_corpus_rows_is_none_for_a_current_ledger_it_cannot_query(self, isolated_config):
        isolated_config.CONTENT_DIR.mkdir(parents=True)
        raw = sqlite3.connect(isolated_config.LEDGER_PATH)
        raw.execute(f"PRAGMA user_version = {len(ledger._MIGRATIONS)}")
        raw.close()
        assert dossier._corpus_rows() is None

    def test_a_file_that_is_not_a_database_is_no_readable_ledger(
        self, isolated_config, monkeypatch
    ):
        isolated_config.CONTENT_DIR.mkdir(parents=True)
        isolated_config.LEDGER_PATH.write_bytes(b"not a database, just bytes" * 40)
        opened = []
        real = sqlite3.connect

        def tracked(*args, **kwargs):
            opened.append(real(*args, **kwargs))
            return opened[-1]

        monkeypatch.setattr(sqlite3, "connect", tracked)
        with pytest.raises(ledger.UnreadableLedger):
            ledger.read_connection()
        with pytest.raises(sqlite3.ProgrammingError):
            opened[0].execute("SELECT 1")
        assert dossier._corpus_rows() is None

    def test_the_overlap_index_raises_a_ledger_needing_sync(self, stale_ledger):
        with pytest.raises(ledger.StaleLedger):
            overlap_index_ledger.ledger_item("smith_2024")

    def test_discover_names_the_sync_for_a_ledger_needing_one(self, stale_ledger):
        with pytest.raises(discover_data.MissingArtefact, match="corpus sync"):
            discover_data.read_only_connection()


class TestRenderingNeedsALedgerOnlyToCite:
    def test_a_citation_free_draft_renders_to_markdown_with_no_ledger(self, isolated_config):
        path = content_draft(isolated_config, "drafts/plain.md")
        path.write_text("# Title\n\nNo citations here.\n", encoding="utf-8")
        assert render_output.main([str(path), "--format", "md"]) == 0
        assert not isolated_config.LEDGER_PATH.exists()

    def test_a_citing_draft_is_an_error_line_not_a_traceback(self, isolated_config, capsys):
        path = content_draft(isolated_config, "drafts/cited.md")
        path.write_text("See [@smith_2024].\n", encoding="utf-8")
        assert render_output.main([str(path), "--format", "md"]) == 1
        assert "[error] No ledger at" in capsys.readouterr().out
        assert not isolated_config.LEDGER_PATH.exists()


class TestAnUnreadableLedgerIsRefusedNotATraceback:
    def test_render_refuses_a_citing_draft(self, hot_ledger, isolated_config, capsys):
        path = content_draft(isolated_config, "drafts/cited.md")
        path.write_text("See [@smith_2024].\n", encoding="utf-8")
        assert render_output.main([str(path), "--format", "md"]) == 1
        assert "[error] The ledger at" in capsys.readouterr().out

    def test_discover_names_the_cause(self, hot_ledger):
        with pytest.raises(discover_data.MissingArtefact, match=hot_ledger.name):
            discover_data.read_only_connection()

    def test_search_raises_it_to_a_library_caller(self, hot_ledger):
        with pytest.raises(ledger.UnreadableLedger):
            retrieval.search("digital twin")

    def test_the_overlap_index_raises_it(self, hot_ledger):
        with pytest.raises(ledger.UnreadableLedger):
            overlap_index_ledger.ledger_item("smith_2024")

    def test_the_dossier_drift_scan_is_skipped(self, hot_ledger):
        assert dossier._corpus_rows() is None
