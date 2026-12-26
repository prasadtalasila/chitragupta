import json

import pytest

from chitragupta.core import config
from chitragupta.core.corpus.enrich import topic_graph


class TestOverlapEdges:
    def test_a_shared_paper_makes_an_edge_when_surprising(self):
        edges = topic_graph.overlap_edges(
            {"a": {"p1", "p2", "p3"}, "b": {"p1", "p2", "p3"}}, n_docs=8, p_value=0.05
        )
        assert len(edges) == 1
        assert edges[0]["shared"] == ["p1", "p2", "p3"]

    def test_no_shared_paper_means_no_edge(self):
        assert topic_graph.overlap_edges({"a": {"p1"}, "b": {"p2"}}, n_docs=4, p_value=0.5) == []

    def test_chance_overlap_is_gated_out(self):
        edges = topic_graph.overlap_edges(
            {"a": {"p1", "p2", "p3"}, "b": {"p3", "p4", "p5"}}, n_docs=5, p_value=0.05
        )
        assert edges == []

    def test_both_coefficients_travel_on_the_edge(self):
        members = {"small": {"p1", "p2"}, "big": {"p1", "p2", "p3", "p4", "p5", "p6"}}
        edges = topic_graph.overlap_edges(members, n_docs=40, p_value=0.05)
        assert edges[0]["jaccard"] == pytest.approx(2 / 6)
        assert edges[0]["overlap_coeff"] == pytest.approx(1.0)

    def test_edges_are_ordered_and_labels_sorted_for_diffability(self):
        members = {
            "zulu": {"p1", "p2"},
            "alpha": {"p1", "p2"},
            "mike": {"p1", "p2"},
        }
        edges = topic_graph.overlap_edges(members, n_docs=50, p_value=0.05)
        pairs = [(e["a"], e["b"]) for e in edges]
        assert all(a < b for a, b in pairs)
        assert pairs == sorted(pairs)


class TestWithheldEdges:
    def test_a_gated_pair_lands_in_the_withheld_list_with_its_p(self):
        members = {"a": {"p1", "p2", "p3"}, "b": {"p3", "p4", "p5"}}
        withheld = topic_graph.withheld_edges(members, n_docs=5, p_value=0.05)
        assert len(withheld) == 1
        assert withheld[0]["a"] == "a"
        assert withheld[0]["b"] == "b"
        assert withheld[0]["shared"] == ["p3"]
        assert withheld[0]["p_value"] >= 0.05
        assert set(withheld[0]) == {"a", "b", "shared", "p_value"}

    def test_a_drawn_pair_is_not_withheld_and_vice_versa(self):
        members = {"a": {"p1", "p2", "p3"}, "b": {"p1", "p2", "p3"}}
        drawn, withheld = topic_graph._overlap_scan(members, n_docs=8, p_value=0.05)
        assert len(drawn) == 1
        assert withheld == []

    def test_nothing_shared_is_not_withheld_either(self):
        assert topic_graph.withheld_edges({"a": {"p1"}, "b": {"p2"}}, n_docs=4, p_value=0.5) == []


class TestSemanticEdges:
    def test_mutual_neighbours_get_an_edge_with_a_bridge(self):
        vectors = {
            "a": {"p1": [1.0, 0.0], "p2": [0.9, 0.1]},
            "b": {"p3": [0.8, 0.2], "p4": [0.7, 0.3]},
        }
        edges = topic_graph.semantic_edges(vectors, neighbors=1)
        assert len(edges) == 1
        assert edges[0]["bridge"] == ["p1", "p3"] or edges[0]["bridge"] == ["p2", "p3"]
        assert 0.0 < edges[0]["similarity"] <= 1.0

    def test_the_bridge_names_the_closest_pair_across_the_edge(self):
        vectors = {
            "a": {"far": [0.0, 1.0], "near": [1.0, 0.0]},
            "b": {"other": [1.0, 0.05]},
        }
        edges = topic_graph.semantic_edges(vectors, neighbors=1)
        assert edges[0]["bridge"] == ["near", "other"]

    def test_one_sided_affinity_is_not_an_edge(self):
        vectors = {
            "a": {"p1": [1.0, 0.0, 0.0]},
            "b": {"p2": [0.98, 0.2, 0.0]},
            "c": {"p3": [0.0, 0.0, 1.0]},
        }
        edges = topic_graph.semantic_edges(vectors, neighbors=1)
        pairs = {(e["a"], e["b"]) for e in edges}
        assert ("a", "c") not in pairs and ("c", "a") not in pairs

    def test_best_match_average_respects_cluster_shape(self):
        interlocked = {
            "a": {"p1": [1.0, 0.0], "p2": [-1.0, 0.0]},
            "b": {"p3": [1.0, 0.05], "p4": [-1.0, -0.05]},
        }
        edges = topic_graph.semantic_edges(interlocked, neighbors=1)
        assert edges[0]["similarity"] > 0.95

    def test_a_singleton_corpus_of_topics_has_no_edges(self):
        assert topic_graph.semantic_edges({"a": {"p1": [1.0, 0.0]}}, neighbors=3) == []

    def test_a_zero_vector_is_near_nothing_instead_of_poisoning_the_json(self):
        edges = topic_graph.semantic_edges(
            {"a": {"p1": [0.0, 0.0]}, "b": {"p2": [1.0, 0.0]}, "c": {"p3": [0.9, 0.1]}},
            neighbors=2,
        )
        assert [(e["a"], e["b"]) for e in edges] == [("b", "c")]
        json.dumps(edges, allow_nan=False)

    def test_two_topics_of_one_paper_are_never_nearer_than_identical(self):
        edges = topic_graph.semantic_edges(
            {"a": {"p1": [1.0, 0.1]}, "b": {"p1": [1.0, 0.1]}}, neighbors=1
        )
        assert edges[0]["similarity"] == 1.0

    def test_two_topics_of_one_paper_still_get_their_paths(self):
        from chitragupta.core.corpus.enrich import topic_paths

        edges = topic_graph.semantic_edges(
            {"a": {"p1": [1.0, 0.1]}, "b": {"p1": [1.0, 0.1]}, "c": {"p2": [0.9, 0.3]}},
            neighbors=2,
        )
        paths = topic_paths.next_hop_matrices(["a", "b", "c"], [], edges)
        assert paths["semantic"]["next"][0][1] == 0

    def test_anti_correlated_topics_get_no_edge_however_few_topics_there_are(self):
        edges = topic_graph.semantic_edges(
            {
                "a": {"p1": [1.0, 0.0]},
                "b": {"p2": [-1.0, 0.1]},
                "c": {"p3": [0.7, 0.7]},
            },
            neighbors=2,
        )
        assert [(e["a"], e["b"]) for e in edges] == [("a", "c")]
        assert all(e["similarity"] > 0.0 for e in edges)

    def test_a_bridge_within_float_noise_of_another_goes_to_the_first_citekey(self):
        edges = topic_graph.semantic_edges(
            {"a": {"p1": [1.0, 0.0]}, "b": {"q1": [1.0, 2e-5], "q2": [1.0, 1e-5]}},
            neighbors=1,
        )
        assert edges[0]["bridge"] == ["p1", "q1"]

    def test_a_neighbour_within_float_noise_of_another_goes_to_the_first_label(self):
        edges = topic_graph.semantic_edges(
            {"a": {"p1": [1.0, 0.0]}, "b": {"p2": [1.0, 2e-5]}, "c": {"p3": [1.0, 1e-5]}},
            neighbors=1,
        )
        assert [(e["a"], e["b"]) for e in edges] == [("a", "b")]


class TestHierarchy:
    def test_the_tree_merges_the_closest_topics_first(self):
        merges = topic_graph.hierarchy(
            ["a", "b", "c"],
            [[1.0, 0.0], [0.95, 0.05], [0.0, 1.0]],
        )
        assert len(merges) == 2
        assert {merges[0]["a"], merges[0]["b"]} == {"a", "b"}
        assert merges[0]["distance"] <= merges[1]["distance"]

    def test_a_merge_can_be_referenced_by_a_later_one(self):
        merges = topic_graph.hierarchy(
            ["a", "b", "c"],
            [[1.0, 0.0], [0.95, 0.05], [0.0, 1.0]],
        )
        assert merges[1]["a"] == merges[0]["id"] or merges[1]["b"] == merges[0]["id"]

    def test_fewer_than_two_topics_yield_no_tree(self):
        assert topic_graph.hierarchy(["only"], [[1.0, 0.0]]) == []


class TestBuild:
    def prepare(self):
        topic_set = {
            "n_docs": 4,
            "topics": [
                {
                    "label": "alpha",
                    "provenance": "seed",
                    "topic_id": 0,
                    "members": [{"citekey": "p1", "score": 0.9}, {"citekey": "p2", "score": 0.8}],
                },
                {
                    "label": "beta",
                    "provenance": "emergent",
                    "topic_id": 1,
                    "members": [{"citekey": "p2", "score": 0.7}, {"citekey": "p3", "score": 0.6}],
                },
            ],
        }
        vectors = {
            "p1": [1.0, 0.0, 0.0],
            "p2": [0.9, 0.1, 0.0],
            "p3": [0.8, 0.2, 0.0],
            "p4": [0.0, 0.0, 1.0],
        }
        return topic_set, vectors

    def test_every_topic_is_a_node_with_size_and_centroid(self, isolated_config):
        topic_set, vectors = self.prepare()
        result = topic_graph.build(topic_set, vectors, p_value=0.9, neighbors=2)
        nodes = {t["label"]: t for t in result["topics"]}
        assert nodes["alpha"]["size"] == 2
        assert nodes["beta"]["provenance"] == "emergent"
        assert len(nodes["alpha"]["centroid"]) == 3

    def test_centroids_live_in_centred_space(self, isolated_config):
        topic_set, vectors = self.prepare()
        result = topic_graph.build(topic_set, vectors, p_value=0.9, neighbors=2)
        alpha = next(t for t in result["topics"] if t["label"] == "alpha")
        raw = [(1.0 + 0.9) / 2, (0.0 + 0.1) / 2, 0.0]
        mean = result["corpus_mean"]
        assert alpha["centroid"] == pytest.approx([r - m for r, m in zip(raw, mean)])

    def test_a_member_without_a_vector_still_counts_for_overlap(self, isolated_config):
        topic_set, vectors = self.prepare()
        del vectors["p2"]
        result = topic_graph.build(topic_set, vectors, p_value=0.9, neighbors=2)
        overlap = result["edges_overlap"]
        assert overlap and overlap[0]["shared"] == ["p2"]

    def test_a_topic_holding_every_paper_gets_no_centroid_and_stays_out_of_the_tree(
        self, isolated_config
    ):
        topic_set, vectors = self.prepare()
        everyone = [{"citekey": key, "score": 0.5} for key in sorted(vectors)]
        topic_set["topics"].append(
            {"label": "all", "provenance": "seed", "topic_id": 2, "members": everyone}
        )
        result = topic_graph.build(topic_set, vectors, p_value=0.9, neighbors=2)
        whole = next(t for t in result["topics"] if t["label"] == "all")
        assert whole["centroid"] == []
        named = {name for merge in result["hierarchy"] for name in (merge["a"], merge["b"])}
        assert named == {"alpha", "beta"}

    def test_a_centroid_sums_its_members_in_citekey_order(self, isolated_config):
        topic_set = {
            "n_docs": 4,
            "topics": [
                {
                    "label": "alpha",
                    "provenance": "seed",
                    "topic_id": 0,
                    "members": [{"citekey": k, "score": 0.5} for k in ("p1", "p2", "p3")],
                }
            ],
        }
        vectors = {"p1": [0.1], "p2": [0.7], "p3": [0.2], "p4": [0.0]}
        result = topic_graph.build(topic_set, vectors, p_value=0.9, neighbors=2)
        mean = result["corpus_mean"][0]
        centred = [vectors[k][0] - mean for k in ("p1", "p2", "p3")]
        assert result["topics"][0]["centroid"] == [((centred[0] + centred[1]) + centred[2]) / 3]

    def test_a_topic_with_no_vectored_member_gets_no_centroid(self, isolated_config):
        topic_set, vectors = self.prepare()
        del vectors["p1"], vectors["p2"]
        result = topic_graph.build(topic_set, vectors, p_value=0.9, neighbors=2)
        alpha = next(t for t in result["topics"] if t["label"] == "alpha")
        assert alpha["centroid"] == []
        assert all("alpha" not in (e["a"], e["b"]) for e in result["edges_semantic"])

    def test_the_two_edge_families_stay_separate(self, isolated_config):
        topic_set, vectors = self.prepare()
        result = topic_graph.build(topic_set, vectors, p_value=0.9, neighbors=2)
        assert "edges_overlap" in result and "edges_semantic" in result
        for edge in result["edges_overlap"]:
            assert "similarity" not in edge
        for edge in result["edges_semantic"]:
            assert "jaccard" not in edge

    def test_the_gate_s_refusals_travel_with_the_artefact(self, isolated_config):
        topic_set, vectors = self.prepare()
        loose = topic_graph.build(topic_set, vectors, p_value=0.9, neighbors=2)
        assert [e["shared"] for e in loose["edges_overlap"]] == [["p2"]]
        assert loose["edges_withheld"] == []
        strict = topic_graph.build(topic_set, vectors, p_value=0.05, neighbors=2)
        assert strict["edges_overlap"] == []
        assert [w["shared"] for w in strict["edges_withheld"]] == [["p2"]]
        assert strict["edges_withheld"][0]["p_value"] == loose["edges_overlap"][0]["p_value"]

    def test_every_topic_gets_a_per_family_analysis(self, isolated_config):
        topic_set, vectors = self.prepare()
        result = topic_graph.build(topic_set, vectors, p_value=0.9, neighbors=2)
        for topic in result["topics"]:
            for family in ("overlap", "semantic"):
                stats = topic["analysis"][family]
                assert set(stats) == {"degree", "ego_density", "effective_size", "constraint"}
                assert stats["degree"] == 1
                assert stats["effective_size"] == 1.0

    def test_the_semantic_edges_are_computed_once(self, isolated_config, monkeypatch):
        topic_set, vectors = self.prepare()
        calls = []
        real = topic_graph.semantic_edges
        monkeypatch.setattr(
            topic_graph,
            "semantic_edges",
            lambda *args: calls.append(args) or real(*args),
        )
        result = topic_graph.build(topic_set, vectors, p_value=0.9, neighbors=2)
        assert len(calls) == 1
        assert result["edges_semantic"] == real(*calls[0])

    def test_the_stamps_travel_with_the_artefact(self, isolated_config):
        topic_set, vectors = self.prepare()
        result = topic_graph.build(topic_set, vectors, p_value=0.9, neighbors=2)
        assert result["model"] == config.EMBEDDING_MODEL
        assert result["n_docs"] == 4
        assert result["n_topics"] == 2
        assert result["p_value"] == 0.9
        assert result["neighbors"] == 2


class FakeModel:
    def encode(self, texts, show_progress_bar=False):  # never called
        raise AssertionError("the graph stage embeds nothing new")


def _method() -> str:
    from chitragupta.core.corpus.enrich import doc_vectors

    return doc_vectors.EMBED_METHOD


class TestRunTopicGraph:
    def prepare(self, cfg, monkeypatch, vectors, topic_set=None):
        from chitragupta.core.corpus.enrich import doc_vectors, embed_index

        cfg.TOPIC_SET_PATH.parent.mkdir(parents=True, exist_ok=True)
        cfg.TOPIC_SET_PATH.write_text(
            json.dumps(
                topic_set
                or {
                    "model": cfg.EMBEDDING_MODEL,
                    "embedding_method": _method(),
                    "n_docs": 3,
                    "topics": [
                        {
                            "label": "alpha",
                            "provenance": "seed",
                            "topic_id": 0,
                            "members": [
                                {"citekey": "p1", "score": 0.9},
                                {"citekey": "p2", "score": 0.8},
                            ],
                        },
                        {
                            "label": "beta",
                            "provenance": "emergent",
                            "topic_id": 1,
                            "members": [
                                {"citekey": "p2", "score": 0.7},
                                {"citekey": "p3", "score": 0.6},
                            ],
                        },
                    ],
                }
            ),
            encoding="utf-8",
        )
        monkeypatch.setattr(doc_vectors, "corpus_texts", lambda docs: {c: "text" for c in vectors})
        monkeypatch.setattr(doc_vectors, "document_embeddings", lambda texts, model: vectors)
        monkeypatch.setattr(embed_index, "get_client_and_model", lambda: (None, FakeModel()))

    def test_it_writes_the_artefact(self, isolated_config, monkeypatch):
        self.prepare(
            isolated_config,
            monkeypatch,
            vectors={"p1": [1.0, 0.0], "p2": [0.9, 0.1], "p3": [0.8, 0.2]},
        )
        result = topic_graph.run_topic_graph([])
        written = json.loads(config.TOPIC_GRAPH_PATH.read_text(encoding="utf-8"))
        assert written["n_topics"] == result["n_topics"] == 2
        assert {t["label"] for t in written["topics"]} == {"alpha", "beta"}

    def test_a_failed_write_leaves_the_previous_graph_whole(self, isolated_config, monkeypatch):
        from chitragupta.core import _atomic_write

        self.prepare(
            isolated_config,
            monkeypatch,
            vectors={"p1": [1.0, 0.0], "p2": [0.9, 0.1], "p3": [0.8, 0.2]},
        )
        config.TOPIC_GRAPH_PATH.write_text('{"before": true}', encoding="utf-8")

        replace = _atomic_write.os.replace

        def interrupted(src, dst):
            if dst == config.TOPIC_GRAPH_PATH:
                raise KeyboardInterrupt
            replace(src, dst)

        monkeypatch.setattr(_atomic_write.os, "replace", interrupted)
        with pytest.raises(KeyboardInterrupt):
            topic_graph.run_topic_graph([])
        assert config.TOPIC_GRAPH_PATH.read_text(encoding="utf-8") == '{"before": true}'
        assert [p.name for p in config.TOPIC_GRAPH_PATH.parent.iterdir() if ".tmp" in p.name] == []

    def test_it_refuses_without_a_topic_set(self, isolated_config, monkeypatch):
        with pytest.raises(ValueError, match="converge"):
            topic_graph.run_topic_graph([])

    def test_a_different_embedding_model_refuses_to_graph(self, isolated_config, monkeypatch):
        self.prepare(
            isolated_config,
            monkeypatch,
            vectors={"p1": [1.0, 0.0]},
            topic_set={
                "model": "someone-elses-model",
                "embedding_method": _method(),
                "n_docs": 1,
                "topics": [],
            },
        )
        with pytest.raises(ValueError, match="model"):
            topic_graph.run_topic_graph([])

    def test_a_different_pooling_method_refuses_too(self, isolated_config, monkeypatch):
        self.prepare(
            isolated_config,
            monkeypatch,
            vectors={"p1": [1.0, 0.0]},
            topic_set={
                "model": isolated_config.EMBEDDING_MODEL,
                "embedding_method": "someone-elses-pooling",
                "n_docs": 1,
                "topics": [],
            },
        )
        with pytest.raises(ValueError, match="method"):
            topic_graph.run_topic_graph([])


class TestRunStage:
    def test_the_stage_wrapper_skips_rather_than_failing(self, isolated_config):
        result = topic_graph.run_stage([])
        assert result["status"] == "skipped"
        assert "converge" in result["detail"]["reason"]

    def test_the_stage_reports_the_graph_it_built(self, isolated_config, monkeypatch):
        TestRunTopicGraph().prepare(
            isolated_config,
            monkeypatch,
            vectors={"p1": [1.0, 0.0], "p2": [0.9, 0.1], "p3": [0.8, 0.2]},
        )
        result = topic_graph.run_stage([])
        assert result["status"] == "ok"
        detail = result["detail"]
        assert detail["n_topics"] == 2
        assert set(detail) >= {"n_topics", "overlap_edges", "semantic_edges"}
