"""Each leaf command's parameters as its parser declares them (#1269 D): the
spec the webapp's form is drawn from, which reaches `webapp/` only as the
JSON `scripts/gen_schemas.py` writes. It reads argparse's private
`_actions`; tests/cli/test_param_spec_argparse.py pins every attribute read.
"""

import argparse
import contextlib
import io
import re
from pathlib import Path

from chitragupta.cli import main as front
from chitragupta.cli import webapp
from chitragupta.cli.command_help import HELP
from chitragupta.cli.draft import render
from chitragupta.cli.figure import check
from chitragupta.cli.review import verbatim
from chitragupta.core import config, results
from chitragupta.core.invocation import Argument, Option

# The one leaf with no parser; a second fails the generator.
HAND_PARSED = "draft gate"
JSON = "--json"
CONFIG = "config"
BOOL = (argparse._StoreTrueAction, argparse._StoreFalseAction)
KEPT = (argparse._StoreAction, argparse._AppendAction, *BOOL)
DROPPED = (argparse._HelpAction,)
CLASSES = (*KEPT, *DROPPED)
MANY = ("*", "+")
ISSUE = re.compile(r"\s*\(#\d+\)")
# A `type` callable's kind, keyed by its code object when it has one, so
# every closure `verbatim._bounded_int` returns matches its one entry.
KINDS: dict[object, str] = {
    None: "str",
    int: "int",
    float: "float",
    Path: "path",
    render._format_arg.__code__: "str",
    webapp.port_arg.__code__: "int",
    check._points.__code__: "float",
    verbatim._bounded_int(0, "").__code__: "int",
}


class SpecError(ValueError):
    pass


class _Caught(Exception):
    pass


def _parser(path: list[str]) -> argparse.ArgumentParser | None:
    caught = []

    def grab(parser: argparse.ArgumentParser, file: object = None) -> None:
        caught.append(parser)
        raise _Caught

    with contextlib.ExitStack() as stack:
        stack.enter_context(contextlib.redirect_stdout(io.StringIO()))
        stack.enter_context(contextlib.redirect_stderr(io.StringIO()))
        stack.enter_context(contextlib.suppress(_Caught, SystemExit))
        real, argparse.ArgumentParser.print_help = argparse.ArgumentParser.print_help, grab
        stack.callback(setattr, argparse.ArgumentParser, "print_help", real)
        front.main([*path, "--help"])
    return caught[-1] if caught else None


def _walk(path: list[str], parser: argparse.ArgumentParser) -> list[str]:
    subparsers = [a for a in parser._actions if isinstance(a, argparse._SubParsersAction)]
    if not subparsers:
        # A leaf that also dispatches verbs on its first word (`draft style fix`).
        words = getattr(parser, "first_words", ())
        return [" ".join(path), *(" ".join([*path, word]) for word in words)]
    return [
        leaf for name, sub in subparsers[0].choices.items() for leaf in _walk([*path, name], sub)
    ]


def leaves() -> list[str]:
    found = []
    for name, (_, verbs) in HELP.items():
        for path in [[name, verb] for verb in verbs] or [[name]]:
            parser = _parser(path)
            found.extend(_walk(path, parser) if parser else [" ".join(path)])
    return found


def _offered(path: list[str]) -> str:
    if len(path) > 2:
        (sub,) = [
            a for a in _parser(path[:-1])._actions if isinstance(a, argparse._SubParsersAction)
        ]
        return {choice.dest: choice.help for choice in sub._choices_actions}[path[-1]]
    one_line, verbs = HELP[path[0]]
    return verbs[path[1]] if len(path) > 1 else one_line


def _named(leaf: str, action: argparse.Action) -> str:
    return f"{leaf}: {action.option_strings[0] if action.option_strings else action.dest}"


def _kept(leaf: str, action: argparse.Action) -> bool:
    if not isinstance(action, CLASSES):
        raise SpecError(f"{_named(leaf, action)} is a {type(action).__name__}, not in the table")
    return isinstance(action, KEPT) and JSON not in action.option_strings


def _kind(leaf: str, action: argparse.Action, argument: Argument | None) -> str:
    if isinstance(action, BOOL):
        return "bool"
    kind = KINDS.get(getattr(action.type, "__code__", action.type))
    if kind is None:
        raise SpecError(f"{_named(leaf, action)} has a type {action.type!r} not in the table")
    declared = getattr(argument, "kind", None)
    return "path" if action.type is None and declared == "path" else kind


def _parameter(
    leaf: str, formatter: argparse.HelpFormatter, action: argparse.Action, argument: Argument | None
) -> dict:
    configured = isinstance(argument, Option) and argument.config_default is not None
    nargs = action.nargs
    return {
        "dest": action.dest,
        "flag": action.option_strings[0] if action.option_strings else None,
        "kind": _kind(leaf, action, argument),
        "many": isinstance(action, argparse._AppendAction)
        or nargs in MANY
        or (isinstance(nargs, int) and nargs > 0),
        "required": action.required,
        "choices": None if action.choices is None else list(action.choices),
        "default": None if configured else action.default,
        "default_from": CONFIG if configured else None,
        "help": _portable(formatter._expand_help(action)) if action.help else action.help,
    }


# A default computed from the checkout (draft render --csl) would make the spec differ per machine,
# and the page shows no issue number.
def _portable(text: str) -> str:
    inside = re.compile(re.escape(str(config.PACKAGE_ROOT.parent)) + r"[\\/](\S*)")
    relative = inside.sub(lambda found: found[1].replace("\\", "/"), text)
    return ISSUE.sub("", relative)


def _by_hand(leaf: str) -> list[dict]:
    if leaf != HAND_PARSED:
        raise SpecError(f"{leaf}: no parser, and only {HAND_PARSED!r} may parse by hand")
    # The gate reads every argument but --json as one file to check.
    return [
        {
            "dest": argument.name,
            "flag": None,
            "kind": argument.kind,
            "many": True,
            "required": True,
            "choices": None,
            "default": None,
            "default_from": None,
            "help": argument.help,
        }
        for argument in results.INVOCATIONS[leaf].arguments
    ]


def describe(leaf: str, parser: argparse.ArgumentParser | None, help_line: str) -> dict:
    if parser is None:
        return {"leaf": leaf, "help": help_line, "parameters": _by_hand(leaf)}
    actions = [action for action in parser._actions if _kept(leaf, action)]
    invocation = results.INVOCATIONS.get(leaf)
    arguments = invocation.arguments if invocation else (None,) * len(actions)
    pairs = zip(actions, arguments, strict=True)
    formatter = argparse.HelpFormatter(parser.prog)
    return {
        "leaf": leaf,
        "help": help_line,
        "parameters": [_parameter(leaf, formatter, *pair) for pair in pairs],
    }


def spec(leaf: str) -> dict:
    path = leaf.split()
    parser = _parser(path)
    return describe(leaf, parser, (parser and parser.description) or _offered(path))


def specs() -> dict[str, dict]:
    return {leaf: spec(leaf) for leaf in sorted(leaves())}
