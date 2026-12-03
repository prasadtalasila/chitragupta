import asyncio
import contextlib
import json
import sys
from dataclasses import dataclass
from pathlib import Path

import httpx

from chitragupta.core import webapp_runtime
from chitragupta.core.policy.actions import Layout
from chitragupta.webapp._app import build_app
from chitragupta.webapp.agent import claude, codex, codex_home
from chitragupta.webapp.agent.scope_files import ScopeDirectory
from chitragupta.webapp.agent.sessions import Sessions
from tests.document_schemas import mismatch
from tests.webapp.agent.streaming import WAIT, Clock, Events, StreamingTransport

FAKE = Path(__file__).with_name("fake_claude.py")
FAKE_CODEX = Path(__file__).with_name("fake_codex.py")
PORT = 8123
TOKEN = "t" * 43
HEADERS = {"Authorization": f"Bearer {TOKEN}", "Origin": f"http://127.0.0.1:{PORT}"}
TAB = "tab-1"


@dataclass
class Agent:
    root: Path
    state: Path
    scopes: ScopeDirectory
    sessions: Sessions
    clock: Clock
    app: object

    def runs(self):
        lines = (self.state / "runs.jsonl").read_text(encoding="utf-8").splitlines()
        return [json.loads(line) for line in lines]


def _codex_spawn(tmp_path, root, state, monkeypatch, program):
    monkeypatch.setenv("FAKE_CODEX_STATE", str(state))
    monkeypatch.delenv("FAKE_CODEX_SETUP", raising=False)
    home = tmp_path / "codex-home-0123456789abcdef"
    home.mkdir(exist_ok=True)
    (home / "config.toml").write_text(codex_home.dumps(codex_home.FIXED), encoding="utf-8")

    def spawn(scope_file):
        return codex.CodexAdapter(
            program or (sys.executable, str(FAKE_CODEX)),
            cwd=root,
            home=home,
            scope_file=scope_file.path,
        )

    return spawn, home


def make_agent(tmp_path, root, app_dir, monkeypatch, *, program=None, harness="claude"):
    state = tmp_path / "state"
    state.mkdir(exist_ok=True)
    monkeypatch.setenv("FAKE_CLAUDE_STATE", str(state))
    scopes = ScopeDirectory(tmp_path)
    settings = claude.write_settings(scopes.path)
    home = None

    def spawn(scope_file):
        return claude.ClaudeAdapter(
            program or (sys.executable, str(FAKE)),
            cwd=root,
            settings=settings,
            scope_file=scope_file.path,
        )

    if harness == "codex":
        spawn, home = _codex_spawn(tmp_path, root, state, monkeypatch, program)
    layout = Layout(
        root=root,
        content=root / "content",
        papers=root / "papers",
        bib=root / "papers" / "bibliography.bib",
        ledger=root / "content" / "ledger.sqlite",
        scope_dir=scopes.path,
        drafts=root / "content" / "drafts",
        dossiers=root / "content" / "dossiers",
        rendered=root / "content" / "rendered",
        review=root / "content" / "review",
        runtime_dir=webapp_runtime.folder(root),
        codex_home=home,
    )
    clock = Clock()
    sessions = Sessions(spawn, scopes, layout, sleep=clock.sleep)
    app = build_app(port=PORT, token=TOKEN, static_dir=app_dir, sessions=sessions)
    return Agent(root, state, scopes, sessions, clock, app)


@contextlib.asynccontextmanager
async def served(agent):
    transport = StreamingTransport(agent.app)
    base = f"http://127.0.0.1:{PORT}"
    async with httpx.AsyncClient(transport=transport, base_url=base, headers=HEADERS) as client:
        try:
            yield client
        finally:
            await agent.sessions.stop_all()


@contextlib.asynccontextmanager
async def opened(client, tab=TAB, **body):
    async with client.stream("POST", "/api/agent/session", json={"tab": tab, **body}) as response:
        assert response.status_code == 200
        assert response.headers["content-type"].startswith("text/event-stream")
        yield Events(response)


def steps(*items):
    return json.dumps(list(items))


def bash(line, **extra):
    return {"tool": "Bash", "input": {"command": line, "description": "d"}, **extra}


async def prompt(client, text, tab=TAB):
    reply = await client.post("/api/agent/prompt", json={"tab": tab, "text": text})
    assert reply.status_code != 202 or mismatch(reply.json(), "api agent-prompt") is None
    return reply


async def answer(client, request, verdict, tab=TAB):
    body = {"tab": tab, "request": request, "answer": verdict}
    reply = await client.post("/api/agent/approval", json=body)
    assert reply.status_code != 200 or mismatch(reply.json(), "api agent-approval") is None
    return reply


def turn_end(event):
    return event["kind"] == "turn_end"


def kinds(events):
    return [event["kind"] for event in events]


def texts(events):
    return "".join(event["delta"] for event in events if event["kind"] == "text")


async def eventually(check):
    async with asyncio.timeout(WAIT):
        while not check():
            await asyncio.sleep(0.02)


async def expire(agent):
    await eventually(lambda: agent.clock._waiting)
    agent.clock.advance(30)
