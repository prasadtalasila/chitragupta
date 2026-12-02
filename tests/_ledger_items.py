import json
from pathlib import Path

from chitragupta.core import config
from chitragupta.core.corpus import ledger


def parsed_file(citekey: str) -> Path:
    config.PARSED_DIR.mkdir(parents=True, exist_ok=True)
    return config.PARSED_DIR / f"{citekey}.txt"


def add_item(citekey, parsed_text=None, pdf_path=None, title="T"):
    parsed_path = None
    if parsed_text is not None:
        path = parsed_file(citekey)
        path.write_text(parsed_text, encoding="utf-8")
        parsed_path = str(path)
    con = ledger.connect()
    try:
        con.execute(
            "INSERT OR REPLACE INTO items"
            " (citekey, title, status, parsed_path, pdf_path, last_synced)"
            " VALUES (?, ?, 'parsed', ?, ?, '2026-01-01')",
            (citekey, title, parsed_path, pdf_path),
        )
        con.commit()
    finally:
        con.close()


def plant_sidecar(citekey, records, *, docling=True) -> Path:
    directory = config.DOCLING_DIR if docling else config.PARSED_DIR
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / f"{citekey}.passages.json"
    path.write_text(json.dumps(records), encoding="utf-8")
    return path
