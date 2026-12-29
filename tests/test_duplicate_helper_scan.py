import ast
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
FUNCTIONS = (ast.FunctionDef, ast.AsyncFunctionDef)
SHORTEST = 2
SHORTEST_NESTED = 3

STAND_ALONE = ("webapp/agent/fake_claude.py", "webapp/agent/fake_codex.py")
SHARED_WITH_ONE = {"webapp/agent/fake_opencode.py::Handler.body"}
WAITING = {
    "cli/review/test_verbatim.py::TestEveryRenderedSurfaceCarriesTheLocators._finding",
    "cli/review/test_verbatim.py::TestScanJsonSibling._planted",
    "core/corpus/test_enrich_topic_labels.py::TestTheConnectionIsClosedWhenItIsOwned."
    "test_a_connection_opened_here_is_closed_here.tracked",
    "core/review/test_overlap_embed.py::TestAlignDraft.source",
    "core/review/test_overlap_embed.py::TestAlignDraft.source.write",
    "webapp/conftest.py::in_flight",
}


def _body_key(node, shortest) -> "str | None":
    body = node.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    statements = sum(isinstance(n, ast.stmt) for part in body for n in ast.walk(part))
    if statements < shortest:
        return None
    return ast.dump(ast.Module(body=body, type_ignores=[]))


def _functions(node, scope=(), nested=False):
    for child in ast.iter_child_nodes(node):
        if isinstance(child, FUNCTIONS):
            yield ".".join((*scope, child.name)), child, nested
            yield from _functions(child, (*scope, child.name), nested=True)
        elif isinstance(child, ast.ClassDef):
            yield from _functions(child, (*scope, child.name), nested)
        else:
            yield from _functions(child, scope, nested)


def duplicates(sources: "dict[str, str]") -> "list[list[str]]":
    seen: "dict[str, list[tuple[str, bool]]]" = {}
    for module, source in sources.items():
        for name, node, nested in _functions(ast.parse(source)):
            in_class_test = "." in name and node.name.startswith("test_")
            if not in_class_test and (key := _body_key(node, SHORTEST)):
                long_enough = not nested or _body_key(node, SHORTEST_NESTED)
                seen.setdefault(key, []).append((f"{module}::{name}", bool(long_enough)))
    groups = [sorted(name for name, _ in g) for g in seen.values() if any(long for _, long in g)]
    return [g for g in groups if len(g) > 1 and not _only_tests_of_one_module(g)]


def _only_tests_of_one_module(group):
    names = [name.split("::") for name in group]
    tests = all(name.startswith("test_") and "." not in name for _, name in names)
    return tests and len({module for module, _ in names}) == 1


def _test_sources():
    return {
        p.relative_to(TESTS).as_posix(): p.read_text(encoding="utf-8")
        for p in sorted(TESTS.rglob("*.py"))
    }


def _is_allowed(group):
    apart = all(name.startswith(STAND_ALONE) for name in group)
    return apart or not (SHARED_WITH_ONE | WAITING).isdisjoint(group)


def test_the_scan_reaches_tests_in_subdirectories():
    assert "webapp/test_webapp_app.py" in _test_sources()


def test_no_helper_body_is_written_twice():
    found = [group for group in duplicates(_test_sources()) if not _is_allowed(group)]
    assert not found, (
        "give the shared body one home: the top of its file, or a module in tests/kits:\n  "
        + "\n  ".join(", ".join(group) for group in found)
    )


def test_every_exception_is_still_a_copy():
    copied = {name for group in duplicates(_test_sources()) for name in group}
    assert SHARED_WITH_ONE | WAITING <= copied


def test_the_detector_sees_a_pre_867_copy():
    body = (
        "def _sidecar(citekey, records):\n"
        "    config.DOCLING_DIR.mkdir(parents=True, exist_ok=True)\n"
        '    (config.DOCLING_DIR / f"{citekey}.passages.json").write_text(json.dumps(records))\n'
    )
    documented = body.replace("records):\n", 'records):\n    """A sidecar."""\n', 1)
    assert duplicates({"a.py": body, "b.py": documented}) == [["a.py::_sidecar", "b.py::_sidecar"]]


POOL = "    def _pool(self):\n        a()\n        b()\n"
FAKE = "        def fake_run(cmd):\n            calls.append(cmd)\n            return 0\n"
READ = "    async def body():\n        await a()\n        await b()\n        return c\n"


@pytest.mark.parametrize(
    "source, expected",
    [
        pytest.param(
            f"class A:\n{POOL}class B:\n{POOL}", ["a.py::A._pool", "a.py::B._pool"], id="methods"
        ),
        pytest.param(
            f"def test_a():\n{READ}    one()\ndef test_b():\n{READ}    two()\n",
            ["a.py::test_a.body", "a.py::test_b.body"],
            id="nested and async",
        ),
        pytest.param(
            "def one():\n    while a():\n        b()\ndef two():\n    while a():\n        b()\n",
            ["a.py::one", "a.py::two"],
            id="one loop holding one statement",
        ),
    ],
)
def test_a_copy_in_one_file_is_seen(source, expected):
    assert duplicates({"a.py": source}) == [expected]


@pytest.mark.parametrize(
    "source",
    [
        pytest.param(
            "@pytest.fixture\ndef book(book_dir):\n    return book_dir\n", id="a one-line alias"
        ),
        pytest.param(
            f"class T:\n    def test_a(self):\n{FAKE}        a()\n    def test_b(self):\n{FAKE}",
            id="a two-line stand-in beside its list",
        ),
        pytest.param(
            "class T:\n    def test_a(self, one):\n        x = one()\n        assert x\n",
            id="a test in a class, whose fixtures may differ",
        ),
    ],
)
def test_what_is_not_a_copy(source):
    assert duplicates({"a.py": source, "b.py": source}) == []
