"""What one `config.toml` setting is."""

from dataclasses import dataclass
from typing import Literal

Kind = Literal[
    "text",
    "path",
    "content_dir",
    "author_id",
    "bool",
    "choice",
    "int",
    "float",
    "workers",
    "seconds_or_off",
    "int_or_off",
    "model",
]


@dataclass(frozen=True)
class Setting:
    table: str
    key: str
    env: str
    kind: Kind
    default: object
    help: str
    # Closed for "choice"; the ids docs/CONFIG.md names for "model".
    choices: tuple[str, ...] = ()
    minimum: float | None = None
    maximum: float | None = None
    guided: bool = False

    @property
    def name(self) -> str:
        return f"{self.table}.{self.key}"
