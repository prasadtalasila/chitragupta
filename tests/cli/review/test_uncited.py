import json

from chitragupta.cli import review as review_main
from chitragupta.cli.review import uncited
from chitragupta.core import config
from chitragupta.core import review
from chitragupta.core.review import uncited_prose
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.core.review.test_review_units import a_draft, draft_at
from tests.core.review.test_uncited_cards import placed
from tests.kits.review import filed_then


class TestRegistration:
    def test_the_aid_is_in_both_tables(self):
        assert "uncited" in review.AIDS
        assert "uncited" in review_main.AIDS


class TestTheCommandLine:
    def test_it_exits_zero_with_findings(self, isolated_config):
        draft = a_draft("A bare claim.\n")
        assert uncited.main([str(draft)]) == 0

    def test_it_exits_zero_without_findings(self, isolated_config):
        draft = a_draft("A cited claim [@A].\n")
        assert uncited.main([str(draft)]) == 0

    def test_a_missing_draft_exits_one(self, isolated_config):
        assert uncited.main([str(config.DRAFTS_DIR / "nope.md")]) == 1

    def test_a_draft_outside_the_content_directory_exits_one(self, isolated_config, tmp_path):
        outside = tmp_path / "elsewhere.md"
        outside.write_text("A bare claim.\n", encoding="utf-8")
        assert uncited.main([str(outside)]) == 1

    def test_the_default_prints_text(self, isolated_config, capsys):
        draft = a_draft("A bare claim.\n")
        uncited.main([str(draft)])
        assert "A bare claim." in capsys.readouterr().out

    def test_the_text_form_says_why_an_original_prose_genre_raised_nothing(
        self, isolated_config, capsys
    ):
        draft = a_draft("A bare claim.\n", genre="tutorial")
        uncited.main([str(draft)])
        out = capsys.readouterr().out
        assert "original by design" in out
        assert "A bare claim." not in out

    def test_the_text_form_names_an_unrecorded_genre_as_such(self, isolated_config, capsys):
        draft = draft_at()
        draft.write_text("A bare claim.\n", encoding="utf-8")
        uncited.main([str(draft)])
        assert "not recorded" in capsys.readouterr().out

    def test_json_prints_the_payload(self, isolated_config, capsys):
        draft = a_draft("A bare claim.\n")
        uncited.main([str(draft), "--json"])
        payload = json.loads(capsys.readouterr().out)
        assert payload["aid"] == "uncited"
        assert [f["sentence"] for f in payload["findings"]] == ["A bare claim."]

    def test_the_payload_carries_the_envelope_and_no_timestamp(self, isolated_config, capsys):
        draft = a_draft("A bare claim.\n")
        uncited.main([str(draft), "--json"])
        out = capsys.readouterr().out
        assert "never a verdict" in json.loads(out)["notice"]
        assert "2026" not in out

    def test_the_recorded_command_carries_every_flag(self, isolated_config, capsys):
        draft = a_draft("A bare claim.\n")
        uncited.main([str(draft), "--genre", "tutorial", "--json"])
        command = json.loads(capsys.readouterr().out)["command"]
        assert "--genre tutorial" in command
        assert "--json" in command

    def test_write_files_the_report_and_its_payload(self, isolated_config, capsys):
        draft = a_draft("A bare claim.\n")
        uncited.main([str(draft), "--write", "--formats", "md"])
        capsys.readouterr()
        assert review.report_path(draft, "uncited").is_file()
        assert (
            json.loads(review.report_path(draft, "uncited", "json").read_text(encoding="utf-8"))[
                "aid"
            ]
            == "uncited"
        )

    def test_write_under_json_keeps_the_summary_off_stdout(self, isolated_config, capsys):
        draft = a_draft("A bare claim.\n")
        uncited.main([str(draft), "--json", "--write", "--formats", "md"])
        captured = capsys.readouterr()
        json.loads(captured.out)  # stdout is the payload and nothing else
        assert "uncited.md" in captured.err

    def test_write_under_json_prints_the_filed_document_then_what_was_written(
        self, isolated_config, capsys
    ):
        draft = a_draft("A bare claim.\n")
        uncited.main([str(draft), "--json", "--write", "--formats", "md"])
        filed = review.report_path(draft, "uncited", "json")
        written = {"md": str(review.report_path(draft, "uncited")), "json": str(filed)}
        assert capsys.readouterr().out == filed_then(
            filed.read_text(encoding="utf-8"), written=written
        )

    def test_the_entry_point_dispatches_to_it(self, isolated_config, capsys):
        draft = a_draft("A bare claim.\n")
        assert review_main.main(["uncited", str(draft)]) == 0
        assert "A bare claim." in capsys.readouterr().out


class TestRenderText:
    def test_it_renders_from_its_payload(self, isolated_config, tmp_path, monkeypatch):
        draft = a_draft("A framed claim.\nIts evidence [@A].\n\nA bare claim.\n")
        payload = uncited_prose.build_uncited(draft, formats=["md"], write=True)
        assert_renders_from_its_payload(uncited.render_text, payload, tmp_path, monkeypatch)

    def test_an_ordinary_genre_renders_from_its_payload(
        self, isolated_config, tmp_path, monkeypatch
    ):
        draft = a_draft("A bare claim.\n", genre="tutorial")
        payload = uncited_prose.build_uncited(draft)
        assert_renders_from_its_payload(uncited.render_text, payload, tmp_path, monkeypatch)

    def test_it_is_what_a_filed_run_prints(self, isolated_config, capsys):
        draft = a_draft("A framed claim.\nIts evidence [@A].\n\nA bare claim.\n")
        payload = uncited_prose.build_uncited(draft, formats=["md"], write=True)
        assert uncited.main([str(draft), "--write", "--formats", "md"]) == 0
        assert capsys.readouterr().out == uncited.render_text(payload)


class TestTextAndJsonAreOneDict:
    def test_the_text_renders_from_the_printed_document(self, isolated_config, capsys):
        draft = a_draft("A bare claim.\n")
        argv = [str(draft), "--write", "--formats", "md"]
        document = assert_same_dict("review uncited", argv, capsys)
        assert document["verb"] == "review uncited"


class TestLine:
    def test_it_prints_the_cards_of_the_block_holding_the_line(self, isolated_config, capsys):
        draft = placed("survey.md")
        assert uncited.main([str(draft), "--line", "17"]) == 0
        out = capsys.readouterr().out
        assert "line 16 [bare] § 1. Introduction" in out
        assert "  find a source: python -m chitragupta.draft retrieve search" in out
        assert "  accept: python -m chitragupta.review agenda" in out
        assert not review.report_path(draft, "uncited", "json").exists()

    def test_a_line_with_no_uncited_sentence_says_so(self, isolated_config, capsys):
        draft = placed("survey.md")
        assert uncited.main([str(draft), "--line", "15"]) == 0
        assert capsys.readouterr().out.endswith("no uncited sentence in that block\n")

    def test_write_prints_the_card_and_files_none(self, isolated_config, capsys):
        draft = placed("survey.md")
        assert uncited.main([str(draft), "--line", "17", "--write", "--formats", "md"]) == 0
        assert "line 16 [bare] § 1. Introduction" in capsys.readouterr().out
        filed = json.loads(review.report_path(draft, "uncited", "json").read_text("utf-8"))
        assert "cards" not in filed
        assert "--line" not in filed["command"]

    def test_json_carries_the_cards(self, isolated_config, capsys):
        draft = placed("survey.md")
        assert uncited.main([str(draft), "--line", "17", "--json"]) == 0
        document = json.loads(capsys.readouterr().out)
        assert [card["line"] for card in document["cards"]] == [16]

    def test_the_text_renders_from_the_printed_document(self, isolated_config, capsys):
        draft = placed("survey.md")
        assert_same_dict("review uncited", [str(draft), "--line", "17"], capsys)

    def test_an_empty_block_renders_from_the_printed_document(self, isolated_config, capsys):
        draft = placed("survey.md")
        document = assert_same_dict("review uncited", [str(draft), "--line", "15"], capsys)
        assert document["cards"] == []
