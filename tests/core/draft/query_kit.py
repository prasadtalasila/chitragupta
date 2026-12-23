import json

from chitragupta.core.corpus import ledger
from tests._ledger_items import add_item, plant_sidecar

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"
ANOMALY = "sample_ml_anomaly_2023"
INTEROP = "sample_std_interop_2021"

FILLER = " ".join(f"substrate{i}" for i in range(30))


def para(text, page=1, label="text"):
    return {"text": f"{text} {FILLER}" if label == "text" else text, "label": label, "page": page}


def collect(**paths):
    """`collect(twins=[OVERVIEW])`: files papers in a collection; `__` nests a path."""
    with ledger.connection() as con:
        for path, keys in paths.items():
            slug = path.replace("__", ".")
            for key in keys:
                con.execute(
                    "UPDATE items SET collections = ? WHERE citekey = ?", (json.dumps([slug]), key)
                )
        con.executemany(
            "INSERT OR REPLACE INTO collection_names (slug_path, name) VALUES (?, ?)",
            [("twins", "Digital Twins"), ("twins.operations", "Operations")],
        )
        con.commit()


def paper(key, records=None, *, text=None, docling=None, title="A Study", year="2024"):
    said = text if text is not None else "\n".join(each["text"] for each in records or [])
    add_item(key, parsed_text=said, title=title)
    with ledger.connection() as con:
        con.execute("UPDATE items SET year = ? WHERE citekey = ?", (year, key))
        con.commit()
    if records is not None:
        plant_sidecar(key, records, docling=False)
    if docling is not None:
        plant_sidecar(key, docling, docling=True)


def ref(passage):
    return {name: passage[name] for name in ("citekey", "kind", "index", "digest")}


def refs_of(payload):
    return [ref(passage) for found in payload["papers"] for passage in found["passages"]]
