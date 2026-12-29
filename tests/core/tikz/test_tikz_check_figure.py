import pytest

from chitragupta.core import tikz
from tests.conftest import needs_tikz


class TestCheckFigure:
    def test_a_skipped_host_runs_the_static_checks_only(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text("\\node (a) {A};\n\\draw (a) -- (b);\n", encoding="utf-8")

        result = tikz.check_figure(path, "no lualatex here")

        assert result.edges == [("a", "b")]
        assert result.declared == ["a"]
        assert result.boxes is None and result.input_width is None
        assert result.skipped == "no lualatex here"

    @pytest.mark.slow
    @needs_tikz
    def test_an_unboxed_check_measures_no_input_width(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(
            "\\begin{tikzpicture}\\node (a) {A};\\end{tikzpicture}%\n", encoding="utf-8"
        )

        result = tikz.check_figure(path, "")

        assert "a" in result.boxes and result.input_width is None

    @pytest.mark.slow
    @needs_tikz
    def test_a_tight_figures_box_is_as_wide_as_its_picture(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(
            "\\usetikzlibrary{positioning}%\n"
            "\\begin{tikzpicture}\\node (a) {A};\\end{tikzpicture}%\n",
            encoding="utf-8",
        )

        result = tikz.check_figure(path, "", boxed=True)

        x1, _, x2, _ = result.boxes[tikz.BBOX_NAME]
        assert result.input_width == pytest.approx(x2 - x1, abs=0.5)

    @pytest.mark.slow
    @needs_tikz
    def test_a_line_end_outside_the_picture_widens_the_box(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(
            "\\newcommand{\\cgteststray}{}\n"
            "\\begin{tikzpicture}\\node (a) {A};\\end{tikzpicture}%\n",
            encoding="utf-8",
        )

        result = tikz.check_figure(path, "", boxed=True)

        x1, _, x2, _ = result.boxes[tikz.BBOX_NAME]
        assert result.input_width > (x2 - x1) + 1.0

    @pytest.mark.slow
    @needs_tikz
    def test_a_line_end_after_the_picture_widens_the_box_too(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text("\\begin{tikzpicture}\\node (a) {A};\\end{tikzpicture}\n", encoding="utf-8")

        result = tikz.check_figure(path, "", boxed=True)

        x1, _, x2, _ = result.boxes[tikz.BBOX_NAME]
        assert result.input_width > (x2 - x1) + 1.0

    @pytest.mark.slow
    @needs_tikz
    def test_a_matrix_compiles_inside_the_box(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(
            "\\usetikzlibrary{matrix}%\n"
            "\\begin{tikzpicture}\n"
            "\\matrix[matrix of nodes] (m) { \\node (a) {A}; & \\node (b) {B}; \\\\ };\n"
            "\\end{tikzpicture}%\n",
            encoding="utf-8",
        )

        result = tikz.check_figure(path, "", boxed=True)

        assert result.failed is None and {"a", "b"} <= set(result.boxes)

    @pytest.mark.slow
    @needs_tikz
    def test_a_figure_that_does_not_compile_is_a_finding(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text("\\begin{tikzpicture}\n\\node (a) {\n", encoding="utf-8")

        result = tikz.check_figure(path, "", boxed=True)

        assert result.failed and result.boxes is None

    LOOP = (
        "\\begin{tikzpicture}\n"
        "\\foreach \\i in {1,2} { \\node (s\\i) at (\\i,0) {S}; }\n"
        "\\node (a) at (0,1) {A};\n"
        "\\end{tikzpicture}%\n"
    )

    @pytest.mark.slow
    @needs_tikz
    def test_a_loop_named_node_compiles_and_is_measured_from_what_tikz_drew(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(self.LOOP, encoding="utf-8")

        result = tikz.check_figure(path, "", boxed=True)

        assert result.failed is None
        assert result.unmeasured == []
        assert result.declared == ["s1", "s2", "a"]

    @pytest.mark.slow
    @needs_tikz
    def test_without_the_hook_a_loop_named_node_is_reported_unmeasured(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(self.LOOP, encoding="utf-8")

        result = tikz.check_figure(path, "")

        assert result.failed is None
        assert result.unmeasured == ["s\\i"]
