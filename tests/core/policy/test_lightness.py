import ast
import json
import sys

from tests.conftest import REPO_ROOT, run_python

POLICY = REPO_ROOT / "chitragupta" / "core" / "policy"

HEAVY = (
    "argparse",
    "sqlite3",
    "fastapi",
    "starlette",
    "uvicorn",
    "chitragupta.cli",
    "chitragupta.webapp",
    "chitragupta.core.corpus",
    "chitragupta.core.draft",
    "chitragupta.core.review",
    "chitragupta.core.figure",
    "chitragupta.core.config",
    "chitragupta.core.ledger",
)

ALLOWED = ("chitragupta.core.refusals", "chitragupta.core.policy")


def _heavy(modules):
    return sorted(name for name in modules if name.startswith(HEAVY))


def test_importing_decide_and_cards_loads_no_layer_ledger_config_or_argparse():
    code = (
        "import json, sys\n"
        "import chitragupta.core.policy.decide, chitragupta.core.policy.cards\n"
        "print(json.dumps(sorted(sys.modules)))\n"
    )
    done = run_python("-c", code)
    assert done.returncode == 0, done.stderr
    loaded = json.loads(done.stdout)
    assert "chitragupta.core.policy.decide" in loaded
    assert _heavy(loaded) == []


def test_heavy_catches_a_layer_and_the_config():
    assert _heavy(["chitragupta.core.config", "chitragupta.core.ledger_paths", "json"]) == [
        "chitragupta.core.config",
        "chitragupta.core.ledger_paths",
    ]


def _imported(path):
    tree = ast.parse(path.read_text(encoding="utf-8"))
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            yield from (alias.name for alias in node.names)
        elif isinstance(node, ast.ImportFrom):
            yield "." * node.level + (node.module or "")


def _outside(name):
    if name.startswith(".") or name.startswith(ALLOWED):
        return False
    return name.split(".")[0] not in sys.stdlib_module_names


def test_every_policy_module_imports_only_the_standard_library_and_the_refusals():
    found = {path.name: [n for n in _imported(path) if _outside(n)] for path in POLICY.glob("*.py")}
    assert found and {name: names for name, names in found.items() if names} == {}


def test_outside_flags_a_layer_and_a_third_party_package():
    assert _outside("chitragupta.core.config")
    assert _outside("yaml")
    assert not _outside("shlex")
    assert not _outside("chitragupta.core.refusals")
    assert not _outside(".rows")
