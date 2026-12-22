import pytest

from chitragupta.core.corpus.citations import build_citations
from chitragupta.core.refusals import UsageRefused
from tests.citations_project import SOURCE, ids, plant_network, with_attribute, without_attribute

CASES = [
    ([], 11, []),
    (["cited_by_count:10.."], 9, [("cited_by_count", 1)]),
    (["fwci:1.."], 8, [("fwci", 2)]),
    (["kind:external", "maybe_corpus:unknown"], 5, []),
    (["maybe_corpus:known"], 1, []),
    (["corpus_links:4.."], 2, []),
    (["corpus_cites:3.."], 4, []),
    (["retracted:true"], 1, [("retracted", 1)]),
    (["retracted:YES"], 1, [("retracted", 1)]),
    (["retracted:unknown"], 1, []),
    (["matched:no"], 1, [("matched", 6)]),
    (["matched:false"], 1, [("matched", 6)]),
    (["year:2024.."], 3, []),
    (["year:..2018"], 2, []),
    (["year:2023"], 3, []),
    (["year:2017..2018", "year:2026"], 3, []),
    (["fwci:1.1..1.2"], 2, [("fwci", 2)]),
    (["work_type:review", "work_type:article"], 10, [("work_type", 1)]),
    (["work_type:review", "work_type:unknown"], 3, []),
    (["work_type:review", "work_type:known"], 10, []),
    (["WORK_TYPE:Review"], None, "no attribute"),
    (["work_type:Review"], 2, [("work_type", 1)]),
    (["title:survey of twin"], 1, []),
    (["title: Survey of Twin "], 1, []),
    (["authors:vera vang"], 1, []),
]


def hidden(payload):
    return [(each["name"], each["count"]) for each in payload["hidden_unknown"]]


@pytest.mark.parametrize("filters, count, unknown", CASES)
def test_filters(citations_corpus, filters, count, unknown):
    if count is None:
        with pytest.raises(UsageRefused, match=unknown):
            build_citations(filters=filters)
        return
    payload = build_citations(filters=filters)
    assert (len(payload["papers"]), payload["total"]) == (count, 11)
    assert hidden(payload) == unknown
    assert payload["hidden_unknown_total"] == sum(number for _, number in unknown)


@pytest.mark.parametrize(
    "find, found",
    [
        ("TWIN maintenance", ["W1000000004"]),
        ("w1000000004", ["W1000000004"]),
        ("krogh 2026", ["W1000000004"]),
        ("vang surveys", ["W1000000004"]),
        ("twin nowhere", []),
    ],
)
def test_find_needs_every_word_in_the_id_name_or_any_text_value(citations_corpus, find, found):
    assert ids(build_citations(find=find)) == found


def test_a_blank_find_finds_everything(citations_corpus):
    payload = build_citations(find="  ")
    assert (len(payload["papers"]), payload["find"]) == (11, None)
    assert build_citations(find=" twin  maintenance ")["find"] == "twin maintenance"


def test_a_text_filter_may_hold_the_list_separator(citations_corpus):
    plant_network(SOURCE.replace("Shadow Models for", "Shadow; Models for"))
    assert ids(build_citations(filters=["title:shadow; models"])) == ["W1000000001"]


def test_a_filter_on_an_attribute_added_yesterday_works(citations_corpus):
    with_attribute("h index", "integer", {"W1000000001": 12, "W1000000002": 9})
    payload = build_citations(filters=["h index:10.."])
    assert ids(payload) == ["W1000000001"]
    assert hidden(payload) == [("h index", 9)]


def test_the_longest_name_wins_when_a_name_holds_a_colon(citations_corpus):
    with_attribute("year:online", "integer", {"W1000000001": 2016})
    assert ids(build_citations(filters=["year:online:2016"])) == ["W1000000001"]
    assert ids(build_citations(filters=["year:2017"])) == ["W1000000001"]


def test_a_paper_failing_a_known_filter_is_not_counted_as_unknown(citations_corpus):
    assert hidden(build_citations(filters=["fwci:1..", "year:2021"])) == []
    assert hidden(build_citations(filters=["fwci:1..", "maybe_corpus:known"])) == []
    assert hidden(build_citations(filters=["fwci:1.."], find="iversen")) == []


def test_unknown_in_two_filters_counts_once_in_the_total(citations_corpus):
    payload = build_citations(filters=["fwci:1..", "cited_by_count:10..", "fwci:..0.5"])
    assert hidden(payload) == [("fwci", 2), ("cited_by_count", 1)]
    assert payload["hidden_unknown_total"] == 2


@pytest.mark.parametrize("desc", [False, True])
def test_unknown_values_sort_last_both_ways(citations_corpus, desc):
    found = ids(build_citations(sort="fwci", desc=desc))
    assert found[-2:] == ["sample_dt_sync_2023", "sample_ml_anomaly_2023"]
    assert found[0] == ("W1000000001" if desc else "W1000000005")


def test_default_sort_is_corpus_links_descending_then_name(citations_corpus):
    payload = build_citations()
    assert (payload["sort"], payload["desc"]) == ("corpus_links", True)
    assert ids(payload) == [
        "W1000000001",
        "W1000000004",
        "W1000000006",
        "W1000000002",
        "W1000000003",
        "W1000000005",
        "sample_dt_overview_2024",
        "sample_std_interop_2021",
        "sample_dt_factory_2022",
        "sample_dt_sync_2023",
        "sample_ml_anomaly_2023",
    ]


def test_sort_takes_any_field_or_name(citations_corpus):
    assert ids(build_citations(sort="year"))[0] == "W1000000001"
    assert ids(build_citations(sort="name"))[0] == "W1000000006"
    assert ids(build_citations(sort="name", desc=True))[0] == "sample_std_interop_2021"
    assert ids(build_citations(sort="authors"))[0] == "sample_dt_overview_2024"
    assert ids(build_citations(sort="retracted", desc=True))[0] == "W1000000003"
    with pytest.raises(UsageRefused, match="no attribute h_index"):
        build_citations(sort="h_index")


def test_sort_by_name_is_the_papers_name_whatever_the_file_declares(citations_corpus):
    with_attribute("name", "integer", {"W1000000001": 1})
    assert ids(build_citations(sort="name"))[0] == "W1000000006"


@pytest.mark.parametrize(
    "bad",
    [
        "year",
        "year:",
        "year: ",
        "year:abc",
        "year:..",
        "year:nan",
        "year:2020..inf",
        "year:2024..2020",
        "retracted:maybe",
        "h_index:3",
        ":3",
    ],
)
def test_a_bad_filter_is_a_usage_refusal(citations_corpus, bad):
    with pytest.raises(UsageRefused):
        build_citations(filters=[bad])


def test_an_unknown_name_is_told_this_files_names(citations_corpus):
    without_attribute("fwci")
    with pytest.raises(UsageRefused) as refused:
        build_citations(filters=["fwci:3"])
    said = str(refused.value)
    assert "no attribute fwci" in said and "corpus_links, " in said and "work_type" in said


def test_the_payload_repeats_the_filters_without_doubles(citations_corpus):
    payload = build_citations(filters=["year: 2023", "year:2023", "kind:corpus"])
    assert payload["filters"] == ["year:2023", "kind:corpus"]
