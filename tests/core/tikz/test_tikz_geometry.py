from pathlib import Path

import pytest

from chitragupta.core import tikz


class TestOverlap:
    @pytest.mark.parametrize(
        "boxes, expected",
        [
            pytest.param(
                {"a": (0.0, 0.0, 40.0, 10.0), "b": (20.0, 0.0, 60.0, 10.0)},
                [("a", "b")],
                id="overlapping boxes are reported",
            ),
            pytest.param(
                {"a": (0.0, 0.0, 10.0, 10.0), "b": (50.0, 0.0, 60.0, 10.0)},
                [],
                id="spaced boxes are not",
            ),
            pytest.param(
                {"a": (0.0, 0.0, 10.0, 10.0), "b": (10.0, 0.0, 20.0, 10.0)},
                [],
                id="boxes that only touch are not overlapping",
            ),
            pytest.param(
                {"a": (0.0, 0.0, 40.0, 10.0), "b": (0.0, 50.0, 40.0, 60.0)},
                [],
                id="separated vertically is not an overlap",
            ),
            pytest.param(
                {
                    "control-plane": (0.0, 0.0, 300.0, 100.0),
                    "auth": (20.0, 20.0, 80.0, 60.0),
                    "registry": (120.0, 20.0, 180.0, 60.0),
                },
                [],
                id="a zone node containing its children is not an overlap",
            ),
            pytest.param(
                {"a": (0.0, 0.0, 40.0, 20.0), "b": (20.0, 10.0, 60.0, 30.0)},
                [("a", "b")],
                id="a genuine partial collision is still reported",
            ),
            pytest.param(
                {"a": (0.0, 0.0, 40.0, 20.0), "b": (0.0, 0.0, 40.0, 20.0)},
                [("a", "b")],
                id="two nodes stacked on one place overlap",
            ),
            pytest.param(
                {"a": (0.0, 0.0, 56.9, 28.5), "b": (0.57, 0.0, 57.47, 28.5)},
                [("a", "b")],
                id="two nodes within the tolerance of each other overlap",
            ),
        ],
    )
    def test_the_boxes_that_overlap_are_reported(self, boxes, expected):
        assert tikz.overlaps(boxes) == expected

    def test_stacked_nodes_are_each_a_leaf(self):
        boxes = {"a": (0.0, 0.0, 40.0, 20.0), "b": (0.0, 0.0, 40.0, 20.0)}

        assert sorted(tikz.leaves(boxes)) == ["a", "b"]

    def test_a_zone_is_not_a_leaf_and_its_child_is(self):
        boxes = {"zone": (0.0, 0.0, 300.0, 100.0), "a": (20.0, 20.0, 80.0, 60.0)}

        assert tikz.leaves(boxes) == ["a"]

    def test_the_picture_bounding_box_is_not_an_overlap_candidate(self):
        boxes = {
            "a": (0.0, 0.0, 10.0, 10.0),
            tikz.BBOX_NAME: (-1.0, -1.0, 11.0, 11.0),
        }

        assert tikz.overlaps(boxes) == []


class TestProtrusionAndEmptiness:
    def test_a_node_protruding_past_the_others_is_reported(self):
        boxes = {
            "a": (0.0, 0.0, 40.0, 10.0),
            "b": (0.0, 12.0, 40.0, 22.0),
            "spike": (0.0, 200.0, 5.0, 210.0),
            tikz.BBOX_NAME: (0.0, 0.0, 40.0, 210.0),
        }

        assert tikz.protrudes(boxes) is True

    def test_non_node_content_reaching_past_every_node_is_reported(self):
        boxes = {
            "a": (0.0, 0.0, 40.0, 10.0),
            "b": (0.0, 12.0, 40.0, 22.0),
            tikz.BBOX_NAME: (0.0, 0.0, 40.0, 200.0),
        }

        assert tikz.protrudes(boxes) is True

    def test_a_layered_diagram_with_ordinary_row_spacing_is_not_reported(self):
        boxes = {
            "a": (0.0, 0.0, 40.0, 10.0),
            "b": (0.0, 20.0, 40.0, 30.0),
            "c": (0.0, 40.0, 40.0, 50.0),
            tikz.BBOX_NAME: (0.0, 0.0, 40.0, 50.0),
        }

        assert tikz.protrudes(boxes) is False

    def test_a_compact_figure_does_not_protrude(self):
        boxes = {
            "a": (0.0, 0.0, 40.0, 10.0),
            "b": (0.0, 12.0, 40.0, 22.0),
            tikz.BBOX_NAME: (0.0, 0.0, 40.0, 22.0),
        }

        assert tikz.protrudes(boxes) is False

    def test_emptiness_is_a_proportion_between_zero_and_one(self):
        boxes = {
            "a": (0.0, 0.0, 10.0, 10.0),
            tikz.BBOX_NAME: (0.0, 0.0, 20.0, 10.0),
        }

        assert tikz.emptiness(boxes) == pytest.approx(0.5)

    def test_emptiness_of_a_figure_with_no_room_to_spare_is_zero(self):
        boxes = {
            "a": (0.0, 0.0, 10.0, 10.0),
            tikz.BBOX_NAME: (0.0, 0.0, 10.0, 10.0),
        }

        assert tikz.emptiness(boxes) == pytest.approx(0.0)

    def test_a_degenerate_bounding_box_gives_no_proportion(self):
        boxes = {tikz.BBOX_NAME: (0.0, 0.0, 0.0, 0.0)}

        assert tikz.emptiness(boxes) is None

    def test_a_zero_area_bounding_box_with_nodes_gives_no_proportion(self):
        boxes = {"a": (0.0, 0.0, 10.0, 10.0), tikz.BBOX_NAME: (0.0, 0.0, 0.0, 0.0)}

        assert tikz.emptiness(boxes) is None

    def test_a_figure_with_no_named_nodes_gives_no_proportion(self):
        boxes = {tikz.BBOX_NAME: (0.0, 0.0, 100.0, 100.0)}

        assert tikz.emptiness(boxes) is None


class TestGeometryEdgeCases:
    def test_a_figure_with_no_nodes_at_all_does_not_protrude(self):
        assert tikz.protrudes({tikz.BBOX_NAME: (0.0, 0.0, 10.0, 10.0)}) is False

    def test_geometry_without_a_bounding_box_is_not_judged(self):
        boxes = {"a": (0.0, 0.0, 10.0, 10.0)}

        assert tikz.protrudes(boxes) is False
        assert tikz.emptiness(boxes) is None

    def test_a_zero_height_bounding_box_does_not_protrude(self):
        assert (
            tikz.protrudes(
                {
                    "a": (0.0, 0.0, 10.0, 0.0),
                    tikz.BBOX_NAME: (0.0, 0.0, 10.0, 0.0),
                }
            )
            is False
        )


class TestLeavesAndEdgeGap:
    def test_a_zone_is_not_a_leaf_and_its_children_are(self):
        boxes = {
            "zone": (0.0, 0.0, 100.0, 50.0),
            "a": (10.0, 10.0, 30.0, 20.0),
            "b": (50.0, 10.0, 70.0, 20.0),
            "far": (200.0, 0.0, 210.0, 10.0),
            tikz.BBOX_NAME: (0.0, 0.0, 210.0, 50.0),
        }

        assert sorted(tikz.leaves(boxes)) == ["a", "b", "far"]

    def test_two_nodes_side_by_side_are_both_leaves(self):
        boxes = {"a": (0.0, 0.0, 10.0, 10.0), "b": (10.0, 0.0, 20.0, 10.0)}

        assert sorted(tikz.leaves(boxes)) == ["a", "b"]

    def test_the_gap_is_edge_to_edge_along_one_axis(self):
        assert tikz.edge_gap((0.0, 0.0, 10.0, 10.0), (14.0, 2.0, 24.0, 8.0)) == 4.0

    def test_a_diagonal_gap_is_the_corner_to_corner_distance(self):
        gap = tikz.edge_gap((0.0, 0.0, 10.0, 10.0), (13.0, 14.0, 20.0, 20.0))

        assert gap == pytest.approx(5.0)

    def test_touching_boxes_are_zero_apart(self):
        assert tikz.edge_gap((0.0, 0.0, 10.0, 10.0), (10.0, 0.0, 20.0, 10.0)) == 0.0

    @pytest.mark.parametrize(
        "other",
        [
            (5.0, 5.0, 15.0, 15.0),  # intersects: node-overlap's to report
            (2.0, 2.0, 8.0, 8.0),  # inside: a zone and its child
            (20.0, 5.0, 20.0, 5.0),  # a coordinate: a point, not a node
        ],
        ids=["intersecting", "enclosed", "zero-area"],
    )
    def test_there_is_no_gap_to_measure(self, other):
        assert tikz.edge_gap((0.0, 0.0, 10.0, 10.0), other) is None


def _panel(*boxes, extent):
    named = {name: tuple(float(v) for v in box) for name, box in boxes}
    return {**named, tikz.BBOX_NAME: tuple(float(v) for v in extent)}


class TestPanels:
    def test_nodes_in_two_panels_are_not_compared(self):
        result = tikz.FigureResult(
            path=Path("fig.tex"),
            boxes={},
            panels=[
                _panel(("a", (0, 0, 10, 10)), ("c", (2, 2, 14, 14)), extent=(0, 0, 14, 14)),
                _panel(("b", (0, 0, 10, 10)), extent=(0, 0, 10, 10)),
            ],
        )

        assert result.overlapping == [("a", "c")]

    def test_each_panel_is_judged_against_its_own_extent(self):
        result = tikz.FigureResult(
            path=Path("fig.tex"),
            boxes={},
            panels=[
                _panel(("p", (0, 80, 10, 90)), ("q", (0, 90, 10, 100)), extent=(0, 80, 10, 100)),
                _panel(("b", (0, 0, 10, 10)), ("d", (20, 0, 30, 10)), extent=(0, 0, 30, 10)),
            ],
        )

        assert result.protruding is False

    def test_a_protruding_panel_is_still_reported(self):
        result = tikz.FigureResult(
            path=Path("fig.tex"),
            boxes={},
            panels=[
                _panel(("p", (0, 0, 10, 10)), ("q", (0, 90, 10, 100)), extent=(0, 0, 10, 100)),
                _panel(("b", (0, 0, 10, 10)), extent=(0, 0, 10, 10)),
            ],
        )

        assert result.protruding is True

    def test_emptiness_over_panels_is_weighted_by_area(self):
        result = tikz.FigureResult(
            path=Path("fig.tex"),
            boxes={},
            panels=[
                _panel(("a", (0, 0, 10, 10)), extent=(0, 0, 10, 10)),
                _panel(("b", (0, 0, 10, 10)), extent=(0, 0, 30, 10)),
            ],
        )

        assert result.empty_fraction == pytest.approx(0.5)

    def test_a_panel_with_no_proportion_is_left_out_of_the_weighting(self):
        result = tikz.FigureResult(
            path=Path("fig.tex"),
            boxes={},
            panels=[
                _panel(("a", (0, 0, 10, 10)), extent=(0, 0, 20, 10)),
                {tikz.BBOX_NAME: (0.0, 0.0, 10.0, 10.0)},
            ],
        )

        assert result.empty_fraction == pytest.approx(0.5)

    def test_panels_with_no_proportion_give_none(self):
        result = tikz.FigureResult(
            path=Path("fig.tex"),
            boxes={},
            panels=[{tikz.BBOX_NAME: (0.0, 0.0, 10.0, 10.0)}] * 2,
        )

        assert result.empty_fraction is None
