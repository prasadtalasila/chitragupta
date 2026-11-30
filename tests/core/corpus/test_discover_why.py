import json

from tests.core.corpus.test_discover import (
    GRAPH,
    TOPIC_SET,
)
from tests.core.corpus.test_webapp_hypergeometric import cases

from chitragupta.core.corpus.discover import _absence

WHY_GRAPH = {
    "model": "the-model",
    "n_docs": 4,
    "n_topics": 3,
    "p_value": 0.01,
    "corpus_mean": [0.5, 0.5],
    "topics": [
        {"label": "digital twin", "provenance": "seed", "size": 2, "centroid": [0.5, -0.5]},
        {"label": "machine learning", "provenance": "emergent", "size": 3, "centroid": [-0.5, 0.5]},
        {"label": "formal methods", "provenance": "seed", "size": 1, "centroid": [0.1, 0.9]},
    ],
    "edges_overlap": [
        {
            "a": "machine learning",
            "b": "formal methods",
            "jaccard": 0.2,
            "overlap_coeff": 0.4,
            "p_value": 0.004,
            "shared": ["p4"],
        }
    ],
    "edges_semantic": [],
    "hierarchy": [],
}

WHY_TOPIC_SET = {
    "model": "the-model",
    "n_docs": 4,
    "topics": [
        {
            "label": "digital twin",
            "provenance": "seed",
            "topic_id": 0,
            "members": [{"citekey": "p1", "score": 0.9}, {"citekey": "p2", "score": 0.8}],
        },
        {
            "label": "machine learning",
            "provenance": "emergent",
            "topic_id": 1,
            "members": [
                {"citekey": "p2", "score": 0.7},
                {"citekey": "p3", "score": 0.6},
                {"citekey": "p4", "score": 0.5},
            ],
        },
        {
            "label": "formal methods",
            "provenance": "seed",
            "topic_id": 2,
            "members": [{"citekey": "p5", "score": 0.4}],
        },
    ],
    "uncovered": [],
}


class TestSurvival:
    def test_every_shared_case_matches(self):
        rows = cases()
        assert len(rows) >= 10  # non-vacuity, as the scipy twin asserts
        for row in rows:
            got = _absence.survival(row["k"], row["docs"], row["a"], row["b"])
            assert abs(got - row["p"]) <= 1e-12 * max(row["p"], 1e-300), row

    def test_the_boundaries_short_circuit(self):
        assert _absence.survival(0, 10, 3, 4) == 1.0
        assert _absence.survival(4, 10, 3, 4) == 0.0

    def test_choosing_more_than_there_is_has_no_weight(self):
        assert _absence._log_choose(3, 5) == float("-inf")


class TestExplain:
    def test_a_withheld_pair_reads_as_chance(self):
        data = _absence.explain(WHY_GRAPH, WHY_TOPIC_SET, "digital twin", "machine learning")
        assert data["shared"] == ["p2"]
        assert data["p"] == 1.0
        assert data["sizes"] == {"a": 2, "b": 3}
        assert data["docs"] == 4
        assert data["drawn"] is False
        assert data["threshold"] == 0.01
        assert data["verdict"] == "withheld-chance"

    def test_nothing_shared_has_no_tail(self):
        data = _absence.explain(WHY_GRAPH, WHY_TOPIC_SET, "digital twin", "formal methods")
        assert data["shared"] == []
        assert data["p"] is None
        assert data["verdict"] == "nothing-shared"

    def test_a_drawn_edge_reports_the_stored_p(self):
        data = _absence.explain(GRAPH, TOPIC_SET, "machine learning", "digital twin")
        assert data["drawn"] is True
        assert data["verdict"] == "drawn"
        assert data["p"] == 0.004  # the stored edge's own p, not a recomputation

    def test_a_surprising_overlap_with_no_edge_is_named_as_such(self):
        graph = dict(WHY_GRAPH) | {"n_docs": 497, "p_value": 0.01}
        topic_set = json.loads(json.dumps(WHY_TOPIC_SET))
        topic_set["topics"][0]["members"] = [
            {"citekey": f"a{i}", "score": 0.5} for i in range(17)
        ] + [{"citekey": f"s{i}", "score": 0.5} for i in range(8)]
        topic_set["topics"][1]["members"] = [
            {"citekey": f"b{i}", "score": 0.5} for i in range(32)
        ] + [{"citekey": f"s{i}", "score": 0.5} for i in range(8)]
        data = _absence.explain(graph, topic_set, "digital twin", "machine learning")
        assert data["p"] < 0.01
        assert data["verdict"] == "withheld-unexplained"
        prose = _absence.render(data)
        assert "chance does not readily explain" in prose
        assert "disagrees with itself" in prose

    def test_a_stored_withheld_row_is_preferred_over_recomputing(self):
        graph = dict(WHY_GRAPH) | {
            "edges_withheld": [
                {
                    "a": "machine learning",
                    "b": "digital twin",
                    "shared": ["p2"],
                    "p_value": 0.42,
                }
            ]
        }
        data = _absence.explain(graph, WHY_TOPIC_SET, "digital twin", "machine learning")
        assert data["p"] == 0.42
        assert data["verdict"] == "withheld-chance"
        stray = dict(WHY_GRAPH) | {
            "edges_withheld": [
                {"a": "formal methods", "b": "machine learning", "shared": ["p9"], "p_value": 0.9}
            ]
        }
        data = _absence.explain(stray, WHY_TOPIC_SET, "digital twin", "machine learning")
        assert data["p"] == 1.0

    def test_the_documented_default_covers_an_artefact_without_a_threshold(self):
        graph = {k: v for k, v in WHY_GRAPH.items() if k != "p_value"}
        data = _absence.explain(graph, WHY_TOPIC_SET, "digital twin", "machine learning")
        assert data["threshold"] == 0.01
        assert data["verdict"] == "withheld-chance"

    def test_prose_names_the_numbers(self):
        data = _absence.explain(WHY_GRAPH, WHY_TOPIC_SET, "digital twin", "machine learning")
        prose = _absence.render(data)
        assert "p2" in prose
        assert "p = 1.00" in prose
        assert "no edge" in prose
        prose = _absence.render(
            _absence.explain(WHY_GRAPH, WHY_TOPIC_SET, "digital twin", "formal methods")
        )
        assert "share no papers" in prose
        prose = _absence.render(
            _absence.explain(GRAPH, TOPIC_SET, "digital twin", "machine learning")
        )
        assert "carries an overlap edge" in prose
