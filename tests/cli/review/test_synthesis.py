import json

from chitragupta.cli import review as review_main
from chitragupta.cli.review import synthesis as synthesis_cli
from chitragupta.cli.review.synthesis import render_report
from chitragupta.core import config
from chitragupta.core import review
from chitragupta.core.review import _synthesis_render, synthesis
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.core.review.test_review_units import a_draft
from tests.kits.review import filed_then


class TestRegistration:
    def test_the_aid_is_in_both_tables(self):
        assert "synthesis" in review.AIDS
        assert "synthesis" in review_main.AIDS


class TestTheCommandLine:
    def test_it_prints_by_default_and_exits_zero(self, isolated_config, capsys):
        draft = a_draft("One [@A].\n")
        assert review_main.main(["synthesis", str(draft)]) == 0
        assert "Multi-source synthesis" in capsys.readouterr().out

    def test_it_exits_zero_when_every_unit_is_single_source(self, isolated_config):
        draft = a_draft("One [@A].\n\nTwo [@B].\n\nThree [@C].\n")
        assert review_main.main(["synthesis", str(draft)]) == 0

    def test_a_missing_draft_is_refused(self, isolated_config, capsys):
        missing = config.DRAFTS_DIR / "nope.md"
        assert review_main.main(["synthesis", str(missing)]) == 1
        assert "No such draft" in capsys.readouterr().err

    def test_a_draft_outside_content_is_refused(self, isolated_config, tmp_path, capsys):
        outside = tmp_path / "loose.md"
        outside.write_text("Text [@A].\n", encoding="utf-8")
        assert review_main.main(["synthesis", str(outside)]) == 1
        assert capsys.readouterr().err

    def test_the_unit_flag_overrides_the_dossier(self, isolated_config, capsys):
        draft = a_draft("One [@A].\n", genre="tutorial")
        assert review_main.main(["synthesis", str(draft), "--unit", "paragraph"]) == 0
        assert "--unit" in capsys.readouterr().out

    def test_json_prints_the_payload(self, isolated_config, capsys):
        draft = a_draft("One [@A].\n")
        assert review_main.main(["synthesis", str(draft), "--json"]) == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["aid"] == "synthesis"
        assert payload["unit"] == "paragraph"
        assert payload["findings"][0]["kind"] == "single_source"

    def test_the_json_carries_the_not_a_verdict_notice(self, isolated_config, capsys):
        draft = a_draft("One [@A].\n")
        review_main.main(["synthesis", str(draft), "--json"])
        assert "not a gate" in json.loads(capsys.readouterr().out)["notice"]

    def test_write_files_the_report_and_its_json_sibling(self, isolated_config, capsys):
        draft = a_draft("One [@A].\n")
        assert review_main.main(["synthesis", str(draft), "--write", "--formats", "md"]) == 0
        assert review.report_path(draft, "synthesis").is_file()
        assert review.report_path(draft, "synthesis", "json").is_file()
        assert "synthesis.md" in capsys.readouterr().out

    def test_write_under_json_puts_the_summary_on_stderr(self, isolated_config, capsys):
        draft = a_draft("One [@A].\n")
        review_main.main(["synthesis", str(draft), "--write", "--json", "--formats", "md"])
        captured = capsys.readouterr()
        json.loads(captured.out)
        assert "synthesis.md" in captured.err

    def test_write_under_json_prints_the_filed_document_then_what_was_written(
        self, isolated_config, capsys
    ):
        draft = a_draft("One [@A].\n")
        review_main.main(["synthesis", str(draft), "--write", "--json", "--formats", "md"])
        filed = review.report_path(draft, "synthesis", "json")
        written = {"md": str(review.report_path(draft, "synthesis")), "json": str(filed)}
        assert capsys.readouterr().out == filed_then(
            filed.read_text(encoding="utf-8"), written=written
        )

    def test_json_without_write_ends_with_nothing_written(self, isolated_config, capsys):
        draft = a_draft("One [@A].\n")
        review_main.main(["synthesis", str(draft), "--json"])
        payload = json.loads(capsys.readouterr().out)
        assert list(payload)[-2:] == ["written", "notes"]
        assert payload["written"] == {}

    def test_it_has_a_standalone_parser_too(self, isolated_config):
        args = synthesis_cli.build_parser().parse_args(["draft.md"])
        assert args.draft == "draft.md"


class TestTheTextReport:
    def test_an_uncited_draft_says_so(self, isolated_config):
        draft = a_draft("Original prose only.\n")
        report = synthesis.build_report(draft, *synthesis.resolve(draft, None))
        text = render_report(
            _synthesis_render.synthesis_payload(report, "cmd", synthesis.findings(report))
        )
        assert "cites nothing" in text

    def test_a_declared_finding_is_marked(self, isolated_config):
        draft = a_draft("One [@A].\n<!-- single-source: stated -->\n")
        report = synthesis.build_report(draft, *synthesis.resolve(draft, None))
        text = render_report(
            _synthesis_render.synthesis_payload(report, "cmd", synthesis.findings(report))
        )
        assert "[declared]" in text


class TestTheStandaloneEntryPoint:
    def test_main_parses_its_own_argv(self, isolated_config, capsys):
        draft = a_draft("One [@A].\n")
        assert synthesis_cli.main([str(draft)]) == 0
        assert "Multi-source synthesis" in capsys.readouterr().out

    def test_the_recorded_command_carries_the_unit_flag(self, isolated_config, capsys):
        draft = a_draft("One [@A].\n", genre="tutorial")
        review_main.main(["synthesis", str(draft), "--unit", "paragraph", "--json"])
        assert "--unit paragraph" in json.loads(capsys.readouterr().out)["command"]


class TestRenderText:
    def test_it_renders_from_its_payload(self, isolated_config, tmp_path, monkeypatch):
        draft = a_draft("One [@A].\n<!-- single-source: stated -->\n\nTwo [@B].\n")
        payload = synthesis.build_synthesis(draft, formats=["md"], write=True)
        assert_renders_from_its_payload(synthesis_cli.render_text, payload, tmp_path, monkeypatch)

    def test_it_is_what_a_filed_run_prints(self, isolated_config, capsys):
        draft = a_draft("One [@A].\n\nTwo [@A] and [@B].\n")
        payload = synthesis.build_synthesis(draft, formats=["md"], write=True)
        assert synthesis_cli.main([str(draft), "--write", "--formats", "md"]) == 0
        assert capsys.readouterr().out == synthesis_cli.render_text(payload)


class TestTextAndJsonAreOneDict:
    def test_the_text_renders_from_the_printed_document(self, isolated_config, capsys):
        draft = a_draft("One [@A]. Two [@A] [@B].\n")
        argv = [str(draft), "--write", "--formats", "md"]
        document = assert_same_dict("review synthesis", argv, capsys)
        assert document["verb"] == "review synthesis"
