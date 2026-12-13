"""`dossier list`: every dossier, with the draft it belongs to."""

from datetime import datetime, timezone
from pathlib import Path
from typing import TypedDict

from chitragupta.core import config, results
from chitragupta.core.draft.dossier import (
    all_dossiers,
    draft_relpath,
    find_draft,
    recorded_genre,
    recorded_style,
)
from chitragupta.core.draft.draft_title import draft_title
from chitragupta.core.envelope import Envelope
from chitragupta.core.invocation import Invocation


class DossierEntry(TypedDict):
    name: str
    draft_missing: bool
    draft: str | None
    genre: str | None
    # The draft's mtime, ISO 8601 UTC.
    modified: str | None
    folders: list[str]
    title: str | None
    # `scope.md`'s `- style:` text, None when no style was learnt.
    style: str | None


class DossierListPayload(Envelope, results.Noted):
    """`dossiers_dir` as the empty message prints it; `relpath` as the count does."""

    dossiers_dir: str
    relpath: str
    dossiers: list[DossierEntry]


def _entry(dossier: Path, root: Path) -> DossierEntry:
    draft = find_draft(dossier)
    name = dossier.resolve().relative_to(root).as_posix()
    return DossierEntry(
        name=name,
        draft_missing=draft is None,
        draft=None if draft is None else draft_relpath(draft),
        genre=recorded_genre(dossier),
        modified=None if draft is None else _modified(draft),
        folders=name.split("/")[:-1],
        title=None if draft is None else draft_title(draft),
        style=recorded_style(dossier),
    )


def _modified(draft: Path) -> str:
    when = datetime.fromtimestamp(draft.stat().st_mtime, timezone.utc)
    return when.strftime("%Y-%m-%dT%H:%M:%SZ")


@results.command(Invocation("draft dossier list"))
def build_dossier_list() -> DossierListPayload:
    root = config.DOSSIERS_DIR.resolve()
    entries = [_entry(dossier, root) for dossier in all_dossiers()]
    return DossierListPayload(
        dossiers_dir=str(config.DOSSIERS_DIR),
        relpath=draft_relpath(config.DOSSIERS_DIR),
        dossiers=entries,
    )
