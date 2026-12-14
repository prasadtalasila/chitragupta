"""The agenda and gate facts `dossier status --steps` reads."""

import json
import sqlite3
import time
from pathlib import Path

from chitragupta.core import config, events
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.dossier import draft_relpath
from chitragupta.core.draft.dossier._status_entries import AgendaEntry, AgendaItemEntry
from chitragupta.core.ledger_citable import citable_citekeys, unparsed_citekeys


def agenda_path(draft: Path) -> Path:
    mirrored = config.mirrored_dir(draft, config.DRAFTS_DIR, config.REVIEW_DIR)
    return (mirrored or config.REVIEW_DIR) / f"{Path(draft).stem}.agenda.json"


def local_time(seconds: float) -> str:
    return time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(seconds))


def _items(document: object) -> list[AgendaItemEntry] | None:
    if not isinstance(document, dict) or document.get("aid") != "agenda":
        return None
    items = document.get("items")
    keys = AgendaItemEntry.__annotations__
    if not isinstance(items, list) or not all(
        isinstance(item, dict) and set(keys) <= set(item) for item in items
    ):
        return None
    return [AgendaItemEntry(**{key: item[key] for key in keys}) for item in items]


def read_agenda(draft: Path) -> AgendaEntry | None:
    path = agenda_path(draft)
    if not path.is_file():
        return None
    try:
        document = json.loads(path.read_text(encoding="utf-8"))
    except ValueError:
        document = None
    items = _items(document)
    if items is None:
        events.note(f"{draft_relpath(path)} is not an agenda payload; the agenda is left out.")
        return None
    filed = path.stat().st_mtime
    return AgendaEntry(
        path=draft_relpath(path),
        filed_at=local_time(filed),
        older_than_draft=draft.is_file() and draft.stat().st_mtime > filed,
        items=items,
    )


def read_gate(draft: Path | None) -> tuple[citation_gate.GateFile | None, str | None]:
    if draft is None:
        return None, None
    try:
        with ledger.reading() as con:
            known, unparsed = citable_citekeys(con), unparsed_citekeys(con)
    except (ledger.NoLedger, ledger.StaleLedger, ledger.UnreadableLedger, sqlite3.Error) as exc:
        return None, " ".join(str(exc).split())
    checked = citation_gate.check_document(draft, known, unparsed)
    return citation_gate.file_result(draft_relpath(draft), checked), None
