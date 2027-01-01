import subprocess
from pathlib import Path

import pytest

from chitragupta.core import tex_engine
from chitragupta.core import tikz
from chitragupta.core.tikz import _probe
from tests.conftest import needs_tikz
from tests.kits.figure import FIGURE_CHECK_FIXTURES


class TestScaffold:
    def test_it_is_article_not_standalone(self):
        scaffold = tikz.scaffold("\\node (a) {A};", ["a"])

        assert "{article}" in scaffold
        assert "standalone" not in scaffold

    def test_it_uses_the_public_coordinate_accessor(self):
        scaffold = tikz.scaffold("\\node (a) {A};", ["a"])

        assert "\\pgfgetlastxy" in scaffold
        assert "\\pgf@x" not in scaffold

    def test_it_probes_the_pictures_own_bounding_box(self):
        scaffold = tikz.scaffold("\\node (a) {A};", ["a"])

        assert "current bounding box" in scaffold

    def test_it_sets_type_as_the_pdf_render_does(self):
        scaffold = tikz.scaffold("\\node (a) {A};", ["a"])

        assert "\\documentclass[12pt]{article}" in scaffold
        assert "\\setmainfont{STIX Two Text}" in scaffold

    def test_a_box_is_read_from_its_four_sides(self):
        scaffold = tikz.scaffold("\\node (a) {A};", ["a"])

        assert "\\cgsides{a}" in scaffold
        for side in ("west", "east", "south", "north"):
            assert f"{{#1}}{{{side}}}" in scaffold
        assert "{south west}" not in scaffold

    def test_a_name_spelled_with_a_macro_is_declared_but_not_probed(self):
        source = "\\foreach \\i in {1,2} { \\node (s\\i) at (\\i,0) {S}; }\n\\node (a) {A};\n"

        names = tikz.node_names(source)
        scaffold = tikz.scaffold(source, names)

        assert names == ["s\\i", "a"]
        assert "\\cgsides{a}" in scaffold
        assert "\\cgsides{s\\i}" not in scaffold


class TestProbePlacement:
    def test_node_names_finds_every_named_node(self):
        source = "\\node (a) {A};\n\\node[draw] (b) at (1,0) {B};\n"

        assert tikz.node_names(source) == ["a", "b"]

    def test_node_names_ignores_an_unnamed_node(self):
        assert tikz.node_names("\\node {just a label};\n") == []

    def test_a_node_named_only_in_a_comment_is_not_probed(self):
        source = "% see \\node (ghost) for how this works\n\\node (a) {A};\n"

        assert tikz.node_names(source) == ["a"]

    def test_an_escaped_percent_does_not_start_a_comment(self):
        source = "\\node (pct) {50\\% of runs}; \\node (b) {B};\n"

        assert tikz.node_names(source) == ["pct", "b"]

    def test_node_names_finds_a_child_syntaxs_names(self):
        source = (
            "\\node (root) {root}\n"
            "  child { node (left) {L} }\n"
            "  child { node[draw] (right) {R} };\n"
        )

        assert tikz.node_names(source) == ["root", "left", "right"]

    def test_a_mid_path_label_node_is_found_too(self):
        source = "\\draw (a) -- node (mid) {label} (b);\n"

        assert tikz.node_names(source) == ["mid"]

    def test_the_word_node_inside_a_label_is_not_a_declaration(self):
        source = "\\node (a) {a node (of sorts)};\n"

        assert tikz.node_names(source) == ["a"]

    def test_a_name_inside_a_macro_definition_is_not_probed(self):
        source = (
            "\\providecommand{\\cglegenditem}[4]{%\n"
            "  \\node[cgswatch=#3] (#1) at (#2) {};\n"
            "  \\node[cglegendtext, right=1.6mm of #1] (#1-t) {#4};}\n"
            "\\node (a) {A};\n"
        )

        assert tikz.node_names(source) == ["a"]

    def test_probes_go_inside_the_picture_not_after_it(self):
        source = "\\begin{tikzpicture}\n\\node (a) {A};\n\\end{tikzpicture}\n"

        built = tikz.scaffold(source, ["a"])
        before_end = built[: built.index("\\end{tikzpicture}")]

        assert "CGBOX a" in before_end

    def test_each_picture_is_probed_before_its_own_end(self):
        source = (
            "\\begin{tikzpicture}\n\\node (a) {A};\n\\end{tikzpicture}\n"
            "\\begin{tikzpicture}\n\\node (b) {B};\n\\end{tikzpicture}\n"
        )

        built = tikz.scaffold(source, ["a", "b"])

        first = built[: built.index("\\node (b)")]
        assert first.count("CGPIC") == 1 and "CGBOX a" in first
        assert built.count("CGPIC") == 2

    def test_a_commented_end_of_picture_gets_no_probe(self):
        source = "% ends with \\end{tikzpicture}\n\\begin{tikzpicture}\n\\node (a) {A};\n\\end{tikzpicture}\n"

        built = tikz.scaffold(source, ["a"])

        assert built.count("CGPIC") == 1
        assert built.index("CGPIC") > built.index("\\node (a)")

    def test_cgpic_lines_split_a_log_into_panels(self):
        log = (
            "CGPIC pgfid1\n"
            "CGBOX a 0.0pt 0.0pt 10.0pt 10.0pt\n"
            "CGPIC pgfid2\n"
            "CGBOX a 5.0pt 0.0pt 15.0pt 10.0pt\n"
            "CGBOX current bounding box 0.0pt 0.0pt 20.0pt 10.0pt\n"
        )

        first, second = tikz.parse_panels(log)

        assert first == {"a": (0.0, 0.0, 10.0, 10.0)}
        assert second["a"] == (5.0, 0.0, 15.0, 10.0)
        assert tikz.BBOX_NAME in second

    def test_a_log_with_one_picture_has_no_panels(self):
        log = "CGPIC pgfid1\nCGBOX a 0.0pt 0.0pt 10.0pt 10.0pt\n"

        assert tikz.parse_panels(log) == []
        assert tikz.parse_panels("CGBOX a 0.0pt 0.0pt 1.0pt 1.0pt\n") == []

    def test_cgbox_lines_parse_out_of_a_log(self):
        log = (
            "This is pdfTeX, Version 3.14\n"
            "CGBOX a -42.87912pt -7.97742pt 42.87912pt 7.97742pt\n"
            "CGBOX current bounding box -20.0pt -10.0pt 60.0pt 10.0pt\n"
            "Output written on probe.pdf\n"
        )

        boxes = tikz.parse_boxes(log)

        assert boxes["a"] == (-42.87912, -7.97742, 42.87912, 7.97742)
        assert boxes[tikz.BBOX_NAME] == (-20.0, -10.0, 60.0, 10.0)

    def test_a_log_with_no_cgbox_lines_parses_to_nothing(self):
        assert tikz.parse_boxes("pdfTeX ran and said nothing\n") == {}

    def test_a_figure_with_no_picture_at_all_still_builds(self):
        built = tikz.scaffold("% just a comment\n", [])

        assert "\\begin{document}" in built


@pytest.mark.usefixtures("programs_on_path")
class TestMaxPrintLineEnv:
    def test_the_subprocess_env_sets_a_generous_max_print_line(self, tmp_path, monkeypatch):
        calls = []

        def fake_run(program, args, **kwargs):
            calls.append(kwargs)
            return subprocess.CompletedProcess([program, *args], 0, stdout="", stderr="")

        monkeypatch.setattr(_probe, "_run", fake_run)
        figure = tmp_path / "fig.tex"
        figure.write_text(
            "\\begin{tikzpicture}\\node (a) {A};\\end{tikzpicture}\n", encoding="utf-8"
        )

        tikz.node_boxes(figure)

        assert len(calls) == 1
        env = calls[0].get("env")
        assert env is not None
        assert int(env["max_print_line"]) >= 1000

    def test_the_rest_of_the_hosts_environment_still_reaches_pdflatex(self, tmp_path, monkeypatch):
        monkeypatch.setenv("A_MARKER_ONLY_THE_HOST_SETS", "yes")
        calls = []

        def fake_run(program, args, **kwargs):
            calls.append(kwargs)
            return subprocess.CompletedProcess([program, *args], 0, stdout="", stderr="")

        monkeypatch.setattr(_probe, "_run", fake_run)
        figure = tmp_path / "fig.tex"
        figure.write_text(
            "\\begin{tikzpicture}\\node (a) {A};\\end{tikzpicture}\n", encoding="utf-8"
        )

        tikz.node_boxes(figure)

        assert calls[0]["env"]["A_MARKER_ONLY_THE_HOST_SETS"] == "yes"


@pytest.mark.usefixtures("programs_on_path")
class TestProbeTexHardening:
    def _run(self, tmp_path, monkeypatch):
        calls = []

        def fake_run(program, args, **kwargs):
            calls.append(([program, *args], kwargs))
            return subprocess.CompletedProcess([program, *args], 0, stdout="", stderr="")

        monkeypatch.setattr(_probe, "_run", fake_run)
        figure = tmp_path / "fig.tex"
        figure.write_text(
            "\\begin{tikzpicture}\\node (a) {A};\\end{tikzpicture}\n", encoding="utf-8"
        )
        tikz.node_boxes(figure)
        assert len(calls) == 1
        return calls[0]

    def test_shell_escape_is_off(self, tmp_path, monkeypatch):
        cmd, _ = self._run(tmp_path, monkeypatch)
        assert "-no-shell-escape" in cmd

    def test_it_compiles_with_lualatex_as_the_pdf_render_does(self, tmp_path, monkeypatch):
        cmd, _ = self._run(tmp_path, monkeypatch)
        assert Path(cmd[0]).name == "lualatex"

    def test_reads_are_paranoid_even_if_the_host_says_otherwise(self, tmp_path, monkeypatch):
        monkeypatch.setenv("openin_any", "a")
        _, kwargs = self._run(tmp_path, monkeypatch)
        assert kwargs["env"]["openin_any"] == "r"

    def test_it_loads_the_same_read_fence_as_the_pdf_render(self, tmp_path, monkeypatch):
        cmd, _ = self._run(tmp_path, monkeypatch)
        assert f"--lua={tex_engine.READ_FENCE}" in cmd

    def test_the_compile_has_a_time_limit(self, tmp_path, monkeypatch):
        _, kwargs = self._run(tmp_path, monkeypatch)
        assert kwargs["timeout"] == tex_engine.FIGURE_TIMEOUT

    def test_a_figure_that_does_not_finish_compiling_is_reported_as_failed(
        self, tmp_path, monkeypatch
    ):
        def fake_run(program, args, **kwargs):
            raise subprocess.TimeoutExpired(program, kwargs["timeout"])

        monkeypatch.setattr(_probe, "_run", fake_run)
        figure = tmp_path / "fig.tex"
        figure.write_text(
            "\\begin{tikzpicture}\\node (a) {A};\\end{tikzpicture}\n", encoding="utf-8"
        )
        with pytest.raises(tikz.FigureCompileError, match="did not finish in 300 seconds"):
            tikz.node_boxes(figure)


@pytest.mark.slow
@needs_tikz
class TestProbeAgainstRealLualatex:
    def test_cgbox_lines_parse_into_boxes(self, tmp_path):
        figure = tmp_path / "fig.tex"
        figure.write_text(
            "\\begin{tikzpicture}\n"
            "\\node (a) at (0,0) {A};\n"
            "\\node (b) at (3,0) {B};\n"
            "\\end{tikzpicture}\n",
            encoding="utf-8",
        )

        boxes = tikz.node_boxes(figure)

        assert set(boxes) >= {"a", "b"}
        for name in ("a", "b"):
            x1, y1, x2, y2 = boxes[name]
            assert x1 < x2 and y1 < y2, f"{name} has a degenerate box"

    def test_a_circle_is_measured_at_its_diameter(self, tmp_path):
        figure = tmp_path / "fig.tex"
        figure.write_text(
            "\\begin{tikzpicture}\n"
            "\\node[circle,draw,minimum size=2cm,inner sep=0pt] (c) at (0,0) {};\n"
            "\\end{tikzpicture}\n",
            encoding="utf-8",
        )

        x1, y1, x2, y2 = tikz.node_boxes(figure)["c"]

        two_cm = 2 * 72.27 / 2.54
        assert x2 - x1 == pytest.approx(two_cm, abs=1.0)
        assert y2 - y1 == pytest.approx(two_cm, abs=1.0)

    def test_the_picture_bounding_box_is_reported_too(self, tmp_path):
        figure = tmp_path / "fig.tex"
        figure.write_text(
            "\\begin{tikzpicture}\n\\node (a) at (0,0) {A};\n\\end{tikzpicture}\n",
            encoding="utf-8",
        )

        boxes = tikz.node_boxes(figure)

        assert tikz.BBOX_NAME in boxes

    def test_a_figure_defining_a_node_macro_compiles_and_is_measured(self, tmp_path):
        figure = tmp_path / "fig.tex"
        figure.write_text(
            "\\providecommand{\\cgtestmark}[1]{\\node (#1) at (0,1) {#1};}\n"
            "\\begin{tikzpicture}\n"
            "\\node (a) at (0,0) {A};\n"
            "\\cgtestmark{m}\n"
            "\\end{tikzpicture}\n",
            encoding="utf-8",
        )

        boxes = tikz.node_boxes(figure)

        assert set(boxes) == {"a", tikz.BBOX_NAME}

    def test_compiling_does_not_litter_beside_the_figure(self, tmp_path):
        figure = tmp_path / "fig.tex"
        figure.write_text(
            "\\begin{tikzpicture}\\node (a) {A};\\end{tikzpicture}\n", encoding="utf-8"
        )

        tikz.node_boxes(figure)

        assert sorted(p.name for p in tmp_path.iterdir()) == ["fig.tex"]

    def test_a_label_only_unicode_fonts_set_is_measured(self, tmp_path):
        figure = tmp_path / "fig.tex"
        figure.write_text(
            "\\begin{tikzpicture}\\node (a) {x \u2264 y, \u03b1};\\end{tikzpicture}\n",
            encoding="utf-8",
        )

        assert "a" in tikz.node_boxes(figure)

    def test_a_figure_that_does_not_compile_raises_rather_than_returning_junk(self, tmp_path):
        figure = tmp_path / "broken.tex"
        figure.write_text("\\begin{tikzpicture}\n\\node (a) {\n", encoding="utf-8")

        with pytest.raises(tikz.FigureCompileError):
            tikz.node_boxes(figure)

    def test_a_figure_whose_tex_loops_is_stopped_at_the_limit(self, tmp_path, monkeypatch):
        monkeypatch.setattr(tex_engine, "FIGURE_TIMEOUT", 5)
        figure = tmp_path / "loops.tex"
        figure.write_text(
            "\\begin{tikzpicture}\\node (a) {A};\\loop\\iftrue\\repeat\\end{tikzpicture}\n",
            encoding="utf-8",
        )

        with pytest.raises(tikz.FigureCompileError, match="did not finish in 5 seconds"):
            tikz.node_boxes(figure)


class TestCompileErrorDetail:
    def test_it_reports_the_first_tex_error_line(self):
        log = "This is pdfTeX\n! Undefined control sequence.\n! Emergency stop.\n"

        assert tikz._probe.compile_error_detail(log) == "! Undefined control sequence."

    def test_a_failure_with_no_error_line_still_says_something(self):
        assert "without reporting" in tikz._probe.compile_error_detail("")


class TestBoxedScaffold:
    SOURCE = (
        "\\usetikzlibrary{positioning,fit}%\n\\begin{tikzpicture}\\node (a) {A};\\end{tikzpicture}"
    )

    def test_the_default_scaffold_neither_preloads_nor_boxes(self):
        scaffold = tikz.scaffold(self.SOURCE, ["a"])

        preamble = scaffold.split("\\begin{document}")[0]
        assert "\\usetikzlibrary" not in preamble
        assert "CGWIDTH" not in scaffold and "cgfigbox" not in scaffold

    def test_a_boxed_scaffold_preloads_the_figures_own_libraries(self):
        scaffold = tikz.scaffold(self.SOURCE, ["a"], boxed=True)

        preamble = scaffold.split("\\begin{document}")[0]
        assert "\\usepackage{tikz}\n\\usetikzlibrary{positioning,fit}\n" in preamble

    def test_a_boxed_scaffold_of_a_figure_loading_nothing_loads_nothing(self):
        scaffold = tikz.scaffold("\\node (a) {A};", ["a"], boxed=True)

        assert "\\usetikzlibrary" not in scaffold

    def test_a_boxed_scaffold_reports_the_box_width_and_ships_the_box(self):
        scaffold = tikz.scaffold(self.SOURCE, ["a"], boxed=True)

        body = scaffold.split("\\begin{document}")[1]
        assert (
            body.index("\\setbox\\cgfigbox=\\hbox") < body.index("CGWIDTH") < body.index("\\usebox")
        )

    def test_the_box_width_parses_back(self):
        assert _probe.parse_input_width("x\nCGWIDTH 307.25pt\ny\n") == 307.25

    def test_a_log_without_a_box_width_has_none(self):
        assert _probe.parse_input_width("CGBOX a 0pt 0pt 1pt 1pt\n") is None


@pytest.mark.slow
@needs_tikz
class TestPanelsAgainstRealLualatex:
    @pytest.mark.parametrize(
        ("fixture", "overlapping"),
        [("two-pictures", []), ("panel-overlap", [("a", "c")]), ("reused-names", [("a", "b")])],
    )
    def test_overlaps_are_found_inside_a_panel_and_never_across(self, fixture, overlapping):
        result = tikz.check_figure(FIGURE_CHECK_FIXTURES / f"{fixture}.tex", "")

        assert result.overlapping == overlapping

    def test_a_panel_higher_than_the_next_does_not_protrude(self):
        result = tikz.check_figure(FIGURE_CHECK_FIXTURES / "panel-below.tex", "")

        assert result.protruding is False
        assert result.overlapping == []

    def test_a_picture_inside_a_node_raises_no_false_finding(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(
            "\\begin{tikzpicture}\n"
            "\\node[draw] (a) at (0,0) {A};\n"
            "\\node[draw] (n) at (3,0) {\\begin{tikzpicture}"
            "\\node[draw] (i) at (0,0) {I};\\end{tikzpicture}};\n"
            "\\end{tikzpicture}%\n",
            encoding="utf-8",
        )

        result = tikz.check_figure(path, "")

        assert result.failed is None and result.unmeasured == []
        assert (result.overlapping, result.protruding) == ([], False)


def test_a_figure_with_no_picture_names_no_picture():
    built = tikz.scaffold("\\tikz \\node (a) {A};%\n", ["a"])

    assert "CGPIC" not in built and "CGBOX a" in built
