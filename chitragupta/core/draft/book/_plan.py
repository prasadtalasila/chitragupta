"""The outline as the assembly places it: parts, entries in order, and the file each acceptance
unit lives in.
"""

from dataclasses import dataclass, field
from pathlib import Path

from chitragupta.core.draft import spec
from chitragupta.core.draft.spec import _matter
from chitragupta.core.draft.spec._align import chapters, section_described
from chitragupta.core.draft.spec._read import read_parsed


@dataclass(frozen=True)
class Entry:
    id: str
    unit: str | None
    title: str
    part: str
    matter: str | None
    sections: tuple[tuple[str, str], ...] = ()

    @property
    def generated(self) -> bool:
        return self.unit is None

    @property
    def indexed(self) -> bool:
        return self.matter in (None, _matter.APPENDICES)


@dataclass(frozen=True)
class Part:
    id: str
    title: str
    entries: tuple[Entry, ...]

    @property
    def matter(self) -> str | None:
        return self.id if self.id in (_matter.FRONT, _matter.APPENDICES, _matter.BACK) else None


@dataclass(frozen=True)
class Plan:
    title: str
    author: str | None
    solutions: str
    parts: tuple[Part, ...]
    outline_digest: str
    units: tuple[Entry, ...] = field(default=())

    @property
    def has_index(self) -> bool:
        return any(entry.id == _matter.INDEX for part in self.parts for entry in part.entries)

    @property
    def has_solutions_page(self) -> bool:
        return any(
            entry.id == _matter.SOLUTIONS_PAGE for part in self.parts for entry in part.entries
        )


def _entry(chapter: dict, declared: list[dict]) -> Entry:
    generated = chapter["id"] in _matter.GENERATED
    single = not generated and bool(declared) and not section_described(chapter, declared)
    return Entry(
        id=chapter["id"],
        unit=None if generated else declared[0]["id"] if single else chapter["id"],
        title=chapter["title"],
        part=chapter["ancestors"][-1],
        matter=_matter.matter(chapter),
        sections=tuple((each["id"], each["title"]) for each in declared),
    )


def read_plan(book: Path) -> Plan:
    text, parsed = read_parsed(book)
    found = [_entry(chapter, declared) for chapter, declared in chapters(parsed)]
    parts = tuple(
        Part(head["id"], head["title"], tuple(each for each in found if each.part == head["id"]))
        for head in parsed["units"]
        if head["kind"] == "part"
    )
    return Plan(
        title=parsed["title"],
        author=parsed["author"],
        solutions=parsed["solutions"],
        parts=parts,
        outline_digest=spec.digest(text),
        units=tuple(each for each in found if not each.generated),
    )
