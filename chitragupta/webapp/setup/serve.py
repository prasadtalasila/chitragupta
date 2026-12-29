"""Starts the setup server, under the webapp's own lock and runtime files. Imports nothing from
FastAPI or uvicorn at module level: the CLI imports this.
"""

import functools
import os
import sys
from pathlib import Path

from chitragupta.core import webapp_build, webapp_runtime
from chitragupta.core.policy import guard
from chitragupta.core.progname import prog_for_command
from chitragupta.core.project_root import discover_setup_root
from chitragupta.core.refusals import Refusal, WriteScopeRefused
from chitragupta.core.runlock import AlreadyRunning, pipeline_lock
from chitragupta.core.settings import file
from chitragupta.webapp import _launch

EXIT_REFUSED = 2
# Written by the first save, so a second run has to ask for it with --reconfigure.
MARKER = "setup.done"


def _refuse(message: str, code: int = EXIT_REFUSED) -> int:
    print(f"{prog_for_command('webapp')}: {message}", file=sys.stderr)
    return code


def _set_up_before(root: Path) -> bool:
    content = os.environ.get("CONTENT_DIR") or str(file.read(root).values["content.dir"])
    marker = webapp_runtime.folder(root) / MARKER
    return marker.is_file() or (root / content / "ledger.sqlite").is_file()


def _problem(root: Path, reconfigure: bool) -> str | None:
    if "CONFIG_PATH" in os.environ:
        return "CONFIG_PATH names another config file; unset it, or edit that file by hand"
    if webapp_runtime.serving(webapp_runtime.folder(root)) is not None:
        return "the webapp is already running in this project; stop it first"
    if not (webapp_build.APP_DIR / "setup.html").is_file():
        return webapp_build.missing_build_message(webapp_build.APP_DIR) or (
            "the built webapp has no setup page; it must be built again"
        )
    # Read whether or not it is needed below: an unreadable file is refused either way.
    file.read(root)
    if not reconfigure and _set_up_before(root):
        return "this project is already set up; add --reconfigure to change it"
    return None


def finish(folder: Path) -> None:
    from chitragupta.webapp import _server

    _launch.write_private(folder / MARKER, "")
    _server.request_stop()


def serve(*, port: int, open_browser: bool, reconfigure: bool) -> int:
    try:
        guard.refuse_always("webapp")
        root = discover_setup_root()
        if root is None:
            return _refuse("not inside a chitragupta project; run 'chitragupta init'")
        problem = _problem(root, reconfigure)
    except WriteScopeRefused as exc:
        return _refuse(str(exc), exc.exit_code)
    except Refusal as exc:
        return _refuse(str(exc))
    if problem:
        return _refuse(problem)
    directory = _launch.runtime_dir(root)
    try:
        with pipeline_lock(_launch.private_lock(directory), retry=True):
            return _serve_locked(port, open_browser, directory, root)
    except AlreadyRunning:
        return _refuse("the webapp is already running in this project; stop it first")


def _serve_locked(requested: int, open_browser: bool, directory: Path, root: Path) -> int:
    from chitragupta.webapp import _server
    from chitragupta.webapp.setup.app import build_setup_app

    try:
        sock = _server.bind_socket(requested)
    except _server.PortUnavailable as exc:
        return _refuse(f"{exc.strerror}; choose another --port, or leave it out")
    port = sock.getsockname()[1]
    token = _launch.new_token()
    url = _launch.launch_url(port, token)
    previous = _server.catch_stop_signals()
    try:
        _launch.write_server_file(directory, port, os.getpid())
        page = _launch.write_open_file(directory, url)
        app = build_setup_app(
            port=port,
            token=token,
            static_dir=webapp_build.APP_DIR,
            root=root,
            done=functools.partial(finish, directory),
        )
        said = f"chitragupta webapp setup: {url}\nIt stops after you save, or with Ctrl-C."
        print(said, flush=True)
        opener = None if not open_browser else (lambda: _launch.open_browser(page))
        _server.serve(app, sock, on_started=opener)
    except KeyboardInterrupt:
        pass
    finally:
        _server.restore_signals(previous)
        sock.close()
        _launch.remove_runtime_files(directory)
    return 0
