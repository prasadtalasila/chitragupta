import ast
from pathlib import Path

import pytest

import chitragupta

PACKAGE = Path(chitragupta.__file__).resolve().parent
ALLOWED = {"core/corpus/passages/__init__.py", "core/draft/paper_passages.py"}
ATTRIBUTE = "page_text"


def _reads(tree: ast.AST) -> bool:
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr == ATTRIBUTE:
            return True
        if isinstance(node, ast.Constant) and node.value == ATTRIBUTE:
            return True
    return False


def readers(root: Path) -> set[str]:
    return {
        path.relative_to(root).as_posix()
        for path in root.rglob("*.py")
        if _reads(ast.parse(path.read_text(encoding="utf-8"), filename=str(path)))
    }


def test_only_the_ladder_and_the_readers_builder_read_page_text():
    found = readers(PACKAGE)
    assert found <= ALLOWED
    assert "core/draft/paper_passages.py" in found


@pytest.mark.parametrize(
    "source",
    [
        "def quote(p):\n    return p.page_text\n",
        "def quote(p):\n    return getattr(p, 'page_text')\n",
    ],
)
def test_a_module_reading_page_text_is_named(tmp_path, source):
    planted = tmp_path / "core" / "review" / "quoting.py"
    planted.parent.mkdir(parents=True)
    planted.write_text(source, encoding="utf-8")
    (tmp_path / "core" / "review" / "clean.py").write_text("x = 1\n", encoding="utf-8")
    assert readers(tmp_path) == {"core/review/quoting.py"}
