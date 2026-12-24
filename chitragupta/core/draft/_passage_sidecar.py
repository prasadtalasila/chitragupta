"""The corpus layer's passage sidecar on disk."""

import json
from pathlib import Path

from chitragupta.core import config
from chitragupta.core._atomic_write import write_atomically
from chitragupta.core.citekey_safety import citekey_path


def sidecar_path(citekey: str) -> Path:
    """Not the enrichment layer's sidecar under `config.DOCLING_DIR`, whose OCR and figure settings
    differ.
    """
    return citekey_path(config.PARSED_DIR, citekey, ".passages.json")


def write_sidecar(citekey: str, records: list[dict]) -> Path:
    """Whole or not at all: a torn file reads as "no passages". The temp name never ends in
    `.passages.json`. An `OSError` reaches `pdf_text.extract_text` as a transient failure.
    """
    path = sidecar_path(citekey)
    path.parent.mkdir(parents=True, exist_ok=True)
    write_atomically(path, json.dumps(records, indent=2))
    return path


def clear_sidecar(citekey: str) -> None:
    """Before every re-parse, not after a failed one: otherwise a changed backend or a failed parse
    leaves old sentences attributed to today's document.
    """
    sidecar_path(citekey).unlink(missing_ok=True)


def clear_enrichment_sidecar(citekey: str) -> None:
    """Only when the PDF's bytes changed: under `--reparse` of an unchanged PDF the enrichment
    sidecar is still that PDF's, and the corpus layer cannot rebuild it.
    """
    citekey_path(config.DOCLING_DIR, citekey, ".passages.json").unlink(missing_ok=True)


class SidecarUnreadable(Exception):
    """It is there, but is not the JSON list a writer produces."""


def read_records(path: Path) -> list | None:
    """None when there is no file. `UnicodeDecodeError` covers truncation mid-character. An empty
    list is readable: it means "parsed, no prose".
    """
    try:
        records = json.loads(path.read_text(encoding="utf-8"))
    except FileNotFoundError:
        return None
    except (OSError, json.JSONDecodeError, UnicodeDecodeError) as exc:
        raise SidecarUnreadable(f"{path}: {exc}") from exc
    if not isinstance(records, list):
        raise SidecarUnreadable(f"{path}: not a list of records")
    return records


def sidecar_state(path: Path) -> str:
    """`"absent"`, `"unreadable"` or `"ok"`: only a torn file needs a re-parse, never an empty
    one.
    """
    try:
        records = read_records(path)
    except SidecarUnreadable:
        return "unreadable"
    return "absent" if records is None else "ok"
