import json
import shlex
from pathlib import Path

import pytest

from chitragupta.cli.draft import render
from chitragupta.core import events
from chitragupta.core.draft import render_output
from chitragupta.core.draft.render import RenderRefused, build_render
from chitragupta.core.draft.render_output._errors import MissingBinary
from chitragupta.core.figure import _look_draft
from chitragupta.core.refusals import Conflict
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._refusal import refusal_in
from tests.cli._same_dict import assert_same_dict
from tests.cli.draft.test_retrieve import merged
from tests.conftest import content_draft
from tests.kits.figure import refusing

PAYLOADS = [
    {"output": str(Path("content") / "rendered" / "s.md"), "format": "md", "looks": []},
    {
        "output": str(Path("content") / "rendered" / "s.pdf"),
        "format": "pdf",
        "looks": ["[figure-look] 1 wrote; 1 page PNGs"],
    },
]


@pytest.fixture
def looked(plain_draft, monkeypatch):
    pdf = plain_draft.with_suffix(".pdf")
    monkeypatch.setattr(render_output, "render", lambda *a, **k: pdf)
    monkeypatch.setattr(_look_draft, "refresh", lambda d, p, o: None)
    monkeypatch.setattr(_look_draft, "notes", lambda r: ["[figure-look] 1 wrote; 1 page PNGs"])
    return pdf


class TestRenderText:
    @pytest.mark.parametrize("payload", PAYLOADS, ids=["md", "pdf"])
    def test_it_renders_from_its_payload(self, payload, tmp_path, monkeypatch):
        assert_renders_from_its_payload(render.render_text, payload, tmp_path, monkeypatch)

    @pytest.mark.parametrize("payload", PAYLOADS, ids=["md", "pdf"])
    def test_it_is_the_output_path_alone(self, payload):
        assert render.render_text(payload) == f"{payload['output']}\n"

    def test_main_prints_the_rendered_payload(self, plain_draft, capsys):
        assert render.main([str(plain_draft), "--format", "md"]) == 0
        assert capsys.readouterr().out == render.render_text(build_render(str(plain_draft), "md"))


class TestStreams:
    def test_the_looks_print_on_stderr_before_the_path(self, plain_draft, looked, monkeypatch):
        stream = merged(monkeypatch)
        assert render.main([str(plain_draft)]) == 0
        assert stream.getvalue() == f"[figure-look] 1 wrote; 1 page PNGs\n{looked}\n"

    def test_a_drafts_problems_print_before_the_path(self, isolated_config, monkeypatch):
        draft = content_draft(isolated_config, "drafts/t.md")
        draft.write_text("<!-- table: bare -->\n\n| a |\n|---|\n| 1 |\n", encoding="utf-8")
        stream = merged(monkeypatch)
        assert render.main([str(draft), "--format", "md"]) == 0
        lines = stream.getvalue().splitlines()
        assert lines[0].startswith("[table] `bare` has no caption line")
        assert lines[-1] == str(isolated_config.RENDERED_DIR / "t.md")

    def test_a_refusal_follows_the_notes_on_stdout(self, plain_draft, monkeypatch, capsys):
        def note_then_refuse(*_args, **_kwargs):
            events.note("[pandoc] a warning")
            raise MissingBinary("lualatex not found.")

        monkeypatch.setattr(render_output, "render", note_then_refuse)
        assert render.main([str(plain_draft)]) == 1
        captured = capsys.readouterr()
        assert captured.out == "[missing-binary] lualatex not found.\n"
        assert captured.err == "[pandoc] a warning\n"


class TestRefusals:
    @pytest.mark.parametrize(
        "refusal, line",
        [
            (MissingBinary("pandoc not found."), "[missing-binary] pandoc not found.\n"),
            (RenderRefused("the gate refuses"), "[error] the gate refuses\n"),
        ],
        ids=["missing-binary", "error"],
    )
    def test_each_is_one_stdout_line_and_exit_1(
        self, plain_draft, monkeypatch, capsys, refusal, line
    ):
        monkeypatch.setattr(render_output, "render", refusing(refusal))
        assert render.main([str(plain_draft)]) == 1
        captured = capsys.readouterr()
        assert (captured.out, captured.err) == (line, "")

    def test_a_refusal_it_does_not_raise_escapes(self, plain_draft, monkeypatch):
        monkeypatch.setattr(render_output, "render", refusing(Conflict("elsewhere")))
        with pytest.raises(Conflict):
            render.main([str(plain_draft)])

    def test_every_flag_reaches_the_builder(self, monkeypatch, capsys):
        seen = []
        monkeypatch.setattr(
            render,
            "build_render",
            lambda *a, **k: seen.append((a, k)) or PAYLOADS[0],
        )
        argv = ["d.md", "--format", "tex", "--documentclass", "report", "--fontsize", "11pt"]
        argv += ["--papersize", "letter", "--margin", "2cm", "--csl", "x.csl"]
        argv += ["--output-dir", "out", "--fragment", "--index-terms", "t.json", "--omit-solutions"]
        assert render.main([*argv, "--no-collapse-citations"]) == 0
        assert seen == [
            (
                ("d.md", "tex"),
                {
                    "documentclass": "report",
                    "fontsize": "11pt",
                    "papersize": "letter",
                    "margin": "2cm",
                    "csl": "x.csl",
                    "collapse_citations": False,
                    "output_dir": "out",
                    "fragment": True,
                    "index_terms": "t.json",
                    "omit_solutions": True,
                },
            )
        ]


class TestJson:
    def test_the_text_is_rendered_from_the_printed_document(self, plain_draft, capsys):
        document = assert_same_dict("draft render", [str(plain_draft), "--format", "md"], capsys)
        assert document["command"] == shlex.join(
            ["python", "-m", "chitragupta.draft", "render", str(plain_draft)]
            + ["--format", "md", "--json"]
        )
        assert (document["format"], document["looks"], document["notes"]) == ("md", [], [])

    def test_the_looks_are_notes_on_stderr_and_in_the_document(self, plain_draft, looked, capsys):
        document = assert_same_dict("draft render", [str(plain_draft)], capsys)
        assert document["looks"] == document["notes"] == ["[figure-look] 1 wrote; 1 page PNGs"]
        assert render.main([str(plain_draft), "--json"]) == 0
        assert capsys.readouterr().err == "[figure-look] 1 wrote; 1 page PNGs\n"

    def test_every_option_is_in_the_command_in_parser_order(self, monkeypatch, capsys, tmp_path):
        monkeypatch.chdir(tmp_path)
        (tmp_path / "d.md").write_text("# D\n", encoding="utf-8")
        monkeypatch.setattr(render_output, "render", lambda *a, **k: Path("o.tex"))
        argv = ["--no-collapse-citations", "--index-terms", "t.json", "--fragment", "d.md"]
        argv += ["--margin", "2cm", "--csl", "x.csl", "--format", "tex", "--output-dir", "out"]
        assert render.main([*argv, "--json"]) == 0
        command = shlex.split(json.loads(capsys.readouterr().out)["command"])
        assert command[3:] == [
            *("render", "d.md", "--format", "tex", "--margin", "2cm", "--csl", "x.csl"),
            *("--output-dir", "out", "--fragment", "--index-terms", "t.json"),
            *("--no-collapse-citations", "--json"),
        ]

    @pytest.mark.parametrize(
        "refusal, reason",
        [(MissingBinary("lualatex not found."), "tool_missing"), (RenderRefused("no"), "refused")],
        ids=["missing-binary", "error"],
    )
    def test_a_refusal_leaves_stdout_for_stderr_after_the_notes(
        self, plain_draft, monkeypatch, capsys, refusal, reason
    ):
        def note_then_refuse(*_args, **_kwargs):
            events.note("[pandoc] a warning")
            raise refusal

        monkeypatch.setattr(render_output, "render", note_then_refuse)
        assert render.main([str(plain_draft)]) == 1
        text = capsys.readouterr()
        assert render.main([str(plain_draft), "--json"]) == 1
        captured = capsys.readouterr()
        document = refusal_in(captured.out, "draft render", reason, 1)
        assert document["notes"] == ["[pandoc] a warning"]
        assert captured.err == text.err + text.out


def test_omit_solutions_needs_a_fragment(capsys):
    with pytest.raises(SystemExit):
        render.main(["d.md", "--omit-solutions"])
    assert "--omit-solutions needs --fragment --format tex" in capsys.readouterr().err


def test_omit_solutions_needs_tex(capsys):
    with pytest.raises(SystemExit):
        render.main(["d.md", "--fragment", "--omit-solutions"])
    assert "--omit-solutions needs --fragment --format tex" in capsys.readouterr().err
