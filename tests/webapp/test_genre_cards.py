import json

import pytest

from chitragupta.core.draft.dossier import GENRES
from chitragupta.core.draft.dossier._stage import SKELETON_GENRES
from tests.conftest import REPO_ROOT

CARDS = json.loads((REPO_ROOT / "frontend" / "src" / "landing" / "genres.json").read_text("utf-8"))


@pytest.mark.parametrize("card", CARDS, ids=[card["id"] for card in CARDS])
def test_each_card_names_a_genre_dossier_init_records_and_a_skill_that_exists(card):
    assert card["id"] in GENRES
    assert (REPO_ROOT / ".claude" / "skills" / card["skill"] / "SKILL.md").is_file()
    assert card["suffix"] == (".tex" if card["id"] == "thesis-chapter" else ".md")


def test_every_genre_with_a_writer_skill_has_a_card():
    assert [card["id"] for card in CARDS] == [
        genre for genre in GENRES if genre != "research-paper"
    ]


def test_the_cards_offer_a_skeleton_for_the_genres_the_core_takes_one_for():
    assert {card["id"] for card in CARDS if card["skeleton"]} == set(SKELETON_GENRES)
