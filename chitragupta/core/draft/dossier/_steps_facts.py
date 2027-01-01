"""The facts `dossier status --steps` reads."""

import json
import sqlite3
import time
from pathlib import Path

from chitragupta.core.review import _filed_reports
from chitragupta.core import config, events
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier_files import draft_relpath
from chitragupta.core.draft.dossier._citekeys import citekeys_by_section
from chitragupta.core.draft.dossier._scope_read import filled_fields
from chitragupta.core.draft.dossier.known_words import first_said, reader_text, words_in
from chitragupta.core.draft.scope_md import recorded_card, text_of
from chitragupta.core.draft.dossier._status_entries import (
    AgendaEntry,
    AgendaItemEntry,
    AgendaReading,
    ReaderFacts,
    TaskState,
)
from chitragupta.core.draft.dossier._stage import newest_edited
from chitragupta.core.draft.dossier._steps_table import TABLES
from chitragupta.core.draft.snapshots import VersionError
from chitragupta.core.ledger_citable import citability
from chitragupta.core.draft.references_section import own_heading
from chitragupta.core.markup.structure import is_reference_title
from chitragupta.core.report_kinds import filed_for


def agenda_path(draft: Path) -> Path:
    mirrored = config.mirrored_dir(draft, config.DRAFTS_DIR, config.REVIEW_DIR)
    return (mirrored or config.REVIEW_DIR) / f"{Path(draft).stem}.agenda.json"


def local_time(seconds: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(seconds))


def _reading(item: dict) -> AgendaReading | None:
    detail = item.get("detail")
    if not isinstance(detail, dict) or not isinstance(cards := detail.get("cards"), list):
        return None
    words = {key: detail.get(key) for key in ("quote", "why", "fix")}
    term = detail.get("term")
    if not all(isinstance(value, str) for value in (*cards, *words.values(), term or "")):
        return None
    sense = "other" if detail.get("sense") == "other" else None
    return AgendaReading(cards=cards, term=term, sense=sense, **words)


def _items(document: object) -> list[AgendaItemEntry] | None:
    if not isinstance(document, dict) or document.get("aid") != "agenda":
        return None
    items = document.get("items")
    keys = set(AgendaItemEntry.__annotations__) - {"reading"}
    if not isinstance(items, list) or not all(
        isinstance(item, dict) and keys <= set(item) for item in items
    ):
        return None
    return [
        AgendaItemEntry(**{key: item[key] for key in keys}, reading=_reading(item))
        for item in items
    ]


def read_agenda(draft: Path) -> AgendaEntry | None:
    path = agenda_path(draft)
    if not path.is_file():
        return None
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        document = None
    if isinstance(document, dict) and not filed_for(draft, document):
        return None
    items = _items(document)
    if items is None:
        events.note(f"{draft_relpath(path)} is not an agenda payload; the agenda is left out.")
        return None
    filed = path.stat().st_mtime
    return AgendaEntry(
        path=draft_relpath(path),
        filed_at=local_time(filed),
        older_than_draft=draft.is_file() and _filed_reports.older_than_draft(draft, document, path),
        items=items,
    )


def read_gate(draft: Path | None) -> tuple[citation_gate.GateFile | None, str | None]:
    if draft is None:
        return None, None
    try:
        with ledger.reading() as con:
            known, unparsed = citability(con)
    except (ledger.NoLedger, ledger.StaleLedger, ledger.UnreadableLedger, sqlite3.Error) as exc:
        return None, " ".join(str(exc).split())
    checked = citation_gate.check_document(draft, known, unparsed)
    return citation_gate.file_result(draft_relpath(draft), checked), None


def references_state(outline) -> tuple[TaskState, str]:
    found = next((s.title for s in outline if is_reference_title(s.title)), None)
    if found:
        return "done", f"The draft has a {found.strip()} heading."
    return "pending", "No References heading."


# Read against the draft, stamp or none; a References heading added after mapping needs no row.
def sections_state(rows: int, dossier: Path, outline) -> tuple[TaskState, str]:
    if not rows:
        return "pending", "sections.md has no row."
    mapped = set(citekeys_by_section(dossier))
    titles = [section.title for section in outline]
    stale = sorted(mapped - set(titles))
    if stale:
        return "pending", f"sections.md has a row for no heading: {', '.join(stale)}."
    unmapped = [t for t in dict.fromkeys(titles) if t not in mapped and not is_reference_title(t)]
    if unmapped:
        return "pending", f"sections.md has no row for {', '.join(unmapped)}."
    return "done", f"sections.md has {rows} {'row' if rows == 1 else 'rows'}."


def reason_unknown(dossier: Path, genre: str | None) -> str | None:
    if not dossier.is_dir():
        return "No dossier for this draft."
    if genre is None:
        return "scope.md records no genre, so this draft's steps are not known."
    if genre not in TABLES:
        return f"The {genre} genre has no writer skill, so it has no steps to show."
    return None


def keeps_skeleton(draft: Path | None) -> bool:
    try:
        return draft is not None and newest_edited(draft) is not None
    except VersionError:
        # The steps must show on a dossier whose snapshots cannot be read.
        return False


def references_heading(draft: Path | None) -> str | None:
    if draft is None or citation_gate.is_latex(draft):
        return None
    return own_heading(draft.read_text(encoding="utf-8"))


def scope_filled(dossier: Path, draft: Path) -> set[str]:
    return filled_fields(text_of(dossier), draft)


def reader_facts(dossier: Path) -> ReaderFacts:
    text, card = text_of(dossier), recorded_card(dossier)
    return ReaderFacts(
        reader=first_said(reader_text(text)) or None,
        card=card,
        known_words=len(words_in(text, card).words) if card else 0,
    )
