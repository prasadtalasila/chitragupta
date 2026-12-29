import builtins

import pytest

from chitragupta.cli import config as entry
from chitragupta.cli.config import wizard
from chitragupta.core import settings
from chitragupta.core.settings import available
from tests.cli._same_dict import assert_same_dict


@pytest.fixture(name="project")
def fixture_project(tmp_path, monkeypatch):
    for setting in settings.SETTINGS:
        monkeypatch.delenv(setting.env, raising=False)
    monkeypatch.delenv("CONFIG_PATH", raising=False)
    root = tmp_path / "project"
    root.mkdir()
    (root / "config.toml").write_text("", encoding="utf-8")
    monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(root))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    monkeypatch.setattr(wizard, "interactive", lambda: True)
    monkeypatch.setattr(available, "missing", frozenset)
    return root


def answers(monkeypatch, *given):
    asked = []
    replies = iter(given)

    def fake():
        asked.append(None)
        reply = next(replies)
        if isinstance(reply, BaseException):
            raise reply
        return reply

    monkeypatch.setattr(builtins, "input", fake)
    return asked


def text(project):
    return (project / "config.toml").read_text(encoding="utf-8")


def test_enter_keeps_every_value_and_writes_nothing(project, monkeypatch, capsys):
    asked = answers(monkeypatch, "", "", "", "", "")
    assert entry.main(["wizard"]) == 0
    assert len(asked) == 5 and text(project) == ""
    assert "Nothing changed" in capsys.readouterr().out


def test_a_change_is_shown_and_saved_on_yes(project, monkeypatch, capsys):
    answers(monkeypatch, "", "", "", "", "docling", "y")
    assert entry.main(["wizard"]) == 0
    assert "parser.backend: pdftotext -> docling" in capsys.readouterr().err
    assert 'backend = "docling"' in text(project)


def test_no_writes_nothing(project, monkeypatch):
    answers(monkeypatch, "mine.bib", "", "", "", "", "n")
    assert entry.main(["wizard"]) == 0
    assert text(project) == ""


def test_a_bad_value_is_asked_again(project, monkeypatch, capsys):
    asked = answers(monkeypatch, "", "", "Not An Id", "me", "", "", "y")
    assert entry.main(["wizard"]) == 0
    said = capsys.readouterr().err
    assert len(asked) == 7 and said.count("author.id [person]") == 2
    assert "author.id must be" in said


@pytest.mark.parametrize("stop", [EOFError(), KeyboardInterrupt()])
def test_stopping_writes_nothing(project, monkeypatch, capsys, stop):
    answers(monkeypatch, "mine.bib", stop)
    assert entry.main(["wizard"]) == 0
    assert text(project) == ""
    assert "Nothing was written" in capsys.readouterr().err


def test_without_a_terminal_it_names_config_set(project, monkeypatch, capsys):
    monkeypatch.setattr(wizard, "interactive", lambda: False)
    assert entry.main(["wizard"]) == 1
    assert "config set" in capsys.readouterr().err


def test_the_wizard_text_is_rendered_from_its_document(project, monkeypatch, capsys):
    answers(monkeypatch, *[""] * 10)
    assert_same_dict("config wizard", [], capsys)


def test_the_wizard_does_not_offer_what_is_not_installed(project, monkeypatch, capsys):
    monkeypatch.setattr(available, "missing", lambda: frozenset({"docling"}))
    answers(monkeypatch, "", "", "", "", "docling", "")
    assert entry.main(["wizard"]) == 0
    said = capsys.readouterr().err
    assert "one of: pdftotext\n" in said and "not installed" in said
    assert text(project) == ""
