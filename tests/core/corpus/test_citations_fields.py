import pytest

from chitragupta.core.corpus.citations._fields import fields_of
from tests.citations_project import fields_by_name, with_attribute, without_attribute


def text_field(*values, kind="string"):
    papers = [{"values": {"note": value}} for value in values]
    return fields_of({"note": kind}, papers)[-1]


def test_fields_are_the_derived_three_then_the_files_own_in_order(citations_corpus):
    assert list(fields_by_name()) == [
        "corpus_links",
        "corpus_cites",
        "corpus_cited_by",
        "kind",
        "year",
        "cited_by_count",
        "fwci",
        "citations_recent",
        "retracted",
        "work_type",
        "subfield",
        "title",
        "authors",
        "venue",
        "doi",
        "oa_url",
        "maybe_corpus",
        "matched",
        "openalex",
        "unmatched_reason",
        "missing_fields",
    ]


@pytest.mark.parametrize(
    "name, kind",
    [
        ("corpus_links", "range"),
        ("year", "range"),
        ("fwci", "range"),
        ("retracted", "boolean"),
        ("matched", "boolean"),
        ("kind", "choice"),
        ("work_type", "choice"),
        ("subfield", "choice"),
        ("unmatched_reason", "choice"),
        ("title", "text"),
        ("doi", "text"),
    ],
)
def test_kind_follows_from_type_and_values(citations_corpus, name, kind):
    assert fields_by_name()[name]["kind"] == kind


def test_a_new_attribute_becomes_a_field_and_a_removed_one_goes(citations_corpus):
    with_attribute("h index", "integer", {"W1000000001": 12})
    assert fields_by_name()["h index"] == {
        "name": "h index",
        "label": "H index",
        "kind": "range",
        "known": 1,
        "min": 12,
        "max": 12,
        "choices": [],
    }
    without_attribute("fwci")
    assert not {"fwci", "h index"} & fields_by_name().keys()


def test_a_range_carries_its_ends_and_how_many_are_known(citations_corpus):
    field = fields_by_name()["cited_by_count"]
    assert (field["known"], field["min"], field["max"]) == (10, 4, 1840)


def test_a_choice_carries_its_values_most_frequent_first(citations_corpus):
    fields = fields_by_name()
    assert fields["work_type"]["choices"] == [
        {"value": "article", "count": 8},
        {"value": "review", "count": 2},
    ]
    assert (fields["work_type"]["min"], fields["work_type"]["max"]) == (None, None)
    assert [choice["value"] for choice in fields["subfield"]["choices"]] == [
        "Control Engineering",
        "Manufacturing",
        "Information Systems",
        "Artificial Intelligence",
    ]
    assert fields["title"]["choices"] == fields["retracted"]["choices"] == []


def test_label_of_cited_by_count_is_cited_by_count_in_words(citations_corpus):
    assert fields_by_name()["cited_by_count"]["label"] == "Cited by count"


def test_a_list_value_counts_each_item():
    field = text_field(["doi", "year"], ["doi", "doi"])
    assert field["choices"] == [{"value": "doi", "count": 2}, {"value": "year", "count": 1}]


@pytest.mark.parametrize(
    "distinct, papers, kind",
    [
        (3, 3, "choice"),
        (4, 7, "text"),
        (4, 8, "choice"),
        (100, 200, "choice"),
        (101, 1000, "text"),
    ],
)
def test_choice_limits(distinct, papers, kind):
    assert text_field(*(f"v{n % distinct}" for n in range(papers)))["kind"] == kind


@pytest.mark.parametrize("kind, shown", [("float", "range"), ("string", "choice")])
def test_an_attribute_no_paper_has_is_still_a_field(kind, shown):
    field = fields_of({"note": kind}, [{"values": {}}])[-1]
    assert (field["kind"], field["known"]) == (shown, 0)
    assert (field["min"], field["max"], field["choices"]) == (None, None, [])


def test_a_files_own_corpus_links_does_not_replace_ours(citations_corpus):
    with_attribute("corpus_links", "string", {"W1000000004": "many"})
    fields = fields_by_name()
    assert list(fields)[:4] == ["corpus_links", "corpus_cites", "corpus_cited_by", "kind"]
    assert (fields["corpus_links"]["kind"], fields["corpus_links"]["max"]) == ("range", 4)
