import ast
import sys
from pathlib import Path

import pytest

from chitragupta.core import events, refusals, verdicts


def imported_roots(module):
    tree = ast.parse(Path(module.__file__).read_text(encoding="utf-8"))
    names = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            names.update(alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            names.add("." * node.level + (node.module or ""))
    return {name.split(".")[0] for name in names}


@pytest.mark.parametrize("module", [refusals, events, verdicts], ids=lambda m: m.__name__)
def test_the_split_machinery_in_the_core_imports_only_the_standard_library(module):
    roots = imported_roots(module)
    assert roots
    assert roots <= sys.stdlib_module_names, sorted(roots - sys.stdlib_module_names)


def test_an_import_outside_the_standard_library_is_seen(tmp_path):
    planted = tmp_path / "planted.py"
    planted.write_text("import json\nfrom chitragupta.core import config\nfrom . import x\n")
    assert imported_roots(type("M", (), {"__file__": str(planted)})) == {"json", "chitragupta", ""}
