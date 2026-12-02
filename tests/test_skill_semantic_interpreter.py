import re

from tests.conftest import REPO_ROOT

ROOTS = (".claude", ".agents", ".opencode", ".codex")
DOCS = ("docs/CORPUS-SEARCH.md",)
SKIPPED = (".claude/worktrees/",)
INTERPRETER = ".venv-full/bin/python"
COMMAND = re.compile(r"([\w./-]*python3?)\s+-c\s+[\"'][^\"']*embed_index")


def scanned(docs=True):
    paths = [path for root in ROOTS for path in sorted((REPO_ROOT / root).rglob("*.md"))]
    paths += [REPO_ROOT / doc for doc in DOCS] if docs else []
    return [
        path
        for path in paths
        if path.is_file() and not path.relative_to(REPO_ROOT).as_posix().startswith(SKIPPED)
    ]


def paragraphs(text):
    return re.split(r"\n\s*\n", text)


def commands_on_the_wrong_interpreter(text):
    return [match.group(1) for match in COMMAND.finditer(text) if match.group(1) != INTERPRETER]


def search_mentions_without_the_interpreter(text):
    return [
        paragraph.strip().splitlines()[0]
        for paragraph in paragraphs(text)
        if "embed_index.search(" in paragraph
        and INTERPRETER not in paragraph
        and not COMMAND.search(paragraph)
    ]


def test_every_embedding_search_command_names_the_enrich_interpreter():
    offenders = {}
    for path in scanned():
        found = commands_on_the_wrong_interpreter(path.read_text(encoding="utf-8"))
        if found:
            offenders[path.relative_to(REPO_ROOT).as_posix()] = found
    assert not offenders


def test_every_mention_of_the_embedding_search_names_the_enrich_interpreter():
    offenders = {}
    for path in scanned(docs=False):
        found = search_mentions_without_the_interpreter(path.read_text(encoding="utf-8"))
        if found:
            offenders[path.relative_to(REPO_ROOT).as_posix()] = found
    assert not offenders


def test_the_scan_reaches_the_sites_that_run_the_embedding_search():
    names = {path.relative_to(REPO_ROOT).as_posix() for path in scanned()}
    assert {
        ".claude/agents/deep-research-interviewer.md",
        ".claude/agents/deep-research-writer.md",
        ".claude/agents/peer-reviewer.md",
        ".claude/skills/draft-reviser/SKILL.md",
        ".agents/skills/draft-reviser/SKILL.md",
        ".opencode/skills/draft-reviser-opencode/SKILL.md",
        "docs/CORPUS-SEARCH.md",
    } <= names


def test_a_bare_interpreter_is_caught_and_the_enrich_one_is_not():
    bare = 'run `python -c "from chitragupta.core.corpus.enrich import embed_index"`'
    venv = "RERANK=true python3 -c 'from x import embed_index'"
    good = '.venv-full/bin/python -c "from chitragupta.core.corpus.enrich import embed_index"'
    assert commands_on_the_wrong_interpreter(bare) == ["python"]
    assert commands_on_the_wrong_interpreter(venv) == ["python3"]
    assert commands_on_the_wrong_interpreter(good) == []


def test_a_prose_mention_needs_the_interpreter_in_its_paragraph():
    lacking = "Use\n`embed_index.search()` where the index exists.\n\nNext."
    naming = "Use `embed_index.search()`,\nrun with `.venv-full/bin/python`."
    assert search_mentions_without_the_interpreter(lacking) == ["Use"]
    assert search_mentions_without_the_interpreter(naming) == []
