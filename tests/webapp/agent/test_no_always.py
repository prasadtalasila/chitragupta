import ast
from pathlib import Path

import pytest

from chitragupta.webapp import agent

AGENT = Path(agent.__file__).parent


def _always(source):
    return [
        node.lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant) and isinstance(node.value, str) and node.value == "always"
    ]


@pytest.mark.parametrize("path", sorted(AGENT.rglob("*.py")), ids=lambda path: path.name)
def test_no_agent_module_holds_the_string_always(path):
    assert _always(path.read_text(encoding="utf-8")) == []


def test_the_scan_finds_the_string_always():
    assert _always('reply = {"reply": "always"}\n') == [1]
    assert _always('note = "always ask"\n') == []
