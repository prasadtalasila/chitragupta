import json
import sqlite3

import pytest

from chitragupta.core.corpus import bib_collections, ledger
from chitragupta.core import ledger_tables
from chitragupta.core.corpus import retrieval
from chitragupta.core.corpus.bib_collections import (
    AmbiguousCollection,
    UnknownCollection,
    display_paths,
    is_slug_path,
    matches,
    parse,
    resolve,
)

from tests.conftest import make_reference

DEPTH_FOUR = {
    "digital-twins": "Digital Twins",
    "digital-twins.platforms": "Platforms",
    "digital-twins.platforms.cloud": "Cloud",
    "digital-twins.platforms.cloud.public": "Public",
}


class TestSlugPath:
    @pytest.mark.parametrize(
        "value", ["a", "industry-5-0", "digital-twin.use-cases.medical-1", "a1.b2.c3"]
    )
    def test_valid(self, value):
        assert is_slug_path(value)

    @pytest.mark.parametrize(
        "value", ["", "A", "a..b", ".a", "a.", "a b", "a/b", "a--b", "-a", "a-", "a > b"]
    )
    def test_invalid(self, value):
        assert not is_slug_path(value)


class TestParse:
    @pytest.mark.parametrize(
        "value,expected",
        [
            (None, ()),
            ("", ()),
            ("   ", ()),
            ("a", ("a",)),
            ("digital-twin.dt-platforms, a.b , Bad Path", ("digital-twin.dt-platforms", "a.b")),
            ("a, a", ("a",)),
            ("a, , b", ("a", "b")),
        ],
    )
    def test_reads_slug_paths_and_drops_invalid(self, value, expected):
        assert parse(value) == expected

    def test_order_is_preserved(self):
        assert parse("z, a, m") == ("z", "a", "m")


class TestMatches:
    @pytest.mark.parametrize(
        "wanted,expected",
        [
            ("a", True),
            ("a.b", True),
            ("a.b.c", True),
            ("a.bc", False),
            ("b", False),
            ("a.b.c.d", False),
            ("", False),
        ],
    )
    def test_is_subtree_per_segment(self, wanted, expected):
        assert matches(("a.b.c",), wanted) is expected

    def test_a_sibling_with_a_shared_prefix_is_not_selected(self):
        assert matches(("a.bc",), "a.b") is False

    def test_no_collections_matches_nothing(self):
        assert matches((), "a") is False


class TestDisplayPaths:
    def test_any_depth(self):
        shown = display_paths(DEPTH_FOUR, ["digital-twins.platforms.cloud.public"])
        assert shown["digital-twins.platforms.cloud.public"] == (
            "Digital Twins / Platforms / Cloud / Public"
        )
        assert shown["digital-twins.platforms"] == "Digital Twins / Platforms"

    def test_ancestors_are_implied_without_a_table(self):
        assert display_paths({}, ["x.y.z"]) == {"x": "x", "x.y": "x / y", "x.y.z": "x / y / z"}

    def test_a_missing_row_falls_back_to_its_segment(self):
        assert display_paths({"a": "A"}, ["a.b"])["a.b"] == "A / b"

    def test_a_table_row_with_no_papers_is_listed(self):
        assert display_paths({"a": "A", "a.c": "C"}, ["a"]) == {"a": "A", "a.c": "A / C"}

    def test_nothing_known(self):
        assert display_paths({}, []) == {}


class TestResolve:
    def test_slug_path_any_depth(self):
        assert resolve("digital-twins.platforms.cloud", DEPTH_FOUR, []) == (
            "digital-twins.platforms.cloud"
        )

    def test_a_slug_is_read_only_in_lower_case(self):
        assert resolve(" digital-twins ", DEPTH_FOUR, []) == "digital-twins"
        with pytest.raises(UnknownCollection):
            resolve("Digital-Twins", DEPTH_FOUR, [])

    def test_top_level_siblings_with_one_name_are_ambiguous(self):
        names = {"medical": "Medical", "medical-1": "Medical"}
        with pytest.raises(AmbiguousCollection) as e:
            resolve("Medical", names, [])
        assert e.value.slugs == ["medical", "medical-1"]
        assert resolve("medical-1", names, []) == "medical-1"

    def test_a_renamed_collection_does_not_capture_its_old_name(self):
        assert resolve("Old", {"old": "New", "old-1": "Old"}, []) == "old-1"

    def test_slug_path_known_only_from_an_entry(self):
        assert resolve("x.y", {}, ["x.y.z"]) == "x.y"

    def test_display_path_with_loose_spacing(self):
        assert resolve("digital twins/ platforms /CLOUD", DEPTH_FOUR, []) == (
            "digital-twins.platforms.cloud"
        )

    def test_a_name_containing_a_slash_is_never_split(self):
        names = {"net": "Networking", "net.tcp-ip": "TCP/IP"}
        assert resolve(" networking/TCP/IP ", names, []) == "net.tcp-ip"

    def test_a_single_segment_display_name(self):
        assert resolve("Medical", {"med": "Medical"}, []) == "med"

    def test_ambiguous_siblings_list_both(self):
        names = {"u": "Use Cases", "u.medical": "Medical", "u.medical-1": "Medical"}
        with pytest.raises(AmbiguousCollection) as e:
            resolve("Use Cases/Medical", names, [])
        assert e.value.slugs == ["u.medical", "u.medical-1"]
        assert e.value.wanted == "Use Cases/Medical"

    def test_unknown_flags_old_syntax(self):
        with pytest.raises(UnknownCollection) as e:
            resolve("Digital twins > Modelling", {}, [])
        assert e.value.old_syntax is True
        assert e.value.wanted == "Digital twins > Modelling"

    def test_unknown_slug(self):
        with pytest.raises(UnknownCollection) as e:
            resolve("a.nope", {"a": "A"}, [])
        assert e.value.old_syntax is False

    def test_a_scope_md_value_with_its_note_resolves_to_the_slug(self):
        value = "digital-twins.platforms   # Digital Twins / Platforms"
        assert resolve(value, DEPTH_FOUR, []) == "digital-twins.platforms"

    def test_a_hash_in_a_display_name_is_not_a_note(self):
        names = {"lang": "Languages", "lang.c-projects": "C# projects"}
        assert resolve("Languages/C# projects", names, []) == "lang.c-projects"

    def test_a_hash_name_is_not_cut_to_a_slug(self):
        names = {"c": "C", "c-projects": "C# projects"}
        assert resolve("C# projects", names, []) == "c-projects"

    def test_empty_is_unknown(self):
        with pytest.raises(UnknownCollection):
            resolve("  ", {"a": "A"}, [])


class TestReport:
    @staticmethod
    def rows(spec, discovered=()):
        return [
            {
                "citekey": key,
                "collections": json.dumps(list(paths)) if paths else None,
                "status": "discovered" if key in discovered else "parsed",
            }
            for key, paths in spec
        ]

    def listing(self, spec, names, discovered=()):
        return bib_collections.report(bib_collections.entries(self.rows(spec, discovered), names))

    def test_columns_and_counts_include_descendants_and_empty_rows(self):
        lines = self.listing(
            [("k1", ["a.b"]), ("k2", ["a"]), ("k3", [])],
            {"a": "Alpha", "a.b": "Beta", "a.c": "Gamma"},
            discovered=("k2",),
        )
        assert [line.split() for line in lines[:3]] == [
            ["a", "Alpha", "2", "(1", "parsed)"],
            ["a.b", "Alpha", "/", "Beta", "1", "(1", "parsed)"],
            ["a.c", "Alpha", "/", "Gamma", "0", "(0", "parsed)"],
        ]
        assert lines[-1] == "  3 collection(s)."

    def test_a_paper_in_two_branches_counts_once_per_ancestor(self):
        lines = self.listing([("k1", ["a.b", "a.c"])], {})
        assert lines[0].split() == ["a", "a", "1", "(1", "parsed)"]

    def test_columns_line_up(self):
        lines = self.listing([("k1", ["a.long-name"])], {})
        assert lines[0].index("a ") == lines[1].index("a.long-name")
        assert len({line.index(" 1 (") for line in lines[:2]}) == 1

    def test_nothing_recorded_points_at_the_importer(self):
        lines = self.listing([("k1", [])], {})
        assert lines[0] == "No collections recorded."
        assert "chitragupta-importer" in lines[1]

    def test_the_listing_is_byte_for_byte_what_it_was(self):
        lines = self.listing(
            [
                ("sample_dt_overview_2024", ["twins.modelling"]),
                ("sample_dt_sync_2023", ["twins"]),
                ("sample_ml_anomaly_2023", []),
            ],
            {"twins": "Digital Twins", "twins.modelling": "Modelling", "twins.empty": "Empty"},
            discovered=("sample_dt_sync_2023",),
        )
        assert lines == [
            "  twins            Digital Twins              2 (1 parsed)",
            "  twins.empty      Digital Twins / Empty      0 (0 parsed)",
            "  twins.modelling  Digital Twins / Modelling  1 (1 parsed)",
            "",
            "  3 collection(s).",
        ]


class TestEntries:
    rows = staticmethod(TestReport.rows)

    def test_nested_collections_count_the_papers_beneath_them(self):
        found = bib_collections.entries(
            self.rows(
                [
                    ("sample_dt_overview_2024", ["twins.modelling.sync"]),
                    ("sample_dt_sync_2023", ["twins.modelling"]),
                ],
                discovered=("sample_dt_sync_2023",),
            ),
            {"twins": "Digital Twins"},
        )
        assert found == [
            {"slug": "twins", "display": "Digital Twins", "papers": 2, "parsed": 1},
            {
                "slug": "twins.modelling",
                "display": "Digital Twins / modelling",
                "papers": 2,
                "parsed": 1,
            },
            {
                "slug": "twins.modelling.sync",
                "display": "Digital Twins / modelling / sync",
                "papers": 1,
                "parsed": 1,
            },
        ]

    def test_a_named_collection_with_no_paper_counts_zero(self):
        found = bib_collections.entries(
            self.rows([("sample_dt_factory_2022", [])]), {"reading": "Reading List"}
        )
        assert found == [{"slug": "reading", "display": "Reading List", "papers": 0, "parsed": 0}]

    def test_a_row_without_a_status_column_is_not_parsed(self):
        rows = [{"citekey": "k1", "collections": json.dumps(["a"])}]
        assert bib_collections.entries(rows, {}) == [
            {"slug": "a", "display": "a", "papers": 1, "parsed": 0}
        ]

    def test_nothing_recorded_is_an_empty_list(self):
        assert bib_collections.entries(self.rows([("sample_dt_factory_2022", [])]), {}) == []


class TestTheLedgerColumn:
    @pytest.fixture(autouse=True)
    def _rows_by_name(self, ledger_con):
        ledger_con.row_factory = sqlite3.Row
        yield
        ledger_con.row_factory = None

    def test_a_reference_with_collections_round_trips(self, ledger_con):
        ledger.upsert_reference(ledger_con, make_reference(citekey="a_2024", collections=("x.y",)))
        row = ledger_con.execute("SELECT * FROM items WHERE citekey = 'a_2024'").fetchone()
        assert json.loads(row["collections"]) == ["x.y"]
        assert bib_collections.of_row(row) == ("x.y",)

    def test_no_collections_is_stored_as_null_not_an_empty_array(self, ledger_con):
        ledger.upsert_reference(ledger_con, make_reference(citekey="b_2024"))
        row = ledger_con.execute("SELECT * FROM items WHERE citekey = 'b_2024'").fetchone()
        assert row["collections"] is None
        assert bib_collections.of_row(row) == ()

    def test_an_update_rewrites_them(self, ledger_con):
        ledger.upsert_reference(ledger_con, make_reference(citekey="c_2024", collections=("old",)))
        ledger.upsert_reference(ledger_con, make_reference(citekey="c_2024", collections=("new",)))
        row = ledger_con.execute("SELECT * FROM items WHERE citekey = 'c_2024'").fetchone()
        assert bib_collections.of_row(row) == ("new",)

    @pytest.mark.parametrize("stored", ["not json", "{}", '"a string"', "7"])
    def test_an_unreadable_value_narrows_a_filter_rather_than_raising(self, ledger_con, stored):
        ledger.upsert_reference(ledger_con, make_reference(citekey="d_2024"))
        ledger_con.execute("UPDATE items SET collections = ? WHERE citekey = 'd_2024'", (stored,))
        row = ledger_con.execute("SELECT * FROM items WHERE citekey = 'd_2024'").fetchone()
        assert bib_collections.of_row(row) == ()

    def test_a_tuple_row_reads_as_none_rather_than_raising(self, ledger_con):
        ledger.upsert_reference(ledger_con, make_reference(citekey="e_2024"))
        ledger_con.row_factory = None
        row = ledger_con.execute("SELECT * FROM items").fetchone()
        assert bib_collections.of_row(row) == ()

    def test_a_row_from_before_the_column_existed_reads_as_none(self):
        con = sqlite3.connect(":memory:")
        con.row_factory = sqlite3.Row
        con.execute("CREATE TABLE items (citekey TEXT)")
        con.execute("INSERT INTO items VALUES ('old_2019')")
        row = con.execute("SELECT * FROM items").fetchone()
        assert bib_collections.of_row(row) == ()
        con.close()


class TestRetrievalFilter:
    def test_unfiltered_search_returns_everything(self, collection_corpus):
        found = retrieval.search("modelling", k=10)
        assert {r.citekey for r in found} == {"in_sub_2024", "in_other_2024", "uncollected_2024"}

    def test_a_parent_collection_selects_the_subtree(self, collection_corpus):
        found = retrieval.search("modelling", k=10, collection="digital-twins")
        assert {r.citekey for r in found} == {"in_sub_2024"}

    def test_an_unknown_collection_is_refused(self, collection_corpus):
        with pytest.raises(UnknownCollection):
            retrieval.search("modelling", k=10, collection="nonexistent")

    def test_a_display_path_selects_the_same_subtree(self, collection_corpus):
        con = ledger.connect()
        try:
            ledger_tables.replace_collection_names(
                con, {"digital-twins": "Digital Twins", "digital-twins.modelling": "Modelling"}
            )
            con.commit()
        finally:
            con.close()
        found = retrieval.search("modelling", k=10, collection="Digital Twins/Modelling")
        assert {r.citekey for r in found} == {"in_sub_2024"}

    def test_passage_search_filters_by_the_same_rule(self, collection_corpus):
        from chitragupta.core.corpus.retrieval import passages as retrieval_passages

        with pytest.raises(UnknownCollection):
            retrieval_passages.search_passages("modelling", k=10, collection="nope")
        found = retrieval_passages.search_passages("modelling", k=10, collection="reading-list")
        assert {r.citekey for r in found.results} <= {"in_other_2024"}

    def test_an_item_with_no_collections_is_excluded_by_any_filter(self, collection_corpus):
        found = retrieval.search("modelling", k=10, collection="reading-list")
        assert "uncollected_2024" not in {r.citekey for r in found}

    def test_scores_do_not_change_when_a_filter_is_applied(self, collection_corpus):
        unfiltered = {r.citekey: r.score for r in retrieval.search("modelling", k=10)}
        filtered = retrieval.search("modelling", k=10, collection="digital-twins")
        assert filtered[0].score == unfiltered["in_sub_2024"]
