import pytest

from chitragupta.core.review import figure_layout
from chitragupta.core.review.figure_layout._drawn import parse_drawn
from chitragupta.core.review.figure_layout._paint import Paint, TextRun
from tests.conftest import needs_tikz


def _log(*lines: str) -> str:
    return "\n".join(lines) + "\n"


class TestParse:
    def test_a_straight_line_parses_with_its_tips(self):
        drawn = parse_drawn(
            _log(
                "CGPATH 1 E 0 1 draw,",
                "CGSEG 1 M 0.0 0.0",
                "CGSEG 1 L 10.0 0.0",
            )
        )

        (line,) = drawn.lines
        assert line.points == ((0.0, 0.0), (10.0, 0.0))
        assert (line.start_tip, line.end_tip, line.curved) == (False, True, False)

    def test_a_lines_width_and_heads_are_read(self):
        drawn = parse_drawn(
            _log(
                "CGPATH 1 E 1 1 draw,",
                "CGLW 1 0.85pt",
                "CGSEG 1 M 0.0 0.0",
                "CGSEG 1 L 10.0 0.0",
                "CGTIP 1 1 0.0 0.0",
                "CGTIP 1 1 2.0 1.0",
                "CGTIP 1 2 10.0 0.0",
                "CGTIP 1 2 8.0 1.0",
            )
        )

        (line,) = drawn.lines
        assert line.width == 0.85
        assert line.heads == (((0.0, 0.0), (2.0, 1.0)), ((10.0, 0.0), (8.0, 1.0)))

    def test_heads_go_only_to_the_subpath_that_carries_the_tip(self):
        drawn = parse_drawn(
            _log(
                "CGPATH 1 E 0 1 draw,",
                "CGSEG 1 M 0.0 0.0",
                "CGSEG 1 L 10.0 0.0",
                "CGSEG 1 M 0.0 5.0",
                "CGSEG 1 L 10.0 5.0",
                "CGTIP 1 1 10.0 5.0",
                "CGTIP 1 1 8.0 6.0",
            )
        )

        first, last = drawn.lines
        assert first.heads == () and last.heads == (((10.0, 5.0), (8.0, 6.0)),)

    def test_a_curve_is_flattened_and_marked_curved(self):
        drawn = parse_drawn(
            _log(
                "CGPATH 1 E 0 0 draw,",
                "CGSEG 1 M 0.0 0.0",
                "CGSEG 1 C 0.0 10.0",
                "CGSEG 1 C 10.0 10.0",
                "CGSEG 1 C 10.0 0.0",
            )
        )

        (line,) = drawn.lines
        assert line.curved
        assert line.points[0] == (0.0, 0.0) and line.points[-1] == (10.0, 0.0)
        assert len(line.points) > 4
        assert max(y for _, y in line.points) == pytest.approx(7.5)

    def test_a_node_frame_is_not_a_line(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/a",
                "CGPATH 1 N 0 0 fill,draw,",
                "CGSEG 1 R -5.0 -5.0",
                "CGSEG 1 S 10.0 10.0",
            )
        )

        assert drawn.lines == []

    def test_a_rectangle_in_a_drawn_path_is_not_a_line(self):
        drawn = parse_drawn(
            _log("CGPATH 1 E 0 0 draw,", "CGSEG 1 R 0.0 0.0", "CGSEG 1 S 10.0 10.0")
        )

        assert drawn.lines == []

    def test_a_path_that_is_not_stroked_is_not_a_line(self):
        drawn = parse_drawn(_log("CGPATH 1 E 0 0 fill,", "CGSEG 1 M 0.0 0.0", "CGSEG 1 L 10.0 0.0"))

        assert drawn.lines == []

    def test_each_subpath_is_its_own_line_with_the_tips_at_the_ends(self):
        drawn = parse_drawn(
            _log(
                "CGPATH 1 E 1 1 draw,",
                "CGSEG 1 M 0.0 0.0",
                "CGSEG 1 L 10.0 0.0",
                "CGSEG 1 M 0.0 5.0",
                "CGSEG 1 L 10.0 5.0",
            )
        )

        first, last = drawn.lines
        assert (first.start_tip, first.end_tip) == (True, False)
        assert (last.start_tip, last.end_tip) == (False, True)

    def test_a_closed_path_returns_to_its_start(self):
        drawn = parse_drawn(
            _log(
                "CGPATH 1 E 0 0 draw,",
                "CGSEG 1 M 0.0 0.0",
                "CGSEG 1 L 10.0 0.0",
                "CGSEG 1 L 10.0 10.0",
                "CGSEG 1 Z 0.0 0.0",
            )
        )

        assert drawn.lines[0].points[-1] == (0.0, 0.0)

    def test_nodes_logged_before_a_path_are_its_labels(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 10.0pt 5.0pt 1.0pt rectangle/cgu-1",
                "CGPATH 1 N 0 0 fill,",
                "CGPATH 2 E 0 1 draw,",
                "CGSEG 2 M 0.0 0.0",
                "CGSEG 2 L 40.0 0.0",
            )
        )

        assert drawn.lines[0].labels == ("cgu-1",)

    def test_a_standalone_node_is_no_ones_label(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 10.0pt 5.0pt 1.0pt rectangle/a",
                "CGPATH 1 E 0 0 ",
                "CGPATH 2 E 0 1 draw,",
                "CGSEG 2 M 0.0 0.0",
                "CGSEG 2 L 40.0 0.0",
            )
        )

        assert drawn.lines[0].labels == ()

    def test_a_text_box_comes_from_the_text_anchor(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 20.0pt 6.0pt 2.0pt rectangle/cgu-1",
                "CGNB -3.0 -5.0 23.0 9.0 0.0 0.0 0.0 0.0 cgu-1",
            )
        )

        node = drawn.nodes["cgu-1"]
        assert node.shape == "rectangle"
        assert node.box == (-3.0, -5.0, 23.0, 9.0)
        assert node.text_box == (0.0, -2.0, 20.0, 6.0)

    def test_a_shape_with_no_text_anchor_has_no_text_box(self):
        drawn = parse_drawn(
            _log("CGNODE 0.0pt 0.0pt 0.0pt coordinate/p", "CGNB 1.0 2.0 1.0 2.0 - - 0.0 0.0 p")
        )

        assert drawn.nodes["p"].text_box is None

    @pytest.mark.parametrize(
        ("turn", "text_box"),
        [("1.0 -1.0", (-6.0, 0.0, 2.0, 20.0)), ("-1.0 1.0", (-2.0, -20.0, 6.0, 0.0))],
    )
    def test_a_quarter_turned_text_box_is_turned_about_its_anchor(self, turn, text_box):
        drawn = parse_drawn(
            _log(
                "CGNODE 20.0pt 6.0pt 2.0pt rectangle/e3-n",
                f"CGNB -7.0 -1.0 3.0 21.0 0.0 0.0 {turn} e3-n",
            )
        )

        node = drawn.nodes["e3-n"]
        assert node.rotated is False
        assert node.text_box == text_box

    @pytest.mark.parametrize("turn", ["0.70711 -0.70711", "2.0 -2.0"])
    def test_a_slanted_or_scaled_turn_is_still_set_aside(self, turn):
        drawn = parse_drawn(
            _log("CGNODE 20.0pt 6.0pt 2.0pt rectangle/t", f"CGNB 0 0 10 10 0.0 0.0 {turn} t")
        )

        assert drawn.nodes["t"].rotated is True

    def test_no_hook_lines_is_none(self):
        assert parse_drawn("CGBOX a 0.0pt 0.0pt 1.0pt 1.0pt\n") is None


class TestScaffold:
    def test_the_boxed_probe_carries_the_hook(self):
        scaffold = figure_layout.scaffold("\\node (a) {A};", ["a"], boxed=True)

        assert "\\cgdumpnodes" in scaffold
        assert "\\let\\cgoldusepath\\pgfusepath" in scaffold

    def test_the_unboxed_probe_carries_no_hook(self):
        scaffold = figure_layout.scaffold("\\node (a) {A};", ["a"])

        assert "\\cgdumpnodes" not in scaffold
        assert "cgoldusepath" not in scaffold


class TestColours:
    def test_a_line_carries_what_it_was_stroked_in(self):
        drawn = parse_drawn(
            _log(
                "CGPAINT 1 0.3,0.7,0.9 0,0,0 cgAux|",
                "CGPATH 1 E 0 1 draw,",
                "CGSEG 1 M 0.0 0.0",
                "CGSEG 1 L 10.0 0.0",
            )
        )

        (line,) = drawn.lines
        assert line.stroke == Paint((0.3, 0.7, 0.9), "cgAux")

    def test_a_frame_gives_its_node_both_colours(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/a",
                "CGPAINT 1 0.3,0.7,0.9 0.9,0.9,0.9 cgAux|cgAux!10",
                "CGPATH 1 N 0 0 fill,draw,",
                "CGNB 0 0 10 10 - - 0 0 a",
            )
        )

        node = drawn.nodes["a"]
        assert node.stroke == Paint((0.3, 0.7, 0.9), "cgAux")
        assert node.fill == Paint((0.9, 0.9, 0.9), "cgAux!10")

    def test_the_last_painted_node_path_is_the_frame(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/a",
                "CGPAINT 1 0.2,0.2,0.2 0.2,0.2,0.2 cgFlowLine|cgFlow!7",
                "CGPATH 1 N 0 0 fill",
                "CGPAINT 2 0,0.4,0.7 0.9,0.96,0.98 cgFlowLine|cgFlow!7",
                "CGPATH 2 N 0 0 fill,draw,",
                "CGNB 0 0 10 10 - - 0 0 a",
            )
        )

        assert drawn.nodes["a"].fill.colour == (0.9, 0.96, 0.98)

    def test_a_frame_only_drawn_has_no_fill(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/a",
                "CGPAINT 1 0,0,0 0,0,0 |",
                "CGPATH 1 N 0 0 draw,",
                "CGNB 0 0 10 10 - - 0 0 a",
            )
        )

        node = drawn.nodes["a"]
        assert (node.stroke, node.fill) == (Paint((0.0, 0.0, 0.0), ""), None)

    def test_a_frame_only_filled_has_no_stroke(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/a",
                "CGPAINT 1 0,0,0 1,1,1 |white",
                "CGPATH 1 N 0 0 fill,",
                "CGNB 0 0 10 10 - - 0 0 a",
            )
        )

        assert drawn.nodes["a"].stroke is None

    def test_an_unframed_node_has_no_colours(self):
        drawn = parse_drawn(
            _log("CGNODE 0.0pt 0.0pt 0.0pt rectangle/a", "CGNB 0 0 10 10 - - 0 0 a")
        )

        assert (drawn.nodes["a"].stroke, drawn.nodes["a"].fill) == (None, None)

    def test_a_log_without_paint_leaves_a_frame_uncoloured(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/a",
                "CGPATH 1 N 0 0 fill,draw,",
                "CGNB 0 0 10 10 - - 0 0 a",
            )
        )

        assert drawn.nodes["a"].fill is None and drawn.nodes["a"].framed

    def test_text_runs_and_the_text_key_reach_their_node(self):
        drawn = parse_drawn(
            _log(
                "CGTEXT 0.1,0.1,0.1 12.00 1 0 12 data store",
                "CGTEXT 0.4,0.4,0.4 8.40 0 1 9 data store",
                "CGTEXTCOLOR cgInk|data store",
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/data store",
                "CGNB 0 0 10 10 - - 0 0 data store",
            )
        )

        node = drawn.nodes["data store"]
        assert node.runs == (
            TextRun((0.1, 0.1, 0.1), 12.0, True, 12),
            TextRun((0.4, 0.4, 0.4), 8.4, False, 9, math=True),
        )
        assert node.text_written == "cgInk"


@pytest.mark.slow
@needs_tikz
class TestAgainstRealLualatex:
    def test_the_boxed_probe_reports_drawn_lines(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(
            "\\begin{tikzpicture}\n"
            "\\node[draw] (a) at (0,0) {A};\n"
            "\\node[draw] (b) at (3,2) {B};\n"
            "\\draw[->] (a.north) |- node[above,pos=0.75] {go} (b.west);\n"
            "\\end{tikzpicture}%\n",
            encoding="utf-8",
        )

        drawn = figure_layout.check_figure(path, "", boxed=True).drawn

        (line,) = drawn.lines
        a, b = drawn.nodes["a"].box, drawn.nodes["b"].box
        assert line.points[0] == pytest.approx(((a[0] + a[2]) / 2, a[3]), abs=0.01)
        assert line.points[-1] == pytest.approx((b[0], (b[1] + b[3]) / 2), abs=0.01)
        assert len(line.points) == 3 and line.end_tip and not line.start_tip
        (label,) = line.labels
        assert drawn.nodes[label].text_box is not None

    def test_a_lines_width_and_arrowhead_outline_come_back(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(
            "\\usetikzlibrary{arrows.meta}%\n"
            "\\begin{tikzpicture}\n"
            "\\node[draw] (a) at (0,0) {A};\n"
            "\\node[draw] (b) at (3,0) {B};\n"
            "\\draw[line width=0.85pt, -{Latex[length=2.6mm, width=2.1mm]}] (a) -- (b);\n"
            "\\end{tikzpicture}%\n",
            encoding="utf-8",
        )

        (line,) = figure_layout.check_figure(path, "", boxed=True).drawn.lines

        assert line.width == pytest.approx(0.85)
        (head,) = line.heads
        ys = [y for _, y in head]
        assert max(ys) - min(ys) == pytest.approx(2.1 * 72.27 / 25.4, abs=0.05)

    def test_a_loop_drawn_edge_is_reported_once_per_pass(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(
            "\\begin{tikzpicture}\n"
            "\\foreach \\i in {1,2,3} {\n"
            "  \\node[draw] (s\\i) at (\\i*2,0) {S};\n"
            "  \\node[draw] (t\\i) at (\\i*2,-2) {T};\n"
            "  \\draw[->] (s\\i) -- (t\\i);\n"
            "}\n"
            "\\end{tikzpicture}%\n",
            encoding="utf-8",
        )

        drawn = figure_layout.check_figure(path, "", boxed=True).drawn

        assert len(drawn.lines) == 3
        assert {"s1", "s2", "s3", "t1", "t2", "t3"} <= set(drawn.nodes)

    def test_review_figures_compile_reports_no_drawn_lines(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(
            "\\begin{tikzpicture}\\node (a) {A};\\end{tikzpicture}%\n", encoding="utf-8"
        )

        assert figure_layout.check_figure(path, "").drawn is None


class TestVisibilityAndRotation:
    def test_a_node_with_a_drawn_frame_is_framed(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/a",
                "CGPATH 1 N 0 0 draw,",
                "CGSEG 1 R 0.0 0.0",
                "CGSEG 1 S 10.0 10.0",
                "CGNB 0.0 0.0 10.0 10.0 - - 0.0 0.0 a",
            )
        )

        assert drawn.nodes["a"].framed

    def test_text_alone_is_not_a_frame(self):
        drawn = parse_drawn(
            _log("CGNODE 8.0pt 5.0pt 1.0pt rectangle/a", "CGNB 0.0 0.0 10.0 10.0 1.0 2.0 0.0 0.0 a")
        )

        assert not drawn.nodes["a"].framed

    def test_a_fit_node_with_no_frame_is_unframed(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/zone",
                "CGPATH 1 N 0 0 ",
                "CGNB 0.0 0.0 90.0 30.0 - - 0.0 0.0 zone",
            )
        )

        assert not drawn.nodes["zone"].framed

    def test_a_frame_belongs_only_to_the_node_it_was_drawn_for(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/a",
                "CGPATH 1 N 0 0 fill,",
                "CGPATH 2 E 0 0 ",
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/b",
                "CGNB 0.0 0.0 1.0 1.0 - - 0.0 0.0 a",
                "CGNB 0.0 0.0 1.0 1.0 - - 0.0 0.0 b",
            )
        )

        assert drawn.nodes["a"].framed and not drawn.nodes["b"].framed

    def test_a_turned_node_is_rotated(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 8.0pt 5.0pt 1.0pt rectangle/t",
                "CGNB 0.0 0.0 1.0 1.0 0.0 0.0 0.70711 -0.70711 t",
            )
        )

        assert drawn.nodes["t"].rotated


@pytest.mark.slow
@needs_tikz
class TestVisibilityAndRotationAgainstRealLualatex:
    def test_a_sloped_tag_is_rotated_and_a_bare_fit_is_unframed(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(
            "\\usetikzlibrary{fit}%\n"
            "\\begin{tikzpicture}\n"
            "\\node[draw] (a) at (0,0) {A};\n"
            "\\node[draw] (b) at (3,2) {B};\n"
            "\\draw (a) -- node[sloped,above] {up} (b);\n"
            "\\node[fit=(a)(b),draw=none] (group) {};\n"
            "\\end{tikzpicture}%\n",
            encoding="utf-8",
        )

        drawn = figure_layout.check_figure(path, "", boxed=True).drawn

        (tag,) = drawn.lines[0].labels
        assert drawn.nodes[tag].rotated and not drawn.nodes["a"].rotated
        assert drawn.nodes["a"].framed and not drawn.nodes["group"].framed


class TestNamesWithSpaces:
    def test_a_shape_name_with_a_space_parses(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 8.0pt 5.0pt 1.0pt circle split/a",
                "CGNB 0.0 0.0 10.0 10.0 1.0 2.0 0.0 0.0 a",
            )
        )

        assert drawn.nodes["a"].shape == "circle split"

    def test_a_node_name_with_a_space_parses(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 8.0pt 5.0pt 1.0pt rectangle/data store",
                "CGNB 0.0 0.0 10.0 10.0 - - 0.0 0.0 data store",
            )
        )

        assert drawn.nodes["data store"].box == (0.0, 0.0, 10.0, 10.0)


@pytest.mark.slow
@needs_tikz
def test_spaced_shape_and_node_names_compile_and_measure(tmp_path):
    path = tmp_path / "fig.tex"
    path.write_text(
        "\\usetikzlibrary{shapes.multipart,shapes.geometric}%\n"
        "\\begin{tikzpicture}\n"
        "\\node[draw,circle split] (a) at (0,0) {A \\nodepart{lower} B};\n"
        "\\node[draw,regular polygon,regular polygon sides=5] (p) at (3,0) {P};\n"
        "\\node[draw] (data store) at (6,0) {D};\n"
        "\\draw[->] (a) -- (p);\n"
        "\\draw[->] (p) -- (data store);\n"
        "\\end{tikzpicture}%\n",
        encoding="utf-8",
    )

    drawn = figure_layout.check_figure(path, "", boxed=True).drawn

    assert drawn.nodes["a"].shape == "circle split"
    assert drawn.nodes["p"].shape == "regular polygon"
    assert "data store" in drawn.nodes and len(drawn.lines) == 2

    def test_the_probe_reports_colours_as_xcolor_resolves_them(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(
            "\\definecolor{hot}{HTML}{D55E00}%\n"
            "\\newcommand{\\warm}[1]{\\textcolor{hot}{#1}}%\n"
            "\\begin{tikzpicture}\n"
            "\\node[fill=hot!10, text=hot, draw=blue] (a) at (0,0) {ab};\n"
            "\\node[draw, red] (b) at (3,0) {x \\warm{yz} \\textbf{w}};\n"
            "\\draw[->, draw=hot] (a) -- (b);\n"
            "\\end{tikzpicture}%\n",
            encoding="utf-8",
        )

        drawn = figure_layout.check_figure(path, "", boxed=True).drawn

        a, b = drawn.nodes["a"], drawn.nodes["b"]
        assert a.fill.written == "hot!10"
        assert a.fill.colour == pytest.approx((0.98353, 0.93686, 0.9), abs=1e-3)
        assert (a.stroke.colour, a.text_written) == ((0.0, 0.0, 1.0), "hot")
        assert [run.colour for run in a.runs] == [pytest.approx((0.8353, 0.36864, 0.0), abs=1e-3)]
        assert b.stroke.colour == (1.0, 0.0, 0.0) and b.fill is None
        hot = [run for run in b.runs if run.colour[1] > 0.3 and run.colour[0] < 0.9]
        assert [(run.glyphs, run.bold) for run in hot] == [(2, False)]
        assert any(run.bold and run.colour == (1.0, 0.0, 0.0) for run in b.runs)
        assert {run.size_pt for run in b.runs} == {12.0}
        (line,) = drawn.lines
        assert line.stroke.written == "hot"


def _sizes(tmp_path, body):
    path = tmp_path / "fig.tex"
    path.write_text(
        "\\usetikzlibrary{calc}%\n\\begin{tikzpicture}\n" + body + "\n\\end{tikzpicture}%\n",
        encoding="utf-8",
    )
    drawn = figure_layout.check_figure(path, "", boxed=True).drawn
    return sorted({run.size_pt for run in drawn.nodes["a"].runs})


@pytest.mark.slow
@needs_tikz
class TestPrintedSizeAgainstRealLualatex:
    @pytest.mark.parametrize(
        ("body", "scales"),
        [
            ("\\node (a) {Alpha};", [1.0]),
            ("\\node[scale=0.5] (a) {Alpha};", [0.5]),
            ("\\node[transform shape, scale=0.5] (a) {Alpha};", [0.5]),
            ("\\begin{scope}[scale=0.5, transform shape]\\node (a) {Alpha};\\end{scope}", [0.5]),
            ("\\begin{scope}[scale=0.5]\\node (a) {Alpha};\\end{scope}", [1.0]),
            ("\\node[rotate=90] (a) {Alpha};", [1.0]),
            ("\\node[xscale=0.5] (a) {Alpha};", [1.0]),
            ("\\node (a) {\\scalebox{0.5}{Alpha}};", [0.5]),
            ("\\node (a) {\\scalebox{1}[0.5]{Alpha}};", [0.5]),
            ("\\node (a) {\\rotatebox{90}{Alpha}};", [1.0]),
            ("\\node[scale=0.5] (a) {\\scalebox{0.5}{Alpha}};", [0.25]),
            ("\\node (a) {\\scalebox{0.5}{Al} pha};", [0.5, 1.0]),
        ],
    )
    def test_text_is_measured_at_the_size_it_prints(self, tmp_path, body, scales):
        plain = _sizes(tmp_path, "\\node (a) {Alpha};")[0]

        assert _sizes(tmp_path, body) == pytest.approx([plain * s for s in scales], abs=0.02)

    def test_a_resized_box_is_measured_smaller(self, tmp_path):
        plain = _sizes(tmp_path, "\\node (a) {Alpha};")[0]

        assert _sizes(tmp_path, "\\node (a) {\\resizebox{4mm}{!}{Alpha beta}};")[0] < plain / 2


class TestPanels:
    def test_each_block_of_the_log_is_a_panel_with_its_own_nodes_and_lines(self):
        drawn = parse_drawn(
            _log(
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/a",
                "CGPATH 1 E 0 1 draw,",
                "CGPP 1 pgfid1",
                "CGSEG 1 M 0.0 0.0",
                "CGSEG 1 L 10.0 0.0",
                "CGPIC pgfid1",
                "CGNB 0 0 10 10 - - 0 0 a",
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/a",
                "CGPATH 2 E 0 1 draw,",
                "CGPP 2 pgfid2",
                "CGSEG 2 M 0.0 5.0",
                "CGSEG 2 L 10.0 5.0",
                "CGPIC pgfid2",
                "CGNB 20 0 30 10 - - 0 0 a",
            )
        )

        first, second = drawn.panels
        assert first.nodes["a"].box == (0.0, 0.0, 10.0, 10.0)
        assert second.nodes["a"].box == (20.0, 0.0, 30.0, 10.0)
        assert [line.index for line in first.lines] == [1]
        assert [line.index for line in second.lines] == [2]

    def test_a_log_without_picture_lines_has_no_panels(self):
        drawn = parse_drawn(
            _log(
                "CGPATH 1 E 0 1 draw,",
                "CGSEG 1 M 0.0 0.0",
                "CGSEG 1 L 10.0 0.0",
                "CGNB 0 0 10 10 - - 0 0 a",
            )
        )

        assert drawn.panels == []
        assert list(drawn.nodes) == ["a"] and len(drawn.lines) == 1

    def test_a_single_block_is_no_split(self):
        drawn = parse_drawn(_log("CGPIC pgfid1", "CGNB 0 0 10 10 - - 0 0 a"))

        assert drawn.panels == []

    def test_a_line_of_a_picture_with_no_block_is_in_no_panel(self):
        drawn = parse_drawn(
            _log(
                "CGPATH 1 E 0 1 draw,",
                "CGPP 1 pgfid2",
                "CGSEG 1 M 0.0 0.0",
                "CGSEG 1 L 10.0 0.0",
                "CGPIC pgfid1",
                "CGNB 0 0 10 10 - - 0 0 a",
                "CGPIC pgfid3",
                "CGNB 0 0 10 10 - - 0 0 b",
            )
        )

        assert [panel.lines for panel in drawn.panels] == [[], []]
        assert len(drawn.lines) == 1

    def test_a_reused_name_takes_only_its_own_text_and_frame(self):
        drawn = parse_drawn(
            _log(
                "CGTEXT 0.1,0.1,0.1 12.00 1 0 3 a",
                "CGTEXTCOLOR cgInk|a",
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/a",
                "CGPAINT 1 0,0,0 1,1,1 |",
                "CGPATH 1 N 0 0 draw,",
                "CGPIC pgfid1",
                "CGNB 0 0 10 10 - - 0 0 a",
                "CGTEXT 0.4,0.4,0.4 8.40 0 0 5 a",
                "CGNODE 0.0pt 0.0pt 0.0pt rectangle/a",
                "CGPIC pgfid2",
                "CGNB 0 0 10 10 - - 0 0 a",
            )
        )

        first, second = drawn.panels
        assert first.nodes["a"].framed and first.nodes["a"].text_written == "cgInk"
        assert second.nodes["a"].runs == (TextRun((0.4, 0.4, 0.4), 8.4, False, 5),)
        assert not second.nodes["a"].framed and second.nodes["a"].text_written == ""


@pytest.mark.slow
@needs_tikz
class TestPanelsAgainstRealLualatex:
    def test_two_pictures_reusing_names_come_back_as_two_panels(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(
            "\\begin{tikzpicture}\n"
            "\\node[draw] (a) at (0,0) {A};\n"
            "\\node[draw] (b) at (0.2,0.1) {B};\n"
            "\\end{tikzpicture}\\hspace{2em}%\n"
            "\\begin{tikzpicture}\n"
            "\\node[draw] (a) at (0,0) {A};\n"
            "\\node[draw] (b) at (3,0) {B};\n"
            "\\draw[->] (a) -- (b);\n"
            "\\end{tikzpicture}%\n",
            encoding="utf-8",
        )

        drawn = figure_layout.check_figure(path, "", boxed=True).drawn

        first, second = drawn.panels
        assert first.nodes["b"].box[0] < first.nodes["a"].box[2]
        assert second.nodes["b"].box[0] > second.nodes["a"].box[2]
        assert (len(first.lines), len(second.lines)) == (0, 1)

    def test_a_picture_inside_a_node_is_its_own_panel(self, tmp_path):
        path = tmp_path / "fig.tex"
        path.write_text(
            "\\begin{tikzpicture}\n"
            "\\node[draw] (a) at (0,0) {A};\n"
            "\\node[draw] (n) at (3,0) {\\begin{tikzpicture}"
            "\\node[draw] (i) at (0,0) {I};\\end{tikzpicture}};\n"
            "\\end{tikzpicture}%\n",
            encoding="utf-8",
        )

        drawn = figure_layout.check_figure(path, "", boxed=True).drawn

        inner, outer = drawn.panels
        assert set(inner.nodes) == {"i"}
        assert {"a", "n"} <= set(outer.nodes) and "i" not in outer.nodes
