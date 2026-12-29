import sqlite3

import pytest

from chitragupta.core.corpus import retrieval
from chitragupta.core import overlap_index_ledger
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier
from chitragupta.core.corpus.discover import _data as discover_data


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


class TestAnUnreadableLedgerIsRefusedNotATraceback:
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
