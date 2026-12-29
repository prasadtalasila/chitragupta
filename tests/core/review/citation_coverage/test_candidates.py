import json
import os

import pytest

from chitragupta.core import config, review
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier
from chitragupta.core.draft.paper_passages import passage_digest
from chitragupta.core.corpus.retrieval import SearchResult
from chitragupta.core.refusals import NotFound
from chitragupta.core.review import _run_record, citation_coverage
from chitragupta.core.review.citation_coverage import _passage
from chitragupta.core.review.citation_coverage.candidates import build_candidates
from tests.conftest import add_item, plant_sidecar

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"
ANOMALY = "sample_ml_anomaly_2023"
INTEROP = "sample_std_interop_2021"

HEADING = "A. Limitations of the Current Architecture"
BEFORE = "The section describes the platform and its actor pattern for twins."
HELD = "Currently the platform stores events in a time series database via a collector."
AFTER = "Scalability limits appeared during validation of the platform."

DRAFT = (
    "# Twins\n"
    "\n"
    "## Keeping the twin true\n"
    "\n"
    f"Staleness budgets bound drift [@{SYNC}].\n"
    "\n"
    "## Using the state stream\n"
    "\n"
    f"Detectors read the state stream [@{FACTORY}].\n"
)

HITS = {
    "staleness budget drift": [
        (SYNC, "Sync", "x"),
        (ANOMALY, "Anomaly", f"{HEADING} {HELD} [12]"),
        (INTEROP, "Interop", "x"),
    ],
    "state stream detectors": [(ANOMALY, "Anomaly", f"{HELD}"), (OVERVIEW, "Overview", "x")],
}


@pytest.fixture(autouse=True)
def _corpus(isolated_config, monkeypatch):
    ledger.connect().close()
    for key in (OVERVIEW, SYNC, FACTORY, INTEROP):
        add_item(key, title=key)
    add_item(ANOMALY, title="Anomaly")
    plant_sidecar(
        ANOMALY,
        [
            {"text": BEFORE, "page": 12, "label": "text"},
            {"text": HEADING, "page": 13, "label": "section_header"},
            {"text": HELD, "page": 13, "label": "text"},
            {"text": AFTER, "page": 13, "label": "text"},
        ],
    )

    def search(query, k=5):
        return [
            SearchResult(citekey=key, title=title, score=1.0, snippet=snippet)
            for key, title, snippet in HITS.get(query, [])[:k]
        ]

    monkeypatch.setattr(citation_coverage.retrieval, "search", search)


def _draft(text=DRAFT):
    path = config.DRAFTS_DIR / "survey" / "dt.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    for query in HITS:
        dossier.log_retrieval(path, "search", query, 5, 3, 10)
    return path


def _filed(draft):
    citation_coverage.build_coverage(draft, list(HITS), formats=["md"], write=True)
    later = max(draft.stat().st_mtime, config.LEDGER_PATH.stat().st_mtime) + 10
    os.utime(review.report_path(draft, "coverage", "json"), (later, later))


def _cards(draft):
    return {card["heading"]: card for card in build_candidates(draft)["cards"]}


class TestTheReportKeepsItsQueries:
    def test_a_paper_found_by_two_queries_records_both(self):
        result = citation_coverage.compute_coverage(_draft(), list(HITS))
        assert [(q, r) for q, r, _ in result.hits[ANOMALY]] == [
            ("staleness budget drift", 2),
            ("state stream detectors", 1),
        ]

    def test_an_uncited_finding_carries_its_queries_and_passage(self):
        draft = _draft()
        payload = citation_coverage.build_coverage(draft, list(HITS))
        found = {f["citekey"]: f for f in payload["findings"]}
        assert found[ANOMALY]["queries"] == [
            {"query": "staleness budget drift", "rank": 2},
            {"query": "state stream detectors", "rank": 1},
        ]
        assert found[ANOMALY]["passage"] == {"page": 13, "index": 2, "digest": passage_digest(HELD)}

    def test_ids_and_totals_are_unchanged(self):
        draft = _draft()
        payload = citation_coverage.build_coverage(draft, list(HITS))
        assert payload["candidates_total"] == 4
        uncited = [f for f in payload["findings"] if f["status"] == "uncited_candidates"]
        assert {f["id"] for f in uncited} == {
            citation_coverage.finding_id(key, "uncited_candidates")
            for key in (ANOMALY, INTEROP, OVERVIEW)
        }

    def test_a_filed_run_records_its_duration(self):
        draft = _draft()
        citation_coverage.build_coverage(draft, list(HITS), formats=["md"], write=True)
        assert _run_record.last_seconds(draft, "coverage") >= 0

    def test_no_recorded_queries_is_refused(self):
        path = config.DRAFTS_DIR / "survey" / "bare.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(DRAFT, encoding="utf-8")
        with pytest.raises(NotFound, match="no recorded retrieval queries"):
            citation_coverage.build_coverage(path, [])

    def test_queries_fall_back_to_the_recorded_ones(self):
        draft = _draft()
        assert citation_coverage.build_coverage(draft, [])["queries"] == list(HITS)


class TestSnippetPassage:
    def test_the_passage_holding_most_of_the_snippet_is_chosen(self):
        assert _passage.snippet_passage(ANOMALY, f"{HEADING} {HELD}", "Anomaly") == {
            "page": 13,
            "index": 2,
            "digest": passage_digest(HELD),
        }

    def test_citation_markers_and_a_leading_title_are_ignored(self):
        snippet = f"Anomaly {HELD.replace('database', 'database [3, 7]')}"
        assert _passage.snippet_passage(ANOMALY, snippet, "Anomaly")["index"] == 2

    def test_a_snippet_sharing_too_little_has_no_passage(self):
        assert _passage.snippet_passage(ANOMALY, "sourdough hydration", "Anomaly") is None

    def test_a_paper_outside_the_corpus_has_none(self):
        assert _passage.snippet_passage("sample_dt_missing_2099", HELD, "") is None

    def test_a_paper_without_passages_has_none(self):
        assert _passage.snippet_passage(SYNC, HELD, SYNC) is None


class TestCards:
    def test_no_filed_report_means_no_cards(self):
        payload = build_candidates(_draft())
        assert (payload["report"], payload["cards"]) == ("missing", [])
        assert payload["recorded_queries"] == 2

    def test_rows_sit_under_the_section_whose_query_found_them(self):
        draft = _draft()
        _filed(draft)
        cards = _cards(draft)
        assert [r["citekey"] for r in cards["Keeping the twin true"]["to_judge"]] == [
            ANOMALY,
            INTEROP,
        ]
        assert [r["citekey"] for r in cards["Using the state stream"]["to_judge"]] == [
            ANOMALY,
            OVERVIEW,
        ]
        assert cards["Keeping the twin true"]["line"] == 3
        assert cards["Keeping the twin true"]["id"] == "h3"

    def test_a_row_carries_its_best_rank_every_query_and_its_passage(self):
        draft = _draft()
        _filed(draft)
        row = _cards(draft)["Using the state stream"]["to_judge"][0]
        assert row["best_rank"] == 1
        assert len(row["queries"]) == 2
        assert row["passage"]["index"] == 2

    def test_a_key_cited_since_the_run_leaves_the_cards(self):
        draft = _draft()
        _filed(draft)
        draft.write_text(DRAFT + f"\nMore [@{INTEROP}].\n", encoding="utf-8")
        keys = [r["citekey"] for c in build_candidates(draft)["cards"] for r in c["to_judge"]]
        assert INTEROP not in keys

    def test_a_bare_rejected_key_is_listed_as_rejected_not_to_judge(self):
        draft = _draft()
        _filed(draft)
        (dossier.dossier_dir(draft) / "rejected.md").write_text(
            f"| {INTEROP} (dup) | staleness budget drift | off topic |\n"
            f"| `{ANOMALY}` | q | general <!-- coverage-card 2026-12-16 --> |\n"
        )
        card = _cards(draft)["Keeping the twin true"]
        assert card["to_judge"] == []
        assert card["rejected"] == [
            {
                "citekey": INTEROP,
                "reason": "off topic",
                "query": "staleness budget drift",
                "by_card": False,
                "date": None,
            },
            {
                "citekey": ANOMALY,
                "reason": "general",
                "query": "q",
                "by_card": True,
                "date": "2026-12-16",
            },
        ]

    def test_a_key_rejected_twice_is_one_row_with_both_reasons(self):
        draft = _draft()
        _filed(draft)
        (dossier.dossier_dir(draft) / "rejected.md").write_text(
            f"| {INTEROP} | q1 | off topic |\n"
            f"| `{INTEROP}` | q2 | dup <!-- coverage-card 2026-12-16 --> |\n"
        )
        (row,) = _cards(draft)["Keeping the twin true"]["rejected"]
        assert row == {
            "citekey": INTEROP,
            "reason": "off topic; dup",
            "query": "q1",
            "by_card": True,
            "date": "2026-12-16",
        }

    def test_a_key_that_left_the_ledger_is_dropped(self):
        draft = _draft()
        _filed(draft)
        con = ledger.connect()
        con.execute("DELETE FROM items WHERE citekey = ?", (OVERVIEW,))
        con.commit()
        con.close()
        keys = [r["citekey"] for c in build_candidates(draft)["cards"] for r in c["to_judge"]]
        assert OVERVIEW not in keys

    def test_a_query_placed_nowhere_goes_to_the_whole_draft_card(self):
        draft = _draft()
        dossier.log_retrieval(draft, "search", "sourdough", 5, 1, 1)
        HITS["sourdough"] = [(OVERVIEW, "Overview", "x")]
        try:
            _filed(draft)
            whole = build_candidates(draft)["cards"][0]
        finally:
            del HITS["sourdough"]
        assert (whole["id"], whole["heading"], whole["line"]) == ("whole", None, 0)
        assert [r["citekey"] for r in whole["to_judge"]] == [OVERVIEW]

    def test_a_heading_deleted_since_the_run_moves_its_rows(self):
        draft = _draft()
        _filed(draft)
        draft.write_text(DRAFT.replace("## Using the state stream\n", ""), encoding="utf-8")
        report = review.report_path(draft, "coverage", "json")
        later = draft.stat().st_mtime + 10
        os.utime(report, (later, later))
        lines = {c["line"] for c in build_candidates(draft)["cards"]}
        assert lines <= {0, 3}

    def test_a_ledger_synced_after_the_report_makes_it_stale(self):
        draft = _draft()
        _filed(draft)
        later = review.report_path(draft, "coverage", "json").stat().st_mtime + 10
        os.utime(config.LEDGER_PATH, (later, later))
        assert build_candidates(draft)["report"] == "stale"

    def test_a_query_the_report_lacks_makes_it_stale(self):
        draft = _draft()
        _filed(draft)
        dossier.log_retrieval(draft, "search", "new query", 5, 0, 0)
        assert build_candidates(draft)["report"] == "stale"

    def test_a_report_filed_before_queries_were_kept_is_stale(self):
        draft = _draft()
        _filed(draft)
        path = review.report_path(draft, "coverage", "json")
        data = json.loads(path.read_text())
        for finding in data["findings"]:
            finding.pop("queries", None)
            finding.pop("passage", None)
        stamp = path.stat().st_mtime
        path.write_text(json.dumps(data))
        os.utime(path, (stamp, stamp))
        payload = build_candidates(draft)
        assert payload["report"] == "stale"

    def test_a_draft_at_the_drafts_root_has_no_genre(self):
        path = config.DRAFTS_DIR / "dt.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(DRAFT, encoding="utf-8")
        for query in HITS:
            dossier.log_retrieval(path, "search", query, 5, 3, 10)
        _filed(path)
        assert [c["line"] for c in build_candidates(path)["cards"]] == [3, 7]

    def test_a_current_report_says_so_with_its_counts(self):
        draft = _draft()
        _filed(draft)
        payload = build_candidates(draft)
        assert payload["report"] == "current"
        assert payload["queries_total"] == 2
        assert payload["last_seconds"] is not None
