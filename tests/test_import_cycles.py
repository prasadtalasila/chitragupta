import ast
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
GATE = "chitragupta.core.draft.citation_gate"
HEADING_READERS = {
    "chitragupta.core.markup._prose_lines",
    "chitragupta.core.markup.structure",
}


def _module_name(path):
    parts = path.removesuffix(".py").split("/")
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


def _sources():
    paths = sorted((REPO_ROOT / "chitragupta").rglob("*.py"))
    return {
        path.relative_to(REPO_ROOT).as_posix(): path.read_text(encoding="utf-8") for path in paths
    }


def _run_on_import(node):
    for child in ast.iter_child_nodes(node):
        if isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda)):
            continue
        if isinstance(child, ast.If) and ast.unparse(child.test).endswith("TYPE_CHECKING"):
            for other in child.orelse:
                yield from _run_on_import(ast.Module([other], []))
            continue
        if isinstance(child, (ast.Import, ast.ImportFrom)):
            yield child
        yield from _run_on_import(child)


def _base(node, path):
    if not node.level:
        return node.module
    package = path.split("/")[: -node.level]
    return ".".join(package + ([node.module] if node.module else []))


def _named(node, path, modules):
    if isinstance(node, ast.Import):
        return {alias.name for alias in node.names}
    base = _base(node, path)
    full = (f"{base}.{alias.name}" for alias in node.names)
    return {name if name in modules else base for name in full}


def _packages_run(name, importer):
    parts = name.split(".")
    above = (".".join(parts[:length]) for length in range(1, len(parts)))
    return {package for package in above if not f"{importer}.".startswith(f"{package}.")}


def _graph(sources):
    modules = {_module_name(path) for path in sources}
    graph = {}
    for path, source in sources.items():
        importer, found = _module_name(path), set()
        for node in _run_on_import(ast.parse(source)):
            for name in _named(node, path, modules) & modules:
                found |= {name} | _packages_run(name, importer)
        graph[importer] = found - {importer}
    return graph


def _reached(graph, start):
    seen, left = set(), [start]
    while left:
        for name in graph[left.pop()] - seen:
            seen.add(name)
            left.append(name)
    return seen


def _cycles(graph):
    reached = {name: _reached(graph, name) for name in graph}
    groups = {
        frozenset(other for other in reached[name] if name in reached[other])
        for name in graph
        if name in reached[name]
    }
    return sorted(sorted(group) for group in groups)


def test_no_modules_import_each_other_in_a_cycle():
    graph = _graph(_sources())
    assert "chitragupta.core.draft.dossier_files" in graph["chitragupta.core.draft.dossier"]
    cycles = _cycles(graph)
    assert not cycles, (
        "these modules import each other when they load, so which one is imported first decides "
        f"whether they work; move the part they share to a module below them: {cycles}"
    )


def test_the_citation_gate_does_not_read_through_the_readers_of_headings():
    graph = _graph(_sources())
    assert "chitragupta.core.markup.citekeys" in _reached(graph, GATE)
    assert not HEADING_READERS & set(_reached(graph, GATE))


@pytest.mark.parametrize(
    ("sources", "cycle"),
    [
        pytest.param(
            {"p/a.py": "from p import b", "p/b.py": "import p.a"},
            ["p.a", "p.b"],
            id="direct",
        ),
        pytest.param(
            {"p/a.py": "from p.b import x", "p/b.py": "from p.c import y", "p/c.py": "import p.a"},
            ["p.a", "p.b", "p.c"],
            id="of three",
        ),
        pytest.param(
            {"p/__init__.py": "X = 1\nfrom p.a import f", "p/a.py": "from p import X"},
            ["p", "p.a"],
            id="a submodule reads its own package",
        ),
        pytest.param(
            {
                "q.py": "from p.leaf import x",
                "p/__init__.py": "from p.a import f",
                "p/a.py": "import q",
                "p/leaf.py": "",
            },
            ["p", "p.a", "q"],
            id="through the package an import runs",
        ),
        pytest.param(
            {"p/a.py": "from . import b", "p/b.py": "from .a import x"},
            ["p.a", "p.b"],
            id="relative",
        ),
        pytest.param(
            {"p/s/__init__.py": "from .a import x", "p/s/a.py": "from ..b import y"}
            | {"p/b.py": "from .s import x"},
            ["p.b", "p.s", "p.s.a"],
            id="relative, from a package and its parent",
        ),
        pytest.param(
            {
                "p/a.py": "try:\n    from p import b\nexcept ImportError:\n    b = None",
                "p/b.py": "class C:\n    from p import a",
            },
            ["p.a", "p.b"],
            id="in a try and a class body",
        ),
        pytest.param(
            {
                "p/a.py": "if TYPE_CHECKING:\n    import os\nelse:\n    import p.b",
                "p/b.py": "import p.a",
            },
            ["p.a", "p.b"],
            id="in the else of a type check",
        ),
    ],
)
def test_a_planted_cycle_is_found(sources, cycle):
    packages = {"p/__init__.py": ""}
    assert _cycles(_graph(packages | sources)) == [cycle]


@pytest.mark.parametrize(
    "late",
    [
        "def f():\n    from p import a",
        "class C:\n    def f(self):\n        import p.a",
        "if TYPE_CHECKING:\n    from p.a import A",
        "if typing.TYPE_CHECKING:\n    from p.a import A",
        "import os",
    ],
)
def test_an_import_that_does_not_run_on_load_is_no_cycle(late):
    assert not _cycles(_graph({"p/__init__.py": "", "p/a.py": "from p import b", "p/b.py": late}))


def test_a_package_that_exports_a_module_is_no_cycle():
    sources = {"p/__init__.py": "from p.a import f", "p/a.py": "from p import b", "p/b.py": ""}
    assert not _cycles(_graph(sources))
