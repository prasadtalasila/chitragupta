import ast
from pathlib import Path

import pytest

from chitragupta.webapp import agent

AGENT = Path(agent.__file__).parent
NEVER_SENT = frozenset(
    {
        "always",
        "acceptForSession",
        "acceptWithExecpolicyAmendment",
        "applyNetworkPolicyAmendment",
        "cancel",
    }
)


def _always(source):
    return [
        node.lineno
        for node in ast.walk(ast.parse(source))
        if isinstance(node, ast.Constant)
        and isinstance(node.value, str)
        and node.value in NEVER_SENT
    ]


@pytest.mark.parametrize("path", sorted(AGENT.rglob("*.py")), ids=lambda path: path.name)
def test_no_agent_module_holds_the_string_always(path):
    assert _always(path.read_text(encoding="utf-8")) == []


@pytest.mark.parametrize("answer", sorted(NEVER_SENT))
def test_the_scan_finds_each_answer_never_sent(answer):
    assert _always(f'reply = {{"decision": "{answer}"}}\n') == [1]
    assert _always(f'note = "{answer} ask"\n') == []
