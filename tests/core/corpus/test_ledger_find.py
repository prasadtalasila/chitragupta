import pytest

from chitragupta.core.corpus import ledger_find

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"
ANOMALY = "sample_ml_anomaly_2023"
INTEROP = "sample_std_interop_2021"


def _row(citekey, title, authors, year=None, status="parsed"):
    return {"citekey": citekey, "title": title, "authors": authors, "year": year, "status": status}


ROWS = [
    _row(
        ANOMALY,
        "Lightweight Anomaly Detection over Digital-Twin State Streams",
        ["F. Farah", "G. Gupta"],
        "2023",
    ),
    _row(FACTORY, "A Digital Twin on the Factory Floor", ["E. Eriksen"], 2022, "no_pdf"),
    _row(OVERVIEW, "Digital {Twins}: Definitions", ["A. Author", "B. Builder"], "2024"),
    _row(
        SYNC,
        "State Synchronisation Strategies for Operational Digital Twins",
        ["C. Chen", "E. Eriksen"],
        None,
    ),
    _row(INTEROP, None, [], "2021", "parse_failed"),
]


def _keys(rows):
    return [row["citekey"] for row in rows]


class TestMatching:
    @pytest.mark.parametrize(
        "text, field, found",
        [
            ("overview", "citekey", [OVERVIEW]),
            ("SAMPLE dt", "citekey", [FACTORY, OVERVIEW, SYNC]),
            ("synchronisation", "title", [SYNC]),
            ("twins definitions", "title", [OVERVIEW]),
            ("eriksen", "author", [FACTORY, SYNC]),
            ("e. eriksen", "author", [FACTORY, SYNC]),
            ("chen eriksen", "author", []),
            ("chen", "title", []),
            ("interop", "title", []),
            ("eriksen twin", "all", [FACTORY, SYNC]),
            ("2021 interop", "all", [INTEROP]),
        ],
    )
    def test_every_word_is_a_substring_of_the_chosen_field(self, text, field, found):
        assert _keys(ledger_find.find(ROWS, text, field)) == found

    def test_braces_and_case_are_ignored_on_both_sides(self):
        assert _keys(ledger_find.find(ROWS, "{TWINS}:", "title")) == [OVERVIEW]

    def test_an_empty_query_keeps_every_row(self):
        assert _keys(ledger_find.find(ROWS, "  ", "all")) == _keys(ROWS)

    def test_an_author_is_an_exact_name(self):
        assert _keys(ledger_find.by_author(ROWS, "E. Eriksen")) == [FACTORY, SYNC]
        assert ledger_find.by_author(ROWS, "e. eriksen") == []
        assert ledger_find.by_author(ROWS, "Eriksen") == []


class TestOrder:
    def test_match_ranks_the_citekey_then_the_title_then_an_author(self):
        rows = [
            _row(SYNC, "On sample_dt", []),
            _row(ANOMALY, "x", ["Sample_dt Person"]),
            _row(FACTORY, "y", []),
            _row(OVERVIEW, "z", []),
        ]
        ranked = ledger_find.ordered(rows, "match", False, "sample_dt_overview_2024")
        assert _keys(ranked) == [OVERVIEW, FACTORY, SYNC, ANOMALY]
        ranked = ledger_find.ordered(rows, "match", False, "sample_dt")
        assert _keys(ranked) == [FACTORY, OVERVIEW, SYNC, ANOMALY]
        ranked = ledger_find.ordered(rows, "match", False, "On")
        assert _keys(ranked) == [SYNC, ANOMALY, FACTORY, OVERVIEW]

    def test_match_with_no_query_is_citekey_order(self):
        assert _keys(ledger_find.ordered(ROWS, "match", False, None)) == sorted(_keys(ROWS))

    @pytest.mark.parametrize(
        "sort, ascending",
        [
            ("citekey", [FACTORY, OVERVIEW, SYNC, ANOMALY, INTEROP]),
            ("title", [FACTORY, OVERVIEW, ANOMALY, SYNC, INTEROP]),
            ("authors", [OVERVIEW, SYNC, FACTORY, ANOMALY, INTEROP]),
            ("year", [INTEROP, FACTORY, ANOMALY, OVERVIEW, SYNC]),
            ("status", [FACTORY, INTEROP, OVERVIEW, SYNC, ANOMALY]),
        ],
    )
    def test_each_sort_ties_on_citekey_and_puts_none_last(self, sort, ascending):
        assert _keys(ledger_find.ordered(ROWS, sort, False, None)) == ascending
        missing = [row["citekey"] for row in ROWS if ledger_find.sort_value(row, sort) is None]
        present = [key for key in ascending if key not in missing]
        descending = _keys(ledger_find.ordered(ROWS, sort, True, None))
        assert descending == list(reversed(present)) + missing

    def test_the_default_sort_is_match_with_a_query(self):
        assert ledger_find.resolved_sort(None, "x") == "match"
        assert ledger_find.resolved_sort(None, None) == "citekey"
        assert ledger_find.resolved_sort("year", "x") == "year"


class TestGrouped:
    def test_each_group_is_ranked_and_counted(self):
        found = ledger_find.grouped(ROWS, "e", 5)
        assert _keys(found["citekeys"]) == [FACTORY, OVERVIEW, SYNC, ANOMALY, INTEROP]
        assert found["authors"][0] == {"name": "E. Eriksen", "papers": 2}
        assert found["counts"] == {"citekeys": 5, "authors": 3, "titles": 4}

    def test_the_limit_bounds_each_list_but_not_its_count(self):
        found = ledger_find.grouped(ROWS, "sample", 2)
        assert _keys(found["citekeys"]) == [FACTORY, OVERVIEW]
        assert found["counts"]["citekeys"] == 5
        assert (found["titles"], found["authors"]) == ([], [])

    def test_authors_with_more_papers_lead_then_by_name(self):
        found = ledger_find.grouped(ROWS, "g", 5)
        assert [author["name"] for author in found["authors"]] == ["G. Gupta"]
        found = ledger_find.grouped(ROWS, ".", 5)
        assert [author["name"] for author in found["authors"]][:2] == ["E. Eriksen", "A. Author"]
