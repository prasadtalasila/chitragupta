import re
from collections import Counter

import pytest

from chitragupta.core.draft import dossier_files
from chitragupta.core.profile import catalogue
from chitragupta.core.profile._technique import GENRES
from scripts import render_repertoire
from tests.conftest import REPO_ROOT

RULES = (
    REPO_ROOT / "docs/communication-model/technical-repertoire/writing-standards/rule-numbers.md"
)
NUMBER = re.compile(r"§\d+(?:\.\d+)?|\b[TC]\d+\b")


@pytest.fixture(scope="module")
def shipped():
    return catalogue.load()


def fitting(shipped, prefix, genre):
    return [
        id
        for id in shipped.shapes
        if id.startswith(prefix) and not catalogue.unsuited(shipped, id, genre)
    ]


def test_every_entry_is_there(shipped):
    assert len(shipped.techniques) == 95
    assert list(shipped.techniques)[-3:] == ["WE18", "WE19", "WE20"]
    assert list(shipped.aliases) == ["SA3", "SA4", "SA7", "SA8", "SA9"]
    assert Counter(id[:2] for id in shipped.shapes) == {"CS": 7, "SS": 9, "WS": 2}
    assert list(shipped.mistakes) == [f"PF{at}" for at in range(11, 31)]


def test_eight_mistakes_need_judgement(shipped):
    assert Counter(each.tier for each in shipped.mistakes.values())["sensor"] == 8


def test_a_mistake_cannot_be_chosen(shipped):
    assert catalogue.technique(shipped, "PF11") is None


def test_every_rule_is_in_the_numbered_list(shipped):
    listed = set(re.findall(r"^\| (\S+) \|", RULES.read_text(encoding="utf-8"), re.MULTILINE))
    named = {
        number
        for each in shipped.techniques.values()
        for text in (*each.rules, each.rules_note, *(strain.rule for strain in each.strains))
        for number in NUMBER.findall(text)
    }
    assert "§4.8" in named
    assert named <= listed


def test_the_text_of_a_strained_rule_is_that_of_the_numbered_list(shipped):
    rows = re.findall(r"^\| (\S+) \| (.*?) \| [^|]*\|$", RULES.read_text("utf-8"), re.MULTILINE)
    strained = {strain.rule for each in shipped.techniques.values() for strain in each.strains}
    assert set(shipped.rules) == strained
    aside = " (stated in §9's table only)"
    assert {at: dict(rows)[at].removesuffix(aside) for at in strained} == shipped.rules


def test_the_genres_are_those_of_a_dossier():
    assert set(GENRES) == set(dossier_files.GENRES) - {"research-paper"}


def test_no_genre_allows_one_word_with_two_meanings(shipped):
    assert set(shipped.techniques["TH3"].fit.values()) == {"must not"}


@pytest.mark.parametrize(
    ("prefix", "genre", "fit"),
    [
        ("", "survey", []),
        ("CS", "thesis-chapter", ["CS6"]),
        ("CS", "deep-research", ["CS6"]),
        ("SS", "thesis-chapter", ["SS1", "SS4", "SS6", "SS8", "SS9"]),
        ("SS", "deep-research", ["SS1", "SS4", "SS6", "SS8", "SS9"]),
        ("CS", "textbook-chapter", [f"CS{at}" for at in range(1, 8)]),
    ],
)
def test_the_shapes_that_suit_a_genre(shipped, prefix, genre, fit):
    assert fitting(shipped, prefix, genre) == fit


def test_a_step_used_twice_gives_its_reason_once(shipped):
    reasons = catalogue.unsuited(shipped, "CS4", "survey")
    assert [each[:4] for each in reasons].count("EX1 ") == 1


def test_every_entry_has_its_place_on_its_page(shipped):
    pages = shipped.pages | {
        "arcs": (*shipped.pages["arcs"], *shipped.shapes),
        "pitfalls-and-fallacies": (
            *shipped.pages["pitfalls-and-fallacies"],
            *shipped.mistakes,
        ),
    }
    for stem, ids in pages.items():
        text = (render_repertoire.PAGES / f"{stem}.md").read_text(encoding="utf-8")
        assert [id for id in ids if f'<a id="{id.lower()}"></a>' not in text] == []


def test_the_pages_are_up_to_date():
    assert render_repertoire.main(["--check"]) == 0, (
        "run `python -m scripts.render_repertoire`, and edit the TOML, not the tables"
    )
