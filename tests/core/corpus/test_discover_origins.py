import json

import pytest

from chitragupta.core import config
from chitragupta.core.corpus.discover import _origin

from tests.core.corpus.test_discover import GRAPH, TOPIC_SET, prepare
from tests.core.corpus.test_discover_app import write_phrase_files


class TestParse:
    def test_no_flag_selects_every_class(self):
        assert _origin.parse(None) == set(_origin.CLASSES)

    def test_a_subset_parses_to_itself(self):
        assert _origin.parse("seed,emergent") == {"seed", "emergent"}

    def test_spacing_and_case_are_tolerated(self):
        assert _origin.parse(" Seed , EMERGENT ") == {"seed", "emergent"}

    def test_an_unknown_class_refuses_naming_it_and_the_vocabulary(self):
        with pytest.raises(ValueError) as raised:
            _origin.parse("seed,bogus")
        assert "bogus" in str(raised.value)
        assert "corroborated" in str(raised.value)

    def test_an_empty_selection_refuses(self):
        for value in ("", "  ", ","):
            with pytest.raises(ValueError):
                _origin.parse(value)


class TestClassify:
    def annotate(self, isolated_config, hand=(), extracted=()) -> dict:
        prepare(isolated_config)
        write_phrase_files(hand, extracted)
        topics = json.loads(json.dumps(GRAPH))["topics"]
        _origin.annotate(topics)
        return {t["label"]: t["origin"] for t in topics}

    def test_a_phrase_in_both_files_is_corroborated(self, isolated_config):
        origins = self.annotate(
            isolated_config, hand=("digital twin",), extracted=("Digital TWIN",)
        )
        assert origins["digital twin"] == "corroborated"

    def test_the_graph_nodes_take_the_same_annotation_as_the_app(self, isolated_config):
        prepare(isolated_config)
        write_phrase_files(hand=("digital twin",))
        from chitragupta.core.corpus.discover import _app

        payload = _app.build_app_payload(GRAPH, TOPIC_SET, {})
        nodes = json.loads(json.dumps(GRAPH))["topics"]
        _origin.annotate(nodes)
        assert {t["label"]: t["origin"] for t in payload["topics"]} == {
            t["label"]: t["origin"] for t in nodes
        }


class TestKeep:
    def filtered(self, isolated_config, origins, hand=(), extracted=()):
        prepare(isolated_config)
        write_phrase_files(hand, extracted)
        graph, topic_set = _origin.keep(GRAPH, TOPIC_SET, set(origins))
        return graph, topic_set

    def labels(self, isolated_config, origins, hand=(), extracted=()):
        graph, _ = self.filtered(isolated_config, origins, hand, extracted)
        return [t["label"] for t in graph["topics"]]

    def test_every_class_leaves_the_artefacts_alone(self, isolated_config):
        graph, topic_set = self.filtered(isolated_config, _origin.CLASSES)
        assert graph == GRAPH
        assert topic_set == TOPIC_SET

    def test_emergent_drops_the_seeded_topic(self, isolated_config):
        assert self.labels(isolated_config, {"emergent"}) == ["machine learning"]

    def test_seed_keeps_a_corroborated_topic(self, isolated_config):
        labels = self.labels(
            isolated_config, {"seed"}, hand=("digital twin",), extracted=("digital twin",)
        )
        assert labels == ["digital twin"]

    def test_keyword_keeps_a_corroborated_topic(self, isolated_config):
        labels = self.labels(
            isolated_config, {"keyword"}, hand=("digital twin",), extracted=("digital twin",)
        )
        assert labels == ["digital twin"]

    def test_keyword_drops_a_purely_hand_written_topic(self, isolated_config):
        assert self.labels(isolated_config, {"keyword"}, hand=("digital twin",)) == []

    def test_corroborated_keeps_the_intersection(self, isolated_config):
        labels = self.labels(
            isolated_config, {"corroborated"}, hand=("digital twin",), extracted=("digital twin",)
        )
        assert labels == ["digital twin"]

    def test_corroborated_keeps_nothing_else(self, isolated_config):
        assert self.labels(isolated_config, {"corroborated"}, hand=("digital twin",)) == []

    def test_an_edge_with_a_dropped_end_goes_with_it(self, isolated_config):
        graph, _ = self.filtered(isolated_config, {"emergent"})
        assert graph["edges_overlap"] == []
        assert graph["edges_semantic"] == []

    def test_the_topic_set_is_filtered_in_step(self, isolated_config):
        _, topic_set = self.filtered(isolated_config, {"emergent"})
        assert [t["label"] for t in topic_set["topics"]] == ["machine learning"]

    def test_the_stages_own_numbers_are_left_alone(self, isolated_config):
        prepare(isolated_config)
        graph = json.loads(json.dumps(GRAPH))
        graph["edges_withheld"] = [{"a": "digital twin", "b": "machine learning", "why": "gate"}]
        topic_set = json.loads(json.dumps(TOPIC_SET))
        topic_set["uncovered"] = ["quantum sensing"]
        kept_graph, kept_set = _origin.keep(graph, topic_set, {"emergent"})
        assert kept_graph["edges_withheld"] == graph["edges_withheld"]
        assert kept_set["uncovered"] == ["quantum sensing"]

    def test_a_drifted_topic_set_label_survives_the_filter(self, isolated_config):
        prepare(isolated_config)
        graph = json.loads(json.dumps(GRAPH))
        graph["topics"] = [t for t in graph["topics"] if t["label"] != "digital twin"]
        _, topic_set = _origin.keep(graph, TOPIC_SET, {"emergent"})
        assert "digital twin" in [t["label"] for t in topic_set["topics"]]

    def test_a_stored_partition_is_filtered_in_step_with_the_topics(self, isolated_config):
        prepare(isolated_config)
        graph = json.loads(json.dumps(GRAPH))
        graph["communities"] = {
            "overlap": {"partitions": {"2.0": [7, 9]}},
            "semantic": {"partitions": {"2.0": [1, 2]}},
        }
        kept, _ = _origin.keep(graph, TOPIC_SET, {"emergent"})
        assert [t["label"] for t in kept["topics"]] == ["machine learning"]
        assert kept["communities"]["overlap"]["partitions"]["2.0"] == [9]
        assert kept["communities"]["semantic"]["partitions"]["2.0"] == [2]

    def test_the_stored_path_matrices_go_rather_than_mislead(self, isolated_config):
        prepare(isolated_config)
        graph = json.loads(json.dumps(GRAPH))
        graph["paths"] = {"overlap": {"next": [[-1, 0], [0, -1]]}}
        kept, _ = _origin.keep(graph, TOPIC_SET, {"emergent"})
        assert "paths" not in kept

    def test_an_unfiltered_run_keeps_both_stored_fields(self, isolated_config):
        prepare(isolated_config)
        graph = json.loads(json.dumps(GRAPH))
        graph["paths"] = {"overlap": {"next": [[-1, 0], [0, -1]]}}
        graph["communities"] = {"overlap": {"partitions": {"2.0": [7, 9]}}}
        kept, _ = _origin.keep(graph, TOPIC_SET, set(_origin.CLASSES))
        assert kept["paths"] == graph["paths"]
        assert kept["communities"]["overlap"]["partitions"]["2.0"] == [7, 9]

    def test_the_originals_are_not_mutated(self, isolated_config):
        before = json.loads(json.dumps(GRAPH))
        self.filtered(isolated_config, {"emergent"})
        assert GRAPH == before


class TestConfigPaths:
    def test_the_annotation_reads_both_phrase_files(self, isolated_config):
        assert config.SEED_TOPICS_PATH.name.endswith(".toml")
        assert config.KEYWORDS_PATH.name.endswith(".toml")
