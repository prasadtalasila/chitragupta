import pytest

from chitragupta.core import config
from chitragupta.core.corpus.citations import build_citations
from chitragupta.webapp._routes import citation_reads
from tests.citations_project import SOURCE, ids, plant_network, with_attribute
from tests.document_schemas import mismatch
from tests.webapp.conftest import AUTH

PATH = "/api/corpus/citations"
FILTERS = 200


def _get(client, **params):
    return client.get(PATH, params=params, headers=AUTH)


def _shown(client, **params):
    response = _get(client, **params)
    assert response.status_code == 200, response.json()
    body = response.json()
    assert mismatch(body, "corpus citations") is None
    return body


def _refused(client, **params):
    response = _get(client, **params)
    assert mismatch(response.json(), "refusal") is None
    return response.status_code, response.json()["refusal"]


def test_no_file_is_200_with_the_message(client, citations_corpus):
    config.CITATION_NETWORK_PATH.unlink()
    body = _shown(client)
    assert body["view"] == "no_network"
    assert body["path"] == "papers/citation-network.gexf"
    assert body["build"] == "chitragupta-importer network --out papers"
    assert body["message"].startswith("No citation network yet.")


def test_no_filter_is_the_whole_network(client, citations_corpus):
    body = _shown(client)
    assert (body["view"], len(body["papers"]), body["total"]) == ("network", 11, 11)
    assert (body["sort"], body["desc"]) == ("corpus_links", True)


def test_filters_reach_the_builder(client, citations_corpus):
    body = _shown(client, filter="cited_by_count:10..")
    assert len(body["papers"]) == 9
    assert body["filters"] == ["cited_by_count:10.."]


def test_repeated_filters(client, citations_corpus):
    asked = ["work_type:review", "work_type:article"]
    body = _shown(client, filter=asked)
    assert len(body["papers"]) == 10
    assert body["filters"] == asked


@pytest.mark.parametrize(
    "params, arguments",
    [
        ({"find": "twin maintenance"}, {"find": "twin maintenance"}),
        ({"missing": "true"}, {"missing": True}),
        ({"influential": "true"}, {"influential": True}),
        ({"fields": "true"}, {"fields": True}),
        ({"paper": "W1000000004"}, {"paper": "W1000000004"}),
        ({"sort": "year"}, {"sort": "year"}),
        ({"sort": "year", "desc": "true"}, {"sort": "year", "desc": True}),
        ({"around": ["W1000000004"], "limit": "2"}, {"around": ["W1000000004"], "limit": 2}),
    ],
)
def test_each_other_field_reaches_the_builder(client, citations_corpus, params, arguments):
    body = _shown(client, **params)
    assert body == build_citations(**arguments)
    assert body != _shown(client)


ODD_NAME = "topics: a & b"
ODD_VALUE = "R&D: 1..2 + C# = 50% \u00c5lborg / \u6570\u5b57"


def test_a_filter_of_odd_characters_arrives_as_it_was_sent(client, citations_corpus):
    with_attribute(ODD_NAME, "string", {"W1000000004": ODD_VALUE, "W1000000001": "R"})
    asked = f"{ODD_NAME}:{ODD_VALUE}"
    body = _shown(client, filter=asked)
    assert body == build_citations(filters=[asked])
    assert ids(body) == ["W1000000004"]
    assert body["filters"] == [asked]


def test_every_value_of_the_longest_tick_lists_can_be_ticked(client, citations_corpus):
    asked = [f"work_type:value {number}" for number in range(FILTERS - 1)]
    body = _shown(client, filter=[*asked, "work_type:review"])
    assert len(body["papers"]) == 2
    assert _get(client, filter=[*asked, "work_type:review", "year:2020"]).status_code == 422


def test_bad_file_is_422_with_the_reason(client, citations_corpus):
    plant_network(SOURCE.replace("version=1", "version=2"))
    status, refusal = _refused(client)
    assert (status, refusal["exit_code"]) == (422, 1)
    assert refusal["message"] == (
        f"{config.CITATION_NETWORK_PATH} is format version 2; this chitragupta reads version 1"
    )


def test_unknown_paper_is_404(client, citations_corpus):
    status, refusal = _refused(client, paper="W1999999999")
    assert (status, refusal["reason"]) == (404, "not_found")
    assert refusal["message"] == "W1999999999 is not in the citation network."


def test_unknown_attribute_is_400_and_lists_the_names(client, citations_corpus):
    status, refusal = _refused(client, filter="colour:red")
    assert (status, refusal["reason"]) == (400, "usage")
    names = [field["name"] for field in _shown(client, fields="true")["fields"]]
    assert refusal["message"] == (
        f"The network has no attribute colour. It has: {', '.join(names)}."
    )


def test_both_presets_are_refused(client, citations_corpus):
    status, refusal = _refused(client, missing="true", influential="true")
    assert (status, refusal["reason"]) == (400, "usage")


def test_the_view_runs_on_the_ordinary_lane():
    (route,) = citation_reads.ROUTES
    assert not route.pooled
