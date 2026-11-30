"""A command's arguments as its parser declares them, which the canonical
`command` is built from (#1275 C1). Standard library only."""

import shlex
from collections.abc import Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

# `words`: one flag, then each value (nargs); `append`: the flag per value.
Kind = Literal["str", "path", "int", "float", "csv", "words", "append"]


@dataclass(frozen=True)
class Positional:
    name: str
    kind: Kind = "str"


@dataclass(frozen=True)
class Option:
    name: str
    flag: str
    kind: Kind = "str"
    default: object = None
    # Read from config.toml at run time, so always written with the value used.
    config_default: bool = False


@dataclass(frozen=True)
class Flag:
    name: str
    flag: str


Argument = Positional | Option | Flag


def _word(kind: Kind, value: object) -> str:
    return str(Path(str(value))) if kind == "path" else str(value)


def _positional(argument: Positional, value: object) -> list[str]:
    if value is None:
        return []
    values = value if isinstance(value, (list, tuple)) else [value]
    return [_word(argument.kind, item) for item in values]


def _option(argument: Option, value: object) -> list[str]:
    if value is None or value is False or value in ([], ()):
        return []
    if not argument.config_default and value == argument.default:
        return []
    if argument.kind == "append":
        return [word for item in value for word in (argument.flag, str(item))]
    if argument.kind == "words":
        return [argument.flag, *(str(item) for item in value)]
    if argument.kind == "csv":
        return [argument.flag, ",".join(value)]
    return [argument.flag, _word(argument.kind, value)]


def _words(argument: Argument, value: object) -> list[str]:
    if isinstance(argument, Positional):
        return _positional(argument, value)
    if isinstance(argument, Flag):
        return [argument.flag] if value else []
    return _option(argument, value)


class Invocation:
    def __init__(self, verb: str, *arguments: Argument) -> None:
        self.verb = verb
        self.arguments = arguments

    def command(self, arguments: Mapping[str, object]) -> str:
        """C1's rule: the layer's module, the verb, the positionals and the
        options in declaration order, a literal default left out, `--json` last."""
        group, *rest = self.verb.split()
        words = ["python", "-m", f"chitragupta.{group}", *rest]
        for argument in self.arguments:
            words += _words(argument, arguments[argument.name])
        return shlex.join([*words, "--json"])
