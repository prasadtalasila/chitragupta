import pytest

from chitragupta.core.draft import style_check, style_paragraphs, style_rules
from chitragupta.core.draft.style_occurrences import group, group_id, occurrence_id
from chitragupta.core.review.agenda import _items_findings, _sources
from tests.core.draft.test_style_argument import write
from tests.core.draft.test_style_occurrences import python
from tests.core.draft.test_style_paragraphs import A, B, OTHER, draft_of


@pytest.fixture(autouse=True)
def no_vale(monkeypatch):
    monkeypatch.setattr(style_check, "run_vale", lambda _draft, _language: [])
    monkeypatch.setattr(style_check.style_profile_check, "profile_findings", lambda _d: ([], []))


def labored(tmp_path, text):
    report = style_check.check(write(tmp_path, text), "en-GB", propose=False)
    return [f for f in report["findings"] if f["rule"] == "chitragupta.LaboredPoint"]


def ids(tmp_path, text):
    return [o["id"] for f in labored(tmp_path, text) for o in f["occurrences"]]


def test_the_check_runs_the_rule():
    assert style_paragraphs.findings in style_rules.PYTHON_CHECKS


def test_places_and_suggestions_are_the_occurrences(tmp_path):
    [found] = labored(tmp_path, draft_of(A, B))
    [occurrence] = found["occurrences"]
    assert [place["line"] for place in occurrence["places"]] == [3, 5]
    assert occurrence["suggestions"][0]["line"] == 5
    assert not {"basis", "places", "suggestions"} & set(found)
    assert "basis" not in occurrence
    assert found["repair"] == "review"


def test_the_agenda_leaves_it_to_a_person(tmp_path):
    source = _sources.StyleSource(True, False, {"findings": labored(tmp_path, draft_of(A, B))})
    [item] = _items_findings.prose_items(source, [])
    assert item.unattended is False


def test_an_edit_elsewhere_keeps_the_id(tmp_path):
    [before] = ids(tmp_path, draft_of(A, B))
    assert ids(tmp_path, draft_of("A new opening line.", A, OTHER, B)) == [before]
    assert before in ids(tmp_path, draft_of(A, B, f"Again, {A}"))


def test_a_renamed_citekey_keeps_the_id(tmp_path):
    text = draft_of(A, B)
    renamed = text.replace("smith_simply_2020", "jones_novel_2021")
    [before] = ids(tmp_path, text)
    assert ids(tmp_path, renamed) == [before]


@pytest.mark.parametrize(
    "change", [("survey were", "review were"), ("not control", "never control")]
)
def test_an_edit_to_either_compared_sentence_changes_the_id(tmp_path, change):
    text = draft_of(A, B)
    assert change[0] in text
    assert ids(tmp_path, text.replace(*change)) != ids(tmp_path, text)


def test_a_finding_with_no_basis_hashes_its_sentence_as_before():
    [found] = group([python("tab", 1)], "Some Line.\n")
    expected = occurrence_id(group_id("chitragupta.TableNoCaption", "tab"), "some line.", 0)
    assert found["occurrences"][0]["id"] == expected
