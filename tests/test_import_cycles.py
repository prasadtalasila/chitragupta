import ast
import re
import tomllib
from collections import Counter
from functools import cache
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parent.parent
REGISTER = REPO_ROOT / "tests" / "import_cycles.toml"
DOTTED = re.compile(r"chitragupta(?:\.\w+)+(?::\w+)?")
GATE = "chitragupta.core.draft.citation_gate"
HEADING_READERS = {
    "chitragupta.core.markup._prose_lines",
    "chitragupta.core.markup.structure",
}
ORDER = (
    "chitragupta.core.draft.authorship",
    "chitragupta.core.tokens",
    "chitragupta.core.draft.dossier",
    "chitragupta.core.draft.draft_diff",
)


def _module_name(path):
    parts = path.removesuffix(".py").split("/")
    return ".".join(parts[:-1] if parts[-1] == "__init__" else parts)


@cache
def _sources():
    paths = sorted((REPO_ROOT / "chitragupta").rglob("*.py"))
    return {
        path.relative_to(REPO_ROOT).as_posix(): path.read_text(encoding="utf-8") for path in paths
    }


def _imports(node, late=False):
    for child in ast.iter_child_nodes(node):
        if isinstance(child, ast.If) and ast.unparse(child.test).endswith("TYPE_CHECKING"):
            for other in child.orelse:
                yield from _imports(ast.Module([other], []), late)
            continue
        if isinstance(child, (ast.Import, ast.ImportFrom)):
            yield child, late
        function = isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
        yield from _imports(child, late or function)


@cache
def _read(source):
    tree = ast.parse(source)
    named = [
        node.value.partition(":")[0]
        for node in ast.walk(tree)
        if isinstance(node, ast.Constant) and isinstance(node.value, str)
        if DOTTED.fullmatch(node.value)
    ]
    return list(_imports(tree)), named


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


def _edges(sources, *, late):
    modules = {_module_name(path) for path in sources}
    edges = {}
    for path, source in sources.items():
        importer = _module_name(path)
        named = (_named(node, path, modules) for node, inside in _read(source)[0] if inside == late)
        edges[importer] = set().union(*named) & modules
    return edges


def _graph(sources):
    return {
        importer: {name for one in found for name in _run_by(one, importer)} - {importer}
        for importer, found in _edges(sources, late=False).items()
    }


def _run_by(name, importer):
    return {name} | _packages_run(name, importer)


def _whole_graph(sources):
    graph = _graph(sources)
    for importer, found in _edges(sources, late=True).items():
        graph[importer] |= {x for one in found for x in _run_by(one, importer)} - {importer}
    return graph


def _hidden(sources):
    graph = _whole_graph(sources)
    reached = {name: {name} | _reached(graph, name) for name in graph}
    return sorted(
        f"{importer} -> {name}"
        for importer, found in _edges(sources, late=True).items()
        for name in found
        if any(importer in reached[one] for one in _run_by(name, importer))
    )


def _holders(name, packages):
    parts = name.split(".")
    return {".".join(parts[:n]) for n in range(1, len(parts) + 1)} & packages


def _package_imports(sources):
    packages = {_module_name(path) for path in sources if path.endswith("/__init__.py")}
    modules = {_module_name(path) for path in sources}
    onload, late = _edges(sources, late=False), _edges(sources, late=True)
    found = Counter()
    for path, source in sources.items():
        importer = _module_name(path)
        for name in onload[importer] | late[importer] | (set(_read(source)[1]) & modules):
            inner, outer = _holders(importer, packages), _holders(name, packages)
            found.update((a, b) for a in inner - outer for b in outer - inner)
    return found


def _mutual(sources):
    found = _package_imports(sources)
    return sorted([a, b] for a, b in found if a < b and (b, a) in found)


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


def _register():
    return tomllib.loads(REGISTER.read_text(encoding="utf-8"))


def _drift(found, listed, why):
    return [f"{one}: {why}" for one in found if one not in listed] + [
        f"{one}: gone now, so delete it from tests/{REGISTER.name}"
        for one in listed
        if one not in found
    ]


def test_an_import_inside_a_function_hides_no_cycle_but_what_is_listed():
    why = (
        "this import inside a function would close a cycle, so the two still depend on each "
        "other; move the part they share to a module below them, or pass it in. One that is there "
        f"only because it is slow to load is not counted. Do not add it to tests/{REGISTER.name}"
    )
    lines = _drift(_hidden(_sources()), _register()["hidden"], why)
    assert not lines, "\n".join(lines)


def test_no_two_packages_import_each_other_but_what_is_listed():
    why = (
        "these packages import each other, so neither can be read or moved alone; move the part "
        f"they share below both. Do not add them to tests/{REGISTER.name}, which only shrinks"
    )
    lines = _drift(_mutual(_sources()), _register()["packages"]["mutual"], why)
    assert not lines, "\n".join(lines)


def _out_of_order(sources, order=ORDER):
    graph = _whole_graph(sources)

    def under(package, names):
        return {name for name in names if f"{name}.".startswith(f"{package}.")}

    found = []
    for i, package in enumerate(order):
        held = under(package, graph)
        reached = held.union(*(_reached(graph, name) for name in held))
        found += [f"{package} -> {later}" for later in order[i + 1 :] if under(later, reached)]
    return found


def test_the_authorship_record_and_the_token_log_stay_below_the_dossier():
    found = _out_of_order(_sources())
    assert not found, (
        "each of these packages may import only the ones before it, through any other module too: "
        f"{ORDER}; found {found}"
    )


def test_a_package_that_reaches_a_later_one_through_another_module_is_found():
    sources = {f"{name}/__init__.py": "" for name in ("a", "b")}
    sources |= {"a/one.py": "import q", "q.py": "def f():\n    from b import two", "b/two.py": ""}
    assert _out_of_order(sources, ("a", "b")) == ["a -> b"]
    assert not _out_of_order(sources, ("b", "a"))


def test_the_register_is_sorted_and_gives_each_hidden_import_a_reason():
    register = _register()
    hidden, mutual = register["hidden"], register["packages"]["mutual"]
    assert list(hidden) == sorted(hidden) and all(hidden.values())
    assert mutual == sorted(mutual)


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


@pytest.mark.parametrize(
    ("sources", "hidden"),
    [
        pytest.param(
            {"p/a.py": "from p import b", "p/b.py": "def f():\n    from p import a"},
            ["p.b -> p.a"],
            id="one side at the top",
        ),
        pytest.param(
            {
                "p/a.py": "def f():\n    import p.b",
                "p/b.py": "class C:\n    def f(self):\n        import p.a",
            },
            ["p.a -> p.b", "p.b -> p.a"],
            id="both sides inside a function",
        ),
        pytest.param(
            {"p/__init__.py": "from p.a import f", "p/a.py": "def f():\n    import p"},
            ["p.a -> p"],
            id="its own package",
        ),
        pytest.param(
            {
                "q/__init__.py": "from q.a import f",
                "q/a.py": "import p.b",
                "q/leaf.py": "",
                "p/b.py": "def f():\n    from q.leaf import x",
            },
            ["p.b -> q.leaf"],
            id="through the package an import runs",
        ),
        pytest.param(
            {"p/a.py": "", "p/b.py": "def f():\n    from p import a"},
            [],
            id="only slow to load",
        ),
        pytest.param(
            {
                "p/a.py": "from p import b",
                "p/b.py": "def f():\n    if TYPE_CHECKING:\n        from p import a",
            },
            [],
            id="only for a type",
        ),
    ],
)
def test_a_cycle_hidden_in_a_function_is_told_from_an_import_that_is_slow(sources, hidden):
    assert _hidden({"p/__init__.py": ""} | sources) == hidden


@pytest.mark.parametrize(
    ("late", "mutual"),
    [
        ("from p.b import x", [["p.a", "p.b"]]),
        ("def f():\n    from p.b import x", [["p.a", "p.b"]]),
        ("from p.b.sub import x", [["p.a", "p.b"]]),
        ("if TYPE_CHECKING:\n    from p.b import x", []),
        ("from p.a.other import x", []),
        ("from p import a", []),
    ],
)
def test_packages_that_import_each_other_are_found(late, mutual):
    sources = {"p/__init__.py": "", "p/a/__init__.py": "", "p/a/other.py": "", "p/a/one.py": late}
    sources |= {"p/b/__init__.py": "", "p/b/sub/__init__.py": "", "p/b/two.py": "import p.a.other"}
    assert _mutual(sources) == mutual


def test_a_module_named_in_a_string_counts_as_an_import_between_packages():
    sources = {
        "chitragupta/a/__init__.py": 'NAME = "chitragupta.b.one:build"',
        "chitragupta/b/__init__.py": "",
        "chitragupta/b/one.py": "import chitragupta.a",
    }
    assert _mutual(sources) == [["chitragupta.a", "chitragupta.b"]]


def test_a_line_of_the_register_that_is_gone_has_to_be_deleted():
    assert _drift(["new"], ["old"], "why") == [
        "new: why",
        "old: gone now, so delete it from tests/import_cycles.toml",
    ]
