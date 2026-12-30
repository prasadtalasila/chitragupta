import ast
import re
import tomllib
from pathlib import Path

import pytest

from tests.test_import_direction_scan import _absolute, _imported, module_name

TESTS = Path(__file__).resolve().parent
REGISTER = TESTS / "private_imports.toml"
ROOTS = ("chitragupta", "scripts")
DOTTED = re.compile(r"\w+(?:\.\w+)+(?::\w+)?")


def _private(part):
    return part[:1] == "_" and part[:2] != "__"


def _bound(tree, path):
    names = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                top = alias.name.partition(".")[0]
                names[alias.asname or top] = alias.name if alias.asname else top
        elif isinstance(node, ast.ImportFrom):
            base = _absolute(node, path)
            names |= {alias.asname or alias.name: f"{base}.{alias.name}" for alias in node.names}
    return names


def _written(tree, path):
    bound = _bound(tree, path)

    def dotted(node):
        if isinstance(node, ast.Name):
            return bound.get(node.id, "")
        base = dotted(node.value) if isinstance(node, ast.Attribute) else ""
        return f"{base}.{node.attr}" if base else ""

    for node in ast.walk(tree):
        if isinstance(node, (ast.Import, ast.ImportFrom)):
            yield from _imported(node, path)
        elif isinstance(node, ast.Attribute):
            yield dotted(node)
        elif isinstance(node, ast.Constant) and isinstance(node.value, str):
            if DOTTED.fullmatch(node.value):
                yield node.value.replace(":", ".")


def _packages(sources):
    found = {module_name(path) for path in sources if path.endswith("/__init__.py")}
    return found | {module_name(path).rpartition(".")[0] for path in sources}


def _private_parts(name, modules, packages):
    parts = name.split(".")
    for i, part in enumerate(parts[1:], 1):
        holder = ".".join(parts[:i])
        if holder not in modules:
            return
        if _private(part):
            owner = holder if holder in packages else holder.rpartition(".")[0]
            yield owner, f"{holder}.{part}".removeprefix(f"{owner}.")


def borrowed(sources):
    packages = _packages(sources)
    modules = packages | {module_name(path) for path in sources}
    found = {}
    for path, source in sources.items():
        user = module_name(path)
        for name in _written(ast.parse(source), path):
            for owner, thing in _private_parts(name, modules, packages):
                if not f"{user}.".startswith(f"{owner}."):
                    found.setdefault(owner, {}).setdefault(thing, set()).add(path)
    return found


def drift(found, register):
    lines = []
    for owner in sorted(found.keys() | register.keys()):
        now, listed = found.get(owner, {}), set(register.get(owner, ()))
        lines += [
            f"{', '.join(sorted(now[thing]))}: {thing} is private to {owner}. Give it a public "
            f"name or module, or export it from {owner}'s __init__.py; do not add it to "
            f"tests/{REGISTER.name}, which only shrinks"
            for thing in sorted(now.keys() - listed)
        ]
        lines += [
            f"nothing outside {owner} uses {thing} now: delete it from tests/{REGISTER.name}"
            for thing in sorted(listed - now.keys())
        ]
    return lines


def _register():
    return tomllib.loads(REGISTER.read_text(encoding="utf-8"))


def test_nothing_private_is_used_outside_its_package_but_what_is_listed():
    sources = {
        path.relative_to(TESTS.parent).as_posix(): path.read_text(encoding="utf-8")
        for root in ROOTS
        for path in sorted((TESTS.parent / root).rglob("*.py"))
    }
    assert "chitragupta/core/draft/dossier/_drift.py" in sources
    lines = drift(borrowed(sources), _register())
    assert not lines, "\n".join(lines)


def test_the_list_is_sorted_and_names_each_thing_once():
    register = _register()
    assert list(register) == sorted(register)
    assert all(things == sorted(set(things)) and things for things in register.values())


TREE = {
    "p/__init__.py": "_top = 1",
    "p/kit/__init__.py": "from p.kit._in import shown, _held",
    "p/kit/_in.py": "shown = 1\n_held = 2",
    "p/kit/open.py": "_kept = 1\nclass Box:\n    _side = 1",
    "p/kit/_deep/__init__.py": "",
    "p/kit/_deep/_low.py": "",
}


@pytest.mark.parametrize(
    ("line", "things"),
    [
        ("import p.kit._in", {"_in"}),
        ("from p.kit import _in", {"_in"}),
        ("from p.kit import _in as inner", {"_in"}),
        ("from p.kit._in import shown", {"_in"}),
        ("from p.kit._in import _held", {"_in", "_in._held"}),
        ("from p.kit import _held", {"_held"}),
        ("from p.kit.open import _kept", {"open._kept"}),
        ("from ..kit import _in", {"_in"}),
        ("from ..kit.open import _kept", {"open._kept"}),
        ("from p import kit\nx = kit._held", {"_held"}),
        ("from p.kit import open as o\nx = o._kept", {"open._kept"}),
        ("import p.kit.open\nx = p.kit.open._kept", {"open._kept"}),
        ("def late():\n    from p.kit import _in", {"_in"}),
        ('X = "p.kit._in"', {"_in"}),
        ('X = "p.kit.open:_kept"', {"open._kept"}),
        ('X = "p.kit._in:shown"', {"_in"}),
    ],
)
def test_a_use_from_outside_is_seen_however_it_is_written(line, things):
    found = borrowed({**TREE, "p/other/user.py": line})
    assert {owner: set(names) for owner, names in found.items()} == {"p.kit": things}
    assert drift(found, {})


def test_a_private_module_of_a_private_package_belongs_to_that_package():
    found = borrowed({**TREE, "p/kit/user.py": "from p.kit._deep import _low"})
    assert found == {"p.kit._deep": {"_low": {"p/kit/user.py"}}}


@pytest.mark.parametrize(
    "line",
    [
        "from p.kit import __doc__, shown",
        "from p.kit import open as o\nx = o.__name__, o.__file__",
        "import os\nx = os._exit",
        "import argparse\nx = argparse._StoreAction",
        "from numpy import _core",
        "from p.kit.open import Box\nx = Box._side",
        "from p import _top",
        'X = "see p.kit._in for why"',
        'X = "os._exit"',
    ],
)
def test_what_is_not_a_use_of_another_packages_private_thing(line):
    assert not borrowed({**TREE, "p/other/user.py": line})


@pytest.mark.parametrize(
    "path", ["p/kit/user.py", "p/kit/_in2.py", "p/kit/sub/user.py", "p/kit/__init__.py"]
)
@pytest.mark.parametrize(
    "line",
    [
        "from p.kit._in import _held",
        "from p.kit import open as o\nx = o._kept",
        "from typing import TYPE_CHECKING\nif TYPE_CHECKING:\n    from p.kit._in import _held",
    ],
)
def test_a_package_may_use_what_is_private_to_it(path, line):
    assert not borrowed({**TREE, path: line})


def test_a_new_use_and_a_settled_one_each_say_what_to_do():
    found = {"p.kit": {"_in": {"p/b.py", "p/a.py"}, "_listed": {"p/a.py"}}}
    assert drift(found, {"p.kit": ["_listed", "_old"], "p.gone": ["_x"]}) == [
        "nothing outside p.gone uses _x now: delete it from tests/private_imports.toml",
        "p/a.py, p/b.py: _in is private to p.kit. Give it a public name or module, or export it "
        "from p.kit's __init__.py; do not add it to tests/private_imports.toml, which only shrinks",
        "nothing outside p.kit uses _old now: delete it from tests/private_imports.toml",
    ]
