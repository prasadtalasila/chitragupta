import ast
import re

from tests.conftest import REPO_ROOT

WEBAPP = REPO_ROOT / "chitragupta" / "webapp"
OLD = re.compile(r"\b(gates?|gated|ledger|library)\b", re.IGNORECASE)
# A hook's own name in Codex, a line of the server's log, two commands, and a note for this repository's readers.
KEPT = (
    "gate hook",
    "the draft gate could not run",
    "corpus ledger",
    "draft gate",
    "Gates the book.tex in the book's rendered mirror; the CLI names that file instead.",
)
DOCUMENTED = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)


def old_words(source):
    tree = ast.parse(source)
    nodes = list(ast.walk(tree))
    docstrings = {
        id(node.body[0].value)
        for node in nodes
        if isinstance(node, DOCUMENTED) and ast.get_docstring(node, clean=False) is not None
    }
    said = [
        node.value
        for node in nodes
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and id(node) not in docstrings
        and " " in node.value.strip()
    ]
    return [text for text in said if OLD.search(_without_kept(text))]


def _without_kept(text):
    for kept in KEPT:
        text = text.replace(kept, "")
    return text


def test_the_scan_sees_an_old_word_in_a_sentence_and_not_in_a_docstring():
    source = '"""The gate."""\nA = "gate"\nB = f"and gates {A} after"\nC = "trust the gate hook"\n'
    assert old_words(source) == ["and gates "]


def test_no_sentence_the_webapp_writes_says_gate_ledger_or_library():
    found = {
        path.relative_to(WEBAPP).as_posix(): old_words(path.read_text(encoding="utf-8"))
        for path in sorted(WEBAPP.rglob("*.py"))
    }
    assert {name: said for name, said in found.items() if said} == {}
