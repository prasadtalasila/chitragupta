from chitragupta.cli.corpus import sync
from chitragupta.core import ledger_tables
from chitragupta.core.corpus import ledger
from tests.kits.corpus import renames_bib


class TestSyncRun:
    def test_the_stale_line_names_the_new_key(self, renamed_corpus, capsys):
        capsys.readouterr()
        sync.run()
        out = capsys.readouterr().out
        assert (
            "stale   lehner_pattern_2023-1 (no longer in bibliography.bib; "
            "renamed to lehner_pattern_2023, same PDF)" in out
        )

    def test_rename_is_recorded_before_the_prune(self, renamed_corpus, capsys):
        sync.run(remove_stale=True)
        assert "renamed to lehner_pattern_2023" in capsys.readouterr().out
        con = ledger.connect()
        try:
            assert ledger_tables.renames(con) == {
                "lehner_pattern_2023-1": ("lehner_pattern_2023", "pdf_hash", True)
            }
            assert "lehner_pattern_2023-1" not in ledger.known_citekeys(con)
        finally:
            con.close()

    def test_the_report_points_at_dossier_status(self, renamed_corpus, capsys):
        capsys.readouterr()
        sync.run()
        assert "chitragupta draft dossier status --all" in capsys.readouterr().out

    def test_deleting_one_of_two_entries_sharing_a_pdf_is_not_a_rename(
        self, renamed_corpus, capsys
    ):
        bib = renamed_corpus.BIB_FILE_PATH
        bib.write_text(
            renames_bib([("lehner_pattern_2023-1", "a.pdf"), ("lehner_pattern_2023", "b.pdf")]),
            encoding="utf-8",
        )
        sync.run()
        bib.write_text(renames_bib([("lehner_pattern_2023", "b.pdf")]), encoding="utf-8")
        capsys.readouterr()
        sync.run()
        out = capsys.readouterr().out
        assert "(no longer in bibliography.bib; same PDF as lehner_pattern_2023)" in out
        con = ledger.connect()
        try:
            assert ledger_tables.renames(con) == {}
        finally:
            con.close()
