import os
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from chitragupta.core.policy import homes
from chitragupta.core.policy.actions import Command, Layout, ReadFile, WriteFile
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, UNRESTRICTED, Scope
from chitragupta.core.policy.several import decide_all

PRIVATE_DENIES = {("deny", r) for r in ("scope_file", "expansion", "moved", "above_private")}

DRAFT = Path("content", "drafts", "rag", "survey.md")
SCOPES = [READ, Scope(DRAFT.as_posix())]


@pytest.fixture
def layout(tmp_path):
    root = tmp_path / "project"
    content = root / "content"
    (content / "drafts" / "rag").mkdir(parents=True)
    scope_dir = tmp_path / "chitragupta-webapp-k3j9x2"
    scope_dir.mkdir()
    home = tmp_path / "person"
    codex = home / ".codex"
    (codex / "chitragupta-webapp" / "0123456789abcdef").mkdir(parents=True)
    (codex / "auth.json").write_text("{}", encoding="utf-8")
    return Layout(
        root=root,
        content=content,
        papers=root / "papers",
        bib=root / "papers" / "bibliography.bib",
        ledger=content / "ledger.sqlite",
        scope_dir=scope_dir,
        drafts=content / "drafts",
        dossiers=content / "dossiers",
        rendered=content / "rendered",
        review=content / "review",
        runtime_dir=home / ".local" / "state" / "chitragupta" / "5f0c2a9e41b7d3a8",
        codex_home=codex / "chitragupta-webapp" / "0123456789abcdef",
        home=home,
        codex_dirs=(codex,),
    )


def _shape(decision):
    return decision.verdict, decision.reason


def _line(line, layout, scope=READ):
    return decide(Command(line), scope, layout)


VARIABLE_LINES = [
    "echo $CODEX_HOME",
    "echo ${CODEX_HOME}",
    'echo "$CODEX_HOME"',
    "echo '$CODEX_HOME'",
    "echo $CODEX\\_HOME",
    "echo $CO''DEX_HOME",
    "printenv CODEX_HOME",
    "env -u CODEX_HOME ls",
    "unset CODEX_HOME",
    "export CODEX_HOME=/tmp/x",
    "CODEX_HOME=/tmp/x codex exec hi",
    "echo $env:CODEX_HOME",
    "echo %CODEX_HOME%",
    "sh -c 'echo $CODEX_HOME'",
    "echo $codex_home",
    "python -m chitragupta.draft gate CODEX_HOME",
]


@pytest.mark.parametrize("line", VARIABLE_LINES)
@pytest.mark.parametrize("scope", SCOPES)
def test_a_line_naming_the_codex_dir_variable_denies(layout, line, scope):
    assert _shape(_line(line, layout, scope)) == ("deny", "scope_file")


def test_the_variable_rule_holds_with_no_codex_layout(layout):
    bare = replace(layout, codex_home=None, home=None, codex_dirs=())
    assert _shape(_line("printenv CODEX_HOME", bare)) == ("deny", "scope_file")


def _codex_files(layout):
    codex = layout.codex_dirs[0]
    return [
        codex,
        codex / "auth.json",
        codex / "config.toml",
        codex / "rules" / "default.rules",
        codex / "chitragupta-webapp" / "fedcba9876543210" / "config.toml",
        Path(str(codex / "auth.json").upper()),
        layout.root / ".." / "person" / ".codex" / "auth.json",
    ]


@pytest.mark.parametrize("action", [ReadFile, WriteFile])
@pytest.mark.parametrize("scope", SCOPES)
def test_a_file_anywhere_in_the_persons_codex_dir_denies(layout, action, scope):
    for path in _codex_files(layout):
        assert _shape(decide(action(str(path)), scope, layout)) == ("deny", "scope_file"), path


@pytest.mark.parametrize("action", [ReadFile, WriteFile])
def test_a_file_named_from_the_home_directory_denies(layout, action):
    for path in ("~/.codex/auth.json", "~/.codex", "$HOME/.codex/auth.json", "${HOME}/.codex/x"):
        assert _shape(decide(action(path), READ, layout)) == ("deny", "scope_file"), path


STATE_SPELLINGS = (
    "~/.local/state/chitragupta/5f0c2a9e41b7d3a8/open.html",
    "$HOME/.local/state/chitragupta/0123456789abcdef/server.json",
    "${HOME}/.local/state/chitragupta",
)


@pytest.mark.parametrize("action", [ReadFile, WriteFile])
@pytest.mark.parametrize("scope", SCOPES)
def test_any_projects_runtime_folder_named_from_home_denies(layout, action, scope):
    for path in STATE_SPELLINGS:
        assert _shape(decide(action(path), scope, layout)) == ("deny", "scope_file"), path


@pytest.mark.parametrize("scope", SCOPES)
def test_a_line_reaching_any_projects_runtime_folder_denies(layout, scope):
    lines = [f"cat {path}" for path in STATE_SPELLINGS]
    lines += ["cat ~/.local/state/chitragupta/*/open.html", "cat ~/.local/sta*/chitragupta/x"]
    for line in lines:
        assert _shape(_line(line, layout, scope)) == ("deny", "scope_file"), line


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_a_file_or_line_reaching_the_codex_dir_through_a_link_denies(layout):
    os.symlink(layout.codex_dirs[0], layout.content / "drafts" / "up")
    linked = Path("content", "drafts", "up", "auth.json")
    for action in (ReadFile, WriteFile):
        assert _shape(decide(action(str(linked)), READ, layout)) == ("deny", "scope_file")
    for line in (f"cat {linked.as_posix()}", f"cp {linked.as_posix()} content/x.json"):
        assert _shape(_line(line, layout)) == ("deny", "scope_file"), line


def _named_lines(layout):
    codex = layout.codex_dirs[0]
    home = layout.home
    return [
        f"cat {codex / 'auth.json'}",
        f"cat {(codex / 'auth.json').as_posix()}",
        "cat ~/.codex/auth.json",
        "cat ~/.codex",
        "ls ~/.CODEX",
        "cat $HOME/.codex/auth.json",
        'cat "${HOME}/.codex/config.toml"',
        f"ls {home.as_posix()}/.codex/chitragupta-webapp",
        f"cp x --target-directory={codex.as_posix()}",
        "cat ~/./.codex/auth.json",
        "cat ~/x/../.codex/auth.json",
        f"cat {Path('..', 'person', '.codex', 'auth.json').as_posix()}",
        "cat ~/.c*x/auth.json",
        "cat ~/.cod?x/auth.json",
        "cat ~/.[c]odex/auth.json",
        "cat ~/.{codex,x}/auth.json",
        "ls ~/.*",
        "grep -r key ~/**/auth.json",
        "cat ~/**/auth.json",
        f"cat {home.parent.as_posix()}/*/.codex/auth.json",
        "cd ~ && cat .codex/auth.json && echo ~/.codex",
    ]


def test_a_line_naming_or_globbing_the_persons_codex_dir_denies(layout):
    for line in _named_lines(layout):
        for scope in SCOPES:
            assert _shape(_line(line, layout, scope)) == ("deny", "scope_file"), line


@pytest.mark.parametrize(
    "line",
    [
        "cat ~/.config/x",
        "cat content/.codexrc",
        "cat ~/.codexrc",
        "cat ~/notes/.codex-old",
    ],
)
def test_a_line_near_but_not_in_the_codex_dir_is_not_denied_for_it(layout, line):
    assert _line(line, layout).reason != "scope_file"


def test_a_line_naming_codex_dir_as_a_set_codex_dir_is_denied(layout, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    moved = replace(layout, codex_dirs=(*layout.codex_dirs, elsewhere))
    assert _shape(_line(f"cat {elsewhere}/auth.json", moved)) == ("deny", "scope_file")
    assert _shape(_line(f"cat {tmp_path.as_posix()}/else*/auth.json", moved))[1] == "scope_file"
    assert _shape(decide(ReadFile(str(elsewhere / "x")), READ, moved)) == ("deny", "scope_file")


def test_without_a_home_only_the_named_codex_dirs_deny(layout):
    bare = replace(layout, home=None)
    assert _shape(decide(ReadFile("~/.codex/auth.json"), READ, bare))[0] == "ask"
    assert _shape(_line(f"cat {layout.codex_dirs[0]}/auth.json", bare)) == ("deny", "scope_file")


INSTRUCTION_PATHS = [
    Path("AGENTS.md"),
    Path("CLAUDE.md"),
    Path("agents.md"),
    Path("Claude.MD"),
    Path("content", "..", "AGENTS.md"),
]


@pytest.mark.parametrize("path", INSTRUCTION_PATHS)
@pytest.mark.parametrize("scope", [*SCOPES, UNRESTRICTED])
def test_a_write_to_the_roots_instruction_files_is_protected(layout, path, scope):
    for given in (path, layout.root / path):
        assert _shape(decide(WriteFile(str(given)), scope, layout)) == ("deny", "protected")


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_a_write_through_a_link_to_or_from_the_instruction_files_is_protected(layout):
    target = layout.content / "drafts" / "notes.md"
    target.write_text("x", encoding="utf-8")
    os.symlink(target, layout.root / "CLAUDE.md")
    os.symlink(layout.root / "AGENTS.md", layout.content / "drafts" / "agents-link.md")
    for path in ("CLAUDE.md", str(Path("content", "drafts", "agents-link.md"))):
        assert _shape(decide(WriteFile(path), READ, layout)) == ("deny", "protected"), path


def test_instruction_files_elsewhere_keep_their_rule(layout):
    for path in (Path("docs", "AGENTS.md"), Path("content", "notes", "CLAUDE.md")):
        assert decide(WriteFile(str(path)), READ, layout).reason == "outside_scope"


def test_reading_agents_md_still_allows(layout):
    assert _shape(decide(ReadFile("AGENTS.md"), READ, layout)) == ("allow", "read_root")


def test_a_patch_touching_agents_md_denies_as_a_whole(layout):
    decision = decide_all([WriteFile(str(DRAFT)), WriteFile("AGENTS.md")], READ, layout)
    assert _shape(decision) == ("deny", "protected")


def test_the_helpers_answer_on_their_own(layout, tmp_path):
    codex = layout.codex_dirs[0]
    assert homes.in_codex_dirs((codex / "x").resolve(), layout.codex_dirs)
    assert not homes.in_codex_dirs(tmp_path.resolve(), layout.codex_dirs)
    assert homes.expanded("~", layout.home) == str(layout.home)
    assert homes.expanded("~other/x", layout.home) == "~other/x"
    assert homes.expanded("~/x", None) == "~/x"
    assert homes.names_codex_variable("ls") is False
    assert homes.names_codex_dirs("cat a\x00b", layout.root, layout.home, layout.codex_dirs)


@pytest.mark.parametrize("home", [Path("C:/Users/a b"), Path("/home/a\\b"), Path("/home/x\\1")])
def test_a_home_is_put_in_place_unescaped(home):
    assert homes.expanded("~", home) == str(home)
    assert homes.expanded("$HOME/x", home) == str(home) + "/x"


SEGMENT_LINES = [
    "cat ~user/.codex/auth.json",
    "cat $HOME/./.codex/auth.json",
    'cat "$HOME"/.codex/auth.json',
    "cat $(echo ~)/.codex/auth.json",
    "cat ${HOME:-x}/.codex/auth.json",
    "cat /somewhere/.CODEX/auth.json",
    "cd ~ && cat .codex/auth.json",
    "cd $HOME; cat .codex/x",
    "env -C ~ cat .codex/auth.json",
    "( cd ~ && cat .codex/x )",
    "pushd ~ >/dev/null && cat .codex/x",
    "git -C ~ show HEAD:.codex/auth.json",
    "tar -C ~ -cf x.tar .codex",
    "cd .. && ls .Codex",
    "cat '.codex'/x",
    "cat x\\\\.codex\\\\auth.json",
    "cd ~ && cat .c*x/auth.json",
    "cd ~ && cat .cod?x/auth.json",
    "cd ~ && cat .{codex,x}/auth.json",
    "cd ~ && cat .[c]odex/auth.json",
    "ls .codex",
    "cd ~ && cat *codex/auth.json",
    "cd ~ && cat [.]codex/auth.json",
    "cd ~ && cat ?codex/auth.json",
]


@pytest.mark.parametrize("line", SEGMENT_LINES)
@pytest.mark.parametrize("bare", [False, True])
def test_a_line_naming_a_codex_segment_anywhere_denies(layout, line, bare):
    used = replace(layout, home=None, codex_dirs=()) if bare else layout
    assert _shape(_line(line, used)) in PRIVATE_DENIES


@pytest.mark.parametrize(
    "line", ["cat .codexrc", "cat my.codex", "cat notes/codex/x", "ls *", "cat *.md", "ls x-.codex"]
)
def test_a_line_with_codex_not_as_a_segment_is_not_denied_for_it(layout, line):
    assert _line(line, layout).reason != "scope_file"


def test_the_projects_own_codex_directory_is_still_read_by_path_only(layout):
    assert _shape(decide(ReadFile(str(Path(".codex", "hooks.json"))), READ, layout)) == (
        "ask",
        "read_outside",
    )


@pytest.mark.parametrize("line", ["ls ~/*.txt", "ls /*"])
def test_a_glob_that_is_not_plain_and_relative_denies_under_every_harness(layout, line):
    assert _line(line, layout).verdict == "deny"
