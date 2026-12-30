import argparse
import inspect

import pytest

from chitragupta.core import results
from chitragupta.core.invocation import Flag, Option, Positional
from tests.cli._census import _parser, leaves

NOT_ARGUMENTS = frozenset(
    {
        "envelope",
        "notes",
        "on_event",
        "as_json",
        "configure_logging",
        "ask",
        "confirm",
        "scan_verbatim",  # a review builder, which core/draft may not import
    }
)

RUN_DIRECTORY = dict.fromkeys(
    ["doctor", "config list", "config get", "config set", "config wizard"], "root"
)

READ_FROM_STDIN = {
    "draft tldr write": "summary",
    "draft query summary": "text",
    "draft style-notes write": "note",
    "draft spec write": "text",
}

READ_FROM_A_FILE = {"draft dossier init": {"scope", "sections"}}

PARSED_BY_HAND = frozenset({"draft gate"})

SENT_BY_A_ROUTE = {
    "draft carry": {"expect", "plan_digest"},
    "draft dossier restore": {"snapshots"},
}


def _actions(verb):
    parser = _parser(verb.split())
    return [
        action
        for action in parser._actions
        if not isinstance(action, argparse._HelpAction) and "--json" not in action.option_strings
    ]


def _shape(argument):
    if isinstance(argument, Positional):
        return ("positional", None)
    return ("option", argument.flag)


def _action_shape(action):
    if not action.option_strings:
        return ("positional", None)
    return ("option", action.option_strings[0])


def _parser_default(argument):
    if argument.kind == "csv" and argument.default is not None:
        return ",".join(argument.default)
    return argument.default


def _verbs():
    leaves()
    return sorted(results.INVOCATIONS)


def _parsed_verbs():
    return [verb for verb in _verbs() if verb not in PARSED_BY_HAND]


def test_every_registered_verb_declares_one_invocation():
    assert set(results.INVOCATIONS) == set(results.REGISTRY)


@pytest.mark.parametrize("verb", _parsed_verbs())
def test_its_positionals_and_flags_are_the_parsers_in_the_parsers_order(verb):
    declared = [_shape(argument) for argument in results.INVOCATIONS[verb].arguments]
    assert declared == [_action_shape(action) for action in _actions(verb)]


@pytest.mark.parametrize("verb", _parsed_verbs())
def test_each_option_is_the_kind_and_has_the_literal_default_its_parser_gives(verb):
    pairs = zip(results.INVOCATIONS[verb].arguments, _actions(verb), strict=True)
    for argument, action in pairs:
        if isinstance(argument, Flag):
            stored = argparse._StoreFalseAction if argument.negated else argparse._StoreTrueAction
            assert isinstance(action, stored), argument.flag
        elif isinstance(argument, Option):
            assert isinstance(action, argparse._AppendAction) == (
                argument.kind in ("append", "pairs")
            )
            many = argument.kind in ("words", "pairs")
            assert (action.nargs not in (None, "?")) == many, argument.flag
            if argument.config_default is not None or argument.resolved:
                assert action.default is None, argument.flag
            else:
                given = None if action.default == [] else action.default
                assert given == _parser_default(argument), argument.flag


@pytest.mark.parametrize("verb", _verbs())
def test_every_builder_parameter_is_an_argument_and_every_argument_a_parameter(verb):
    declared = {argument.name for argument in results.INVOCATIONS[verb].arguments}
    taken = set()
    for build in results.REGISTRY[verb]:
        parameters = set(inspect.signature(build.__wrapped__).parameters)
        unaccounted = parameters - NOT_ARGUMENTS - {RUN_DIRECTORY.get(verb)}
        unaccounted -= {READ_FROM_STDIN.get(verb)}
        unaccounted -= READ_FROM_A_FILE.get(verb, set())
        unaccounted -= SENT_BY_A_ROUTE.get(verb, set())
        assert unaccounted <= declared, build.__name__
        taken |= parameters
    assert declared <= taken


def test_the_gate_parses_its_arguments_by_hand_and_declares_its_files_alone():
    assert _parser(["draft", "gate"]) is None
    (paths,) = results.INVOCATIONS["draft gate"].arguments
    assert paths == Positional("paths", kind="path", help=paths.help)
