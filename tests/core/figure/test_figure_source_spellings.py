import pytest

from chitragupta.core import page
from chitragupta.core.figure import _check, _house
from chitragupta.core.review.figure_layout import edge_list
from chitragupta.core.review.figure_layout._probe import Measurement, node_names
from chitragupta.core.review.figure_layout._source import (
    ambiguous_edges,
    overlong_nodes,
    stranded_arrowheads,
)
from chitragupta.core.review.figure_layout import _check_one
from chitragupta.core.review.figure_layout._check_one import _expand_loops
from tests.conftest import needs_tikz
from tests.figure_drawn_fixtures import drawn, node


class TestNameAfterAt:
    def test_both_orders_declare_a_name(self):
        source = (
            "\\node[draw] (a) at (0,0) {alpha};\n"
            "\\node[draw] at (0,-2) (b) {beta};\n"
            "\\node at (0,-4) (c) {gamma};\n"
        )

        assert node_names(source) == ["a", "b", "c"]

    def test_a_calc_position_is_not_the_name(self):
        source = "\\node[draw] at ($(a)!0.5!(b)$) (m) {mid};\n"

        assert node_names(source) == ["m"]

    def test_an_unnamed_node_at_a_position_declares_nothing(self):
        assert node_names("\\node[draw] at (a.east) {x};\n") == []

    def test_a_two_tier_labels_gloss_counts_toward_its_words(self):
        gloss = " ".join(["word"] * 14)

        assert overlong_nodes(f"\\node (a) {{\\cglab{{One two}}{{{gloss}}}}};\n") == [("a", 16)]

    def test_an_overlong_label_is_counted_after_at(self):
        words = " ".join(["word"] * 16)

        assert overlong_nodes(f"\\node at (0,0) (b) {{{words}}};\n") == [("b", 16)]


class TestTagText:
    def test_parentheses_in_a_tag_are_not_a_node(self):
        source = "\\draw[cgedge] (a) -- node[cgtag] {0.1 (repaired)} (b);\n"

        assert edge_list(source) == [("a", "b")]

    def test_a_semicolon_in_a_tag_does_not_end_the_path(self):
        source = (
            "\\draw[cgedge] (plant) -- node[cgtag, align=left]"
            " {physical events in;\\\\actions out} (twin);\n"
        )

        assert edge_list(source) == [("plant", "twin")]

    def test_a_named_node_on_the_path_is_still_ambiguous(self):
        source = "\\draw (a) -- node (l) {x (y); z} (b);\n"

        assert ambiguous_edges(source) == [("a", "l"), ("l", "b")]

    def test_an_escaped_brace_does_not_swallow_the_rest(self):
        source = "\\draw (a) -- node {x} (b) \\{ ;\n\\draw (c) -- (d);\n"

        assert edge_list(source) == [("a", "b"), ("c", "d")]

    def test_an_arrow_in_a_tag_is_not_a_head(self):
        source = "\\draw (0,0) -- node {a -> b} (1,0);\n\\draw[->] (1,0) -- (2,0);\n"

        assert stranded_arrowheads(source) == []


class TestHeadsFromStyles:
    def test_the_issues_reproduction_is_reported(self):
        source = r"\draw[cgedge] (a) -- (46,36); \draw[cgedge] (46,36) -- (b);"

        assert stranded_arrowheads(source) == ["46,36"]

    def test_a_style_the_figure_defines_is_read(self):
        source = (
            r"\tikzset{mine/.style={-{Stealth}}}"
            r"\draw[mine] (a) -- (1,2); \draw[mine] (1,2) -- (b);"
        )

        assert stranded_arrowheads(source) == ["1,2"]

    def test_bars_that_draw_their_own_start_head_are_not_stranded(self):
        source = (
            r"\tikzset{bar/.style={{Latex}-{Latex}}}"
            r"\draw[bar] (0,0) -- (5,0); \draw[bar] (5,0) -- (9,0);"
        )

        assert stranded_arrowheads(source) == []

    def test_shorten_alone_draws_no_head(self):
        source = r"\draw[shorten >=2pt] (a) -- (1,2); \draw[shorten >=2pt] (1,2) -- (b);"

        assert stranded_arrowheads(source) == []

    def test_a_braced_arrows_key_is_read(self):
        source = r"\draw[arrows={->}] (a) -- (1,2); \draw (1,2) -- (b);"

        assert stranded_arrowheads(source) == ["1,2"]

    def test_a_tip_with_bracketed_options_outside_braces_is_read(self):
        source = r"\draw[-Latex[length=2mm]] (a) -- (1,2); \draw (1,2) -- (b);"

        assert stranded_arrowheads(source) == ["1,2"]

    def test_a_headless_first_piece_is_not_stranded(self):
        source = r"\draw[cgedge, -] (a) -- (1,2); \draw[cgedge] (1,2) -- (b);"

        assert stranded_arrowheads(source) == []


class TestExpandLoops:
    LOGGED = drawn(
        [
            node("s1", (0, 0, 10, 10)),
            node("s2", (0, 20, 10, 30)),
            node("a", (20, 0, 30, 10)),
            node("cgu-1", (40, 0, 50, 10)),
            node("tikz@f@1", (60, 0, 70, 10)),
            node("sink", (80, 0, 80, 0), shape="coordinate"),
        ],
        [],
    )

    def test_a_loop_name_becomes_the_nodes_it_drew(self):
        boxes = {"a": (20.0, 0.0, 30.0, 10.0)}

        declared = _expand_loops(["s\\i", "a"], boxes, self.LOGGED)

        assert declared == ["s1", "s2", "a"]
        assert boxes["s2"] == (0.0, 20.0, 10.0, 30.0)

    def test_a_name_with_no_literal_part_is_left_as_declared(self):
        boxes = {}

        assert _expand_loops(["\\i", "a"], boxes, self.LOGGED) == ["\\i", "a"]
        assert boxes == {}

    def test_a_name_matching_nothing_drawn_is_left_as_declared(self):
        assert _expand_loops(["t\\i"], {}, self.LOGGED) == ["t\\i"]


@pytest.mark.slow
@needs_tikz
def test_loop_made_nodes_are_measured_from_what_tikz_drew(tmp_path):
    path = tmp_path / "fig.tex"
    path.write_text(
        "\\begin{tikzpicture}\n"
        "\\foreach \\i/\\t in {1/alpha,2/beta,3/gamma} {\n"
        "  \\node[draw] (s\\i) at (0,-2*\\i) {\\t};\n"
        "}\n"
        "\\draw[->] (s1) -- (s2);\n"
        "\\draw[->] (s2) -- (s3);\n"
        "\\end{tikzpicture}%\n",
        encoding="utf-8",
    )

    result = _check.check(path, page.ARTICLE.text_width_pt)

    assert "nothing-measurable" not in [f.rule for f in result.findings]
    [budget] = [f for f in result.advisory if f.rule == "budget-nodes"]
    assert budget.measurement.startswith("3 nodes")
    assert not [why for rule, why in result.not_measured if "no measured node" in why]


@pytest.mark.slow
@needs_tikz
def test_a_loop_name_with_no_literal_part_stays_unmeasured(tmp_path):
    path = tmp_path / "fig.tex"
    path.write_text(
        "\\begin{tikzpicture}\n"
        "\\node[draw] (a) at (3,0) {A};\n"
        "\\foreach \\i in {1,2} { \\node[draw] (\\i) at (0,-\\i) {\\i}; }\n"
        "\\end{tikzpicture}%\n",
        encoding="utf-8",
    )

    result = _check.check(path, page.ARTICLE.text_width_pt)

    [budget] = [f for f in result.advisory if f.rule == "budget-nodes"]
    assert budget.measurement.startswith("2 nodes")


TWENTY = " ".join(f"word{n}" for n in range(20))


class TestPathNodes:
    def test_a_path_node_declares_its_name(self):
        source = "\\path node[cgkey] (a) at (0,0) {A};\n\\draw node (b) at (4,0) {B};\n"

        assert node_names(source) == ["a", "b"]

    def test_a_node_after_an_edge_or_to_declares_its_name(self):
        source = "\\draw (0,0) edge node (t) {x} (1,0) to node (u) {y} (2,0);\n"

        assert node_names(source) == ["t", "u"]

    def test_node_inside_a_path_label_declares_nothing(self):
        source = "\\draw (a) -- node {a node (of sorts) here} (b);\n"

        assert node_names(source) == []

    def test_two_path_accents_are_a_focal_count(self):
        source = "\\path node[cgkey] (a) at (0,0) {A};\n\\path node[cgkey] (b) at (4,0) {B};\n"

        assert [(f.rule, f.measurement) for f in _house.source_rules(source)] == [
            ("focal-count", "2 accented nodes: a, b")
        ]

    def test_a_loop_accent_counts_each_node_it_drew(self):
        source = "\\foreach \\x in {0,3,6} { \\node[cgkey] (n\\x) at (\\x,0) {N}; }\n"
        logged = drawn(
            [node(f"n{i}", (i, 0, i + 1, 1)) for i in (0, 3, 6)] + [node("m", (9, 0, 10, 1))], []
        )

        assert [f.measurement for f in _house.source_rules(source, logged)] == [
            "3 accented nodes: n0, n3, n6"
        ]

    def test_a_loop_accent_with_nothing_drawn_counts_once(self):
        source = "\\foreach \\x in {0,3,6} { \\node[cgkey] (n\\x) at (\\x,0) {N}; }\n"

        assert _house.source_rules(source) == []


class TestUnnamedNodeWords:
    def test_an_unnamed_overlong_node_is_reported(self):
        assert overlong_nodes(f"\\node[cgbox] at (0,0) {{{TWENTY}}};\n") == [("(unnamed)", 20)]

    def test_an_overlong_path_node_is_reported_by_name(self):
        assert overlong_nodes(f"\\path node[cgbox] (z) at (0,0) {{{TWENTY}}};\n") == [("z", 20)]

    def test_a_node_whose_label_never_opens_declares_nothing(self):
        assert node_names("\\path node (a);\n\\node (b) {B};\n") == ["b"]

    def test_a_macro_definitions_label_is_not_counted(self):
        source = f"\\newcommand\\card[1]{{\\node {{#1 {TWENTY}}};}}\n"

        assert overlong_nodes(source) == []


class TestRelativeAndNamedJunctions:
    def test_a_relative_end_is_not_read_as_absolute(self):
        source = "\\draw[->] (5,0) -- +(2,0);\n\\draw (2,0) -- (3,0);\n"

        assert stranded_arrowheads(source) == []

    def test_a_relative_start_is_not_read_as_absolute(self):
        source = "\\draw[->] (0,0) -- (2,0);\n\\draw (5,0) ++(2,0) -- (3,0);\n"

        assert stranded_arrowheads(source) == []

    def test_a_head_at_a_named_coordinate_is_stranded(self):
        source = "\\coordinate (j) at (3,0);\n\\draw[->] (a) -- (j);\n\\draw (j) -- (b);\n"

        assert stranded_arrowheads(source) == ["j"]

    def test_a_coordinate_declared_on_a_path_is_a_junction(self):
        source = "\\path (3,0) coordinate (j);\n\\draw[->] (a) -- (j);\n\\draw (j) -- (b);\n"

        assert stranded_arrowheads(source) == ["j"]

    def test_a_head_at_a_named_node_is_still_not_stranded(self):
        source = "\\draw[->] (a) -- (j);\n\\draw (j) -- (b);\n"

        assert stranded_arrowheads(source) == []


@pytest.mark.slow
@needs_tikz
def test_path_nodes_are_measured(tmp_path):
    path = tmp_path / "fig.tex"
    path.write_text(
        "\\begin{tikzpicture}\n"
        "\\path node[draw] (a) at (0,0) {A};\n"
        "\\path node[draw] (b) at (3,0) {B};\n"
        "\\end{tikzpicture}%\n",
        encoding="utf-8",
    )

    result = _check.check(path, page.ARTICLE.text_width_pt)

    assert "nothing-measurable" not in [f.rule for f in result.findings]
    assert sorted(result.figure.declared) == ["a", "b"]


class TestCheckFigureWithoutTeX:
    def _checked(self, tmp_path, monkeypatch, measured):
        monkeypatch.setattr(_check_one, "measure", lambda path, boxed: measured)
        path = tmp_path / "fig.tex"
        path.write_text("\\node[draw] (s\\i) {S};\n\\node (a) {A};\n", encoding="utf-8")
        return _check_one.check_figure(path, "", boxed=True)

    def test_a_measure_with_nothing_drawn_leaves_the_declared_names_as_written(
        self, tmp_path, monkeypatch
    ):
        result = self._checked(tmp_path, monkeypatch, Measurement({"a": (0.0, 0.0, 1.0, 1.0)}))

        assert result.declared == ["s\\i", "a"]
        assert result.drawn is None

    def test_a_measure_with_drawn_nodes_expands_a_loop_name(self, tmp_path, monkeypatch):
        logged = drawn([node("s1", (0, 0, 1, 1)), node("a", (2, 0, 3, 1))], [])

        result = self._checked(tmp_path, monkeypatch, Measurement({}, 10.0, logged))

        assert result.declared == ["s1", "a"]
