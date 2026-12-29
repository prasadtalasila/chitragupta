import argparse
import json

import pytest

from chitragupta.cli import review as review_main
from chitragupta.cli.review import support as support_cli
from chitragupta.core import config
from chitragupta.core import review
from chitragupta.core.corpus import ledger
from chitragupta.core.review import _claim_support_render as render
from chitragupta.core.review import claim_support, entailment
from tests.cli._refusal import refusal_in
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.conftest import add_item, plant_sidecar
from tests.core.review.test_review_claim_support import FakeEntailer, _draft
from tests.kits.review import filed_then


@pytest.fixture(autouse=True)
def _a_synced_ledger(isolated_config):
    ledger.connect().close()


class TestFormatReport:
    def test_plain_text_has_no_markdown_headings(self, isolated_config):
        draft = _draft(config, "No citations here.\n")
        report = claim_support.build_report(draft, FakeEntailer({}))
        text = support_cli.render_report(render.support_payload(report, "cmd"))
        assert "##" not in text

    def test_lists_a_scored_finding_with_its_percentage(self, isolated_config):
        add_item("good_2024")
        plant_sidecar("good_2024", [{"text": "Twins close the loop.", "page": 1}])
        draft = _draft(config, "Digital twins close the loop [@good_2024].\n")
        fake = FakeEntailer({("Twins close the loop.", "Digital twins close the loop."): 0.9})
        report = claim_support.build_report(draft, fake)
        text = support_cli.render_report(render.support_payload(report, "cmd"))
        assert "90%" in text
        assert "good_2024" in text

    def test_an_unscoreable_finding_does_not_read_as_a_zero_score(self, isolated_config):
        draft = _draft(config, "A claim citing nothing on record [@missing_2024].\n")
        report = claim_support.build_report(draft, FakeEntailer({}))
        text = support_cli.render_report(render.support_payload(report, "cmd"))
        assert "missing_2024" in text
        assert "0%" not in text
        assert text.count("not found in the corpus") == 1


class TestRegistration:
    def test_the_aid_is_in_both_tables(self):
        assert "support" in review.AIDS
        assert "support" in review_main.AIDS


class TestCli:
    def test_run_prints_plain_text_by_default(self, isolated_config, capsys, monkeypatch):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (FakeEntailer({}), None))
        draft = _draft(config, "No citations here.\n")
        args = support_cli.build_parser().parse_args([str(draft)])
        assert support_cli.run(args) == 0
        assert "Claim support" in capsys.readouterr().out

    def test_run_prints_json_and_writes(self, isolated_config, capsys, monkeypatch):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (FakeEntailer({}), None))
        draft = _draft(config, "No citations here.\n")
        args = support_cli.build_parser().parse_args([str(draft), "--json", "--write"])
        assert support_cli.run(args) == 0
        out = capsys.readouterr().out
        payload = json.loads(out)
        assert payload["aid"] == "support"
        filed = review.report_path(draft, "support", "json")
        written = payload["written"]
        assert written["md"] == str(review.report_path(draft, "support"))
        assert written["json"] == str(filed)
        assert out == filed_then(filed.read_text(encoding="utf-8"), written=written)

    def test_run_json_only_prints_but_does_not_write(self, isolated_config, capsys, monkeypatch):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (FakeEntailer({}), None))
        draft = _draft(config, "No citations here.\n")
        args = support_cli.build_parser().parse_args([str(draft), "--json"])
        assert support_cli.run(args) == 0
        payload = json.loads(capsys.readouterr().out)
        assert payload["aid"] == "support"
        assert not (config.REVIEW_DIR / "topic" / "draft.support.json").exists()

    def test_run_exits_0_and_says_why_when_unavailable(self, isolated_config, capsys, monkeypatch):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (None, "not installed"))
        draft = _draft(config, "No citations here.\n")
        args = support_cli.build_parser().parse_args([str(draft)])
        assert support_cli.run(args) == 0
        assert "not installed" in capsys.readouterr().err

    def test_run_obeys_the_configured_premise_cap(self, isolated_config, capsys, monkeypatch):
        add_item("clipath_2024")
        plant_sidecar(
            "clipath_2024",
            [{"text": f"Passage {i} on loops.", "page": 1} for i in range(5)],
        )
        fake = FakeEntailer({})
        monkeypatch.setattr(entailment, "open_entailer", lambda: (fake, None))
        monkeypatch.setattr(config, "SUPPORT_PREMISE_TOPK", 2)
        draft = _draft(config, "Digital twins close the loop [@clipath_2024].\n")
        args = support_cli.build_parser().parse_args([str(draft)])

        assert support_cli.run(args) == 0
        assert len(fake.calls[0]) == 2

    def test_run_returns_1_for_a_missing_draft(self, isolated_config, capsys):
        args = support_cli.build_parser().parse_args(["content/drafts/nope.md"])
        assert support_cli.run(args) == 1

    def test_command_records_json_and_write_flags(self, isolated_config, capsys, monkeypatch):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (FakeEntailer({}), None))
        draft = _draft(config, "No citations here.\n")
        args = support_cli.build_parser().parse_args([str(draft), "--json", "--write"])
        support_cli.run(args)
        payload = json.loads(capsys.readouterr().out)
        assert "--json" in payload["command"]
        assert "--write" in payload["command"]

    def test_scored_count_matches_the_rendered_report_when_a_bad_citekey_repeats(
        self, isolated_config
    ):
        draft = _draft(
            config,
            "A claim citing nothing on record [@missing_2024].\n\n"
            "A second claim citing the same nothing [@missing_2024].\n",
        )
        report = claim_support.build_report(draft, FakeEntailer({}))
        payload = render.support_payload(report, "cmd")

        assert payload["scored"] == 0
        assert len(payload["unscoreable"]) == 1
        assert len(payload["findings"]) == 2
        assert f"{payload['scored']} citations scored" in support_cli.render_report(payload)

    def test_main_parses_argv_and_runs(self, isolated_config, capsys, monkeypatch):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (FakeEntailer({}), None))
        draft = _draft(config, "No citations here.\n")
        assert support_cli.main([str(draft)]) == 0
        assert "Claim support" in capsys.readouterr().out

    def test_write_alone_still_records_json_and_writes(self, isolated_config, capsys, monkeypatch):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (FakeEntailer({}), None))
        draft = _draft(config, "No citations here.\n")
        args = support_cli.build_parser().parse_args([str(draft), "--write"])
        assert support_cli.run(args) == 0
        assert (config.REVIEW_DIR / "topic" / "draft.support.json").exists()
        payload = json.loads((config.REVIEW_DIR / "topic" / "draft.support.json").read_text())
        assert payload["command"].endswith(" --write --json")

    def test_build_parser_accepts_a_parser_passed_in(self):
        parser = argparse.ArgumentParser()
        returned = support_cli.build_parser(parser)
        assert returned is parser


class TestTheText:
    def test_the_not_run_line_is_the_whole_text_output(self, isolated_config, capsys, monkeypatch):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (None, "not installed"))
        draft = _draft(config, "No citations here.\n")
        assert review_main.main(["support", str(draft)]) == 0
        assert capsys.readouterr() == ("", "support: not run -- not installed\n")

    def test_under_json_it_is_a_refusal_document_that_still_exits_zero(
        self, isolated_config, capsys, monkeypatch
    ):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (None, "not installed"))
        draft = _draft(config, "No citations here.\n")
        assert review_main.main(["support", str(draft), "--json"]) == 0
        captured = capsys.readouterr()
        document = refusal_in(captured.out, "review support", "tool_missing", 0)
        assert document["refusal"]["message"] == "not installed"
        assert captured.err == "support: not run -- not installed\n"

    def test_it_prints_one_line_per_citation(self, isolated_config, capsys, monkeypatch):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (FakeEntailer({}), None))
        draft = _draft(config, "A claim citing nothing on record [@missing_2024].\n")
        assert support_cli.main([str(draft)]) == 0
        lines = capsys.readouterr().out.splitlines()
        assert lines[1] == "0 citations scored, 1 not scored"
        assert lines[2].startswith("  n/a  line 1 [@missing_2024]: ")


class TestRenderText:
    def test_it_renders_from_its_payload(self, isolated_config, tmp_path, monkeypatch):
        add_item("good_2024")
        plant_sidecar("good_2024", [{"text": "Twins close the loop.", "page": 1}])
        draft = _draft(
            config,
            "Digital twins close the loop [@good_2024].\n\nNothing on record [@missing_2024].\n",
        )
        fake = FakeEntailer({("Twins close the loop.", "Digital twins close the loop."): 0.9})
        monkeypatch.setattr(entailment, "open_entailer", lambda: (fake, None))
        payload = claim_support.build_support(draft, formats=["md"], write=True)
        assert_renders_from_its_payload(support_cli.render_text, payload, tmp_path, monkeypatch)

    def test_it_is_what_a_filed_run_prints(self, isolated_config, capsys, monkeypatch):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (FakeEntailer({}), None))
        draft = _draft(config, "A claim citing nothing on record [@missing_2024].\n")
        payload = claim_support.build_support(draft, formats=["md"], write=True)
        assert support_cli.main([str(draft), "--write", "--formats", "md"]) == 0
        assert capsys.readouterr().out == support_cli.render_text(payload)


class TestTextAndJsonAreOneDict:
    def test_the_text_renders_from_the_printed_document(self, isolated_config, capsys, monkeypatch):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (FakeEntailer({}), None))
        draft = _draft(config, "No citations here.\n")
        argv = [str(draft), "--write", "--formats", "md"]
        document = assert_same_dict("review support", argv, capsys)
        assert document["verb"] == "review support"
