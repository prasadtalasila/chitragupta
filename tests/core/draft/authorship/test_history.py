from itertools import permutations

import pytest

from chitragupta.core.draft.authorship._history import Broken, heads, ordered


def _entry(name, *prev, at="2026-12-22T10:00:00Z"):
    return {"id": name, "prev": list(prev), "at": at}


def _ids(entries):
    return [entry["id"] for entry in entries]


def test_order_comes_from_prev_not_from_time():
    first = _entry("a", at="2026-12-22T12:00:00Z")
    second = _entry("b", "a", at="2026-12-22T09:00:00Z")

    assert _ids(ordered([second, first])) == ["a", "b"]


def test_ties_are_the_same_in_any_input_order():
    late = _entry("b", "a", at="2026-12-22T11:00:00Z")
    entries = [_entry("a"), late, _entry("d", "a"), _entry("c", "a")]

    for shuffled in permutations(entries):
        assert _ids(ordered(list(shuffled))) == ["a", "c", "d", "b"]
        assert heads(ordered(list(shuffled))) == ["c", "d", "b"]


def test_a_repeated_id_is_read_once():
    assert _ids(ordered([_entry("a"), _entry("b", "a"), _entry("a")])) == ["a", "b"]


def test_several_roots_are_allowed():
    entries = ordered([_entry("b"), _entry("a")])

    assert _ids(entries) == ["a", "b"]
    assert heads(entries) == ["a", "b"]


def test_a_merge_joins_its_heads():
    entries = [_entry("a"), _entry("b", "a"), _entry("c", "a"), _entry("m", "b", "c")]

    assert heads(ordered(entries)) == ["m"]


def test_a_missing_entry_is_named():
    with pytest.raises(Broken) as broken:
        ordered([_entry("a"), _entry("b", "gone")])

    assert broken.value.missing == "gone"


def test_a_cycle_is_broken():
    with pytest.raises(Broken) as broken:
        ordered([_entry("a", "b"), _entry("b", "a")])

    assert broken.value.missing is None


def test_nothing_is_nothing():
    assert ordered([]) == []
    assert heads([]) == []
