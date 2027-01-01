"""When each check of a draft runs in the webapp, and what it costs."""

from collections.abc import Mapping
from types import MappingProxyType
from typing import Literal, NamedTuple


class Check(NamedTuple):
    # After a pause on unsaved text, after a Save, or when the author presses Run.
    timing: Literal["typing", "save", "demand"]
    # A slow one never takes the place a quick one waits for.
    cost: Literal["quick", "slow"]
    # Whether it runs by itself unless the project says otherwise.
    default: bool


def _on_demand(cost: Literal["quick", "slow"]) -> Check:
    return Check("demand", cost, False)


CHECKS: Mapping[str, Check] = MappingProxyType(
    {
        "spelling": Check("typing", "quick", True),
        "style": Check("save", "quick", True),
        "quotation": Check("save", "quick", True),
        "provenance": Check("save", "quick", True),
        "uncited": Check("save", "quick", True),
        "synthesis": Check("save", "quick", False),
        "authorship": Check("save", "quick", False),
        "figure": _on_demand("slow"),
        "coverage": _on_demand("slow"),
        "agenda": _on_demand("slow"),
        "verbatim": _on_demand("slow"),
        "support": _on_demand("slow"),
        "union": _on_demand("slow"),
        "digest": _on_demand("slow"),
        "reader": _on_demand("slow"),
    }
)
