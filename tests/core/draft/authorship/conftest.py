import pytest

from chitragupta.core import events


@pytest.fixture
def notes(monkeypatch):
    found = []
    monkeypatch.setattr(events, "note", found.append)
    return found
