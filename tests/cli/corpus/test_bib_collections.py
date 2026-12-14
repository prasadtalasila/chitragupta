import pytest

from chitragupta.cli.corpus import ledger as ledger_cli
from chitragupta.cli.draft import retrieve
from chitragupta.core import ledger_tables
from chitragupta.core.corpus import ledger

from tests.conftest import make_reference


class TestRetrievalFilter:
    def test_the_cli_refuses_an_unknown_collection_with_exit_2(self, collection_corpus, capsys):
        assert retrieve.main(["search", "modelling", "--collection", "Digital twins > X"]) == 2
        err = capsys.readouterr().err
        assert "no collection 'Digital twins > X'" in err
        assert "corpus ledger --collections" in err
        assert "slug paths" in err

    def test_the_cli_refuses_an_ambiguous_display_path(self, collection_corpus, capsys):
        con = ledger.connect()
        try:
            ledger_tables.replace_collection_names(
                con, {"u": "Use Cases", "u.medical": "Medical", "u.medical-1": "Medical"}
            )
            con.commit()
        finally:
            con.close()
        assert retrieve.main(["search", "modelling", "--collection", "Use Cases/Medical"]) == 2
        err = capsys.readouterr().err
        assert "names 2 collections; pass one slug path:" in err
        assert "u.medical\n" in err and "u.medical-1" in err

    def test_the_log_records_the_resolved_slug(self, collection_corpus, capsys):
        from chitragupta.core.draft import dossier

        con = ledger.connect()
        try:
            ledger_tables.replace_collection_names(con, {"digital-twins": "Digital Twins"})
            con.commit()
        finally:
            con.close()
        draft = collection_corpus.DRAFTS_DIR / "s.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text("# S\n", encoding="utf-8")
        dossier.init(draft, "survey")
        argv = ["search", "modelling", "--collection", "digital twins", "--log", str(draft)]
        assert retrieve.main(argv) == 0
        log = (dossier.dossier_dir(draft) / "retrieval.md").read_text(encoding="utf-8")
        assert "| digital-twins |" in log
        assert "digital twins |" not in log


class TestTheLedgerCLI:
    @pytest.fixture
    def corpus(self, isolated_config, ledger_con):
        for citekey, collections in (
            ("shelved_2024", ("digital-twins.modelling",)),
            ("elsewhere_2024", ("reading-list",)),
            ("bare_2024", ()),
        ):
            ledger.upsert_reference(
                ledger_con, make_reference(citekey=citekey, collections=collections)
            )
        ledger_con.commit()
        return isolated_config

    def test_collections_lists_every_path_with_its_ancestors(self, corpus, capsys):
        assert ledger_cli.main(["--collections"]) == 0
        rows = [line.split() for line in capsys.readouterr().out.splitlines()]
        assert ["digital-twins", "digital-twins", "1", "(0", "parsed)"] in rows
        assert [
            "digital-twins.modelling",
            "digital-twins",
            "/",
            "modelling",
            "1",
            "(0",
            "parsed)",
        ] in rows
        assert ["reading-list", "reading-list", "1", "(0", "parsed)"] in rows
        assert ["3", "collection(s)."] in rows

    def test_collections_on_a_corpus_without_any_explains_why(
        self, isolated_config, ledger_con, capsys
    ):
        ledger.upsert_reference(ledger_con, make_reference(citekey="none_2024"))
        ledger_con.commit()
        assert ledger_cli.main(["--collections"]) == 0
        out = capsys.readouterr().out
        assert "No collections recorded." in out
        assert "chitragupta-importer" in out

    def test_collection_filters_the_listing_and_includes_the_subtree(self, corpus, capsys):
        assert ledger_cli.main(["--collection", "digital-twins"]) == 0
        out = capsys.readouterr().out
        assert "shelved_2024" in out
        assert "elsewhere_2024" not in out
        assert "bare_2024" not in out

    def test_an_unknown_collection_is_refused_with_exit_2(self, corpus, capsys):
        assert ledger_cli.main(["--collection", "nonexistent"]) == 2
        err = capsys.readouterr().err
        assert "no collection 'nonexistent'" in err
        assert "slug paths" not in err

    def test_an_empty_named_collection_says_so(self, corpus, capsys):
        con = ledger.connect()
        try:
            ledger_tables.replace_collection_names(con, {"empty-shelf": "Empty shelf"})
            con.commit()
        finally:
            con.close()
        assert ledger_cli.main(["--collection", "Empty shelf"]) == 0
        assert "No items in collection 'empty-shelf'." in capsys.readouterr().out

    def test_collections_lists_names_from_the_ledger(self, corpus, capsys):
        con = ledger.connect()
        try:
            ledger_tables.replace_collection_names(
                con, {"digital-twins": "Digital Twins", "digital-twins.modelling": "Modelling"}
            )
            con.commit()
        finally:
            con.close()
        assert ledger_cli.main(["--collections"]) == 0
        rows = [line.split() for line in capsys.readouterr().out.splitlines()]
        assert [
            "digital-twins.modelling",
            "Digital",
            "Twins",
            "/",
            "Modelling",
            "1",
            "(0",
            "parsed)",
        ] in rows
