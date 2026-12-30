from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.draft import render_output
from chitragupta.core.draft.render import RenderRefused
from chitragupta.core.figure import _look_draft
from chitragupta.cli.draft import render as _cli
from tests.conftest import content_draft, lualatex_available, pandoc_available, tikz_available
from tests.conftest import needs_poppler
from tests.kits.figure import fake_look, rendered
from chitragupta.cli.figure import main as figure_main
from chitragupta.core.draft.render_output._errors import MissingBinary
from chitragupta.core.figure._look import lines


@pytest.fixture
def draft(looked_draft):
    return looked_draft


@pytest.fixture
def tools(look_tools):
    return look_tools


class TestDraftRender:
    def test_a_pdf_render_prints_the_notes_and_then_its_path(
        self, draft, tools, monkeypatch, capsys
    ):
        pdf = rendered("rag", "survey.pdf")
        monkeypatch.setattr(render_output, "render", lambda *a, **k: pdf)
        assert _cli.main([str(draft), "--format", "pdf"]) == 0
        captured = capsys.readouterr()
        assert captured.out == f"{pdf}\n"
        assert captured.err.startswith("[figure-look] 2 wrote; 1 page PNGs\n")

    def test_output_dir_reaches_the_looks(self, draft, tools, monkeypatch, capsys):
        scratch = config.CONTENT_DIR / "scratch-out"
        monkeypatch.setattr(render_output, "render", lambda *a, **k: scratch / "survey.pdf")
        assert _cli.main([str(draft), "--format", "pdf", "--output-dir", str(scratch)]) == 0
        assert (scratch / "figures" / "flow.page.png").is_file()
        assert not rendered("rag", "figures").exists()

    def test_another_format_refreshes_nothing(self, draft, tools, monkeypatch, capsys):
        monkeypatch.setattr(render_output, "render", lambda *a, **k: Path("out.tex"))
        assert _cli.main([str(draft), "--format", "tex"]) == 0
        assert "[figure-look]" not in capsys.readouterr().err

    def test_a_refused_render_refreshes_nothing(self, draft, tools, monkeypatch, capsys):
        def refused(*_args, **_kwargs):
            raise render_output.MissingBinary("pandoc not found.")

        monkeypatch.setattr(render_output, "render", refused)
        assert _cli.main([str(draft), "--format", "pdf"]) == 1
        captured = capsys.readouterr()
        assert "[missing-binary] pandoc not found." in captured.out
        assert "[figure-look]" not in captured.err


@pytest.mark.slow
@needs_poppler
@pytest.mark.skipif(
    not (pandoc_available and lualatex_available and tikz_available),
    reason="needs pandoc and lualatex with tikz.sty",
)
def test_a_real_pdf_render_leaves_every_figure_looked_at(isolated_config, capsys):
    isolated_config.BIB_FILE_PATH.write_text("")
    draft = content_draft(isolated_config, "drafts/rag/survey.md")
    (draft.parent / "figures").mkdir()
    picture = "\\begin{tikzpicture}\\node[draw] {Parse};\\end{tikzpicture}%\n"
    (draft.parent / "figures" / "flow.tex").write_text(picture, encoding="utf-8")
    (draft.parent / "figures" / "flow.txt").write_text("[ Parse ]\n", encoding="utf-8")
    draft.write_text("Text.\n\n<!-- figure: figures/flow -->\n\nMore.\n", encoding="utf-8")
    assert _cli.main([str(draft), "--format", "pdf"]) == 0
    assert "[figure-look] 1 wrote; 1 page PNGs" in capsys.readouterr().err
    out = rendered("rag", "figures")
    assert {p.name for p in out.iterdir()} == {
        "flow.tex",
        "flow.look.pdf",
        "flow.look.png",
        "flow.look.json",
        "flow.page.png",
    }
    assert _look_draft._png_size(out / "flow.page.png") == (2481, 3508)


@pytest.mark.slow
@needs_poppler
@pytest.mark.skipif(
    not (pandoc_available and lualatex_available and tikz_available),
    reason="needs pandoc and lualatex with tikz.sty",
)
def test_a_real_render_into_output_dir_leaves_rendered_alone(isolated_config, capsys):
    isolated_config.BIB_FILE_PATH.write_text("")
    draft = content_draft(isolated_config, "drafts/scratch/s.md")
    (draft.parent / "figures").mkdir()
    picture = "\\begin{tikzpicture}\\node[draw] {Parse};\\end{tikzpicture}%\n"
    (draft.parent / "figures" / "good.tex").write_text(picture, encoding="utf-8")
    (draft.parent / "figures" / "good.txt").write_text("[ Parse ]\n", encoding="utf-8")
    draft.write_text("Text.\n\n<!-- figure: figures/good -->\n\nMore.\n", encoding="utf-8")
    scratch = isolated_config.CONTENT_DIR / "scratch-out"
    assert _cli.main([str(draft), "--format", "pdf", "--output-dir", str(scratch)]) == 0
    assert "[figure-look] 1 wrote; 1 page PNGs" in capsys.readouterr().err
    assert {p.name for p in (scratch / "figures").iterdir()} >= {
        "good.look.pdf",
        "good.look.png",
        "good.look.json",
        "good.page.png",
    }
    assert not rendered("scratch").exists()


def _refused(seen):
    def rendered(asked):
        seen.append(asked)
        raise RenderRefused("no")

    return rendered


class TestLookDraftCli:
    @pytest.fixture
    def figure_cli(self, draft, monkeypatch):
        from chitragupta.core.figure import _look_command as cli

        monkeypatch.setattr(cli, "require_binary", lambda binary: None)
        monkeypatch.setattr(cli, "require_tikz", lambda: None)
        monkeypatch.setattr(cli, "look", fake_look)
        return cli

    def run(self, cli, figure, draft) -> int:
        return figure_main(["look", str(figure), "--draft", str(draft)])

    def test_it_prints_the_render_the_look_and_the_page(
        self, figure_cli, draft, monkeypatch, capsys
    ):
        flow = draft.parent / "figures" / "flow.tex"
        pdf = rendered("rag", "survey.pdf")
        page = _look_draft.Page(rendered("rag", "figures", "flow.page.png"), 4, (2481, 3508))
        refreshed = _look_draft.Refresh([_look_draft.DraftFigure(flow, fake_look(flow), page)])
        monkeypatch.setattr(figure_cli, "render_draft", lambda args: pdf)
        monkeypatch.setattr(figure_cli, "refresh", lambda d, p, _o: refreshed)
        assert self.run(figure_cli, flow, draft) == 0
        captured = capsys.readouterr()
        assert captured.out.splitlines() == [
            f"wrote    {pdf}",
            *lines(fake_look(flow), flow),
            _look_draft.page_line(page, pdf),
        ]
        assert captured.err == "[figure-look] 1 wrote; 1 page PNGs\n"

    def test_the_render_s_own_arguments_are_a_pdf_of_the_draft(
        self, figure_cli, draft, monkeypatch
    ):
        seen = []
        monkeypatch.setattr(figure_cli, "render_draft", _refused(seen))
        self.run(figure_cli, draft.parent / "figures" / "flow.tex", draft)
        assert (seen[0].input_path, seen[0].output_format) == (str(draft), "pdf")

    def test_output_dir_reaches_the_render_and_the_look(
        self, figure_cli, draft, monkeypatch, capsys
    ):
        flow = draft.parent / "figures" / "flow.tex"
        out = config.CONTENT_DIR / "scratch-out"
        seen = []
        monkeypatch.setattr(figure_cli, "render_draft", _refused(seen))
        argv = ["look", str(flow), "--draft", str(draft), "--output-dir", str(out)]
        assert figure_main(argv) == 0
        assert seen[0].output_dir == str(out)
        expected = ["[error] no", *lines(fake_look(flow, out / "figures"), flow)]
        assert capsys.readouterr().out.splitlines() == expected

    def test_output_dir_reaches_the_refresh(self, figure_cli, draft, monkeypatch):
        out = config.CONTENT_DIR / "scratch-out"
        asked = []
        monkeypatch.setattr(figure_cli, "render_draft", lambda args: out / "survey.pdf")
        monkeypatch.setattr(
            figure_cli, "refresh", lambda d, p, o: asked.append(o) or _look_draft.Refresh()
        )
        flow = draft.parent / "figures" / "flow.tex"
        figure_main(["look", str(flow), "--draft", str(draft), "--output-dir", str(out)])
        assert asked == [out]

    def test_a_draft_that_does_not_render_still_writes_the_look(
        self, figure_cli, draft, monkeypatch, capsys
    ):
        flow = draft.parent / "figures" / "flow.tex"
        monkeypatch.setattr(figure_cli, "render_draft", _refused([]))
        assert self.run(figure_cli, flow, draft) == 0
        assert capsys.readouterr().out.splitlines() == ["[error] no", *lines(fake_look(flow), flow)]

    def test_a_figure_the_draft_does_not_name_gets_its_look_and_a_note(
        self, figure_cli, draft, monkeypatch, capsys
    ):
        loose = draft.parent / "figures" / "loose.tex"
        loose.write_text("\\begin{tikzpicture}\\end{tikzpicture}", encoding="utf-8")
        monkeypatch.setattr(figure_cli, "render_draft", lambda args: Path("survey.pdf"))
        monkeypatch.setattr(figure_cli, "refresh", lambda d, p, _o: _look_draft.Refresh())
        assert self.run(figure_cli, loose, draft) == 0
        assert capsys.readouterr().out.splitlines()[-1] == (
            f"note     {loose}: no figure marker in {draft} names it, so no page PNG"
        )

    @pytest.mark.parametrize(
        ("item", "skipped", "note"),
        [
            ({"note": _look_draft.NO_MARK}, "", _look_draft.NO_MARK),
            ({}, "page PNGs: pdfinfo not found", "page PNGs: pdfinfo not found"),
            ({"look": None, "note": "no look: gone"}, "", "no look: gone"),
        ],
        ids=["no-mark", "no-pdfinfo", "no-look"],
    )
    def test_whatever_is_missing_is_one_note(
        self, figure_cli, draft, monkeypatch, capsys, item, skipped, note
    ):
        flow = draft.parent / "figures" / "flow.tex"
        fields = {"look": fake_look(flow), **item}
        refreshed = _look_draft.Refresh([_look_draft.DraftFigure(flow, **fields)], skipped)
        monkeypatch.setattr(figure_cli, "render_draft", lambda args: Path("survey.pdf"))
        monkeypatch.setattr(figure_cli, "refresh", lambda d, p, _o: refreshed)
        self.run(figure_cli, flow, draft)
        out = capsys.readouterr().out.splitlines()
        assert out[-1] == f"note     {flow}: {note}"
        assert (len(out) == 2) == (fields["look"] is None)

    def test_no_pandoc_exits_two(self, draft, monkeypatch, capsys):
        from chitragupta.core.figure import _look_command as cli

        def missing(binary):
            if binary == "pandoc":
                raise MissingBinary("pandoc not found on PATH.")

        monkeypatch.setattr(cli, "require_binary", missing)
        monkeypatch.setattr(cli, "require_tikz", lambda: None)
        flow = draft.parent / "figures" / "flow.tex"
        assert figure_main(["look", str(flow), "--draft", str(draft)]) == 2
        assert "pandoc not found" in capsys.readouterr().err
