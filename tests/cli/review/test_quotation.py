import argparse
import json

import pytest

from chitragupta.cli import review as review_main
from chitragupta.cli.review import quotation as quotation_cli
from chitragupta.core import config
from chitragupta.core import review
from chitragupta.core.corpus import ledger
from chitragupta.core.review import quotation
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.core.review.test_review_quotation import (
    KEY,
    SPAN,
    a_dossier,
    a_draft,
    a_page_level_source,
    a_source,
    block,
)
from tests.kits.review import filed_then


@pytest.fixture(autouse=True)
def _a_synced_ledger(isolated_config):
    ledger.connect().close()


class TestRegistration:
    def test_the_aid_is_in_both_tables(self):
        assert "quotation" in review.AIDS
        assert "quotation" in review_main.AIDS


class TestOutput:
    def test_write_files_the_report_and_its_json_sibling(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, SPAN))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        assert quotation_cli.main([str(draft), "--write", "--formats", "md"]) == 0
        assert review.report_path(draft, "quotation").is_file()
        assert review.report_path(draft, "quotation", "json").is_file()


class TestRefusals:
    def test_a_missing_draft_exits_1(self, isolated_config):
        assert quotation_cli.main([str(config.DRAFTS_DIR / "nope.md")]) == 1

    def test_a_draft_outside_content_exits_1(self, isolated_config, tmp_path):
        outside = tmp_path / "elsewhere.md"
        outside.write_text("x\n", encoding="utf-8")
        assert quotation_cli.main([str(outside)]) == 1

    def test_it_exits_0_even_when_every_quote_is_absent(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "a claim this paper never makes"))
        a_source(KEY, (3, "Wholly different subject matter."))
        assert quotation_cli.main([str(draft)]) == 0


class TestCommandSurface:
    def test_the_entry_point_hangs_this_aids_flags_off_its_own_subparser(self):
        sub = argparse.ArgumentParser().add_subparsers().add_parser("quotation")
        assert quotation_cli.build_parser(sub) is sub
        assert sub.parse_args(["d.md", "--json"]).json is True

    def test_json_without_write_prints_the_payload_and_writes_nothing(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, SPAN))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        assert quotation_cli.main([str(draft), "--json"]) == 0
        assert not review.report_path(draft, "quotation").exists()

    def test_it_has_a_standalone_parser_too(self):
        assert quotation_cli.build_parser().parse_args(["d.md"]).draft == "d.md"


class TestTheText:
    def test_it_opens_with_the_draft_and_ends_in_one_newline(self, isolated_config, capsys):
        draft = a_draft()
        a_dossier(draft, block(KEY, SPAN))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        assert review_main.main(["quotation", str(draft)]) == 0
        out = capsys.readouterr().out
        assert out.startswith(f"Quotation integrity: {draft}\n\n- Universe: `checked`\n")
        assert out.endswith("so no prose quotation was checked.\n")

    def test_json_prints_the_filed_document_then_what_was_written(self, isolated_config, capsys):
        draft = a_draft()
        a_dossier(draft, block(KEY, SPAN))
        a_page_level_source(KEY, f"It has {SPAN} in it.")
        args = ["quotation", str(draft), "--json", "--write", "--formats", "md"]
        assert review_main.main(args) == 0
        captured = capsys.readouterr()
        filed = review.report_path(draft, "quotation", "json")
        written = {"md": str(review.report_path(draft, "quotation")), "json": str(filed)}
        assert captured.out == filed_then(filed.read_text(encoding="utf-8"), written=written)
        assert "quotation.md" in captured.err


class TestRenderText:
    def test_it_renders_from_its_payload(self, isolated_config, tmp_path, monkeypatch):
        draft = a_draft(citekeys=f"[@{KEY}] [@other_paper_2020]")
        a_dossier(draft, block(KEY, SPAN) + "\n" + block("other_paper_2020", "never written"))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        a_source("other_paper_2020", (1, "Something else."))
        payload = quotation.build_quotation(draft, formats=["md"], write=True)
        assert_renders_from_its_payload(quotation_cli.render_text, payload, tmp_path, monkeypatch)

    def test_it_is_what_a_filed_run_prints(self, isolated_config, capsys):
        draft = a_draft()
        a_dossier(draft, block(KEY, "a claim this paper never makes"))
        a_source(KEY, (3, "Wholly different subject matter."))
        payload = quotation.build_quotation(draft, formats=["md"], write=True)
        assert quotation_cli.main([str(draft), "--write", "--formats", "md"]) == 0
        assert capsys.readouterr().out == quotation_cli.render_text(payload)

    def test_the_payload_round_trips_through_json(self, isolated_config):
        draft = a_draft()
        payload = quotation.build_quotation(draft)
        assert json.loads(json.dumps(payload)) == payload


class TestTextAndJsonAreOneDict:
    def test_the_text_renders_from_the_printed_document(self, isolated_config, capsys):
        draft = a_draft()
        a_dossier(draft, block(KEY, SPAN))
        a_page_level_source(KEY, f"It has {SPAN} in it.")
        argv = [str(draft), "--write", "--formats", "md"]
        document = assert_same_dict("review quotation", argv, capsys)
        assert document["verb"] == "review quotation"
