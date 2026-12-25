"""Imports nothing from FastAPI or uvicorn at module level: the CLI imports this."""

import asyncio
import importlib.util
import os
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import TYPE_CHECKING

from chitragupta.core import agent_layout, config, tex_engine, webapp_build, webapp_runtime
from chitragupta.core.policy import guard
from chitragupta.core.refusals import Refusal, WriteScopeRefused
from chitragupta.core.runlock import AlreadyRunning, pipeline_lock
from chitragupta.webapp import _launch
from chitragupta.webapp.agent import harness
from chitragupta.core.progname import prog_for_command

if TYPE_CHECKING:
    from chitragupta.webapp.agent.codex_home import Home
    from chitragupta.webapp.agent.scope_files import ScopeDirectory, ScopeFile
    from chitragupta.webapp.agent.sessions import Sessions

EXIT_REFUSED = 2
REQUIRED_MODULES = ("fastapi", "uvicorn")
INSTALL_HINT = "pip install --force-reinstall chitragupta-cli"


@dataclass(frozen=True)
class Agent:
    root: Path
    harness: harness.Harness
    codex_home: "Home | None" = None


def missing_extra() -> list[str]:
    return [name for name in REQUIRED_MODULES if importlib.util.find_spec(name) is None]


def _refuse(message: str, code: int = EXIT_REFUSED) -> int:
    print(f"{prog_for_command('webapp')}: {message}", file=sys.stderr)
    return code


def serve(*, port: int, open_browser: bool, agent: str | None = None) -> int:
    try:
        guard.refuse_always("webapp")
    except WriteScopeRefused as exc:
        return _refuse(str(exc), exc.exit_code)
    root = config.discover_project_root()
    if root is None:
        return _refuse("not inside a chitragupta project (no config.toml); run 'chitragupta init'")
    # Early, so a running server is named before any agent is resolved;
    # the lock `_run` takes still decides a race.
    if webapp_runtime.serving(webapp_runtime.folder(root)) is not None:
        return _already_running(webapp_runtime.folder(root))
    missing = missing_extra()
    if missing:
        return _refuse(f"this install is missing {', '.join(missing)}; {INSTALL_HINT}")
    app_dir = webapp_build.APP_DIR
    problem = webapp_build.missing_build_message(app_dir)
    if problem:
        return _refuse(problem)
    try:
        chosen = harness.resolve(root, agent)
        home = _codex_home(root) if chosen.name == "codex" else None
    except Refusal as exc:
        return _refuse(str(exc), exc.exit_code)
    return _run(port, open_browser, app_dir, Agent(root, chosen, home))


def _codex_home(root: Path) -> "Home":
    from chitragupta.webapp.agent import codex_home

    return codex_home.prepare(root)


def _already_running(directory) -> int:
    port = _launch.read_server_port(directory)
    if port is None:
        return _refuse("another webapp is starting in this project; try again in a moment")
    return _refuse(
        f"already running on port {port} for this project; use the URL printed in its terminal"
    )


def _run(port, open_browser, app_dir, agent: Agent) -> int:
    # Its own lock, never the corpus writer lock, so `corpus sync` still runs.
    _launch.remove_legacy_files(config.CONTENT_DIR)
    directory = _launch.runtime_dir(agent.root)
    try:
        with pipeline_lock(_launch.private_lock(directory), retry=True):
            return _serve_locked(port, open_browser, directory, app_dir, agent)
    except AlreadyRunning:
        return _already_running(directory)


def _serve_locked(requested_port, open_browser, directory, app_dir, agent) -> int:
    from chitragupta.webapp import _server

    try:
        sock = _server.bind_socket(requested_port)
    except _server.PortUnavailable as exc:
        return _refuse(f"{exc.strerror}; choose another --port, or leave it out")
    port = sock.getsockname()[1]
    token = _launch.new_token()
    url = _launch.launch_url(port, token)
    # Before any runtime file exists, so a stop signal at any point still cleans up.
    previous = _server.catch_stop_signals()
    scopes = None
    try:
        _launch.write_server_file(directory, port, os.getpid())
        page = _launch.write_open_file(directory, url)
        scopes = _scope_directory()
        print(
            f"chitragupta webapp: {url}\nAgent: {agent.harness.title}.\nStop it with Ctrl-C.",
            flush=True,
        )
        opener = None if not open_browser else (lambda: _launch.open_browser(page))
        _serve_agent(sock, port, token, app_dir, opener, _agent_sessions(agent, scopes))
    except KeyboardInterrupt:
        pass
    finally:
        _server.restore_signals(previous)
        sock.close()
        if scopes is not None:
            scopes.remove()
        _launch.remove_runtime_files(directory)
    print("Thank you for using Chitragupta, Bye for now", flush=True)
    return 0


def _serve_agent(sock, port, token, app_dir, opener, sessions) -> None:
    from chitragupta.webapp import _server
    from chitragupta.webapp._app import build_app

    app = build_app(port=port, token=token, static_dir=app_dir, sessions=sessions)
    jobs = app.app.state.jobs
    try:
        stopping = [sessions.stop_all, jobs.stop_all, _stop_renders]
        _server.serve(app, sock, on_started=opener, on_stopping=stopping)
    finally:
        # Any process the stopping callbacks did not end, such as after a forced exit, which skips
        # the lifespan's own close of the slow lanes.
        app.app.state.spares.close()
        app.app.state.searcher.close()
        sessions.kill_all()
        jobs.kill_all()


async def _stop_renders() -> None:
    # Before uvicorn waits on the request: a core-thread render's pandoc is in a session of its own,
    # which the stop signal never reaches.
    await asyncio.to_thread(tex_engine.stop_running)


def _scope_directory() -> "ScopeDirectory":
    from chitragupta.webapp.agent import scope_files

    return scope_files.ScopeDirectory()


def _agent_sessions(agent: Agent, scopes: "ScopeDirectory") -> "Sessions":
    from chitragupta.webapp.agent import claude, sessions

    if agent.codex_home is not None:
        return _codex_sessions(agent, agent.codex_home, scopes)
    if agent.harness.name == "opencode":
        return _opencode_sessions(agent, scopes)

    settings = claude.write_settings(scopes.path)

    def spawn(scope_file: "ScopeFile") -> claude.ClaudeAdapter:
        return claude.ClaudeAdapter(
            agent.harness.program, cwd=agent.root, settings=settings, scope_file=scope_file.path
        )

    return sessions.Sessions(spawn, scopes, agent_layout.layout(agent.root, scopes.path))


def _codex_sessions(agent: Agent, home: "Home", scopes: "ScopeDirectory") -> "Sessions":
    from chitragupta.webapp.agent import codex, codex_home, sessions

    def spawn(scope_file: "ScopeFile") -> codex.CodexAdapter:
        return codex.CodexAdapter(
            agent.harness.program, cwd=agent.root, home=home.path, scope_file=scope_file.path
        )

    layout = agent_layout.layout(agent.root, scopes.path, home.path)
    return sessions.Sessions(spawn, scopes, layout, on_stop=lambda: codex_home.settle(home))


def _opencode_sessions(agent: Agent, scopes: "ScopeDirectory") -> "Sessions":
    from chitragupta.webapp.agent import opencode, opencode_home, sessions

    home = opencode_home.prepare()
    layout = agent_layout.layout(agent.root, scopes.path, opencode_home=home.path)

    def spawn(scope_file: "ScopeFile") -> opencode.OpenCodeAdapter:
        return opencode.OpenCodeAdapter(
            agent.harness.program, cwd=agent.root, scope_file=scope_file.path, layout=layout
        )

    return sessions.Sessions(spawn, scopes, layout, on_stop=lambda: opencode_home.settle(home))
