import importlib
import os
import sys
from pathlib import Path

import pytest

from chitragupta.core.policy import lines, reach
from chitragupta.core.policy.actions import Command, Layout, Tool
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, TERMINAL, Scope

PRIVATE_DENIES = {("deny", r) for r in ("scope_file", "expansion", "moved", "above_private")}

DRAFT = Path("content", "drafts", "rag", "survey.md").as_posix()
SCOPES = [READ, Scope(DRAFT)]


@pytest.fixture
def layout(tmp_path):
    root = tmp_path / "project"
    content = root / "content"
    (content / "drafts" / "rag" / "figures").mkdir(parents=True)
    (tmp_path / "state" / "chitragupta" / "5f0c2a9e41b7d3a8").mkdir(parents=True)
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
        drafts=content / "drafts",
        dossiers=content / "dossiers",
        rendered=content / "rendered",
        review=content / "review",
        runtime_dir=tmp_path / "state" / "chitragupta" / "5f0c2a9e41b7d3a8",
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
    "grep -n x content/a.md",
    "grep -e foo -e bar content/a.md content/drafts/b.md",
    "grep -l -c -w -F 'a b, c' content/a.md",
    "grep -C 3 -A 2 -B 1 -m 5 x content/a.md",
    "grep -e -n content/a.md",
    "grep -i -e 'a;b' content/a.md .agents/skills/x/SKILL.md",
    "cat CLAUDE.md",
    "cat content/../CLAUDE.md",
    "cat content/drafts/../../CLAUDE.md",
    "cat papers/a.pdf",
    "cat content/a.md CLAUDE.md",
    "cat .claude/skills-common/references/genre-steps.md",
    "head -n 40 docs/writing-standards/genres/textbook-chapter.md",
    "ls .",
    "ls docs",
    "cat content/a.md\tCLAUDE.md",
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
    "cat ../outside.md",
    "cat content/../../outside.md",
    "cat content/a.md /etc/passwd",
    "cat content/a.md\t../outside.md",
    "cat /etc/passwd",
    "ls",
    "cat",
    "grep -e x",
    "sed -n 1p",
    "head -n 5",
    "cat -v content/a.md",
    "cat -- content/a.md",
    "cat - content/a.md",
    "cat content/a.md -n",
    "grep x content/a.md -n",
    "grep -f content/a.md content/b.md",
    "grep -in x content/a.md",
    "grep -C3 x content/a.md",
    "grep -m x y content/a.md",
    "grep x content/a.md --glob=x",
    "grep foo,../../x content/a.md",
    "grep -e x,../../y content/a.md",
    "grep ‘x’ content/a.md",
    "grep ‐n x content/a.md",
    "grep x '-n' content/a.md",
    "grep foo",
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
    "ls -la content",
    "ls --color content",
    "wc -l content/a.md",
    "nl content/a.md",
    "less content/a.md",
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
    "cat 'content/*.md'",
    "cat 'content/a?.md'",
    "cat 'content/[ab].md'",
    "cat content/ä.md",
    "cat 'content/ä.md'",
    "cat\u00a0content/a.md",
    "cat C:\\project\\content\\a.md",
    "cat C:/project/content/a.md",
    "cat content\\..\\..\\x",
    "cat 'content\\a.md'",
    "cat '-n' content/a.md",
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
        "grep x content/a.md && ls",
        "RIPGREP_CONFIG_PATH=content/a.md grep x content/drafts",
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
        "cat ../state/chitragupta/5f0c2a9e41b7d3a8/open.html",
        "cat content/drafts/../../../state/chitragupta/5f0c2a9e41b7d3a8/open.html",
        "cat ../STATE/chitragupta/5f0c2a9e41b7d3a8/open.html",
        "ls ../state/chitragupta",
        "grep -e x ../state/chitragupta/5f0c2a9e41b7d3a8/server.json",
        "cat content/a.md ../state/chitragupta/5f0c2a9e41b7d3a8/server.json",
    ],
)
def test_a_read_line_naming_the_webapps_files_denies(layout, line):
    assert _shape(_line(line, layout)) == ("deny", "scope_file")


def test_a_read_line_in_contents_old_webapp_directory_is_a_read_like_any_other(layout):
    (layout.content / ".webapp").mkdir()
    decision = _line("cat content/.webapp/server.json", layout)
    assert decision.reason != "scope_file" and decision.verdict != "deny"


def test_a_read_line_naming_the_scope_directory_or_the_codex_dir_denies(layout):
    named = [f"cat {layout.scope_dir.as_posix()}/scope", *_named_home(layout)]
    assert [_shape(_line(line, layout)) for line in named] == [("deny", "scope_file")] * 3


def _link(target, link):
    if sys.platform == "win32":
        importlib.import_module("_winapi").CreateJunction(str(target), str(link))
    else:
        os.symlink(target, link)


@pytest.mark.parametrize("target", ["webapp", "scope", "codex"])
def test_a_read_line_through_a_link_into_the_webapps_files_denies(layout, target):
    owned = {
        "webapp": layout.runtime_dir,
        "scope": layout.scope_dir,
        "codex": layout.codex_home,
    }[target]
    _link(owned, layout.content / "drafts" / "up")
    for line in ("cat content/drafts/up/auth.json", "grep -e x content/drafts/up/auth.json"):
        assert _shape(_line(line, layout)) == ("deny", "scope_file"), line


SEARCHES = ["grep -n x content/drafts", "grep -e x content/a.md content"]
RECURSIVE = [
    "rg x content/drafts",
    "rg -n -e x content/drafts/rag/survey.md",
    "rg --follow x content/drafts",
    "/usr/bin/rg x content/a.md",
    "rg.exe x content/a.md",
    "grep -rn x content/drafts",
    "grep -nR x content/drafts",
    "rgrep x content/a.md",
]


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize("line", SEARCHES)
def test_a_search_of_a_directory_asks_for_one_call_only(layout, scope, line):
    decision = _line(line, layout, scope)
    assert _shape(decision) == ("ask", "read_outside")
    assert decision.grant is None
    assert decision.answers == ("once", "deny")


def _once_only(decision):
    return _shape(decision) == ("ask", "read_outside") and decision.answers == ("once", "deny")


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize("line", RECURSIVE)
def test_a_recursive_search_inside_the_root_asks_for_one_call_only(layout, scope, line):
    decision = _line(line, layout, scope)
    assert _once_only(decision)
    assert decision.grant is None


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_a_search_through_a_link_planted_under_content_never_allows(layout):
    os.symlink(layout.runtime_dir, layout.content / "drafts" / "up")
    for line in ("rg x content/drafts", "grep -r x content/drafts", "grep x content/drafts/up"):
        assert _line(line, layout).verdict != "allow", line


@pytest.mark.skipif(sys.platform != "linux", reason="a case-sensitive file system")
def test_a_differently_cased_read_root_asks(layout):
    folded = (Path(str(layout.root).upper()) / "a.md").as_posix()
    assert _shape(_line(f"cat {folded}", layout)) == ("ask", "other_program")


@pytest.mark.parametrize(
    "line, read",
    [
        ("cat content/a.md", ("cat", ("content/a.md",))),
        ("sed -n '1,2p' a b", ("sed", ("a", "b"))),
        ("head -n 3 'a b'", ("head", ("a b",))),
        ("grep -n x a", ("grep", ("a",))),
        ("grep -e x -e y a b", ("grep", ("a", "b"))),
        ("grep --glob '*' -C 2 x a", ("grep", ("a",))),
        ("ls -1 a", ("ls", ("a",))),
    ],
)
def test_read_line_gives_the_program_and_its_paths(line, read):
    assert lines.read_line(line) == read


@pytest.mark.parametrize(
    "line",
    [
        "",
        "   ",
        "cat",
        "grep x",
        "rg x a",
        "sed -n p a",
        "cat a -",
        "head -n",
        "grep -e",
        "cat a''b",
        "cat 'a",
    ],
)
def test_read_line_reads_nothing_it_cannot_spell(line):
    assert lines.read_line(line) is None


def test_a_glob_the_rule_cannot_follow_denies_under_every_harness(layout):
    assert decide(Command('grep "a|b(c)*" content/a.md'), READ, layout).verdict == "deny"


def test_a_search_glob_that_reaches_nothing_private_asks_for_one_call_only(layout):
    assert _once_only(decide(Command("rg -g '**' x content"), READ, layout))


@pytest.mark.parametrize(
    "line",
    [
        "rg x content",
        "rg -L x content",
        "grep -r x content",
        "grep -R x content",
        "grep --recursive x content",
        "grep --dereference-recursive x content",
        "grep --directories=recurse x content",
        "egrep -r x content",
        "ls -R content",
        "find content -name x",
        "find content -name '*.md'",
        "grep -r x content/drafts",
        "rg x",
        "rg x .",
        "grep -r x",
        "find",
        "fd x content",
        "tree content",
        "du -a content",
    ],
)
def test_a_recursive_search_over_the_project_asks_for_one_call_only(layout, line):
    assert _once_only(_line(line, layout))


@pytest.mark.parametrize(
    "line",
    [
        "rg x ~",
        "grep -r x ..",
        "cd content && rg x",
        "cd content; grep -r x .",
        "find ~ -name x",
        "rg x content ~",
        "rg x $HOME",
        "rg x content/$X",
        "rg --ignore-file=~/.x x content",
        "grep -d recurse x content",
    ],
)
def test_a_recursive_search_that_may_leave_the_project_or_move_denies(layout, line):
    assert _line(line, layout).verdict == "deny", line


@pytest.mark.parametrize(
    "line", ["cat ~/notes.md", "cat $HOME/x", "cat $'content/a.md'", "cat 'content/~/a.md'"]
)
def test_a_read_line_holding_an_expansion_it_cannot_read_denies(layout, line):
    assert _shape(_line(line, layout)) in PRIVATE_DENIES


@pytest.mark.parametrize(
    "line",
    [
        "find content -delete",
        "find content -exec rm {} +",
        "find content -execdir rm {} +",
        "find content -ok rm {} ;",
        "find content -okdir rm {} ;",
        "find content -fprint /tmp/x",
        "find content -fprint0 x",
        "find content -fprintf x %p",
        "find content -fls x",
        "fd x -x sh -c y",
        "fd x -X rm",
        "fd x --exec rm",
        "fd x --exec-batch rm",
        "rg --pre ./script x content",
        "rg --pre=./script x content",
        "rg --pre-glob '*.gz' x content",
        "rg --search-zip x content",
        "rg -z x content",
        "rg -nz x content",
        "rg --line x content",
        "ack --pager less x content",
        "ack --pager=less x content",
        "ag --pager less x content",
        "tree -o out content",
        "git grep -O x",
        "git grep --open-files-in-pager x",
        "grep -r --unknown x content",
        "grep --rec x content",
    ],
)
def test_a_search_with_an_option_that_is_not_a_listed_read_is_not_read(layout, line):
    decision = _line(line, layout)
    assert decision.reason != "read_outside", line
    assert _shape(decision) in {("ask", "other_program"), ("ask", "not_plain")} or (
        decision.verdict == "deny"
    ), line
    assert decision.grant is None


@pytest.mark.parametrize(
    "line",
    [
        "find content -fprint ~/x",
        "find content -fprint /tmp/x",
        "find content -fprintf ../x %p",
        "find content -exec cp {} /tmp/x ;",
        "rg --pre=/usr/bin/x x content",
    ],
)
def test_a_search_option_that_runs_or_writes_outside_the_project_denies(layout, line):
    assert _line(line, layout).verdict == "deny", line


@pytest.mark.parametrize(
    "line",
    [
        "rg -n x content",
        "grep -rn x content/drafts",
        "find content -name '*.md' -type f",
        "fd -e md x content",
        "rg -i -g '*.md' --hidden x content",
        "grep -r --include=a.md x content",
        "ls -Rla content/drafts",
        "tree -L 2 content",
        "du -sh content",
        "ag -i x content",
    ],
)
def test_a_search_with_only_listed_read_options_asks_once_only(layout, line):
    assert _once_only(_line(line, layout)), line


@pytest.mark.parametrize(
    "line",
    [
        "git -c core.pager=x grep y",
        "git --git-dir=/x grep y",
        "git -C ~ grep x",
        "git --no-pager grep x",
        "git -P grep x",
        "git --exec-path=/x grep y",
        "git log -p",
        "git grep x",
        "git grep -n x content",
        "ack x content",
        "RIPGREP_CONFIG_PATH=x rg y content",
        "env RIPGREP_CONFIG_PATH=x rg y content",
        "env ACK_OPTIONS=--pager=x ack y content",
        "env GREP_OPTIONS=-r grep -r x content",
        "env FD_X=1 fd x content",
        "env GIT_PAGER=x git grep y",
        "env PAGER=x rg y content",
        "env LESSOPEN=x rg y content",
        "env X=y rg y content",
    ],
)
def test_a_search_that_config_or_the_environment_could_steer_is_not_read(layout, line):
    assert _line(line, layout).reason != "read_outside", line


@pytest.mark.parametrize(
    "line",
    [
        "env RIPGREP_CONFIG_PATH=/tmp/x rg y content",
        "git --git-dir=/tmp/x grep y",
        "git --exec-path=/tmp grep y",
    ],
)
def test_a_steered_search_naming_a_path_outside_the_project_denies(layout, line):
    assert _line(line, layout).verdict == "deny", line


@pytest.mark.parametrize(
    "line", ["rg -n x content", "find content -name '*.md'", "rg -- -x content"]
)
def test_an_unsteered_search_still_asks_once_only(layout, line):
    assert _once_only(_line(line, layout)), line


def test_names_above_denies_a_word_that_cannot_resolve(layout):
    assert reach.names_above("cat 'a\x00b'", layout)


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize(
    "line",
    [
        "cat config.toml",
        "head -n 3 ./config.toml",
        "grep -n key config.toml",
        "sed -n 1p content/../config.toml",
        "cat content/a.md config.toml",
        "ls config.toml",
    ],
)
def test_a_read_line_naming_the_roots_config_denies(layout, scope, line):
    (layout.root / "config.toml").write_text("[llm]\n", encoding="utf-8")
    assert _shape(_line(line, layout, scope)) == ("deny", "secret_file")


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize(
    "line",
    [
        "cat .env",
        "head -n 3 sub/.env.production",
        "cat .git/config",
        "ls .git",
        "grep -n url .git/config",
        "sed -n 1p vendor/lib/.git",
        "cat content/a.md .envrc",
    ],
)
def test_a_read_line_naming_an_env_file_or_git_denies(layout, scope, line):
    (layout.root / ".git").mkdir()
    (layout.root / ".git" / "config").write_text("[core]\n", encoding="utf-8")
    (layout.root / "vendor" / "lib").mkdir(parents=True)
    (layout.root / "vendor" / "lib" / ".git").write_text("gitdir: x\n", encoding="utf-8")
    assert _shape(_line(line, layout, scope)) == ("deny", "secret_file")


@pytest.mark.parametrize("scope", [*SCOPES, TERMINAL])
@pytest.mark.parametrize(
    "line",
    [
        "rg KEY .",
        "rg KEY content",
        "grep -r KEY .",
        "grep -rn url content",
        "find . -name x",
        "ls -R .",
    ],
)
def test_a_shell_search_over_a_tree_holding_secrets_asks_and_never_allows(layout, scope, line):
    (layout.root / ".env").write_text("KEY=x\n", encoding="utf-8")
    (layout.root / ".git").mkdir()
    (layout.content / "sub").mkdir()
    (layout.content / "sub" / ".env.local").write_text("KEY=x\n", encoding="utf-8")
    (layout.content / "sub" / ".git").write_text("gitdir: x\n", encoding="utf-8")
    decision = _line(line, layout, scope)
    assert decision.verdict == "ask"


@pytest.mark.parametrize("scope", [*SCOPES, TERMINAL])
@pytest.mark.parametrize("tool", ["Glob", "Grep"])
def test_claude_codes_search_tools_still_ask(layout, scope, tool):
    (layout.root / ".env").write_text("KEY=x\n", encoding="utf-8")
    assert decide(Tool(tool), scope, layout).verdict == "ask"
