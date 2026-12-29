import multiprocessing
import os
import shutil
import subprocess
import sys
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core import events
from chitragupta.core import programs
from chitragupta.core.corpus import ledger
from tests import content_guard, timeouts
from tests._ledger_items import add_item as add_item
from tests._ledger_items import parsed_file
from tests._ledger_items import plant_sidecar as plant_sidecar
from tests.substitutes import discover_models

pytest.register_assert_rewrite("tests.kits")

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
    from chitragupta.core.corpus.retrieval import (
        cache as retrieval_cache,
        spelling as retrieval_spelling,
    )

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
            "reached a real discover model: give it a fake with tests.substitutes.discover_models",
            pytrace=False,
        )

    discover_models(monkeypatch, embedder=refuse, cross_encoder=refuse)


@pytest.fixture
def isolated_config(tmp_path, monkeypatch):
    content_dir = tmp_path / "content"

    for name, place in config.content_paths().items():
        monkeypatch.setattr(config, name, content_dir / place)

    monkeypatch.setattr(config, "BIB_FILE_PATH", tmp_path / "bibliography.bib")
    monkeypatch.setattr(config, "CITATION_NETWORK_PATH", tmp_path / "citation-network.gexf")
    monkeypatch.setattr(config, "LOGS_DIR", tmp_path / "logs")
    for name, value in {
        "KEYWORDS_PATH": content_dir / "keywords.toml",  # config.toml may put it anywhere
        "ACRONYMS_PATH": content_dir / "acronyms.toml",  # config.toml may put it anywhere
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
def emitted():
    found = []
    with events.sink(found.append):
        yield found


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


def reported(found, channel="report") -> str:
    return "".join(
        f"{event['text']}\n"
        for event in found
        if event["kind"] == "notice" and event["channel"] == channel
    )


def synced(**options) -> int:
    from chitragupta.core.corpus.sync import build_sync, sync_verdict

    return sync_verdict(build_sync(**options))


def write_preferences(text: str) -> None:
    config.PREFERENCES_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.PREFERENCES_PATH.write_text(text, encoding="utf-8")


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


needs_tikz = pytest.mark.skipif(
    not (lualatex_available and tikz_available), reason="needs lualatex with tikz.sty"
)


def fake(directory: Path, name: str, body: str) -> Path:
    path = directory / name
    path.write_text(f"#!/bin/sh\n{body}\n", encoding="utf-8")
    path.chmod(0o755)
    return path


needs_poppler = pytest.mark.skipif(
    shutil.which("pdftoppm") is None or shutil.which("pdfinfo") is None,
    reason="needs poppler-utils (pdftoppm, pdfinfo)",
)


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
