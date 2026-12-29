import json

from chitragupta.cli.review import provenance
from chitragupta.core import config
from chitragupta.core.review import citation_provenance as cp
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from chitragupta.core import review
from chitragupta.core.draft.paper_passages import passage_digest
from tests.conftest import add_item, plant_sidecar
from tests.document_schemas import mismatch
from tests.kits.review import filed_then


class TestWriteReportAndCli:
    def test_cli_reports_missing_draft(self, isolated_config, capsys):
        assert provenance.main([str(config.CONTENT_DIR / "nope.md")]) == 1
        assert "No such draft" in capsys.readouterr().err

    def test_cli_writes_and_lists_outputs(self, isolated_config, capsys):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n")

        assert provenance.main([str(path), "--formats", "md"]) == 0
        assert "d.provenance.md" in capsys.readouterr().out


class TestJsonPayload:
    def test_json_sibling_is_written_even_without_the_json_flag(self, isolated_config):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n")

        assert provenance.main([str(path), "--formats", "md"]) == 0
        assert (config.REVIEW_DIR / "d.provenance.json").is_file()

    def test_json_flag_prints_the_envelope(self, isolated_config, ledger_con, capsys):
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("No citations here.\n")

        assert provenance.main([str(path), "--json", "--formats", "md"]) == 0
        payload = json.loads(capsys.readouterr().out)

        assert payload["aid"] == "provenance"
        assert payload["draft"] == str(path)
        assert "notice" in payload
        assert payload["findings"] == []

    def test_json_findings_match_the_markdown_report_one_for_one(self, isolated_config, capsys):
        add_item("a_2024", parsed_text="alpha content")
        add_item("b_2024", parsed_text="beta content")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Alpha claim [@a_2024]. Beta claim [@b_2024].\n")
        report = cp.build_report(path)

        assert provenance.main([str(path), "--json", "--formats", "md"]) == 0
        payload = json.loads(capsys.readouterr().out)

        assert [f["citekey"] for f in payload["findings"]] == [f.citekey for f in report.findings]
        assert [f["line"] for f in payload["findings"]] == [f.line for f in report.findings]
        assert [f["claim"] for f in payload["findings"]] == [f.claim for f in report.findings]

    def test_finding_ids_are_stable_across_runs_and_distinct_from_each_other(
        self, isolated_config, capsys
    ):
        add_item("a_2024", parsed_text="alpha content")
        add_item("b_2024", parsed_text="beta content")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("Alpha claim [@a_2024]. Beta claim [@b_2024].\n")

        provenance.main([str(path), "--json", "--formats", "md"])
        first_ids = [f["id"] for f in json.loads(capsys.readouterr().out)["findings"]]
        provenance.main([str(path), "--json", "--formats", "md"])
        second_ids = [f["id"] for f in json.loads(capsys.readouterr().out)["findings"]]

        assert first_ids == second_ids
        assert len(set(first_ids)) == len(first_ids)

    def test_two_runs_over_unchanged_input_write_byte_identical_json(self, isolated_config):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n")

        provenance.main([str(path), "--formats", "md"])
        first = (config.REVIEW_DIR / "d.provenance.json").read_bytes()
        provenance.main([str(path), "--formats", "md"])
        second = (config.REVIEW_DIR / "d.provenance.json").read_bytes()

        assert first == second

    def test_json_flag_moves_the_written_summary_to_stderr(self, isolated_config, capsys):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n")

        provenance.main([str(path), "--json", "--formats", "md"])
        out, err = capsys.readouterr()

        json.loads(out)
        assert "provenance.md" in err
        assert "provenance.json" in err

    def test_json_is_the_filed_document_then_what_was_written(self, isolated_config, capsys):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n", encoding="utf-8")

        provenance.main([str(path), "--json", "--formats", "md"])
        filed = review.report_path(path, "provenance", "json")
        written = {"md": str(review.report_path(path, "provenance")), "json": str(filed)}

        assert capsys.readouterr().out == filed_then(
            filed.read_text(encoding="utf-8"), written=written
        )


class TestRenderText:
    def test_it_renders_from_its_payload(self, isolated_config, tmp_path, monkeypatch):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n", encoding="utf-8")
        payload = cp.build_provenance(path, formats=["md"])
        assert_renders_from_its_payload(provenance.render_text, payload, tmp_path, monkeypatch)

    def test_it_is_the_written_summary_alone(self, isolated_config, capsys):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n", encoding="utf-8")
        payload = cp.build_provenance(path, formats=["md"])
        assert provenance.main([str(path), "--formats", "md"]) == 0
        assert capsys.readouterr().out == provenance.render_text(payload)
        assert provenance.render_text(payload) == (
            f"  md   {payload['written']['md']}\n  json {payload['written']['json']}\n"
        )


class TestTextAndJsonAreOneDict:
    def test_the_text_renders_from_the_printed_document(self, isolated_config, capsys):
        add_item("a_2024", parsed_text="hysteresis band\fpage two")
        path = config.CONTENT_DIR / "d.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text("The hysteresis band matters [@a_2024].\n", encoding="utf-8")
        document = assert_same_dict("review provenance", [str(path), "--formats", "md"], capsys)
        assert document["verb"] == "review provenance"


OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
MATCHED = "Digital twins mirror a physical asset in real time."


class TestLine:
    def _draft(self):
        add_item(OVERVIEW)
        plant_sidecar(OVERVIEW, [{"text": "Weather.", "page": 1}, {"text": MATCHED, "page": 2}])
        add_item(SYNC)
        path = config.DRAFTS_DIR / "dt" / "survey.md"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            f"Digital twins mirror a physical asset [@{OVERVIEW}].\n\n"
            f"A twin keeps its state in step [@{SYNC}].\n",
            encoding="utf-8",
        )
        return path

    def test_line_prints_its_card(self, isolated_config, capsys):
        path = self._draft()
        assert provenance.main([str(path), "--formats", "md", "--line", "1"]) == 0
        out = capsys.readouterr().out
        digest = passage_digest(MATCHED)
        assert f"line 1: [@{OVERVIEW}]  supported" in out
        assert "p. 2 · passage [1] of 2" in out
        assert MATCHED in out
        assert "wording: supported" in out
        assert "entailment: support not run" in out
        assert f"python -m chitragupta.draft paper {OVERVIEW} --passage {digest[:8]}" in out
        assert "survey.provenance.md" in out

    def test_line_json_carries_the_cards_and_files_none(self, isolated_config, capsys):
        path = self._draft()
        assert provenance.main([str(path), "--formats", "md", "--line", "3", "--json"]) == 0
        document = json.loads(capsys.readouterr().out)
        [card] = document["cards"]
        assert (card["citekey"], card["line"]) == (SYNC, 3)
        assert "--line" not in document["command"]
        assert mismatch(document, "review provenance") is None
        filed = json.loads(review.report_path(path, "provenance", "json").read_text("utf-8"))
        assert "cards" not in filed

    def test_recheck_files_the_formats_already_filed(self, isolated_config, capsys):
        path = self._draft()
        assert provenance.main([str(path), "--formats", "md"]) == 0
        capsys.readouterr()
        assert provenance.main([str(path), "--recheck", "--json"]) == 0
        document = json.loads(capsys.readouterr().out)
        assert document["command"].endswith(" --recheck --json")
        assert set(document["written"]) == {"md", "json"}
        assert mismatch(document, "review provenance") is None

    def test_a_line_with_no_citation_says_so(self, isolated_config, capsys):
        path = self._draft()
        assert provenance.main([str(path), "--formats", "md", "--line", "2"]) == 0
        assert "no citation on line 2" in capsys.readouterr().out

    def test_without_line_there_are_no_cards(self, isolated_config, capsys):
        path = self._draft()
        assert provenance.main([str(path), "--formats", "md", "--json"]) == 0
        assert "cards" not in json.loads(capsys.readouterr().out)

    def test_any_line_of_a_hard_wrapped_sentence_finds_its_card(self, isolated_config, capsys):
        path = self._draft()
        path.write_text(
            f"Digital twins mirror\na physical asset\n[@{OVERVIEW}].\n\nPlain prose.\n",
            encoding="utf-8",
        )
        for line in ("1", "2", "3"):
            assert provenance.main([str(path), "--formats", "md", "--line", line]) == 0
            assert f"line 3: [@{OVERVIEW}]" in capsys.readouterr().out
        assert provenance.main([str(path), "--formats", "md", "--line", "5"]) == 0
        assert "no citation on line 5" in capsys.readouterr().out
