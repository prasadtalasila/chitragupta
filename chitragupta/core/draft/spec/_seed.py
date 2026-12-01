"""Hand a chapter's declared structure to whoever will draft it.

`spec seed` appends each section-described chapter's section names to
its dossier's `outline.md` as bare `##` headings, and stops: writing
`brief:`/`claim:` lines would be the book track writing content (#472).
The write is delegated to `dossier.init`, which owns the tree and must
never destroy what it protects. Existing headings are never rewritten,
so re-running is a no-op. An unsigned outline is refused: unsettled
names must not look decided.
"""

from pathlib import Path
from typing import TypedDict

from chitragupta.core import results
from chitragupta.core.draft.dossier import OUTLINE_MD, dossier_dir
from chitragupta.core.draft.dossier._create import init as _init_dossier
from chitragupta.core.draft.dossier._outline import parse as _parse_outline
from chitragupta.core.draft.spec import digest, recorded_digest
from chitragupta.core.draft.spec._align import chapter_draft, chapters, normalise, section_described
from chitragupta.core.draft.spec._read import read_parsed
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Flag, Invocation, Option, Positional
from chitragupta.core.refusals import Conflict


def _existing_headings(path: Path) -> set[str]:
    """What `outline.md` already names, normalised for comparison.

    Reuses the outline parser, including its fence handling.
    """
    if not path.is_file():
        return set()
    # An unfilled heading is still a key (and reported as a problem by
    # the parser, which is right for a seeded outline).
    return set(map(normalise, _parse_outline(path.read_text(encoding="utf-8")).sections))


def _missing(declared: list[dict], path: Path) -> list[str]:
    have = _existing_headings(path)
    return [entry["title"] for entry in declared if normalise(entry["title"]) not in have]


def _append(path: Path, titles: list[str]) -> None:
    text = path.read_text(encoding="utf-8") if path.is_file() else ""
    if text and not text.endswith("\n"):
        text += "\n"
    # A blank line first, or a heading glues onto a trailing comment.
    body = "".join(f"\n## {title}\n" for title in titles)
    path.write_text(text + body, encoding="utf-8")


class SeededChapter(TypedDict):
    id: str
    title: str
    added: list[str]
    created: bool


def seed_chapter(
    chapter: dict, declared: list[dict], draft: Path, genre: str, write: bool
) -> SeededChapter:
    path = dossier_dir(draft) / OUTLINE_MD
    missing = _missing(declared, path)
    report = SeededChapter(
        id=chapter["id"], title=chapter["title"], added=missing, created=not path.is_file()
    )
    if write and missing:
        _init_dossier(draft, genre, outline=True)
        _append(path, missing)
    return report


def seed(book: Path, parsed: dict, genre: str, write: bool = True) -> list[SeededChapter]:
    """Seed every chapter the outline describes at section level.

    Chapter-granularity chapters are skipped, as `spec align` skips them.
    """
    described = [
        (chapter, declared)
        for chapter, declared in chapters(parsed)
        if section_described(chapter, declared)
    ]
    # Confine every path *before* writing, so a refusal cannot leave
    # earlier chapters seeded with no report.
    drafts = [chapter_draft(book, chapter["id"]) for chapter, _ in described]
    return [
        seed_chapter(chapter, declared, draft, genre, write)
        for (chapter, declared), draft in zip(described, drafts)
    ]


class SpecSeedPayload(Envelope, results.Noted):
    dry_run: bool
    chapters: list[SeededChapter]


SEED = Invocation(
    "draft spec seed",
    Positional("book", kind="path"),
    Option("genre", "--genre"),
    Flag("dry_run", "--dry-run"),
)


@results.command(SEED)
def build_spec_seed(book: str, *, genre: str, dry_run: bool = False) -> SpecSeedPayload:
    text, parsed = read_parsed(book)
    if recorded_digest(book) != digest(text):
        raise Conflict(
            f"{book}'s outline is not signed off, so there is nothing to "
            f"seed from. `python -m chitragupta.draft spec sign {book}`."
        )
    return SpecSeedPayload(dry_run=dry_run, chapters=seed(book, parsed, genre, write=not dry_run))
