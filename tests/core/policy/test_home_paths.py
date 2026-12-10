import os
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from chitragupta.core import agent_layout
from chitragupta.core.policy import spelling, terminal
from chitragupta.core.policy.actions import Command, Layout
from chitragupta.core.policy.several import decide_all
from chitragupta.core.policy.scope import READ, TERMINAL, Scope

pytestmark = pytest.mark.skipif(sys.platform == "win32", reason="a POSIX home")

P = "~/git/skunk/chitragupta"
DRAFT = "content/drafts/rag/survey.md"


@pytest.fixture
def home(tmp_path):
    return tmp_path / "home"


@pytest.fixture
def placed(tmp_path, home):
    root = home / "git" / "skunk" / "chitragupta"
    content = root / "content"
    (content / "drafts" / "rag").mkdir(parents=True)
    (content / "drafts" / "a.md").write_text("a\n", encoding="utf-8")
    (home / ".ssh").mkdir()
    (home / "other").mkdir()
    runtime = tmp_path / "state" / "chitragupta" / "5f0c2a9e41b7d3a8"
    runtime.mkdir(parents=True)
    scope_dir = tmp_path / "chitragupta-webapp-k3j9x2"
    scope_dir.mkdir()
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
        runtime_dir=runtime,
        home=home,
    )


def _shape(decision):
    return decision.verdict, decision.reason


ALLOWED = [
    f"cat {P}/content/drafts/a.md",
    f"ls -la {P}/content/drafts",
    f"grep -rn x {P}/content",
    f"cat content/drafts/a.md {P}/content/drafts/a.md",
    f"cat {P}/content/drafts/a.md | head",
]


@pytest.mark.parametrize("scope", [READ, Scope(DRAFT), TERMINAL])
@pytest.mark.parametrize("line", ALLOWED)
def test_a_home_spelled_path_inside_the_project_allows(placed, scope, line):
    assert _shape(decide_all([Command(line)], scope, placed)) == ("allow", "read_root")


@pytest.mark.parametrize(
    "line",
    [
        "cat ~/.ssh/id_rsa",
        "cat ~/other/x.md",
        f"cat {P}/content/../../x",
        "cat ~root/x",
        f'cat "{P}/content/drafts/a.md"',
        f"cat '{P}/content/drafts/a.md'",
        f"cat \\{P}/content/drafts/a.md",
        "cat $HOME/git/skunk/chitragupta/content/drafts/a.md",
        "cat ${HOME}/git/skunk/chitragupta/content/drafts/a.md",
        "cat ~",
        "cat ~+/x",
        "cat ~-/x",
        "cat content/~/a.md",
        "cat x~/git/skunk/chitragupta/content/drafts/a.md",
        f"cat {P}/content/drafts/a.md > {P}/content/b.md",
        f"rm {P}/content/drafts/a.md",
        f"grep -rn x {P}",
    ],
)
def test_any_other_home_spelling_does_not_allow(placed, line):
    assert decide_all([Command(line)], READ, placed).verdict != "allow", line


@pytest.mark.parametrize("line", ["cat ~/other/x.md", "cat ~/../sib/x.md", "cat ~/.ssh/id_rsa"])
def test_a_home_spelled_line_that_would_ask_keeps_the_written_lines_card(placed, line):
    decision = decide_all([Command(line)], READ, placed)
    assert _shape(decision) == ("ask", "not_plain")
    assert decision.grant is None and decision.grants == ()


@pytest.mark.parametrize("name", [".env", ".git/config", "content/linked"])
def test_a_home_spelled_secret_file_denies(placed, name):
    (placed.root / ".env").write_text("KEY=x\n", encoding="utf-8")
    (placed.root / ".git").mkdir()
    (placed.root / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    os.symlink(placed.root / ".git" / "config", placed.content / "linked")
    decision = decide_all([Command(f"cat {P}/{name}")], READ, placed)
    assert _shape(decision) == ("deny", "secret_file")


def test_a_home_that_is_not_a_bare_word_is_not_expanded():
    assert spelling.home_expanded("cat ~/a", Path("/h/RUNNER~1")) is None
    assert spelling.home_expanded("cat ~/a", Path("/h/my home")) is None


def test_a_home_spelled_path_without_a_home_keeps_todays_verdict(placed):
    homeless = replace(placed, home=None)
    line = f"cat {P}/content/drafts/a.md"
    assert decide_all([Command(line)], READ, homeless).verdict != "allow"


@pytest.mark.parametrize(
    "line", [f"cat {P}/content/up/server.json", f"ls -lR {P}/content", f"grep -r x {P}/content"]
)
def test_a_home_spelled_path_through_a_link_into_the_runtime_dir_denies(placed, line):
    os.symlink(placed.runtime_dir, placed.content / "up")
    assert decide_all([Command(line)], READ, placed).verdict == "deny", line


def test_the_terminal_hook_and_the_webapp_answer_alike(placed, home, monkeypatch):
    monkeypatch.setenv("HOME", str(home))
    built = agent_layout.layout(placed.root, placed.scope_dir)
    assert built.home == home
    for line in (f"cat {P}/content/drafts/a.md", "cat ~/other/x.md"):
        webapp = decide_all([Command(line)], READ, placed).verdict
        hook = terminal.answer([Command(line)], "claude", {}, placed).verdict
        assert (webapp == "allow") == (hook == "allow"), line


@pytest.mark.parametrize(
    "line, spelled",
    [
        ("cat ~/a", "cat /h/a"),
        ("cat ~/a ~/b", "cat /h/a /h/b"),
        ("cat\t~/a", "cat\t/h/a"),
        ("cat '~/a' ~/b", "cat '~/a' /h/b"),
        ('cat "x ~/a"', None),
        ("cat \\~/a", None),
        ("cat ~", None),
        ("cat a~/b", None),
        ("cat \\ ~/a", None),
        ("cat \\' ~/a", "cat \\' /h/a"),
        ('cat \\" ~/a', 'cat \\" /h/a'),
    ],
)
def test_home_expanded_replaces_only_a_word_leading_tilde(line, spelled):
    assert spelling.home_expanded(line, Path("/h")) == spelled
    assert spelling.home_expanded(line, None) is None
