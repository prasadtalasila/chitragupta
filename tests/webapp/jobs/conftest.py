import os
import signal
import sys

import pytest

from chitragupta.core import config
from tests.conftest import _IS_COVERAGE_BOOTSTRAP
from tests.webapp.jobs import kit


@pytest.fixture(autouse=True)
def _no_coverage_in_the_child(monkeypatch):
    for name in [name for name in os.environ if _IS_COVERAGE_BOOTSTRAP(name)]:
        monkeypatch.delenv(name)


@pytest.fixture(autouse=True)
def _sigint_caught():
    if sys.platform == "win32":
        yield
        return
    previous = signal.signal(signal.SIGINT, signal.default_int_handler)
    yield
    signal.signal(signal.SIGINT, previous)


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = kit.project(tmp_path / "project")
    monkeypatch.setattr(config, "PROJECT_ROOT", root)
    monkeypatch.chdir(root)
    return root
