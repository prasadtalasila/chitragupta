import pytest

from chitragupta.core import tikz


class TestNodeText:
    def test_a_thirty_word_node_is_reported(self):
        words = " ".join(f"word{n}" for n in range(30))
        source = f"\\begin{{tikzpicture}}\\node (a) {{{words}}};\\end{{tikzpicture}}"

        overlong = tikz.overlong_nodes(source)

        assert [name for name, _ in overlong] == ["a"]
        assert overlong[0][1] == 30

    def test_a_five_word_node_is_not(self):
        source = "\\begin{tikzpicture}\\node (a) {one two three four five};\\end{tikzpicture}"

        assert tikz.overlong_nodes(source) == []

    def test_exactly_fifteen_words_is_not_reported(self):
        words = " ".join(f"word{n}" for n in range(15))
        source = f"\\begin{{tikzpicture}}\\node (a) {{{words}}};\\end{{tikzpicture}}"

        assert tikz.overlong_nodes(source) == []

    def test_a_styled_node_still_parses(self):
        words = " ".join(f"word{n}" for n in range(20))
        source = f"\\node[draw, fill=blue!10] (a) at (0,0) {{{words}}};"

        assert [name for name, _ in tikz.overlong_nodes(source)] == ["a"]

    def test_latex_markup_in_a_label_is_not_counted_as_words(self):
        source = "\\node (a) {\\textbf{alpha} \\emph{beta} gamma};"

        assert tikz.overlong_nodes(source) == []

    def test_a_commented_out_node_is_not_measured(self):
        words = " ".join(f"word{n}" for n in range(20))
        source = f"% \\node (old) {{{words}}};\n\\node (a) {{short}};\n"

        assert tikz.overlong_nodes(source) == []

    def test_a_child_syntax_nodes_label_is_measured(self):
        words = " ".join(f"word{n}" for n in range(20))
        source = f"\\node (root) {{root}} child {{ node (leaf) {{{words}}} }};"

        assert [name for name, _ in tikz.overlong_nodes(source)] == ["leaf"]


class TestEdgeList:
    def test_a_three_node_chain(self):
        source = "\\draw (a) -- (b) -- (c);"

        assert tikz.edge_list(source) == [("a", "b"), ("b", "c")]

    def test_separate_draw_statements(self):
        source = "\\draw (a) -- (b);\n\\draw (b) -- (c);\n"

        assert tikz.edge_list(source) == [("a", "b"), ("b", "c")]

    def test_an_arrow_is_an_edge_like_any_other(self):
        source = "\\draw[->] (a) -- (b);"

        assert tikz.edge_list(source) == [("a", "b")]

    def test_bare_coordinates_are_not_nodes(self):
        source = "\\draw (0,0) -- (2,0);"

        assert tikz.edge_list(source) == []

    def test_a_foreach_loop_variable_is_not_a_node(self):
        source = "\\foreach \\p in {A,...,F} \\draw (\\p)--(\\q);"

        assert tikz.edge_list(source) == []

    def test_a_path_statement_counts_too(self):
        source = "\\path (a) edge (b);"

        assert tikz.edge_list(source) == [("a", "b")]

    def test_a_figure_with_no_edges(self):
        source = "\\node (a) {A};\n\\node (b) {B};\n"

        assert tikz.edge_list(source) == []

    def test_a_commented_out_draw_is_not_an_edge(self):
        source = "% \\draw (a) -- (ghost);\n\\draw (a) -- (b);\n"

        assert tikz.edge_list(source) == [("a", "b")]


class TestEdgeListLimits:
    def test_an_anchor_rides_along_rather_than_being_stripped(self):
        assert tikz.edge_list("\\draw (a.south) -- (b.north);") == [("a.south", "b.north")]

    def test_an_edge_drawn_by_a_wrapping_library_is_invisible(self):
        assert tikz.edge_list("\\graph { a -> b };") == []

    def test_a_to_with_options_is_still_an_edge(self):
        assert tikz.edge_list("\\draw (a) to[bend left] (b);") == [("a", "b")]


class TestStrandedArrowheads:
    def test_the_defect_from_the_issue(self):
        source = "\\draw[->] (46,36) -- (46,44);\n\\draw[->] (46,32) -- (46,36);\n"

        assert tikz.stranded_arrowheads(source) == ["46,36"]

    def test_a_chain_through_a_named_node_is_not_a_finding(self):
        source = "\\draw[->] (intake) -- (parse);\n\\draw[->] (parse) -- (index);\n"

        assert tikz.stranded_arrowheads(source) == []

    def test_the_last_piece_alone_carrying_the_head_is_the_fix(self):
        source = "\\draw[->] (46,36) -- (46,44);\n\\draw (46,32) -- (46,36);\n"

        assert tikz.stranded_arrowheads(source) == []

    def test_two_arrows_converging_on_one_point_are_not_a_finding(self):
        source = "\\draw[->] (0,0) -- (46,36);\n\\draw[->] (90,0) -- (46,36);\n"

        assert tikz.stranded_arrowheads(source) == []

    def test_whitespace_in_a_coordinate_does_not_hide_the_junction(self):
        source = "\\draw[->] (46, 36) -- (46,44);\n\\draw[->] (46,32) -- (46,36);\n"

        assert tikz.stranded_arrowheads(source) == ["46,36"]

    def test_a_head_at_the_start_only_is_not_a_finding(self):
        source = "\\draw[<-] (46,36) -- (46,44);\n\\draw[<-] (46,32) -- (46,36);\n"

        assert tikz.stranded_arrowheads(source) == []

    def test_a_perpendicular_bend_strands_a_head_just_as_a_straight_run_does(self):
        source = "\\draw[->,dashed] (70,32) -- (72,32);\n\\draw[->] (72,32) -- (72,36);\n"

        assert tikz.stranded_arrowheads(source) == ["72,32"]

    def test_two_dimension_bars_sharing_a_boundary_are_not_a_finding(self):
        source = (
            "\\draw[<->] (10,-7) -- (55,-7) node[midway,above] {detection gap};\n"
            "\\draw[<->] (55,-7) -- (95,-7) node[midway,above] {response gap};\n"
        )

        assert tikz.stranded_arrowheads(source) == []

    def test_a_curve_continuing_out_of_an_arrowhead_is_a_finding(self):
        source = (
            "\\draw[->] (90,10) -- (90,34) node[anchor=south east] {state};\n"
            "\\draw[thick] (90,34) .. controls (100,32) and (106,22) .. (124,18);\n"
        )

        assert tikz.stranded_arrowheads(source) == ["90,34"]

    def test_a_coordinate_inside_the_option_group_is_not_the_paths_first_point(self):
        source = "\\draw[->] (46,32) -- (46,36);\n\\draw[shift={(1,0)}] (46,36) -- (46,44);\n"

        assert tikz.stranded_arrowheads(source) == ["46,36"]

    def test_a_double_headed_arrow_strands_its_end_head_too(self):
        source = "\\draw[<->] (46,32) -- (46,36);\n\\draw (46,36) -- (46,44);\n"

        assert tikz.stranded_arrowheads(source) == ["46,36"]

    def test_a_commented_out_segment_does_not_strand_anything(self):
        source = "\\draw[->] (46,32) -- (46,36);\n% \\draw (46,36) -- (46,44);\n"

        assert tikz.stranded_arrowheads(source) == []

    def test_one_junction_is_reported_once(self):
        source = (
            "\\draw[->] (0,0) -- (46,36);\n"
            "\\draw[->] (90,0) -- (46,36);\n"
            "\\draw (46,36) -- (46,44);\n"
        )

        assert tikz.stranded_arrowheads(source) == ["46,36"]

    def test_an_arrows_meta_tip_specification_is_recognised(self):
        source = "\\draw[-{Stealth}] (46,32) -- (46,36);\n\\draw (46,36) -- (46,44);\n"

        assert tikz.stranded_arrowheads(source) == ["46,36"]


class TestStrandedArrowheadLimits:
    def test_an_option_group_left_open_is_skipped(self):
        source = "\\draw[-> (46,32) -- (46,36);\n\\draw (46,36) -- (46,44);\n"

        assert tikz.stranded_arrowheads(source) == []

    def test_a_path_statement_with_no_points_at_all_is_skipped(self):
        source = "\\draw[->] grid;\n\\draw[->] (46,32) -- (46,36);\n"

        assert tikz.stranded_arrowheads(source) == []

    def test_a_reversed_continuation_is_not_recognised(self):
        source = "\\draw[->] (46,32) -- (46,36);\n\\draw (46,44) -- (46,36);\n"

        assert tikz.stranded_arrowheads(source) == []


class TestAmbiguousEdges:
    def test_an_edge_chain_is_ambiguous(self):
        source = "\\draw (hub) edge (s1) edge (s2);\n"

        assert tikz.ambiguous_edges(source) == [("hub", "s1"), ("s1", "s2")]

    @pytest.mark.parametrize(
        "label", ["node[midway, above] (l) {x}", "node (l) {x}", "node (l) [above] {x}"]
    )
    def test_a_named_node_on_a_path_is_ambiguous(self, label):
        source = f"\\draw (a) -- {label} (b);\n"

        assert tikz.ambiguous_edges(source) == [("a", "l"), ("l", "b")]

    @pytest.mark.parametrize(
        "source",
        [
            "\\draw[cgedge] (a) -- (b);\n",
            "\\draw (a) -- node[above] {f(x)} (b);\n",
            "\\node (a) {A};\n\\node (b) [right=of a] {B};\n\\draw (a) -- (b);\n",
        ],
        ids=["house-edge-style", "unnamed-label", "node-statements"],
    )
    def test_a_plain_path_is_not(self, source):
        assert tikz.ambiguous_edges(source) == []
