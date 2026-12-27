"""A command's arguments as its parser declares them, which the canonical `command` is built
from.
"""

import shlex
from collections.abc import Callable, Mapping
from dataclasses import dataclass
from pathlib import Path
from typing import Literal

# `words`: one flag, then each value (nargs); `append`: the flag per value; `pairs`: per two.
Kind = Literal["str", "path", "int", "float", "csv", "words", "append", "pairs"]


@dataclass(frozen=True)
class Positional:
    name: str
    kind: Kind = "str"
    help: str | None = None


@dataclass(frozen=True)
class Option:
    name: str
    flag: str
    kind: Kind = "str"
    default: object = None
    # The default a run resolves when the option is unset, which another
    # project or version may resolve differently: always written, with the
    # value used.
    config_default: Callable[[], object] | None = None
    # The parser leaves it None and the builder resolves `default`, a
    # constant of this version: left out at that value, like a literal.
    resolved: bool = False
    # False for a one-time write the document does not reproduce.
    recorded: bool = True


@dataclass(frozen=True)
class Flag:
    name: str
    flag: str
    # A `store_false` flag: written when the argument is False, not when true.
    negated: bool = False


Argument = Positional | Option | Flag


def _word(kind: Kind, value: object) -> str:
    return str(Path(str(value))) if kind == "path" else str(value)


def _positional(argument: Positional, value: object) -> list[str]:
    if value is None:
        return []
    values = value if isinstance(value, (list, tuple)) else [value]
    return [_word(argument.kind, item) for item in values]


def _is_default(argument: Option, value: object) -> bool:
    if argument.kind == "csv":
        return tuple(value) == argument.default  # type: ignore[call-overload]
    return value == argument.default


def _option(argument: Option, value: object) -> list[str]:
    if value is None and argument.config_default is not None:
        value = argument.config_default()
    if not argument.recorded or value is None or value is False or value in ([], ()):
        return []
    if argument.config_default is None and _is_default(argument, value):
        return []
    if argument.kind == "append":
        given = [value] if isinstance(value, str) else value
        return [word for item in given for word in (argument.flag, str(item))]
    if argument.kind == "pairs":
        pairs = zip(value[::2], value[1::2])  # type: ignore[index]
        return [str(word) for pair in pairs for word in (argument.flag, *pair)]
    if argument.kind == "words":
        return [argument.flag, *(str(item) for item in value)]
    if argument.kind == "csv":
        return [argument.flag, ",".join(value)]
    return [argument.flag, _word(argument.kind, value)]


def _words(argument: Argument, value: object) -> list[str]:
    if isinstance(argument, Positional):
        return _positional(argument, value)
    if isinstance(argument, Flag):
        given = value is False if argument.negated else bool(value)
        return [argument.flag] if given else []
    return _option(argument, value)


class Invocation:
    # `slow`: every webapp route of the verb runs off the core thread.
    def __init__(self, verb: str, *arguments: Argument, slow: bool = False) -> None:
        self.verb = verb
        self.arguments = arguments
        self.slow = slow

    def command(self, arguments: Mapping[str, object]) -> str:
        """The verb, the positionals and the options in declaration order, a literal default left
        out, `--json` last. An argument a builder does not take is unset.
        """
        group, *rest = self.verb.split()
        words = ["python", "-m", f"chitragupta.{group}", *rest]
        for argument in self.arguments:
            words += _words(argument, arguments.get(argument.name))
        return shlex.join([*words, "--json"])
