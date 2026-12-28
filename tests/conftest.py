import importlib
import json
import multiprocessing
import os
import shutil
import struct
import subprocess
import sys
from pathlib import Path

import pytest


from chitragupta.core import config
from chitragupta.core import events
from chitragupta.core import programs
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.style_language import rule_filter
from tests import content_guard, timeouts
from tests._ledger_items import add_item as add_item
from tests._ledger_items import parsed_file
from tests._ledger_items import plant_sidecar as plant_sidecar

pytest_plugins = [
    "tests.document_schemas",
    "tests.heavy",
    "tests.lint_job",
    "tests.shard",
    "tests.spare_process",
    "tests.windows_redundant",
]


@pytest.hookimpl(tryfirst=True, optionalhook=True)
def pytest_timeout_set_timer(item, settings):
    return timeouts.set_timer(item, settings)


@pytest.hookimpl(tryfirst=True, optionalhook=True)
def pytest_timeout_cancel_timer(item):
    return timeouts.cancel_timer(item)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_call(item):
    try:
        return (yield)
    except timeouts.TestTimedOut:
        pytest.skip(timeouts.reason(item))
    except Exception:
        if timeouts.fired(item):
            pytest.skip(timeouts.reason(item))
        raise


# A dependency's sys.path entry can shadow stdlib for every later spawn child;
# test_runlock spawns directly, so sanitise once here.
def pytest_sessionstart(session):
    from chitragupta.core.corpus import pdf_text

    pdf_text.drop_stdlib_shadowing_path_entries()
    content_guard.record(session, config.CONTENT_DIR)


def pytest_sessionfinish(session):
    content_guard.verify(session)


# Pinned: config.toml is per-host and read at import, so a developer's own
# values would fail tests that CI never sees fail.
@pytest.fixture(autouse=True)
def _pin_parser_settings(monkeypatch):
    monkeypatch.setattr(config, "PARSER", "pdftotext")
    monkeypatch.setattr(config, "PARSER_OCR", False)
    monkeypatch.setattr(config, "PARSER_FORMULAS", False)
    monkeypatch.setattr(config, "PARSER_WORKERS", 1)


# Pinned: which chitragupta the PATH's `python` imports is per-host, and an
# older one there would add a launcher fault CI never sees; opt out with
# @pytest.mark.real_version_probe.
@pytest.fixture(autouse=True)
def _no_real_version_probe(request, monkeypatch):
    if request.node.get_closest_marker("real_version_probe"):
        return
    from chitragupta.core import import_probe

    monkeypatch.setattr(import_probe, "version_faults", lambda program, root, expected: [])


@pytest.fixture(autouse=True)
def _no_real_codex_home(tmp_path_factory, monkeypatch):
    monkeypatch.setenv("CODEX_HOME", str(tmp_path_factory.mktemp("codex-home")))


@pytest.fixture
def exits(monkeypatch):
    found = []

    def fake_exit(code):
        found.append(code)
        raise SystemExit(code)

    monkeypatch.setattr(os, "_exit", fake_exit)
    return found


OPENCODE_XDG = ("XDG_CONFIG_HOME", "XDG_DATA_HOME", "XDG_STATE_HOME")
OPENCODE_VARIABLES = ("OPENCODE_CONFIG", "OPENCODE_CONFIG_DIR", "OPENCODE_CONFIG_CONTENT")


@pytest.fixture(autouse=True)
def _no_real_opencode_dirs(tmp_path_factory, monkeypatch):
    base = tmp_path_factory.mktemp("xdg")
    for name in OPENCODE_XDG:
        monkeypatch.setenv(name, str(base / name.lower()))
    for name in OPENCODE_VARIABLES:
        monkeypatch.delenv(name, raising=False)


HARNESS_SESSION_VARIABLES = (
    "CLAUDECODE",
    "CLAUDE_CODE_SESSION_ID",
    "CODEX_THREAD_ID",
    "OPENCODE",
    "CHITRAGUPTA_WRITE_SCOPE_FILE",
)


@pytest.fixture(autouse=True)
def _outside_any_harness_session(monkeypatch):
    for name in HARNESS_SESSION_VARIABLES:
        monkeypatch.delenv(name, raising=False)


@pytest.fixture(autouse=True)
def _no_real_state_home(tmp_path_factory, monkeypatch):
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path_factory.mktemp("state-home")))


@pytest.fixture(autouse=True)
def _fresh_retrieval_memos(monkeypatch):
    from chitragupta.core.draft import retrieval_cache, retrieval_spelling

    monkeypatch.setattr(retrieval_cache, "_READ_ONLY_MEMO", None)
    monkeypatch.setattr(retrieval_spelling, "_MEMO", None)


# Stubbed at ensure_running, not prestart_pool, so the decision logic still
# runs; guarded because Windows resolves to spawn and never reaches it.
@pytest.fixture(autouse=True)
def _no_real_forkserver(monkeypatch):
    if "forkserver" not in multiprocessing.get_all_start_methods():
        return
    from multiprocessing import forkserver

    monkeypatch.setattr(forkserver, "ensure_running", lambda: None)


# pytest.fail, not ImportError: the ladder catches ImportError and degrades to
# lexical, so a refusal test would pass on it. Real models are a ~420 MB
# download on CI (#861); opt out with @pytest.mark.real_resolver_loaders.
@pytest.fixture(autouse=True)
def _no_real_resolver_models(request, monkeypatch):
    monkeypatch.setattr("chitragupta.core.corpus.discover._resolve._FAILED", {})
    if request.node.get_closest_marker("real_resolver_loaders"):
        return

    def refuse():
        pytest.fail(
            "reached the real resolver model: monkeypatch _resolve._load_model "
            "and _resolve._load_reranker with a fake",
            pytrace=False,
        )

    monkeypatch.setattr("chitragupta.core.corpus.discover._resolve._load_model", refuse)
    monkeypatch.setattr("chitragupta.core.corpus.discover._resolve._load_reranker", refuse)


@pytest.fixture
def isolated_config(tmp_path, monkeypatch):
    content_dir = tmp_path / "content"

    under_content = {
        "CONTENT_DIR": "",
        "PARSED_DIR": "parsed",
        "LEDGER_PATH": "ledger.sqlite",
        "REVIEW_DIR": "review",
        "DRAFTS_DIR": "drafts",
        "DOSSIERS_DIR": "dossiers",
        "SPECS_DIR": "specs",
        "TLDR_DIR": "tldr",
        "QUERIES_DIR": "queries",
        "ACTIONS_PATH": "style/actions.json",
        "OLD_ACTIONS_PATH": "actions.json",
        "STYLE_NOTES_DIR": "style/citekeys",
        "OLD_STYLE_NOTES_DIR": "style-notes",
        "STYLE_DIR": "style",
        "PREFERENCES_PATH": "style/preferences.json",
        "RETRIEVAL_INDEX_PATH": "retrieval_index.json",
        "RETRIEVAL_PASSAGE_INDEX_PATH": "retrieval_passage_index.json",
        "OVERLAP_DIR": "overlap",
        "VERBATIM_ALLOWLIST_PATH": "verbatim_allowlist.toml",
        "STYLE_EXCEPTIONS_PATH": "style/style_exceptions.toml",
        "OLD_STYLE_EXCEPTIONS_PATH": "style_exceptions.toml",
        "PIPELINE_LOCK_PATH": "pipeline.lock.db",
        "DOCLING_DIR": "docling",
        "DOCLING_CACHE_PATH": "docling_cache.json",
        "CHROMA_DIR": "chroma",
        "TOPICS_PATH": "topics.json",
        "TOPIC_EMBED_CACHE_PATH": "topic_embed_cache.json",
        "SEED_TOPICS_PATH": "seed_topics.toml",
        "KEYWORDS_PATH": "keywords.toml",
        "TOPIC_SEEDS_PATH": "topic_seeds.json",
        "TOPIC_SET_PATH": "topic_set.json",
        "TOPIC_GRAPH_PATH": "topic_graph.json",
        "RENDERED_DIR": "rendered",
    }
    for name, relative in under_content.items():
        monkeypatch.setattr(config, name, content_dir / relative if relative else content_dir)

    monkeypatch.setattr(config, "BIB_FILE_PATH", tmp_path / "bibliography.bib")
    monkeypatch.setattr(config, "CITATION_NETWORK_PATH", tmp_path / "citation-network.gexf")
    monkeypatch.setattr(config, "LOGS_DIR", tmp_path / "logs")
    for name, value in {
        "AUTHOR_ID": "person",
        "PROJECT_ROOT": tmp_path,
        "DOCLING_IMAGES": False,
        "DOCLING_IMAGE_SCALE": 2.0,
        "DOCLING_FORMULAS": False,
    }.items():
        monkeypatch.setattr(config, name, value)
    # 0.5, above the shipped 0.15, so a test can place a vector below the floor.
    monkeypatch.setattr(config, "SEED_TOPIC_MIN_SIMILARITY", 0.5)
    monkeypatch.setattr(config, "SEED_TOPIC_MAX_PAPERS", 25)
    monkeypatch.setattr(config, "KEYWORD_TOP_N", 40)
    monkeypatch.setattr(config, "KEYWORD_MIN_DF", 2)
    monkeypatch.setattr(config, "EMBED_MAX_PASSAGES_PER_SOURCE", 3)
    monkeypatch.setattr(config, "TOPIC_MIN_CLUSTER_SIZE", 3)
    monkeypatch.setattr(config, "TOPIC_MIN_SAMPLES", 2)
    monkeypatch.setattr(config, "TOPIC_NEIGHBORS", 5)
    monkeypatch.setattr(config, "TOPIC_DISTRIBUTION", True)
    monkeypatch.setattr(config, "TOPIC_MEMBERSHIP_RATIO", 0.5)
    monkeypatch.setattr(config, "TOPIC_MEMBERSHIP_MAX", 8)
    monkeypatch.setattr(config, "TOPIC_EXCLUDE_AUTHOR_NAMES", True)
    monkeypatch.setattr(config, "TOPIC_CONVERGE_SIMILARITY", 0.45)
    monkeypatch.setattr(config, "PROVENANCE_WEAK_SCORE", 0.20)
    monkeypatch.setattr(config, "PROVENANCE_GOOD_SCORE", 0.50)
    return config


@pytest.fixture
def ledger_con(isolated_config):
    con = ledger.connect()
    yield con
    con.close()


def content_draft(cfg, name: str) -> Path:
    path = cfg.CONTENT_DIR / name
    path.parent.mkdir(parents=True, exist_ok=True)
    return path


def drafted_as(body: str, name: str = "survey.md") -> Path:
    path = config.DRAFTS_DIR / "dt" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body, encoding="utf-8")
    return path


def parsed_text(citekey: str, text: str) -> Path:
    path = parsed_file(citekey)
    path.write_text(text, encoding="utf-8")
    return path


def real_bibliography_path() -> Path:
    return config.PROJECT_ROOT / "papers" / "bibliography.bib"


def make_reference(citekey="smith_example_2024", **overrides):
    from chitragupta.core.corpus.bib_reader import Reference

    fields = dict(
        citekey=citekey,
        item_type="article",
        title="An Example Paper",
        authors=[("Jane", "Smith")],
        year="2024",
        doi=None,
        url=None,
        fields={},
        pdf_path=None,
    )
    fields.update(overrides)
    return Reference(**fields)


@pytest.fixture
def make_ref():
    return make_reference


@pytest.fixture
def ledger_corpus(isolated_config, ledger_con, tmp_path):
    for i, status in enumerate(["parsed", "parsed", "no_pdf", "discovered"]):
        pdf = None
        if status != "no_pdf":
            pdf = tmp_path / f"p{i}.pdf"
            pdf.write_bytes(b"%PDF" + bytes([i]))
        ref = make_reference(citekey=f"key_{i}", pdf_path=str(pdf) if pdf else None)
        ledger.upsert_reference(ledger_con, ref)
        if status == "parsed":
            ledger.mark_parsed(ledger_con, ref.citekey, parsed_text(ref.citekey, "text"))
    bad = tmp_path / "bad.pdf"
    bad.write_bytes(b"%PDF-bad")
    ref = make_reference(citekey="broken_1", pdf_path=str(bad))
    ledger.upsert_reference(ledger_con, ref)
    ledger.mark_parse_failed(ledger_con, "broken_1", "cannot read", transient=False)
    return isolated_config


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
def emitted():
    found = []
    with events.sink(found.append):
        yield found


@pytest.fixture
def acronym_corpus(ledger_con, monkeypatch):
    from chitragupta.core.draft import acronyms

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
def twin_patterns(ledger_con):
    parsed = parsed_file("a2024")
    parsed.write_text(
        "padding " * 50 + "digital twin architecture patterns catalog", encoding="utf-8"
    )
    add_citable(ledger_con, "a2024", title="Twin Patterns")
    ledger.mark_parsed(ledger_con, "a2024", parsed)
    return ledger_con


@pytest.fixture
def drafts_survey(isolated_config):
    path = config.DRAFTS_DIR / "survey.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("# s\n", encoding="utf-8")
    return path


@pytest.fixture
def collection_corpus(isolated_config, ledger_con):
    from chitragupta.core.draft import retrieval_cache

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
def stale_ledger(isolated_config):
    import sqlite3

    isolated_config.CONTENT_DIR.mkdir(parents=True, exist_ok=True)
    raw = sqlite3.connect(isolated_config.LEDGER_PATH)
    raw.execute(
        "CREATE TABLE items (citekey TEXT PRIMARY KEY, title TEXT, status TEXT, "
        "parsed_path TEXT, last_synced TEXT NOT NULL)"
    )
    raw.commit()
    raw.close()


@pytest.fixture
def hot_ledger(isolated_config):
    from tests.ledger_faults import leave_hot_journal

    ledger.connect().close()
    return leave_hot_journal(isolated_config.LEDGER_PATH)


def reported(found, channel="report") -> str:
    return "".join(
        f"{event['text']}\n"
        for event in found
        if event["kind"] == "notice" and event["channel"] == channel
    )


def progressed(found) -> str:
    return "".join(
        f"  [{event['done']}/{event['total']}] {event['item']}\n"
        for event in found
        if event["kind"] == "progress"
    )


def with_appended(document: str, indent: int = 2, **fields) -> str:
    body = document.rstrip("\n")
    assert body.endswith("}")
    pad = " " * indent
    lines = [
        f"{pad}{json.dumps(key)}: " + json.dumps(value, indent=indent).replace("\n", "\n" + pad)
        for key, value in fields.items()
    ]
    closing = body.rfind("\n")
    return body[:closing] + ",\n" + ",\n".join(lines) + body[closing:] + "\n"


def filed_then(document: str, **fields) -> str:
    from tests.document_schemas import assert_matches_schema

    data = json.loads(document)
    assert_matches_schema(data, filed=True)
    notes = data.pop("notes")
    return json.dumps({**data, **fields, "notes": notes}, indent=2) + "\n"


def synced(**options) -> int:
    from chitragupta.core.corpus.sync import build_sync, sync_verdict

    return sync_verdict(build_sync(**options))


@pytest.fixture
def survey_draft(isolated_config):
    path = content_draft(isolated_config, "drafts/topic/survey.md")
    path.write_text("Prose that is simply wrong.\n", encoding="utf-8")
    return path


def with_dossier(draft: Path, text: str) -> Path:
    from chitragupta.core.draft import dossier

    draft.write_text(text, encoding="utf-8", newline="\n")
    dossier.init(draft, "survey")
    return draft


def write_preferences(text: str) -> None:
    config.PREFERENCES_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.PREFERENCES_PATH.write_text(text, encoding="utf-8")


@pytest.fixture
def paper_draft(isolated_config):
    draft = config.DRAFTS_DIR / "tool-paper" / "main.tex"
    draft.parent.mkdir(parents=True)
    draft.write_text("x\n", encoding="utf-8")
    return draft


@pytest.fixture
def figured_paper(ledger_con):
    ledger.upsert_reference(ledger_con, make_reference(citekey="a2024", title="A Paper"))
    config.DOCLING_DIR.mkdir(parents=True, exist_ok=True)
    return ledger_con


def gated(*paths) -> int:
    from chitragupta.core.draft.citation_gate import build_gate, gate_verdict

    return gate_verdict(build_gate([str(path) for path in paths]))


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


def pdf_ref(citekey, tmp_path):
    pdf = tmp_path / f"{citekey}.pdf"
    pdf.write_bytes(b"%PDF")
    return make_reference(citekey=citekey, pdf_path=str(pdf))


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


def enrich_payload(**overrides) -> dict:
    payload = {
        "target": "host",
        "for_draft": None,
        "bib_file": "/project/papers/bibliography.bib",
        "corpus": 1,
        "enriched": 1,
        "stages": [{"name": "embed", "status": "ok", "detail": {"a": 3}}],
        "errored": [],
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


def accept_agenda_ids(draft, ids):
    from chitragupta.core.review.agenda import _accept

    path = _accept.accepted_path(draft)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps({"accepted": [{"id": i} for i in ids]}), encoding="utf-8")


def agenda_item_dict(id_, cls="prose", unattended=True, summary="a finding") -> dict:
    return {
        "id": id_,
        "class": cls,
        "section": None,
        "citekey": None,
        "line": None,
        "unattended": unattended,
        "summary": summary,
        "detail": {},
    }


class AidStub:
    def __init__(self, aid: str, real=None):
        self.calls: list[dict] = []
        self.aid = aid
        self.real = real
        self.chatter = ""
        self.returncode = 0
        self.writes = True
        self.raises: BaseException | None = None
        self.payload: dict = {"findings": []}

    def __call__(self, draft, **options):
        from chitragupta.core import review
        from chitragupta.core.review import _aids

        self.calls.append(options)
        if self.chatter:
            review.show({"aid": self.aid, "chatter": self.chatter})
            events.emit(events.Notice(kind="notice", channel="report", text=self.chatter))
        if self.writes:
            review.write_json(draft, self.aid, self.payload)
        if self.returncode:
            raise _aids.NOT_RUN[self.aid](f"{self.aid} not run", exit_code=self.returncode)
        if self.raises is not None:
            raise self.raises
        return {}


def patch_aid_builder(monkeypatch, aid, build):
    from chitragupta.core.review import _aids

    module, _, name = _aids.BUILDERS[aid].partition(":")
    monkeypatch.setattr(importlib.import_module(module), name, build)


@pytest.fixture
def aid_stubs(monkeypatch):
    from chitragupta.core.review import _aids
    from chitragupta.core.review.agenda._sources import AID_NAMES

    stubs = {name: AidStub(name, _aids.builder(name)) for name in AID_NAMES}
    for name, stub in stubs.items():
        patch_aid_builder(monkeypatch, name, stub)
    return stubs


@pytest.fixture
def fixture_repo(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BIB_FILE_PATH", tmp_path / "bibliography.bib")
    monkeypatch.setattr(config, "PARSED_DIR", tmp_path / "content" / "parsed")
    monkeypatch.setattr(config, "LEDGER_PATH", tmp_path / "content" / "ledger.sqlite")
    return tmp_path


def figure_shown(draft, results):
    from chitragupta.core.review import figure_layout

    return {**figure_layout.payload(draft, results, "cmd"), **figure_layout.extras(results)}


@pytest.fixture
def spelling_corrected(ledger_con, monkeypatch):
    add_citable(ledger_con, "a2024", title="Structural Health Monitoring")
    add_citable(ledger_con, "b2024", title="Structural Models")
    monkeypatch.setattr(config, "SPELLING_CORRECTION", True)


def add_citable(con, citekey, **overrides):
    ledger.upsert_reference(con, make_reference(citekey=citekey, **overrides))
    ledger.mark_parsed(con, citekey, parsed_file(citekey))


def add_parsed_item(ledger_con, tmp_path, citekey, text, pdf_bytes=b"%PDF-1.4 dummy"):
    pdf = tmp_path / f"{citekey}.pdf"
    pdf.write_bytes(pdf_bytes)
    parsed = parsed_text(citekey, text)
    ledger.upsert_reference(ledger_con, make_reference(citekey=citekey, pdf_path=str(pdf)))
    ledger.mark_parsed(ledger_con, citekey, parsed)
    return parsed


@pytest.fixture
def paper(ledger_con, tmp_path):
    def add(citekey, text):
        add_parsed_item(ledger_con, tmp_path, citekey, text)

    return add


def make_docs(tmp_path, texts: dict):
    from chitragupta.core.corpus.enrich.corpus import CorpusDoc

    docs = []
    for citekey, text in texts.items():
        path = tmp_path / f"{citekey}.txt"
        path.write_text(text, encoding="utf-8")
        docs.append(CorpusDoc(citekey=citekey, title=citekey, pdf_path=None, text_path=str(path)))
    return docs


def draft_with(body: str, tmp_path: Path) -> Path:
    path = tmp_path / "survey.md"
    path.write_text(body, encoding="utf-8")
    return path


def retrieval_cost(target):
    from chitragupta.core.draft.dossier import _retrieval

    segments = _retrieval.retrieval_cost_by_revision(target)
    return sum(s.calls for s in segments), sum(s.chars for s in segments)


# Every thread pool a test hands the code must come from here or go through
# track(): shutdown(wait=False) cannot kill a thread, so an unjoined job
# outlives the test and writes into the real content/ (#1226).
class ThreadPools:
    def __init__(self) -> None:
        self._pools: list = []

    def __call__(self, workers: int):
        from concurrent.futures import ThreadPoolExecutor

        return self.track(ThreadPoolExecutor(max_workers=workers))

    def track(self, pool):
        self._pools.append(pool)
        return pool

    def join_all(self) -> None:
        first_error = None
        for pool in self._pools:
            try:
                pool.shutdown(wait=True, cancel_futures=True)
            except Exception as exc:  # noqa: BLE001 -- re-raised below
                first_error = first_error or exc
        if first_error is not None:
            raise first_error


@pytest.fixture
def thread_executor(monkeypatch):
    pools = ThreadPools()
    yield pools
    pools.join_all()


HOOKS = Path(__file__).resolve().parent.parent / ".claude" / "hooks"


def load_hook(name: str):
    import importlib.util

    if str(HOOKS) not in sys.path:
        sys.path.insert(0, str(HOOKS))
    spec = importlib.util.spec_from_file_location(name, HOOKS / f"{name}.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _book_spec_of(request) -> str:
    text = getattr(request.module, "BOOK_SPEC", None)
    if text is None:
        pytest.fail(f"{request.module.__name__} requests a book but defines no BOOK_SPEC outline")
    return text


@pytest.fixture
def book_dir(isolated_config):
    return isolated_config.DRAFTS_DIR / "twins"


def write_book_spec(book_path: Path, text: str) -> Path:
    from chitragupta.core.draft import spec

    spec_file = spec.spec_path(book_path)
    spec_file.parent.mkdir(parents=True, exist_ok=True)
    spec_file.write_text(text, encoding="utf-8")
    book_path.mkdir(parents=True, exist_ok=True)
    return book_path


@pytest.fixture
def book(book_dir, request):
    return write_book_spec(book_dir, _book_spec_of(request))


@pytest.fixture
def example_ledger(ledger_con):
    add_citable(ledger_con, "smith_example_2024")
    return ledger_con


@pytest.fixture
def signed_book(book_dir, example_ledger, request):
    from chitragupta.core.draft.spec._commands import build_spec_sign

    write_book_spec(book_dir, _book_spec_of(request))
    build_spec_sign(str(book_dir))
    return book_dir


@pytest.fixture
def accepted_book(signed_book):
    from tests.core.draft import book_kit

    book_kit.write_units(signed_book)
    book_kit.accept_units(signed_book)
    return signed_book


REPO_ROOT = Path(__file__).resolve().parent.parent


def _IS_COVERAGE_BOOTSTRAP(name: str) -> bool:
    return name.startswith("COV_CORE") or name in (
        "COVERAGE_PROCESS_START",
        "COVERAGE_FILE",
        "COVERAGE_RCFILE",
    )


def run_python(*argv, python=None, cwd=None, env=None, **kwargs):
    child_env = dict(os.environ if env is None else env)
    if Path(cwd or REPO_ROOT).resolve() != REPO_ROOT:
        child_env = {k: v for k, v in child_env.items() if not _IS_COVERAGE_BOOTSTRAP(k)}
    paths = [child_env.get("PYTHONPATH"), str(REPO_ROOT)]
    child_env["PYTHONPATH"] = os.pathsep.join(p for p in paths if p)
    return subprocess.run(
        [python or sys.executable, *argv],
        cwd=str(cwd or REPO_ROOT),
        env=child_env,
        capture_output=True,
        text=True,
        **kwargs,
    )


@pytest.fixture
def system_python():
    import subprocess

    candidates = []
    which_result = shutil.which("python3")
    if which_result:
        candidates.append(which_result)
    candidates += ["/usr/bin/python3", "/usr/local/bin/python3"]

    seen = set()
    for candidate in candidates:
        if candidate in seen or not Path(candidate).exists():
            continue
        seen.add(candidate)
        probe = subprocess.run(
            [candidate, "-c", "import bibtexparser"],
            capture_output=True,
        )
        if probe.returncode != 0:
            return candidate
    pytest.skip("no system python3 without bibtexparser found on this host")


@pytest.fixture
def programs_on_path(monkeypatch):
    monkeypatch.setattr(programs, "resolve_program", lambda name: f"/usr/bin/{name}")


pandoc_available = shutil.which("pandoc") is not None
pdflatex_available = shutil.which("pdflatex") is not None
lualatex_available = (
    shutil.which("lualatex") is not None
    and shutil.which("kpsewhich") is not None
    and subprocess.run(["kpsewhich", "luaotfload.sty"], capture_output=True, check=False).returncode
    == 0
)
tikz_available = (
    shutil.which("kpsewhich") is not None
    and subprocess.run(["kpsewhich", "tikz.sty"], capture_output=True, check=False).returncode == 0
)
pdftotext_available = shutil.which("pdftotext") is not None


def pdf_text(pdf) -> str:
    return subprocess.run(
        ["pdftotext", str(pdf), "-"], capture_output=True, text=True, check=True
    ).stdout


def lualatex_book(directory) -> None:
    run = subprocess.run(
        ["lualatex", "-interaction=nonstopmode", "book.tex"],
        cwd=directory,
        capture_output=True,
        text=True,
    )
    assert run.returncode == 0, run.stdout[-3000:]


needs_tikz = pytest.mark.skipif(
    not (lualatex_available and tikz_available), reason="needs lualatex with tikz.sty"
)

ASCII_FIGURE = (
    "  +-------+  read   +--------+\n"
    "  | model | ------> | solver |\n"
    "  +-------+         +--------+\n"
)
TIKZ_FIGURE = "\\begin{tikzpicture}\\draw[blue] (0,0) circle (1);\\end{tikzpicture}\n"
MARKED_MD = "Before.\n\n<!-- figure: figures/fig1 -->\n\nAfter.\n"
MARKED_INPUT = "Before.\n\n\\input{figures/fig1.tex}\n%figure: figures/fig1\n\nAfter.\n"

CAPTIONED_MD = "Before.\n\n<!-- figure: figures/fig1 -->\nOne reading path.\n\nAfter.\n"


@pytest.fixture
def figures(tmp_path):
    directory = tmp_path / "drafts" / "topic" / "figures"
    directory.mkdir(parents=True)
    return directory


def figure_pair(draft_dir, name="fig1"):
    (draft_dir / "figures").mkdir(parents=True, exist_ok=True)
    (draft_dir / "figures" / f"{name}.tex").write_text(TIKZ_FIGURE)
    (draft_dir / "figures" / f"{name}.txt").write_text(ASCII_FIGURE)
    return draft_dir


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


def fake(directory: Path, name: str, body: str) -> Path:
    path = directory / name
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    path.chmod(0o755)
    return path


@pytest.fixture
def dossier_draft(isolated_config):
    path = config.DRAFTS_DIR / "dt-for-engineers" / "survey.md"
    path.parent.mkdir(parents=True)
    path.write_text("# A survey\n\n## 1. First\n\ntext\n\n## 2. Second\n\nmore\n", encoding="utf-8")
    return path


@pytest.fixture
def outline_draft(isolated_config):
    path = config.DRAFTS_DIR / "dt-for-engineers" / "survey.md"
    path.parent.mkdir(parents=True)
    path.write_text("# A survey\n\n## 1. First\n\ntext\n", encoding="utf-8")
    return path


VERSIONED_DRAFT = "# A survey\n\n## 1. First\n\ntext\n\n<!-- figure: figures/estimator-loop -->\n"


def versioned_draft(name="survey.md", text=VERSIONED_DRAFT):
    path = config.DRAFTS_DIR / "dt" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


SAMPLE_SURVEY = REPO_ROOT / "docs" / "examples" / "sample-project" / "content" / "drafts"


@pytest.fixture
def drafted(isolated_config):
    from chitragupta.core.draft import dossier
    from tests.webapp._papers import FACTORY, OVERVIEW, SYNC, write

    write((OVERVIEW, SYNC, FACTORY))
    draft = versioned_draft(text=(SAMPLE_SURVEY / "dt-overview" / "survey.md").read_text("utf-8"))
    dossier.init(draft, "survey")
    return draft


def seed_ledger_citekeys(citekeys):
    con = ledger.connect()
    try:
        con.executemany(
            "INSERT INTO items (citekey, status, last_synced) VALUES (?, 'parsed', '2026-01-01')",
            [(key,) for key in citekeys],
        )
        con.commit()
    finally:
        con.close()


def seed_corpus(entries):
    config.PARSED_DIR.mkdir(parents=True, exist_ok=True)
    con = ledger.connect()
    try:
        for entry in entries:
            citekey, title, body = entry[:3]
            collections = entry[3] if len(entry) > 3 else ()
            parsed = config.PARSED_DIR / f"{citekey}.txt"
            parsed.write_text(body, encoding="utf-8")
            con.execute(
                "INSERT INTO items (citekey, title, parsed_path, status, last_synced, "
                "collections) VALUES (?, ?, ?, 'parsed', '2026-01-01', ?)",
                (
                    citekey,
                    title,
                    str(parsed),
                    json.dumps(list(collections)) if collections else None,
                ),
            )
        con.commit()
    finally:
        con.close()


def write_glossary(draft, body):
    from chitragupta.core.draft import dossier

    scope = dossier.dossier_dir(draft) / "scope.md"
    text = scope.read_text(encoding="utf-8")
    head, heading, _ = text.partition("## Glossary\n")
    assert heading, "the shipped scope.md ends with ## Glossary"
    scope.write_text(f"{head}## Glossary\n\n{body}\n", encoding="utf-8")


@pytest.fixture
def grounded(dossier_draft):
    from chitragupta.core.draft import dossier

    draft = dossier_draft
    dossier.init(draft, "survey")
    target = dossier.dossier_dir(draft)
    (target / "evidence.md").write_text(
        "# Kept evidence\n\n## `kept_paper_2024`\n\nWhy it was kept.\n", encoding="utf-8"
    )
    (target / "rejected.md").write_text(
        "# Rejected candidates\n\n| citekey | query that surfaced it | why rejected |\n"
        "|---|---|---|\n| `turned_down_2023` | digital twin | off topic |\n",
        encoding="utf-8",
    )
    (target / "sections.md").write_text(
        "# Sections and their citekeys\n\n| section | citekeys |\n|---|---|\n"
        "| 1. First | `kept_paper_2024` |\n",
        encoding="utf-8",
    )
    dossier.log_retrieval(draft, "search", "digital twin", 15, 15, 2400)
    return target


@pytest.fixture
def doubled_evidence(dossier_draft):
    from chitragupta.core.draft import dossier

    dossier.init(dossier_draft, "survey")
    target = dossier.dossier_dir(dossier_draft)
    (target / "evidence.md").write_text(
        "# Kept evidence\n\n"
        "## `kept_paper_2024`\n\nThe first reading.\n\n"
        "## `kept_paper_2024`\n\nThe second reading.\n",
        encoding="utf-8",
    )
    return target


def fill_dossier(draft, evidence="", sections_rows=""):
    from chitragupta.core.draft import dossier
    from chitragupta.core.draft.dossier import _create

    dossier.init(draft, "deep-research")
    target = dossier.dossier_dir(draft)
    if evidence:
        (target / "evidence.md").write_text(_create._EVIDENCE_TEMPLATE + evidence, encoding="utf-8")
    if sections_rows:
        (target / "sections.md").write_text(
            dossier._SECTIONS_TEMPLATE + sections_rows, encoding="utf-8"
        )
    return target


@pytest.fixture
def renames_draft(isolated_config):
    from chitragupta.core.draft import dossier

    path = config.DRAFTS_DIR / "dt" / "survey.md"
    path.parent.mkdir(parents=True)
    path.write_text(
        "# A survey\n\n## 1. First\n\nAs [@old_2023] shows, not [@old_2023b].\n",
        encoding="utf-8",
    )
    dossier.init(path, "survey")
    target = dossier.dossier_dir(path)
    (target / "evidence.md").write_text(
        "# Kept evidence\n\n## `old_2023`\n\nWhy.\n", encoding="utf-8"
    )
    (target / "sections.md").write_text(
        "# Sections and their citekeys\n\n| section | citekeys |\n|---|---|\n"
        "| 1. First | `old_2023` |\n",
        encoding="utf-8",
    )
    (target / "rejected.md").write_text(
        "# Rejected candidates\n\n| citekey | query that surfaced it | why rejected |\n"
        "|---|---|---|\n| `dropped_2020` | digital twin | off topic |\n",
        encoding="utf-8",
    )
    return path


def seed_renames(parsed, renames, stale=()):
    config.PARSED_DIR.mkdir(parents=True, exist_ok=True)
    con = ledger.connect()
    try:
        for key in parsed:
            text = config.PARSED_DIR / f"{key}.txt"
            text.write_text("digital twin text", encoding="utf-8")
            con.execute(
                "INSERT INTO items (citekey, title, status, parsed_path, last_synced) "
                "VALUES (?, ?, 'parsed', ?, 'x')",
                (key, key, str(text)),
            )
        con.executemany(
            "INSERT INTO renames VALUES (?, ?, 'pdf_hash', ?, '2026-11-22')",
            [(old, new, int(same)) for old, new, same in renames],
        )
        con.executemany("INSERT INTO stale_citekeys VALUES (?)", [(key,) for key in stale])
        con.commit()
    finally:
        con.close()


PRUNE_EVIDENCE = (
    "# Evidence\n\n"
    "## `kept_2024`\n\n"
    "- relevance: still cited\n\n"
    "## `cut_2023`\n\n"
    "- relevance: the sentence citing this was deleted\n"
)


def prune_fixture(draft):
    from chitragupta.core.draft import dossier

    dossier.init(draft, "survey")
    target = dossier.dossier_dir(draft)
    (target / "evidence.md").write_text(PRUNE_EVIDENCE, encoding="utf-8")
    draft.write_text("# A survey\n\n## 1. First\n\nStanding [@kept_2024].\n", encoding="utf-8")
    return target


TWO_BLOCKS = (
    "## `ferko_architecting_2022`\n\n"
    "- relevance: names the service layer this section is about\n"
    '- support: "a digital twin is composed of services"\n\n'
    "## `talasila_composable_2025`\n\n"
    "- relevance: the composition rule the section leans on\n"
    '- support: "twins compose from tool-agnostic parts"\n'
)

ATTRIBUTED_DRAFT = (
    "Opening prose citing [@early_2020].\n"
    "\n"
    "# Title\n"
    "\n"
    "## 1. Background\n"
    "\n"
    "Claims [@a_one_2024] and [@b_two_2024; @a_one_2024].\n"
    "\n"
    "```python\n"
    "# Step 1: not a heading\n"
    'print("[@fenced_9999]")\n'
    "```\n"
    "\n"
    "## 2. Results\n"
    "\n"
    "More [@c_three_2022].\n"
)

OVERLAP_QUOTE = (
    "digital twins for software engineers require continuous "
    "synchronization between the physical system and its virtual "
    "counterpart to remain valid"
)
OVERLAP_REWORDED = (
    "continuous synchronization between the physical system and its "
    "virtual counterpart is required for digital twins for software "
    "engineers to remain valid"
)
OVERLAP_RESTATED = (
    "the paper argues that a digital twin only stays useful if it is "
    "kept in sync with the real system it mirrors"
)

REWORDED_BLOCK = (
    "## `talasila_realising_2024`\n\n"
    "- relevance: names the synchronization requirement\n"
    f"- claim: {OVERLAP_REWORDED}\n"
    f"- quote: {OVERLAP_QUOTE}\n"
)
RESTATED_BLOCK = (
    "## `ferko_architecting_2022`\n\n"
    "- relevance: names the synchronization requirement\n"
    f"- claim: {OVERLAP_RESTATED}\n"
    f"- quote: {OVERLAP_QUOTE}\n"
)


def drift_payload(*reports, ledger="", dossiers_dir=""):
    return {
        "view": "drift",
        "requested": None,
        "ledger": ledger,
        "dossiers_dir": dossiers_dir,
        "dossiers": [report.as_dict() for report in reports],
    }


SPEC_OUTLINE = """# Composable Digital Twins

- solutions: none
- reader: MSc students
- scope: composition, not deployment

## Part I: Foundations {#part-foundations}

### Chapter 1: What a twin is {#ch-what}

#### The model half {#sec-model}

Establish that a twin is a model plus a live data link.

#### The data half {#sec-data}

Establish the link, and why it is the hard half.
"""


SPEC_TWO_CHAPTERS = """# Composable Digital Twins

- solutions: none

## Part I: Foundations {#part-foundations}

### Chapter 1: What a twin is {#ch-what}

#### The model half {#sec-model}

Establish that a twin is a model plus a live data link.

### Chapter 2: What a twin costs {#ch-cost}

#### The bill {#sec-bill}

Establish who pays, and for which half.
"""


def edit_one_chapter(text):
    return text.replace("Establish who pays", "Establish precisely who pays")


def write_spec(book, text=SPEC_OUTLINE):
    from chitragupta.core.draft import spec

    path = spec.spec_path(book)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


ALIGN_SPEC = """# Composable Digital Twins

- solutions: none

## Part I: Foundations {#part-1}

### What a twin is {#ch-what}

#### The model half {#sec-model}

Establish the model.

#### The data half {#sec-data}

Establish the link.

#### Where the two meet {#sec-meet}

Establish the join.

### What a twin costs {#ch-cost}

#### What a twin costs {#ch-cost-only}

One chapter, one unit, drafted before this outline existed.
"""


UNIT_SPEC = """# Composable Digital Twins

- solutions: none

## Part I: Foundations {#part-foundations}

### The model half {#ch-model}

Establish that a twin is a model plus a live data link.

#### What a model is {#sec-model-what}

The modelling half.

#### What it leaves out {#sec-model-limits}

The abstraction half.

### The data half {#ch-data}

Establish the link, and why it is the hard half.

#### The link {#sec-data-link}

The wiring half.

#### Its failure modes {#sec-data-fail}

The unreliable half.
"""


UNIT_DECLARED = {
    "ch-model": ("What a model is", "What it leaves out"),
    "ch-data": ("The link", "Its failure modes"),
    "ch-cost": ("The bill",),
}


def write_unit_draft(book, unit_id, body=None):
    prose = body or "A paragraph citing @smith_example_2024.\n"
    text = f"# {unit_id}\n\n" + "".join(
        f"## {heading}\n\n{prose}\n" for heading in UNIT_DECLARED.get(unit_id, ())
    )
    path = book / f"{unit_id}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8")
    return path


MATTER_OUTLINE = """# Composable Twins

- solutions: none
- author: Prasad Talasila

## Front matter {#front}

### Preface {#preface}

Why this book exists. You write this page yourself.

## Part I {#part-i}

### What a twin costs {#ch-cost}

Declared at chapter level only.

### What a twin is {#ch-what}

#### The model half {#sec-model}

#### The data half {#sec-data}

## Appendices {#appendices}

### Installing the toolchain {#app-install}

## Back matter {#back}

### Glossary {#glossary}

### List of Symbols {#symbols}

### List of Figures {#figures}

### List of Tables {#tables}
"""


@pytest.fixture
def matter_book(isolated_config):
    from chitragupta.core.draft import spec

    path = isolated_config.DRAFTS_DIR / "twins"
    spec_file = spec.spec_path(path)
    spec_file.parent.mkdir(parents=True, exist_ok=True)
    spec_file.write_text(MATTER_OUTLINE, encoding="utf-8")
    path.mkdir(parents=True, exist_ok=True)
    return path


FRESH_OUTLINE = """# Composable Digital Twins

- solutions: none

## Part I: Foundations {#part-1}

### What a twin is {#ch-what}

#### The model half {#sec-model}

Establish the model.

#### The data half {#sec-data}

Establish the link.
"""


def make_spec_book(isolated_config, text):
    from chitragupta.core.draft import spec

    path = isolated_config.DRAFTS_DIR / "twins"
    spec_file = spec.spec_path(path)
    spec_file.parent.mkdir(parents=True, exist_ok=True)
    spec_file.write_text(text, encoding="utf-8")
    path.mkdir(parents=True, exist_ok=True)
    return path


@pytest.fixture
def fresh_book(isolated_config):
    return make_spec_book(isolated_config, FRESH_OUTLINE)


REGISTRY_SPEC = """# Composable Digital Twins

- solutions: none

## Part I: Foundations {#part-foundations}

### The model half {#ch-model}

Establish the model half.

#### What a model is {#sec-model-what}

The modelling half.

#### What it leaves out {#sec-model-limits}

The abstraction half.

### The data half {#ch-data}

Establish the data half.

#### The link {#sec-data-link}

The wiring half.

#### Its failure modes {#sec-data-fail}

The unreliable half.
"""


MODEL_UNIT = """A twin pairs a model with a link [@smith_example_2024].

See [the data half](#ch-data) for the other half.
"""


MODEL_GLOSSARY = "- **digital twin** -- a model paired with a live data link"


REGISTRY_DECLARED = {
    "ch-model": ("What a model is", "What it leaves out"),
    "ch-data": ("The link", "Its failure modes"),
}


def accept_unit(book, unit_id, body, glossary=None, math=None, symbols=()):
    from chitragupta.core.draft.unit._commands import build_unit_accept

    headings = "".join(f"## {heading}\n\n" for heading in REGISTRY_DECLARED.get(unit_id, ()))
    path = book / f"{unit_id}.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(f"# {unit_id}\n\n{headings}{body}", encoding="utf-8")
    if glossary is not None:
        write_unit_glossary(path, glossary)
    if math is not None:
        write_unit_math(path, math, symbols)
    build_unit_accept(str(book), unit_id, sources=[])
    return path


def write_unit_math(path, mapped, symbols=()):
    from chitragupta.core.draft import dossier

    math = dossier.dossier_dir(path) / "math.md"
    math.parent.mkdir(parents=True, exist_ok=True)
    lines = ["| ASCII | LaTeX |", "| --- | --- |"]
    lines += [f"| `{ascii_}` | `{latex}` |" for ascii_, latex in mapped.items()]
    if symbols:
        lines += ["", "## Symbols", "", "| Symbol | Meaning |", "| --- | --- |"]
        lines += [f"| `{symbol}` | {meaning} |" for symbol, meaning in symbols]
    math.write_text("\n".join(lines) + "\n", encoding="utf-8")


def write_unit_glossary(path, bullets):
    from chitragupta.core.draft import dossier

    dossier.init(path, "textbook")
    scope = dossier.dossier_dir(path) / "scope.md"
    head, _, _ = scope.read_text(encoding="utf-8").partition("## Glossary")
    scope.write_text(f"{head}## Glossary\n\n{bullets}\n", encoding="utf-8")


def webapp_build_project(root, monkeypatch, *, built=True, checkout=True):
    from chitragupta.core import webapp_build

    app, frontend = root / "app", root / "frontend"
    (frontend / "src").mkdir(parents=True)
    if checkout:
        (frontend / "package.json").write_text("{}", encoding="utf-8")
    app.mkdir()
    if built:
        (app / "index.html").write_text("<!doctype html>", encoding="utf-8")
    monkeypatch.setattr(webapp_build, "APP_DIR", app)
    monkeypatch.setattr(webapp_build, "FRONTEND_DIR", frontend)
    return app, frontend


def codex_launcher(root, program):
    (root / ".codex").mkdir()
    hooks = {"PostToolUse": [{"hooks": [{"type": "command", "command": f"{program} x.py"}]}]}
    (root / ".codex" / "hooks.json").write_text(json.dumps({"hooks": hooks}), encoding="utf-8")


def make_init_source(tmp_path: Path) -> Path:
    src = tmp_path / "source"
    (src / ".claude" / "skills" / "survey-writer").mkdir(parents=True)
    (src / ".claude" / "skills" / "survey-writer" / "SKILL.md").write_text(
        "# survey", encoding="utf-8"
    )
    (src / ".claude" / "hooks").mkdir(parents=True)
    (src / ".claude" / "hooks" / "session_start_hook.py").write_text("# hook", encoding="utf-8")
    (src / ".claude" / "settings.json").write_text("{}", encoding="utf-8")
    (src / "docs").mkdir()
    (src / "docs" / "CLI.md").write_text("# CLI", encoding="utf-8")
    (src / "assets" / "style").mkdir(parents=True)
    (src / "assets" / "style" / "acronyms.toml").write_text("PDF = []", encoding="utf-8")
    (src / "assets" / "style" / "acronyms.toml.example").write_text(
        'DT = "Digital Twin"\n', encoding="utf-8"
    )
    (src / "AGENTS.md").write_text("agent guidance", encoding="utf-8")
    (src / "CLAUDE.md").write_text("router", encoding="utf-8")
    (src / "SOUL.md").write_text("why", encoding="utf-8")
    (src / "README.md").write_text("readme", encoding="utf-8")
    (src / "DOCKER.md").write_text("running with docker", encoding="utf-8")
    make_agent_trees(src)
    (src / "config.toml.example").write_text(
        '[bib]\npath = "papers/bibliography.bib"\n', encoding="utf-8"
    )
    return src


def make_agent_trees(src: Path) -> None:
    files = {
        ".codex/hooks.json": '{"hooks": {}}',
        ".agents/skills/survey-writer/SKILL.md": "# survey, Codex wording",
        ".opencode/skills/survey-writer-opencode/SKILL.md": "# survey, OpenCode wording",
        ".opencode/opencode.json": "{}",
        ".opencode/plugins/chitragupta-gate.js": "// p",
        ".opencode/chitragupta/gate.js": "// g",
    }
    for rel, text in files.items():
        (src / rel).parent.mkdir(parents=True, exist_ok=True)
        (src / rel).write_text(text, encoding="utf-8")


@pytest.fixture
def init_source(tmp_path, monkeypatch):
    from chitragupta.core import init

    src = make_init_source(tmp_path)
    monkeypatch.setattr(init, "SOURCE_ROOT", src)
    return src


class RecordedRun:
    def __init__(self, returncode=0):
        self.returncode = returncode
        self.calls = []

    def __call__(self, command, **kwargs):
        self.calls.append((command, kwargs))
        return self


LOOK_DESTS = (
    "Page  Destination                 Name\n"
    '   3 [ XYZ  103  609 null      ] "cgfig:figures/flow"\n'
)


@pytest.fixture
def looked_draft(isolated_config):
    path = content_draft(isolated_config, "drafts/rag/survey.md")
    (path.parent / "figures").mkdir()
    for name in ("flow", "stack"):
        (path.parent / "figures" / f"{name}.tex").write_text(
            "\\begin{tikzpicture}\\end{tikzpicture}"
        )
    path.write_text(
        "Text.\n\n<!-- figure: figures/flow -->\n\n<!-- figure: figures/stack -->\n\n"
        "<!-- figure: figures/absent -->\n",
        encoding="utf-8",
    )
    return path


def rendered(*parts: str) -> Path:
    return config.RENDERED_DIR.joinpath(*parts)


def fake_look(figure: Path, out_dir: Path | None = None):
    from chitragupta.core.figure._look import Look

    out = out_dir or rendered("rag", "figures")
    return Look(
        out / f"{figure.stem}.look.pdf",
        out / f"{figure.stem}.look.png",
        out / f"{figure.stem}.look.json",
        "wrote",
        431.0,
        180.0,
        452.97,
        (1804, 758),
    )


class Poppler:
    def __init__(self, dests=LOOK_DESTS, info_code=0, raster_code=0):
        self.dests, self.info_code, self.raster_code = dests, info_code, raster_code
        self.calls: list[list[str]] = []

    def __call__(self, cmd, **_kwargs):
        self.calls.append(cmd)
        if cmd[0] == "pdfinfo":
            return subprocess.CompletedProcess(cmd, self.info_code, stdout=self.dests, stderr="")
        if self.raster_code:
            return subprocess.CompletedProcess(
                cmd, self.raster_code, stdout="", stderr="bad page\n"
            )
        Path(f"{cmd[-1]}.png").write_bytes(png_bytes(2480, 3508))
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")


@pytest.fixture
def look_tools(monkeypatch):
    present = {"pdftoppm", "pdfinfo"}
    from chitragupta.core.figure import _look_draft

    monkeypatch.setattr(
        _look_draft.programs, "resolve_program", lambda n: n if n in present else None
    )
    monkeypatch.setattr(_look_draft.programs, "require_program", lambda n: n)
    monkeypatch.setattr(_look_draft, "look", fake_look)
    poppler = Poppler()
    monkeypatch.setattr(_look_draft, "_run", poppler)
    return present, poppler


@pytest.fixture
def plain_draft(isolated_config):
    path = content_draft(isolated_config, "drafts/plain.md")
    path.write_text("# Title\n\nNo citations here.\n", encoding="utf-8")
    return path


DIFF_OLD = (
    "# Twins\n\n"
    "## Background\n\nDigital twins mirror physical assets [@sample_dt_overview_2024].\n\n"
    "## Synchronisation\n\nClocks drift between the twin and the asset.\n"
)
DIFF_NEW = DIFF_OLD.replace(
    "Clocks drift between the twin and the asset.",
    "Clocks drift between the twin and its asset, and must be resynchronised "
    "[@sample_dt_sync_2023].",
)


def diff_draft(text=DIFF_OLD, name="survey.md"):
    path = content_draft(config, f"drafts/dt/{name}")
    path.write_text(text, encoding="utf-8")
    return path


def diff_review_dir():
    return config.REVIEW_DIR / "dt"


def seed_diff_keys(con):
    for key in ("sample_dt_overview_2024", "sample_dt_sync_2023"):
        add_citable(con, key)
    con.commit()


def snapshotted_draft(con, *, label=""):
    from chitragupta.core.draft.dossier import _versions

    seed_diff_keys(con)
    path = diff_draft()
    if label:
        _versions.take(path, trigger="manual", label=label)
    else:
        _versions.take(path, trigger="mark-revision", revision_label="tighten sync")
    path.write_text(DIFF_NEW, encoding="utf-8")
    return path


def fake_tex_render(calls):
    def render(input_path, output_format, output_dir, defer_citations, math_mapping_path):
        calls.append((input_path, output_format, output_dir, defer_citations, math_mapping_path))
        out = Path(output_dir)
        out.mkdir(parents=True, exist_ok=True)
        tex = out / "survey.tex"
        tex.write_text("\\documentclass{article}\n", encoding="utf-8")
        return tex

    return render


@pytest.fixture
def redlined(monkeypatch):
    from chitragupta.core.draft import render_output
    from chitragupta.core.draft.draft_diff import _redline

    monkeypatch.setattr(render_output, "render", fake_tex_render([]))

    def redline(old, new, report, out_dir, stem):
        events.note("[pandoc] a note")
        return out_dir / f"{stem}.diff.pdf"

    monkeypatch.setattr(_redline, "redline", redline)
    return diff_review_dir() / "survey.diff.pdf"


def refusing(exc):
    def refuse(*_args, **_kwargs):
        raise exc

    return refuse


FIGURE_CHECK_FIXTURES = REPO_ROOT / "tests" / "fixtures" / "figure" / "check"
ONE_PICTURE = "\\begin{tikzpicture}[cg]\n\\node[cgbox] (a) {A};\n\\end{tikzpicture}%\n"
ONE_TWIN = "+---+\n| A |\n+---+\n"
NARROW_FIGURE = (FIGURE_CHECK_FIXTURES / "narrow.tex").read_text(encoding="utf-8")
TIKZ_SCAFFOLDS = config.shipped("assets", "tikz")
FIGURE_PICTURE = (
    "\\usetikzlibrary{arrows.meta,positioning,fit,backgrounds,calc,shadows.blur}%\n"
    "\\begin{tikzpicture}[cg]\n"
    "  \\node[cgbox] (a) {\\cglab{Parse}{text out}};\n"
    "\\end{tikzpicture}%\n"
)

needs_poppler = pytest.mark.skipif(
    shutil.which("pdftoppm") is None or shutil.which("pdfinfo") is None,
    reason="needs poppler-utils (pdftoppm, pdfinfo)",
)


def png_bytes(width: int, height: int) -> bytes:
    return b"\x89PNG\r\n\x1a\n" + struct.pack(">I4sII", 13, b"IHDR", width, height)


def write_figure(path: Path, text: str) -> Path:
    path.write_bytes(text.encode("utf-8"))
    return path


def measured_figure(width=300.0, input_width=None, **fields):
    from chitragupta.core.review.figure_layout import BBOX_NAME, Drawn, FigureResult

    boxes = {"a": (0.0, 0.0, 10.0, 10.0), BBOX_NAME: (0.0, 0.0, width, 12.0)}
    fields.setdefault("declared", ["a"])
    fields.setdefault("drawn", Drawn())
    return FigureResult(
        path=Path("fig.tex"),
        boxes=boxes,
        input_width=width if input_width is None else input_width,
        **fields,
    )


class FakeTeX:
    def __init__(self, width=431.0, height=150.0, depth=30.0, failure=None):
        self.width, self.height, self.depth, self.failure = width, height, depth, failure
        self.calls: list[list[str]] = []

    def __call__(self, cmd, cwd=None, **_kwargs):
        self.calls.append(cmd)
        if Path(cmd[0]).name.startswith("lualatex"):
            if self.failure:
                return subprocess.CompletedProcess(cmd, 1, stdout=self.failure, stderr="")
            (Path(cwd) / "look.pdf").write_bytes(b"%PDF-fake")
            line = f"CGLOOK {self.width}pt {self.height}pt {self.depth}pt 452.9679pt\n"
            return subprocess.CompletedProcess(cmd, 0, stdout=line, stderr="")
        (Path(cwd) / f"{cmd[-1]}.png").write_bytes(png_bytes(1804, 758))
        return subprocess.CompletedProcess(cmd, 0, stdout="", stderr="")

    @property
    def compiles(self) -> int:
        return sum(Path(cmd[0]).name.startswith("lualatex") for cmd in self.calls)


@pytest.fixture
def fake_tex(monkeypatch):
    from chitragupta.core.figure import _look

    tex = FakeTeX()
    monkeypatch.setattr(_look, "_run", tex)
    monkeypatch.setattr(_look.programs, "require_program", lambda name: name)
    return tex


@pytest.fixture
def look_flow(isolated_config):
    path = config.DRAFTS_DIR / "rag" / "figures" / "flow.tex"
    path.parent.mkdir(parents=True)
    path.write_text(NARROW_FIGURE, encoding="utf-8")
    return path


@pytest.fixture(scope="module")
def house():
    from chitragupta.core import figure

    return figure.load_house()


@pytest.fixture
def with_twin(tmp_path, monkeypatch):
    from chitragupta.core.figure import _new

    directory = tmp_path / "scaffolds"
    directory.mkdir()
    (directory / "pipeline.tex").write_bytes((TIKZ_SCAFFOLDS / "pipeline.tex").read_bytes())
    (directory / "pipeline.txt").write_text("[ Parse ] --> [ Index ]\n", encoding="utf-8")
    monkeypatch.setattr(_new, "SCAFFOLD_DIR", directory)
    return directory


@pytest.fixture
def without_twin(tmp_path, monkeypatch):
    from chitragupta.core.figure import _new

    directory = tmp_path / "scaffolds"
    directory.mkdir()
    (directory / "zoned-spine.tex").write_bytes((TIKZ_SCAFFOLDS / "zoned-spine.tex").read_bytes())
    monkeypatch.setattr(_new, "SCAFFOLD_DIR", directory)
    return directory


@pytest.fixture
def scope_file(tmp_path, monkeypatch):
    from chitragupta.core.policy import scope

    path = tmp_path / "scope-0123456789abcdef"
    monkeypatch.setenv(scope.VARIABLE, str(path))
    return path


@pytest.fixture(scope="module")
def registry():
    from chitragupta.core import results
    from tests.cli._census import leaves

    leaves()
    return results.REGISTRY


def drafts_project(tmp_path):
    found = tmp_path / "project"
    (found / "content" / "drafts").mkdir(parents=True)
    return found


def jsonl_lines(state, name):
    path = state / name
    if not path.exists():
        return []
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines()]


def vale_json(paths: list) -> dict:
    result = subprocess.run(
        [
            "vale",
            f"--config={config.VALE_CONFIG_PATH}",
            "--output=JSON",
            "--no-exit",
            f"--filter={rule_filter(None)}",
            *map(str, paths),
        ],
        capture_output=True,
        text=True,
        check=True,
    )
    return json.loads(result.stdout or "{}")


LOOPING_TEX = (
    "\\documentclass{article}\n\\begin{document}\n\\loop\\iftrue\\repeat\n\\end{document}\n"
)


@pytest.fixture
def tex_launches(monkeypatch):
    from chitragupta.core import tex_engine

    real, seen = tex_engine.run, []

    def spy(program, args, **kwargs):
        seen.append((Path(program).name, list(args), kwargs))
        return real(program, args, **kwargs)

    monkeypatch.setattr(tex_engine, "run", spy)
    return seen


@pytest.fixture
def stand_in(tmp_path, monkeypatch):
    bin_dir = tmp_path / "stand-in-bin"
    bin_dir.mkdir()
    monkeypatch.setenv("PATH", f"{bin_dir}{os.pathsep}{os.environ.get('PATH', '')}")

    def install(name, body="import time\nwhile True:\n    time.sleep(1)\n"):
        path = bin_dir / name
        path.write_text(f"#!{sys.executable}\n{body}", encoding="utf-8")
        path.chmod(0o755)
        return str(path)

    return install
