import json

from chitragupta.cli.review import provenance
from chitragupta.core import config
from chitragupta.core.review import citation_provenance as cp
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from chitragupta.core import review
from tests.conftest import add_item, filed_then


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
