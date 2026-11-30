import json

from tests.core.corpus.test_discover import make_ledger, write_artefacts
from tests.core.corpus.test_discover_why import WHY_GRAPH, WHY_TOPIC_SET

from chitragupta.core.corpus.discover import _compare


def prepare_three(cfg):
    write_artefacts(cfg, graph=WHY_GRAPH, topic_set=WHY_TOPIC_SET)
    make_ledger(cfg, ["p1", "p2", "p3", "p4", "p5"])


class TestBuild:
    def test_pairs_intersection_union_and_bridges(self, isolated_config):
        prepare_three(isolated_config)
        data = _compare.build_compare(
            ["digital twin", "machine learning", "formal methods"], WHY_GRAPH, WHY_TOPIC_SET
        )
        assert {(p["a"], p["b"]): p["shared"] for p in data["pairs"]} == {
            ("digital twin", "machine learning"): ["p2"],
            ("digital twin", "formal methods"): [],
            ("machine learning", "formal methods"): [],
        }
        assert data["intersection"] == []
        assert data["union"] == 5
        assert [b["citekey"] for b in data["bridges"]] == ["p2"]
        assert data["bridges"][0]["topics"] == ["digital twin", "machine learning"]
        assert "Title of p2" in data["bridges"][0]["entry"]
        assert [e["shared"] for e in data["edges"]["overlap"]] == [["p4"]]

    def test_mutual_edges_render_with_their_evidence(self, isolated_config):
        prepare_three(isolated_config)
        graph = json.loads(json.dumps(WHY_GRAPH))
        graph["edges_semantic"] = [
            {
                "a": "machine learning",
                "b": "digital twin",
                "similarity": 0.7,
                "bridge": ["p2", "p3"],
            }
        ]
        data = _compare.build_compare(
            ["digital twin", "machine learning", "formal methods"], graph, WHY_TOPIC_SET
        )
        prose = _compare.render_compare(data)
        assert "shared members: machine learning & formal methods  (overlap 0.40, via: p4)" in prose
        assert (
            "semantically near: machine learning & digital twin  (0.70, bridge: p2 <-> p3)" in prose
        )

    def test_edges_outside_the_named_set_stay_out(self, isolated_config):
        prepare_three(isolated_config)
        data = _compare.build_compare(["digital twin", "formal methods"], WHY_GRAPH, WHY_TOPIC_SET)
        assert data["edges"]["overlap"] == []
        prose = _compare.render_compare(data)
        assert "none above the graph's floors" in prose
        assert "held by all 2: none" in prose
