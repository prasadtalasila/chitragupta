"""The corpus layer must not reach the drafting layer's dossier code, which
reads the corpus layer's discovery helpers in turn."""

import ast
from pathlib import Path

from tests.conftest import REPO_ROOT

CORPUS = REPO_ROOT / "chitragupta" / "core" / "corpus"
FORBIDDEN = "chitragupta.core.draft.dossier"


def _imported(path: Path) -> set[str]:
    names = set()
    for node in ast.walk(ast.parse(path.read_text(encoding="utf-8"))):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom) and node.module:
            names.add(node.module)
            names.update(f"{node.module}.{alias.name}" for alias in node.names)
    return names


def test_corpus_never_imports_draft_dossier():
    offenders = [
        str(path.relative_to(REPO_ROOT))
        for path in sorted(CORPUS.rglob("*.py"))
        if any(n == FORBIDDEN or n.startswith(FORBIDDEN + ".") for n in _imported(path))
    ]
    assert offenders == []
