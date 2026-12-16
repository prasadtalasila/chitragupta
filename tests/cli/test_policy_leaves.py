import pytest

from chitragupta.core import results
from chitragupta.core.invocation import Positional
from chitragupta.core.policy import display, rows
from tests.cli._census import _parser, leaves

UNREGISTERED = {"init", "install", "webapp"}
UNBUILT: set[str] = set()


@pytest.fixture(scope="module")
def found():
    return leaves()


def _entry_of(leaf):
    layer, _, rest = leaf.partition(" ")
    return f"python -m chitragupta.{layer} {rest}".rstrip()


def _whole_leaf(entry, found):
    return entry in {_entry_of(leaf) for leaf in found}


def _options(verb):
    return [a for a in results.INVOCATIONS[verb].arguments if not isinstance(a, Positional)]


def _named(row):
    return {*row.when, *row.when_any}


def test_every_leaf_has_a_base_row_and_every_row_names_a_leaf(found):
    verbs = {row.verb for row in rows.ROWS}
    assert verbs - UNBUILT == set(found)
    assert not UNBUILT & set(found)
    assert all(rows.base_row(leaf).base for leaf in found)


def test_every_registered_verb_and_each_unregistered_leaf_has_a_base_row(found):
    assert set(results.REGISTRY) | UNREGISTERED == set(found)
    for verb in set(results.REGISTRY) | UNREGISTERED:
        assert rows.base_row(verb).verb == verb


def test_every_entry_is_the_words_of_one_whole_leaf(found):
    for row in rows.ROWS:
        assert row.entry is None or _whole_leaf(row.entry, found), row.number


@pytest.mark.parametrize(
    "entry",
    [
        "python -m chitragupta.draft dossier",
        "python -m chitragupta.draft",
        "python -m chitragupta.review verbatim",
        "python -m chitragupta.corpus",
    ],
)
def test_a_layer_or_group_prefix_is_not_an_entry(found, entry):
    assert not _whole_leaf(entry, found)


def _unclassified(verb):
    named = set().union(*(_named(row) for row in rows.rows_of(verb)))
    shown = display.DISPLAY.get(verb, frozenset())
    declared = {argument.name for argument in _options(verb)}
    return (declared - named - shown) | (named & shown) | ((named | shown) - declared)


def test_every_option_of_every_registered_verb_is_named_by_a_predicate_or_display(found):
    assert {verb: _unclassified(verb) for verb in results.REGISTRY if _unclassified(verb)} == {}


def test_display_names_only_registered_verbs(found):
    assert set(display.DISPLAY) <= set(results.REGISTRY)


def test_an_unclassified_option_fails_the_classification(found, monkeypatch):
    shown = {**display.DISPLAY, "review coverage": display.DISPLAY["review coverage"] - {"k"}}
    monkeypatch.setattr(display, "DISPLAY", shown)
    assert _unclassified("review coverage") == {"k"}


def test_an_option_both_named_and_displayed_or_unknown_fails(found, monkeypatch):
    shown = {
        **display.DISPLAY,
        "review coverage": display.DISPLAY["review coverage"] | {"write", "x"},
    }
    monkeypatch.setattr(display, "DISPLAY", shown)
    assert _unclassified("review coverage") == {"write", "x"}


def test_each_rows_flags_are_the_option_strings_of_its_predicates_arguments(found):
    for row in rows.ROWS:
        if row.flags:
            flags = {a.name: a.flag for a in _options(row.verb)}
            assert set(row.flags) == {flags[name] for name in _named(row)}, row.number


def test_each_flag_is_an_option_of_its_verbs_parser(found):
    for row in rows.ROWS:
        if row.flags:
            parser = _parser(row.verb.split())
            strings = {s for action in parser._actions for s in action.option_strings}
            assert set(row.flags) <= strings, row.number
