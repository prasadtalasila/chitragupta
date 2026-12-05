"""One entry of `write-views.json`: a write route the page offers."""

from collections.abc import Mapping
from dataclasses import dataclass


@dataclass(frozen=True)
class WriteView:
    path: str
    leaf: str
    label: str
    fields: Mapping[str, str]
    files: tuple[str, ...] = ()
    # Drawn as a second button on the read view of the same leaf, which
    # sends that view's values the route takes; otherwise its own entry.
    beside: bool = False
    # A tier-4 route: the page posts it only through its confirmation.
    confirm: bool = False

    def document(self, unprinted: tuple[str, ...]) -> dict:
        return {
            "path": self.path,
            "leaf": self.leaf,
            "label": self.label,
            "fields": dict(self.fields),
            "only": {},
            "single": [],
            "optional": [],
            "files": list(self.files),
            "unprinted": list(unprinted),
            "beside": self.beside,
            "confirm": self.confirm,
        }


def same(*names: str) -> dict[str, str]:
    return {name: name for name in names}
