import os
import sys
from dataclasses import replace
from pathlib import Path

import pytest

from chitragupta.core.policy import lines
from chitragupta.core.policy.decide import Command, Layout, decide
from chitragupta.core.policy.scope import READ, Scope

DRAFT = Path("content", "drafts", "rag", "survey.md").as_posix()
SCOPES = [READ, Scope(DRAFT)]


@pytest.fixture
def layout(tmp_path):
    root = tmp_path / "project"
    content = root / "content"
    (content / "drafts" / "rag" / "figures").mkdir(parents=True)
    (content / ".webapp").mkdir()
    (root / "papers").mkdir()
    scope_dir = tmp_path / "chitragupta-webapp-k3j9x2"
    scope_dir.mkdir()
    codex_home = tmp_path / "codex" / "chitragupta-webapp" / "0123456789abcdef"
    codex_home.mkdir(parents=True)
    return Layout(
        root=root,
        content=content,
        papers=root / "papers",
        bib=root / "papers" / "bibliography.bib",
        ledger=content / "ledger.sqlite",
        scope_dir=scope_dir,
        codex_home=codex_home,
    )


def _line(line, layout, scope=READ):
    return decide(Command(line), scope, layout)


def _shape(decision):
    return decision.verdict, decision.reason


ALLOWED = [
    f"cat {DRAFT}",
    "cat content/a.md content/drafts/b.md",
    "cat AGENTS.md",
    "cat .claude/skills/x/SKILL.md",
    "cat .agents/skills/x/references/y.md",
    "cat .opencode/skills/x/SKILL.md",
    "cat 'content/my notes.md'",
    'cat "content/drafts/rag/survey.md"',
    "cat content/drafts/../a.md",
    "cat ./content/a.md",
    "sed -n 5p content/a.md",
    "sed -n '1,200p' content/a.md",
    'sed -n "5p" content/a.md content/b.md',
    "head content/a.md",
    "head -n 50 content/a.md",
    "tail -n 20 content/a.md",
    "ls content",
    "ls content/drafts/",
    "ls -l -a -1 content/drafts",
    "ls .agents/skills",
    "ls -a content",
    "rg -n -i survey content/drafts",
    "rg -e foo -e bar content/drafts content/a.md",
    "rg -l -c -w -F 'a b, c' content/drafts",
    "rg -C 3 -A 2 -B 1 -m 5 x content/drafts",
    "rg --glob '*.md' x content/drafts",
    "rg -e -n content/drafts",
    'rg "a|b(c)*" content/drafts',
    "grep -n x content/a.md",
    "grep -i -e 'a;b' content/a.md .agents/skills/x/SKILL.md",
]


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize("line", ALLOWED)
def test_a_plain_read_line_inside_the_read_roots_allows(layout, scope, line):
    decision = _line(line, layout, scope)
    assert _shape(decision) == ("allow", "read_root")
    assert decision.grant is None and decision.card is None


@pytest.mark.skipif(sys.platform == "win32", reason="a drive's colon is never a shell read")
def test_an_absolute_path_inside_a_read_root_allows(layout):
    path = (layout.content / "a.md").as_posix()
    assert _shape(_line(f"cat {path}", layout)) == ("allow", "read_root")


OTHER_PROGRAM = [
    "cat CLAUDE.md",
    "cat content/../CLAUDE.md",
    "cat content/drafts/../../CLAUDE.md",
    "cat ../outside.md",
    "cat /etc/passwd",
    "cat papers/a.pdf",
    "cat content/a.md CLAUDE.md",
    "ls .",
    "ls docs",
    "ls",
    "cat",
    "rg foo",
    "grep -e x",
    "sed -n 1p",
    "head -n 5",
    "cat -v content/a.md",
    "cat -- content/a.md",
    "cat - content/a.md",
    "cat content/a.md -n",
    "grep x content/a.md -n",
    "rg x content/a.md --pre=cat",
    "rg --pre cat x content/a.md",
    "rg --hidden x content/drafts",
    "rg -u x content/drafts",
    "rg -L x content/drafts",
    "rg --glob='*.md' x content/drafts",
    "rg -in x content/drafts",
    "rg -C3 x content/drafts",
    "rg -m x y content/drafts",
    "grep -r x content/drafts",
    "grep -R x content/drafts",
    "grep -f content/a.md content/b.md",
    "sed -n 1,200p content/a.md",
    "sed -i 1p content/a.md",
    "sed -n 1d content/a.md",
    "sed -n 1,2w content/a.md",
    "sed -n -e 1p content/a.md",
    "sed -n -f content/s.sed content/a.md",
    "sed 1p content/a.md",
    "sed -n 1p -i content/a.md",
    "sed -n ١p content/a.md",
    "head -c 5 content/a.md",
    "head -n -5 content/a.md",
    "tail -n +5 content/a.md",
    "tail -f content/a.md",
    "head -n x content/a.md",
    "head -n5 content/a.md",
    "ls -R content",
    "ls -la content",
    "ls --color content",
    "wc -l content/a.md",
    "nl content/a.md",
    "less content/a.md",
    "find content -name x",
    "awk 1 content/a.md",
    "CAT content/a.md",
    "Cat content/a.md",
    "/bin/cat content/a.md",
    "c'a't content/a.md",
    "'cat' content/a.md",
    "ca\\t content/a.md",
    "cat content\\/a.md",
    "cat 'content'/a.md",
    'cat c"ontent/a.md"',
    "cat content/a\\ b.md",
    "cat 'content/a.md'x",
    "cat 'content/a,../../x'",
    "cat content/a,../../x",
    "rg foo,../../x content/a.md",
    "rg -e x,../../y content/a.md",
    "cat 'content/*.md'",
    "cat 'content/a?.md'",
    "cat 'content/[ab].md'",
    "cat 'content/~/a.md'",
    "cat content/ä.md",
    "cat 'content/ä.md'",
    "rg ‘x’ content/a.md",
    "rg ‐n x content/a.md",
    "cat\u00a0content/a.md",
    "cat C:\\project\\content\\a.md",
    "cat C:/project/content/a.md",
    "cat content\\..\\..\\x",
    "cat 'content\\a.md'",
    "cat '-n' content/a.md",
    "rg x '-n' content/a.md",
    "rg x content",
    "rg -g '**' x content",
    "rg x .",
    "grep x content",
    "rg x content/drafts content",
    "cat content/a.md\tCLAUDE.md",
]


@pytest.mark.parametrize("line", OTHER_PROGRAM)
def test_a_read_line_the_rule_cannot_read_asks_as_another_program(layout, line):
    decision = _line(line, layout)
    assert (_shape(decision), decision.grants) == (("ask", "other_program"), (("line", line),))


@pytest.mark.parametrize(
    "line",
    [
        "cat content/a.md | head",
        "cat content/a.md > content/b.md",
        "cat content/a.md; ls",
        "cat content/*.md",
        "cat ~/notes.md",
        "cat $HOME/x",
        "cat $'content/a.md'",
        "rg x content/drafts && ls",
        "LC_ALL=C cat content/a.md",
    ],
)
def test_a_read_line_that_is_not_plain_asks_as_not_plain(layout, line):
    assert _shape(_line(line, layout)) == ("ask", "not_plain")


def _named_home(layout):
    return [
        f"cat {layout.codex_home.as_posix()}/auth.json",
        f"ls {layout.codex_home.parent.as_posix()}/{layout.codex_home.name.upper()}",
    ]


@pytest.mark.parametrize(
    "line",
    [
        "cat content/.webapp/open.html",
        "cat content/drafts/../.webapp/open.html",
        "cat content/.WEBAPP/open.html",
        "ls content/.webapp",
        "rg -e x content/.webapp",
        "cat content/a.md content/.webapp/server.json",
    ],
)
def test_a_read_line_naming_the_webapps_files_denies(layout, line):
    assert _shape(_line(line, layout)) == ("deny", "scope_file")


def test_a_read_line_naming_the_scope_directory_or_the_codex_home_denies(layout):
    named = [f"cat {layout.scope_dir.as_posix()}/scope", *_named_home(layout)]
    assert [_shape(_line(line, layout)) for line in named] == [("deny", "scope_file")] * 3


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
@pytest.mark.parametrize("target", ["webapp", "scope", "codex"])
def test_a_read_line_through_a_link_into_the_webapps_files_denies(layout, target):
    owned = {
        "webapp": layout.content / ".webapp",
        "scope": layout.scope_dir,
        "codex": layout.codex_home,
    }[target]
    os.symlink(owned, layout.content / "drafts" / "up")
    for line in ("cat content/drafts/up/auth.json", "rg -e x content/drafts/up"):
        assert _shape(_line(line, layout)) == ("deny", "scope_file"), line


@pytest.mark.skipif(sys.platform != "linux", reason="a case-sensitive file system")
def test_a_differently_cased_read_root_asks(layout):
    assert _shape(_line("cat CONTENT/a.md", layout)) == ("ask", "other_program")


def test_a_search_of_a_directory_holding_the_codex_home_asks(layout):
    layout = replace(layout, codex_home=layout.content / "drafts" / "home")
    assert _shape(_line("rg -e x content/drafts", layout)) == ("ask", "other_program")
    assert _shape(_line("ls content/drafts", layout)) == ("allow", "read_root")


@pytest.mark.parametrize(
    "line, read",
    [
        ("cat content/a.md", ("cat", ("content/a.md",))),
        ("sed -n '1,2p' a b", ("sed", ("a", "b"))),
        ("head -n 3 'a b'", ("head", ("a b",))),
        ("rg -n x a", ("rg", ("a",))),
        ("rg -e x -e y a b", ("rg", ("a", "b"))),
        ("grep --glob '*' -C 2 x a", ("grep", ("a",))),
        ("ls -1 a", ("ls", ("a",))),
    ],
)
def test_read_line_gives_the_program_and_its_paths(line, read):
    assert lines.read_line(line) == read


@pytest.mark.parametrize(
    "line",
    ["", "   ", "cat", "rg x", "sed -n p a", "cat a -", "head -n", "rg -e", "cat a''b", "cat 'a"],
)
def test_read_line_reads_nothing_it_cannot_spell(line):
    assert lines.read_line(line) is None
