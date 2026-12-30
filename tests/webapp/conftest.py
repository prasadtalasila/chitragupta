import asyncio
import contextlib
import dataclasses
import httpx
import shutil
import threading

import pytest
from fastapi.testclient import TestClient

from chitragupta.core import config
from chitragupta.core.agent_layout import layout
from chitragupta.webapp import _executor, _spare
from chitragupta.webapp._app import build_app
from chitragupta.webapp._routes import legacy_reads
from chitragupta.webapp.agent import _codex_shell, claude
from chitragupta.webapp.agent.scope_files import ScopeDirectory
from chitragupta.webapp.agent.sessions import Sessions
from tests.conftest import REPO_ROOT
from tests.kits.corpus import citations_corpus, citations_unsynced
from tests.webapp._papers import KEYS, write

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
MEASURED_SHELLS = frozenset({"/bin/zsh", "/usr/bin/bash"})

PORT = 8123
TOKEN = "t" * 43
AUTH = {"Authorization": f"Bearer {TOKEN}"}

INDEX = (
    '<!doctype html>\n<meta charset="utf-8">\n'
    '<meta name="csp-nonce" content="__CSP_NONCE__">\n<title>t</title>\n<div id="app"></div>\n'
)


def posting_client(app):
    base = f"http://127.0.0.1:{PORT}"
    transport = httpx.ASGITransport(app=app)
    return httpx.AsyncClient(transport=transport, base_url=base, headers={**AUTH, "Origin": base})


async def in_flight(app, path):
    while not any(key.startswith(path + "{") for key in app.state.writing):
        await asyncio.sleep(0.02)


def make_app_dir(directory):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "index.html").write_text(INDEX, encoding="utf-8")
    return directory


@pytest.fixture
def app_dir(tmp_path):
    return make_app_dir(tmp_path / "app")


@pytest.fixture
def root(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path)
    for name, folder in (("RENDERED_DIR", "rendered"), ("REVIEW_DIR", "review")):
        monkeypatch.setattr(config, name, tmp_path / "content" / folder)
    monkeypatch.setattr(config, "DOSSIERS_DIR", tmp_path / "content" / "dossiers")
    monkeypatch.chdir(tmp_path)
    return tmp_path


@pytest.fixture
def sample_root(tmp_path, monkeypatch):
    found = tmp_path / "sample"
    shutil.copytree(SAMPLE, found)
    monkeypatch.setattr(config, "DRAFTS_DIR", found / "content" / "drafts")
    monkeypatch.setattr(config, "SPECS_DIR", found / "content" / "specs")
    return found


def _no_spawn(scope_file):
    raise AssertionError(f"no agent was expected to start ({scope_file.path})")


def idle_sessions(base):
    scopes = ScopeDirectory(base)
    return Sessions(_no_spawn, scopes, layout(base, scopes.path))


@pytest.fixture
def sessions(tmp_path):
    return idle_sessions(tmp_path)


@pytest.fixture(autouse=True)
def _no_agent_outlives_its_test(monkeypatch):
    spawned = []
    spawn = asyncio.create_subprocess_exec

    async def recorded(*args, **kwargs):
        process = await spawn(*args, **kwargs)
        spawned.append(process)
        return process

    monkeypatch.setattr(claude.asyncio, "create_subprocess_exec", recorded)
    yield
    for process in spawned:
        if process.returncode is None:
            with contextlib.suppress(ProcessLookupError):
                process.kill()


@pytest.fixture(autouse=True)
def _measured_login_shells(monkeypatch):
    monkeypatch.setattr(_codex_shell, "trusted", MEASURED_SHELLS.__contains__)


@pytest.fixture
def client(app_dir, sessions):
    app = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    with TestClient(app, base_url=f"http://127.0.0.1:{PORT}") as found:
        yield found


@pytest.fixture
def no_core_call(monkeypatch):
    async def never(*args, **kwargs):
        raise AssertionError(f"the core ran: {args!r} {kwargs!r}")

    monkeypatch.setattr(_executor, "call", never)
    monkeypatch.setattr(_spare, "call", never)


@pytest.fixture
def legacy_threads(app_dir, sessions, monkeypatch):
    seen = []

    def recorded(**_kwargs):
        seen.append(threading.current_thread().name)
        return {}

    routes = tuple(dataclasses.replace(r, builder=recorded) for r in legacy_reads.ROUTES)
    monkeypatch.setattr(legacy_reads, "ROUTES", routes)
    app = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    with TestClient(app, base_url=f"http://127.0.0.1:{PORT}") as found:
        yield found, seen


# The sample project's content and its five papers.
@pytest.fixture
def project(isolated_config, monkeypatch, tmp_path):
    shutil.copyfile(REPO_ROOT / "config.toml", tmp_path / "config.toml")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path.resolve())
    monkeypatch.setattr(config, "ACRONYMS_PATH", config.CONTENT_DIR / "acronyms.toml")
    monkeypatch.chdir(tmp_path)
    for name in ("drafts", "dossiers", "review", "rendered", "specs"):
        shutil.copytree(SAMPLE / "content" / name, config.CONTENT_DIR / name)
    write(KEYS)
    return tmp_path


@pytest.fixture
def gates(tmp_path):
    folder = tmp_path / "gates"
    folder.mkdir()
    return folder
