"""The citekey union invariant: the citekeys out must be the citekeys in.

Each accepted unit recorded its citekeys under `content/specs/<book>/units/`,
so the union of the inputs' citekeys must equal the union in the assembled
`book.tex`: set arithmetic, no model, no threshold (docs/RAG.md on silent drops).

`book.tex` only `\\input`s its units, so its own text has no citekeys;
`_citekey_union_includes` resolves the includes. **Dropped** is an accepted
unit the assembly never includes; **appeared** is a citekey in an included
non-unit file, withheld while any unit is unchecked. A unit whose record is
not `accepted` (stale records describe text that no longer exists) is named,
never compared against. A review aid, never a gate, no write lock.

Usage:
    python -m chitragupta.review union content/rendered/<book>/book.tex
    python -m chitragupta.review union content/rendered/<book>/book.tex --write
"""

import json
import shlex
from collections.abc import Sequence
from pathlib import Path
from typing import TypedDict

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft import unit
from chitragupta.core import results, review
from chitragupta.core.envelope import Envelope
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _book_paths, _citekey_union_includes, _citekey_union_render
from chitragupta.core.review._citekey_union_result import UnionResult, UnitInput

ASSEMBLED = "assembled document"


class UnionUnitChecked(TypedDict):
    unit: str
    included: bool


class UnionUnitUnchecked(TypedDict):
    unit: str
    state: str
    included: bool


class UnionFinding(TypedDict):
    id: str
    citekey: str
    status: str
    units: list[str]


class UnionReport(review.AidEnvelope):
    units_checked: list[UnionUnitChecked]
    units_unchecked: list[UnionUnitUnchecked]
    units_omitted: list[str]
    includes_outside_units: list[str]
    includes_unresolved: list[str]
    citekeys_outside_units: int
    appeared_determinable: bool
    findings: list[UnionFinding]


class UnionPayload(UnionReport, results.Noted):
    written: dict[str, str]


def _recorded_citekeys(book: Path, unit_id: str) -> list[str]:
    """The citekeys `unit accept` recorded for `unit_id`.

    No error handling: only called once `unit.state` said `accepted`,
    which means the record parsed and its digests matched.
    """
    record = json.loads(unit.record_path(book, unit_id).read_text(encoding="utf-8"))
    return list(record["citekeys"])


def _citekeys(text: str, name: str | Path) -> set[str]:
    """Every citekey in `text`, by `unit accept`'s extractor, so both sides
    of the subtraction are the same set."""
    return {key for _, key in citation_gate.extract_citekeys_for(name, text)}


def compute(assembled: Path) -> UnionResult:
    """The invariant over `assembled` and the book it was composed from.

    Raises `unit.UnitError` or `spec.SpecError` for a path in no book or with
    an unparsable outline: inventing an expected set is the failure this
    catches. `_book_paths` maps the assembly to the records' directory.
    """
    assembled = Path(assembled)
    book = _book_paths.drafts_dir_for(assembled)
    units = unit.acceptance_units(book)
    text = assembled.read_text(encoding="utf-8")
    included, others, unread = _citekey_union_includes.split(
        assembled.parent, text, {entry["id"] for entry in units}
    )

    result = UnionResult(
        assembled=assembled,
        # Never a unit's citekeys: that would answer with its own input.
        own=_citekeys(text, assembled).union(*(_citekeys(body, name) for name, body in others)),
        outside_units=[name for name, _ in others],
        unresolved=unread,
    )
    for entry in units:
        unit_id = entry["id"]
        state = unit.state(book, unit_id)
        # Without a usable record there are no citekeys to call lost, so a
        # non-accepted unit is unchecked, never dropped.
        if state == "accepted":
            result.checked.append(
                UnitInput(unit_id, state, unit_id in included, _recorded_citekeys(book, unit_id))
            )
        else:
            result.unchecked.append(UnitInput(unit_id, state, unit_id in included))
    return result


def refuse_a_unit(assembled: Path) -> str | None:
    """Why `assembled` is one of the book's own units, if it is.

    Pointed at a unit, this aid would call every other unit's citekeys
    dropped. Checked by id, so it holds for both suffixes.
    """
    book = _book_paths.drafts_dir_for(Path(assembled))
    if Path(assembled).stem in {entry["id"] for entry in unit.acceptance_units(book)}:
        return (
            f"{assembled} is unit `{Path(assembled).stem}` of {book}, not an assembly of "
            "its units. This aid compares a composed book against the units it was "
            "composed from; pointed at one unit it would report every other unit's "
            "citekeys as lost. Name the assembled document instead."
        )
    return None


def _command(assembled: Path, as_json: bool, write: bool) -> str:
    parts = ["python", "-m", "chitragupta.review", "union", str(assembled)]
    if as_json:
        parts += ["--json"]
    if write:
        parts += ["--write"]
    return shlex.join(parts)


# `spec.SpecError` and `unit.UnitError` (a path in no book, an unparsable
# outline) and the unit refusal leave as raised, before the report shows.
# `record_json` and `write` are recorded in `command` until #1275 makes it canonical.
@results.command("review union", lambda a: _command(Path(a["draft"]), a["record_json"], a["write"]))
def build_union(
    draft: Path,
    *,
    formats: Sequence[str] = review.FORMATS,
    record_json: bool = False,
    write: bool = False,
    envelope: Envelope,
    notes: list[str],
) -> UnionPayload:
    assembled = review.reviewable(draft, ASSEMBLED)
    refusal = refuse_a_unit(assembled)
    if refusal:
        raise UsageRefused(refusal, exit_code=1)
    result = compute(assembled)
    command = envelope["command"]
    payload = review.placed(envelope, _citekey_union_render.union_payload(result, command))
    written = review.show_then_file(
        assembled,
        "union",
        payload,
        lambda: _citekey_union_render.render_markdown(result, command),
        formats,
        filing=write,
        notes=notes,
    )
    return UnionPayload(**payload, written=written)
