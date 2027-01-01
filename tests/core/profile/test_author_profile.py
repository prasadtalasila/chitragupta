import tomllib

import pytest

from chitragupta.core.profile._author_profile import (
    AuthorProfile,
    Avoids,
    Order,
    Prefers,
    parsed,
)

TEXT = """
title = "Build and repair"
summary = "Start with the plainest version, break it, and mend it."
genres = ["textbook-chapter", "thesis-chapter"]
basis = "Selected from the catalogue."
never_say = ["repair", "mend"]

[shape.textbook-chapter]
chapter = "CS1"
sections = ["SS1"]

[[prefers]]
id = "WE1"
where = "section"
core = true
note = "Break it with a real operating condition."

[[prefers]]
id = "X-riddle"

[[avoids]]
id = "NA5"
"""


def raw(**changed):
    return tomllib.loads(TEXT) | changed


def fault(given):
    found, faults = parsed(given)
    assert found is None
    (only,) = faults
    return only


def test_a_profile_keeps_every_field():
    found, faults = parsed(raw())
    assert faults == []
    assert found == AuthorProfile(
        title="Build and repair",
        summary="Start with the plainest version, break it, and mend it.",
        basis="Selected from the catalogue.",
        genres=("textbook-chapter", "thesis-chapter"),
        never_say=("repair", "mend"),
        shapes={"textbook-chapter": Order("CS1", ("SS1",))},
        prefers=(
            Prefers("WE1", "section", True, "Break it with a real operating condition."),
            Prefers("X-riddle", "anywhere", False, ""),
        ),
        avoids=(Avoids("NA5", ""),),
    )


def test_four_keys_are_enough():
    short = {key: raw()[key] for key in ("title", "summary", "genres", "prefers")}
    found, faults = parsed(short)
    assert faults == []
    assert (found.basis, found.never_say, found.shapes, found.avoids) == ("", (), {}, ())


@pytest.mark.parametrize("shape", [{"chapter": "CS1"}, {"sections": ["SS1", "SS2"]}])
def test_an_order_may_hold_one_half(shape):
    found, faults = parsed(raw(shape={"textbook-chapter": shape}))
    assert faults == []
    assert found.shapes["textbook-chapter"] == Order(
        shape.get("chapter", ""), tuple(shape.get("sections", ()))
    )


@pytest.mark.parametrize("key", ["title", "summary", "genres", "prefers"])
def test_a_missing_key_is_a_fault(key):
    given = {name: value for name, value in raw().items() if name != key}
    assert fault(given).key == key


@pytest.mark.parametrize(
    ("changed", "key", "said"),
    [
        ({"colour": "red"}, "colour", "not known"),
        ({"title": 3}, "title", "text"),
        ({"genres": []}, "genres", "empty"),
        ({"genres": ["survey", "survey"]}, "genres", "twice"),
        ({"genres": ["novel"]}, "genres", "novel"),
        ({"genres": ["digest"]}, "genres", "the sources' own words"),
        ({"genres": ["research-paper"]}, "genres", "the catalogue has no column"),
        ({"genres": "survey"}, "genres", "list"),
        ({"genres": [3]}, "genres", "3"),
        ({"never_say": "mend"}, "never_say", "list"),
        ({"prefers": []}, "prefers", "empty"),
        ({"prefers": [{"id": "WE1", "colour": "red"}]}, "prefers", "`colour`"),
        ({"prefers": [{"id": "WE1", "where": "page"}]}, "prefers", "`where`"),
        ({"prefers": [{"id": "WE1", "core": "yes"}]}, "prefers", "`core`"),
        ({"prefers": [{"id": "WE1", "note": "a\nb"}]}, "prefers", "`note`"),
        ({"prefers": [{"core": True}]}, "prefers", "`id`"),
        ({"avoids": [{"id": "WE1", "core": True}]}, "avoids", "`core`"),
        ({"avoids": ["WE1"]}, "avoids", "table"),
        ({"shape": "CS1"}, "shape", "table"),
        ({"shape": {"textbook-chapter": {"chapter_order": []}}}, "shape", "empty"),
        ({"shape": {"textbook-chapter": {"section_order": "EG1"}}}, "shape", "list"),
        (
            {"shape": {"textbook-chapter": {"chapter": "CS1", "chapter_order": ["CA2"]}}},
            "shape",
            "`chapter` or `chapter_order`, not both",
        ),
        (
            {"shape": {"textbook-chapter": {"sections": ["SS1"], "section_order": ["EG1"]}}},
            "shape",
            "`sections` or `section_order`, not both",
        ),
        ({"shape": {"textbook-chapter": {}}}, "shape", "no order"),
        ({"shape": {"textbook-chapter": {"colour": "red"}}}, "shape", "`colour`"),
        ({"shape": {"textbook-chapter": {"sections": []}}}, "shape", "empty"),
        ({"shape": {"textbook-chapter": {"sections": ["SS1"] * 3}}}, "shape", "at most 2"),
        ({"shape": {"survey": {"sections": ["SS1"]}}}, "shape", "survey"),
    ],
)
def test_a_wrong_value_is_a_fault_that_names_its_key(changed, key, said):
    found = fault(raw(**changed))
    assert found.key == key
    assert said in found.text


def test_a_profile_may_combine_its_own_order():
    own = {"chapter_order": ["CA2", "sections", "CA8"], "section_order": ["EG1", "SA5"]}
    found, faults = parsed(raw(shape={"textbook-chapter": own}))
    assert faults == []
    order = found.shapes["textbook-chapter"]
    assert (order.chapter, order.sections) == ("", ())
    assert order.chapter_order == ("CA2", "sections", "CA8")
    assert order.section_order == ("EG1", "SA5")


def test_what_is_avoided_may_say_what_to_do_instead():
    found, _ = parsed(raw(avoids=[{"id": "WE10", "note": "Stay with the numbers."}]))
    assert found.avoids == (Avoids("WE10", "Stay with the numbers."),)


def test_every_wrong_key_is_named():
    _, faults = parsed(raw(title=3, genres=["novel"], colour="red"))
    assert [each.key for each in faults] == ["title", "genres", "colour"]
