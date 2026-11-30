from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.draft import render_output
from chitragupta.core.figure import _look_draft
from chitragupta.cli.draft import render as _cli
from tests.conftest import content_draft, lualatex_available, pandoc_available, tikz_available
from tests.conftest import rendered
from tests.core.figure.test_figure_look import needs_poppler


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
