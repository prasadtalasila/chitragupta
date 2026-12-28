import json

import pytest

from chitragupta.core.corpus.discover import _graph, _size, build_discover
from chitragupta.core.refusals import NotFound, UsageRefused
from tests.core.corpus.test_discover import GRAPH, TOPIC_SET, prepare, write_artefacts

TWIN, LEARNING = "digital twin", "machine learning"
STORED = {
    **GRAPH,
    "paths": {"overlap": {"next": [[-1, 0], [0, -1]]}},
    "communities": {"overlap": {"partitions": {"2.0": [7, 9]}}},
}


def labels(found):
    return [topic["label"] for topic in found["topics"]]


def test_a_smaller_topic_leaves_everything_stored_by_topic():
    graph, topic_set = _size.keep_sized(STORED, TOPIC_SET, 3)
    assert labels(graph) == labels(topic_set) == [LEARNING]
    assert graph["edges_overlap"] == graph["edges_semantic"] == []
    assert graph["communities"]["overlap"]["partitions"]["2.0"] == [9]
    assert "paths" not in graph


def test_a_topic_always_kept_stays_with_its_links():
    graph, topic_set = _size.keep_sized(STORED, TOPIC_SET, 3, always=[TWIN])
    assert (graph, topic_set) == (STORED, TOPIC_SET)


def test_one_paper_changes_nothing():
    assert _size.keep_sized(STORED, TOPIC_SET, 1) == (STORED, TOPIC_SET)


def test_the_originals_are_not_mutated():
    before = json.loads(json.dumps(STORED))
    _size.keep_sized(STORED, TOPIC_SET, 3)
    assert STORED == before


def test_the_views_read_the_larger_topics_only(isolated_config):
    prepare(isolated_config)
    assert labels(build_discover(min_papers=3)) == [LEARNING]
    assert labels(build_discover(min_papers=2)) == [TWIN, LEARNING]
    assert labels(build_discover(min_papers=1, origins="emergent")) == [LEARNING]
    assert labels(build_discover(min_papers=3, origins="seed")) == []


def test_the_topic_graph_takes_it_too(isolated_config):
    prepare(isolated_config)
    assert labels(_graph.read_topic_graph(min_papers=3)) == [LEARNING]
    assert labels(_graph.read_topic_graph()) == [TWIN, LEARNING]


@pytest.mark.parametrize("ask", [build_discover, _graph.read_topic_graph])
def test_less_than_one_paper_is_refused(isolated_config, ask):
    prepare(isolated_config)
    with pytest.raises(UsageRefused) as refusal:
        ask(min_papers=0)
    assert str(refusal.value) == "--min-papers must be 1 or more."


def test_a_path_does_not_compose_with_it(isolated_config):
    prepare(isolated_config)
    with pytest.raises(UsageRefused) as refusal:
        build_discover(path=[TWIN, LEARNING], family="overlap", min_papers=2)
    assert str(refusal.value) == (
        "--path walks the stored next-hop matrices, which are indexed over the whole graph -- "
        "it does not compose with --origins or --min-papers."
    )


def test_a_path_with_one_paper_or_more_is_the_whole_graph(isolated_config):
    prepare(isolated_config)
    write_artefacts(isolated_config, graph=GRAPH)
    with pytest.raises(NotFound):
        build_discover(path=[TWIN, LEARNING], family="overlap", min_papers=1)


def test_a_paper_only_in_smaller_topics_says_why(isolated_config):
    prepare(isolated_config)
    with pytest.raises(NotFound) as refusal:
        build_discover(paper="p1", min_papers=3)
    assert str(refusal.value) == "p1 is in no topic -- each of its topics has fewer than 3 papers"
