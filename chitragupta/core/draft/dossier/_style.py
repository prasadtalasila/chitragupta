"""`dossier style --from`: the writing style measured from example papers, written to the dossier's
`style.md`.

Measured numbers and `found-by: table` conflicts are rewritten on every run; `## Observed` and
`found-by: skill` conflicts belong to the drafting skill and are kept. A `low`/`high` the author
edited is reported, never overwritten.
"""

import re
from dataclasses import asdict, replace
from pathlib import Path
from subprocess import run as _run
from typing import TypedDict

from chitragupta.core import programs, results
from chitragupta.core.journal import refuse_in_flight, write_draft_file
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.style import (
    check as style_check,
    notes as style_notes,
    profile as style_profile,
)
from chitragupta.core.draft.dossier_files import SCOPE_MD, STYLE_MD, dossier_dir
from chitragupta.core.draft.dossier._style_doc import (
    Row,
    StyleDoc,
    StyleError,
    derived_bounds,
    aggregate,
    parse,
    read_doc,
    read_for_check,
    render,
    table_conflicts,
)
from chitragupta.core.draft.dossier._style_observed import (
    ObservedPattern,
    StyleConflict,
    conflicts_of,
    observed_patterns,
)
from chitragupta.core.draft.dossier._style_scope import record_style, source_line
from chitragupta.core.draft.dossier._style_sources import (
    Specs,
    StyleChosen,
    as_list,
    choose,
    chosen_of,
    resolve_papers,
)
from chitragupta.core.draft.style.profile import Measures
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional

__all__ = [
    "Row",
    "StyleDoc",
    "StyleError",
    "aggregate",
    "parse",
    "read_doc",
    "render",
    "resolve_papers",
    "table_conflicts",
]

OBSERVED_TEMPLATE = (
    "<!-- Written by the drafting skill from `content/style/citekeys/`. "
    "Each pattern needs two or more papers. -->"
)

_VERSION = re.compile(r"(\d+\.\d+\.\d+)")


def _vale_version() -> str:
    vale = programs.resolve_program("vale")
    if vale is None:
        raise style_profile.ProfileValeMissing(
            "vale is not on PATH, so no style profile was measured."
        )
    result = _run([vale, "--version"], capture_output=True, text=True, check=False)
    found = _VERSION.search(result.stdout)
    return f"Vale {found.group(1) if found else 'unknown'}, vendored detectors"


def _measured(con, keys: list[str]) -> dict[str, Measures]:
    return {key: style_profile.measure(style_profile.paper_blocks(con, key)) for key in keys}


def _carried_over(
    rows: list[Row], old: StyleDoc | None
) -> tuple[str, list[dict[str, str]], list[str]]:
    """`## Observed`, the skill's conflicts, and any `low`/`high` the author edited (written into
    `rows`).
    """
    if old is None:
        return OBSERVED_TEMPLATE, [], []
    kept = [c for c in old.conflicts if c.get("found-by") == "skill"]
    notices: list[str] = []
    previous = {row.feature: row for row in old.rows}
    for index, row in enumerate(rows):
        before = previous.get(row.feature)
        if before and (before.low, before.high) != derived_bounds(before):
            rows[index] = replace(row, low=before.low, high=before.high)
            notices.append(
                f"{row.feature}: kept your low {before.low} and high {before.high}; "
                f"this run measured {row.low} to {row.high}."
            )
    return old.observed, kept, notices


def remeasure(draft: Path, specs: Specs) -> tuple[Path, list[str]]:
    """Also returns one notice per feature whose `low`/`high` the author had edited."""
    folder = dossier_dir(draft)
    if not (folder / SCOPE_MD).is_file():
        raise StyleError(
            f"{draft} has no dossier ({folder / SCOPE_MD} is missing) -- run `dossier init` first."
        )
    target = folder / STYLE_MD
    refuse_in_flight("The style profile", [target])
    old = read_doc(target)[1] if target.is_file() else None
    with ledger.reading() as con:
        chosen = choose(con, specs)
        try:
            rows = aggregate(_measured(con, chosen.papers))
            version = _vale_version()
        except style_profile.ProfileValeMissing as exc:
            raise StyleError(str(exc)) from exc
    observed, kept, notices = _carried_over(rows, old)
    conflicts = table_conflicts(rows) + kept
    doc = StyleDoc(
        chosen.label, chosen.papers, rows, observed, conflicts, version, single=chosen.single
    )
    write_draft_file("The style profile", target, render(doc))
    return target, notices


def learnt_from(specs: Specs) -> tuple[str, str | None]:
    """The `scope.md` source text for `specs` and its papers' dialect, None when too close to
    call.
    """
    with ledger.reading() as con:
        source, keys = resolve_papers(con, specs)
        text = "\n\n".join(
            block.text
            for key in keys
            for block in style_profile.paper_blocks(con, key)
            if block.kind == "paragraph"
        )
    try:
        counts = style_check.dialect_counts(text)
    except style_check.MissingBinary as exc:
        raise StyleError(str(exc)) from exc
    found = style_check.dialect_of(counts)
    return f"{source} ({len(keys)} papers)", found[0] if found else None


class StyleAbsent(StyleError):
    REASON = "not_found"
    http_status = 404


class StyleRowPayload(TypedDict):
    feature: str
    low: str
    high: str
    papers: int
    values: str
    repair: str


class DossierStylePayload(Envelope, results.Noted):
    path: str
    source: str
    papers: list[str]
    chosen: StyleChosen
    rows: list[StyleRowPayload]
    observed: list[ObservedPattern]
    conflicts: list[StyleConflict]
    edited: list[str]
    check: bool
    copied: dict[str, list[str]]
    note_states: dict[str, str]
    unreadable: list[str]


class StyleCheckResult(TypedDict):
    copied: dict[str, list[str]]
    notes: dict[str, str]
    unreadable: list[str]


def dossier_style_verdict(payload: DossierStylePayload) -> int:
    return 1 if payload["unreadable"] else 0


def check(draft: Path) -> StyleCheckResult:
    """Wording of a listed paper found in `style.md`, and each paper's note as fresh, stale or
    missing, and the conflict lines that cannot be read.
    """
    target = dossier_dir(draft) / STYLE_MD
    if not target.is_file():
        raise StyleAbsent(f"{target} does not exist -- run `dossier style --from` first.")
    text, doc, unreadable = read_for_check(target)
    keys = doc.papers
    copied: dict[str, list[str]] = {}
    notes: dict[str, str] = {}
    with ledger.reading() as con:
        for key in keys:
            try:
                runs = style_notes.copied_runs(key, text)
            except style_notes.StyleNotesError:
                runs = []
            if runs:
                copied[key] = runs
            found = style_notes.read(con, key)
            notes[key] = "missing" if found is None else "stale" if found["stale"] else "fresh"
    return StyleCheckResult(copied=copied, notes=notes, unreadable=unreadable)


_scan = check

STYLE = Invocation(
    "draft dossier style",
    Positional("draft", kind="path"),
    Option("from_spec", "--from", kind="append"),
    Flag("check", "--check"),
)


@results.command(STYLE)
def build_dossier_style(
    draft: str, *, from_spec: Specs | None = None, check: bool = False
) -> DossierStylePayload:
    specs = [spec for spec in as_list(from_spec or []) if spec]
    if check == bool(specs):
        raise StyleError(
            'Pass --from <spec> to measure (`collection "<name>"` or a comma-separated '
            "citekey list; repeat it to mix them), or --check to scan style.md; not both."
        )
    found = StyleCheckResult(copied={}, notes={}, unreadable=[])
    notices: list[str] = []
    if check:
        found = _scan(Path(draft))
        path = dossier_dir(Path(draft)) / STYLE_MD
    else:
        path, notices = remeasure(Path(draft), specs)
    _text, doc, _unreadable = read_for_check(path)
    if not check:
        record_style(Path(draft), f"- style: {source_line(doc)}")
    with ledger.reading() as con:
        chosen = chosen_of(con, doc)
    return DossierStylePayload(
        path=str(path),
        source=source_line(doc),
        papers=doc.papers,
        chosen=chosen,
        rows=[StyleRowPayload(**asdict(row)) for row in doc.rows],
        observed=observed_patterns(doc.observed),
        conflicts=conflicts_of(doc.conflicts),
        edited=notices,
        check=check,
        copied=found["copied"],
        note_states=found["notes"],
        unreadable=found["unreadable"],
    )
