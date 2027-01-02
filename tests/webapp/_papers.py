import json
import shutil
from pathlib import Path

from chitragupta.core import config, ledger_tables, programs
from chitragupta.core.corpus import ledger
from chitragupta.core.corpus import passages
from tests._ledger_items import add_item, plant_sidecar

SAMPLE = Path(__file__).resolve().parents[2] / "docs" / "examples" / "sample-project"
SAMPLE_FILES = SAMPLE / "papers" / "files"

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"
ANOMALY = "sample_ml_anomaly_2023"
INTEROP = "sample_std_interop_2021"
KEYS = (OVERVIEW, SYNC, FACTORY, ANOMALY, INTEROP)

TITLES = {
    OVERVIEW: "Digital Twins: Definitions, Distinctions, and a Short Taxonomy",
    SYNC: "State Synchronisation Strategies for Operational Digital Twins",
    FACTORY: "A Digital Twin on the Factory Floor: an Eighteen-Month Case Study",
    ANOMALY: "Lightweight Anomaly Detection over Digital-Twin State Streams",
    INTEROP: "Interoperability Standards for Industrial Asset Models: a Field Guide",
}
AUTHORS = {
    OVERVIEW: "Author, A. and Builder, B.",
    SYNC: "Chen, C. and Devi, D.",
    FACTORY: "Eriksen, E.",
    ANOMALY: "Farah, F. and Gupta, G.",
    INTEROP: "Havel, H. and Ismail, I.",
}
YEARS = {OVERVIEW: "2024", SYNC: "2023", FACTORY: "2022", ANOMALY: "2023", INTEROP: "2021"}

LONG = (
    "A digital twin is more than a simulation of an asset: it is a model kept in step with the"
    " asset it describes, fed by the measurements the asset reports and able to answer questions"
    " about its state that no single sensor can answer alone. Where a digital model is updated by"
    " hand and a digital shadow follows the asset in one direction only, a digital twin closes"
    " the loop, so that what the model concludes can change how the asset is run."
)

LONG_PASSAGES = 20_300

COLLECTIONS = {OVERVIEW: "twins", SYNC: "twins.operations", FACTORY: "twins.operations"}
COLLECTION_NAMES = {"twins": "Digital Twins", "twins.operations": "Operations"}

SOURCES = {OVERVIEW: "docling", SYNC: "docling", FACTORY: "pages", ANOMALY: "pages", INTEROP: None}


class _Pdftotext:
    stdout = "Left column text.    Right column text.\fSecond page of the PDF."

    def check_returncode(self):
        pass


def _pdftotext(*_args, **_kwargs):
    return _Pdftotext()


def seed(monkeypatch, keys=KEYS):
    monkeypatch.setattr(programs, "resolve_program", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(passages.tex_engine, "run", _pdftotext)
    write(keys)


def write(keys=KEYS):
    for key in keys:
        _SEEDERS[key]()
    _describe(keys)


def _describe(keys):
    con = ledger.connect()
    try:
        for key in keys:
            fields = json.dumps({"author": AUTHORS[key]})
            con.execute(
                "UPDATE items SET bib_fields = ?, year = ? WHERE citekey = ?",
                (fields, YEARS[key], key),
            )
        con.commit()
    finally:
        con.close()


def write_collections():
    con = ledger.connect()
    try:
        for key, path in COLLECTIONS.items():
            con.execute(
                "UPDATE items SET collections = ? WHERE citekey = ?", (json.dumps([path]), key)
            )
        ledger_tables.replace_collection_names(con, COLLECTION_NAMES)
        con.commit()
    finally:
        con.close()


def name_collection(slug, name):
    con = ledger.connect()
    try:
        ledger_tables.replace_collection_names(con, {**COLLECTION_NAMES, slug: name})
        con.commit()
    finally:
        con.close()


def write_long(key):
    filler = LONG[:147]
    records = [
        {"text": f"{index + 1:05d} {filler}", "label": "text", "page": index // 40 + 1}
        for index in range(LONG_PASSAGES)
    ]
    add_item(key, parsed_text="page one\fpage two", title=TITLES[key])
    plant_sidecar(key, records)


def write_paragraphs(key):
    records = [
        {"text": "Definitions", "label": "section_header", "page": 1},
        {"text": LONG, "label": "text", "page": 2},
    ]
    plant_sidecar(key, records, docling=False)


def _overview():
    add_item(OVERVIEW, parsed_text="page one\fpage two", title=TITLES[OVERVIEW])
    plant_sidecar(
        OVERVIEW,
        [
            {"text": "Definitions", "label": "section_header", "page": 1},
            {"text": "A digital twin mirrors a physical asset.", "label": "text", "page": 1},
            {"text": "| kind | scope |\n| - | - |\n| model | asset |", "label": "table", "page": 2},
            {"text": LONG, "label": "text", "page": 2},
        ],
    )


def _sync():
    add_item(SYNC, parsed_text="page one\fpage two", title=TITLES[SYNC])
    plant_sidecar(SYNC, [{"text": "State is pushed on every change.", "page": 3}], docling=False)


def _factory():
    add_item(
        FACTORY, parsed_text="First page.\n\fSecond page.\n\fThird page.\n", title=TITLES[FACTORY]
    )


def _anomaly():
    pdf = config.BIB_FILE_PATH.parent / "files" / f"{ANOMALY}.pdf"
    pdf.parent.mkdir(parents=True, exist_ok=True)
    shutil.copyfile(SAMPLE_FILES / pdf.name, pdf)
    add_item(ANOMALY, pdf_path=str(pdf), title=TITLES[ANOMALY])


def _interop():
    add_item(INTEROP, parsed_text="page one\fpage two", title=TITLES[INTEROP])
    con = ledger.connect()
    try:
        ledger.mark_parse_failed(con, INTEROP, "cannot read")
    finally:
        con.close()


_SEEDERS = {
    OVERVIEW: _overview,
    SYNC: _sync,
    FACTORY: _factory,
    ANOMALY: _anomaly,
    INTEROP: _interop,
}
