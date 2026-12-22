"""The two ready-made questions, offered when the file can answer them."""

from collections.abc import Collection
from typing import Literal, TypedDict

from chitragupta.core.corpus.citations._filters import Filter
from chitragupta.core.refusals import UsageRefused

PresetName = Literal["missing", "influential"]


class Preset(TypedDict):
    name: PresetName
    label: str
    filters: list[str]
    sort: str
    desc: bool


_PRESETS: tuple[Preset, ...] = (
    {
        "name": "missing",
        "label": "Missing from my corpus",
        "filters": ["kind:external", "maybe_corpus:unknown"],
        "sort": "corpus_links",
        "desc": True,
    },
    {
        "name": "influential",
        "label": "Influential in my corpus",
        "filters": ["kind:corpus"],
        "sort": "cited_by_count",
        "desc": True,
    },
)


def offered(fields: Collection[str]) -> list[Preset]:
    return [_adapted(preset, fields) for preset in _PRESETS if not _lacks(preset, fields)]


def chosen(name: PresetName, fields: Collection[str]) -> Preset:
    preset = next(each for each in _PRESETS if each["name"] == name)
    lacking = _lacks(preset, fields)
    if lacking:
        raise UsageRefused(f"--{name} needs {', '.join(lacking)}, which the network does not have.")
    return _adapted(preset, fields)


def refuse_contradiction(preset: Preset, filters: Collection[Filter]) -> None:
    """Repeating a name means OR, so a filter on a preset's own name would widen it."""
    fixed = dict(expression.split(":", 1) for expression in preset["filters"])
    for each in filters:
        if each.name in fixed and each.key != (each.name, fixed[each.name]):
            raise UsageRefused(
                f"--{preset['name']} already sets {each.name}: leave out {each.expression!r}."
            )


def _name(expression: str) -> str:
    return expression.partition(":")[0]


# True of every paper when the file declares no such attribute.
def _asks_unknown(expression: str) -> bool:
    return expression.endswith(":unknown")


def _lacks(preset: Preset, fields: Collection[str]) -> list[str]:
    needed = [_name(each) for each in preset["filters"] if not _asks_unknown(each)]
    return [name for name in (*needed, preset["sort"]) if name not in fields]


def _adapted(preset: Preset, fields: Collection[str]) -> Preset:
    filters = [each for each in preset["filters"] if _name(each) in fields]
    return {**preset, "filters": filters}
