import json

import pytest

from chitragupta.core import config, envelope, events, review
from chitragupta.core.refusals import NotFound, OutsideProject, UsageRefused
from chitragupta.core.review import citation_coverage

from tests.conftest import add_citable, content_draft


class TestCitedCitekeys:
    def test_extracts_pandoc_and_latex_citations(self, tmp_path):
        draft = tmp_path / "draft.md"
        draft.write_text("Digital twins [@smith_2024] enable X. \\citep{jones_2023}\n")
        assert citation_coverage.cited_citekeys(draft) == {"smith_2024", "jones_2023"}

    def test_a_citation_between_latex_quotes_in_a_tex_draft_is_cited(self, tmp_path):
        draft = tmp_path / "chapter.tex"
        draft.write_text("A ``term'' \\citep{sample_dt_overview_2024} and ``more''.\n")
        assert citation_coverage.cited_citekeys(draft) == {"sample_dt_overview_2024"}

    def test_empty_draft_has_no_citations(self, tmp_path):
        draft = tmp_path / "draft.md"
        draft.write_text("No citations here.\n")
        assert citation_coverage.cited_citekeys(draft) == set()


class TestComputeCoverage:
    def test_full_coverage_when_every_candidate_cited(self, ledger_con, tmp_path):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = tmp_path / "draft.md"
        draft.write_text("Composable twins [@a2024] are useful.\n")

        result = citation_coverage.compute_coverage(draft, ["digital twin composability"])

        assert result.candidates == {"a2024": "Digital Twin Composability"}
        assert result.cited_candidates == {"a2024"}
        assert result.uncited_candidates == set()
        assert result.coverage_pct == 100.0

    def test_partial_coverage_lists_uncited_candidates(self, ledger_con, tmp_path):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        add_citable(ledger_con, "b2024", title="Digital Twin Simulation")
        draft = tmp_path / "draft.md"
        draft.write_text("Composable twins [@a2024] are useful.\n")

        result = citation_coverage.compute_coverage(draft, ["digital twin"])

        assert result.cited_candidates == {"a2024"}
        assert result.uncited_candidates == {"b2024"}
        assert result.coverage_pct == 50.0

    def test_no_candidates_gives_none_coverage(self, ledger_con, tmp_path):
        draft = tmp_path / "draft.md"
        draft.write_text("Nothing relevant [@a2024].\n")

        result = citation_coverage.compute_coverage(draft, ["completely unrelated nonsense query"])

        assert result.candidates == {}
        assert result.coverage_pct is None
        assert result.cited_outside_candidates == {"a2024"}

    def test_cited_outside_candidates_tracked_separately(self, ledger_con, tmp_path):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = tmp_path / "draft.md"
        draft.write_text("[@a2024] and also [@never_retrieved_2024].\n")

        result = citation_coverage.compute_coverage(draft, ["digital twin composability"])

        assert result.cited_outside_candidates == {"never_retrieved_2024"}
        assert result.uncited_candidates == set()


class TestSpellingCorrections:
    def test_corrections_are_recorded_per_query(self, spelling_corrected, tmp_path):
        draft = tmp_path / "draft.md"
        draft.write_text("Text [@a2024].\n")
        result = citation_coverage.compute_coverage(draft, ["strucutral health", "models"])
        assert result.corrections == {"strucutral health": "strucutral ~> structural"}
        assert set(result.candidates) == {"a2024", "b2024"}


class TestBuildCoverage:
    def _draft(self, cfg, ledger_con):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        add_citable(ledger_con, "b2024", title="Digital Twin Simulation")
        draft = content_draft(cfg, "drafts/dt/survey.md")
        draft.write_text(
            "Composable twins [@a2024] are useful [@never_retrieved_2024].\n", encoding="utf-8"
        )
        return draft

    def test_a_missing_draft_is_not_found(self, isolated_config):
        with pytest.raises(NotFound, match="No such draft"):
            citation_coverage.build_coverage(config.DRAFTS_DIR / "nope.md", ["x"])

    def test_a_draft_outside_content_is_refused(self, isolated_config, tmp_path):
        outside = tmp_path / "outside.md"
        outside.write_text("[@a2024]\n", encoding="utf-8")
        with pytest.raises(OutsideProject, match="outside the content directory"):
            citation_coverage.build_coverage(outside, ["x"])

    def test_the_payload_is_the_report_then_what_was_written(self, isolated_config, ledger_con):
        draft = self._draft(isolated_config, ledger_con)
        payload = citation_coverage.build_coverage(draft, ["digital twin"])
        result = citation_coverage.compute_coverage(draft, ["digital twin"])
        command = citation_coverage.INVOCATION.command(
            {"draft": draft, "queries": ["digital twin"]}
        )
        report = citation_coverage.coverage_payload(draft, ["digital twin"], 5, result, command)
        placed = review.placed(envelope.envelope("review coverage", command), report)
        assert payload == {**placed, "written": {}, "notes": []}
        assert list(payload)[-2:] == ["written", "notes"]
        assert not config.REVIEW_DIR.exists()

    def test_write_files_the_report_and_its_json(self, isolated_config, ledger_con):
        draft = self._draft(isolated_config, ledger_con)
        payload = citation_coverage.build_coverage(
            draft, ["digital twin"], formats=["md"], write=True
        )
        assert payload["written"] == {
            "md": str(review.report_path(draft, "coverage")),
            "json": str(review.report_path(draft, "coverage", "json")),
        }
        filed = json.loads(
            review.report_path(draft, "coverage", "json").read_text(encoding="utf-8")
        )
        assert filed == {key: value for key, value in payload.items() if key != "written"}

    def test_the_report_is_shown_before_it_is_filed(self, isolated_config, ledger_con):
        draft = self._draft(isolated_config, ledger_con)
        seen = []
        with events.sink(
            lambda e: seen.append((e, review.report_path(draft, "coverage").exists()))
        ):
            payload = citation_coverage.build_coverage(
                draft, ["digital twin"], formats=["md"], write=True
            )
        report = {key: value for key, value in payload.items() if key not in ("written", "notes")}
        assert seen == [({"kind": review.REPORT_READY, "report": report}, False)]

    @pytest.mark.parametrize("k", [0, -3])
    def test_k_below_one_is_refused_and_nothing_is_filed(self, isolated_config, ledger_con, k):
        draft = self._draft(isolated_config, ledger_con)
        with pytest.raises(UsageRefused, match="--k must be >= 1"):
            citation_coverage.build_coverage(draft, ["digital twin"], k=k, write=True)
        assert not review.report_path(draft, "coverage", "json").exists()

    def test_k_of_one_still_runs(self, isolated_config, ledger_con):
        draft = self._draft(isolated_config, ledger_con)
        assert citation_coverage.build_coverage(draft, ["digital twin"], k=1)["k"] == 1

    def test_the_command_records_json_and_write(self, isolated_config, ledger_con, emitted):
        draft = self._draft(isolated_config, ledger_con)
        payload = citation_coverage.build_coverage(
            draft, ["digital twin"], k=3, formats=["md"], write=True
        )
        assert payload["command"].endswith("--k 3 --write --formats md --json")
        assert [event["kind"] for event in emitted] == [review.REPORT_READY]
