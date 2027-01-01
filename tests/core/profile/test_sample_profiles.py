import pytest

from chitragupta.core import config
from chitragupta.core.profile import authors
from chitragupta.core.profile.catalogue import load

NAMES = sorted(path.stem for path in config.SAMPLE_PROFILES_DIR.glob("*.toml"))
GENRES = {row["name"]: row["genres"] for row in authors.build_author_list()["profiles"]}
CARDS = [(name, genre) for name in NAMES for genre in GENRES[name]]


@pytest.mark.parametrize("name", NAMES)
def test_a_sample_has_no_problem(isolated_config, name):
    assert authors.build_author_check(name)["problems"] == []


@pytest.mark.parametrize(("name", "genre"), CARDS)
def test_a_card_asks_for_nothing_that_its_genre_forbids(isolated_config, name, genre):
    said = " ".join(authors.build_author_card(name, genre=genre)["text"].split())
    barred = [
        each.name
        for each in load().techniques.values()
        if each.fit[genre] == "must not" and (f"{each.does}." in said or f"- {each.name} -" in said)
    ]
    assert barred == []


@pytest.mark.parametrize(("name", "genre"), CARDS)
def test_a_card_fits_on_two_pages(isolated_config, name, genre):
    assert len(authors.build_author_card(name, genre=genre)["text"].split()) < 900


def test_every_genre_but_the_digest_has_a_sample():
    assert {genre for genres in GENRES.values() for genre in genres} == {
        "survey",
        "thesis-chapter",
        "textbook-chapter",
        "tutorial",
        "deep-research",
    }


@pytest.mark.parametrize(
    "path", sorted((config.SAMPLE_PROFILES_DIR / "cards").glob("*.md")), ids=lambda path: path.stem
)
def test_a_card_kept_beside_the_samples_is_the_one_the_profile_gives(isolated_config, path):
    name, genre = path.stem.split(".")
    made = authors.build_author_card(name, genre=genre)["text"]
    assert path.read_text(encoding="utf-8") == made, (
        f"run `chitragupta profile author card {name} --genre {genre}` and save what it prints"
    )
