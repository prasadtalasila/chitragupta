import re
import shlex

import pytest

from chitragupta.cli.command_help import HELP
from tests.cli.test_help_everywhere import TREE, _help
from tests.conftest import REPO_ROOT

SHEET = REPO_ROOT / "docs" / "CLI-CHEATSHEET.md"
COMMANDS = re.findall(r"\| `(chitragupta [^`]+)` \|", SHEET.read_text(encoding="utf-8"))


def _path(words):
    return max((path for path in TREE if words[: len(path)] == path), key=len)


def test_the_sheet_has_commands_to_check():
    assert len(COMMANDS) >= 50


@pytest.mark.parametrize("command", COMMANDS)
def test_each_command_exists_with_the_flags_it_shows(command):
    words = shlex.split(command)[1:]
    path = _path(words)
    verbs = [one for one in TREE if one[:-1] == path and one != path]
    assert not verbs or words == ["--version"], f"{command}: no such command"
    text = _help(path)
    for flag in (word for word in words if word.startswith("--")):
        assert re.search(rf"^  (-\w, )?{flag}\b", text, re.MULTILINE), f"{command}: no {flag}"


def test_the_sheet_shows_a_command_of_every_layer():
    shown = {
        _path(shlex.split(command)[1:])[0] for command in COMMANDS if "--version" not in command
    }
    assert set(HELP) - shown == {"figure"}
