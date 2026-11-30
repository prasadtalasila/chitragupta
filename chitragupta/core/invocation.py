"""A command's arguments as its parser declares them, which the canonical
`command` is built from (#1275 C1). Standard library only."""

from dataclasses import dataclass
from typing import Literal

Kind = Literal["str", "path", "int", "csv"]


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


class Invocation:
    def __init__(self, verb: str, *arguments: Argument) -> None:
        self.verb = verb
        self.arguments = arguments
