import json
from pathlib import Path

from chitragupta.cli.review import coverage
from chitragupta.cli.review.coverage import render_report
from chitragupta.core import config
from chitragupta.core.review import citation_coverage

from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from chitragupta.core import review
from tests.conftest import add_citable
from tests.kits.review import filed_then


def payload(draft, queries, result):
    return citation_coverage.coverage_payload(draft, queries, 5, result, "cmd")


class TestFormatReport:
    def test_reports_coverage_percentage_and_gaps(self, ledger_con, tmp_path):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        add_citable(ledger_con, "b2024", title="Digital Twin Simulation")
        draft = tmp_path / "draft.md"
        draft.write_text("Composable twins [@a2024] are useful.\n")

        result = citation_coverage.compute_coverage(draft, ["digital twin"])
        report = render_report(payload(draft, ["digital twin"], result))

        assert "Coverage: 50%" in report
        assert "b2024: Digital Twin Simulation" in report

    def test_reports_citations_outside_candidates(self, ledger_con, tmp_path):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = tmp_path / "draft.md"
        draft.write_text("[@a2024] and also [@never_retrieved_2024].\n")

        result = citation_coverage.compute_coverage(draft, ["digital twin composability"])
        report = render_report(payload(draft, ["digital twin composability"], result))

        assert "Cited but not surfaced by these queries" in report
        assert "never_retrieved_2024" in report

    def test_reports_no_candidates_message(self, tmp_path):
        draft = tmp_path / "draft.md"
        draft.write_text("Nothing here.\n")
        result = citation_coverage.CoverageResult()
        report = render_report(payload(draft, ["x"], result))
        assert "No candidates found" in report


class TestSpellingCorrections:
    def test_both_reports_and_the_payload_show_them(
        self, spelling_corrected, isolated_config, capsys
    ):
        draft = _draft("Text [@a2024].\n")
        argv = [str(draft), "--query", "strucutral health"]
        assert coverage.main(argv) == 0
        out = capsys.readouterr().out
        assert "Spelling corrections:\n  - strucutral health: strucutral ~> structural" in out
        assert coverage.main([*argv, "--json", "--write"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["corrections"] == {"strucutral health": "strucutral ~> structural"}
        written = next(config.REVIEW_DIR.rglob("*.md")).read_text()
        assert "## Spelling corrections" in written
        assert "- `strucutral health`: strucutral ~> structural" in written

    def test_without_corrections_nothing_changes(self, ledger_con, isolated_config, capsys):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft()
        argv = [str(draft), "--query", "digital twin", "--json", "--write"]
        assert coverage.main(argv) == 0
        out = capsys.readouterr().out
        assert "corrections" not in json.loads(out)
        filed = review.report_path(draft, "coverage", "json")
        written = json.loads(out)["written"]
        assert written["md"] == str(review.report_path(draft, "coverage"))
        assert written["json"] == str(filed)
        assert out == filed_then(filed.read_text(encoding="utf-8"), written=written)
        assert "Spelling corrections" not in next(config.REVIEW_DIR.rglob("*.md")).read_text()
        assert coverage.main([str(draft), "--query", "digital twin"]) == 0
        assert "Spelling corrections" not in capsys.readouterr().out


def _draft(text: str = "Composable twins [@a2024] are useful.\n", name: str = "draft.md") -> Path:
    path = config.DRAFTS_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text)
    return path


class TestMain:
    def test_main_prints_report_and_returns_zero(self, ledger_con, isolated_config, capsys):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft()

        rc = coverage.main([str(draft), "--query", "digital twin composability"])

        assert rc == 0
        out = capsys.readouterr().out
        assert "Coverage: 100%" in out

    def test_main_supports_repeated_query_and_custom_k(self, ledger_con, isolated_config, capsys):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft("[@a2024]\n")

        rc = coverage.main(
            [
                str(draft),
                "--query",
                "digital twin",
                "--query",
                "composability",
                "--k",
                "1",
            ]
        )

        assert rc == 0


class TestWrite:
    def test_off_by_default(self, ledger_con, isolated_config, capsys):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft()

        coverage.main([str(draft), "--query", "digital twin composability"])

        assert not config.REVIEW_DIR.exists()

    def test_write_lands_in_the_mirrored_review_dir(self, ledger_con, isolated_config, capsys):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft(name="dt/survey.md")

        rc = coverage.main(
            [
                str(draft),
                "--query",
                "digital twin composability",
                "--write",
                "--formats",
                "md",
            ]
        )

        assert rc == 0
        report = config.REVIEW_DIR / "dt" / "survey.coverage.md"
        assert report.is_file()

    def test_the_report_records_its_queries(self, ledger_con, isolated_config, capsys):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft()

        coverage.main(
            [
                str(draft),
                "--query",
                "digital twin",
                "--query",
                "composability",
                "--k",
                "3",
                "--write",
                "--formats",
                "md",
            ]
        )

        text = (config.REVIEW_DIR / "draft.coverage.md").read_text()
        assert "Review aid, not a gate" in text
        assert "--query 'digital twin' --query composability" in text
        assert "--k 3" in text

    def test_no_candidates_says_so_rather_than_reporting_zero_percent(
        self, ledger_con, isolated_config, capsys
    ):
        draft = _draft("[@a2024]\n")

        coverage.main([str(draft), "--query", "nothing matches this", "--write", "--formats", "md"])

        text = (config.REVIEW_DIR / "draft.coverage.md").read_text()
        assert "No candidates found for any query" in text
        assert "%" not in text.split("## Coverage")[1]

    def test_uncited_candidates_are_listed_with_their_titles(
        self, ledger_con, isolated_config, capsys
    ):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft("Cites nothing from the corpus.\n")

        coverage.main(
            [str(draft), "--query", "digital twin composability", "--write", "--formats", "md"]
        )

        text = (config.REVIEW_DIR / "draft.coverage.md").read_text()
        assert "### Retrieved but not cited" in text
        assert "`a2024` -- Digital Twin Composability" in text

    def test_a_citekey_cited_but_not_surfaced_is_listed_as_not_a_gap(
        self, ledger_con, isolated_config, capsys
    ):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        add_citable(ledger_con, "b2023", title="Unrelated Runtime Verification")
        draft = _draft("Cites both [@a2024] [@b2023].\n")

        coverage.main(
            [
                str(draft),
                "--query",
                "digital twin composability",
                "--k",
                "1",
                "--write",
                "--formats",
                "md",
            ]
        )

        text = (config.REVIEW_DIR / "draft.coverage.md").read_text()
        assert "### Cited but not surfaced by these queries" in text
        assert "Not necessarily a problem" in text
        assert "`b2023`" in text

    def test_the_recorded_command_regenerates_the_file(self, ledger_con, isolated_config, capsys):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft()

        coverage.main([str(draft), "--query", "digital twin", "--write", "--formats", "md"])

        text = (config.REVIEW_DIR / "draft.coverage.md").read_text()
        assert "--write" in text

    def test_two_runs_over_unchanged_input_are_byte_identical(
        self, ledger_con, isolated_config, capsys
    ):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft()
        argv = [str(draft), "--query", "digital twin", "--write", "--formats", "md"]

        coverage.main(argv)
        first = (config.REVIEW_DIR / "draft.coverage.md").read_bytes()
        coverage.main(argv)
        second = (config.REVIEW_DIR / "draft.coverage.md").read_bytes()

        assert first == second


class TestJsonPayload:
    def test_json_flag_prints_the_payload_instead_of_text(
        self, ledger_con, isolated_config, capsys
    ):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft()

        rc = coverage.main([str(draft), "--query", "digital twin composability", "--json"])

        assert rc == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["aid"] == "coverage"
        assert payload["coverage_pct"] == 100.0

    def test_json_flag_alone_does_not_write_a_file(self, ledger_con, isolated_config, capsys):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft()

        coverage.main([str(draft), "--query", "digital twin composability", "--json"])

        assert not config.REVIEW_DIR.exists()

    def test_findings_match_the_printed_report_one_for_one(
        self, ledger_con, isolated_config, capsys
    ):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        add_citable(ledger_con, "b2024", title="Digital Twin Simulation")
        draft = _draft()

        coverage.main([str(draft), "--query", "digital twin", "--json"])
        payload = json.loads(capsys.readouterr().out)

        result = citation_coverage.compute_coverage(draft, ["digital twin"])
        statuses = {f["citekey"]: f["status"] for f in payload["findings"]}
        assert statuses == {
            **{key: "uncited_candidates" for key in result.uncited_candidates},
            **{key: "cited_outside_candidates" for key in result.cited_outside_candidates},
        }

    def test_uncited_candidates_carry_their_title(self, ledger_con, isolated_config, capsys):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        add_citable(ledger_con, "b2024", title="Digital Twin Simulation")
        draft = _draft()

        coverage.main([str(draft), "--query", "digital twin", "--json"])
        payload = json.loads(capsys.readouterr().out)

        by_key = {f["citekey"]: f for f in payload["findings"]}
        assert by_key["b2024"]["title"] == "Digital Twin Simulation"

    def test_a_citekey_outside_the_candidates_is_still_a_finding_with_no_candidates_at_all(
        self, ledger_con, isolated_config, capsys
    ):
        draft = _draft("Nothing relevant [@a2024].\n")

        coverage.main([str(draft), "--query", "completely unrelated nonsense query", "--json"])
        payload = json.loads(capsys.readouterr().out)

        assert payload["coverage_pct"] is None
        assert {f["citekey"] for f in payload["findings"]} == {"a2024"}

    def test_finding_ids_are_stable_across_runs_and_distinct_from_each_other(
        self, ledger_con, isolated_config, capsys
    ):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        add_citable(ledger_con, "b2024", title="Digital Twin Simulation")
        draft = _draft()
        argv = [str(draft), "--query", "digital twin", "--json"]

        coverage.main(argv)
        first_ids = [f["id"] for f in json.loads(capsys.readouterr().out)["findings"]]
        coverage.main(argv)
        second_ids = [f["id"] for f in json.loads(capsys.readouterr().out)["findings"]]

        assert first_ids == second_ids
        assert len(set(first_ids)) == len(first_ids)

    def test_write_files_the_json_sibling_regardless_of_the_json_flag(
        self, ledger_con, isolated_config, capsys
    ):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft(name="dt/survey.md")

        rc = coverage.main(
            [
                str(draft),
                "--query",
                "digital twin composability",
                "--write",
                "--formats",
                "md",
            ]
        )

        assert rc == 0
        assert (config.REVIEW_DIR / "dt" / "survey.coverage.json").is_file()

    def test_two_runs_over_unchanged_input_write_byte_identical_json(
        self, ledger_con, isolated_config, capsys
    ):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft()
        argv = [str(draft), "--query", "digital twin", "--write", "--formats", "md"]

        coverage.main(argv)
        first = (config.REVIEW_DIR / "draft.coverage.json").read_bytes()
        coverage.main(argv)
        second = (config.REVIEW_DIR / "draft.coverage.json").read_bytes()

        assert first == second

    def test_json_flag_moves_the_written_summary_to_stderr(
        self, ledger_con, isolated_config, capsys
    ):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft()

        coverage.main(
            [
                str(draft),
                "--query",
                "digital twin composability",
                "--write",
                "--formats",
                "md",
                "--json",
            ]
        )
        out, err = capsys.readouterr()

        json.loads(out)
        assert "coverage.md" in err
        assert "coverage.json" in err


class TestInputIsConfinedToContent:
    def test_a_draft_outside_the_content_dir_is_refused(
        self, ledger_con, isolated_config, tmp_path, capsys
    ):
        outside = tmp_path / "outside.md"
        outside.write_text("[@a2024]\n")

        rc = coverage.main([str(outside), "--query", "x"])

        assert rc == 1
        assert "outside the content directory" in capsys.readouterr().err

    def test_a_missing_draft_is_refused(self, ledger_con, isolated_config, capsys):
        missing = config.DRAFTS_DIR / "nope.md"

        rc = coverage.main([str(missing), "--query", "x"])

        assert rc == 1
        assert "No such draft" in capsys.readouterr().err


class TestRenderText:
    def _payload(self, ledger_con):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        add_citable(ledger_con, "b2024", title="Digital Twin Simulation")
        draft = _draft("Cites one [@a2024] and one unsurfaced [@never_retrieved_2024].\n")
        return citation_coverage.build_coverage(draft, ["digital twin"], formats=["md"], write=True)

    def test_it_renders_from_its_payload(self, ledger_con, isolated_config, tmp_path, monkeypatch):
        payload = self._payload(ledger_con)
        assert_renders_from_its_payload(coverage.render_text, payload, tmp_path, monkeypatch)

    def test_it_is_what_a_filed_run_prints(self, ledger_con, isolated_config, capsys):
        payload = self._payload(ledger_con)
        argv = [payload["draft"], "--query", "digital twin", "--write", "--formats", "md"]
        assert coverage.main(argv) == 0
        assert capsys.readouterr().out == coverage.render_text(payload)


class TestTextAndJsonAreOneDict:
    def test_the_text_renders_from_the_printed_document(self, ledger_con, isolated_config, capsys):
        add_citable(ledger_con, "a2024", title="Digital Twin Composability")
        draft = _draft()
        argv = [str(draft), "--query", "digital twin", "--write", "--formats", "md"]
        document = assert_same_dict("review coverage", argv, capsys)
        assert document["verb"] == "review coverage"
