import pytest

from chitragupta.core.review import _sources_render as render

DIGEST = "3cb72760003045505d74ae438651e4bf04c78b45ffbb7a33d4331bac088616a4"
KEY = "sample_dt_overview_2024"


def _card(**changes):
    card = {
        "id": "a1",
        "line": 4,
        "citekey": KEY,
        "claim": "Twins mirror assets.",
        "band": "supported",
        "state": "supported",
        "passage": {"page": 2, "text": "Twins mirror.", "digest": DIGEST, "index": 1, "count": 3},
        "support": None,
        "note": None,
        "agenda_ids": [],
    }
    card.update(changes)
    return card


def _support(**changes):
    support = {
        "score": 0.88,
        "same_passage": True,
        "passage": None,
        "passage_known": True,
        "stale": False,
    }
    support.update(changes)
    return support


def _text(card):
    return "\n".join(render.card_lines(card))


def test_a_located_passage_prints_with_its_place_and_how_to_see_it():
    text = _text(_card())
    assert "p. 2 · passage [1] of 3" in text
    assert "  | Twins mirror." in text
    assert f"--passage {DIGEST[:8]} --context 1" in text


@pytest.mark.parametrize(
    "changes, said",
    [
        ({"note": "no parsed text"}, "source unavailable: no parsed text"),
        ({"state": "edited", "band": None, "passage": None}, "edited since the last check"),
        ({"passage": None}, "no passage shares a distinctive word"),
        (
            {"passage": {"page": 3, "text": None, "digest": None, "index": None, "count": 4}},
            "p. 3, a whole page: not quotable",
        ),
        (
            {"passage": {"page": 3, "text": "x", "digest": DIGEST, "index": None, "count": 4}},
            "this passage is no longer in the paper",
        ),
    ],
)
def test_each_kind_of_passage_says_what_it_is(changes, said):
    card = _card(**changes)
    assert said in _text(card)
    if card["passage"] is None or (card["passage"]["digest"] and card["passage"]["index"] is None):
        assert _text(card).endswith(f"python -m chitragupta.draft paper {KEY}")


@pytest.mark.parametrize(
    "support, said",
    [
        (None, "entailment: support not run"),
        (_support(score=None, stale=True), "support not run since this sentence changed"),
        (_support(score=None), "not scored: no readable passage"),
        (_support(), "entailment: 0.88\n"),
        (
            _support(same_passage=False, passage_known=False),
            "entailment: 0.88 · scored passage not recorded: re-run review support",
        ),
        (
            _support(same_passage=False, passage={"page": 6}),
            "entailment: 0.88 · p. 6 -- the 0.88 is for a different passage, on p. 6",
        ),
    ],
)
def test_entailment_is_a_bare_number_or_why_there_is_none(support, said):
    assert said in _text(_card(support=support))


def test_a_check_card_says_to_read_the_passage():
    assert render.CHECK in _text(_card(state="check"))
    assert render.CHECK not in _text(_card())


def test_an_edited_card_has_no_wording_band():
    assert "wording: not checked since this sentence changed" in _text(
        _card(state="edited", band=None, passage=None)
    )


def test_an_unchecked_card_says_its_wording_is_not_checked_yet():
    text = _text(_card(state="unchecked", band=None, passage=None))
    assert "  wording: not checked yet\n" in text


@pytest.mark.parametrize("page, ending", [(3, " --page 3"), (None, "")])
def test_a_whole_page_match_is_seen_by_its_page(page, ending):
    passage = {"page": page, "text": None, "digest": None, "index": None, "count": 4}
    command = f"python -m chitragupta.draft paper {KEY}{ending}"
    assert _text(_card(passage=passage)).endswith(f"see the source: {command}")


def test_a_line_with_no_card_says_so():
    assert render.render([], 7) == "no citation on line 7\n"
    assert render.render([_card(), _card(line=4)], 4).count("line 4:") == 2
