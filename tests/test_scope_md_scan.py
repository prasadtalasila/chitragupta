import ast
import re
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
PACKAGE = ROOT / "chitragupta"
OWNER = "core/draft/scope_md.py"
KEYS = (
    "genre|language|style|stage|draft|collection|corpus|draft digest|figure-conventions|card"
    r"|problem\\?\.\w+|question|key_terms|objections"
)
BULLET = re.compile(rf"(?<![\w-])-(?: |\\s\*|\[[^\]]*\]\*)?(?:{KEYS}):")

RULE = """
Read and write scope.md through chitragupta/core/draft/scope_md.py: it alone decides where the
header and a section end and which bullet of a key counts, and its save refuses when the file
changed meanwhile. A line that does neither goes in EXCEPTIONS with its reason.
"""
NAMES = "a list of file names"
EXISTS = "only whether the file is there"
SAID = "the word a report prints for where a value came from"
PLACE = "the line it writes, and which line that goes beside"
EXCEPTIONS = {
    "cli/draft/unit.py": "a line it prints of a unit",
    "core/draft/carry/fingerprints.py": NAMES,
    "core/draft/carry/glossary.py": "adds glossary bullets to the text a carry's journal writes",
    "core/draft/carry/record_checks.py": NAMES,
    "core/draft/dossier/__init__.py": NAMES,
    "core/draft/dossier/_card.py": f"{EXISTS}; {PLACE}",
    "core/draft/dossier/_create.py": "the template of a new dossier",
    "core/draft/dossier/_draft_fingerprint.py": f"{EXISTS}; {PLACE}",
    "core/draft/dossier/_figure_conventions.py": f"{EXISTS}; {PLACE}",
    "core/draft/dossier/_language.py": f"{EXISTS}; {PLACE}",
    "core/draft/dossier/_stage.py": PLACE,
    "core/draft/dossier/_stage_command.py": f"{EXISTS}; the bytes a later save is compared with",
    "core/draft/dossier/known_words.py": "whether the file is there, or a link; and its messages",
    "core/draft/dossier_files.py": NAMES,
    "core/draft/new_draft/_styled.py": PLACE,
    "core/draft/style/_rules.py": SAID,
    "core/draft/style/check.py": SAID,
    "core/draft/style/spelling/words.py": "its modification time, which keys the cached glossary",
    "core/draft/style/language.py": SAID,
    "core/draft/style/learnt.py": f"{EXISTS}; {PLACE}",
    "core/draft/style/style_line.py": PLACE,
    "core/policy/draft_paths.py": NAMES,
    "core/review/_synthesis_render.py": SAID,
    "core/review/_uncited_render.py": SAID,
    "core/review/_units.py": SAID,
    "webapp/_routes/dossier_file.py": "the file a person edits whole, with its own guard",
    "webapp/_routes/init_draft_authored.py": EXISTS,
}


def _docstrings(tree):
    holders = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    for node in ast.walk(tree):
        if isinstance(node, holders) and node.body and isinstance(node.body[0], ast.Expr):
            yield node.body[0].value


def uses(source: str) -> "list[str]":
    tree = ast.parse(source)
    said = {id(node) for node in _docstrings(tree)}
    found = []
    for node in ast.walk(tree):
        if isinstance(node, ast.alias):
            name = node.name
        else:
            name = getattr(node, "id", None) or getattr(node, "attr", None)
        if name == "SCOPE_MD":
            found.append(f"{node.lineno}: SCOPE_MD")
        if not isinstance(node, ast.Constant) or not isinstance(node.value, str):
            continue
        if id(node) in said:
            continue
        if re.fullmatch(r"(?:.*/)?scope\.md", node.value) or BULLET.search(node.value):
            found.append(f"{node.lineno}: {node.value[:60]!r}")
    return found


def _by_file():
    named = {
        path.relative_to(PACKAGE).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(PACKAGE.rglob("*.py"))
    }
    assert uses(named.pop(OWNER))
    return {name: found for name, source in named.items() if (found := uses(source))}


def test_scope_md_is_read_and_written_in_one_module():
    strangers = [f"{name}: {lines}" for name, lines in _by_file().items() if name not in EXCEPTIONS]
    assert not strangers, RULE + "\n".join(strangers)


def test_every_exception_still_names_the_file_or_a_line_of_it():
    assert EXCEPTIONS.keys() - _by_file().keys() == set()


@pytest.mark.parametrize(
    "line",
    [
        'text = (dossier / SCOPE_MD).read_text(encoding="utf-8")',
        "scope = files.SCOPE_MD",
        "from chitragupta.core.draft.dossier_files import SCOPE_MD",
        'NAME = "scope.md"',
        'path = f"{folder}/scope.md"',
        'stripped.startswith("- language:")',
        'stripped.startswith(f"- genre:{x}")',
        're.search(r"^- collection:\\s*(.*)$", text, re.MULTILINE)',
        're.compile(r"^-\\s*draft digest:.*$", re.MULTILINE)',
        're.compile(r"^-[ \\t]*stage:([^\\r\\n]*)", re.MULTILINE)',
        're.compile(r"^-\\s*corpus:\\s*(\\d+)")',
    ],
)
def test_each_reader_this_replaced_is_seen(line):
    assert uses(line)


@pytest.mark.parametrize(
    "line",
    [
        '"""Beside `scope.md`, with its `- genre:` line."""',
        'raise NotFound("No scope.md here.")',
        'said = "one-stage: two"',
    ],
)
def test_a_mention_is_no_use(line):
    assert not uses(line)
