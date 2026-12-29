from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from tests._ledger_items import parsed_file
from tests.conftest import add_citable, make_reference, synced
from tests.substitutes import parse_pool


@pytest.fixture
def citations_unsynced(isolated_config, monkeypatch, tmp_path):
    from tests import citations_project

    papers = tmp_path / "papers"
    papers.mkdir()
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    monkeypatch.setattr(config, "BIB_FILE_PATH", papers / "bibliography.bib")
    monkeypatch.setattr(config, "CITATION_NETWORK_PATH", papers / "citation-network.gexf")
    config.BIB_FILE_PATH.write_bytes(citations_project.BIB)
    citations_project.plant_network()
    return isolated_config


@pytest.fixture
def citations_corpus(citations_unsynced):
    from tests import citations_project

    citations_project.plant_ledger()
    return citations_unsynced


@pytest.fixture
def acronym_corpus(ledger_con, monkeypatch):
    from chitragupta.core import acronyms

    monkeypatch.setattr(
        acronyms, "load_vocabulary", lambda: {"DT": "digital twin", "DM": "digital model"}
    )
    monkeypatch.setattr(config, "ACRONYM_EXPANSION", True)
    parsed = parsed_file("a2024")
    parsed.write_text(
        "opening matter " * 60 + "the digital twin of the greenhouse was calibrated",
        encoding="utf-8",
    )
    add_citable(ledger_con, "a2024", title="Greenhouse")
    ledger.mark_parsed(ledger_con, "a2024", parsed)
    return ledger_con


@pytest.fixture
def typo_corpus(ledger_con):
    for citekey, text in (
        ("a2024", "opening matter " * 60 + "the structural model of the bridge"),
        ("b2024", "a structural health monitoring study"),
        ("c2024", "an unrelated paper about greenhouses"),
    ):
        parsed = parsed_file(citekey)
        parsed.write_text(text, encoding="utf-8")
        add_citable(ledger_con, citekey, title=citekey)
        ledger.mark_parsed(ledger_con, citekey, parsed)
    return ledger_con


@pytest.fixture
def spelling_on(monkeypatch):
    monkeypatch.setattr(config, "SPELLING_CORRECTION", True)


@pytest.fixture
def vocabulary_corpus(ledger_con, monkeypatch):
    monkeypatch.setattr(config, "ACRONYM_EXPANSION", True)
    parsed = parsed_file("a2024")
    parsed.write_text(
        "opening matter " * 60 + "the fidelity of the greenhouse twin", encoding="utf-8"
    )
    ledger.upsert_reference(ledger_con, make_reference(citekey="a2024", title="Greenhouse"))
    ledger.mark_parsed(ledger_con, "a2024", parsed)
    return ledger_con


@pytest.fixture
def malformed_acronyms(vocabulary_corpus, monkeypatch, tmp_path):
    broken = tmp_path / "acronyms.toml"
    broken.write_text('DT = "digital twin\n', encoding="utf-8")
    monkeypatch.setattr(config, "ACRONYMS_PATH", broken)
    return broken


@pytest.fixture
def collection_corpus(isolated_config, ledger_con):
    from chitragupta.core.corpus.retrieval import cache as retrieval_cache

    for citekey, collections in (
        ("in_sub_2024", ("digital-twins.modelling",)),
        ("in_other_2024", ("reading-list",)),
        ("uncollected_2024", ()),
    ):
        ref = make_reference(citekey=citekey, collections=collections)
        ledger.upsert_reference(ledger_con, ref)
        parsed = isolated_config.PARSED_DIR / f"{citekey}.txt"
        parsed.parent.mkdir(parents=True, exist_ok=True)
        parsed.write_text("digital twin modelling and simulation " * 20, encoding="utf-8")
        ledger_con.execute(
            "UPDATE items SET parsed_path = ?, status = 'parsed' WHERE citekey = ?",
            (str(parsed), citekey),
        )
    ledger_con.commit()
    retrieval_cache._load_cache.cache_clear() if hasattr(
        retrieval_cache._load_cache, "cache_clear"
    ) else None
    return isolated_config


@pytest.fixture
def hot_ledger(isolated_config):
    from tests.ledger_faults import leave_hot_journal

    ledger.connect().close()
    return leave_hot_journal(isolated_config.LEDGER_PATH)


def renames_bib(entries):
    return "".join(
        f"@article{{{key},\n  title = {{T}},\n  author = {{Doe, J}},\n  year = {{2023}},\n"
        f"  file = {{{pdf}:{pdf}:application/pdf}},\n}}\n"
        for key, pdf in entries
    )


@pytest.fixture
def renamed_corpus(isolated_config, monkeypatch):
    from chitragupta.core.corpus import pdf_text

    monkeypatch.setattr(pdf_text, "is_available", lambda: True)

    def fake_extract_text(pdf_path, citekey):
        out = config.PARSED_DIR / f"{citekey}.txt"
        config.PARSED_DIR.mkdir(parents=True, exist_ok=True)
        out.write_text(f"text of {citekey}", encoding="utf-8")
        return out

    monkeypatch.setattr(pdf_text, "extract_text", fake_extract_text)
    bib_dir = isolated_config.BIB_FILE_PATH.parent
    bib_dir.mkdir(parents=True, exist_ok=True)
    (bib_dir / "a.pdf").write_bytes(b"%PDF-1.4 the same paper")
    (bib_dir / "b.pdf").write_bytes(b"%PDF-1.4 the same paper")
    isolated_config.BIB_FILE_PATH.write_text(
        renames_bib([("lehner_pattern_2023-1", "a.pdf")]), encoding="utf-8"
    )
    assert synced() == 0
    isolated_config.BIB_FILE_PATH.write_text(
        renames_bib([("lehner_pattern_2023", "b.pdf")]), encoding="utf-8"
    )
    return isolated_config


def fake_extract_text_factory(fail_citekeys=()):
    from chitragupta.core.corpus import pdf_text

    def fake_extract_text(pdf_path, citekey):
        if citekey in fail_citekeys:
            raise pdf_text.ExtractionError(f"{citekey}: bad PDF")
        out_path = config.PARSED_DIR / f"{citekey}.txt"
        config.PARSED_DIR.mkdir(parents=True, exist_ok=True)
        out_path.write_text(f"extracted text for {citekey}", encoding="utf-8")
        return out_path

    return fake_extract_text


def sync_payload(**overrides) -> dict:
    payload = {
        "bib_file": "/project/bibliography.bib",
        "found": 0,
        "parsed": 0,
        "failed": 0,
        "skipped": 0,
        "no_pdf": 0,
        "backend_unavailable": 0,
        "total_pages": 0,
        "parse_elapsed": 0.0,
        "workers": 1,
        "parser": "pdftotext",
        "document_timeout": 300,
        "low_quality": [],
        "timed_out": [],
        "no_pdf_reasons": {},
        "bib_problems": {},
        "failures": {"deterministic": 0, "transient": 0},
        "stale_count": 0,
        "stale_label": "stale (not removed)",
        "remove_stale": False,
        "suspicious": False,
        "ledger": "/project/content/ledger.sqlite",
        "parsed_dir": "/project/content/parsed",
    }
    return {**payload, **overrides}


def stub_enrich_corpus(monkeypatch, docs):
    from chitragupta.core.corpus.enrich import corpus

    monkeypatch.setattr(corpus, "build_corpus", lambda: docs)


def stub_enrich_stage(monkeypatch, name, stage):
    from chitragupta.core.corpus.enrich import stages

    monkeypatch.setitem(stages.STAGE_FUNCS, name, stage)


@pytest.fixture
def enrich_corpus_of_three(isolated_config, monkeypatch):
    from chitragupta.core.corpus.enrich.corpus import CorpusDoc

    docs = [
        CorpusDoc(citekey="a2024", title="A", pdf_path="/tmp/a.pdf"),
        CorpusDoc(citekey="b2025", title="B", pdf_path="/tmp/b.pdf"),
        CorpusDoc(citekey="c2026", title="C", pdf_path="/tmp/c.pdf"),
    ]
    stub_enrich_corpus(monkeypatch, docs)
    return docs


@pytest.fixture
def recorded_enrich_stages(monkeypatch):
    from chitragupta.core.corpus.enrich.run import STAGE_ORDER

    calls = {}

    def recorder(name):
        def stage(docs, args):
            calls[name] = [doc.citekey for doc in docs]
            return {"status": "ok", "detail": name}

        return stage

    for name in STAGE_ORDER:
        stub_enrich_stage(monkeypatch, name, recorder(name))
    return calls


@pytest.fixture
def cited_draft(tmp_path):
    path = tmp_path / "chapter.md"
    path.write_text("A claim [@a2024] and another [@c2026], and @a2024 again.\n", encoding="utf-8")
    return path


def make_docs(tmp_path, texts: dict):
    from chitragupta.core.corpus.enrich.corpus import CorpusDoc

    docs = []
    for citekey, text in texts.items():
        path = tmp_path / f"{citekey}.txt"
        path.write_text(text, encoding="utf-8")
        docs.append(CorpusDoc(citekey=citekey, title=citekey, pdf_path=None, text_path=str(path)))
    return docs


class FakePdfiumImage:
    def __init__(self, size, log):
        self.size = size
        self._log = log

    def save(self, path):
        Path(path).write_bytes(b"\x89PNG fake")

    def close(self):
        self._log.append("image.close")


class FakePdfiumBitmap:
    def __init__(self, size, log):
        self._size = size
        self._log = log

    def to_pil(self):
        return FakePdfiumImage(self._size, self._log)

    def close(self):
        self._log.append("bitmap.close")


class FakePdfiumPage:
    def __init__(self, index, log, size=(100.0, 100.0)):
        self._index = index
        self._log = log
        self._size = size

    def get_size(self):
        return self._size

    def render(self, scale=1.0, crop=(0, 0, 0, 0)):
        self._log.append(f"render page={self._index} scale={scale} crop={crop}")
        return FakePdfiumBitmap(
            (
                round((self._size[0] - crop[0] - crop[2]) * scale),
                round((self._size[1] - crop[1] - crop[3]) * scale),
            ),
            self._log,
        )

    def close(self):
        self._log.append(f"page.close page={self._index}")


class FakePdfiumDocument:
    def __init__(self, path, log, pages=8):
        self.path = path
        self._log = log
        self._pages = pages

    def __len__(self):
        return self._pages

    def __getitem__(self, index):
        self._log.append(f"page.open page={index}")
        return FakePdfiumPage(index, self._log)

    def close(self):
        self._log.append("pdf.close")


@pytest.fixture
def fake_pdfium(monkeypatch):
    import importlib.machinery
    import sys
    import types

    log: list[str] = []
    module = types.ModuleType("pypdfium2")
    module.PdfDocument = lambda path: FakePdfiumDocument(path, log)
    module.__spec__ = importlib.machinery.ModuleSpec("pypdfium2", loader=None)
    monkeypatch.setitem(sys.modules, "pypdfium2", module)
    return log


@pytest.fixture
def four_docling_workers(monkeypatch, thread_executor):
    from chitragupta.core.corpus import pdf_text

    monkeypatch.setattr(config, "PARSER", "docling")
    monkeypatch.setattr(config, "PARSER_WORKERS", 4)
    monkeypatch.setattr(pdf_text._sizing, "allowed_cpus", lambda: 48)
    parse_pool(monkeypatch, thread_executor)


WRITE_LOCK_HOLD = 0.5


def read_under_a_held_write_lock(read, hold=WRITE_LOCK_HOLD):
    import sqlite3
    import threading
    import time

    writer = sqlite3.connect(config.LEDGER_PATH, isolation_level=None)
    writer.execute("BEGIN EXCLUSIVE")
    entered = threading.Event()
    outcome = {}

    def run():
        entered.set()
        start = time.monotonic()
        try:
            outcome["result"] = read()
        except BaseException as exc:  # noqa: BLE001 -- re-raised by the caller
            outcome["error"] = exc
        outcome["waited"] = time.monotonic() - start

    reader = threading.Thread(target=run)
    try:
        reader.start()
        assert entered.wait(timeout=30)
        time.sleep(hold)
    finally:
        writer.execute("ROLLBACK")
        writer.close()
    reader.join(timeout=30)
    assert not reader.is_alive()
    if "error" in outcome:
        raise outcome["error"]
    return outcome["result"], outcome["waited"]


def track_connections(monkeypatch):
    opened = []
    real = ledger.read_connection

    def tracked():
        con = real()
        opened.append(con)
        return con

    monkeypatch.setattr(ledger, "read_connection", tracked)
    return opened
