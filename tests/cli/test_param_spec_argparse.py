import argparse
import re
from pathlib import Path, PureWindowsPath

import pytest

from chitragupta.cli import param_spec
from chitragupta.cli.command_help import HELP
from chitragupta.cli.review import verbatim
from chitragupta.core import config, results
from chitragupta.core.invocation import Invocation, Option, Positional


def _probe():
    parser = argparse.ArgumentParser(prog="probe", description="A probe.")
    parser.add_argument("draft", help="the draft")
    parser.add_argument("pages", nargs="?", type=int, help="how many pages")
    parser.add_argument("--width", type=float, default=1.5, help="in %% (default: %(default)s)")
    parser.add_argument("--unit", choices=("a", "b"), default="a", help="a unit")
    parser.add_argument("--pair", nargs=2, type=Path, help="two paths")
    parser.add_argument("--source", action="append", default=[], help="each source")
    parser.add_argument("--fast", action="store_true", help="go fast")
    parser.add_argument("--no-slow", dest="slow", action="store_false", help="not slow")
    parser.add_argument("--json", action="store_true", help="as JSON")
    return parser


def _parameter(dest, flag, kind, **given):
    found = {
        "dest": dest,
        "flag": flag,
        "kind": kind,
        "many": False,
        "required": False,
        "choices": None,
        "default": None,
        "default_from": None,
        "help": None,
    }
    return {**found, **given}


PROBE_SPEC = {
    "leaf": "probe",
    "help": "A probe.",
    "parameters": [
        _parameter("draft", None, "str", required=True, help="the draft"),
        _parameter("pages", None, "int", help="how many pages"),
        _parameter("width", "--width", "float", default=1.5, help="in % (default: 1.5)"),
        _parameter("unit", "--unit", "str", choices=["a", "b"], default="a", help="a unit"),
        _parameter("pair", "--pair", "path", many=True, help="two paths"),
        _parameter("source", "--source", "str", many=True, default=[], help="each source"),
        _parameter("fast", "--fast", "bool", default=False, help="go fast"),
        _parameter("slow", "--no-slow", "bool", default=True, help="not slow"),
    ],
}


def test_each_attribute_it_reads_holds_what_add_argument_was_given():
    found = [
        (
            type(action),
            action.option_strings,
            action.dest,
            action.nargs,
            action.default,
            action.type,
            action.choices,
            action.required,
            action.help,
        )
        for action in _probe()._actions
    ]
    assert found == [
        (
            argparse._HelpAction,
            ["-h", "--help"],
            "help",
            0,
            argparse.SUPPRESS,
            None,
            None,
            False,
            "show this help message and exit",
        ),
        (argparse._StoreAction, [], "draft", None, None, None, None, True, "the draft"),
        (argparse._StoreAction, [], "pages", "?", None, int, None, False, "how many pages"),
        (
            argparse._StoreAction,
            ["--width"],
            "width",
            None,
            1.5,
            float,
            None,
            False,
            "in %% (default: %(default)s)",
        ),
        (argparse._StoreAction, ["--unit"], "unit", None, "a", None, ("a", "b"), False, "a unit"),
        (argparse._StoreAction, ["--pair"], "pair", 2, None, Path, None, False, "two paths"),
        (
            argparse._AppendAction,
            ["--source"],
            "source",
            None,
            [],
            None,
            None,
            False,
            "each source",
        ),
        (argparse._StoreTrueAction, ["--fast"], "fast", 0, False, None, None, False, "go fast"),
        (argparse._StoreFalseAction, ["--no-slow"], "slow", 0, True, None, None, False, "not slow"),
        (argparse._StoreTrueAction, ["--json"], "json", 0, False, None, None, False, "as JSON"),
    ]


def test_the_probe_uses_exactly_the_action_classes_the_table_names():
    assert {type(action) for action in _probe()._actions} == set(param_spec.CLASSES)


def test_a_parsers_description_and_its_subparsers_choices_are_where_it_reads_them():
    parser = argparse.ArgumentParser(prog="probe", description="A probe.")
    sub = parser.add_subparsers()
    one = sub.add_parser("one", help="the first")
    (found,) = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    assert parser.description == "A probe."
    assert one.description is None
    assert found.choices == {"one": one}
    assert [(choice.dest, choice.help) for choice in found._choices_actions] == [
        ("one", "the first")
    ]


def test_a_help_string_is_expanded_as_argparse_prints_it():
    width = _probe()._actions[3]
    assert argparse.HelpFormatter("probe")._expand_help(width) == "in % (default: 1.5)"


def test_every_bounded_integer_parser_shares_one_code_object():
    assert verbatim._bounded_int(1, "--a").__code__ is verbatim._bounded_int(0, "--b").__code__


def test_the_probes_spec_is_the_pinned_one():
    assert param_spec.describe("probe", _probe(), "A probe.") == PROBE_SPEC


def test_every_action_class_on_any_leafs_parser_is_in_the_table():
    found = set()
    for leaf in param_spec.leaves():
        parser = param_spec._parser(leaf.split())
        found |= {type(action) for action in parser._actions} if parser else set()
    assert found <= set(param_spec.CLASSES)


def test_there_is_one_spec_per_leaf_named_by_its_leaf():
    found = param_spec.specs()
    assert list(found) == sorted(param_spec.leaves())
    assert all(spec["leaf"] == leaf for leaf, spec in found.items())


def test_an_unknown_type_callable_fails_naming_leaf_and_option():
    parser = argparse.ArgumentParser(prog="probe")
    parser.add_argument("--odd", type=str.upper)
    with pytest.raises(param_spec.SpecError, match=r"probe.*--odd"):
        param_spec.describe("probe", parser, "A probe.")


def test_an_unknown_action_class_fails_naming_leaf_and_option():
    parser = argparse.ArgumentParser(prog="probe")
    parser.add_argument("--loud", action="count")
    with pytest.raises(param_spec.SpecError, match=r"probe.*--loud"):
        param_spec.describe("probe", parser, "A probe.")


def test_a_second_leaf_with_no_parser_fails_naming_it():
    with pytest.raises(param_spec.SpecError, match="corpus ledger"):
        param_spec.describe("corpus ledger", None, "the ledger")


def test_an_option_whose_default_comes_from_config_records_that_and_no_value(monkeypatch):
    parser = argparse.ArgumentParser(prog="probe")
    parser.add_argument("draft")
    parser.add_argument("--model")
    invocation = Invocation(
        "probe",
        Positional("draft", kind="path"),
        Option("model", "--model", config_default=lambda: "a-model"),
    )
    monkeypatch.setitem(results.INVOCATIONS, "probe", invocation)
    draft, model = param_spec.describe("probe", parser, "A probe.")["parameters"]
    assert draft["kind"] == "path"
    assert (model["kind"], model["default"], model["default_from"]) == ("str", None, "config")


def test_the_gate_is_built_from_its_invocation_and_its_help_line():
    (paths,) = results.INVOCATIONS["draft gate"].arguments
    assert paths.help
    assert param_spec.spec("draft gate") == {
        "leaf": "draft gate",
        "help": HELP["draft"][1]["gate"],
        "parameters": [
            _parameter("paths", None, "path", many=True, required=True, help=paths.help)
        ],
    }


def test_a_leaf_with_no_description_takes_its_line_from_its_parent_or_the_help_index():
    assert param_spec.spec("draft dossier init")["help"] == "Create a dossier skeleton for a draft"
    assert param_spec.spec("review provenance")["help"] == HELP["review"][1]["provenance"]
    assert param_spec._offered(["doctor"]) == HELP["doctor"][0]


def test_a_leaf_with_a_description_keeps_it():
    parser = param_spec._parser(["corpus", "ledger"])
    assert param_spec.spec("corpus ledger")["help"] == parser.description


def test_a_path_inside_the_checkout_is_written_relative_to_it():
    parser = argparse.ArgumentParser()
    parser.add_argument(
        "--style", help=f"Style (default: {config.PACKAGE_ROOT.parent}/assets/a.csl)"
    )
    (style,) = param_spec.describe("probe", parser, "A probe.")["parameters"]
    assert style["help"] == "Style (default: assets/a.csl)"


def test_a_windows_path_inside_the_checkout_is_written_relative_with_slashes(monkeypatch):
    monkeypatch.setattr(config, "PACKAGE_ROOT", PureWindowsPath("C:\\work\\repo\\chitragupta"))
    parser = argparse.ArgumentParser()
    parser.add_argument("--style", help="Style (default: C:\\work\\repo\\assets\\csl\\a.csl)")
    (style,) = param_spec.describe("probe", parser, "A probe.")["parameters"]
    assert style["help"] == "Style (default: assets/csl/a.csl)"


def test_no_spec_names_the_checkout_it_was_generated_in():
    root = str(config.PACKAGE_ROOT.parent)
    assert [leaf for leaf, spec in param_spec.specs().items() if root in str(spec)] == []


def test_a_help_drops_its_issue_references():
    parser = argparse.ArgumentParser()
    parser.add_argument("--unit", help="What a result is (#769). More")
    parser.add_argument("--outline", help="Also create outline.md (#455)")
    unit, outline = param_spec.describe("probe", parser, "A probe.")["parameters"]
    assert (unit["help"], outline["help"]) == ("What a result is. More", "Also create outline.md")


def test_no_spec_names_an_issue():
    found = [leaf for leaf, spec in param_spec.specs().items() if re.search(r"#\d", str(spec))]
    assert found == []
