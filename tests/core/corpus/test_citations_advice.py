import pytest

from chitragupta.core import config
from chitragupta.core.corpus.citations import build_citations
from tests.citations_project import SOURCE, plant_network, with_attribute

BUILD = "chitragupta-importer network --out papers"
UNMATCHED = "sample_ml_anomaly_2023"
FIX = (
    "To fix it, add the DOI in your reference manager and import again, or pin its "
    f"OpenAlex ID in papers/openalex.lock. Then rebuild the network: {BUILD}"
)
NOT_IN_LEDGER = "Not in the ledger. A corpus sync records it if it is still in your bibliography."


def advice(name):
    return build_citations(paper=name)["advice"]


def test_an_outside_paper_cannot_be_cited(citations_corpus):
    assert advice("W1000000004") == [
        "Not in your corpus, so a draft cannot cite it. To use it, add it to your "
        "reference manager, import, then sync."
    ]


def test_an_outside_paper_that_may_be_ones_own_is_not_to_be_added(citations_corpus):
    assert advice("W1000000006") == [
        f"This may be your own {UNMATCHED}, which has no OpenAlex match yet."
    ]


def test_a_matched_paper_in_the_ledger_needs_none(citations_corpus):
    assert advice("sample_dt_sync_2023") == []


def test_a_file_that_does_not_say_matched_gives_none(citations_corpus):
    plant_network(SOURCE.replace('<attvalue for="14" value="false" />', ""))
    assert advice(UNMATCHED) == []


def test_a_paper_whose_work_another_holds_gets_no_doi_advice(citations_corpus):
    with_attribute("same_work_as", "string", {UNMATCHED: "sample_dt_sync_2023"})
    assert advice(UNMATCHED) == [
        "Not matched to an OpenAlex paper: sample_dt_sync_2023 already holds the same work. "
        "If they are one paper, keep one of them in your reference manager and import again. "
        f"Then rebuild the network: {BUILD}"
    ]


REASON = '<attvalue for="16" value="no-match" />'
MISSING = '<attvalue for="17" value="doi" />'


@pytest.mark.parametrize(
    "edits, given",
    [
        ({}, " Reason: no-match. Missing fields: doi."),
        ({MISSING: ""}, " Reason: no-match."),
        ({REASON: ""}, " Missing fields: doi."),
        ({REASON: "", MISSING: ""}, ""),
        (
            {MISSING: MISSING.replace("doi", "title; doi")},
            " Reason: no-match. Missing fields: title; doi.",
        ),
    ],
)
def test_an_unmatched_paper_gets_what_the_file_gives_and_the_fix(citations_corpus, edits, given):
    text = SOURCE
    for old, new in edits.items():
        assert old in text
        text = text.replace(old, new)
    plant_network(text)
    assert advice(UNMATCHED) == [f"Not matched to an OpenAlex paper.{given} {FIX}"]


def test_an_ambiguous_paper_names_the_candidates_to_pin(citations_corpus):
    plant_network(SOURCE.replace('value="no-match"', 'value="ambiguous"'))
    assert advice(UNMATCHED) == [
        f"Not matched to an OpenAlex paper. Reason: ambiguous. Missing fields: doi. {FIX}"
    ]
    source = SOURCE.replace('value="no-match"', 'value="ambiguous"')
    with_attribute("candidates", "string", {UNMATCHED: "W1000000007; W1000000008"}, source)
    assert advice(UNMATCHED) == [
        "Not matched to an OpenAlex paper. Reason: ambiguous. Missing fields: doi. "
        "To fix it, add the DOI in your reference manager and import again, or pin its "
        "OpenAlex ID in papers/openalex.lock; the candidates are W1000000007, W1000000008. "
        f"Then rebuild the network: {BUILD}"
    ]


def test_a_paper_not_in_the_ledger_comes_last(citations_unsynced):
    assert advice("sample_dt_sync_2023") == [NOT_IN_LEDGER]
    assert [each.split(".")[0] for each in advice(UNMATCHED)] == [
        "Not matched to an OpenAlex paper",
        "Not in the ledger",
    ]


def test_paths_with_a_space_are_quoted_in_the_command(citations_corpus, monkeypatch, tmp_path):
    folder = tmp_path / "my papers"
    folder.mkdir()
    moved = config.CITATION_NETWORK_PATH.rename(folder / "citation-network.gexf")
    monkeypatch.setattr(config, "CITATION_NETWORK_PATH", moved)
    (said,) = advice(UNMATCHED)
    assert "in my papers/openalex.lock. " in said
    assert said.endswith("network --out 'my papers'")
