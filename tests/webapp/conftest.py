import faulthandler
import sys

import pytest

from chitragupta.webapp.agent.scope_files import ScopeDirectory
from chitragupta.webapp.agent.sessions import Sessions, layout

INDEX = '<!doctype html>\n<meta charset="utf-8">\n<title>t</title>\n<div id="app"></div>\n'


def make_app_dir(directory):
    directory.mkdir(parents=True, exist_ok=True)
    (directory / "index.html").write_text(INDEX, encoding="utf-8")
    return directory


@pytest.fixture
def app_dir(tmp_path):
    return make_app_dir(tmp_path / "app")


def _no_spawn(scope_file):
    raise AssertionError(f"no agent was expected to start ({scope_file.path})")


def idle_sessions(base):
    scopes = ScopeDirectory(base)
    return Sessions(_no_spawn, scopes, layout(base, scopes.path))


@pytest.fixture
def sessions(tmp_path):
    return idle_sessions(tmp_path)


@pytest.fixture(autouse=True)
def _windows_hang_probe():
    if sys.platform != "win32":
        yield
        return
    faulthandler.dump_traceback_later(90, exit=True)
    yield
    faulthandler.cancel_dump_traceback_later()
