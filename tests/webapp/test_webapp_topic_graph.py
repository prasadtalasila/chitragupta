import pytest

from chitragupta.core.corpus.discover import _graph, _origin
from tests.core.corpus.test_discover import prepare
from tests.document_schemas import mismatch
from tests.webapp.conftest import AUTH

PATH = "/api/corpus/discover/graph"


def _get(client, **params):
    return client.get(PATH, params=params, headers=AUTH)


def test_the_graph_is_the_apps_payload_without_what_only_the_app_reads(client, isolated_config):
    prepare(isolated_config)
    response = _get(client)
    assert response.status_code == 200
    body = response.json()
    whole = _graph.topic_graph_of(set(_origin.CLASSES))
    assert body == {key: value for key, value in whole.items() if key not in _graph.APP_ONLY}
    assert set(_graph.APP_ONLY) & set(body) == set()
    assert body["origins"] == list(_origin.CLASSES)
    assert mismatch(body, "api/topic-graph") is None


def test_origins_filters_the_topics_and_names_the_classes_shown(client, isolated_config):
    prepare(isolated_config)
    body = _get(client, origins="emergent").json()
    assert body["origins"] == ["emergent"]
    assert {topic["origin"] for topic in body["topics"]} <= {"emergent"}
    assert len(body["topics"]) < len(_get(client).json()["topics"])
    assert mismatch(body, "api/topic-graph") is None


def test_an_unknown_origin_is_refused_in_the_clis_words(client, isolated_config):
    prepare(isolated_config)
    response = _get(client, origins="nowhere")
    assert response.status_code == 400
    refusal = response.json()["refusal"]
    assert refusal["reason"] == "usage"
    assert "--origins takes any of: seed, keyword, corroborated, emergent" in refusal["message"]


@pytest.mark.parametrize("params", [{"origins": ""}, {"family": "overlap"}])
def test_an_empty_origins_or_another_parameter_is_refused(client, isolated_config, params):
    prepare(isolated_config)
    assert _get(client, **params).status_code == 422


@pytest.mark.usefixtures("isolated_config")
def test_missing_artefacts_are_refused_naming_the_stage(client):
    response = _get(client)
    assert response.status_code == 404
    assert "topic-graph" in response.json()["refusal"]["message"]
