import io
import sys

import pytest

from chitragupta.cli.draft import retrieve
from chitragupta.core import events
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import retrieve as core_retrieve
from chitragupta.core.refusals import OutsideProject

from tests.cli._purity import assert_renders_from_its_payload
from tests.conftest import add_citable
from tests.core.draft.test_retrieval_passages import FILLER, paragraph, seeded

HIT = {
    "citekey": "a2024",
    "title": "Twin Patterns",
    "score": 3.14159,
    "text": "digital twin architecture patterns catalog",
    "page": None,
    "passage_index": None,
}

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
        "results": [{**HIT, "page": 7, "passage_index": 2}, {**HIT, "passage_index": 0}],
    },
]

EVIDENCED = [
    {
        "query": "digital twin",
        "citekey": "a2024",
        "passages": ["one window", "another"],
        "chars": 17,
        "logged": "/p/retrieval.md",
        "log_error": None,
    },
    {
        "query": "x",
        "citekey": "a2024",
        "passages": [],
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
