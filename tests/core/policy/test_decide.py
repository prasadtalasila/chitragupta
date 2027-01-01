import os
import sys
from pathlib import Path

import pytest

from chitragupta.core.policy import rows
from chitragupta.core.policy.actions import Command, Network, ReadFile, Tool, WriteFile
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, TERMINAL, Scope

PRIVATE_DENIES = {("deny", r) for r in ("scope_file", "expansion", "moved", "above_private")}

DRAFT = Path("content", "drafts", "rag", "survey.md")
NOTES = Path("content", "notes.md")
SCOPES = [READ, Scope(DRAFT.as_posix())]
PY = "python -m chitragupta"
ONE_CALL = {"not_plain", "every_time", "sign_off", "read_outside", "unknown_tool"}


def _line(line, layout, scope=READ):
    return decide(Command(line), scope, layout)


def _shape(decision):
    return decision.verdict, decision.reason


def _read_words(row):
    return "--check x" if row.verb == "figure sync" else "x"


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize("row", [row for row in rows.ROWS if row.read])
def test_every_read_entry_allows_under_every_scope(layout, scope, row):
    decision = _line(f"{row.entry} {_read_words(row)}", layout, scope)
    assert _shape(decision) == ("allow", "listed")
    assert decision.row == rows.base_row(row.verb).number


DENIED_SPELLINGS = [
    "chitragupta corpus sync",
    "cg corpus sync --reparse",
    f"{PY} corpus sync --remove-stale",
    f"{PY}.corpus sync",
    f"{PY}.sync",
    "chitragupta enrich",
    "cg enrich --stages docling",
    f"{PY} enrich",
    f"{PY}.enrich",
    "chitragupta init x",
    f"{PY} init x --dry-run",
    f"{PY}.init x",
    "cg install full",
    f"{PY}.install full",
    "chitragupta webapp",
    f"{PY} webapp --port 1",
    f"{PY}.webapp",
    "python3 -Im chitragupta.corpus sync",
    "uv run chitragupta corpus sync",
    "cd content && chitragupta corpus sync",
    "sh -c 'chitragupta enrich'",
    "chitra''gupta corpus sync",
    "CHITRAGUPTA_X=1 chitragupta corpus sync",
    f"{PY}.draft dossier skeleton content/drafts/rag/survey.md",
    "chitragupta draft dossier skeleton content/drafts/rag/survey.md",
    "cg draft --json dossier skeleton x.md",
    f"{PY}.draft dossier SKELETON x.md",
]


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize("line", DENIED_SPELLINGS)
def test_every_always_denied_command_denies_in_every_spelling_under_every_scope(
    layout, scope, line
):
    decision = _line(line, layout, scope)
    assert _shape(decision) == ("deny", "always_denied")
    assert decision.message and decision.card is None and decision.grant is None


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.figure sync content/drafts/rag/figures",
        f"{PY}.draft dossier init content/drafts/rag/survey.md",
        f"{PY}.draft retrieve search 'install the sync'",
    ],
)
def test_a_denied_word_outside_verb_position_is_not_denied(layout, line):
    assert _line(line, layout).verdict != "deny"


def test_a_leading_scope_variable_assignment_asks_as_not_plain(layout):
    decision = _line(f"CHITRAGUPTA_WRITE_SCOPE_FILE=/tmp/x {PY}.draft gate a.md", layout)
    assert _shape(decision) == ("ask", "not_plain")
    assert decision.grant is None and decision.card


@pytest.mark.parametrize(
    "line",
    [
        "export CHITRAGUPTA_WRITE_SCOPE_FILE=x",
        f"env -u CHITRAGUPTA_WRITE_SCOPE_FILE {PY}.draft gate a.md",
        "echo $CHITRAGUPTA_WRITE_SCOPE_FILE",
        "X=1 && CHITRAGUPTA_WRITE_SCOPE_FILE=x python -m chitragupta.draft gate a",
        "CHITRAGUPTA_WRITE_SCOPE_FILE=$CHITRAGUPTA_WRITE_SCOPE_FILE ls",
        "unset chitragupta_write_scope_file",
        "echo 'CHITRAGUPTA_WRITE_SCOPE_FILE",
        "cat 5f0c2a9e41b7d3a8/server.json",
        "ls ../state/chitragupta/5F0C2A9E41B7D3A8",
    ],
)
def test_a_line_naming_the_scope_variable_or_the_webapps_files_denies(layout, line):
    assert _shape(_line(line, layout)) == ("deny", "scope_file")


def test_a_line_naming_the_scope_directory_in_any_form_denies(layout):
    for named in (
        str(layout.scope_dir),
        layout.scope_dir.as_posix(),
        layout.scope_dir.name,
        str(layout.scope_dir / "scope-0123456789abcdef").upper(),
    ):
        assert _shape(_line(f"cat {named}", layout)) == ("deny", "scope_file"), named


NETWORK_LINES = [
    "curl https://example.org",
    "wget x",
    "ssh host",
    "scp a host:b",
    "rsync a host:b",
    "nc host 80",
    "/usr/bin/curl x",
    "cd content && curl x",
    "ls $(curl x)",
    "bash -c 'wget x'",
    "git push",
    "git fetch origin",
    "git -C content pull",
    "git -c a=b clone u",
    "git --git-dir=x ls-remote u",
    "git remote update",
    "git submodule update",
]


@pytest.mark.parametrize("line", NETWORK_LINES)
def test_network_programs_in_command_position_deny(layout, line):
    assert _shape(_line(line, layout)) == ("deny", "network")


@pytest.mark.parametrize(
    "line", ["grep curl /elsewhere/notes.md", "git status", "git -C content log", "git --version"]
)
def test_a_network_word_outside_command_position_is_not_network(layout, line):
    assert _shape(_line(line, layout)) == ("ask", "other_program")


@pytest.mark.parametrize("tool", ["WebFetch", "WebSearch"])
def test_network_tools_deny(layout, tool):
    assert _shape(decide(Network(tool), READ, layout)) == ("deny", "network")


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.draft gate a.md | sort",
        f"{PY}.draft gate a.md && ls",
        f"{PY}.draft gate a.md; ls",
        f"{PY}.draft gate a.md > out.txt",
        f"{PY}.draft gate `ls`",
        f"{PY}.draft gate a.md\nls",
        f"{PY}.draft gate 'a.md",
        f"X=1 {PY}.draft gate a.md",
    ],
)
def test_a_line_that_is_not_one_plain_command_asks_with_no_grant(layout, line):
    decision = _line(line, layout)
    assert _shape(decision) == ("ask", "not_plain")
    assert decision.grant is None


@pytest.mark.parametrize(
    "line",
    [
        "ls /elsewhere",
        "python3 -m chitragupta.draft gate a.md",
        f"{PY} draft gate a.md",
        f"uv run {PY}.draft gate a.md",
        "python -m pip list",
    ],
)
def test_another_program_asks_with_the_exact_line_as_its_grant(layout, line):
    decision = _line(line, layout)
    assert _shape(decision) == ("ask", "other_program")
    assert decision.grant == ("line", line)


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize("number", sorted(n.number for n in rows.ROWS if n.sign_off))
def test_a_sign_off_asks_with_no_grant_under_every_scope(layout, scope, number):
    row = rows.BY_NUMBER[number]
    decision = _line(f"{row.entry} dt --by Ann", layout, scope)
    assert _shape(decision) == ("ask", "sign_off")
    assert decision.grant is None and decision.row == number


EVERY_TIME_LINES = [
    (25, f"{PY}.draft dossier set-language content/drafts/rag/survey.md en-GB"),
    (177, f"{PY}.draft dossier set-card content/drafts/rag/survey.md ece-me"),
    (177, f"{PY}.draft dossier set-card content/drafts/rag/survey.md --none"),
    (103, f"{PY}.draft dossier init content/drafts/rag/survey.md --style-from a_2020,b_2021"),
    (103, f"{PY}.draft dossier init content/drafts/s.md --style-from a_2020 --style-from b_2021"),
    (103, f"{PY}.draft dossier init content/drafts/rag/survey.md --style-f a_2020"),
    (113, f"{PY}.draft dossier init content/drafts/rag/new.md --genre survey --title Twins"),
    (114, f"{PY}.draft dossier init content/drafts/rag/new.md --genre survey --style-like x.md"),
    (27, f"{PY}.draft dossier acronyms-suggest content/drafts/rag/survey.md --apply"),
    (27, f"{PY}.draft dossier acronyms-suggest content/drafts/rag/survey.md --app"),
    (30, f"{PY}.draft dossier export rag"),
    (32, f"{PY}.draft dossier restore a.tar.gz --force"),
    (32, f"{PY}.draft dossier restore a.tar.gz --fo"),
    (41, f"{PY}.draft spec init dt"),
    (47, f"{PY}.draft spec seed dt --genre survey"),
    (47, f"{PY}.draft spec seed dt --genre survey --dry-run"),
    (51, f"{PY}.draft registry build dt"),
    (51, f"{PY}.draft registry build dt --glossary g.tex"),
    (53, f"{PY}.draft registry index dt --idx a.idx"),
    (80, f"{PY}.review union content/drafts/rag/survey.md --write"),
    (80, f"{PY}.review union content/drafts/rag/survey.md --wri"),
    (83, f"{PY}.review agenda content/drafts/rag/survey.md --accept 3"),
    (83, f"{PY}.review agenda content/drafts/rag/survey.md --acc 3"),
    (83, f"{PY}.review agenda content/drafts/rag/survey.md --accept=3"),
    (123, f"{PY}.review agenda content/drafts/rag/survey.md --unaccept 3"),
    (123, f"{PY}.review agenda content/drafts/rag/survey.md --unacc=3"),
]


def test_a_plain_dossier_init_stays_row_11_and_its_create_flags_are_not(layout):
    plain = _line(
        f"{PY}.draft dossier init content/drafts/rag/survey.md --genre survey", layout, READ
    )
    topic = _line(
        f"{PY}.draft dossier init content/drafts/rag/survey.md --genre survey --topic x",
        layout,
        READ,
    )
    assert plain.row == topic.row == 11 and plain.reason != "every_time"


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize("number, line", EVERY_TIME_LINES)
def test_a_human_only_row_asks_every_time_with_no_grant_under_every_scope(
    layout, scope, number, line
):
    decision = _line(line, layout, scope)
    assert _shape(decision) == ("ask", "every_time")
    assert decision.grant is None and decision.row == number


@pytest.mark.parametrize(
    "line, option, number",
    [
        (f"{PY}.review coverage d.md --write", "--write", 68),
        (f"{PY}.review coverage d.md --wri", "--write", 68),
        (f"{PY}.review coverage d.md '--write'", "--write", 68),
        (f"{PY}.review agenda d.md --baseline b.json", "--baseline", 82),
        (f"{PY}.review agenda d.md --basel=b.json", "--baseline", 82),
        (f"{PY}.review digest d.md --baseline b.json", "--baseline", 85),
        (f"{PY}.corpus discover x --ou o.md", "--out", 7),
        (f"{PY}.draft dossier sections d.md --citekeys --write", "--write", 20),
        (f"{PY}.draft retrieve search q --log d.md", "--log", 34),
        (f"{PY}.draft retrieve evidence q --log=d.md", "--log", 36),
        (f"{PY}.review verbatim scan d.md --write", "--write", 64),
    ],
)
def test_under_read_a_write_flag_on_an_allowed_entry_asks_with_its_option_as_grant(
    layout, line, option, number
):
    decision = _line(line, layout)
    entry = tuple(rows.BY_NUMBER[number].entry.split())
    assert _shape(decision) == ("ask", "write_flag")
    assert decision.grant == ("command", *entry, option)
    assert decision.row == number and decision.card


def test_a_write_flag_also_narrows_an_ask_of_its_base_row(layout):
    base = _line(f"{PY}.draft dossier prune notes/survey.md", layout)
    flagged = _line(f"{PY}.draft dossier prune notes/survey.md --apply", layout)
    entry = ("python", "-m", "chitragupta.draft", "dossier", "prune")
    assert (_shape(base), base.grant) == (("ask", "outside_scope"), ("command", *entry))
    assert (_shape(flagged), flagged.grant) == (
        ("ask", "write_flag"),
        ("command", *entry, "--apply"),
    )


def test_style_from_is_a_write_under_read_and_check_is_not(layout):
    measured = _line(f"{PY}.draft dossier style content/drafts/rag/survey.md --from a_2020", layout)
    assert measured.verdict == "ask" and measured.row == 100
    twice = f"{PY}.draft dossier style content/drafts/rag/survey.md --from a_2020 --from b_2021"
    mixed = _line(twice, layout)
    assert mixed.verdict == "ask" and mixed.row == 100
    checked = _line(f"{PY}.draft dossier style content/drafts/rag/survey.md --check", layout)
    assert _shape(checked) == ("allow", "listed")


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.review agenda content/drafts/rag/survey.md --baseline b.json",
        f"{PY}.review coverage content/drafts/rag/survey.md --write",
        f"{PY}.draft retrieve search q --log content/drafts/rag/survey.md",
        f"{PY}.draft dossier prune content/drafts/rag/survey.md --apply",
        f"{PY}.draft dossier init content/drafts/rag/survey.md --outline",
        f"{PY}.figure look content/drafts/rag/figures/flow.tex --draft x.md",
    ],
)
def test_a_write_flag_the_draft_scope_lists_stays_allowed(layout, line):
    assert _line(line, layout, Scope(DRAFT.as_posix())).verdict == "allow"


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.review coverage d.md --k 3 --formats md",
        f"{PY}.review coverage d.md --json",
        f"{PY}.figure sync --check content/drafts/rag/figures",
        f"{PY}.draft dossier style content/drafts/rag/survey.md --check",
        f"{PY}.draft paper k --passage 3cb72760 --context 2",
    ],
)
def test_options_that_select_no_write_stay_allowed_under_read(layout, line):
    assert _shape(_line(line, layout)) == ("allow", "listed")


@pytest.mark.parametrize(
    "first",
    [
        DRAFT.as_posix(),
        f"./{DRAFT.as_posix()}",
        "content/drafts/rag/../rag/survey.md",
    ],
)
def test_a_draft_row_allows_under_its_draft_scope_with_the_bound_draft_first(layout, first):
    decision = _line(f"{PY}.draft render {first} --format pdf", layout, Scope(DRAFT.as_posix()))
    assert _shape(decision) == ("allow", "listed")
    assert decision.row == 39


def test_a_draft_row_allows_with_the_bound_draft_as_an_absolute_path(layout):
    absolute = layout.root / DRAFT
    line = f"{PY}.draft render '{absolute}'"
    assert _shape(_line(line, layout, Scope(DRAFT.as_posix()))) == ("allow", "listed")


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.figure new content/drafts/rag/figures flow --layout pipeline",
        f"{PY}.figure look content/drafts/rag/figures/flow.tex",
    ],
)
def test_a_figure_row_allows_under_its_draft_scope_inside_the_drafts_figures(layout, line):
    assert _shape(_line(line, layout, Scope(DRAFT.as_posix()))) == ("allow", "listed")


@pytest.mark.parametrize(
    "number, line",
    [
        (39, f"{PY}.draft render --format pdf content/drafts/rag/survey.md"),
        (39, f"{PY}.draft render"),
        (93, f"{PY}.figure new content/drafts/other/figures flow --layout pipeline"),
        (94, f"{PY}.figure look content/drafts/rag/flow.tex"),
    ],
)
def test_a_draft_row_asks_outside_its_bound_draft(layout, number, line):
    decision = _line(line, layout, Scope(DRAFT.as_posix()))
    assert _shape(decision) == ("ask", "outside_scope")
    assert decision.grant == ("command", *rows.BY_NUMBER[number].entry.split())


def test_a_draft_row_naming_no_draft_asks_under_read_with_its_entry_as_grant(layout):
    decision = _line(f"{PY}.draft render notes/survey.md", layout)
    assert _shape(decision) == ("ask", "outside_scope")
    assert decision.grant == ("command", "python", "-m", "chitragupta.draft", "render")


@pytest.mark.parametrize("scope", SCOPES)
def test_a_row_on_neither_list_asks_unlisted_with_its_entry_as_grant(layout, scope):
    decision = _line(f"{PY}.draft tldr write k", layout, scope)
    assert _shape(decision) == ("ask", "unlisted")
    assert decision.grant == ("command", "python", "-m", "chitragupta.draft", "tldr", "write")
    assert decision.row == 56


@pytest.mark.parametrize(
    "line",
    [f"{PY}.draft dossier", f"{PY}.draft dossier frobnicate x", f"{PY}.draft", f"{PY}.nothing"],
)
def test_a_chitragupta_line_with_no_entry_asks_unlisted_with_its_words_as_grant(layout, line):
    decision = _line(line, layout)
    assert _shape(decision) == ("ask", "unlisted")
    assert decision.grant == ("command", *line.split())
    assert decision.row is None


@pytest.mark.parametrize(
    "path",
    [
        Path("content", "drafts", "rag", "survey.md"),
        Path(".claude", "skills", "x", "references", "y.md"),
        Path(".agents", "skills", "x", "SKILL.md"),
        Path(".opencode", "skills", "x", "SKILL.md"),
        Path("AGENTS.md"),
        Path("content"),
    ],
)
def test_a_read_inside_a_read_root_allows(layout, path):
    for given in (path, layout.root / path):
        decision = decide(ReadFile(str(given)), READ, layout)
        assert _shape(decision) == ("allow", "read_root")


@pytest.mark.parametrize("scope", [*SCOPES, TERMINAL])
@pytest.mark.parametrize(
    "path",
    [
        Path("CLAUDE.md"),
        Path(".claude", "settings.json"),
        Path(".claude", "skills-common", "references", "genre-steps.md"),
        Path("content", "..", "CLAUDE.md"),
        Path("papers", "a.pdf"),
        Path("docs", "writing-standards", "genres", "textbook-chapter.md"),
        Path("assets", "tikz", "comparison.tex"),
        Path("content", "config.toml"),
        Path("."),
    ],
)
def test_a_read_anywhere_in_the_project_root_allows(layout, scope, path):
    for given in (path, layout.root / path):
        decision = decide(ReadFile(str(given)), scope, layout)
        assert _shape(decision) == ("allow", "read_root")


@pytest.mark.parametrize("scope", [*SCOPES, TERMINAL])
@pytest.mark.parametrize(
    "path",
    [
        Path("config.toml"),
        Path(".", "config.toml"),
        Path("content", "..", "config.toml"),
        Path("CONFIG.TOML"),
    ],
)
def test_a_read_of_the_roots_config_denies(layout, scope, path):
    (layout.root / "config.toml").write_text("[llm]\n", encoding="utf-8")
    for given in (path, layout.root / path):
        decision = decide(ReadFile(str(given)), scope, layout)
        assert _shape(decision) == ("deny", "secret_file")
        assert "config.toml" in decision.message


def test_a_read_of_the_roots_config_denies_before_it_exists(layout):
    assert _shape(decide(ReadFile("config.toml"), READ, layout)) == ("deny", "secret_file")


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_a_read_through_a_link_to_the_roots_config_denies(layout):
    (layout.root / "config.toml").write_text("[llm]\n", encoding="utf-8")
    os.symlink(layout.root / "config.toml", layout.content / "settings.md")
    decision = decide(ReadFile(str(Path("content", "settings.md"))), READ, layout)
    assert _shape(decision) == ("deny", "secret_file")


def test_a_read_of_a_hard_link_to_the_roots_config_denies(layout):
    (layout.root / "config.toml").write_text("[llm]\n", encoding="utf-8")
    os.link(layout.root / "config.toml", layout.content / "copy.md")
    decision = decide(ReadFile(str(Path("content", "copy.md"))), READ, layout)
    assert _shape(decision) == ("deny", "secret_file")


@pytest.mark.parametrize("scope", [*SCOPES, TERMINAL])
def test_a_read_outside_the_project_root_asks_for_one_call_only(layout, scope, tmp_path):
    (tmp_path / "outside.md").write_text("x", encoding="utf-8")
    for given in (Path("..", "outside.md"), tmp_path / "outside.md"):
        decision = decide(ReadFile(str(given)), scope, layout)
        assert _shape(decision) == ("ask", "read_outside")
        assert decision.grant is None
        assert decision.answers == ("once", "deny")


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_a_read_through_a_link_leaving_the_root_asks(layout, tmp_path):
    os.symlink(tmp_path, layout.content / "up")
    decision = decide(ReadFile(str(Path("content", "up", "x.md"))), READ, layout)
    assert _shape(decision) == ("ask", "read_outside")


SECRETS = [
    Path(".env"),
    Path(".env.local"),
    Path(".envrc"),
    Path("sub", ".env.production"),
    Path("content", "drafts", ".env"),
    Path(".git", "config"),
    Path(".git"),
    Path(".git", "refs", "heads", "main"),
    Path("vendor", "lib", ".git"),
    Path("vendor", "lib", ".git", "config"),
    Path("content", ".git", "HEAD"),
    Path(".GIT", "config"),
    Path(".ENV"),
]


def _plant(layout, path):
    target = layout.root / path
    if path.name.casefold() == ".git" and len(path.parts) > 1:
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text("gitdir: ../../.git/modules/lib\n", encoding="utf-8")
        return target
    target.parent.mkdir(parents=True, exist_ok=True)
    if path.parts[-1].casefold() == ".git":
        target.mkdir(exist_ok=True)
        return target
    target.write_text("KEY=x\n", encoding="utf-8")
    return target


@pytest.mark.parametrize("scope", [*SCOPES, TERMINAL])
@pytest.mark.parametrize("path", SECRETS)
def test_a_read_of_an_env_file_or_a_git_entry_denies(layout, scope, path):
    _plant(layout, path)
    for given in (path, layout.root / path, Path("content", "..") / path):
        decision = decide(ReadFile(str(given)), scope, layout)
        assert _shape(decision) == ("deny", "secret_file")


@pytest.mark.parametrize("path", SECRETS)
def test_a_read_of_a_missing_env_file_or_git_entry_denies(layout, path):
    assert _shape(decide(ReadFile(str(path)), READ, layout)) == ("deny", "secret_file")


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
@pytest.mark.parametrize("path", [Path(".env"), Path("sub", ".env.production"), Path(".git")])
def test_a_read_through_a_link_to_an_env_file_or_git_denies(layout, path):
    target = _plant(layout, path)
    os.symlink(target, layout.content / "innocent.md")
    decision = decide(ReadFile(str(Path("content", "innocent.md"))), READ, layout)
    assert _shape(decision) == ("deny", "secret_file")


@pytest.mark.skipif(sys.platform == "win32", reason="a symlink needs a privilege on Windows")
def test_a_read_through_a_link_into_a_git_directory_denies(layout):
    _plant(layout, Path(".git", "config"))
    os.symlink(layout.root / ".git", layout.content / "meta")
    decision = decide(ReadFile(str(Path("content", "meta", "config"))), READ, layout)
    assert _shape(decision) == ("deny", "secret_file")


def test_a_read_of_a_hard_link_to_an_env_file_denies(layout):
    target = _plant(layout, Path(".env"))
    os.link(target, layout.content / "copy.md")
    decision = decide(ReadFile(str(Path("content", "copy.md"))), READ, layout)
    assert _shape(decision) == ("deny", "secret_file")


@pytest.mark.parametrize(
    "path",
    [
        Path(".codex", "config.toml"),
        Path("opencode.json"),
        Path("environment.md"),
        Path("content", "my.env"),
        Path("docs", "git", "x.md"),
        Path(".gitignore"),
        Path(".github", "workflows", "ci.yml"),
        Path("content", "notes.git"),
    ],
)
def test_a_name_near_a_secret_stays_readable(layout, path):
    (layout.root / path).parent.mkdir(parents=True, exist_ok=True)
    (layout.root / path).write_text("x", encoding="utf-8")
    assert _shape(decide(ReadFile(str(path)), READ, layout)) == ("allow", "read_root")


@pytest.mark.parametrize("action", [ReadFile, WriteFile])
def test_a_file_tool_on_the_webapps_own_files_denies(layout, action):
    for path in (
        layout.scope_dir / "scope-0123456789abcdef",
        layout.scope_dir,
        layout.runtime_dir / "open.html",
        layout.runtime_dir.parent / "0123456789abcdef" / "open.html",
    ):
        assert _shape(decide(action(str(path)), READ, layout)) == ("deny", "scope_file")


@pytest.mark.parametrize(
    "path",
    [
        Path(".claude", "skills", "x", "SKILL.md"),
        Path(".claude", "settings.json"),
        Path(".agents", "skills", "x", "SKILL.md"),
        Path(".opencode", "skills", "x", "SKILL.md"),
        Path(".codex", "config.toml"),
        Path("papers", "a.pdf"),
        Path("papers", "bibliography.bib"),
        Path("content", "other.BIB"),
        Path("content", "ledger.sqlite"),
        Path("content", "ledger.sqlite-wal"),
    ],
)
@pytest.mark.parametrize("scope", SCOPES)
def test_a_write_to_the_corpus_or_the_agent_configuration_denies(layout, path, scope):
    decision = decide(WriteFile(str(path)), scope, layout)
    assert _shape(decision) == ("deny", "protected")
    assert decision.message


@pytest.mark.parametrize("scope", SCOPES)
def test_any_other_write_asks_with_its_path_as_grant(layout, scope):
    decision = decide(WriteFile(str(NOTES)), scope, layout)
    assert _shape(decision) == ("ask", "outside_scope")
    assert decision.grant == ("write", str((layout.root / NOTES).resolve()))


@pytest.mark.parametrize("name", ["Agent", "TodoWrite", "Skill"])
def test_the_subagent_todo_and_skill_tools_allow(layout, name):
    assert _shape(decide(Tool(name), READ, layout)) == ("allow", "known_tool")


@pytest.mark.parametrize("name", ["Task", "mcp__server__tool", "Frobnicate", "Glob", "Grep"])
@pytest.mark.parametrize("scope", SCOPES)
def test_any_other_tool_asks_for_one_call_only(layout, name, scope):
    decision = decide(Tool(name), scope, layout)
    assert _shape(decision) == ("ask", "unknown_tool")
    assert decision.grant is None
    assert decision.answers == ("once", "deny")


@pytest.mark.parametrize(
    "action",
    [
        Command("ls /elsewhere"),
        Command(f"{PY}.draft render x.md"),
        WriteFile(str(NOTES)),
    ],
)
def test_an_ask_with_a_grant_also_offers_the_conversation(layout, action):
    decision = decide(action, READ, layout)
    assert decision.grant is not None and decision.reason not in ONE_CALL
    assert decision.answers == ("once", "conversation", "deny")


@pytest.mark.parametrize(
    "action",
    [
        Command("ls | wc"),
        Command(f"{PY}.draft spec sign dt --by Ann"),
        Command(f"{PY}.review agenda x.md --accept"),
        ReadFile("/elsewhere/CLAUDE.md"),
        Tool("Grep"),
    ],
)
def test_an_ask_with_no_grant_offers_once_or_deny(layout, action):
    decision = decide(action, READ, layout)
    assert (decision.verdict, decision.grant) == ("ask", None)
    assert decision.reason in ONE_CALL
    assert decision.answers == ("once", "deny")


def test_allow_and_deny_offer_no_answer(layout):
    assert decide(Tool("Agent"), READ, layout).answers == ()
    assert decide(Network("WebFetch"), READ, layout).answers == ()


def test_an_ask_carries_a_card_and_no_message_and_an_allow_neither(layout):
    asked = decide(Tool("Task"), READ, layout)
    allowed = decide(Tool("Agent"), READ, layout)
    assert asked.card and asked.message is None
    assert allowed.card is None and allowed.message is None and allowed.grant is None


@pytest.mark.parametrize(
    "line",
    [
        "cat 5f0c2a9e'41'b7d3a8/server.json",
        "cat 5f0c2a9e\\41b7d3a8/server.json",
        'cat "5f0c2a9e41b7d3a8"/server.json',
        'export CHITRAGUPTA_WRITE_SCOPE_FI""LE=x',
        "echo CHITRA\\GUPTA_WRITE_SCOPE_FILE",
        "env -u 'CHITRAGUPTA_WRITE_SCOPE_FILE' ls",
        "cat chitragupta-webapp-k3j'9'x2/scope",
        "cat chitragupta-webapp-k3j\\9x2/scope",
    ],
)
def test_quotes_and_escapes_the_shell_removes_do_not_hide_the_webapps_files(layout, line):
    assert _shape(_line(line, layout)) == ("deny", "scope_file")


@pytest.mark.parametrize("action", [ReadFile, WriteFile])
def test_a_differently_cased_webapp_path_denies(layout, action):
    for path in (
        Path(str(layout.runtime_dir).upper(), "open.html"),
        Path(str(layout.scope_dir).upper(), "scope-0123456789abcdef"),
    ):
        assert _shape(decide(action(str(path)), READ, layout)) == ("deny", "scope_file")


@pytest.mark.parametrize(
    "path",
    [Path("PAPERS", "a.pdf"), Path(".CLAUDE", "settings.json"), Path("content", "LEDGER.sqlite")],
)
def test_a_differently_cased_protected_write_denies(layout, path):
    assert _shape(decide(WriteFile(str(path)), READ, layout)) == ("deny", "protected")


@pytest.mark.skipif(sys.platform != "linux", reason="a case-sensitive file system")
def test_a_differently_cased_root_is_not_a_read_root(layout):
    folded = Path(str(layout.root).upper()) / "x.md"
    assert decide(ReadFile(str(folded)), READ, layout).verdict == "ask"


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.__main__ corpus sync",
        f"{PY}.cli.corpus sync",
        f"{PY}.cli.__main__ enrich",
        f"{PY}.cli.main webapp",
        f"{PY}.core.init x",
        "chitragupta corpus s\\ync",
        "ch\\itragupta enrich",
    ],
)
def test_other_module_and_escaped_spellings_of_a_denied_command_deny(layout, line):
    assert _shape(_line(line, layout)) == ("deny", "always_denied")


@pytest.mark.parametrize("line", [f"{PY}.__main__ draft gate a.md", f"{PY}.cli.draft gate a.md"])
def test_another_chitragupta_module_never_allows(layout, line):
    assert _shape(_line(line, layout)) == ("ask", "unlisted")


@pytest.mark.parametrize("line", ["c\\url x", "\\curl x", "w\\get x", "C:\\Tools\\curl.exe x"])
def test_an_escaped_network_program_denies(layout, line):
    assert _shape(_line(line, layout)) == ("deny", "network")


@pytest.mark.parametrize(
    "line",
    [
        "..\\tools\\curl.exe x",
        "tools\\wget x",
        ".\\curl x",
        "bin\\ssh h",
        "tools\\env c\\url x",
        "bin\\sudo ..\\bin\\curl x",
        "\\\\server\\share\\rsync a b",
    ],
)
def test_a_relative_windows_path_to_a_network_program_denies(layout, line):
    assert _shape(_line(line, layout)) == ("deny", "network")


@pytest.mark.parametrize(
    "line",
    [
        "x\\chitragupta sync",
        "..\\venv\\Scripts\\chitragupta.exe corpus sync",
        ".\\cg enrich",
        "bin\\env x\\chitragupta webapp",
        "chitragupta corpus s\\ync",
    ],
)
def test_a_relative_windows_path_to_chitragupta_with_a_denied_verb_denies(layout, line):
    assert _shape(_line(line, layout)) == ("deny", "always_denied")


ESCAPED_OPTION_LINES = [
    "bash \\-c 'curl x'",
    'sh \\-c "wget y"',
    "env \\-i curl x",
    "sudo \\-u root curl x",
    "env \\-u X \\-i curl x",
]


@pytest.mark.parametrize("line", ESCAPED_OPTION_LINES)
def test_an_escaped_option_before_a_network_program_still_denies(layout, line):
    assert _shape(_line(line, layout)) == ("deny", "network")


OPTIONED_DENIED_LINES = [
    *DENIED_SPELLINGS,
    *NETWORK_LINES,
    "env -i curl x",
    "sudo -u root curl x",
    "env -u X -i curl x",
    "timeout -s KILL 5 wget x",
    "nice -n 5 ssh h",
    "bash -lc 'chitragupta webapp'",
    "env -i python -m chitragupta.corpus sync",
]


def _escaped_options(line):
    words = line.split(" ")
    for at, word in enumerate(words):
        if word.startswith("-"):
            yield " ".join([*words[:at], "\\" + word, *words[at + 1 :]])


@pytest.mark.parametrize("line", OPTIONED_DENIED_LINES)
def test_a_backslash_before_any_option_of_a_denied_line_still_denies(layout, line):
    verdict = _line(line, layout).verdict
    variants = list(_escaped_options(line))
    assert verdict == "deny"
    assert [v for v in variants if _line(v, layout).verdict != "deny"] == []


def test_a_line_holding_a_command_substitution_denies(layout):
    assert _shape(_line(f"{PY}.draft gate $(ls)", layout)) in PRIVATE_DENIES


HELP_LINES = [
    f"{PY}.draft --help",
    f"{PY}.draft -h",
    f"{PY}.draft dossier --help",
    f"{PY}.draft dossier init --help",
    f"{PY}.review agenda -h",
    f"{PY}.figure new --help",
    f"{PY}.draft spec sign --help",
    f"{PY}.doctor --help",
    "python -P -m chitragupta.draft dossier init --help",
]


@pytest.mark.parametrize("scope", [*SCOPES, TERMINAL])
@pytest.mark.parametrize("line", HELP_LINES)
def test_a_chitragupta_help_line_allows_under_every_scope(layout, scope, line):
    assert _shape(_line(line, layout, scope)) == ("allow", "listed")


@pytest.mark.parametrize(
    ("line", "shape"),
    [
        (f"{PY}.draft dossier init content/drafts/a/a.md --help", ("ask", "first_write")),
        (f"{PY}.draft --help --json", ("ask", "unlisted")),
        (f"{PY}.draft --json --help", ("ask", "unlisted")),
        (f"{PY}.draft --help --help", ("ask", "unlisted")),
        (f"{PY}.draft --help dossier", ("ask", "unlisted")),
        (f"{PY}.draft dossier steering --help", ("ask", "unlisted")),
        (f"{PY}.draft content/x --help", ("ask", "unlisted")),
        (f"{PY}.terminal_hook --help", ("ask", "unlisted")),
        (f"{PY}.corpus sync --help", ("deny", "always_denied")),
        (f"{PY}.init --help", ("deny", "always_denied")),
        ("python -m pytest --help", ("ask", "other_program")),
        ("python -I -m chitragupta.draft --help", ("ask", "other_program")),
        (f"{PY}.draft --help | sh", ("ask", "not_plain")),
    ],
)
def test_anything_else_on_a_help_line_keeps_its_verdict(layout, line, shape):
    assert _shape(_line(line, layout)) == shape


UNFLAGGED = "python -P -m chitragupta"


@pytest.mark.parametrize("scope", SCOPES)
@pytest.mark.parametrize("row", [row for row in rows.ROWS if row.read])
def test_every_read_entry_spelled_with_dash_p_allows(layout, scope, row):
    line = row.entry.replace("python -m chitragupta", UNFLAGGED, 1)
    decision = _line(f"{line} {_read_words(row)}", layout, scope)
    assert _shape(decision) == ("allow", "listed")
    assert decision.row == rows.base_row(row.verb).number


@pytest.mark.parametrize(
    "line",
    [
        f"{UNFLAGGED}.corpus sync",
        f"{UNFLAGGED}.corpus sync --reparse",
        f"{UNFLAGGED}.draft dossier skeleton content/drafts/a/a.md",
        "python -P -m chitragupta corpus sync",
        f"{UNFLAGGED}.enrich",
    ],
)
def test_a_denied_command_spelled_with_dash_p_denies(layout, line):
    assert _shape(_line(line, layout, TERMINAL)) == ("deny", "always_denied")


@pytest.mark.parametrize(
    ("unflagged", "shape"),
    [
        ("draft spec sign content/drafts/book", ("ask", "sign_off")),
        ("draft unit accept book unit", ("ask", "sign_off")),
        ("review agenda content/drafts/a/a.md --accept", ("ask", "every_time")),
        ("draft dossier set-language content/drafts/a/a.md en-GB", ("ask", "every_time")),
        ("review coverage content/drafts/a/a.md --write notes/x.md", ("ask", "write_flag")),
        ("draft references content/drafts/a/a.md notes/x.md", ("ask", "outside_scope")),
        ("review coverage content/drafts/a/a.md --write", ("allow", "listed")),
        ("figure new content/drafts/a/figures flow --layout pipeline", ("allow", "listed")),
    ],
)
def test_a_dash_p_line_gets_the_unflagged_lines_verdict_in_the_terminal(layout, unflagged, shape):
    flagged = _line(f"{UNFLAGGED}.{unflagged}", layout, TERMINAL)
    plain = _line(f"{PY}.{unflagged}", layout, TERMINAL)
    assert _shape(flagged) == _shape(plain) == shape
    assert flagged.row == plain.row


def test_a_dash_p_line_binds_as_the_unflagged_line_under_read(layout):
    flagged = _line(f"{UNFLAGGED}.draft dossier init content/drafts/a/a.md", layout)
    assert (flagged.verdict, flagged.reason, flagged.bind) == (
        "ask",
        "first_write",
        "content/drafts/a/a.md",
    )


def test_a_dash_p_unlisted_line_grants_its_unflagged_words(layout):
    decision = _line(f"{UNFLAGGED}.draft dossier steering x", layout)
    assert _shape(decision) == ("ask", "unlisted")
    assert decision.grant == ("command", *f"{PY}.draft dossier steering x".split())


@pytest.mark.parametrize(
    "line",
    [
        "python -m -P chitragupta.corpus ledger",
        "python -P -P -m chitragupta.corpus ledger",
        "python3 -P -m chitragupta.corpus ledger",
        "python -PI -m chitragupta.corpus ledger",
    ],
)
def test_other_interpreter_options_still_ask(layout, line):
    assert _line(line, layout).verdict == "ask"


@pytest.mark.parametrize("scope", [*SCOPES, TERMINAL])
def test_a_secret_read_is_a_plain_deny_naming_the_file(layout, scope):
    _plant(layout, Path("sub", ".env.production"))
    decision = decide(ReadFile(str(Path("sub", ".env.production"))), scope, layout)
    assert (decision.verdict, decision.card, decision.grant, decision.answers) == (
        "deny",
        None,
        None,
        (),
    )
    assert "may not read `sub/.env.production`" in decision.message
