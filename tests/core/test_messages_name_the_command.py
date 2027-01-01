import ast
import sys
from pathlib import Path

import pytest

from chitragupta.core.corpus.ledger_refusals import NoLedger, UnreadableLedger
from chitragupta.core.draft.dossier._stage import next_step
from chitragupta.core.draft.draft_figures import not_enriched
from tests.conftest import REPO_ROOT

PACKAGE = REPO_ROOT / "chitragupta"
FIXED = {
    "cli/corpus/sync.py": "names the removed command itself",
    "core/draft/dossier/_create.py": "written into a dossier",
    "core/draft/registry/_pages.py": "written into a book's files",
    "core/draft/spec/_commands.py": "written into the sign-off",
    "core/draft/spec/_template.py": "written into the outline",
    "core/draft/evidence_appendix.py": "written into the evidence sidecar",
    "core/policy/cards.py": "names the form the policy reads",
    "core/policy/row_type.py": "the form the policy reads",
    "core/progname.py": "chooses the name",
    "core/review/verbatim_check/_embed_scope.py": "filed in a verbatim report",
    "core/review/verbatim_check/_embed.py": "filed in a verbatim report",
    "core/webapp_runtime.py": "a JSON document's command field",
}


def _hard_coded(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    scopes = (ast.Module, ast.ClassDef, ast.FunctionDef, ast.AsyncFunctionDef)
    docstrings = {
        id(node.body[0].value)
        for node in ast.walk(tree)
        if isinstance(node, scopes) and node.body and isinstance(node.body[0], ast.Expr)
    }
    return any(
        isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and "python -m " in node.value + " "
        and id(node) not in docstrings
        for node in ast.walk(tree)
    )


def test_only_the_listed_files_hard_code_the_module_form():
    found = {p.relative_to(PACKAGE).as_posix() for p in PACKAGE.rglob("*.py") if _hard_coded(p)}
    assert found == set(FIXED), "use prog_for, or list the file here with its reason"


@pytest.mark.parametrize(
    ("argv0", "corpus", "draft", "enrich"),
    [
        ("/venv/bin/chitragupta", "chitragupta corpus", "chitragupta draft", "chitragupta enrich"),
        ("/venv/bin/cg", "cg corpus", "cg draft", "cg enrich"),
        (
            "/venv/lib/chitragupta/corpus.py",
            "python -m chitragupta.corpus",
            "python -m chitragupta.draft",
            "python -m chitragupta.enrich",
        ),
    ],
)
def test_a_message_names_the_command_as_it_was_typed(monkeypatch, argv0, corpus, draft, enrich):
    monkeypatch.setattr(sys, "argv", [argv0])
    assert f"`{corpus} sync`" in str(NoLedger())
    assert f"`{corpus} sync`" in str(UnreadableLedger(Path("x"), Exception("locked out")))
    assert f"`{draft} dossier stamp a.md`" in next_step("a.md", "expanding")
    assert f"`{enrich} --stages docling`" in not_enriched("a_2024")
