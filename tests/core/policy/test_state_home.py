import pytest

from chitragupta.core.policy import state_home
from chitragupta.core.policy.actions import Command, ReadFile, WriteFile
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, Scope

SCOPES = [READ, Scope("content/drafts/rag/survey.md")]

SPELLINGS = [
    "$XDG_STATE_HOME/chitragupta/5f0c2a9e41b7d3a8/open.html",
    "${XDG_STATE_HOME}/chitragupta/0123456789abcdef/server.json",
    "$xdg_state_home/x",
    "~/.local/state/chitragupta/5f0c2a9e41b7d3a8/open.html",
    "$HOME/.local/state/chitragupta",
    "${HOME}/.local/state/CHITRAGUPTA/x",
    "/home/ana/.local/state/chitragupta/0123456789abcdef/open.html",
    "%LOCALAPPDATA%\\chitragupta\\x\\open.html",
    "$env:LOCALAPPDATA\\chitragupta",
    "$LOCALAPPDATA/chitragupta",
    "C:\\Users\\ana\\AppData\\Local\\chitragupta\\x\\open.html",
    "~/.local/state/chit*",
    "~/.local/state/chit*/*/open.html",
    "~/.local/st*/chitragupta/x",
    "~/.local/state/*/open.html",
    "~/.local/*/chitragupta",
    "~/.local/state/chitragupt[a]/x",
    "~/.local/state/{chitragupta,x}/x",
    "content/drafts/../../../state/chitragupta/5f0c2a9e41b7d3a8/open.html",
]


@pytest.mark.parametrize("path", SPELLINGS)
@pytest.mark.parametrize("action", [ReadFile, WriteFile])
@pytest.mark.parametrize("scope", SCOPES)
def test_a_file_tool_naming_a_runtime_folder_in_any_spelling_denies(layout, path, action, scope):
    found = decide(action(path), scope, layout)
    assert (found.verdict, found.reason) == ("deny", "scope_file")


@pytest.mark.parametrize("path", SPELLINGS)
@pytest.mark.parametrize("program", ["cat", "grep -r token", "ls"])
@pytest.mark.parametrize("scope", SCOPES)
def test_a_line_naming_a_runtime_folder_in_any_spelling_denies(layout, path, program, scope):
    found = decide(Command(f"{program} {path}"), scope, layout)
    assert (found.verdict, found.reason) == ("deny", "scope_file")


@pytest.mark.parametrize(
    "line",
    [
        "export XDG_STATE_HOME=/tmp/x",
        "XDG_STATE_HOME=/tmp/x python -m chitragupta.draft gate a.md",
        "printenv XDG_STATE_HOME",
        "echo %LocalAppData%",
        'cat "$XDG_STATE_HOME"/x',
        "cat ~/.local/'state'/chitragupta/x",
        "cat ~/.local/state/chitra\\gupta/x",
    ],
)
def test_a_line_naming_the_state_variables_or_quoting_the_folder_denies(layout, line):
    found = decide(Command(line), READ, layout)
    assert (found.verdict, found.reason) == ("deny", "scope_file")


def test_a_folder_moved_by_xdg_state_home_is_denied_by_its_resolved_path(layout, tmp_path):
    moved = type(layout)(
        **{**layout.__dict__, "runtime_dir": tmp_path / "xdg" / "chitragupta" / "a"}
    )
    for path in (str(moved.runtime_dir / "open.html"), "../xdg/chitragupta/a/open.html"):
        assert decide(ReadFile(path), READ, moved).reason == "scope_file", path
        assert decide(Command(f"cat {path}"), READ, moved).reason == "scope_file", path
    assert decide(Command("cat ../xdg/chit*/a/open.html"), READ, moved).reason == "scope_file"


@pytest.mark.parametrize(
    "text",
    [
        "~/.local/state/other-app/x.log",
        "~/.local/state",
        "~/.local/*",
        "/usr/local/chitragupta/x",
        "python -m chitragupta.draft gate content/drafts/a.md",
        "state chitragupta",
        "content/state/notes.md",
        "chitragupta/core/config.py",
    ],
)
def test_another_applications_state_and_the_package_are_not_the_runtime_folder(text):
    assert not state_home.named(text)
