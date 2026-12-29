import json
import tomllib

import pytest

from chitragupta.core import runlock, settings, webapp_runtime
from chitragupta.core.policy import decide
from tests.cli._same_dict import assert_same_dict
from tests.conftest import run_python

BAD = '[retrieval]\nb = "half"\n'


@pytest.fixture(name="project")
def fixture_project(tmp_path):
    root = tmp_path / "project"
    root.mkdir()
    (root / "config.toml").write_text("", encoding="utf-8")
    return root


def env(project, **extra):
    import os

    drop = {s.env for s in settings.SETTINGS} | {"CONFIG_PATH"}
    kept = {k: v for k, v in os.environ.items() if k not in drop}
    return (
        kept
        | {
            "CHITRAGUPTA_PROJECT": str(project),
            "XDG_STATE_HOME": str(project.parent / "state"),
        }
        | extra
    )


def run(project, *argv, stdin="", **extra):
    return run_python("-m", "chitragupta", "config", *argv, env=env(project, **extra), input=stdin)


def saved(project):
    return tomllib.loads((project / "config.toml").read_text(encoding="utf-8"))


def test_list_shows_each_value_and_default(project):
    result = run(project, "list")
    assert result.returncode == 0
    assert "parser.backend = pdftotext" in result.stdout
    document = json.loads(run(project, "list", "--json").stdout)
    assert len(document["settings"]) == len(settings.SETTINGS)


def test_get_shows_the_value_and_help(project):
    result = run(project, "get", "retrieval.b")
    assert result.returncode == 0
    assert "retrieval.b = 0.75" in result.stdout
    assert settings.by_name("retrieval.b").help in result.stdout


def test_get_refuses_an_unknown_name(project):
    result = run(project, "get", "parser.nothing")
    assert result.returncode == 1 and "parser.nothing" in result.stderr


def test_set_saves_every_pair_or_none(project):
    result = run(project, "set", "logging.level", "DEBUG", "retrieval.b", "9", "--yes")
    assert result.returncode == 1 and "retrieval.b" in result.stderr
    assert (project / "config.toml").read_text(encoding="utf-8") == ""
    assert (
        run(project, "set", "logging.level", "DEBUG", "retrieval.b", "0.5", "--yes").returncode == 0
    )
    assert saved(project) == {"logging": {"level": "DEBUG"}, "retrieval": {"b": 0.5}}


def test_set_without_a_terminal_needs_yes(project):
    result = run(project, "set", "logging.level", "DEBUG", stdin="y\n")
    assert result.returncode == 1 and "--yes" in result.stderr
    assert saved(project) == {}


def test_an_odd_number_of_words_is_a_usage_error(project):
    assert run(project, "set", "parser.backend").returncode == 2


def test_set_refuses_with_config_path_set(project):
    result = run(
        project, "set", "retrieval.spelling_correction", "true", "--yes", CONFIG_PATH="x.toml"
    )
    assert result.returncode == 1 and "CONFIG_PATH" in result.stderr


def test_set_refuses_while_the_webapp_runs(project):
    folder = webapp_runtime.folder(project, {"XDG_STATE_HOME": str(project.parent / "state")})
    folder.mkdir(parents=True)
    with runlock.pipeline_lock(folder / webapp_runtime.LOCK_FILE):
        result = run(project, "set", "retrieval.spelling_correction", "true", "--yes")
    assert result.returncode == 1 and "webapp is running" in result.stderr


def test_outside_a_project_it_says_to_run_init(tmp_path):
    result = run(tmp_path, "list")
    assert result.returncode == 2 and "config.toml" in result.stderr


def test_the_commands_start_with_a_bad_value_in_the_file(project):
    (project / "config.toml").write_text(BAD, encoding="utf-8")
    assert run(project, "list").returncode == 0
    assert run(project, "set", "retrieval.b", "0.5", "--yes").returncode == 0


@pytest.mark.parametrize(
    "line,denied",
    [
        ("chitragupta config list", False),
        ("chitragupta config get parser.ocr", False),
        ("chitragupta config set parser.ocr true --yes", True),
        ("chitragupta config wizard", True),
    ],
)
def test_an_agent_may_read_settings_and_not_change_them(line, denied):
    words = tuple(line.split()[1:3])
    assert (words in decide.DENIED_LEAVES) is denied


@pytest.fixture(name="here")
def fixture_here(project, monkeypatch):
    for setting in settings.SETTINGS:
        monkeypatch.delenv(setting.env, raising=False)
    monkeypatch.delenv("CONFIG_PATH", raising=False)
    monkeypatch.setenv("CHITRAGUPTA_PROJECT", str(project))
    monkeypatch.setenv("XDG_STATE_HOME", str(project.parent / "state"))
    return project


def test_list_and_get_text_is_rendered_from_the_document(here, capsys):
    assert_same_dict("config list", [], capsys)
    assert_same_dict("config get", ["parser.backend"], capsys)


def test_set_text_is_rendered_from_the_document(here, capsys):
    def reset():
        (here / "config.toml").write_text("", encoding="utf-8")

    assert_same_dict(
        "config set", ["retrieval.spelling_correction", "true", "--yes"], capsys, between=reset
    )


def test_set_with_yes_still_says_what_it_drops(project):
    (project / "config.toml").write_text("[mytable]\nfoo = 1\n", encoding="utf-8")
    result = run(project, "set", "logging.level", "DEBUG", "--yes")
    assert "mytable.foo" in result.stdout
