import pytest

from chitragupta.core import config
from chitragupta.core.profile import techniques_view as view
from chitragupta.core.refusals import NotFound, UsageRefused


def ids(**asked):
    return [row["id"] for row in view.build_technique_list(**asked)["techniques"]]


def shown(key):
    return view.build_technique_show(key)


def test_the_list_holds_what_a_profile_can_choose(isolated_config):
    found = ids()
    assert len(found) == 95 + 16
    assert found[0] == "CA1"
    assert "CS1" in found
    assert not {"WS1", "PF20", "SA3"} & set(found)


def test_a_family_narrows_the_list(isolated_config):
    assert ids(family="we")[:2] == ["WE1", "WE2"]
    assert len(ids(family="WE")) == 20
    assert ids(family="CS") == [f"CS{at}" for at in range(1, 8)]


def test_an_unknown_family_names_the_known_ones(isolated_config):
    with pytest.raises(UsageRefused, match="CA, CS, EG, EX, NA, PF, RH, SA, SS, TH, WE"):
        ids(family="ZZ")


def test_a_genre_leaves_out_what_it_forbids(isolated_config):
    found = ids(genre="survey")
    assert "CA1" not in found
    assert "WE1" in found
    assert not [each for each in found if each[:2] in ("CS", "SS")]
    assert "CS6" in ids(genre="thesis-chapter")


def test_an_unknown_genre_is_refused(isolated_config):
    with pytest.raises(UsageRefused, match="novel"):
        ids(genre="novel")


def test_ones_own_techniques_are_listed(isolated_config):
    config.OWN_TECHNIQUES_PATH.parent.mkdir(parents=True)
    config.OWN_TECHNIQUES_PATH.write_text(
        '[X-riddle]\nname = "R"\ndoes = "d"\ncheck = "c"\n', encoding="utf-8"
    )
    assert ids(family="X") == ["X-riddle"]
    assert shown("X-riddle")["technique"]["check"] == "c"


def test_a_technique_is_shown_in_full(isolated_config):
    found = shown("CA3")
    assert (found["id"], found["kind"], found["stands_for"]) == ("CA3", "technique", None)
    assert found["technique"] == {
        "name": "Announce the route and keep to it",
        "does": "Say what comes, in what order and why, and then follow it",
        "check": "Compare the announced list with the headings",
        "tier": "validator",
        "reader": "any",
        "needs": "nothing",
        "rules": ["§3"],
        "strains": [{"rule": "§4.25", "when": 'it opens "this chapter discusses"'}],
        "fit": dict.fromkeys(view.GENRES, "may"),
        "because": "",
    }
    assert found["shape"] is None
    assert found["mistake"] is None


def test_an_alias_shows_what_it_stands_for(isolated_config):
    found = shown("SA3")
    assert found["stands_for"] == "EG1"
    assert found["technique"]["name"] == "A concrete case before the rule"


def test_a_shape_is_shown_with_the_genres_it_does_not_suit(isolated_config):
    found = shown("CS6")
    assert found["kind"] == "shape"
    assert found["shape"]["steps"][0] == {"id": "CA3", "name": "Announce the route and keep to it"}
    assert list(found["shape"]["unsuited"]) == ["survey", "tutorial", "digest"]
    assert shown("CS4")["shape"]["steps"][2] == {"id": "SS2", "name": "Rule and practice"}


def test_a_mistake_is_shown(isolated_config):
    found = shown("PF20")
    assert found["kind"] == "mistake"
    assert found["mistake"]["name"] == "The comparison without its limit"


def test_an_unknown_id_is_not_found(isolated_config):
    with pytest.raises(NotFound, match="ZZ9"):
        shown("ZZ9")
