import pytest

from chitragupta.core.review._citing import citing
from tests.conftest import REPO_ROOT

OVERVIEW, SYNC = "sample_dt_overview_2024", "sample_dt_sync_2023"
SURVEY = REPO_ROOT / "docs/examples/sample-project/content/drafts/dt-overview/survey.md"


def _claims(text, latex=False):
    return [(each.line, each.citekey, each.claim) for each in citing(text, latex=latex)]


def test_each_citation_in_a_paragraph_takes_its_own_sentence():
    text = f"Models mirror assets [@{OVERVIEW}].\nShadows only observe [@{OVERVIEW}].\n"
    assert _claims(text) == [
        (1, OVERVIEW, "Models mirror assets."),
        (2, OVERVIEW, "Shadows only observe."),
    ]


def test_two_sentences_on_one_line_are_two_entries():
    text = f"Models mirror [@{OVERVIEW}]. Shadows observe [@{OVERVIEW}]."
    assert _claims(text) == [(1, OVERVIEW, "Models mirror."), (1, OVERVIEW, "Shadows observe.")]


def test_one_key_twice_in_a_sentence_is_one_entry_with_two_places():
    [only] = citing(f"Twins mirror assets [@{OVERVIEW}] and states [@{OVERVIEW}].")
    assert len(only.places) == 2


def test_two_keys_in_one_sentence_share_its_sentence_and_claim():
    first, second = citing(f"Twins drift [@{OVERVIEW}; @{SYNC}].")
    assert (first.citekey, second.citekey) == (OVERVIEW, SYNC)
    assert (first.sentence, first.claim, first.span) == (
        second.sentence,
        second.claim,
        second.span,
    )


def test_a_list_items_second_sentence_is_its_own_claim():
    text = f"- Item one [@{OVERVIEW}]. Then two\n  wrapped [@{OVERVIEW}]."
    assert [claim for _, _, claim in _claims(text)] == ["Item one.", "Then two wrapped."]


def test_identical_sentences_in_one_list_item_are_one_entry():
    [only] = citing(f"- Twins drift [@{SYNC}]. Twins drift [@{SYNC}].")
    assert len(only.places) == 2


def test_a_citation_after_the_full_stop_has_an_empty_claim():
    assert _claims(f"Twins drift. [@{SYNC}]") == [(1, SYNC, "")]


@pytest.mark.parametrize("ending", ["\r\n", "\n"])
def test_lines_end_at_a_newline_only(ending):
    text = f"One{chr(0x2028)}two.{ending}{ending}Twins drift [@{SYNC}].{ending}"
    [only] = citing(text)
    assert (only.line, only.span["from_line"], only.span["from_col"]) == (3, 3, 0)


def test_the_sample_survey_gives_each_citation_its_own_sentence():
    text = SURVEY.read_text(encoding="utf-8")
    found = {(line, key): claim for line, key, claim in _claims(text)}
    assert len(found) == 20
    assert found[(14, OVERVIEW)].startswith("The distinction is one of data flow")


def test_a_key_on_a_wrapped_latex_commands_later_line_takes_that_lines_block():
    text = f"\\section{{Twins drift \\citep{{{OVERVIEW},\n  {SYNC}}}}}\nModels mirror. They end."
    first, second = citing(text, latex=True)
    assert (first.line, second.line) == (1, 1)
    assert (first.sentence, second.sentence) == ((1, 0), (2, 0))
    assert second.claim.endswith("Models mirror.")
    assert second.span == {"from_line": 2, "from_col": 2, "to_line": 3, "to_col": 14}


def test_a_key_that_opens_a_block_takes_its_own_sentence():
    text = f"@{OVERVIEW} shows drift. Then twins resync [@{OVERVIEW}]."
    first, second = citing(text)
    assert (first.sentence, second.sentence) == ((1, 0), (1, 1))
    assert "Then" not in first.claim


def test_a_key_in_dropped_latex_markup_takes_the_whole_block():
    text = f"\\begin{{theorem}}[\\citep{{{SYNC}}}] Twins drift. They resync."
    [only] = citing(text, latex=True)
    assert only.claim == "Twins drift. They resync."
    assert only.sentence == (1, -1)
