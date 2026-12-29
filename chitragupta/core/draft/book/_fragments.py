r"""Step 4: each accepted unit as a fragment, after a check that no table, figure or equation id is
used by two units.
"""

import re
import shutil
from collections import defaultdict
from pathlib import Path

from chitragupta.core import events
from chitragupta.core.draft import unit as units
from chitragupta.core.draft.book import _labels
from chitragupta.core.draft.book._context import Context, Outcome, Stop
from chitragupta.core.draft.book._files import clear_pdfs
from chitragupta.core.draft.book._formats import inputs_digest
from chitragupta.core.draft.book._plan import Entry
from chitragupta.core.draft.book._registries import INDEX_TERMS
from chitragupta.core.draft.book._types import BuiltChapter
from chitragupta.core.draft.citation_gate import is_latex
from chitragupta.core.draft.render import render_draft
from chitragupta.core.draft.render_output._request import RenderRequest
from chitragupta.core.draft.render_output._citeproc import drop_manual_refs
from chitragupta.core.draft.spec._align import authored_sections

_MARKER = re.compile(r"<!--\s*(table|figure|equation):\s*(\S+)\s*-->")
_NOTE = re.compile(r"^\[(tikz-libraries|floats|check|unicode)\] (\S+)")
_INCLUDES = {"floats": "floats", "check": "check", "unicode": "unicode"}


def collisions(ctx: Context) -> list[str]:
    owners: dict[tuple[str, str], list[str]] = defaultdict(list)
    for entry in ctx.plan.units:
        text = units.draft_path(ctx.book, entry.unit).read_text(encoding="utf-8")
        for kind, name in sorted(set(_MARKER.findall(text))):
            owners[(kind, name)].append(entry.unit)
    return [
        f"{kind} `{name}` is used by {', '.join(named)}; rename it in all but one unit"
        for (kind, name), named in owners.items()
        if len(named) > 1
    ]


def _noted(ctx: Context) -> events.OnEvent:
    outer = events.current()

    def record(event: events.Event) -> None:
        found = _NOTE.match(str(event.get("text", ""))) if event.get("kind") == "notice" else None
        if found and found.group(1) == "tikz-libraries":
            ctx.libraries.update(found.group(2).split(","))
        elif found:
            ctx.includes.add(_INCLUDES[found.group(1)])
        outer(event)

    return record


def _convert(ctx: Context, entry: Entry, source: Path) -> Path:
    if is_latex(source):
        target = ctx.folder / f"{entry.unit}.tex"
        shutil.copyfile(source, target)
        return target
    index = ctx.folder / INDEX_TERMS if ctx.index_terms and entry.indexed else None
    omit = entry.indexed and ctx.plan.solutions != "chapter-end"
    with events.sink(_noted(ctx)):
        return render_draft(
            RenderRequest(
                str(source),
                "tex",
                fragment=True,
                index_terms=str(index) if index else None,
                omit_solutions=omit,
            )
        )


def _printed_sections(entry: Entry, source: Path) -> list[str]:
    """The outline ids of the sections the fragment keeps: a Markdown unit's own reference list is
    dropped from it.
    """
    ids = [section for section, _ in entry.sections]
    if is_latex(source):
        return ids
    text = source.read_text(encoding="utf-8")
    kept = authored_sections(drop_manual_refs(text))
    found = []
    for name, title in zip(ids, authored_sections(text)):
        if kept and kept[0] == title:
            found.append(name)
            kept.pop(0)
    return found


def _section_labelled(entry: Entry, target: Path, source: Path) -> str | None:
    if not entry.sections or entry.unit != entry.id:
        return None
    text, left = _labels.place_section_labels(
        target.read_text(encoding="utf-8"), _printed_sections(entry, source)
    )
    if left is None:
        target.write_text(text, encoding="utf-8")
    return left


def _labelled(entry: Entry, target: Path, source: Path) -> str | None:
    labels = list(dict.fromkeys([entry.unit, entry.id]))
    text, left = _labels.place_labels(
        target.read_text(encoding="utf-8"), entry.unit, labels, wrapped=not is_latex(source)
    )
    if left is None:
        target.write_text(text, encoding="utf-8")
    return left


def _chapter(entry: Entry, source: Path, rendered: str | None = None) -> BuiltChapter:
    return BuiltChapter(
        id=entry.unit,
        title=entry.title,
        matter=entry.matter or "main",
        part=entry.part,
        tex=f"{entry.unit}.tex",
        first_page=None,
        last_page=None,
        pdf=None,
        md=None,
        docx=None,
        inputs=inputs_digest(source),
        rendered=rendered,
    )


def _rendered(ctx: Context, unit: str) -> str | None:
    before = next(
        (each for each in (ctx.previous or {}).get("chapters", []) if each["id"] == unit), None
    )
    return before.get("rendered") if before else None


def _still_accepted(ctx: Context, entry: Entry, target: Path) -> None:
    """Asked after conversion, so a draft edited since step 1 never reaches `book.tex`. Its
    fragment is removed: a hand build of the last `book.tex` must not read it either.
    """
    state = units.state(ctx.book, entry.unit)
    if state == "accepted":
        return
    for path in (target, target.with_name(f"{target.stem}.solutions{target.suffix}")):
        path.unlink(missing_ok=True)
    raise Stop(
        f"{entry.unit} changed after step 1 found it accepted, so it was not assembled. "
        "Accept it again, or undo the change, then assemble again.",
        "chapters",
        [f"Chapter changed during assembly: {entry.title} ({entry.unit}): {state}"],
    )


def convert_all(ctx: Context) -> Outcome:
    clash = collisions(ctx)
    if clash:
        raise Stop(f"{len(clash)} id(s) used by two units.", "chapters", clash)
    ctx.folder.mkdir(parents=True, exist_ok=True)
    clear_pdfs(ctx.folder)
    ctx.status.doc["pdf"] = None
    notes = []
    for entry in ctx.plan.units:
        source = units.draft_path(ctx.book, entry.unit)
        target = _convert(ctx, entry, source)
        _still_accepted(ctx, entry, target)
        ctx.fragments[entry.unit] = target
        ctx.chapters[entry.unit] = _chapter(entry, source, _rendered(ctx, entry.unit))
        left = _labelled(entry, target, source)
        if left:
            notes.append(
                f"{entry.unit}: no labels placed, so it is not cut for the Read page ({left})."
            )
        left = _section_labelled(entry, target, source)
        if left:
            notes.append(
                f"{entry.unit}: its sections took no labels, so a link to one does not resolve "
                f"({left})."
            )
    total = len(ctx.plan.units)
    return Outcome("warn" if notes else "ok", f"{total} of {total} chapters converted", notes)
