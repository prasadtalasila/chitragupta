import sys

import pytest


@pytest.fixture
def install_msvcrt(monkeypatch):
    def install(fake):
        monkeypatch.setattr(sys, "platform", "win32")
        monkeypatch.setitem(sys.modules, "msvcrt", fake)
        return fake

    return install
