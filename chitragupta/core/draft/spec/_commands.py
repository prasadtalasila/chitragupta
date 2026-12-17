"""`spec init`, `show`, `sign` and `status`: each builds its payload here;
`cli/draft/spec.py` prints it."""

from collections import Counter
from collections.abc import Mapping
from pathlib import Path
from typing import Annotated, Any, Literal, TypedDict

from chitragupta.core import events, results
from chitragupta.core.draft.spec import (
    _KINDS,
    GENERATED,
    chapter_digests,
    digest,
    recorded_chapter_digests,
    recorded_digest,
    signoff_path,
    spec_path,
)
from chitragupta.core.draft.spec import _scaffold
from chitragupta.core.draft.spec._edit import changes_since_signed, keep_signed_text, signed_text
from chitragupta.core.draft.spec._read import read_parsed, read_spec
from chitragupta.core.draft.spec._status_types import (
    MovedChapters,
    SpecBooksPayload,
    SpecPipelinePayload,
    SpecStatusPayload,
)
from chitragupta.core.draft.spec._template import TEMPLATE
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused

# Each leaves before the next write, so a write that fails still has the
# lines before it printed.
WRITTEN = "spec_written"
SIGNED = "spec_signed"


class SpecInitPayload(Envelope, results.Noted):
    path: str
    book: str
    scaffolded: list[Annotated[str, results.PRE_RENDERED]]


class ShownUnit(TypedDict):
    id: str
    title: str
    kind: str
    ancestor_titles: list[str]
    brief: str


class TreeEntry(TypedDict):
    id: str
    title: str
    depth: int


class SpecShowPayload(Envelope, results.Noted):
    view: Literal["tree", "unit"]
    title: str
    author: str | None
    solutions: str
    units: list[TreeEntry]
    unit: ShownUnit | None
    signed_off: bool | None
    text: str | None
    digest: str | None
    signed: str | None
    diff: list[str] | None
    problems: list[str]


class SpecSignPayload(Envelope, results.Noted):
    breakdown: dict[str, int]
    digest: str
    path: str
    stamped: Annotated[str, results.PRE_RENDERED] | None


INIT = Invocation(
    "draft spec init",
    Positional("book", kind="path"),
    Option("title", "--title"),
    Option("author", "--author"),
)


@results.command(INIT)
def build_spec_init(
    book: str, *, title: str | None = None, author: str | None = None
) -> SpecInitPayload:
    path = spec_path(book)
    if path.exists():
        raise Conflict(
            f"{path} already exists. Edit it rather than starting again "
            "-- an outline someone signed off is the record of that decision."
        )
    path.parent.mkdir(parents=True, exist_ok=True)
    named = f"- author: {author}\n" if author else ""
    text = TEMPLATE.replace("{title}", title or Path(book).name).replace("{author}", named)
    path.write_text(text, encoding="utf-8")
    events.emit({"kind": WRITTEN, "path": str(path), "book": book})
    scaffolded = _scaffold.scaffold(book, path.parent)
    return SpecInitPayload(path=str(path), book=book, scaffolded=scaffolded)


SHOW = Invocation(
    "draft spec show",
    Positional("book", kind="path"),
    Option("unit", "--unit"),
    Flag("text", "--text"),
)


@results.command(SHOW)
def build_spec_show(book: str, *, unit: str | None = None, text: bool = False) -> SpecShowPayload:
    if text and unit:
        raise UsageRefused("--text shows the whole outline, not one unit.")
    source, parsed = (read_spec if text else read_parsed)(Path(book))
    payload = SpecShowPayload(
        view="unit" if unit else "tree",
        title=parsed["title"] or "",
        author=parsed["author"],
        solutions=parsed["solutions"],
        units=[],
        unit=None,
        signed_off=None,
        text=None,
        digest=None,
        signed=None,
        diff=None,
        problems=parsed["problems"],
    )
    if text:
        signed = signed_text(book)
        payload.update(
            text=source,
            digest=digest(source),
            signed=signed,
            diff=changes_since_signed(signed, source),
        )
    if not unit:
        payload["units"] = [
            TreeEntry(id=entry["id"], title=entry["title"], depth=len(entry["ancestors"]) + 1)
            for entry in parsed["units"]
        ]
        return payload
    found = next((entry for entry in parsed["units"] if entry["id"] == unit), None)
    if found is None:
        raise NotFound(
            f"no unit `{unit}` in {spec_path(book)}. It holds: "
            + ", ".join(entry["id"] for entry in parsed["units"])
        )
    payload["unit"] = ShownUnit(
        id=found["id"],
        title=found["title"],
        kind=found["kind"],
        ancestor_titles=found["ancestor_titles"],
        brief=found["brief"],
    )
    payload["signed_off"] = recorded_digest(book) == digest(source)
    return payload


def _signoff_text(text: str, parsed: dict, by: str) -> str:
    """What `sign` writes.

    No timestamp: an unchanged outline signs byte-identically, so "did
    this change?" is a diff. *What* was approved matters, not when.
    """
    lines = [
        "# Sign-off",
        "",
        "<!-- Written by `python -m chitragupta.draft spec sign`. The digest covers",
        "     spec.md alone, so this file can record it without invalidating it. -->",
        "",
        f"- spec digest: `{digest(text)}`",
        f"- units: {len(parsed['units'])}",
    ]
    if by:
        lines.append(f"- signed by: {by}")
    # One line per chapter, so one chapter's edit does not freeze
    # acceptance everywhere (#465).
    lines.append("")
    lines += [
        f"- chapter `{chapter}`: `{value}`"
        for chapter, value in sorted(chapter_digests(text).items())
    ]
    return "\n".join(lines) + "\n"


def breakdown(parsed: dict) -> dict[str, int]:
    """The outline by kind, in `_KINDS` order; a generated page is counted
    as one, and named only when there is one."""
    counts = Counter(
        "generated page" if unit["id"] in GENERATED else unit["kind"] for unit in parsed["units"]
    )
    kinds = [*_KINDS.values(), "generated page"] if counts["generated page"] else _KINDS.values()
    return {kind: counts[kind] for kind in kinds}


SIGN = Invocation(
    "draft spec sign", Positional("book", kind="path"), Option("by", "--by", default="")
)


@results.command(SIGN)
def build_spec_sign(book: str, *, by: str = "") -> SpecSignPayload:
    text, parsed = read_parsed(book)
    path = signoff_path(book)
    path.write_text(_signoff_text(text, parsed, by), encoding="utf-8")
    keep_signed_text(Path(book), text)
    signed = {"breakdown": breakdown(parsed), "digest": digest(text), "path": str(path)}
    events.emit({"kind": SIGNED, **signed})
    return SpecSignPayload(**signed, stamped=_scaffold.stamp_year(path.parent))


def _moved_chapters(book: str, text: str) -> MovedChapters | None:
    """The chapters that actually moved; None for an older signoff.md,
    where a per-chapter answer from a whole-book digest would be a guess
    about what a person approved."""
    recorded = recorded_chapter_digests(book)
    if not recorded:
        return None
    current = chapter_digests(text)
    return MovedChapters(
        moved=sorted(
            chapter for chapter, value in current.items() if recorded.get(chapter) != value
        ),
        gone=sorted(set(recorded) - set(current)),
    )


STATUS = Invocation(
    "draft spec status",
    Positional("book", kind="path"),
    Flag("pipeline", "--pipeline"),
    Flag("all_books", "--all"),
)


@results.command(STATUS)
def build_spec_status(
    book: str | None = None, *, pipeline: bool = False, all_books: bool = False
) -> SpecStatusPayload | SpecPipelinePayload | SpecBooksPayload:
    # Deferred: `_pipeline` reads each book through this builder.
    from chitragupta.core.draft.spec import _pipeline

    if all_books and pipeline:
        raise UsageRefused("--pipeline reads one book, not --all.")
    if all_books and book:
        raise UsageRefused("Give a book path or --all, not both.")
    if all_books:
        return _pipeline.books()
    if not book:
        raise UsageRefused("Give a book path, or --all for every book.")
    if pipeline:
        return _pipeline.pipeline(book)
    text, parsed = read_parsed(book)
    recorded, current = recorded_digest(book), digest(text)
    changed = recorded is not None and recorded != current
    return SpecStatusPayload(
        view="status",
        spec=str(spec_path(book)),
        title=parsed["title"],
        breakdown=breakdown(parsed),
        recorded=recorded,
        digest=current,
        chapters=_moved_chapters(book, text) if changed else None,
        state="unsigned" if recorded is None else "changed" if changed else "signed",
    )


def spec_status_verdict(payload: Mapping[str, Any]) -> int:
    if "recorded" not in payload:
        return 0
    return 0 if payload["recorded"] == payload["digest"] else 1
