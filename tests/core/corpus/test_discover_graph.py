import json

import pytest

from chitragupta.core import config
from chitragupta.core.corpus.discover import _data, _graph

from tests.core.corpus.test_discover import GRAPH, TOPIC_SET, prepare


def write_phrase_files(hand=(), extracted=()):
    if hand:
        lines = ", ".join(f'"{phrase}"' for phrase in hand)
        config.SEED_TOPICS_PATH.write_text(f"topics = [{lines}]\n", encoding="utf-8")
    if extracted:
        lines = ", ".join(f'"{phrase}"' for phrase in extracted)
        config.KEYWORDS_PATH.write_text(f"topics = [{lines}]\n", encoding="utf-8")


class TestJoin:
    def test_every_graph_node_carries_members_titles_and_links(self, isolated_config):
        prepare(isolated_config)
        payload = _graph.build_topic_graph(GRAPH, TOPIC_SET, {"digital twin": ["twin"]})
        dt = next(t for t in payload["topics"] if t["label"] == "digital twin")
        assert [m["citekey"] for m in dt["members"]] == ["p1", "p2"]
        assert dt["members"][0]["title"] == "Title of p1"
        assert dt["linked"]["overlap"][0]["shared"] == ["p2"]
        assert payload["hierarchy"] == GRAPH["hierarchy"]

    def test_a_graph_node_the_topic_set_does_not_know_refuses(self, isolated_config):
        prepare(isolated_config)
        topic_set = json.loads(json.dumps(TOPIC_SET))
        topic_set["topics"] = [t for t in topic_set["topics"] if t["label"] != "digital twin"]
        with pytest.raises(_data.MissingArtefact, match="drifted"):
            _graph.build_topic_graph(GRAPH, topic_set, {})

    def test_an_empty_topic_set_needs_no_ledger(self, isolated_config):
        empty = {"n_docs": 0, "topics": []}
        graph = {
            "n_docs": 0,
            "topics": [],
            "edges_overlap": [],
            "edges_semantic": [],
            "hierarchy": [],
        }
        payload = _graph.build_topic_graph(graph, empty, {})
        assert payload["topics"] == []

    def test_uncovered_seeds_travel_with_the_graph(self, isolated_config):
        prepare(isolated_config)
        topic_set = json.loads(json.dumps(TOPIC_SET))
        topic_set["uncovered"] = ["swarm robotics"]
        payload = _graph.build_topic_graph(GRAPH, topic_set, {})
        assert payload["uncovered"] == ["swarm robotics"]

    def test_an_artefact_predating_the_field_defaults_to_none_uncovered(self, isolated_config):
        prepare(isolated_config)
        topic_set = {k: v for k, v in json.loads(json.dumps(TOPIC_SET)).items() if k != "uncovered"}
        assert _graph.build_topic_graph(GRAPH, topic_set, {})["uncovered"] == []

    def test_stored_analysis_travels_per_topic(self, isolated_config):
        prepare(isolated_config)
        graph = json.loads(json.dumps(GRAPH))
        block = {
            "overlap": {"degree": 1, "ego_density": None, "effective_size": 1.0, "constraint": 1.0}
        }
        graph["topics"][0]["analysis"] = block
        graph["topics"][1]["analysis"] = block
        payload = _graph.build_topic_graph(graph, TOPIC_SET, {})
        assert payload["topics"][0]["analysis"] == block
        older = _graph.build_topic_graph(GRAPH, TOPIC_SET, {})
        assert all("analysis" not in t for t in older["topics"])


class TestOrigins:
    def origin(self, isolated_config, hand=(), extracted=()) -> dict:
        prepare(isolated_config)
        write_phrase_files(hand, extracted)
        payload = _graph.build_topic_graph(GRAPH, TOPIC_SET, {})
        return {t["label"]: t["origin"] for t in payload["topics"]}

    def test_a_hand_written_phrase_is_a_seed(self, isolated_config):
        origins = self.origin(isolated_config, hand=("digital twin",))
        assert origins["digital twin"] == "seed"

    def test_an_extracted_phrase_is_a_keyword(self, isolated_config):
        origins = self.origin(isolated_config, extracted=("digital twin",))
        assert origins["digital twin"] == "keyword"

    def test_a_phrase_in_both_files_says_so(self, isolated_config):
        origins = self.origin(isolated_config, hand=("digital twin",), extracted=("Digital TWIN",))
        assert origins["digital twin"] == "corroborated"

    def test_emergent_stays_emergent_whatever_the_files_say(self, isolated_config):
        origins = self.origin(isolated_config, extracted=("machine learning",))
        assert origins["machine learning"] == "emergent"

    def test_a_seed_topic_in_neither_file_defaults_to_seed(self, isolated_config):
        origins = self.origin(isolated_config)
        assert origins["digital twin"] == "seed"
