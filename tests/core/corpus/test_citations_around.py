import pytest

from chitragupta.core.corpus.citations import build_citations
from chitragupta.core.refusals import UsageRefused
from tests.citations_project import ids, with_edges

A = "sample_dt_factory_2022"
B = "sample_dt_overview_2024"
C = "sample_dt_sync_2023"
D = "sample_ml_anomaly_2023"
E = "sample_std_interop_2021"
W1, W2, W3, W4 = "W1000000001", "W1000000002", "W1000000003", "W1000000004"
ONLY = "--direction, --min-cited-by, --min-cites and --limit need --around."


def links(payload):
    return {(edge["citing"], edge["cited"]) for edge in payload["edges"]}


@pytest.fixture
def small(citations_corpus):
    with_edges((A, W1), (A, W2), (C, A), (E, A), (C, W1), (D, W1), (E, C), (C, W3), (W3, W4))


def test_the_chosen_come_first_then_the_most_linked(small):
    payload = build_citations(around=[A])
    assert ids(payload) == [A, C, W1, E, W2]
    assert payload["around"]["links"] == {A: 4, C: 4, W1: 3, E: 2, W2: 1}
    assert payload["around"]["chosen"] == [A]


def test_equal_links_go_by_name_then_id(citations_corpus):
    with_edges((A, E), (A, C), (A, B))
    assert ids(build_citations(around=[A])) == [A, B, C, E]


def test_the_chosen_keep_the_order_asked_and_count_once(small):
    assert ids(build_citations(around=[W2, A, W2]))[:2] == [W2, A]


def test_cites_only_leaves_out_what_cites_it(small):
    payload = build_citations(around=[A], direction="cites")
    assert ids(payload) == [A, W1, W2]
    assert links(payload) == {(A, W1), (A, W2)}


def test_cited_by_only_leaves_out_what_it_cites(small):
    payload = build_citations(around=[A], direction="cited-by")
    assert ids(payload) == [A, C, E]
    assert links(payload) == {(C, A), (E, A)}


def test_each_direction_has_its_own_minimum(small):
    assert ids(build_citations(around=[A], min_cites=3)) == [A, C, W1, E]
    assert ids(build_citations(around=[A], min_cited_by=3)) == [A, C, W1, W2]


def test_a_paper_on_both_sides_stays_when_either_lets_it_in(citations_corpus):
    with_edges((A, C), (C, A))
    payload = build_citations(around=[A], min_cites=3)
    assert ids(payload) == [A, C]
    assert links(payload) == {(A, C), (C, A)}


def test_a_paper_that_cites_itself_is_not_linked_to_itself(citations_corpus):
    with_edges((A, A), (A, C))
    payload = build_citations(around=[A])
    assert ids(payload) == [A, C]
    assert links(payload) == {(A, C)}
    assert payload["around"]["links"][A] == 1


def test_only_links_that_touch_a_chosen_paper_are_kept(small):
    assert links(build_citations(around=[A])) == {(A, W1), (A, W2), (C, A), (E, A)}


@pytest.mark.parametrize("direction", ["both", "cites", "cited-by"])
def test_a_link_between_two_chosen_papers_is_always_kept(small, direction):
    assert (A, W1) in links(build_citations(around=[A, W1], direction=direction))


def test_a_filter_never_removes_a_chosen_paper(small):
    payload = build_citations(around=[A], filters=["kind:external"])
    assert ids(payload) == [A, W1, W2]
    assert ids(build_citations(around=[A], find="no paper says this")) == [A]


def test_limit_counts_the_chosen_and_never_drops_one(small):
    assert ids(build_citations(around=[A], limit=3)) == [A, C, W1]
    assert ids(build_citations(around=[A, C], limit=1)) == [A, C]


def test_links_go_with_the_papers_a_limit_leaves_out(small):
    assert links(build_citations(around=[A], limit=2)) == {(C, A)}


def test_total_is_before_the_limit_and_linked_before_the_filters(small):
    found = build_citations(around=[A], filters=["kind:external"], limit=2)["around"]
    assert (found["total"], found["linked"]) == (3, 5)


def test_an_unknown_id_is_reported_missing_and_the_rest_answered(small):
    payload = build_citations(around=["nothing", A])
    assert payload["around"]["missing"] == ["nothing"]
    assert payload["around"]["chosen"] == [A]
    assert ids(payload)[0] == A
    gone = build_citations(around=["nothing"])
    assert gone["papers"] == [] and gone["edges"] == []
    assert gone["around"]["total"] == 0


def test_counts_are_of_the_linked_papers(small):
    payload = build_citations(around=[A], filters=["kind:external"])
    fields = {field["name"]: field for field in payload["fields"]}
    counted = {each["value"]: each["count"] for each in fields["kind"]["choices"]}
    assert counted == {"corpus": 2, "external": 2}
    whole = {field["name"]: field for field in build_citations()["fields"]}
    assert {n: f["kind"] for n, f in fields.items()} == {n: f["kind"] for n, f in whole.items()}


def test_a_field_no_linked_paper_has_is_still_listed(citations_corpus):
    with_edges((B, C))
    payload = build_citations(around=[D])
    years = next(field for field in payload["fields"] if field["name"] == "year")
    assert (years["kind"], years["known"], years["min"], years["max"]) == ("range", 0, None, None)


def test_a_sort_orders_what_is_shown_and_not_what_is_picked(small):
    payload = build_citations(around=[A], sort="name", limit=3)
    assert set(ids(payload)) == {A, C, W1}
    names = [paper["name"].casefold() for paper in payload["papers"]]
    assert names == sorted(names)


def test_without_around_there_is_none(citations_corpus):
    assert build_citations()["around"] is None


@pytest.mark.parametrize(
    "options", [{"direction": "cites"}, {"min_cited_by": 2}, {"min_cites": 2}, {"limit": 5}]
)
def test_the_options_need_around(citations_corpus, options):
    with pytest.raises(UsageRefused) as refusal:
        build_citations(**options)
    assert str(refusal.value) == ONLY


@pytest.mark.parametrize(
    "options, said",
    [
        ({"limit": 0}, "--limit must be 1 or more."),
        ({"min_cited_by": 0}, "--min-cited-by must be 1 or more."),
        ({"min_cites": -1}, "--min-cites must be 1 or more."),
        ({"direction": "up"}, "--direction must be both, cited-by or cites."),
        ({"paper": A}, "Give --around or --paper, not both."),
        ({"fields": True}, "Give --around or --fields, not both."),
        ({"missing": True}, "Give --around or --missing, not both."),
        ({"influential": True}, "Give --around or --influential, not both."),
    ],
)
def test_around_refuses(citations_corpus, options, said):
    with pytest.raises(UsageRefused) as refusal:
        build_citations(around=[A], **options)
    assert str(refusal.value) == said
