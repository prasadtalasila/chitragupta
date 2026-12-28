import shutil

import pytest
from _parity_project import build, point
from _parity_run import BASE, app_for, record
from fastapi.testclient import TestClient

from tests.fixed_day import fix_every_day


@pytest.fixture(autouse=True)
def _one_day(monkeypatch):
    fix_every_day(monkeypatch)


@pytest.fixture(scope="session")
def synced_sample(tmp_path_factory):
    with pytest.MonkeyPatch.context() as monkeypatch:
        return build(tmp_path_factory.mktemp("parity") / "sample", monkeypatch)


@pytest.fixture
def project(synced_sample, tmp_path, monkeypatch):
    root = tmp_path / "project"
    shutil.copytree(synced_sample, root, symlinks=True)
    point(monkeypatch, root)
    return root


@pytest.fixture
def recorder(monkeypatch):
    return record(monkeypatch)


@pytest.fixture
def client(project, recorder, tmp_path):
    with TestClient(app_for(tmp_path), base_url=BASE) as found:
        yield found
