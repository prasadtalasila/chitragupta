from chitragupta.core import programs
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import passages
from tests.conftest import add_item, plant_sidecar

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
SOURCES = {OVERVIEW: "docling", SYNC: "docling", FACTORY: "pages", ANOMALY: "pages", INTEROP: None}


class _Pdftotext:
    stdout = "Left column text.    Right column text.\fSecond page of the PDF."


def _pdftotext(*_args, **_kwargs):
    return _Pdftotext()


def seed(root, monkeypatch, keys=KEYS):
    monkeypatch.setattr(programs, "resolve_program", lambda name: f"/usr/bin/{name}")
    monkeypatch.setattr(passages.subprocess, "run", _pdftotext)
    for key in keys:
        _SEEDERS[key](root)


def _overview(_root):
    add_item(OVERVIEW, parsed_text="page one\fpage two", title=TITLES[OVERVIEW])
    plant_sidecar(
        OVERVIEW,
        [
            {"text": "Definitions", "label": "section_header", "page": 1},
            {"text": "A digital twin mirrors a physical asset.", "label": "text", "page": 1},
            {"text": "| kind | scope |\n| - | - |\n| model | asset |", "label": "table", "page": 2},
        ],
    )


def _sync(_root):
    add_item(SYNC, parsed_text="page one\fpage two", title=TITLES[SYNC])
    plant_sidecar(SYNC, [{"text": "State is pushed on every change.", "page": 3}], docling=False)


def _factory(_root):
    add_item(
        FACTORY, parsed_text="First page.\n\fSecond page.\n\fThird page.\n", title=TITLES[FACTORY]
    )


def _anomaly(root):
    pdf = root / "files" / f"{ANOMALY}.pdf"
    pdf.parent.mkdir(parents=True, exist_ok=True)
    pdf.write_bytes(b"%PDF-1.4")
    add_item(ANOMALY, pdf_path=str(pdf), title=TITLES[ANOMALY])


def _interop(_root):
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
