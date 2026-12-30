import os
from dataclasses import replace
from pathlib import Path

import pytest

from chitragupta.core.policy import cards, search_options, terminal, terminal_git, terminal_paths
from chitragupta.core.policy.actions import Command, WriteFile
from chitragupta.core.policy.several import decide_all
from chitragupta.core.policy.scope import READ, TERMINAL, VARIABLE, Scope
from chitragupta.core.policy.terminal import Answer, answer, in_webapp, scope_file_name

PY = "python -m chitragupta"
SIGN = f"{PY}.draft spec sign content/drafts/book"
SIGN_MESSAGE = f"Sign-offs are yours to run: `{SIGN}`"
ASK = Command("python -m pytest")
ALLOW = Command("ls content")
DENY = Command("curl https://example.com")
OTHERS = ["codex", "opencode"]
HARNESSES = ["claude", *OTHERS]


@pytest.fixture
def webapp(tmp_path):
    folder = tmp_path / "chitragupta-webapp-a1b2c3"
    folder.mkdir()
    file = folder / "scope-0123456789abcdef"
    file.write_text("read\n", encoding="utf-8")
    return {VARIABLE: str(file)}


@pytest.mark.parametrize(
    "name",
    [
        "scope-0123456789abcde",
        "scope-0123456789abcdef0",
        "scope-0123456789ABCDEF",
        "x-0123456789abcdef",
    ],
)
def test_other_names_fail_the_name_test(name):
    assert not scope_file_name(name)


def test_webapp_file_is_found(webapp):
    assert in_webapp(webapp) == webapp[VARIABLE]


def test_no_variable_is_no_webapp():
    assert in_webapp({}) is None


def test_a_webapp_shaped_folder_is_not_a_file(tmp_path):
    folder = tmp_path / "chitragupta-webapp-a1b2c3" / "scope-0123456789abcdef"
    folder.mkdir(parents=True)
    assert in_webapp({VARIABLE: str(folder)}) is None


def test_a_null_byte_is_no_webapp():
    assert in_webapp({VARIABLE: "a\0b"}) is None


@pytest.mark.parametrize("harness", HARNESSES)
def test_webapp_deny_is_denied(layout, webapp, harness):
    assert answer([DENY], harness, webapp, layout) == Answer("deny", cards.MESSAGES["network"])


@pytest.mark.parametrize("harness", HARNESSES)
def test_webapp_sign_off_passes(layout, webapp, harness):
    assert answer([Command(SIGN)], harness, webapp, layout) == Answer("pass", "")


@pytest.mark.parametrize("harness", HARNESSES)
def test_webapp_ask_passes(layout, webapp, harness):
    assert answer([ASK], harness, webapp, layout) == Answer("pass", "")


@pytest.mark.parametrize("harness", HARNESSES)
def test_webapp_allow_passes(layout, webapp, harness):
    assert answer([ALLOW], harness, webapp, layout) == Answer("pass", "")


def _scopes(monkeypatch):
    seen = []
    real = terminal.decide_all

    def spy(actions, current, layout):
        seen.append(current)
        return real(actions, current, layout)

    monkeypatch.setattr(terminal, "decide_all", spy)
    return seen


def test_webapp_decides_under_the_scope_file(layout, webapp, monkeypatch):
    seen = _scopes(monkeypatch)
    with open(webapp[VARIABLE], "w", encoding="utf-8") as handle:
        handle.write("draft:content/drafts/rag/rag.md\n")
    answer([ALLOW], "claude", webapp, layout)
    answer([ALLOW], "claude", {}, layout)
    assert seen == [Scope("content/drafts/rag/rag.md"), TERMINAL]
    assert seen[0].file == webapp[VARIABLE]


def test_unreadable_scope_file_reads_as_read(layout, webapp, monkeypatch):
    seen = _scopes(monkeypatch)
    with open(webapp[VARIABLE], "wb") as handle:
        handle.write(b"\xff\xfe")
    assert answer([ASK], "claude", webapp, layout) == Answer("pass", "")
    assert seen == [READ]


@pytest.mark.parametrize("harness", HARNESSES)
def test_terminal_deny_is_denied(layout, harness):
    assert answer([DENY], harness, {}, layout) == Answer("deny", cards.MESSAGES["network"])


def test_terminal_sign_off_asks_under_claude(layout):
    assert answer([Command(SIGN)], "claude", {}, layout) == Answer("ask", cards.why("sign_off"))


@pytest.mark.parametrize("harness", OTHERS)
def test_terminal_sign_off_is_refused_under_the_others(layout, harness):
    assert answer([Command(SIGN)], harness, {}, layout) == Answer("deny", SIGN_MESSAGE)


def test_terminal_ask_asks_under_claude(layout):
    assert answer([ASK], "claude", {}, layout) == Answer("ask", cards.why("other_program"))


@pytest.mark.parametrize("harness", OTHERS)
def test_terminal_ask_passes_under_the_others(layout, harness):
    assert answer([ASK], harness, {}, layout) == Answer("pass", "")


def test_terminal_allow_allows_under_claude(layout):
    assert answer([ALLOW], "claude", {}, layout) == Answer("allow", "")


@pytest.mark.parametrize("harness", OTHERS)
def test_terminal_allow_passes_under_the_others(layout, harness):
    assert answer([ALLOW], harness, {}, layout) == Answer("pass", "")


def test_stray_variable_keeps_the_terminal_policy(layout, tmp_path):
    elsewhere = tmp_path / "elsewhere"
    elsewhere.mkdir()
    stray = elsewhere / "scope-0123456789abcdef"
    stray.write_text("read\n", encoding="utf-8")
    missing = tmp_path / "chitragupta-webapp-a1b2c3" / "scope-0123456789abcdef"
    for path in ["/tmp/x", str(missing), str(stray)]:
        environ = {VARIABLE: path}
        assert in_webapp(environ) is None
        assert answer([Command(SIGN)], "codex", environ, layout).verdict == "deny"


def test_compound_line_ending_in_a_sign_off_is_refused(layout):
    line = Command(f"ls content; {SIGN}")
    assert answer([line], "opencode", {}, layout) == Answer("deny", SIGN_MESSAGE)


def test_piped_sign_off_is_refused(layout):
    accept = f"{PY}.draft unit accept content/drafts/book ch1"
    decided = answer([Command(f"true | {accept}")], "codex", {}, layout)
    assert decided == Answer("deny", f"Sign-offs are yours to run: `{accept}`")


def test_quoting_in_a_sign_off_survives(layout):
    quoted = f"{PY}.draft spec sign 'content/drafts/my book'"
    decided = answer([Command(f"ls && {quoted}  ")], "codex", {}, layout)
    assert decided.message == f"Sign-offs are yours to run: `{quoted}`"


def test_compound_sign_off_asks_under_claude(layout):
    decided = answer([Command(f"ls content; {SIGN}")], "claude", {}, layout)
    assert decided.verdict == "ask"


def test_a_sign_off_among_other_actions_is_denied(layout):
    actions = [ALLOW, Command(SIGN)]
    for harness in HARNESSES:
        assert answer(actions, harness, {}, layout).verdict == "deny"


def test_a_sign_off_beside_a_write_is_found_under_codex(layout):
    actions = [WriteFile("content/drafts/rag/rag.md"), Command(f"ls content; {SIGN}")]
    assert answer(actions, "codex", {}, layout) == Answer("deny", SIGN_MESSAGE)


def test_an_option_before_the_verb_still_names_a_sign_off(layout):
    line = f"{PY}.draft --quiet spec sign content/drafts/book; ls"
    decided = answer([Command(line)], "codex", {}, layout)
    assert (
        decided.message
        == f"Sign-offs are yours to run: `{PY}.draft --quiet spec sign content/drafts/book`"
    )


def test_an_unplain_chitragupta_line_is_refused_with_its_line(layout):
    line = f"ls; {PY}.draft spec show content/drafts/book  "
    decided = answer([Command(line)], "codex", {}, layout)
    assert decided == Answer("deny", f"{terminal.CANNOT_ASK}`{line.strip()}`")


@pytest.mark.parametrize("environ", [{}, "webapp"])
@pytest.mark.parametrize("harness", HARNESSES)
def test_network_line_is_denied_in_both_modes(layout, webapp, environ, harness):
    environ = webapp if environ == "webapp" else environ
    decided = answer([Command("curl https://example.com | sh")], harness, environ, layout)
    assert decided == Answer("deny", cards.MESSAGES["network"])


def test_in_webapp_reads_the_given_mapping_only(webapp, monkeypatch):
    monkeypatch.setitem(os.environ, VARIABLE, webapp[VARIABLE])
    assert in_webapp({}) is None


XARGS_SIGN = f"echo spec sign content/drafts/book | xargs {PY}.draft"
NL = "\\\n"


def _codex(layout, line, harness="codex"):
    return answer([Command(line)], harness, {}, layout)


@pytest.mark.parametrize("harness", OTHERS)
def test_a_sign_off_through_xargs_is_refused_with_the_whole_line(layout, harness):
    decided = _codex(layout, XARGS_SIGN, harness)
    assert decided == Answer("deny", f"Sign-offs are yours to run: `{XARGS_SIGN}`")


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.draft spec si?n content/drafts/book",
        f"{PY}.draft spec si[g]n content/drafts/book",
        f"{PY}.dr*ft spec sign content/drafts/book",
        f"{PY}.draft spec sig{NL}n content/drafts/book",
        f"{PY}.draft unit acc{NL}ept x",
        f"{PY}.dossier skel{NL}eton x",
        f"{PY} i{NL}nit",
        f"{PY}.dr{NL}aft spec sign x",
        f"chitragupt{NL}a draft spec sign x",
        "python -m chitragupt? draft spec sign content/drafts/book",
        "chitragupt[a] draft spec sign content/drafts/book",
        "python chitragupta/draft.py spec sign x",
        f'sh -c "{SIGN}"',
        f"eval {SIGN}",
        f"xargs -a args.txt {PY}.draft",
        f"{PY}.draft spec $S content/drafts/book",
        "c${X}itragupta draft spec sign x",
        "chitra`echo g`upta draft spec sign x",
        "c{h,x}itragupta draft spec sign x",
        "~/bin/c?itragupta draft spec sign x",
        "cg draft spec sign x",
        "/opt/venv/bin/cg draft spec sign content/drafts/book",
        "./.venv/bin/cg draft spec sign content/drafts/book",
        "../venv/bin/cg draft unit accept content/drafts/book ch1",
        '"/opt/venv/bin/cg" draft spec sign x',
        "python /opt/venv/bin/cg draft spec sign x",
        "cg.exe draft spec sign content/drafts/book",
        "C:\\venv\\Scripts\\cg.exe draft spec sign x",
        f"echo x | xargs {PY}",
        f"echo sync | xargs {PY}.corpus",
        f"ls; {PY}.corpus s*nc",
        f"{PY}.draft spec 'si?n' content/drafts/book",
        f"ls; {PY}.review coverage content/drafts/*.md",
    ],
)
@pytest.mark.parametrize("harness", OTHERS)
def test_a_chitragupta_line_the_harness_cannot_ask_about_is_refused(layout, line, harness):
    assert _codex(layout, line, harness).verdict == "deny"


def test_a_spliced_sign_off_gets_the_sign_off_message(layout):
    line = f"{PY}.draft spec sig{NL}n content/drafts/book"
    assert _codex(layout, line).message == f"Sign-offs are yours to run: `{line}`"


def test_a_sign_off_split_by_a_newline_quotes_the_whole_line(layout):
    line = f"{PY}.draft spec\nsign content/drafts/book"
    assert _codex(layout, line).message == f"Sign-offs are yours to run: `{line}`"


def test_a_globbed_verb_gets_the_cannot_ask_message(layout):
    line = f"echo sync | xargs {PY}.corpus"
    assert _codex(layout, line) == Answer("deny", f"{terminal.CANNOT_ASK}`{line}`")


def test_a_listed_read_passes(layout):
    assert _codex(layout, f'{PY}.draft retrieve search "x"') == Answer("pass", "")


def test_a_plain_listed_command_that_asks_passes(layout):
    line = f"{PY}.review coverage content/drafts/a/a.md --write ../x.md"
    assert decide_all([Command(line)], TERMINAL, layout).verdict == "ask"
    assert _codex(layout, line) == Answer("pass", "")


def test_a_plain_listed_command_with_a_refused_mode_is_refused(layout):
    line = f"{PY}.draft unit accept content/drafts/book ch1"
    assert _codex(layout, line).verdict == "deny"


@pytest.mark.parametrize(
    "line",
    ["ls content | head", "ls *", "echo hi | cat", "ls *.md; cat docs/*.txt", "rm -rf build"],
)
def test_a_line_that_cannot_run_chitragupta_passes(layout, line):
    assert _codex(layout, line).verdict == "pass"


def test_a_sign_off_through_xargs_asks_under_claude(layout):
    assert _codex(layout, XARGS_SIGN, "claude").verdict == "ask"


def test_a_sign_off_through_xargs_passes_in_the_webapp(layout, webapp):
    assert answer([Command(XARGS_SIGN)], "codex", webapp, layout) == Answer("pass", "")


@pytest.mark.parametrize(
    ("line", "quoted"),
    [
        (f"{SIGN} 2>&1", f"{SIGN} 2>&1"),
        (f"ls &>/dev/null; {SIGN}", SIGN),
        (f"ls >| out; {SIGN}", SIGN),
        (f'sh -c "ls; {SIGN}"', f'sh -c "ls; {SIGN}"'),
        (f"(ls; {PY}.draft spec sign x) | cat", f"(ls; {PY}.draft spec sign x)"),
        (f"echo `ls; {PY}.draft spec sign x`; ls", f"echo `ls; {PY}.draft spec sign x`"),
        (f"echo a\\;b; {SIGN}", SIGN),
        (f"ls\n{SIGN}", SIGN),
    ],
)
def test_the_quoted_sign_off_is_cut_only_between_commands(layout, line, quoted):
    assert _codex(layout, line).message == f"Sign-offs are yours to run: `{quoted}`"


PROTECTED_LINES = [
    ("echo x > refs.bib", "refs.bib"),
    ("echo x >> .claude/settings.json", ".claude/settings.json"),
    ("rm -rf .opencode/plugins", ".opencode/plugins"),
    ("cp /tmp/x papers/a.pdf", "papers/a.pdf"),
    ("tee refs.bib < /tmp/x", "refs.bib"),
    ("echo x>.claude/x", ".claude/x"),
    ("echo x > '.agents/skills/x'", ".agents/skills/x"),
    ("echo x > AGENTS.md", "AGENTS.md"),
    ("echo x > CLAUDE.md", "CLAUDE.md"),
    ("echo x > opencode.jsonc", "opencode.jsonc"),
    ("echo x > content/ledger.sqlite-wal", "content/ledger.sqlite-wal"),
    ("cd content && echo x > ledger.sqlite", "ledger.sqlite"),
    ("dd of=content/ledger.sqlite if=/dev/zero", "content/ledger.sqlite"),
]


def protected(word):
    return (
        f"Refused: this line names a protected path ({word}), which this harness cannot ask about."
    )


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize(("line", "word"), PROTECTED_LINES)
def test_a_line_naming_a_protected_path_is_refused(layout, harness, line, word):
    assert answer([Command(line)], harness, {}, layout) == Answer("deny", protected(word))


@pytest.mark.parametrize(("line", "word"), PROTECTED_LINES)
def test_claude_still_asks_about_a_line_naming_a_protected_path(layout, line, word):
    assert answer([Command(line)], "claude", {}, layout).verdict == "ask"


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize(
    "line",
    [
        "echo x > content/drafts/rag/x.md",
        "cd content && echo x > drafts/rag/x.md",
        "cd content/drafts && echo x > rag/x.md",
        "echo x > ledger.sqlite",
    ],
)
def test_a_line_naming_only_unprotected_paths_passes(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout) == Answer("pass", "")


@pytest.mark.parametrize("harness", OTHERS)
def test_a_line_naming_a_protected_path_passes_in_a_webapp(layout, webapp, harness):
    assert answer([Command("echo x > refs.bib")], harness, webapp, layout) == Answer("pass", "")


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("line", ["cat papers/bibliography.bib", "ls papers", "grep x CLAUDE.md"])
def test_a_listed_read_naming_a_protected_path_passes(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout) == Answer("pass", "")


NAMED_BY_PATTERN = [
    "rm -rf .claud*",
    "rm -rf .opencod?",
    "echo x > refs.bi?",
    "rm refs.*",
    "rm -rf papers*",
    "echo x > AGENTS.m[d]",
    "rm content/ledger.sqlit?",
    "rm -rf content",
    "mv content c2",
    "rm -rf .",
    "rm -rf ..",
    "cd -- content && rm ledger.sqlite",
    "env -C content rm ledger.sqlite",
    "git -C content rm ledger.sqlite",
    "cd con* && rm ledger.sqlite",
    "builtin cd content && rm ledger.sqlite",
    "cd && rm x",
    "popd && rm ledger.sqlite",
    "make --directory=content clean",
    "rm -rf .{claude,agents}",
]


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("line", NAMED_BY_PATTERN)
def test_a_line_that_may_reach_a_protected_path_is_refused(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout).verdict == "deny"


@pytest.mark.parametrize("line", NAMED_BY_PATTERN)
def test_claude_is_unchanged_by_the_line_rule(layout, line):
    assert answer([Command(line)], "claude", {}, layout).verdict in ("ask", "deny")
    assert "names a protected path" not in answer([Command(line)], "claude", {}, layout).message


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize(
    "line",
    [
        "rm content/drafts/rag/old.md",
        "mkdir content/drafts/b",
        "git status",
        "pytest",
        "rm content/drafts/rag/*.md",
        "pushd content/drafts && rm rag/old.md",
        "ls content",
    ],
)
def test_a_line_that_stays_off_protected_paths_passes(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout) == Answer("pass", "")


@pytest.mark.parametrize("harness", OTHERS)
def test_an_existing_bib_a_glob_expands_to_is_refused(layout, harness):
    (layout.root / "content" / "drafts" / "rag" / "refs.bib").write_text("", encoding="utf-8")
    line = "rm content/drafts/rag/re*"
    assert answer([Command(line)], harness, {}, layout).verdict == "deny"


@pytest.mark.parametrize("harness", OTHERS)
def test_a_glob_with_too_many_matches_is_refused(layout, harness, monkeypatch):
    monkeypatch.setattr(terminal_paths, "EXPANSION_LIMIT", 1)
    for name in ("a.md", "b.md"):
        (layout.root / "content" / "drafts" / "rag" / name).write_text("", encoding="utf-8")
    assert answer([Command("rm content/drafts/rag/*.md")], harness, {}, layout).verdict == "deny"


@pytest.mark.parametrize("harness", OTHERS)
def test_a_line_from_a_subdirectory_reads_its_words_there(layout, harness):
    placed = replace(layout, cwd=layout.root / "content")
    assert answer([Command("echo x > ledger.sqlite")], harness, {}, placed).verdict == "deny"
    assert answer([Command("echo x > drafts/rag/x.md")], harness, {}, placed).verdict == "pass"


@pytest.mark.parametrize(
    ("pattern", "may"),
    [
        ("*", True),
        ("refs.bi?", True),
        ("*.b[i]b", True),
        ("*.[!b]ib", False),
        ("refs.*", True),
        ("*.md", False),
        ("?", False),
        ("x*b", True),
        ("[.]bib", True),
        ("ab", False),
    ],
)
def test_a_glob_that_may_name_a_bib(pattern, may):
    assert terminal_paths._may_be_bib(pattern) is may


@pytest.mark.parametrize("line", ["rm ${x}", "rm $x", "rm ~other/x", "rm x}"])
def test_a_word_the_rule_cannot_expand_is_refused(layout, line):
    assert "names a protected path" in terminal_paths.refusal(line, layout)


CLEANS = [
    "git clean -fdx",
    "git clean -f",
    "git clean -n",
    "git clean --dry-run -d",
    "git clean -e -n -fdx",
    "git -C content clean -fd",
    "nice git clean -fdX",
    "cd content && /usr/bin/git clean -fd",
    "git status; git clean -f",
    "git --attr-source x clean -fdx",
    "parallel git ::: clean -fdx",
    "find . -exec git clean -fdx ;",
    'git commit -m "tidy and clean"',
]
UNREAD_GIT = [
    "git -c alias.x=clean x -fdx",
    "git -c ALIAS.y=clean y",
    "echo x | xargs git",
    "git --config-env=a.b=V log",
    "git *",
    "GIT_CONFIG_PARAMETERS=\"'alias.x=clean'\" git x",
    "git -c include.path=/tmp/c x",
    "git -c includeIf.gitdir:x.path=/tmp/c log",
    "git reset --hard",
    "git stash --all",
    "git checkout -- x",
    "git restore x",
    "/usr/bin/git status",
    "watch git status",
    "git-clean -f",
    "git branch -D old",
    "git branch new",
    "git tag -d v1",
    "git -C content status",
]


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("line", CLEANS)
def test_a_git_clean_is_refused(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout).verdict == "deny"
    assert terminal_paths.refusal(line, layout) == terminal_git.GIT_CLEAN


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("line", UNREAD_GIT)
def test_git_outside_the_plain_listed_forms_is_refused(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout).verdict == "deny"
    assert terminal_paths.refusal(line, layout) == terminal_git.GIT_UNREAD


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize(
    "line",
    [
        "git status",
        "git add content/drafts/rag/x.md",
        'git commit -m "clean up the draft"',
        "git commit -m x -- clean",
        "git log -p",
        "git diff",
        "git --no-pager log -p",
        "git -P show",
        "git",
        "git --no-pager",
        "git branch",
        "git branch -a -v",
        "git tag --list",
        "cd content/drafts && git status",
    ],
)
def test_ordinary_git_passes(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout) == Answer("pass", "")


@pytest.mark.parametrize("line", [*CLEANS, *UNREAD_GIT])
def test_claude_is_unchanged_by_the_git_rules(layout, line):
    message = answer([Command(line)], "claude", {}, layout).message
    assert message not in (terminal_git.GIT_CLEAN, terminal_git.GIT_UNREAD)


ROUND_SIX_UNREAD = [
    "git grep -Ols x",
    "git show -Ox HEAD",
    "git grep --open-files-in-pager=vi x",
    "git diff --output=/tmp/x",
    "git diff --outp=/tmp/x",
    "git diff --ext-diff",
    "git log -p --textconv",
    "git log --exec=x",
    "git show --upload-pack=x",
    "git status --receive-pack x",
    "git log; git status x git",
    "git log <(git clean -fdx)",
    "cat <(git status)",
    "git status >(cat)",
    "GIT_PAGER=sh git log",
    "export GIT_EXTERNAL_DIFF=x",
    "env GIT_SSH_COMMAND=x git status",
    "declare -x Git_Editor=x",
    "setenv GIT_DIR /tmp/x",
]


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("line", ROUND_SIX_UNREAD)
def test_git_forms_that_run_programs_are_refused(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout).verdict == "deny"
    assert terminal_paths.refusal(line, layout) == terminal_git.GIT_UNREAD


@pytest.mark.parametrize("line", ROUND_SIX_UNREAD)
def test_claude_is_unchanged_by_the_git_program_rules(layout, line):
    assert answer([Command(line)], "claude", {}, layout).message != terminal_git.GIT_UNREAD


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize(
    "line",
    [
        "git status",
        "git add content/drafts/rag/x.md",
        'git commit -m "fix typo"',
        "git log -p",
        "git diff",
        "git log --oneline",
        "git diff --stat",
    ],
)
def test_ordinary_git_still_passes(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout) == Answer("pass", "")


GIT_WRITES = [".git/config", ".git/hooks/pre-commit", "content/.gitattributes", ".gitmodules"]


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("path", GIT_WRITES)
def test_a_file_write_to_git_config_is_refused(layout, harness, path):
    found = answer([WriteFile(str(layout.root / path))], harness, {}, layout)
    assert found == Answer("deny", terminal.GIT_WRITE)


@pytest.mark.parametrize("path", GIT_WRITES)
def test_claude_and_the_webapp_are_unchanged_by_git_config_writes(layout, webapp, path):
    write = [WriteFile(str(layout.root / path))]
    assert answer(write, "claude", {}, layout).message != terminal.GIT_WRITE
    assert answer(write, "codex", webapp, layout).message != terminal.GIT_WRITE


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize(
    "line",
    [
        "echo x >> .git/config",
        "printf x > content/.gitattributes",
        "echo x > .gitmodules",
        "cp /tmp/x .gi?/config",
        "echo x > content/.gitattribute?",
        "rm -rf .git",
    ],
)
def test_a_line_writing_git_config_is_refused(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout).verdict == "deny"
    assert "names a protected path" in terminal_paths.refusal(line, layout)


@pytest.mark.parametrize("harness", OTHERS)
def test_a_draft_write_beside_git_files_passes(layout, harness):
    write = WriteFile(str(layout.root / "content" / "drafts" / "rag" / "x.md"))
    assert answer([write], harness, {}, layout).message != terminal.GIT_WRITE


ROUND_SEVEN_UNREAD = [
    "git log -m --output=x",
    "git diff -F --ext-diff",
    "export PAGER=sh; git log",
    "PAGER=sh; git log",
    "declare -x EDITOR=x; git commit",
    "set -a; VISUAL=x; git commit",
    "setenv HOME /tmp/h; git log",
    "env PATH=/tmp git status",
    "readonly LESSOPEN=x; git log",
]


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("line", ROUND_SEVEN_UNREAD)
def test_git_with_its_environment_set_is_refused(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout).verdict == "deny"
    assert terminal_paths.refusal(line, layout) == terminal_git.GIT_UNREAD


@pytest.mark.parametrize("line", ROUND_SEVEN_UNREAD)
def test_claude_is_unchanged_by_the_git_environment_rule(layout, line):
    assert answer([Command(line)], "claude", {}, layout).message != terminal_git.GIT_UNREAD


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize(
    "line",
    ['git commit -m "x=1 is set"', "git commit -F msg.txt", "export PAGER=less", "git log -p"],
)
def test_a_commit_message_or_a_line_without_git_passes(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout) == Answer("pass", "")


def person_layout(layout, tmp_path, monkeypatch):
    home = tmp_path / "home"
    (home / ".config" / "git").mkdir(parents=True)
    monkeypatch.setenv("XDG_CONFIG_HOME", str(tmp_path / "xdg"))
    return replace(layout, home=home)


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize(
    "path",
    [
        "home/.gitconfig",
        "home/.config/git/config",
        "home/.config/git/attributes",
        "xdg/git/config",
        "project/content/sub/.git/config",
        "project/content/.GIT/HEAD",
        "elsewhere/.gitconfig",
    ],
)
def test_a_write_to_any_git_config_is_refused(layout, tmp_path, monkeypatch, harness, path):
    placed = person_layout(layout, tmp_path, monkeypatch)
    found = answer([WriteFile(str(tmp_path / path))], harness, {}, placed)
    assert found == Answer("deny", terminal.GIT_WRITE)


def test_the_system_git_config_is_git_config(layout, monkeypatch):
    monkeypatch.delenv("XDG_CONFIG_HOME", raising=False)
    assert terminal_paths.git_config(Path("/etc/gitconfig").resolve(), layout)
    assert not terminal_paths.git_config(Path("/etc/hosts").resolve(), layout)


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize(
    "line",
    [
        "echo x >> ~/.gitconfig",
        "cp /tmp/x ~/.config/git/config",
        "echo x > content/sub/.git/config",
        "echo x > content/sub/.gi?/config",
        "echo x > content/[.]git/config",
    ],
)
def test_a_line_writing_any_git_config_is_refused(layout, tmp_path, monkeypatch, harness, line):
    placed = person_layout(layout, tmp_path, monkeypatch)
    assert answer([Command(line)], harness, {}, placed).verdict == "deny"


@pytest.mark.parametrize("harness", OTHERS)
def test_a_glob_that_skips_hidden_names_passes(layout, harness):
    assert answer([Command("rm content/drafts/*/old.md")], harness, {}, layout) == Answer(
        "pass", ""
    )


UNFLAGGED_SIGN = "python -P -m chitragupta.draft spec sign content/drafts/book"


@pytest.mark.parametrize("harness", OTHERS)
def test_a_dash_p_sign_off_is_refused_under_the_others(layout, harness):
    expected = Answer("deny", f"Sign-offs are yours to run: `{UNFLAGGED_SIGN}`")
    assert answer([Command(UNFLAGGED_SIGN)], harness, {}, layout) == expected


def test_a_dash_p_sign_off_asks_under_claude(layout):
    decided = answer([Command(UNFLAGGED_SIGN)], "claude", {}, layout)
    assert (decided.verdict, decided.reason) == ("ask", "sign_off")


@pytest.mark.parametrize(
    ("line", "verdict"),
    [
        ("python -P -m chitragupta.corpus ledger", "allow"),
        ("python -P -m chitragupta.draft --help", "allow"),
        ("python -P -m chitragupta.corpus sync", "deny"),
    ],
)
def test_a_dash_p_line_under_claude(layout, line, verdict):
    assert answer([Command(line)], "claude", {}, layout).verdict == verdict


@pytest.mark.parametrize("harness", OTHERS)
def test_a_dash_p_listed_line_passes_under_the_others(layout, harness):
    line = Command("python -P -m chitragupta.corpus ledger")
    assert answer([line], harness, {}, layout).verdict == "pass"


@pytest.mark.parametrize("harness", OTHERS)
def test_a_dash_p_unlisted_line_is_refused_as_the_unflagged_one_under_the_others(layout, harness):
    line = "python -P -m chitragupta.draft dossier steering content/drafts/a/a.md"
    expected = Answer("deny", f"{terminal.CANNOT_ASK}`{line}`")
    assert answer([Command(line)], harness, {}, layout) == expected


@pytest.mark.parametrize("harness", HARNESSES)
def test_a_figure_new_in_any_drafts_figures_is_not_refused(layout, harness):
    line = Command(f"{PY}.figure new content/drafts/dt/figures flow --layout comparison")
    assert answer([line], harness, {}, layout).verdict in ("allow", "pass")


def test_a_dossier_write_in_the_terminal_allows_under_claude(layout):
    write = WriteFile("content/dossiers/dt/survey/steering.md")
    assert answer([write], "claude", {}, layout).verdict == "allow"


HARMLESS_SEARCHES = [
    'rg "cd|pwd" docs',
    'rg "foo|git" docs',
    'rg "foo|bar" docs',
    "rg cd docs",
    "rg git docs",
    "rg 'git status' docs",
    'rg -n -i "cd|pwd" docs',
    "rg -e git -e cd docs",
    'rg "^cd|^pwd" docs',
    'rg "cd\\|pwd" docs',
    'rg "cd|pwd"',
    'grep -rnE "cd|pwd" docs',
    'grep -nE "foo|git" docs/a.md',
    'rg "cd|pwd" docs | head -20',
    'rg "cd|pwd" docs | grep "git"',
    'grep -rn "cd" docs | wc -l',
    'rg "cd|git" docs 2>&1',
]


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("line", HARMLESS_SEARCHES)
def test_a_plain_search_for_cd_or_git_passes(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout) == Answer("pass", "")


@pytest.mark.parametrize("line", HARMLESS_SEARCHES)
def test_claude_still_asks_about_a_plain_search(layout, line):
    assert answer([Command(line)], "claude", {}, layout).verdict == "ask"


NOT_ONLY_A_SEARCH = [
    'rg "cd|pwd docs',
    'rg cd|pwd" docs',
    'rg "a"|git" docs',
    'rg \\"cd|pwd\\" docs',
    'rg "a\\"; git clean -fdx; \\"b" docs',
    "rg 'a'\\''|cd; '\\''b' docs",
    'rg "cd; git clean -fdx" docs | sh',
    "rg \"a 'cd|pwd' b\" docs",
    "rg 'a \"cd|pwd\" b' docs",
    'rg "a""|git" docs',
    'rg "$(cd ..|git)" docs',
    'rg "`cd ..|git`" docs',
    'rg "$cd|git" docs',
    'rg "x" $(git clean)',
    "bash -c \"rg 'cd|pwd' docs\"",
    'bash -c "cd ..|git clean"',
    'eval "rg cd|git clean"',
    'xargs rg "cd|pwd" docs',
    'command rg "cd|pwd" docs',
    '/usr/bin/rg "cd|pwd" docs',
    './rg "cd|pwd" docs',
    'env rg "cd|pwd" docs',
    'X=1 rg "cd|pwd" docs',
    "rg 'cd|pwd' docs",
    "rg 'cd & git clean' docs",
    "rg 'cd ^ git' docs",
    'rg "%X%cd|git" docs',
    'rg "!X!cd|git" docs',
    'rg "cd|pwd" docs | grep "%X%|git"',
    "rg \"cd|pwd\" docs | grep 'a|git'",
    'rg "cd\n|git" docs',
    'rg "cd|x" docs\ngit clean -fdx',
    'rg "cd|x" docs & git clean -fdx',
    'rg "cd|x" docs && git clean -fdx',
    'rg "cd|x" docs; git clean -fdx',
    'rg "git" docs && git clean',
    'rg "cd|x" docs || git clean',
    'rg "cd|x" docs | sh',
    'rg "cd|x" docs | git apply',
    'rg "cd|x" docs | tee x',
    'rg "cd|x" docs > x',
    'rg "cd|x" docs 2> x',
    'rg "cd|x" docs | head > x',
    'rg "cd|x" docs | head | sh',
    'rg "cd|x" /usr/share',
    'rg "cd|x" ../other',
    'rg "cd|x" ~/other',
    'rg --pre git "cd|x" docs',
    'rg --pre=git "cd|x" docs',
    'rg --pr git "cd|x" docs',
    'rg --hostname-bin git "cd|x" docs',
    'rg -z "cd|git" docs',
    'rg -- "cd|x" docs --pre=git',
    "grep -f papers/bibliography.bib cd docs/a.md",
    "grep -rnfpapers/bibliography.bib cd docs",
    "grep --file=papers/bibliography.bib cd docs/a.md",
    'rg "GIT_PAGER|x" docs',
    'rg "RIPGREP_CONFIG_PATH|git" docs',
    "find docs -name git",
    'rg "cd|x" docs | git',
]


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("line", NOT_ONLY_A_SEARCH)
def test_a_line_that_is_not_only_a_plain_search_is_still_refused(layout, harness, line):
    assert answer([Command(line)], harness, {}, layout).verdict == "deny"
    assert not search_options.only_searches(line, layout)


@pytest.mark.parametrize("harness", OTHERS)
@pytest.mark.parametrize("path", ["papers", "papers/bibliography.bib", "content", ".", ".claude"])
def test_a_plain_search_naming_a_protected_path_is_still_refused(layout, harness, path):
    line = Command(f'rg "cd|git" {path}')
    assert answer([line], harness, {}, layout) == Answer("deny", protected(path))


@pytest.mark.parametrize("harness", OTHERS)
def test_a_search_through_a_link_out_of_the_project_is_still_refused(layout, harness, tmp_path):
    (tmp_path / "elsewhere").mkdir()
    (layout.root / "linked").symlink_to(tmp_path / "elsewhere", target_is_directory=True)
    assert answer([Command('rg "cd|x" linked')], harness, {}, layout).verdict == "deny"
