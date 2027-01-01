import ast
from pathlib import Path

import pytest

from tests.kits.functions import FUNCTIONS, body_of, functions, statements_in

ROOT = Path(__file__).resolve().parent.parent
SCANNED = ("chitragupta", "scripts")

RULE = """
Two functions are copies when their bodies are the same, and
- the body has two or more statements, or
- it has one, and every module-level name in it means the same thing in both modules. One statement
  that only passes a value on, or calls one function with plain arguments, is not a copy.
The scan does not see a copy whose variables were renamed, nor a block repeated inside longer
functions. Give the shared body one home both can import, or list the group with its reason.
"""

GATE = "the citation gate reads through the first, and its modules change for the gate alone"
PAYLOAD_TEXT = "each prints the one text of its own document, and no layer needs the other's"
EXCEPTIONS = {
    (
        "chitragupta/cli/profile/author.py::_card",
        "chitragupta/cli/review/reader.py::_brief",
    ): PAYLOAD_TEXT,
    (
        "chitragupta/core/markup/citekeys.py::blank_code._blank_match",
        "chitragupta/core/review/verbatim_check/_masking.py::_blank_span",
    ): GATE,
}


def _meanings(tree, module) -> "dict[str, str]":
    found = {}
    for node in ast.walk(tree):
        if isinstance(node, ast.ImportFrom):
            found |= {a.asname or a.name: f"{node.module}.{a.name}" for a in node.names}
        elif isinstance(node, ast.Import):
            tops = {a.name.split(".")[0] for a in node.names if not a.asname}
            found |= {a.asname: a.name for a in node.names if a.asname} | {n: n for n in tops}
    for node in tree.body:
        if isinstance(node, (*FUNCTIONS, ast.ClassDef)):
            found[node.name] = f"{module}.{node.name}"
        elif isinstance(node, (ast.Assign, ast.AnnAssign)):
            names = (n for n in ast.walk(node) if isinstance(n, ast.Name))
            found |= {n.id: f"{module}.{n.id}" for n in names if isinstance(n.ctx, ast.Store)}
    return found


def _is_plain(node) -> bool:
    while isinstance(node, (ast.Attribute, ast.Starred, ast.Await)):
        node = node.value
    return isinstance(node, (ast.Name, ast.Constant))


def _passes_on(statement) -> bool:
    value = getattr(statement, "value", None)
    value = value.value if isinstance(value, ast.Await) else value
    if isinstance(value, ast.Call):
        given = [*value.args, *(keyword.value for keyword in value.keywords)]
        return _is_plain(value.func) and all(_is_plain(each) for each in given)
    return isinstance(statement, ast.Pass) or (value is not None and _is_plain(value))


def _body_key(function, meanings) -> "str | None":
    body = body_of(function)
    text = ast.dump(ast.Module(body=body, type_ignores=[]))
    if statements_in(body) != 1:
        return text if body else None
    if _passes_on(body[0]):
        return None
    given = {node.arg for node in ast.walk(function.args) if isinstance(node, ast.arg)}
    names = {node.id for node in ast.walk(body[0]) if isinstance(node, ast.Name)} - given
    return text + str(sorted((name, meanings[name]) for name in names if name in meanings))


def copies(sources: "dict[str, str]") -> "list[tuple[str, ...]]":
    seen: "dict[str, set[str]]" = {}
    for module, source in sources.items():
        tree = ast.parse(source)
        meanings = _meanings(tree, module)
        for name, function, _ in functions(tree):
            if key := _body_key(function, meanings):
                seen.setdefault(key, set()).add(f"{module}::{name}")
    return [tuple(sorted(group)) for group in seen.values() if len(group) > 1]


def _sources():
    return {
        path.relative_to(ROOT).as_posix(): path.read_text(encoding="utf-8")
        for folder in SCANNED
        for path in sorted((ROOT / folder).rglob("*.py"))
    }


def test_the_scan_reaches_both_trees_and_their_packages():
    assert {"chitragupta/core/review/agenda/_render.py", "scripts/merge_pr.py"} <= _sources().keys()


def test_no_function_is_written_twice():
    found = [group for group in copies(_sources()) if group not in EXCEPTIONS]
    assert not found, RULE + "\n".join(", ".join(group) for group in found)


def test_every_exception_is_still_a_copy():
    assert EXCEPTIONS.keys() <= set(copies(_sources()))


TWO = "    a(value)\n    return b\n"
ONE = "    return ' '.join(value.split())\n"
PATTERN = "import re\nWORD = re.compile({!r})\ndef f(value):\n    return WORD.sub('', value)\n"


@pytest.mark.parametrize(
    "first, second, names",
    [
        pytest.param(
            f"def f(value):\n{TWO}", f"def g(value):\n{TWO}", ("f", "g"), id="two statements"
        ),
        pytest.param(
            f"def f(value):\n{ONE}", f"def g(value):\n{ONE}", ("f", "g"), id="one statement"
        ),
        pytest.param(
            f"def f(value):\n    '''Why.'''\n{ONE}",
            f"def g(value):\n{ONE}",
            ("f", "g"),
            id="one of them documented",
        ),
        pytest.param(
            f"class A:\n    def f(self, value):\n    {ONE}",
            f"def g(value):\n{ONE}",
            ("A.f", "g"),
            id="a method",
        ),
        pytest.param(
            f"def f():\n    async def inner(value):\n    {ONE}    return inner\n",
            f"def g(value):\n{ONE}",
            ("f.inner", "g"),
            id="a nested, async function",
        ),
        pytest.param(
            "from x import y\ndef f(value):\n    return y(value + 1)\n",
            "from x import y\ndef g(value):\n    return y(value + 1)\n",
            ("f", "g"),
            id="one statement through the same import",
        ),
        pytest.param(
            "import x.y\ndef f(value):\n    return x.y.z(value + 1)\n",
            "import x.y\ndef g(value):\n    return x.y.z(value + 1)\n",
            ("f", "g"),
            id="one statement through the same module",
        ),
    ],
)
def test_a_planted_copy_is_seen(first, second, names):
    assert copies({"a.py": first, "b.py": second}) == [(f"a.py::{names[0]}", f"b.py::{names[1]}")]


@pytest.mark.parametrize(
    "first, second",
    [
        pytest.param(PATTERN.format("a"), PATTERN.format("b"), id="each its own constant"),
        pytest.param(
            "def f(value):\n    return g(value, key=self.key)\n",
            "def h(value):\n    return g(value, key=self.key)\n",
            id="one call with plain arguments",
        ),
        pytest.param("def f():\n    pass\n", "def g():\n    pass\n", id="nothing"),
        pytest.param("def f():\n    return ''\n", "def g():\n    return ''\n", id="a constant"),
        pytest.param("def f():\n    '''A.'''\n", "def g():\n    '''B.'''\n", id="only words"),
    ],
)
def test_what_is_not_a_copy(first, second):
    assert copies({"a.py": first, "b.py": second}) == []
