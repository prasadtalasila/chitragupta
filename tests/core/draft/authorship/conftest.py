import pytest

from chitragupta.core import events


@pytest.fixture
def notes(monkeypatch):
    found = []

    def keep(text):
        if not text.startswith("What was here of "):
            found.append(text)

    monkeypatch.setattr(events, "note", keep)
    return found
