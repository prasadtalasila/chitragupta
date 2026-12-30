import pytest

from chitragupta.core.profile._shape import Shape, shapes

INQUIRY = {
    "name": "The inquiry",
    "says": "Open on something that happened. Find the odd question in it.",
    "steps": ["CA1", "SS3"],
    "when": "the subject is a question more than a skill",
    "costs": "The claim comes late.",
    "unsuited": {"survey": "it holds the claim back"},
}


def fault(entry, id="CS5"):
    found, faults = shapes({id: entry})
    assert found == {}
    (only,) = faults
    assert only.id == id
    return only.text


def test_a_shape_keeps_every_field():
    found, faults = shapes({"CS5": INQUIRY})
    assert faults == []
    assert found == {
        "CS5": Shape(
            id="CS5",
            name="The inquiry",
            says="Open on something that happened. Find the odd question in it.",
            steps=("CA1", "SS3"),
            when="the subject is a question more than a skill",
            costs="The claim comes late.",
            unsuited={"survey": "it holds the claim back"},
        )
    }


def test_a_shape_may_suit_every_genre():
    entry = {key: value for key, value in INQUIRY.items() if key != "unsuited"}
    assert shapes({"SS1": entry})[0]["SS1"].unsuited == {}


@pytest.mark.parametrize("key", ["name", "says", "steps", "when", "costs"])
def test_a_missing_key_is_a_fault(key):
    entry = {name: value for name, value in INQUIRY.items() if name != key}
    assert f"`{key}`" in fault(entry)


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("name", 3),
        ("steps", []),
        ("steps", "CA1"),
        ("steps", ["then"]),
        ("unsuited", {"novel": "no"}),
        ("unsuited", {"survey": 3}),
        ("colour", "red"),
    ],
)
def test_a_wrong_value_is_a_fault_that_names_the_key(key, value):
    assert f"`{key}`" in fault(INQUIRY | {key: value})


@pytest.mark.parametrize("id", ["CA1", "CS0", "X-mine"])
def test_a_shape_has_a_shape_id(id):
    assert "CS, SS or WS" in fault(INQUIRY, id)
