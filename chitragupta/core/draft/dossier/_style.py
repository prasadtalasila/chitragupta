"""`dossier style --from`: the writing style measured from example papers,
written to the dossier's `style.md` (#1181).

Measured numbers and `found-by: table` conflicts are rewritten on every
run; the `## Observed` section and `found-by: skill` conflicts belong to
the drafting skill and are kept. A `low`/`high` the author edited is
reported, never overwritten.
"""

import re
from dataclasses import asdict, replace
from pathlib import Path
from subprocess import run as _run
from typing import TypedDict

from chitragupta.core import collection_filter, programs, results
from chitragupta.core.citekey_safety import citekey_problem
from chitragupta.core.corpus import bib_collections, ledger
from chitragupta.core.draft import style_check, style_notes, style_profile
from chitragupta.core.draft.dossier import SCOPE_MD, STYLE_MD, dossier_dir
from chitragupta.core.draft.dossier._style_doc import (
    Row,
    StyleDoc,
    StyleError,
    derived_bounds,
    aggregate,
    parse,
    render,
    table_conflicts,
)
from chitragupta.core.draft.style_profile import Measures
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.ledger_citable import PARSED
from chitragupta.core.refusals import UsageRefused

__all__ = [
    "Row",
    "StyleDoc",
    "StyleError",
    "aggregate",
    "parse",
    "render",
    "table_conflicts",
]

OBSERVED_TEMPLATE = (
    "<!-- Written by the drafting skill from `content/style-notes/`. "
    "Each pattern needs two or more papers. -->"
)

_COLLECTION = re.compile(r'^collection\s+"?(.+?)"?$')
_VERSION = re.compile(r"(\d+\.\d+\.\d+)")
_STYLE_LINE = re.compile(r"^- style:.*$", re.MULTILINE)
_LANGUAGE_LINE = re.compile(r"^- language:.*$", re.MULTILINE)
_BULLETS = re.compile(r"(?:^- .*\n?)+", re.MULTILINE)


def source_line(doc: StyleDoc) -> str:
    return f"{doc.source} ({len(doc.papers)} papers)"


def record_style(draft: Path, line: str) -> None:
    """Make `scope.md`'s `- style:` line `line`: replaced if present, else
    placed after `- language:`, else after the header bullets."""
    scope = dossier_dir(draft) / SCOPE_MD
    text = scope.read_text(encoding="utf-8")
    if _STYLE_LINE.search(text):
        text = _STYLE_LINE.sub(lambda _: line, text, count=1)
    elif _LANGUAGE_LINE.search(text):
        text = _LANGUAGE_LINE.sub(lambda found: f"{found.group(0)}\n{line}", text, count=1)
    else:
        bullets = _BULLETS.search(text)
        end = bullets.end() if bullets else len(text)
        lead = "" if text[:end].endswith("\n") else "\n"
        text = f"{text[:end]}{lead}{line}\n{text[end:]}"
    scope.write_text(text, encoding="utf-8")


def read_doc(target: Path) -> tuple[str, StyleDoc]:
    """`style.md`'s text and parsed form; a file that cannot be read says
    how to recover."""
    try:
        text = target.read_text(encoding="utf-8")
        return text, parse(text)
    except (StyleError, UnicodeDecodeError) as exc:
        problem = "is not valid UTF-8" if isinstance(exc, UnicodeDecodeError) else str(exc).rstrip(".")
        raise StyleError(
            f"{target} cannot be read: {problem}. Fix the line it names, or delete "
            "style.md and re-run `dossier style --from`."
        ) from exc


def resolve_papers(con, spec: str) -> tuple[str, list[str]]:
    """`(source label, sorted citekeys)` for `spec`, every key checked
    before anything is measured."""
    collection = _COLLECTION.match(spec.strip())
    if collection:
        name = collection.group(1)
        try:
            found = collection_filter.members(con, ledger.all_items(con), name)
        except (bib_collections.UnknownCollection, bib_collections.AmbiguousCollection) as exc:
            raise UsageRefused("\n".join(collection_filter.refusal(exc))) from exc
        label, keys = f'collection "{name}"', sorted(found or ())
    else:
        label = "citekeys"
        keys = sorted({key.strip() for key in spec.split(",") if key.strip()})
    if not keys:
        raise StyleError(f"{spec!r} names no papers to measure.")
    for key in keys:
        problem = citekey_problem(key)
        if problem:
            raise StyleError(f"{key!r} cannot be an example paper: {problem}.")
        row = con.execute("SELECT status FROM items WHERE citekey = ?", (key,)).fetchone()
        if row is None:
            raise StyleError(
                f"{key} is not in the ledger -- run `python -m chitragupta.corpus sync`."
            )
        if row[0] != PARSED:
            raise StyleError(
                f"{key} has no parsed text yet -- run `python -m chitragupta.corpus sync`."
            )
    return label, keys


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


def remeasure(draft: Path, spec: str) -> tuple[Path, list[str]]:
    """Write `style.md` for `draft`; returns it and one notice per feature
    whose `low`/`high` the author had edited."""
    folder = dossier_dir(draft)
    if not (folder / SCOPE_MD).is_file():
        raise StyleError(
            f"{draft} has no dossier ({folder / SCOPE_MD} is missing) -- "
            "run `dossier init` first."
        )
    target = folder / STYLE_MD
    old = read_doc(target)[1] if target.is_file() else None
    with ledger.reading() as con:
        source, keys = resolve_papers(con, spec)
        try:
            rows = aggregate(_measured(con, keys))
            version = _vale_version()
        except style_profile.ProfileValeMissing as exc:
            raise StyleError(str(exc)) from exc
    notices: list[str] = []
    observed = OBSERVED_TEMPLATE
    kept: list[dict[str, str]] = []
    if old is not None:
        observed = old.observed
        kept = [c for c in old.conflicts if c.get("found-by") == "skill"]
        previous = {row.feature: row for row in old.rows}
        for index, row in enumerate(rows):
            before = previous.get(row.feature)
            if before and (before.low, before.high) != derived_bounds(before):
                rows[index] = replace(row, low=before.low, high=before.high)
                notices.append(
                    f"{row.feature}: kept your low {before.low} and high {before.high}; "
                    f"this run measured {row.low} to {row.high}."
                )
    doc = StyleDoc(source, keys, rows, observed, table_conflicts(rows) + kept, version)
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_text(render(doc), encoding="utf-8")
    return target, notices


def learnt_from(spec: str) -> tuple[str, str | None]:
    """The `scope.md` source text for `spec` and the dialect its papers'
    paragraphs are written in, None when too close to call."""
    with ledger.reading() as con:
        source, keys = resolve_papers(con, spec)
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
    rows: list[StyleRowPayload]
    edited: list[str]
    check: bool
    copied: dict[str, list[str]]
    note_states: dict[str, str]


class StyleCheckResult(TypedDict):
    copied: dict[str, list[str]]
    notes: dict[str, str]


def check(draft: Path) -> StyleCheckResult:
    """Wording of a listed paper found in `style.md`, and each paper's
    note as fresh, stale or missing. Reads only."""
    target = dossier_dir(draft) / STYLE_MD
    if not target.is_file():
        raise StyleError(f"{target} does not exist -- run `dossier style --from` first.")
    text, doc = read_doc(target)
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
    return StyleCheckResult(copied=copied, notes=notes)


_scan = check

STYLE = Invocation(
    "draft dossier style",
    Positional("draft", kind="path"),
    Option("from_spec", "--from"),
    Flag("check", "--check"),
)


@results.command(STYLE)
def build_dossier_style(
    draft: str, *, from_spec: str | None = None, check: bool = False
) -> DossierStylePayload:
    if check == bool(from_spec):
        raise StyleError(
            'Pass --from <spec> to measure (`collection "<name>"` or a comma-separated '
            "citekey list), or --check to scan style.md; not both."
        )
    found = StyleCheckResult(copied={}, notes={})
    notices: list[str] = []
    if check:
        found = _scan(Path(draft))
        path = dossier_dir(Path(draft)) / STYLE_MD
    else:
        path, notices = remeasure(Path(draft), from_spec)
    doc = parse(path.read_text(encoding="utf-8"))
    if not check:
        record_style(Path(draft), f"- style: {source_line(doc)}")
    return DossierStylePayload(
        path=str(path),
        source=source_line(doc),
        papers=doc.papers,
        rows=[StyleRowPayload(**asdict(row)) for row in doc.rows],
        edited=notices,
        check=check,
        copied=found["copied"],
        note_states=found["notes"],
    )
