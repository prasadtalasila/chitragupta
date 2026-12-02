import argparse
import sys

import pytest

from chitragupta.cli import command_help, webapp
from chitragupta.core import config, webapp_build
from tests.conftest import run_python


@pytest.mark.parametrize("value, expected", [("1", 1), ("8123", 8123), ("65535", 65535)])
def test_port_arg_accepts_the_valid_range(value, expected):
    assert webapp.port_arg(value) == expected


@pytest.mark.parametrize("value", ["0", "65536", "-1", "abc", ""])
def test_port_arg_refuses_everything_else(value):
    with pytest.raises(argparse.ArgumentTypeError):
        webapp.port_arg(value)


def test_the_command_and_the_cli_never_import_the_web_stack():
    code = (
        "import sys, contextlib, io\n"
        "import chitragupta.cli.webapp\n"
        "import chitragupta.webapp.serve\n"
        "from chitragupta import __main__ as entry\n"
        "with contextlib.redirect_stdout(io.StringIO()):\n"
        "    entry.main([])\n"
        "print(sorted(m for m in ('fastapi', 'uvicorn', 'starlette') if m in sys.modules))\n"
    )
    result = run_python("-c", code)
    assert result.stdout.strip() == "[]"


def test_the_description_says_webapp():
    assert "workbench" not in webapp.DESCRIPTION
    assert "webapp" in webapp.DESCRIPTION


def test_main_hands_the_parsed_command_to_the_webapp(monkeypatch, capsys):
    monkeypatch.setattr(config, "discover_project_root", lambda: None)
    assert webapp.main(["--no-browser", "--port", "8123"]) == 2
    assert "chitragupta init" in capsys.readouterr().err


class Terminal:
    def __init__(self, attached):
        self.attached = attached

    def isatty(self):
        return self.attached


@pytest.fixture
def project(tmp_path, monkeypatch):
    root = tmp_path / "project"
    root.mkdir()
    app = tmp_path / "app"
    app.mkdir()
    (app / "index.html").write_text("<!doctype html>\n", encoding="utf-8")
    empty = tmp_path / "empty-path"
    empty.mkdir()
    monkeypatch.setenv("PATH", str(empty))
    monkeypatch.setattr(config, "discover_project_root", lambda: root)
    monkeypatch.setattr(webapp_build, "APP_DIR", app)
    return root


def _set_up_two(root):
    for config_file in (root / ".claude" / "settings.json", root / ".codex" / "hooks.json"):
        config_file.parent.mkdir()
        config_file.write_text("{}", encoding="utf-8")


def test_the_agent_flag_is_handed_to_the_webapp(project, capsys):
    assert webapp.main(["--agent", "codex", "--no-browser"]) == 2
    assert "Codex is not installed" in capsys.readouterr().err


def test_with_no_terminal_the_webapp_does_not_ask(project, monkeypatch, capsys):
    _set_up_two(project)
    monkeypatch.setattr(sys, "stdin", Terminal(False))
    monkeypatch.setattr("builtins.input", lambda prompt: pytest.fail("asked"))
    assert webapp.main([]) == 2
    assert "--agent claude or --agent codex" in capsys.readouterr().err


def test_on_a_terminal_the_webapp_asks(project, monkeypatch, capsys):
    _set_up_two(project)
    monkeypatch.setattr(sys, "stdin", Terminal(True))
    monkeypatch.setattr("builtins.input", lambda prompt: "codex")
    assert webapp.main([]) == 2
    assert "Codex is not installed" in capsys.readouterr().err


def test_the_agent_flag_takes_only_a_known_harness(capsys):
    with pytest.raises(SystemExit) as stopped:
        webapp.build_parser().parse_args(["--agent", "gpt"])
    assert stopped.value.code == 2
    assert "claude" in capsys.readouterr().err


def test_the_help_names_the_two_harnesses_the_webapp_runs():
    flag = next(a for a in webapp.build_parser()._actions if "--agent" in a.option_strings)
    for text in (flag.help, command_help.HELP["webapp"][0]):
        assert "Claude Code" in text and "Codex" in text
        assert "#" not in text


def test_the_cli_offers_the_three_harnesses():
    assert webapp.AGENTS == ("claude", "codex", "opencode")


def test_asking_repeats_until_a_listed_agent_is_named(monkeypatch):
    answers, prompts = iter(["", "gpt", " codex "]), []
    monkeypatch.setattr("builtins.input", lambda prompt: prompts.append(prompt) or next(answers))
    assert webapp.ask_agent(["claude", "codex"]) == "codex"
    assert len(prompts) == 3
    assert "set up for claude, codex" in prompts[0] and prompts[0].endswith("[claude/codex] ")


@pytest.mark.parametrize("stop", [EOFError, KeyboardInterrupt])
def test_asking_ends_with_no_choice_when_input_ends(monkeypatch, stop):
    def ended(prompt):
        raise stop

    monkeypatch.setattr("builtins.input", ended)
    assert webapp.ask_agent(["claude", "codex"]) is None
