import io
import json
import shlex
import sys

import pytest

from chitragupta.cli.draft import retrieve
from chitragupta.core import events
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import retrieve as core_retrieve
from chitragupta.core.refusals import OutsideProject

from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._refusal import refusal_in
from tests.cli._same_dict import assert_same_dict
from tests.conftest import add_citable
from tests.core.draft.test_retrieval_passages import FILLER, paragraph, seeded

HIT = {
    "citekey": "a2024",
    "title": "Twin Patterns",
    "score": 3.14159,
    "text": "digital twin architecture patterns catalog",
    "page": None,
    "passage_index": None,
    "figures": None,
    "figures_next": [],
}

NONE_FOUND = {"status": "indexed", "cites": [], "unresolved": []}
FOUND = {"status": "indexed", "cites": ["Figure 3 of [@a2024], p.7"], "unresolved": ["Fig. 4"]}
NOT_INDEXED = {"status": "not_indexed", "cites": [], "unresolved": []}

SEARCHED = {
    "query": "digital twin",
    "unit": "document",
    "collection": None,
    "y_prev_truncated": False,
    "missing_parsed": 0,
    "without_sidecar": 0,
    "results": [HIT],
    "chars": len(HIT["text"]),
    "logged": None,
    "log_error": None,
}

SEARCHES = [
    SEARCHED,
    {**SEARCHED, "results": [], "chars": 0},
    {**SEARCHED, "y_prev_truncated": True, "missing_parsed": 2, "logged": "/p/retrieval.md"},
    {**SEARCHED, "log_error": "not under content/drafts"},
    {
        **SEARCHED,
        "unit": "passage",
        "without_sidecar": 3,
        "results": [
            {
                **HIT,
                "page": 7,
                "passage_index": 2,
                "figures": FOUND,
                "figures_next": ["Figure 9 of [@a2024], p.8"],
            },
            {**HIT, "passage_index": 0, "figures": NONE_FOUND},
        ],
    },
]

EVIDENCED = [
    {
        "query": "digital twin",
        "citekey": "a2024",
        "passages": ["one window", "another"],
        "passage_figures": [FOUND, NOT_INDEXED],
        "chars": 17,
        "logged": "/p/retrieval.md",
        "log_error": None,
    },
    {
        "query": "x",
        "citekey": "a2024",
        "passages": [],
        "passage_figures": [],
        "chars": 0,
        "logged": None,
        "log_error": None,
    },
]


def merged(monkeypatch):
    stream = io.StringIO()
    monkeypatch.setattr(sys, "stdout", stream)
    monkeypatch.setattr(sys, "stderr", stream)
    return stream


class TestRenderText:
    @pytest.mark.parametrize("payload", SEARCHES)
    def test_search_renders_from_its_payload(self, payload, tmp_path, monkeypatch):
        assert_renders_from_its_payload(retrieve.render_search, payload, tmp_path, monkeypatch)

    @pytest.mark.parametrize("payload", EVIDENCED)
    def test_evidence_renders_from_its_payload(self, payload, tmp_path, monkeypatch):
        assert_renders_from_its_payload(retrieve.render_evidence, payload, tmp_path, monkeypatch)

    def test_a_document_hit_is_three_lines_after_a_blank(self):
        assert retrieve.render_search(SEARCHED).startswith(
            "\na2024  (score 3.1)\n  Twin Patterns\n  digital twin architecture patterns catalog\n"
        )

    def test_a_passage_hit_names_its_page_or_its_position(self):
        text = retrieve.render_search(SEARCHES[4])
        assert "\na2024  (score 3.1, p.7)\n" in text
        assert "\na2024  (score 3.1, passage 0)\n" in text
        assert "3 parsed source(s) have no passage sidecar" in text

    def test_the_notes_main_puts_on_stderr_are_not_in_the_text(self):
        text = retrieve.render_search(SEARCHES[2])
        assert "ranked on their title alone" not in text
        assert text.startswith("  [note] --y-prev was cut to")
        assert text.endswith("characters returned.\n  Logged to /p/retrieval.md\n")
        assert "not under" not in retrieve.render_search(SEARCHES[3])

    def test_evidence_text_prints_a_figures_line_per_window(self):
        text = retrieve.render_evidence(EVIDENCED[0])
        assert "\n  one window\n  figures: Figure 3 of [@a2024], p.7; unresolved: Fig. 4\n" in text
        assert "\n  another\n  figures: not indexed (run enrich --stages docling)\n" in text

    def test_a_passage_hit_prints_its_figures_and_the_next_paragraphs(self):
        text = retrieve.render_search(SEARCHES[4])
        assert (
            "  figures: Figure 3 of [@a2024], p.7; "
            "Figure 9 of [@a2024], p.8 (next paragraph); unresolved: Fig. 4\n"
        ) in text
        assert "  figures: none referenced\n" in text

    def test_a_hit_without_figures_prints_no_figures_line(self):
        assert "figures:" not in retrieve.render_search(SEARCHED)

    def test_a_document_hit_prints_its_figures_line(self):
        hit = {**HIT, "figures": FOUND}
        text = retrieve.render_search({**SEARCHED, "results": [hit]})
        assert "  figures: Figure 3 of [@a2024], p.7; unresolved: Fig. 4\n" in text

    def test_evidence_with_nothing_found_says_so(self):
        assert retrieve.render_evidence(EVIDENCED[1]) == (
            "a2024: no passage matches that query (or the corpus layer has no parsed "
            "text for it).\n\n  0 result(s), 0 characters returned.\n"
        )


class TestMainPrintsThePayload:
    @pytest.mark.parametrize(
        "argv",
        [
            ["search", "digital twin"],
            ["search", "quantum chromodynamics"],
            ["search", "digital twin", "--y-prev", "digital twin " * 300],
            ["evidence", "architecture patterns", "--citekey", "a2024"],
        ],
    )
    def test_stdout_is_what_the_payload_renders(self, twin_patterns, drafts_survey, capsys, argv):
        argv = [*argv, "--log", str(drafts_survey)]
        assert retrieve.main(argv) == 0
        printed = capsys.readouterr().out
        args = retrieve.build_parser().parse_args(argv)
        payload = retrieve._build(args)
        assert printed == retrieve.RENDERS[args.command](payload)

    def test_passage_stdout_is_what_the_payload_renders(self, ledger_con, capsys):
        seeded(ledger_con, "a2024", [paragraph(f"greenhouse humidity {FILLER}", page=7)])
        argv = ["search", "greenhouse humidity", "--unit", "passage"]
        assert retrieve.main(argv) == 0
        payload = core_retrieve.build_retrieve_search("greenhouse humidity", unit="passage")
        assert capsys.readouterr().out == retrieve.render_search(payload)

    def test_the_missing_parsed_note_sits_between_the_cut_line_and_the_hits(
        self, twin_patterns, monkeypatch
    ):
        add_citable(twin_patterns, "b2024", title="Twin Gone")
        stream = merged(monkeypatch)
        assert retrieve.main(["search", "x digital twin", "--y-prev", "digital twin " * 300]) == 0
        lines = stream.getvalue().splitlines()
        assert lines[0].startswith("  [note] too short to search on")
        assert lines[1].startswith("  [note] --y-prev was cut")
        assert lines[2].startswith("  [note] 1 parsed source(s) have no parsed text")
        assert lines[3] == ""
        assert lines[4].startswith("a2024  (score ")

    def test_a_failed_log_follows_the_count_line(self, twin_patterns, tmp_path, monkeypatch):
        stream = merged(monkeypatch)
        assert retrieve.main(["search", "digital twin", "--log", str(tmp_path / "s.md")]) == 0
        tail = stream.getvalue().splitlines()[-2:]
        assert tail[0].endswith("characters returned.")
        assert tail[1].startswith("  [not logged] ")

    def test_a_note_reaches_stderr_without_an_outer_sink(self, twin_patterns, capsys):
        assert retrieve.main(["search", "x digital twin"]) == 0
        assert "too short to search on (dropped): x" in capsys.readouterr().err


class TestRefusals:
    def test_no_ledger_is_one_bare_line(self, isolated_config, capsys):
        assert retrieve.main(["search", "x"]) == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == f"{ledger.NoLedger()}\n"

    def test_y_prev_with_passages_is_an_error_line_exit_1(self, twin_patterns, capsys):
        argv = ["search", "digital", "--unit", "passage", "--y-prev", "prose"]
        assert retrieve.main(argv) == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == "[error] --y-prev is document-unit only; drop --unit passage.\n"

    def test_an_unknown_collection_is_bare_lines_exit_2(self, twin_patterns, capsys):
        assert retrieve.main(["search", "digital", "--collection", "nope"]) == 2
        assert capsys.readouterr().err.startswith("no collection 'nope'; run `chitragupta")

    def test_an_unknown_citekey_is_an_error_line_exit_1(self, twin_patterns, capsys):
        assert retrieve.main(["evidence", "digital", "--citekey", "b2024"]) == 1
        assert capsys.readouterr().err == "[error] 'b2024 is not in the ledger'\n"

    def test_a_refusal_the_command_does_not_raise_itself_still_escapes(self, monkeypatch):
        def refuse(*_args, **_kwargs):
            raise OutsideProject("elsewhere")

        monkeypatch.setattr(retrieve, "build_retrieve_search", refuse)
        with pytest.raises(OutsideProject):
            retrieve.main(["search", "digital"])

    def test_an_event_of_another_kind_is_rendered_by_the_runner(self, monkeypatch, capsys):
        def build(*_args, **_kwargs):
            events.emit({"kind": "interrupted", "detail": "stopped"})
            return {**SEARCHED, "results": [], "chars": 0}

        monkeypatch.setattr(retrieve, "build_retrieve_search", build)
        assert retrieve.main(["search", "digital"]) == 0
        captured = capsys.readouterr()
        assert "interrupted -- stopped" in captured.err
        assert captured.out == ""


def _command(mode, *argv):
    return shlex.join(["python", "-m", "chitragupta.draft", "retrieve", mode, *argv, "--json"])


class TestJson:
    @pytest.mark.parametrize(
        "argv",
        [
            ["digital twin"],
            ["quantum chromodynamics"],
            ["x digital twin", "--k", "3", "--chars", "40"],
            ["digital twin", "--y-prev", "digital twin " * 300],
        ],
        ids=["hits", "no-hits", "options", "y-prev-cut"],
    )
    def test_search_prints_the_document_its_text_renders_from(self, twin_patterns, capsys, argv):
        document = assert_same_dict("draft retrieve search", argv, capsys)
        assert document["verb"] == "draft retrieve search"
        assert document["command"] == _command("search", *argv)

    def test_a_logged_search_and_evidence_print_where_they_logged(
        self, twin_patterns, drafts_survey, capsys
    ):
        log = ["--log", str(drafts_survey), "--origin", "declared"]
        searched = assert_same_dict("draft retrieve search", ["digital twin", *log], capsys)
        argv = ["architecture patterns", "--citekey", "a2024", *log]
        evidenced = assert_same_dict("draft retrieve evidence", argv, capsys)
        assert searched["logged"] == evidenced["logged"] is not None
        assert evidenced["command"] == _command("evidence", *argv)

    def test_passage_search_prints_the_document_its_text_renders_from(self, ledger_con, capsys):
        seeded(ledger_con, "a2024", [paragraph(f"greenhouse humidity {FILLER}", page=7)])
        argv = ["greenhouse humidity", "--unit", "passage"]
        document = assert_same_dict("draft retrieve search", argv, capsys)
        assert document["results"][0]["page"] == 7

    @pytest.mark.parametrize(
        "argv",
        [["architecture patterns", "--citekey", "a2024"], ["nothing", "--citekey", "a2024"]],
        ids=["passages", "none"],
    )
    def test_evidence_prints_the_document_its_text_renders_from(self, twin_patterns, capsys, argv):
        document = assert_same_dict("draft retrieve evidence", argv, capsys)
        assert document["command"] == _command("evidence", *argv)

    def test_the_default_options_are_left_out_of_the_command(self, twin_patterns, capsys):
        argv = ["search", "digital twin", "--k", "5", "--chars", "500", "--unit", "document"]
        assert retrieve.main([*argv, "--json"]) == 0
        assert json.loads(capsys.readouterr().out)["command"] == _command("search", "digital twin")

    def test_stderr_is_the_text_modes_and_the_notes_are_in_the_document(
        self, twin_patterns, tmp_path, capsys
    ):
        add_citable(twin_patterns, "b2024", title="Twin Gone")
        argv = ["search", "x digital twin", "--log", str(tmp_path / "s.md")]
        assert retrieve.main(argv) == 0
        text = capsys.readouterr()
        assert retrieve.main([*argv, "--json"]) == 0
        captured = capsys.readouterr()
        document = json.loads(captured.out)
        assert captured.err == text.err
        assert document["notes"] == [text.err.splitlines()[0]]
        assert document["missing_parsed"] == 1
        assert document["log_error"] in text.err

    def test_no_ledger_is_a_document(self, isolated_config, capsys):
        assert retrieve.main(["search", "x", "--json"]) == 1
        captured = capsys.readouterr()
        document = refusal_in(captured.out, "draft retrieve search", "no_ledger", 1)
        assert captured.err == f"{document['refusal']['message']}\n"

    def test_y_prev_with_passages_is_a_usage_document_exit_1(self, twin_patterns, capsys):
        argv = ["search", "digital", "--unit", "passage", "--y-prev", "prose", "--json"]
        assert retrieve.main(argv) == 1
        captured = capsys.readouterr()
        document = refusal_in(captured.out, "draft retrieve search", "usage", 1)
        assert captured.err == f"[error] {document['refusal']['message']}\n"

    def test_an_unknown_collection_is_a_usage_document_exit_2(self, twin_patterns, capsys):
        assert retrieve.main(["search", "digital", "--collection", "nope", "--json"]) == 2
        captured = capsys.readouterr()
        document = refusal_in(captured.out, "draft retrieve search", "usage", 2)
        assert captured.err == f"{document['refusal']['message']}\n"

    def test_an_unknown_citekey_is_a_not_found_document(self, twin_patterns, capsys):
        assert retrieve.main(["evidence", "digital", "--citekey", "b2024", "--json"]) == 1
        captured = capsys.readouterr()
        document = refusal_in(captured.out, "draft retrieve evidence", "not_found", 1)
        assert captured.err == f"[error] {document['refusal']['message']}\n"
        assert document["command"] == _command("evidence", "digital", "--citekey", "b2024")
