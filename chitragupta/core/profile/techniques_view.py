"""The catalogue as an author looks through it: `profile technique list` and `show`."""

from typing import Literal, TypedDict

from chitragupta.core import results
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation, Option, Positional
from chitragupta.core.printable import printable
from chitragupta.core.profile import catalogue as entries
from chitragupta.core.profile._fields import GENRES
from chitragupta.core.profile.authors import everything
from chitragupta.core.profile.catalogue import Catalogue
from chitragupta.core.refusals import NotFound, UsageRefused


class TechniqueRow(TypedDict):
    id: str
    kind: Literal["technique", "shape"]
    name: str
    does: str


class StrainRow(TypedDict):
    rule: str
    when: str


class TechniqueDetail(TypedDict):
    name: str
    does: str
    check: str
    tier: str
    reader: str
    needs: str
    rules: list[str]
    strains: list[StrainRow]
    fit: dict[str, str]
    because: str


class Step(TypedDict):
    id: str
    name: str


class ShapeDetail(TypedDict):
    name: str
    says: str
    steps: list[Step]
    when: str
    costs: str
    # Each genre it does not suit, with the reasons.
    unsuited: dict[str, list[str]]


class MistakeDetail(TypedDict):
    name: str
    compared: str
    unmet: str
    tier: str
    today: str


class TechniqueListPayload(Envelope, results.Noted):
    techniques: list[TechniqueRow]


class TechniqueShowPayload(Envelope, results.Noted):
    id: str
    kind: Literal["technique", "shape", "mistake"]
    # What an alias stands for.
    stands_for: str | None
    technique: TechniqueDetail | None
    shape: ShapeDetail | None
    mistake: MistakeDetail | None


def _family(key: str) -> str:
    return "X" if key.startswith("X-") else key[:2]


def _rows(catalogue: Catalogue) -> list[TechniqueRow]:
    chosen = [
        TechniqueRow(id=key, kind="technique", name=each.name, does=each.does)
        for key, each in catalogue.techniques.items()
    ]
    shapes = [
        TechniqueRow(id=key, kind="shape", name=each.name, does=each.says)
        for key, each in catalogue.shapes.items()
        if _family(key) != "WS"
    ]
    return chosen + shapes


def _suits(row: TechniqueRow, genre: str, catalogue: Catalogue) -> bool:
    if row["kind"] == "shape":
        return not entries.unsuited(catalogue, row["id"], genre)
    return catalogue.techniques[row["id"]].fit[genre] != "must not"


@results.command(
    Invocation("profile technique list", Option("family", "--family"), Option("genre", "--genre"))
)
def build_technique_list(
    *, family: str | None = None, genre: str | None = None
) -> TechniqueListPayload:
    catalogue = everything()
    rows = _rows(catalogue)
    if family is not None:
        known = sorted({_family(row["id"]) for row in rows})
        if family.upper() not in known:
            raise UsageRefused(
                f"There is no family `{printable(family)}`. The families are {', '.join(known)}."
            )
        rows = [row for row in rows if _family(row["id"]) == family.upper()]
    if genre is not None:
        if genre not in GENRES:
            raise UsageRefused(
                f"`{printable(genre)}` is not a genre here. The genres are {', '.join(GENRES)}."
            )
        rows = [row for row in rows if _suits(row, genre, catalogue)]
    return TechniqueListPayload(techniques=rows)


def _technique(key: str, catalogue: Catalogue) -> TechniqueDetail | None:
    found = entries.technique(catalogue, key)
    if found is None:
        return None
    return TechniqueDetail(
        name=found.name,
        does=found.does,
        check=found.check,
        tier=found.tier,
        reader=found.reader,
        needs=found.needs,
        rules=list(found.rules),
        strains=[StrainRow(rule=each.rule, when=each.when) for each in found.strains],
        fit=dict(found.fit),
        because=found.because,
    )


def _step(key: str, catalogue: Catalogue) -> Step:
    found = catalogue.shapes.get(key) or entries.technique(catalogue, key)
    return Step(id=key, name=found.name if found else "")


def _shape(key: str, catalogue: Catalogue) -> ShapeDetail | None:
    found = catalogue.shapes.get(key)
    if found is None:
        return None
    reasons = {genre: list(entries.unsuited(catalogue, key, genre)) for genre in GENRES}
    return ShapeDetail(
        name=found.name,
        says=found.says,
        steps=[_step(step, catalogue) for step in found.steps],
        when=found.when,
        costs=found.costs,
        unsuited={genre: said for genre, said in reasons.items() if said},
    )


def _mistake(key: str, catalogue: Catalogue) -> MistakeDetail | None:
    found = catalogue.mistakes.get(key)
    if found is None:
        return None
    return MistakeDetail(
        name=found.name,
        compared=found.compared,
        unmet=found.unmet,
        tier=found.tier,
        today=found.today,
    )


@results.command(Invocation("profile technique show", Positional("key")))
def build_technique_show(key: str) -> TechniqueShowPayload:
    catalogue = everything()
    technique, shape = _technique(key, catalogue), _shape(key, catalogue)
    mistake = _mistake(key, catalogue)
    kind = "technique" if technique else "shape" if shape else "mistake"
    if not (technique or shape or mistake):
        raise NotFound(
            f"There is no `{printable(key)}` in the catalogue; `profile technique list` prints it."
        )
    alias = catalogue.aliases.get(key)
    return TechniqueShowPayload(
        id=key,
        kind=kind,
        stands_for=alias.target if alias else None,
        technique=technique,
        shape=shape,
        mistake=mistake,
    )
