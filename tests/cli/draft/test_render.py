from pathlib import Path

import pytest

from chitragupta.cli.draft import render
from chitragupta.core import events
from chitragupta.core.draft import render_output
from chitragupta.core.draft.render import RenderRefused, build_render
from chitragupta.core.draft.render_output._errors import MissingBinary
from chitragupta.core.figure import _look_draft
from chitragupta.core.refusals import NotFound
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli.draft.test_retrieve import merged
from tests.conftest import content_draft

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


def refusing(exc):
    def refuse(*_args, **_kwargs):
        raise exc

    return refuse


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
        monkeypatch.setattr(render_output, "render", refusing(NotFound("elsewhere")))
        with pytest.raises(NotFound):
            render.main([str(plain_draft)])

    def test_the_shared_render_prints_and_returns_none(self, plain_draft, monkeypatch, capsys):
        monkeypatch.setattr(render_output, "render", refusing(RenderRefused("no")))
        args = render._build_parser().parse_args([str(plain_draft)])
        assert render._rendered(args) is None
        assert capsys.readouterr().out == "[error] no\n"

    def test_the_shared_render_returns_the_pdf(self, plain_draft, looked, monkeypatch, capsys):
        monkeypatch.setattr(_look_draft, "refresh", refusing(AssertionError("refreshed")))
        args = render._build_parser().parse_args([str(plain_draft)])
        assert render._rendered(args) == looked
        assert capsys.readouterr().out == ""

    def test_every_flag_reaches_the_builder(self, monkeypatch, capsys):
        seen = []
        monkeypatch.setattr(
            render,
            "build_render",
            lambda *a, **k: seen.append((a, k)) or PAYLOADS[0],
        )
        argv = ["d.md", "--format", "tex", "--documentclass", "report", "--fontsize", "11pt"]
        argv += ["--papersize", "letter", "--margin", "2cm", "--csl", "x.csl"]
        argv += ["--output-dir", "out", "--fragment", "--index-terms", "t.json"]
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
                },
            )
        ]
