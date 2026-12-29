import pytest

from chitragupta.core.draft._figure_places import places
from chitragupta.core.corpus.passages import Passage


def _p(text, page, label="text"):
    return Passage(page=page, words=set(), text=text, label=label)


BODY = [
    _p("Intro text", 1),
    _p("Same words", 1),
    _p("Same words", 2),
    _p("Last_word & more", 2),
    _p("| t |", 1, "table"),
]
REF = "![Image](a_artifacts/picture_000000.png)"


def _fig(page, image="a_artifacts/picture_000000.png"):
    return {"page": page, "image": image}


@pytest.mark.parametrize(
    "markdown, page, expected",
    [
        (f"Intro text\n\n{REF}\n\nSame words", 1, 1),
        (f"{REF}\n\nIntro text", 1, 0),
        (f"Same words\n\n{REF}", 2, 3),
        (f"- Last\\_word &amp; more\n\n{REF}", 2, 4),
        (f"## Intro text\n\n{REF}", 1, 1),
        (f"Nothing known\n\n{REF}", 1, 2),
        (f"| t |\n\n{REF}", 1, 2),
        ("", 2, 4),
        ("", 9, 4),
    ],
)
def test_a_figure_is_placed_by_text_on_its_own_page(markdown, page, expected):
    assert places([_fig(page)], markdown, BODY) == [expected]


def test_the_nearest_line_wins_over_a_farther_one():
    markdown = f"Intro text\n\nunknown\n\n{REF}\n\nSame words"
    assert places([_fig(1)], markdown, BODY) == [1]


def test_a_line_more_than_thirty_away_is_not_looked_at():
    far = "\n\n".join(["Intro text", *["unknown"] * 30, REF])
    assert places([_fig(1)], far, BODY) == [2]


def test_a_figure_with_no_page_goes_last():
    assert places([_fig(None)], "", BODY) == [5]


def test_a_figure_before_every_page_with_text_goes_first():
    assert places([_fig(1)], "", [_p("Later", 3)]) == [0]


def test_a_figure_with_no_image_goes_to_the_end_of_its_page():
    assert places([_fig(1, None)], f"{REF}\n\nIntro text", BODY) == [2]


def test_a_whole_page_passage_holds_the_place_of_its_page():
    pages = [Passage(page=n, words=set(), page_text=f"page {n}") for n in (1, 2, 3)]
    assert places([_fig(2)], "", pages) == [2]
