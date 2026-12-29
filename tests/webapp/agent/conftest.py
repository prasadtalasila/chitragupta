import os

import pytest


@pytest.fixture
def exits(monkeypatch):
    found = []

    def fake_exit(code):
        found.append(code)
        raise SystemExit(code)

    monkeypatch.setattr(os, "_exit", fake_exit)
    return found
