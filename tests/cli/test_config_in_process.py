import builtins

import pytest

from chitragupta.cli import config as entry
from chitragupta.cli.config import setting, wizard
from chitragupta.core import project_root, settings, webapp_runtime
from chitragupta.core.runlock import pipeline_lock
from chitragupta.core.settings import available, checks, file, values


@pytest.fixture(name="project")
def fixture_project(tmp_path, monkeypatch):
    for one in settings.SETTINGS:
        monkeypatch.delenv(one.env, raising=False)
    monkeypatch.delenv("CONFIG_PATH", raising=False)
    monkeypatch.setattr(available, "missing", frozenset)
    root = tmp_path / "project"
    root.mkdir()
    (root / "config.toml").write_text("", encoding="utf-8")
    monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(root))
    monkeypatch.setenv("XDG_STATE_HOME", str(tmp_path / "state"))
    return root


def at_a_terminal(monkeypatch, reply):
    monkeypatch.setattr("sys.stdin.isatty", lambda: True, raising=False)
    monkeypatch.setattr("sys.stdout.isatty", lambda: True, raising=False)

    def answer(prompt=""):
        if isinstance(reply, BaseException):
            raise reply
        return reply

    monkeypatch.setattr(builtins, "input", answer)


REVIEW = checks.Review((checks.Change("bib.path", "a", "b"),), {}, (), {})


@pytest.mark.parametrize(
    "reply,saved", [("y", True), ("no", False), (EOFError(), False), (KeyboardInterrupt(), False)]
)
def test_set_asks_at_a_terminal(monkeypatch, capsys, reply, saved):
    at_a_terminal(monkeypatch, reply)
    assert setting.confirm(REVIEW) is saved
    assert "bib.path: a -> b" in capsys.readouterr().err


def test_the_wizard_needs_both_ends_of_a_terminal(monkeypatch):
    at_a_terminal(monkeypatch, "")
    assert wizard.interactive() is True


def test_set_with_an_odd_number_of_words_is_a_usage_error(project, capsys):
    assert entry.main(["set", "bib.path"]) == 2
    assert "give each key a value" in capsys.readouterr().err


def test_get_says_what_a_setting_needs_and_what_overrides_it(project, monkeypatch, capsys):
    monkeypatch.setattr(available, "missing", lambda: frozenset({"docling", "enrich"}))
    monkeypatch.setenv("PARSER", "pdftotext")
    assert entry.main(["get", "parser.backend"]) == 0
    assert entry.main(["get", "parser.ocr"]) == 0
    said = capsys.readouterr().out
    assert "Choices: pdftotext\n" in said and "PARSER is set in the environment" in said
    assert "Needs docling, which is not installed." in said


def test_writing_is_refused_with_config_path_or_a_running_webapp(project, monkeypatch, capsys):
    folder = webapp_runtime.folder(project)
    folder.mkdir(parents=True)
    with pipeline_lock(folder / webapp_runtime.LOCK_FILE):
        assert entry.main(["set", "bib.path", "a.bib", "--yes"]) == 1
    assert "webapp is running" in capsys.readouterr().err
    monkeypatch.setenv("CONFIG_PATH", "x.toml")
    assert entry.main(["list"]) == 1
    assert "CONFIG_PATH" in capsys.readouterr().err


def test_a_set_that_cannot_be_saved_says_why(project, capsys):
    assert entry.main(["set", "retrieval.b", "9", "--yes"]) == 1
    assert "not saved" in capsys.readouterr().err


@pytest.mark.parametrize(
    "name,raw",
    [("retrieval.b", 9.0), ("retrieval.k1", "x"), ("parser.stall_timeout", "soon")],
)
def test_a_value_out_of_range_in_the_file_is_named(name, raw):
    found = values.from_file(settings.by_name(name), raw)
    assert isinstance(found, values.Wrong) and repr(raw) == found


@pytest.mark.parametrize("name", ["provenance.weak_score", "parser.stall_timeout"])
def test_text_that_is_no_number_is_refused(name):
    with pytest.raises(Exception, match=name):
        values.parse(settings.by_name(name), "soon")


def test_an_off_value_is_written_as_off(project):
    text = file.render(file.read(project).values | {"parser.stall_timeout": None})
    assert 'stall_timeout = "off"' in text


def test_a_named_project_that_is_not_one_is_none(monkeypatch, tmp_path):
    monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(tmp_path))
    assert project_root.discover_setup_root() is None


def test_set_without_a_terminal_is_refused(monkeypatch):
    monkeypatch.setattr("sys.stdin.isatty", lambda: False, raising=False)
    with pytest.raises(Exception, match="--yes"):
        setting.confirm(REVIEW)


def test_outside_a_project_every_command_stops(monkeypatch, tmp_path, capsys):
    monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(tmp_path))
    from chitragupta.cli.entry import guarded

    assert guarded("config", ["list"], lambda: entry.main(["list"])) == 2
    assert "config.toml" in capsys.readouterr().err


def test_a_content_folder_moved_somewhere_safe_is_accepted(project):
    found = checks.review(project, file.read(project), {"content.dir": "elsewhere"})
    assert found.errors == {}
