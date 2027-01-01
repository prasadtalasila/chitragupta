import pytest

from chitragupta.core.profile import catalogue
from chitragupta.core.profile._author_profile import AuthorProfile, Avoids, Order, Prefers
from chitragupta.core.profile._profile_check import against


@pytest.fixture(scope="module")
def shipped():
    return catalogue.load()


def profile(**changed):
    given = {
        "title": "T",
        "summary": "S",
        "basis": "",
        "genres": ("textbook-chapter",),
        "never_say": (),
        "shapes": {},
        "prefers": ("WE1",),
        "avoids": (),
    } | changed
    prefers = tuple(
        each if isinstance(each, Prefers) else Prefers(each, "anywhere", False, "")
        for each in given["prefers"]
    )
    avoids = tuple(Avoids(each, "") for each in given["avoids"])
    return AuthorProfile(**(given | {"prefers": prefers, "avoids": avoids}))


def fault(shipped, **changed):
    (only,) = against(profile(**changed), shipped)
    return only


def ordered(chapter="", sections=(), genre="textbook-chapter"):
    return {"genres": (genre,), "shapes": {genre: Order(chapter, tuple(sections))}}


def test_a_sound_profile_has_no_fault(shipped):
    sound = profile(prefers=("WE1", "SA3"), avoids=("NA5",), **ordered("CS1", ("SS1", "SS2")))
    assert against(sound, shipped) == []


@pytest.mark.parametrize(
    "changed",
    [
        {"prefers": ("WE1", "ZZ9")},
        {"avoids": ("ZZ9",)},
        ordered("ZZ9"),
        ordered(sections=["ZZ9"]),
    ],
)
def test_an_id_that_is_gone_is_named(shipped, changed):
    found = fault(shipped, **changed)
    assert found.key == "ZZ9"
    assert "not in the catalogue" in found.text


@pytest.mark.parametrize(
    ("key", "said"),
    [
        ("PF20", "a mistake, which is a check on a draft"),
        ("CS1", "a shape; put it under `shape`"),
        ("X-gone", "techniques.toml"),
    ],
)
def test_what_cannot_be_preferred_says_why(shipped, key, said):
    found = fault(shipped, prefers=("WE1", key))
    assert found.key == key
    assert said in found.text


@pytest.mark.parametrize(
    "changed",
    [
        {"prefers": ("WE1", "WE1")},
        {"avoids": ("WE1",)},
        {"prefers": ("WE1", "SA4")},
        {"avoids": ("SA4",)},
        {"avoids": ("NA5", "NA5")},
    ],
)
def test_a_technique_named_twice_is_a_fault(shipped, changed):
    assert "twice" in fault(shipped, **changed).text


def test_an_alias_that_repeats_says_what_it_stands_for(shipped):
    assert "WE1" in fault(shipped, prefers=("WE1", "SA4")).text


def test_a_preferred_technique_that_a_genre_forbids(shipped):
    found = fault(shipped, prefers=("WE12",), genres=("textbook-chapter", "tutorial"))
    assert found.key == "WE12"
    assert "tutorial" in found.text
    assert "explanation is kept minimal" in found.text


def test_one_word_with_two_meanings_is_forbidden_everywhere(shipped):
    assert fault(shipped, prefers=("TH3",)).key == "TH3"


def test_an_avoided_technique_that_a_genre_requires(shipped):
    found = fault(shipped, avoids=("CA9",))
    assert found.key == "CA9"
    assert "requires" in found.text


def test_six_core_choices_are_too_many(shipped):
    ids = ("WE1", "WE2", "WE3", "WE4", "WE5", "WE6")
    found = fault(shipped, prefers=tuple(Prefers(each, "section", True, "") for each in ids))
    assert found.key == "prefers"
    assert "6 core choices" in found.text


def test_twenty_six_choices_are_too_many(shipped):
    ids = [
        each.id
        for each in shipped.techniques.values()
        if each.fit["textbook-chapter"] != "must not"
    ][:26]
    found = fault(shipped, prefers=tuple(ids))
    assert found.key == "prefers"
    assert "26 choices" in found.text


@pytest.mark.parametrize(
    ("changed", "key", "said"),
    [
        (ordered("SS1"), "SS1", "a shape of a section"),
        (ordered(sections=["CS1"]), "CS1", "a shape of a chapter"),
        (ordered("WS1"), "WS1", "a whole work"),
        (ordered("WE1"), "WE1", "no shape"),
        (ordered(sections=["SS2", "SS2"]), "SS2", "twice"),
    ],
)
def test_a_shape_in_the_wrong_place(shipped, changed, key, said):
    found = fault(shipped, prefers=("WE2",), **changed)
    assert found.key == key
    assert said in found.text


def test_a_shape_that_does_not_suit_its_genre_gives_every_reason(shipped):
    found = fault(shipped, prefers=("WE2",), **ordered("CS5", genre="thesis-chapter"))
    assert found.key == "CS5"
    assert "open in four moves" in found.text
    assert "it holds the claim back" in found.text


def test_a_shape_with_a_step_that_the_profile_avoids(shipped):
    found = fault(shipped, prefers=("WE2",), avoids=("NA11",), **ordered("CS6"))
    assert found.key == "CS6"
    assert "NA11" in found.text


def combined(chapter=(), section=(), genre="textbook-chapter"):
    return {"genres": (genre,), "shapes": {genre: Order("", (), tuple(chapter), tuple(section))}}


def test_an_order_of_ones_own_may_be_sound(shipped):
    own = combined(("CA2", "EX1", "sections", "TH5", "CA8", "CA9"), ("SA3", "SA5", "EX14"))
    assert against(profile(prefers=("WE2",), **own), shipped) == []


@pytest.mark.parametrize(
    ("changed", "key", "said"),
    [
        (combined(("CA2", "ZZ9")), "ZZ9", "not in the catalogue"),
        (combined(("CA2", "CS1")), "CS1", "is a shape"),
        (combined(section=("EG1", "sections")), "sections", "not in the catalogue"),
        (combined(("CA2", "CA2")), "CA2", "twice"),
        (combined(("CA1",), genre="thesis-chapter"), "CA1", "open in four moves"),
        ({**combined(("CA2", "NA11")), "avoids": ("NA11",)}, "NA11", "the profile avoids"),
    ],
)
def test_a_wrong_step_in_an_order_of_ones_own(shipped, changed, key, said):
    found = fault(shipped, prefers=("WE2",), **changed)
    assert found.key == key
    assert said in found.text


def test_every_fault_is_reported_in_the_order_of_the_file(shipped):
    bad = profile(prefers=("ZZ9", "TH3"), avoids=("CA9",), **ordered("SS1"))
    assert [each.key for each in against(bad, shipped)] == ["SS1", "ZZ9", "TH3", "CA9"]
