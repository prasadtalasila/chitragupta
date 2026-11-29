import argparse

import pytest

from chitragupta.cli import webapp
from chitragupta.core import config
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
