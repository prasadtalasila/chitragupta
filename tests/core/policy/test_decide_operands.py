import os
import re
from dataclasses import replace
from pathlib import Path

import pytest

from chitragupta.core.policy import operands
from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, TERMINAL, Scope
from chitragupta.core.policy.several import decide_all

PY = "python -m chitragupta"
DRAFT = "content/drafts/rag/survey.md"
REPO = Path(__file__).resolve().parents[3]
SKILL_HOMES = (".claude/skills", ".agents/skills", ".opencode")
SKILL_LINE = re.compile(r"python (?:-P )?-m chitragupta\.[a-z]+(?: [^\n`|#]*)?")
PLACES = {
    "<topic>/<name>": "rag/survey",
    "<path>": "rag/survey.md",
    "<draft>": DRAFT,
    "<slug>": "survey",
    "<book>": "rag",
    "<citekey>": "sample_dt_sync_2023",
    "<key>": "sample_dt_sync_2023",
}
SCOPES = {"read": READ, "draft": Scope(DRAFT), "terminal": TERMINAL}


@pytest.fixture
def project(layout):
    root = layout.root
    (root / DRAFT).write_text("# Survey\n", encoding="utf-8")
    (root / "config.toml").write_text("", encoding="utf-8")
    (root / ".env").write_text("KEY=1\n", encoding="utf-8")
    (root / ".git").mkdir()
    (root / ".git" / "config").write_text("", encoding="utf-8")
    return layout


def _shape(decision):
    return decision.verdict, decision.reason


@pytest.mark.parametrize(
    "words",
    [
        "draft dossier sections .env",
        "draft dossier sections ./.env.local",
        "draft style .git/config",
        "draft gate config.toml",
        "draft gate CONFIG.TOML",
        "figure check .env",
        f"review verbatim recheck {DRAFT} --baseline config.toml",
        f"review verbatim recheck {DRAFT} --baseline=config.toml",
        f"review agenda {DRAFT} --basel=.git/config",
        f"draft style {DRAFT} content/../.env",
        f"draft diff {DRAFT} --against .env",
        f"draft render {DRAFT} --csl .git/config",
        "draft retrieve search .env",
        "draft retrieve search config.toml",
        "draft retrieve search .git",
    ],
)
@pytest.mark.parametrize("scope", SCOPES.values(), ids=list(SCOPES))
def test_a_command_word_naming_a_secret_file_is_denied(project, scope, words):
    decision = decide(Command(f"{PY}.{words}"), scope, project)
    assert _shape(decision) == ("deny", "secret_file")


@pytest.mark.parametrize(
    "query",
    ["'git workflows'", "environment", "'the .env file'", "config", "toml", "git", "'a .git b'"],
)
def test_a_query_that_only_mentions_a_secret_name_stays_allowed(project, query):
    decision = decide(Command(f"{PY}.draft retrieve search {query}"), READ, project)
    assert _shape(decision) == ("allow", "listed")


@pytest.mark.skipif(os.name == "nt", reason="POSIX hard links")
def test_a_command_word_naming_a_hard_linked_file_is_denied(project):
    os.link(project.root / ".env", project.root / "content" / "notes.md")
    decision = decide(Command(f"{PY}.draft dossier sections content/notes.md"), READ, project)
    assert _shape(decision) == ("deny", "secret_file")


@pytest.mark.parametrize(
    "word", ["{scope}/scope-0123456789abcdef", "--baseline={runtime}/open.html"]
)
def test_a_command_word_in_a_private_directory_is_denied(project, word):
    word = word.format(scope=project.scope_dir, runtime=project.runtime_dir)
    decision = decide(Command(f"{PY}.draft gate {DRAFT} {word}"), READ, project)
    assert decision.verdict == "deny"


@pytest.mark.parametrize(
    "words",
    [
        "draft style /etc/passwd",
        "draft dossier sections ../outside.md",
        "figure check /tmp/f.tex",
        f"review digest {DRAFT} --baseline /tmp/x.json",
        f"review digest {DRAFT} --baseline=/tmp/x.json",
        "draft dossier restore /tmp/drafts.tar.gz",
        "draft gate -x/etc/passwd",
    ],
)
def test_a_command_word_outside_the_project_asks_once_only(project, words):
    decision = decide(Command(f"{PY}.{words}"), READ, project)
    assert _shape(decision) == ("ask", "read_outside")
    assert (decision.grant, decision.bind, decision.answers) == (None, None, ("once", "deny"))


def test_a_write_row_with_a_word_outside_the_project_offers_no_grant(project):
    line = f"{PY}.draft diff {DRAFT} --against /outside/private.md --format pdf"
    decision = decide(Command(line), Scope(DRAFT), project)
    assert _shape(decision) == ("ask", "read_outside")
    assert decision.grants == () and decision.bind is None


def test_a_sign_off_with_a_word_outside_the_project_keeps_its_card(project):
    line = f"{PY}.draft spec sign content/drafts/rag --by /etc/passwd"
    assert _shape(decide(Command(line), READ, project)) == ("ask", "sign_off")


def test_a_denied_command_stays_denied_whatever_it_names(project):
    line = f"{PY}.corpus sync /etc/passwd"
    assert _shape(decide(Command(line), READ, project)) == ("deny", "always_denied")


def test_help_names_no_path(project):
    assert decide(Command(f"{PY}.draft gate --help"), READ, project).verdict == "allow"


def test_a_content_directory_outside_the_root_is_still_the_projects(project, tmp_path):
    content = tmp_path / "elsewhere"
    (content / "drafts").mkdir(parents=True)
    moved = replace(project, content=content, drafts=content / "drafts")
    line = f"{PY}.draft gate {content}/drafts/a.md"
    assert _shape(decide(Command(line), READ, moved)) == ("allow", "listed")


def test_a_relative_word_is_read_from_the_sessions_directory(project):
    inside = replace(project, cwd=project.root / "content" / "drafts" / "rag")
    assert decide(Command(f"{PY}.figure check figures/f.tex"), READ, inside).verdict == "allow"
    assert decide(Command(f"{PY}.draft gate ../../../../x.md"), READ, inside).verdict == "ask"
    assert decide(Command(f"{PY}.draft gate ../../../.env"), READ, inside).verdict == "deny"


def test_a_part_of_a_chain_or_a_trailed_line_is_held_alike(project):
    chain = f"{PY}.draft gate {DRAFT} && {PY}.draft style .env"
    assert decide_all([Command(chain)], READ, project).verdict == "deny"
    trailed = f"{PY}.draft dossier sections .env | head -n 5"
    assert decide_all([Command(trailed)], READ, project).verdict == "deny"


def skill_lines(repo=REPO):
    found = set()
    for home in SKILL_HOMES:
        for path in sorted((repo / home).rglob("*")):
            if path.suffix in (".md", ".sh", ".js", ".json", ".toml") and path.is_file():
                found.update(SKILL_LINE.findall(path.read_text(encoding="utf-8")))
    return sorted({_concrete(line) for line in found})


def _concrete(line):
    line = line.rstrip(" \\").rstrip(".,;:)")
    for place, value in PLACES.items():
        line = line.replace(place, value)
    return re.sub(r"<([a-z-]+)>", r"\1", line)


def verdicts(layout, lines):
    return {
        (line, name): decide_all([Command(line)], scope, layout).verdict
        for line in lines
        for name, scope in SCOPES.items()
    }


def test_every_skill_command_keeps_the_verdict_it_had_without_the_operand_rule(
    project, monkeypatch
):
    lines = skill_lines()
    assert len(lines) > 60
    held = verdicts(project, lines)
    monkeypatch.setattr(operands, "judged", lambda words, layout: None)
    assert held == verdicts(project, lines)


def test_a_word_that_cannot_be_resolved_is_denied(project, monkeypatch):
    def unresolved(layout, word):
        raise ValueError("embedded null byte")

    monkeypatch.setattr(operands.reads, "resolved", unresolved)
    decision = operands.judged(("a.md",), project)
    assert _shape(decision) == ("deny", "scope_file")
