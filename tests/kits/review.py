import importlib

import pytest

from chitragupta.core import config, events
from tests.conftest import add_citable, content_draft


def agenda_item_dict(id_, cls="prose", unattended=True, summary="a finding") -> dict:
    return {
        "id": id_,
        "class": cls,
        "section": None,
        "citekey": None,
        "line": None,
        "unattended": unattended,
        "summary": summary,
        "detail": {},
    }


class AidStub:
    def __init__(self, aid: str, real=None):
        self.calls: list[dict] = []
        self.aid = aid
        self.real = real
        self.chatter = ""
        self.returncode = 0
        self.writes = True
        self.raises: BaseException | None = None
        self.payload: dict = {"findings": []}

    def __call__(self, draft, **options):
        from chitragupta.core import review
        from chitragupta.core.review import _aids

        self.calls.append(options)
        if self.chatter:
            review.show({"aid": self.aid, "chatter": self.chatter})
            events.emit(events.Notice(kind="notice", channel="report", text=self.chatter))
        if self.writes:
            review.write_json(draft, self.aid, self.payload)
        if self.returncode:
            raise _aids.NOT_RUN[self.aid](f"{self.aid} not run", exit_code=self.returncode)
        if self.raises is not None:
            raise self.raises
        return {}


def patch_aid_builder(monkeypatch, aid, build):
    from chitragupta.core.review import _aids

    module, _, name = _aids.BUILDERS[aid].partition(":")
    monkeypatch.setattr(importlib.import_module(module), name, build)


@pytest.fixture
def aid_stubs(monkeypatch):
    from chitragupta.core.review import _aids
    from chitragupta.core.review.agenda._sources import AID_NAMES

    stubs = {name: AidStub(name, _aids.builder(name)) for name in AID_NAMES}
    for name, stub in stubs.items():
        patch_aid_builder(monkeypatch, name, stub)
    return stubs


@pytest.fixture
def fixture_repo(tmp_path, monkeypatch):
    monkeypatch.setattr(config, "BIB_FILE_PATH", tmp_path / "bibliography.bib")
    monkeypatch.setattr(config, "PARSED_DIR", tmp_path / "content" / "parsed")
    monkeypatch.setattr(config, "LEDGER_PATH", tmp_path / "content" / "ledger.sqlite")
    return tmp_path


@pytest.fixture
def spelling_corrected(ledger_con, monkeypatch):
    add_citable(ledger_con, "a2024", title="Structural Health Monitoring")
    add_citable(ledger_con, "b2024", title="Structural Models")
    monkeypatch.setattr(config, "SPELLING_CORRECTION", True)


def agenda_draft(cfg, monkeypatch):
    from chitragupta.core.review import agenda

    draft = content_draft(cfg, "drafts/t/survey.md")
    draft.write_text("# Survey\n\nSome prose here.\n", encoding="utf-8")
    monkeypatch.setattr(
        agenda._sources.style_check,
        "check",
        lambda d, override=None, propose=True: {"findings": [], "vale_error": None},
    )
    return draft
