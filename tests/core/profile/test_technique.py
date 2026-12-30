import pytest

from chitragupta.core.profile._technique import (
    GENRES,
    Alias,
    Strain,
    Technique,
    techniques,
)

ROUTE = {
    "name": "Announce the route and keep to it",
    "does": "Say what comes, in what order and why, and then follow it",
    "check": "Compare the announced list with the headings",
    "tier": "validator",
    "reader": "any",
    "needs": "nothing",
    "rules": ["§3"],
    "strains": [{"rule": "§4.25", "when": 'it opens "this chapter discusses"'}],
}
RIDDLE = {"name": "Open on a riddle", "does": "Ask it", "check": "It is answered"}
ALL_MAY = dict.fromkeys(GENRES, "may")


def one(entry, *, id="CA3", own=False):
    found, faults = techniques({id: entry}, own=own)
    assert faults == []
    return found[id]


def fault(entry, *, id="CA3", own=False):
    found, faults = techniques({id: entry}, own=own)
    assert found == {}
    (only,) = faults
    assert only.id == id
    return only.text


def without(key):
    return {name: value for name, value in ROUTE.items() if name != key}


def test_an_entry_keeps_every_field():
    assert one(ROUTE) == Technique(
        id="CA3",
        name="Announce the route and keep to it",
        does="Say what comes, in what order and why, and then follow it",
        check="Compare the announced list with the headings",
        tier="validator",
        reader="any",
        needs="nothing",
        rules=("§3",),
        rules_note="",
        strains=(Strain("§4.25", 'it opens "this chapter discusses"'),),
        fit=ALL_MAY,
        because="",
    )


def test_a_strain_with_no_condition_always_strains():
    assert one(ROUTE | {"strains": [{"rule": "T18"}]}).strains == (Strain("T18", ""),)


def test_a_genre_left_out_is_may():
    found = one(ROUTE | {"fit": {"digest": "must not"}, "because": "digest file"})
    assert found.fit == ALL_MAY | {"digest": "must not"}
    assert found.because == "digest file"


def test_an_entry_with_no_rule_keeps_its_note():
    found = one(without("rules") | {"rules_note": "nearest T16"})
    assert (found.rules, found.rules_note) == ((), "nearest T16")


def test_an_alias_holds_a_name_and_a_target():
    entry = {"name": "A concrete case before the rule", "alias": "EG1"}
    assert one(entry, id="SA3") == Alias("SA3", "A concrete case before the rule", "EG1")


def test_entries_keep_the_order_of_the_file():
    found, _ = techniques({"CA3": ROUTE, "CA1": ROUTE, "CA2": ROUTE})
    assert list(found) == ["CA3", "CA1", "CA2"]


@pytest.mark.parametrize("key", ["name", "does", "check", "tier", "reader", "needs"])
def test_a_missing_key_is_a_fault(key):
    assert f"`{key}`" in fault(without(key))


@pytest.mark.parametrize(
    ("key", "value"),
    [
        ("name", ""),
        ("name", "  "),
        ("name", 3),
        ("does", "one line\nand another"),
        ("does", "one line\n"),
        ("does", "one\tline"),
        ("does", "one\u2028line"),
        ("does", "\u001b[31mred"),
        ("tier", "gate"),
        ("tier", ["sensor"]),
        ("reader", "all"),
        ("needs", "luck"),
        ("rules", "T5"),
        ("rules", ["T5", 5]),
        ("rules", ["4.8"]),
        ("rules_note", 3),
        ("strains", "T5"),
        ("strains", ["T5"]),
        ("strains", [{"when": "x"}]),
        ("strains", [{"rule": "4.8"}]),
        ("strains", [{"rule": "T5", "when": 3}]),
        ("strains", [{"rule": "T5", "colour": "red"}]),
        ("fit", "may"),
        ("fit", {"novel": "may"}),
        ("fit", {"survey": "perhaps"}),
        ("fit", {"survey": ["may"]}),
        ("because", 3),
        ("colour", "red"),
    ],
)
def test_a_wrong_value_is_a_fault_that_names_the_key(key, value):
    assert f"`{key}`" in fault(ROUTE | {"because": "a file"} | {key: value})


def test_a_no_break_space_and_other_scripts_are_text():
    assert one(ROUTE | {"does": "Dire\u00a0: où va-t-on"}).does == "Dire\u00a0: où va-t-on"


def test_a_fit_needs_its_reason():
    assert "`because`" in fault(ROUTE | {"fit": {"digest": "must not"}})


def test_an_alias_holds_nothing_else():
    assert "`does`" in fault({"name": "A case", "alias": "EG1", "does": "x"})


@pytest.mark.parametrize("target", ["eg1", 3, "X-mine"])
def test_an_alias_points_to_a_shipped_id(target):
    assert "`alias`" in fault({"name": "A case", "alias": target})


@pytest.mark.parametrize("entry", ["text", 3, []])
def test_an_entry_that_is_not_a_table_is_a_fault(entry):
    assert "[CA3]" in fault(entry)


@pytest.mark.parametrize("id", ["X-opening-riddle", "CA0", "CA", "ca3", "CAT3"])
def test_a_shipped_entry_has_a_shipped_id(id):
    assert "two capital letters" in fault(ROUTE, id=id)


def test_a_faulty_entry_does_not_stop_the_others():
    found, faults = techniques({"CA1": ROUTE, "CA2": {}, "CA3": ROUTE})
    assert list(found) == ["CA1", "CA3"]
    assert [each.id for each in faults] == ["CA2"]


def test_an_authors_entry_needs_three_keys():
    found = one(RIDDLE, id="X-opening-riddle", own=True)
    assert (found.tier, found.reader, found.needs) == ("sensor", "any", "nothing")
    assert (found.rules, found.strains, found.fit) == ((), (), ALL_MAY)


@pytest.mark.parametrize("id", ["CA3", "X-", "X-Riddle", "X-a--b", "x-riddle", "X-a\n"])
def test_an_authors_id_starts_with_x(id):
    assert "start with X-" in fault(RIDDLE, id=id, own=True)


def test_an_author_cannot_say_that_a_genre_demands_it():
    entry = RIDDLE | {"fit": {"survey": "must"}, "because": "I like it"}
    assert "only the project's rules" in fault(entry, id="X-riddle", own=True)


def test_an_author_can_say_that_a_genre_forbids_it():
    entry = RIDDLE | {"fit": {"survey": "must not"}, "because": "too playful"}
    assert one(entry, id="X-riddle", own=True).fit["survey"] == "must not"


def test_an_author_writes_no_alias():
    assert "`alias`" in fault({"name": "Mine", "alias": "EG1"}, id="X-mine", own=True)
