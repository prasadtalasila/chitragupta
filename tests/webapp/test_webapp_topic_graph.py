import pytest

from chitragupta.core.corpus.discover import _data, _graph, _origin, _render
from tests.core.corpus.test_discover import prepare
from tests.document_schemas import mismatch
from tests.webapp.conftest import AUTH

PATH = "/api/corpus/discover/graph"


def _get(client, **params):
    return client.get(PATH, params=params, headers=AUTH)


def test_the_graph_is_the_joined_graph_of_every_origin(client, isolated_config):
    prepare(isolated_config)
    response = _get(client)
    assert response.status_code == 200
    body = response.json()
    assert body == _graph.topic_graph_of(set(_origin.CLASSES))
    assert {"edges_withheld", "communities", "paths"} & set(body) == set()
    assert body["origins"] == list(_origin.CLASSES)
    assert mismatch(body, "api/topic-graph") is None


def test_origins_filters_the_topics_and_names_the_classes_shown(client, isolated_config):
    prepare(isolated_config)
    body = _get(client, origins="emergent").json()
    assert body["origins"] == ["emergent"]
    assert {topic["origin"] for topic in body["topics"]} <= {"emergent"}
    assert len(body["topics"]) < len(_get(client).json()["topics"])
    assert mismatch(body, "api/topic-graph") is None


def test_min_papers_leaves_out_the_smaller_topics(client, isolated_config):
    prepare(isolated_config)
    body = _get(client, min_papers="3").json()
    assert [topic["label"] for topic in body["topics"]] == ["machine learning"]
    assert _get(client, min_papers="0").status_code == 400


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


def test_each_family_carries_the_cores_reading_of_its_stored_brokerage(
    client, isolated_config, monkeypatch
):
    prepare(isolated_config)
    stored = {
        "overlap": {"degree": 2, "ego_density": 1.0, "effective_size": 1.0, "constraint": 0.9},
        "semantic": {"degree": 1, "ego_density": None, "effective_size": 1.0, "constraint": None},
    }
    loaded = _data.load_graph()
    loaded["topics"][0]["analysis"] = stored
    monkeypatch.setattr(_data, "load_graph", lambda: loaded)
    body = _get(client).json()
    first, *rest = body["topics"]
    assert first["roles"] == {"overlap": "theme", "semantic": "single"}
    assert all("roles" not in topic for topic in rest)
    assert mismatch(body, "api/topic-graph") is None


@pytest.mark.parametrize(
    "stats, role",
    [
        ({"degree": 0, "ego_density": None}, "none"),
        ({"degree": 1, "ego_density": None}, "single"),
        ({"degree": 3, "ego_density": 0.5}, "theme"),
        ({"degree": 3, "ego_density": 0.2}, "bridge"),
    ],
)
def test_the_reading_follows_the_ego_density(stats, role):
    assert _render.role(stats) == role
