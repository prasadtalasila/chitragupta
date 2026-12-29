import sys

import pytest

from chitragupta.core import config
from tests.kits.install import init_source
from tests.kits.book import fresh_book


@pytest.fixture
def install_msvcrt(monkeypatch):
    def install(fake):
        monkeypatch.setattr(sys, "platform", "win32")
        monkeypatch.setitem(sys.modules, "msvcrt", fake)
        return fake

    return install


@pytest.fixture
def journal_project(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    config.CONTENT_DIR.mkdir()
    return config.CONTENT_DIR


@pytest.fixture
def journal_files(journal_project):
    folder = journal_project / "drafts" / "t"
    folder.mkdir(parents=True)
    for name, body in (("a.md", b"old a"), ("b.md", b"old b"), ("gone.md", b"doomed")):
        (folder / name).write_bytes(body)
    return folder
