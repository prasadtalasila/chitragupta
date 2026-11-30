import json

from tests.core.corpus.test_discover import GRAPH

from chitragupta.core.corpus.discover import _render

BLOCK = {
    "overlap": {"degree": 3, "ego_density": 0.0, "effective_size": 3.0, "constraint": 0.39},
    "semantic": {"degree": 0, "ego_density": None, "effective_size": 0, "constraint": None},
}


def analysed_graph() -> dict:
    graph = json.loads(json.dumps(GRAPH))
    for node in graph["topics"]:
        node["analysis"] = json.loads(json.dumps(BLOCK))
    return graph


class TestReadings:
    def test_a_dense_neighbourhood_reads_as_a_theme(self):
        line = _render._brokerage_line(
            {"degree": 2, "ego_density": 1.0, "effective_size": 1.08, "constraint": 1.06}
        )
        assert "reads as a theme" in line

    def test_a_single_neighbour_is_named_not_scored(self):
        line = _render._brokerage_line(
            {"degree": 1, "ego_density": None, "effective_size": 1.0, "constraint": 1.0}
        )
        assert "one neighbour" in line
        assert "density —" in line
