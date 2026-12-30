import pytest

from chitragupta.core.profile._mistake import Mistake, mistakes

LIMIT = {
    "name": "The comparison without its limit",
    "compared": "Each comparison against a sentence that limits it",
    "unmet": "A comparison with no limit",
    "tier": "sensor",
    "today": "Nothing",
}


def fault(entry, id="PF20"):
    found, faults = mistakes({id: entry})
    assert found == {}
    (only,) = faults
    assert only.id == id
    return only.text


def test_a_mistake_keeps_every_field():
    found, faults = mistakes({"PF20": LIMIT})
    assert faults == []
    assert found == {
        "PF20": Mistake(
            "PF20",
            "The comparison without its limit",
            "Each comparison against a sentence that limits it",
            "A comparison with no limit",
            "sensor",
            "Nothing",
        )
    }


@pytest.mark.parametrize("key", list(LIMIT))
def test_a_missing_key_is_a_fault(key):
    assert f"`{key}`" in fault({name: value for name, value in LIMIT.items() if name != key})


@pytest.mark.parametrize(("key", "value"), [("name", 3), ("tier", "gate"), ("colour", "red")])
def test_a_wrong_value_is_a_fault_that_names_the_key(key, value):
    assert f"`{key}`" in fault(LIMIT | {key: value})


@pytest.mark.parametrize("id", ["CA1", "PF", "PF0"])
def test_a_mistake_has_a_pitfall_id(id):
    assert "PF and a number" in fault(LIMIT, id)
