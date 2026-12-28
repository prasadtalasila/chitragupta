import pytest

from chitragupta.cli.corpus import citations
from chitragupta.core.corpus.citations import build_citations
from tests.citations_project import SOURCE, SPACE, ElementTree, with_edges, without_attribute

A = "sample_dt_factory_2022"
B = "sample_dt_overview_2024"
C = "sample_dt_sync_2023"
D = "sample_ml_anomaly_2023"
E = "sample_std_interop_2021"


def plant(years, *edges, kind="integer"):
    root = ElementTree.fromstring(SOURCE)
    declared = root.find(f"{SPACE}graph/{SPACE}attributes")
    year = next(each for each in declared if each.get("title") == "year")
    year.set("type", kind)
    for node in root.iter(f"{SPACE}node"):
        values = node.find(f"{SPACE}attvalues")
        for value in [each for each in values if each.get("for") == year.get("id")]:
            values.remove(value)
        if node.get("id") in years:
            given = {"for": year.get("id"), "value": str(years[node.get("id")])}
            ElementTree.SubElement(values, f"{SPACE}attvalue", given)
    with_edges(*edges, source=ElementTree.tostring(root, encoding="unicode"))


def estimate(name=A):
    return build_citations(paper=name)["estimated_year"]


@pytest.mark.parametrize(
    "years, edges, found",
    [
        (
            {B: 2005, C: 2011, D: 2022, E: 2024},
            [(A, B), (A, C), (D, A), (E, A)],
            (2017, 2011, 2022),
        ),
        ({B: 2020, C: 2023}, [(B, A), (C, A)], (2020, None, 2020)),
        ({B: 2018, C: 2009}, [(A, B), (A, C)], (2018, 2018, None)),
        ({B: 2020, C: 2016}, [(A, B), (C, A)], (2018, 2020, 2016)),
    ],
)
def test_a_missing_year_is_placed_between_its_neighbours(citations_corpus, years, edges, found):
    plant(years, *edges)
    year, after, before = found
    assert estimate() == {"year": year, "after": after, "before": before}


def test_no_dated_neighbour_gives_none(citations_corpus):
    plant({D: 2020}, (A, B), (C, A))
    assert estimate() is None


def test_a_paper_with_a_year_is_not_estimated(citations_corpus):
    plant({A: 2020, B: 2010}, (A, B), (A, C))
    assert estimate() is None
    years = build_citations(around=[A])["around"]["years"]
    assert list(years) == [C]


def test_the_whole_network_counts_and_not_what_is_shown(citations_corpus):
    plant({A: 2020, B: 2010, D: 2016}, (A, C), (C, B), (D, C))
    payload = build_citations(around=[A], limit=2)
    assert payload["around"]["years"] == {C: {"year": 2013, "after": 2010, "before": 2016}}


def test_a_paper_without_an_estimate_is_left_out(citations_corpus):
    plant({}, (A, C))
    assert build_citations(around=[A])["around"]["years"] == {}


def test_a_file_without_years_estimates_none(citations_corpus):
    without_attribute("year")
    assert estimate() is None
    assert build_citations(around=[A])["around"]["years"] == {}


def test_years_that_are_text_are_not_read(citations_corpus):
    plant({B: "in press"}, (A, B), kind="string")
    assert estimate() is None


@pytest.mark.parametrize(
    "edges, said",
    [
        ([(A, B), (D, A)], "about 2017 (cites a paper from 2011, first cited in 2022; "),
        ([(A, B)], "about 2011 (cites a paper from 2011; "),
        ([(D, A)], "about 2022 (first cited in 2022; "),
    ],
)
def test_the_text_says_where_an_estimate_comes_from(citations_corpus, capsys, edges, said):
    plant({B: 2011, D: 2022}, *edges)
    assert citations.main(["--paper", A]) == 0
    assert f"\nYear: {said}your bibliography gives none)\n" in capsys.readouterr().out


def test_a_paper_outside_the_corpus_is_not_said_to_lack_a_bibliography_entry(
    citations_corpus, capsys
):
    plant({B: 2011}, ("W1000000001", B))
    assert citations.main(["--paper", "W1000000001"]) == 0
    said = "\nYear: about 2011 (cites a paper from 2011; the network gives none)\n"
    assert said in capsys.readouterr().out
