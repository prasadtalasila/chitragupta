import json
import shlex
import sqlite3

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus.ledger_view import build_ledger
from chitragupta.cli.corpus import ledger as ledger_cli
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._refusal import refusal_in
from tests.core.corpus.test_braced_author_readers import plant_braced
from tests.cli._same_dict import assert_same_dict
from tests.conftest import make_reference, parsed_text, run_python
from tests.ledger_faults import damage_past_the_header


def _run(args=(), cwd=None):
    return run_python("-m", "chitragupta.corpus", "ledger", *args, cwd=cwd)


class TestSummary:
    def test_it_summarises_rather_than_dumping_every_row(self, ledger_corpus, capsys):
        assert ledger_cli.main([]) == 0
        out = capsys.readouterr().out
        assert "2  parsed" in out
        assert "1  no PDF attachment" in out
        assert "citekey" not in out.lower() or "key_0" not in out

    def test_a_deterministic_failure_is_called_out_with_what_to_do(self, ledger_corpus, capsys):
        ledger_cli.main([])
        out = capsys.readouterr().out
        assert "need attention" in out
        assert "--reparse" in out

    def test_a_clean_corpus_says_so(self, isolated_config, ledger_con, tmp_path, capsys):
        pdf = tmp_path / "a.pdf"
        pdf.write_bytes(b"%PDF")
        ref = make_reference(pdf_path=str(pdf))
        ledger.upsert_reference(ledger_con, ref)
        ledger.mark_parsed(ledger_con, ref.citekey, parsed_text(ref.citekey, "text"))
        ledger_cli.main([])
        assert "nothing needs attention" in capsys.readouterr().out.lower()

    def test_an_empty_ledger_says_to_run_sync(self, isolated_config, capsys):
        assert ledger_cli.main([]) == 0
        assert "chitragupta.corpus sync" in capsys.readouterr().out


class TestFilters:
    def test_status_filter_lists_matching_items(self, ledger_corpus, capsys):
        assert ledger_cli.main(["--status", "parse_failed"]) == 0
        out = capsys.readouterr().out
        assert "broken_1" in out
        assert "key_0" not in out

    def test_citekey_shows_one_item_in_full(self, ledger_corpus, capsys):
        assert ledger_cli.main(["--citekey", "broken_1"]) == 0
        out = capsys.readouterr().out
        assert "broken_1" in out
        assert "cannot read" in out

    def test_an_unknown_citekey_is_reported_not_silent(self, ledger_corpus, capsys):
        assert ledger_cli.main(["--citekey", "nope_2024"]) == 1
        assert "not in the ledger" in capsys.readouterr().out

    def test_list_shows_every_item(self, ledger_corpus, capsys):
        assert ledger_cli.main(["--list"]) == 0
        out = capsys.readouterr().out
        assert all(f"key_{i}" in out for i in range(4))


class TestStdlibOnly:
    def test_it_runs_under_the_bare_system_interpreter(self):
        result = _run(["--help"])
        assert result.returncode == 0, result.stderr
        assert "--status" in result.stdout


class TestEdges:
    def test_a_status_with_no_matches_says_so(self, ledger_corpus, capsys):
        assert ledger_cli.main(["--status", "discovered_typo"]) == 0
        assert "No items with status" in capsys.readouterr().out

    def test_an_existing_but_empty_ledger_says_to_run_sync(
        self, isolated_config, ledger_con, capsys
    ):
        assert ledger_cli.main([]) == 0
        out = capsys.readouterr().out
        assert "empty" in out.lower()
        assert "chitragupta.corpus sync" in out

    def test_transient_failures_are_reported_as_self_healing(
        self, isolated_config, ledger_con, tmp_path, capsys
    ):
        pdf = tmp_path / "a.pdf"
        pdf.write_bytes(b"%PDF")
        ref = make_reference(pdf_path=str(pdf))
        ledger.upsert_reference(ledger_con, ref)
        ledger.mark_parse_failed(ledger_con, ref.citekey, "worker died", transient=True)

        ledger_cli.main([])
        out = capsys.readouterr().out
        assert "retried on the next sync" in out
        assert "need attention" not in out


class TestRenderText:
    def test_the_summary_prints_only_the_statuses_it_holds(self, ledger_corpus):
        text = ledger_cli.render_text(build_ledger())
        assert text == (
            f"Ledger: {config.LEDGER_PATH}   (5 item(s) from {config.BIB_FILE_PATH.name})\n\n"
            "     2  parsed\n"
            "     1  no PDF attachment\n"
            "     1  found, not yet parsed\n"
            "     1  failed\n"
            "\n  1 item(s) need attention -- not retried automatically.\n"
            "  Fix or remove the PDF, or re-run `python -m chitragupta.corpus sync --reparse`.\n"
            "  See which: python -m chitragupta.corpus ledger --status parse_failed\n"
        )

    def test_an_item_prints_only_its_filled_fields(self, ledger_corpus):
        text = ledger_cli.render_text(build_ledger(citekey="broken_1"))
        assert text.startswith("  broken_1\n      status        parse_failed\n")
        assert "      parse_error   cannot read\n" in text
        assert "doi" not in text

    def test_a_list_ends_with_its_count(self, ledger_corpus):
        text = ledger_cli.render_text(build_ledger(status="parse_failed"))
        assert text.startswith("  broken_1\n")
        assert text.endswith("\n\n  1 item(s).\n")

    def test_an_empty_collection_names_the_collection_not_the_status(self):
        payload = {"view": "items", "status": "parsed", "collection": "shelf", "rows": []}
        assert ledger_cli.render_text(payload) == "No items in collection 'shelf'.\n"

    def test_collections_print_their_lines(self):
        payload = {"view": "collections", "lines": ["  a  A  1", "", "  1 collection(s)."]}
        assert ledger_cli.render_text(payload) == "  a  A  1\n\n  1 collection(s).\n"

    def test_a_list_prints_exactly_its_fields_and_no_title(self, ledger_corpus, capsys):
        ledger_con = ledger.connect()
        try:
            ledger_con.execute(
                "UPDATE items SET pdf_path = NULL, parsed_path = NULL, last_synced = '2026-01-01'"
            )
            ledger_con.commit()
        finally:
            ledger_con.close()
        assert ledger_cli.main(["--status", "parsed"]) == 0
        assert capsys.readouterr().out == (
            "  key_0\n"
            "      status        parsed\n"
            "      item_type     article\n"
            "      year          2024\n"
            "      last_synced   2026-01-01\n"
            "  key_1\n"
            "      status        parsed\n"
            "      item_type     article\n"
            "      year          2024\n"
            "      last_synced   2026-01-01\n"
            "\n  2 item(s).\n"
        )

    def test_collections_print_exactly_their_lines(self, collection_corpus, capsys):
        assert ledger_cli.main(["--collections"]) == 0
        assert capsys.readouterr().out == (
            "  digital-twins            digital-twins              1 (1 parsed)\n"
            "  digital-twins.modelling  digital-twins / modelling  1 (1 parsed)\n"
            "  reading-list             reading-list               1 (1 parsed)\n"
            "\n  3 collection(s).\n"
        )

    def test_no_ledger_prints_its_message(self):
        payload = {"view": "no_ledger", "message": "No ledger.\nRun sync."}
        assert ledger_cli.render_text(payload) == "No ledger.\nRun sync.\n"

    @pytest.mark.parametrize(
        "flags",
        [
            {},
            {"citekey": "broken_1"},
            {"citekey": "nope_2024"},
            {"list_all": True},
            {"status": "discovered_typo"},
            {"collections": True},
        ],
        ids=["summary", "item", "unknown-item", "list", "empty-list", "collections"],
    )
    def test_each_view_renders_from_its_payload_alone(
        self, ledger_corpus, flags, tmp_path, monkeypatch
    ):
        payload = build_ledger(**flags)
        assert_renders_from_its_payload(ledger_cli.render_text, payload, tmp_path, monkeypatch)

    def test_the_absent_view_renders_from_its_payload_alone(
        self, isolated_config, tmp_path, monkeypatch
    ):
        payload = build_ledger()
        assert_renders_from_its_payload(ledger_cli.render_text, payload, tmp_path, monkeypatch)

    def test_the_empty_view_renders_from_its_payload_alone(
        self, isolated_config, ledger_con, tmp_path, monkeypatch
    ):
        payload = build_ledger()
        assert_renders_from_its_payload(ledger_cli.render_text, payload, tmp_path, monkeypatch)


class TestRefusals:
    def test_an_unknown_collection_exits_2_on_stderr(self, ledger_corpus, capsys):
        assert ledger_cli.main(["--collection", "nonexistent"]) == 2
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err.startswith("no collection 'nonexistent'")


class TestJson:
    @pytest.mark.parametrize(
        "argv",
        [
            [],
            ["--citekey", "broken_1"],
            ["--citekey", "nope_2024"],
            ["--list"],
            ["--status", "parsed"],
            ["--status", "discovered_typo"],
            ["--collections"],
        ],
        ids=["summary", "item", "unknown-item", "list", "status", "empty-list", "collections"],
    )
    def test_each_view_prints_the_document_its_text_renders_from(self, ledger_corpus, capsys, argv):
        document = assert_same_dict("corpus ledger", argv, capsys)
        assert document["verb"] == "corpus ledger"
        assert document["command"] == shlex.join(
            ["python", "-m", "chitragupta.corpus", "ledger", *argv, "--json"]
        )
        assert document["notes"] == []

    def test_a_listed_row_says_whether_a_draft_may_cite_it_in_json_and_not_in_text(
        self, ledger_corpus, capsys
    ):
        assert ledger_cli.main(["--list", "--json"]) == 0
        rows = json.loads(capsys.readouterr().out)["rows"]
        assert {row["citekey"]: row["citable"] for row in rows} == {
            "broken_1": False,
            "key_0": True,
            "key_1": True,
            "key_2": False,
            "key_3": False,
        }
        assert ledger_cli.main(["--list"]) == 0
        assert "citable" not in capsys.readouterr().out

    def test_the_command_keeps_the_parsers_order_not_the_order_typed(self, ledger_corpus, capsys):
        assert ledger_cli.main(["--status", "parsed", "--list", "--json"]) == 0
        document = json.loads(capsys.readouterr().out)
        assert document["command"] == (
            "python -m chitragupta.corpus ledger --list --status parsed --json"
        )

    def test_no_ledger_is_its_view_at_exit_0(self, isolated_config, capsys):
        document = assert_same_dict("corpus ledger", [], capsys)
        assert document["view"] == "no_ledger"
        assert ledger_cli.main(["--json"]) == 0

    def test_a_ledger_needing_a_sync_is_the_no_ledger_view_too(self, isolated_config, capsys):
        isolated_config.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
        raw = sqlite3.connect(isolated_config.LEDGER_PATH)
        raw.execute("CREATE TABLE items (citekey TEXT PRIMARY KEY)")
        raw.close()
        document = assert_same_dict("corpus ledger", [], capsys)
        assert document["view"] == "no_ledger"
        assert "predates this version's schema" in document["message"]

    def test_an_empty_ledger_prints_its_summary(self, isolated_config, ledger_con, capsys):
        document = assert_same_dict("corpus ledger", [], capsys)
        assert (document["view"], document["total"]) == ("summary", 0)

    def test_an_unknown_collection_is_a_usage_document_exit_2(self, ledger_corpus, capsys):
        assert ledger_cli.main(["--collection", "nonexistent"]) == 2
        text = capsys.readouterr()
        assert ledger_cli.main(["--collection", "nonexistent", "--json"]) == 2
        captured = capsys.readouterr()
        document = refusal_in(captured.out, "corpus ledger", "usage", 2)
        assert document["command"] == (
            "python -m chitragupta.corpus ledger --collection nonexistent --json"
        )
        assert captured.err == text.err == f"{document['refusal']['message']}\n"

    def test_an_unreadable_ledger_is_a_document_exit_3(self, isolated_config, capsys):
        ledger.connect().close()
        damage_past_the_header(isolated_config.LEDGER_PATH)
        assert ledger_cli.main(["--json"]) == ledger.EXIT_UNREADABLE
        captured = capsys.readouterr()
        document = refusal_in(captured.out, "corpus ledger", "unreadable_ledger", 3)
        assert captured.err == f"{document['refusal']['message']}\n"


OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"


@pytest.fixture
def authored(isolated_config, ledger_con):
    for citekey, title, author in (
        (OVERVIEW, "Digital Twins: Definitions", "Author, A. and Builder, B."),
        (SYNC, "State Synchronisation Strategies", "Chen, C. and Builder, B."),
    ):
        ref = make_reference(citekey=citekey, title=title, fields={"author": author})
        ledger.upsert_reference(ledger_con, ref)
    ledger_con.execute("UPDATE items SET pdf_path = NULL, last_synced = '2026-01-01'")
    ledger_con.commit()
    return ledger_con


class TestFind:
    def test_find_lists_rows_as_a_list_does(self, authored, capsys):
        assert ledger_cli.main(["--find", "sync", "--in", "citekey"]) == 0
        assert capsys.readouterr().out == (
            f"  {SYNC}\n"
            "      status        no_pdf\n"
            "      item_type     article\n"
            "      year          2024\n"
            "      last_synced   2026-01-01\n"
            "\n  1 item(s).\n"
        )

    def test_no_match_says_what_was_searched(self, authored, capsys):
        assert ledger_cli.main(["--find", "nothing like it"]) == 0
        assert capsys.readouterr().out == "No items match 'nothing like it'.\n"
        assert ledger_cli.main(["--author", "Nobody"]) == 0
        assert capsys.readouterr().out == "No items by 'Nobody'.\n"

    def test_the_groups_print_their_counts_and_rows(self, authored, capsys):
        assert ledger_cli.main(["--find", "b", "--grouped", "--limit", "1"]) == 0
        assert capsys.readouterr().out == (
            "Citekeys: 0\nAuthors: 1\n  B. Builder  2 paper(s)\nTitles: 0\n"
        )
        assert ledger_cli.main(["--find", "s", "--grouped", "--limit", "1"]) == 0
        assert capsys.readouterr().out == (
            "Citekeys: 2, the first 1\n"
            f"  {OVERVIEW}  Digital Twins: Definitions\n"
            "Authors: 0\n"
            "Titles: 2, the first 1\n"
            f"  {OVERVIEW}  Digital Twins: Definitions\n"
        )

    def test_a_row_with_no_title_prints_its_citekey_alone(self, authored, capsys):
        authored.execute("UPDATE items SET title = NULL")
        authored.commit()
        assert ledger_cli.main(["--find", "dt_s", "--in", "citekey", "--grouped"]) == 0
        assert f"  {SYNC}\n" in capsys.readouterr().out

    @pytest.mark.parametrize(
        "argv",
        [
            ["--find", "twins"],
            ["--find", "builder", "--in", "author", "--sort", "title", "--desc"],
            ["--author", "B. Builder"],
            ["--find", "s", "--grouped", "--limit", "1"],
        ],
        ids=["find", "field-and-sort", "author", "grouped"],
    )
    def test_each_search_prints_the_document_its_text_renders_from(self, authored, capsys, argv):
        document = assert_same_dict("corpus ledger", argv, capsys)
        assert document["command"] == shlex.join(
            ["python", "-m", "chitragupta.corpus", "ledger", *argv, "--json"]
        )

    def test_grouped_without_find_is_a_usage_refusal(self, authored, capsys):
        assert ledger_cli.main(["--grouped"]) == 2
        assert capsys.readouterr().err == "--grouped needs --find.\n"

    def test_a_bad_field_is_refused_by_the_parser(self, authored):
        with pytest.raises(SystemExit) as caught:
            ledger_cli.main(["--find", "x", "--in", "abstract"])
        assert caught.value.code == 2

    def test_the_found_view_renders_from_its_payload_alone(self, authored, tmp_path, monkeypatch):
        payload = build_ledger(find="s", grouped=True)
        assert_renders_from_its_payload(ledger_cli.render_text, payload, tmp_path, monkeypatch)


class TestBracedCorporateAuthors:
    @pytest.mark.parametrize(
        "options",
        [
            {"list_all": True},
            {"author": "World Health Organization"},
            {"find": "health", "grouped": True},
            {"citekey": "sample_dt_overview_2024"},
        ],
    )
    def test_the_text_prints_no_brace(self, isolated_config, ledger_con, options):
        plant_braced(ledger_con)
        text = ledger_cli.render_text(build_ledger(**options))
        assert "World Health Organization" in text or "sample_dt_overview_2024" in text
        assert "{" not in text and "}" not in text
