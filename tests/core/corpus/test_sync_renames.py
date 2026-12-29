import pytest

from chitragupta.core import ledger_tables
from chitragupta.core.corpus import ledger, sync_renames
from chitragupta.core.corpus.sync_renames import Rename
from tests.conftest import synced
from tests.kits.corpus import renames_bib


def _row(con, citekey, pdf_hash):
    con.execute(
        "INSERT INTO items (citekey, pdf_hash, status, last_synced) VALUES (?, ?, 'parsed', 'x')",
        (citekey, pdf_hash),
    )


class TestDetect:
    def test_same_hash_new_key_is_a_rename(self, ledger_con):
        _row(ledger_con, "old_2023", "h1")
        _row(ledger_con, "new_2023", "h1")
        renames, shared = sync_renames.detect(
            ledger_con, ["old_2023"], {"new_2023"}, {}, {"new_2023"}
        )
        assert renames == [Rename("old_2023", "new_2023", "pdf_hash", True)]
        assert shared == {}

    def test_declared_rename_wins_and_flags_a_different_pdf(self, ledger_con):
        _row(ledger_con, "old_2023", "h1")
        _row(ledger_con, "other_2023", "h1")
        _row(ledger_con, "new_2023", "h2")
        renames, _shared = sync_renames.detect(
            ledger_con,
            ["old_2023"],
            {"new_2023", "other_2023"},
            {"old_2023": "new_2023"},
            {"new_2023", "other_2023"},
        )
        assert renames == [Rename("old_2023", "new_2023", "cg-renames", False)]

    def test_declared_rename_to_a_key_not_in_the_bib_falls_back_to_the_hash(self, ledger_con):
        _row(ledger_con, "old_2023", "h1")
        _row(ledger_con, "new_2023", "h1")
        renames, _shared = sync_renames.detect(
            ledger_con, ["old_2023"], {"new_2023"}, {"old_2023": "gone_2023"}, {"new_2023"}
        )
        assert renames == [Rename("old_2023", "new_2023", "pdf_hash", True)]

    def test_declared_rename_with_no_hashes_is_not_same_pdf(self, ledger_con):
        _row(ledger_con, "old_2023", None)
        renames, _shared = sync_renames.detect(
            ledger_con, ["old_2023"], {"new_2023"}, {"old_2023": "new_2023"}, set()
        )
        assert renames == [Rename("old_2023", "new_2023", "cg-renames", False)]

    def test_a_shared_hash_is_reported_not_renamed(self, ledger_con):
        _row(ledger_con, "old_2023", "h1")
        _row(ledger_con, "book_2023", "h1")
        _row(ledger_con, "chapter_2023", "h1")
        renames, shared = sync_renames.detect(
            ledger_con,
            ["old_2023"],
            {"book_2023", "chapter_2023"},
            {},
            {"book_2023", "chapter_2023"},
        )
        assert renames == []
        assert shared == {"old_2023": ["book_2023", "chapter_2023"]}

    def test_a_stale_key_without_a_hash_is_plain_stale(self, ledger_con):
        _row(ledger_con, "old_2023", None)
        _row(ledger_con, "new_2023", None)
        assert sync_renames.detect(ledger_con, ["old_2023"], {"new_2023"}, {}, {"new_2023"}) == (
            [],
            {},
        )

    def test_a_hash_only_another_stale_key_has_is_no_rename(self, ledger_con):
        _row(ledger_con, "old_2023", "h1")
        _row(ledger_con, "older_2023", "h1")
        assert sync_renames.detect(ledger_con, ["old_2023", "older_2023"], set(), {}, set()) == (
            [],
            {},
        )


class TestChainsInsideTheBlock:
    def test_a_chain_is_followed_to_the_key_in_the_bib(self, ledger_con):
        _row(ledger_con, "a_2020", "h1")
        _row(ledger_con, "c_2020", "h2")
        renames, _shared = sync_renames.detect(
            ledger_con, ["a_2020"], {"c_2020"}, {"a_2020": "b_2020", "b_2020": "c_2020"}, set()
        )
        assert renames == [Rename("a_2020", "c_2020", "cg-renames", False)]

    def test_a_chain_that_loops_falls_back_to_the_hash(self, ledger_con):
        _row(ledger_con, "a_2020", "h1")
        _row(ledger_con, "n_2020", "h1")
        renames, _shared = sync_renames.detect(
            ledger_con,
            ["a_2020"],
            {"n_2020"},
            {"a_2020": "b_2020", "b_2020": "a_2020"},
            {"n_2020"},
        )
        assert renames == [Rename("a_2020", "n_2020", "pdf_hash", True)]

    def test_a_chain_that_ends_outside_the_bib_falls_back_to_the_hash(self, ledger_con):
        _row(ledger_con, "a_2020", "h1")
        assert sync_renames.detect(
            ledger_con, ["a_2020"], set(), {"a_2020": "b_2020", "b_2020": "c_2020"}, set()
        ) == ([], {})


class TestSharedPdfIsNotGuessed:
    def test_a_key_already_in_the_ledger_is_reported_not_renamed(self, ledger_con):
        _row(ledger_con, "chapter_2020", "h1")
        _row(ledger_con, "book_2020", "h1")
        renames, shared = sync_renames.detect(
            ledger_con, ["chapter_2020"], {"book_2020"}, {}, set()
        )
        assert renames == []
        assert shared == {"chapter_2020": ["book_2020"]}

    def test_two_stale_keys_sharing_a_pdf_with_one_new_key_are_shared_not_renamed(self, ledger_con):
        _row(ledger_con, "chapter_a_2020", "h1")
        _row(ledger_con, "chapter_b_2020", "h1")
        _row(ledger_con, "book_2020", "h1")
        renames, shared = sync_renames.detect(
            ledger_con, ["chapter_a_2020", "chapter_b_2020"], {"book_2020"}, {}, {"book_2020"}
        )
        assert renames == []
        assert shared == {"chapter_a_2020": ["book_2020"], "chapter_b_2020": ["book_2020"]}

    def test_one_stale_key_with_several_new_keys_on_its_pdf_is_shared(self, ledger_con):
        _row(ledger_con, "book_2020", "h1")
        _row(ledger_con, "chapter_a_2020", "h1")
        _row(ledger_con, "chapter_b_2020", "h1")
        arrived = {"chapter_a_2020", "chapter_b_2020"}
        renames, shared = sync_renames.detect(ledger_con, ["book_2020"], arrived, {}, arrived)
        assert renames == []
        assert shared == {"book_2020": ["chapter_a_2020", "chapter_b_2020"]}

    def test_several_stale_keys_and_several_new_keys_on_one_pdf_are_shared(self, ledger_con):
        for key in ("old_a_2020", "old_b_2020", "new_a_2020", "new_b_2020"):
            _row(ledger_con, key, "h1")
        arrived = {"new_a_2020", "new_b_2020"}
        renames, shared = sync_renames.detect(
            ledger_con, ["old_a_2020", "old_b_2020"], arrived, {}, arrived
        )
        assert renames == []
        assert shared == {
            "old_a_2020": ["new_a_2020", "new_b_2020"],
            "old_b_2020": ["new_a_2020", "new_b_2020"],
        }

    def test_a_declared_rename_still_applies_to_a_known_key(self, ledger_con):
        _row(ledger_con, "chapter_2020", "h1")
        _row(ledger_con, "book_2020", "h1")
        renames, _shared = sync_renames.detect(
            ledger_con, ["chapter_2020"], {"book_2020"}, {"chapter_2020": "book_2020"}, set()
        )
        assert renames == [Rename("chapter_2020", "book_2020", "cg-renames", True)]


class TestRecord:
    def test_record_and_read_back(self, ledger_con):
        sync_renames.record(ledger_con, [Rename("a_2023", "b_2023", "pdf_hash", True)], set())
        assert ledger_tables.renames(ledger_con) == {"a_2023": ("b_2023", "pdf_hash", True)}

    def test_a_changed_mapping_replaces_the_row(self, ledger_con):
        sync_renames.record(ledger_con, [Rename("a_2023", "b_2023", "pdf_hash", True)], set())
        sync_renames.record(ledger_con, [Rename("a_2023", "c_2023", "cg-renames", False)], set())
        assert ledger_tables.renames(ledger_con) == {"a_2023": ("c_2023", "cg-renames", False)}

    def test_a_changed_same_pdf_is_refreshed(self, ledger_con):
        sync_renames.record(ledger_con, [Rename("a_2023", "b_2023", "cg-renames", True)], set())
        sync_renames.record(ledger_con, [Rename("a_2023", "b_2023", "cg-renames", False)], set())
        assert ledger_tables.renames(ledger_con) == {"a_2023": ("b_2023", "cg-renames", False)}

    def test_an_undone_rename_is_deleted(self, ledger_con):
        sync_renames.record(ledger_con, [Rename("a_2023", "b_2023", "pdf_hash", True)], set())
        sync_renames.record(ledger_con, [], {"a_2023", "b_2023"})
        assert ledger_tables.renames(ledger_con) == {}


class TestSuffix:
    @pytest.mark.parametrize(
        "renames,shared,expected",
        [
            ([Rename("a", "b", "pdf_hash", True)], {}, "; renamed to b, same PDF"),
            ([Rename("a", "b", "cg-renames", False)], {}, "; renamed to b, different PDF"),
            ([], {"a": ["b", "c"]}, "; same PDF as b, c"),
            ([], {}, ""),
        ],
    )
    def test_suffix(self, renames, shared, expected):
        assert sync_renames.suffixes(renames, shared).get("a", "") == expected


class TestSyncRun:
    def test_stale_keys_are_recorded_for_the_drafting_layer(self, renamed_corpus):
        synced()
        con = ledger.connect()
        try:
            assert ledger_tables.stale(con) == {"lehner_pattern_2023-1"}
        finally:
            con.close()
        synced(remove_stale=True)
        synced()
        con = ledger.connect()
        try:
            assert ledger_tables.stale(con) == set()
        finally:
            con.close()

    def test_an_empty_bib_records_no_stale_keys_and_keeps_names(self, renamed_corpus):
        bib = renamed_corpus.BIB_FILE_PATH
        table = "@comment{cg-collections v1\nshelf\tShelf\n}\n"
        bib.write_text(table + renames_bib([("lehner_pattern_2023-1", "a.pdf")]), encoding="utf-8")
        synced()
        bib.write_text("", encoding="utf-8")
        synced()
        con = ledger.connect()
        try:
            assert ledger_tables.stale(con) == set()
            assert ledger_tables.collection_names(con) == {"shelf": "Shelf"}
        finally:
            con.close()

    def test_a_lossy_read_records_nothing(self, renamed_corpus):
        text = renamed_corpus.BIB_FILE_PATH.read_text(encoding="utf-8")
        renamed_corpus.BIB_FILE_PATH.write_text(
            text + "@article{broken,\n  title = {T\n", encoding="utf-8"
        )
        synced()
        con = ledger.connect()
        try:
            assert ledger_tables.renames(con) == {}
        finally:
            con.close()
