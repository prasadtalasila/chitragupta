import ast
import re
from pathlib import Path

import pytest

from chitragupta.webapp import agent
from chitragupta.webapp.agent import _opencode_plugin_files

AGENT = Path(agent.__file__).parent
QUOTED_ALWAYS = re.compile(r"""["'`]always["'`]""")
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


def test_the_opencode_plugin_never_names_the_always_answer():
    text = _opencode_plugin_files.PLUGIN.read_text(encoding="utf-8")
    assert QUOTED_ALWAYS.findall(text) == []


def test_the_search_finds_each_quoting():
    for quoted in ('"always"', "'always'", "`always`"):
        assert QUOTED_ALWAYS.search(f"reply: {quoted}")


def test_the_opencode_adapter_never_names_the_always_answer():
    directory = Path(_opencode_plugin_files.__file__).parent
    modules = [directory / "opencode.py", *directory.glob("_opencode_*.py")]
    assert len(modules) >= 7
    for module in modules:
        assert QUOTED_ALWAYS.findall(module.read_text(encoding="utf-8")) == [], module
