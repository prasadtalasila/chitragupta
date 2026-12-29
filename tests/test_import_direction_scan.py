import ast
import importlib
import importlib.util
import json
import symtable
import sys

import pytest

from tests.conftest import run_python
from tests.test_code_standards_scan import REPO_ROOT, _python_files, _relative

WEB_DEPENDENCIES = ("fastapi", "starlette", "uvicorn")

SHIMS = frozenset(
    {
        "chitragupta/__main__.py",
        "chitragupta/corpus.py",
        "chitragupta/doctor.py",
        "chitragupta/draft.py",
        "chitragupta/enrich.py",
        "chitragupta/config.py",
        "chitragupta/figure.py",
        "chitragupta/init.py",
        "chitragupta/install.py",
        "chitragupta/profile.py",
        "chitragupta/review.py",
        "chitragupta/sync.py",
        "chitragupta/terminal_hook.py",
    }
)

TEST_LAYERS = {
    "core": ("cli", "webapp"),
    "cli": ("webapp",),
    "webapp": ("cli",),
    "feature-parity": (),
}

SCAN_ROOTS = ("chitragupta", *(f"tests/{layer}" for layer in TEST_LAYERS))

CHILD_STDERR = "chitragupta/core/_child_stderr.py"
LOGGING_SETUP = "chitragupta/core/corpus/logging_setup.py"
PARSER_STREAMS = "chitragupta/core/corpus/pdf_text/_annotate.py"

STREAM_EXEMPT = frozenset({CHILD_STDERR, LOGGING_SETUP, PARSER_STREAMS})


def module_name(path):
    parts = path.removesuffix(".py").split("/")
    if parts[-1] == "__init__":
        parts.pop()
    return ".".join(parts)


_CLI_MODULES = ("chitragupta.cli", *sorted(module_name(p) for p in SHIMS))


def _within(name, package):
    return name == package or name.startswith(package + ".")


def target_layer(name):
    top = name.split(".")[0]
    if top in WEB_DEPENDENCIES:
        return "web"
    if top != "chitragupta":
        return top
    if _within(name, "chitragupta.webapp"):
        return "webapp"
    if any(_within(name, module) for module in _CLI_MODULES):
        return "cli"
    return "core"


def file_layer(path):
    if path in SHIMS:
        return "shim"
    if path.startswith("chitragupta/cli/"):
        return "cli"
    if path.startswith("chitragupta/webapp/"):
        return "webapp"
    if path.startswith("chitragupta/"):
        return "core"
    for layer in TEST_LAYERS:
        if path.startswith(f"tests/{layer}/"):
            return f"tests/{layer}"
    return None


def _absolute(node, path):
    if not node.level:
        return node.module
    package = module_name(path).split(".")
    if not path.endswith("__init__.py"):
        package.pop()
    base = package[: len(package) - node.level + 1]
    return ".".join(base + ([node.module] if node.module else []))


def _imported(node, path):
    if isinstance(node, ast.Import):
        return [alias.name for alias in node.names]
    base = _absolute(node, path)
    return [base, *(f"{base}.{alias.name}" for alias in node.names)]


def imports(tree, path):
    found = []

    def visit(node, in_function):
        for child in ast.iter_child_nodes(node):
            if isinstance(child, (ast.Import, ast.ImportFrom)):
                found.extend((name, in_function) for name in _imported(child, path))
            nested = isinstance(child, (ast.FunctionDef, ast.AsyncFunctionDef, ast.Lambda))
            visit(child, in_function or nested)

    visit(tree, False)
    return found


def _called(tree):
    return [node.func for node in ast.walk(tree) if isinstance(node, ast.Call)]


def _calls_print(tree):
    return any(isinstance(f, ast.Name) and f.id == "print" for f in _called(tree))


def _calls_sys_exit(tree, names):
    return "sys.exit" in names or any(
        isinstance(f, ast.Attribute)
        and f.attr == "exit"
        and isinstance(f.value, ast.Name)
        and f.value.id == "sys"
        for f in _called(tree)
    )


_STREAMS = {"sys": ("stdout", "stderr", "__stdout__", "__stderr__")}
_REDIRECTS = {"contextlib": ("redirect_stdout", "redirect_stderr")}


def _print_file_nodes(tree):
    return {
        id(node)
        for call in _called_print(tree)
        for keyword in call.keywords
        if keyword.arg == "file"
        for node in ast.walk(keyword.value)
    }


def _called_print(tree):
    return [
        node
        for node in ast.walk(tree)
        if isinstance(node, ast.Call)
        and isinstance(node.func, ast.Name)
        and node.func.id == "print"
    ]


def _bound(tree, attributes):
    return {
        alias.asname or alias.name: attributes[alias.name]
        for node in ast.walk(tree)
        if isinstance(node, ast.Import)
        for alias in node.names
        if alias.name in attributes
    }


def _writes_a_standard_stream(tree, names):
    attributes = {**_STREAMS, **_REDIRECTS}
    if any(f"{module}.{attr}" in names for module, attrs in attributes.items() for attr in attrs):
        return True
    bound, exempt = _bound(tree, attributes), _print_file_nodes(tree)
    return any(
        isinstance(node, ast.Attribute)
        and isinstance(node.value, ast.Name)
        and node.attr in bound.get(node.value.id, ())
        and id(node) not in exempt
        for node in ast.walk(tree)
    )


def _delegating_call(stmt):
    value = stmt.value if isinstance(stmt, ast.Expr) else None
    if isinstance(stmt, ast.Raise):
        exc = stmt.exc
        if isinstance(exc, ast.Call) and getattr(exc.func, "id", None) == "SystemExit":
            value = exc.args[0] if len(exc.args) == 1 else None
    return (
        isinstance(value, ast.Call)
        and not value.args
        and all(kw.arg and isinstance(kw.value, ast.Constant) for kw in value.keywords)
    )


def _main_guard(stmt):
    return (
        isinstance(stmt, ast.If)
        and ast.unparse(stmt.test) == "__name__ == '__main__'"
        and not stmt.orelse
        and len(stmt.body) == 1
        and _delegating_call(stmt.body[0])
    )


def _launcher_assignment(stmt):
    value = stmt.value if isinstance(stmt, ast.Assign) else None
    return (
        isinstance(value, ast.Call)
        and getattr(value.func, "id", None) == "launcher"
        and [ast.unparse(target) for target in stmt.targets] == ["main"]
        and all(isinstance(arg, ast.Constant) for arg in value.args)
        and not value.keywords
    )


def _delegates_only(tree):
    body = tree.body
    if body and isinstance(body[0], ast.Expr) and isinstance(body[0].value, ast.Constant):
        body = body[1:]
    rest = [stmt for stmt in body if not isinstance(stmt, (ast.Import, ast.ImportFrom))]
    if rest and _launcher_assignment(rest[0]):
        rest = rest[1:]
    return not rest or (len(rest) == 1 and (_delegating_call(rest[0]) or _main_guard(rest[0])))


def _core_violations(tree, layers, names):
    found = set()
    if "argparse" in layers:
        found.add("core imports argparse")
    if "cli" in layers:
        found.add("core imports the cli layer")
    if layers & {"web", "webapp"}:
        found.add("core imports a web dependency")
    if _calls_print(tree):
        found.add("core calls print")
    if _calls_sys_exit(tree, names):
        found.add("core calls sys.exit")
    if _writes_a_standard_stream(tree, names):
        found.add("core writes to a standard stream")
    return found


def violations(source, path):
    layer = file_layer(path)
    if layer is None:
        return set()
    tree = ast.parse(source)
    found = imports(tree, path)
    names = {name for name, _ in found}
    layers = {target_layer(name) for name in names}
    if layer == "core":
        found = _core_violations(tree, layers, names)
        return found - {"core writes to a standard stream"} if path in STREAM_EXEMPT else found
    if layer == "cli":
        rules = {
            "cli imports a web dependency": "web" in layers,
            "cli imports chitragupta.webapp at module level": any(
                target_layer(name) == "webapp" and not in_function for name, in_function in found
            ),
        }
    elif layer == "webapp":
        rules = {
            "webapp imports the cli layer": "cli" in layers,
            "webapp imports argparse": "argparse" in layers,
        }
    elif layer == "shim":
        rules = {
            "shim imports outside the cli layer": any(target_layer(n) != "cli" for n in names),
            "shim does more than delegate": not _delegates_only(tree),
        }
    else:
        rules = {
            f"{layer} imports {forbidden}": forbidden in layers
            for forbidden in TEST_LAYERS[layer.removeprefix("tests/")]
        }
    return {rule for rule, broken in rules.items() if broken}


CORE = "chitragupta/core/corpus/ledger.py"


def scanned(root=REPO_ROOT):
    paths = sorted(path for scan in SCAN_ROOTS for path in (root / scan).glob("**/*.py"))
    return {path.relative_to(root).as_posix(): path for path in paths}


def tree_violations(root=REPO_ROOT):
    found = {}
    for relative, path in scanned(root).items():
        for rule in violations(path.read_text(encoding="utf-8"), relative):
            found.setdefault(rule, set()).add(relative)
    return found


def _report(found):
    return "".join(
        f"\n  {rule}:" + "".join(f"\n    {path}" for path in sorted(paths))
        for rule, paths in sorted(found.items())
    )


def test_no_module_breaks_an_import_direction_rule():
    found = tree_violations()
    assert not found, (
        "Modules breaking an import-direction rule:"
        + _report(found)
        + "\n\ncore/ imports neither argparse, the CLI nor the webapp and does not "
        "print, exit or write a standard stream; cli/ reaches chitragupta.webapp only "
        "inside a function; "
        "webapp/ imports neither argparse nor anything from the CLI. Move the code to the layer that "
        "owns it. See docs/CODE-STANDARDS.md."
    )


PLANTED = {
    "core imports argparse": (CORE, "import argparse\n"),
    "core calls print": (CORE, "print('x')\n"),
    "core calls sys.exit": (CORE, "import sys\nsys.exit(1)\n"),
    "core imports the cli layer": (CORE, "from chitragupta.cli import draft\n"),
    "core writes to a standard stream": (CORE, "import sys\nsys.stderr.write('x')\n"),
    "core imports a web dependency": (CORE, "import fastapi\n"),
    "cli imports a web dependency": ("chitragupta/cli/webapp.py", "def f():\n    import uvicorn\n"),
    "cli imports chitragupta.webapp at module level": (
        "chitragupta/cli/webapp.py",
        "from chitragupta.webapp import app\n",
    ),
    "webapp imports the cli layer": ("chitragupta/webapp/app.py", "from chitragupta import cli\n"),
    "webapp imports argparse": ("chitragupta/webapp/_routes/x.py", "import argparse\n"),
    "shim imports outside the cli layer": (
        "chitragupta/corpus.py",
        "from chitragupta import ledger\n",
    ),
    "shim does more than delegate": (
        "chitragupta/corpus.py",
        "from chitragupta.cli.corpus import main\nX = 1\n",
    ),
    "tests/core imports cli": ("tests/core/test_x.py", "from chitragupta.cli import draft\n"),
    "tests/cli imports webapp": ("tests/cli/test_x.py", "from chitragupta import webapp\n"),
    "tests/webapp imports cli": ("tests/webapp/test_x.py", "from chitragupta import cli\n"),
}


def _plant(root, path, source):
    planted = root.joinpath(*path.split("/"))
    planted.parent.mkdir(parents=True, exist_ok=True)
    planted.write_text(source, encoding="utf-8")


@pytest.mark.parametrize("rule", sorted(PLANTED))
def test_a_planted_file_breaking_a_rule_fails_the_tree(tmp_path, rule):
    path, source = PLANTED[rule]
    _plant(tmp_path, path, source)
    assert tree_violations(tmp_path) == {rule: {path}}
    assert rule in _report(tree_violations(tmp_path))


def test_a_planted_tree_without_a_violation_passes(tmp_path):
    _plant(tmp_path, CORE, "import sys\nsys.argv[0]\n")
    _plant(tmp_path, "chitragupta/cli/corpus/ledger.py", "import argparse\nprint('x')\n")
    assert tree_violations(tmp_path) == {}


@pytest.mark.parametrize("path", sorted(STREAM_EXEMPT))
def test_a_planted_stream_write_at_an_exempt_path_passes_and_print_still_fails(tmp_path, path):
    _plant(tmp_path, path, "import sys\nsys.stderr.write('x')\n")
    assert tree_violations(tmp_path) == {}
    _plant(tmp_path, path, "import sys\nsys.stderr.write('x')\nprint('x')\n")
    assert tree_violations(tmp_path) == {"core calls print": {path}}


def test_the_scan_reaches_the_source_tree():
    found = set(scanned())
    assert found == {_relative(path) for path in _python_files(SCAN_ROOTS)}
    assert "chitragupta/core/config.py" in found
    assert "chitragupta/webapp/serve.py" in found
    assert "chitragupta/cli/webapp.py" in found
    assert "chitragupta/core/review/citation_provenance.py" in found
    assert "tests/webapp/test_webapp_app.py" in found
    assert "tests/core/test_package_paths.py" in found
    assert "chitragupta/figure.py" in found
    assert "chitragupta/review.py" in found
    assert "chitragupta/enrich.py" in found
    assert "chitragupta/doctor.py" in found
    assert "chitragupta/core/init.py" in found
    assert "chitragupta/cli/corpus/ledger.py" in found
    assert "chitragupta/corpus.py" in found
    assert "tests/core/corpus/test_ledger.py" in found
    assert "tests/cli/corpus/test_sync.py" in found
    assert "tests/core/review/test_review.py" in found
    assert "tests/cli/review/test_review_entrypoint.py" in found
    assert "tests/core/figure/test_figure_check.py" in found
    assert "tests/cli/test_python_m_targets.py" in found
    assert not any(name.startswith("tests/test_") for name in found)


def test_every_shim_path_exists():
    missing = sorted(path for path in SHIMS if not (REPO_ROOT / path).is_file())
    assert not missing, f"SHIMS names files that do not exist: {missing}"


def test_no_cli_or_main_module_exists_but_the_package_entry_point():
    on_disk = {_relative(path) for path in _python_files(("chitragupta",))}
    assert "chitragupta/cli/main.py" in on_disk
    found = {
        path
        for path in on_disk
        if path.endswith("_cli.py") or path.rsplit("/", 1)[-1] == "__main__.py"
    }
    assert found == {"chitragupta/__main__.py"}


def test_no_module_under_cli_has_a_main_block():
    scanned = _python_files(("chitragupta/cli",))
    assert "chitragupta/cli/enrich.py" in {_relative(path) for path in scanned}
    found = sorted(
        _relative(path)
        for path in scanned
        for stmt in ast.parse(path.read_text(encoding="utf-8")).body
        if isinstance(stmt, ast.If) and ast.unparse(stmt.test) == "__name__ == '__main__'"
    )
    assert found == []


def test_a_file_is_classified_by_its_path():
    assert file_layer("chitragupta/webapp/app.py") == "webapp"
    assert file_layer("chitragupta/cli/draft.py") == "cli"
    assert file_layer("chitragupta/cli/corpus/__init__.py") == "cli"
    assert file_layer("chitragupta/cli/draft/dossier.py") == "cli"
    assert file_layer("chitragupta/core/ledger.py") == "core"
    assert file_layer("chitragupta/core/corpus/ledger.py") == "core"
    assert file_layer("chitragupta/figure.py") == "shim"
    assert file_layer("chitragupta/cli/figure/__init__.py") == "cli"
    assert file_layer("chitragupta/core/figure/_check.py") == "core"
    assert file_layer("chitragupta/review.py") == "shim"
    assert file_layer("chitragupta/enrich.py") == "shim"
    assert file_layer("chitragupta/cli/enrich.py") == "cli"
    assert file_layer("chitragupta/core/corpus/enrich/stages.py") == "core"
    assert file_layer("chitragupta/cli/review/__init__.py") == "cli"
    assert file_layer("chitragupta/core/review/_emit.py") == "core"
    assert file_layer("tests/core/test_ledger.py") == "tests/core"
    assert file_layer("tests/feature-parity/test_census.py") == "tests/feature-parity"
    assert file_layer("tests/test_ledger.py") is None
    assert file_layer("scripts/release.py") is None


def test_a_relative_import_is_resolved_before_it_is_classified():
    tree = ast.parse("from . import _cli\nfrom ..webapp import app\nfrom .x import y\n")
    names = [name for name, _ in imports(tree, "chitragupta/dossier/model.py")]
    assert names == [
        "chitragupta.dossier",
        "chitragupta.dossier._cli",
        "chitragupta.webapp",
        "chitragupta.webapp.app",
        "chitragupta.dossier.x",
        "chitragupta.dossier.x.y",
    ]


def test_a_relative_import_in_a_package_init_resolves_against_the_package_itself():
    tree = ast.parse("from ._cli import main\n")
    assert imports(tree, "chitragupta/core/draft/dossier/__init__.py")[0] == (
        "chitragupta.core.draft.dossier._cli",
        False,
    )


def test_an_import_inside_a_function_is_marked_as_not_at_module_level():
    tree = ast.parse("import a\ndef f():\n    import b\nclass C:\n    import c\n")
    assert imports(tree, "chitragupta/x.py") == [("a", False), ("b", True), ("c", False)]


def test_an_import_target_is_classified_into_its_layer():
    assert target_layer("chitragupta.webapp._launch") == "webapp"
    assert target_layer("chitragupta.cli.draft") == "cli"
    assert target_layer("chitragupta.draft") == "cli"
    assert target_layer("chitragupta.draft_diff") == "core"
    assert target_layer("chitragupta.cli.review") == "cli"
    assert target_layer("chitragupta.core.review") == "core"
    assert target_layer("chitragupta.review") == "cli"
    assert target_layer("chitragupta.figure") == "cli"
    assert target_layer("chitragupta.enrich") == "cli"
    assert target_layer("chitragupta.cli.enrich") == "cli"
    assert target_layer("chitragupta.core.corpus.enrich") == "core"
    assert target_layer("chitragupta.cli.figure") == "cli"
    assert target_layer("chitragupta.core.figure._check") == "core"
    assert target_layer("chitragupta") == "core"
    assert target_layer("starlette.responses") == "web"
    assert target_layer("argparse") == "argparse"


def test_core_importing_argparse_is_a_violation():
    assert "core imports argparse" in violations("import argparse\n", CORE)
    assert "core imports argparse" in violations("from argparse import Namespace\n", CORE)


def test_core_importing_the_cli_layer_is_a_violation():
    for source in (
        "from chitragupta.cli import draft\n",
        "from chitragupta import draft\n",
        "from chitragupta.corpus import main\n",
        "from ....cli.draft import dossier\n",
    ):
        assert violations(source, "chitragupta/core/draft/dossier/model.py") == {
            "core imports the cli layer"
        }, source


def test_core_importing_a_web_dependency_is_a_violation():
    for source in (
        "import fastapi\n",
        "from starlette.responses import Response\n",
        "def f():\n    import uvicorn\n",
        "from chitragupta.webapp import app\n",
    ):
        assert violations(source, CORE) == {"core imports a web dependency"}, source


def test_core_calling_print_is_a_violation():
    assert violations("def f():\n    print('x')\n", CORE) == {"core calls print"}


def test_core_calling_sys_exit_is_a_violation():
    assert violations("import sys\nsys.exit(1)\n", CORE) == {"core calls sys.exit"}
    assert violations("from sys import exit\n", CORE) == {"core calls sys.exit"}


def test_clean_core_is_not_a_violation():
    source = "import sys\nfrom chitragupta.core import config\nfrom . import ledger\nsys.argv[0]\n"
    assert violations(source, CORE) == set()


@pytest.mark.parametrize(
    "source",
    [
        "import sys\nsys.stdout.write('x')\n",
        "import sys\nsys.stderr.flush()\n",
        "import sys\ndef f(stream=sys.stderr):\n    return stream\n",
        "import sys\nreport(stream=sys.stderr if as_json else sys.stdout)\n",
        "import sys\nsys.stdout = wrapped\n",
        "import sys\nsys.stdout, sys.stderr = a, b\n",
        "import sys as _sys\n_sys.__stderr__.write('x')\n",
        "from sys import stderr\n",
        "import contextlib\nwith contextlib.redirect_stdout(buffer):\n    pass\n",
        "from contextlib import redirect_stderr\n",
        "import logging, sys\nlogging.StreamHandler(sys.stderr)\n",
    ],
    ids=[
        "write",
        "flush",
        "default-argument",
        "passed-as-a-stream",
        "assigned",
        "both-assigned",
        "aliased-dunder",
        "imported-by-name",
        "redirected",
        "redirect-imported",
        "handed-to-logging",
    ],
)
def test_core_writing_a_standard_stream_is_a_violation(source):
    assert violations(source, CORE) == {"core writes to a standard stream"}


def test_printing_to_a_standard_stream_is_the_print_rule_alone():
    source = "import sys\nprint('x', file=sys.stderr)\nprint('y', file=stream or sys.stdout)\n"
    assert violations(source, CORE) == {"core calls print"}


def test_the_child_stderr_helper_is_exempt_from_the_stream_rule_alone():
    source = (REPO_ROOT / CHILD_STDERR).read_text(encoding="utf-8")
    assert violations(source, CHILD_STDERR) == set()
    assert violations(source, CORE) == {"core writes to a standard stream"}
    assert violations(source + "print('x')\n", CHILD_STDERR) == {"core calls print"}


def test_the_logging_setup_is_exempt_from_the_stream_rule_alone():
    source = (REPO_ROOT / LOGGING_SETUP).read_text(encoding="utf-8")
    assert "logging.StreamHandler(sys.stderr)" in source
    assert violations(source, LOGGING_SETUP) == set()
    assert violations(source, CORE) == {"core writes to a standard stream"}
    assert violations(source + "print('x')\n", LOGGING_SETUP) == {"core calls print"}


def test_the_parser_stream_wrapper_is_exempt_from_the_stream_rule_alone():
    source = (REPO_ROOT / PARSER_STREAMS).read_text(encoding="utf-8")
    assert "sys.stdout, sys.stderr = " in source
    assert violations(source, PARSER_STREAMS) == set()
    assert violations(source, CORE) == {"core writes to a standard stream"}
    assert violations(source + "print('x')\n", PARSER_STREAMS) == {"core calls print"}


def test_only_the_three_named_files_are_exempt_from_the_stream_rule():
    assert STREAM_EXEMPT == {CHILD_STDERR, LOGGING_SETUP, PARSER_STREAMS}
    assert all((REPO_ROOT / path).is_file() for path in STREAM_EXEMPT)


def test_reading_stdin_or_another_objects_stdout_is_not_a_stream_write():
    source = "import sys\nsys.stdin.read()\nproc.stdout.read()\nexc.stderr\n"
    assert violations(source, CORE) == set()


def test_cli_importing_a_web_dependency_is_a_violation():
    assert violations("def f():\n    import uvicorn\n", "chitragupta/cli/webapp.py") == {
        "cli imports a web dependency"
    }


def test_cli_importing_the_webapp_at_module_level_is_a_violation():
    assert violations("from chitragupta.webapp import app\n", "chitragupta/cli/webapp.py") == {
        "cli imports chitragupta.webapp at module level"
    }


def test_clean_cli_is_not_a_violation():
    source = (
        "import argparse\nfrom chitragupta import ledger\n"
        "def main():\n    from chitragupta.webapp import _launch\n    print('x')\n"
    )
    assert violations(source, "chitragupta/cli/webapp.py") == set()


def test_webapp_importing_the_cli_layer_is_a_violation():
    for source in (
        "from chitragupta.cli import draft\n",
        "from chitragupta.cli.help_format import ClickParser\n",
        "from chitragupta import __main__\n",
    ):
        assert violations(source, "chitragupta/webapp/app.py") == {
            "webapp imports the cli layer"
        }, source


def test_clean_webapp_is_not_a_violation():
    source = "import fastapi\nfrom chitragupta import ledger\nprint('x')\n"
    assert violations(source, "chitragupta/webapp/app.py") == set()


SHIM = "chitragupta/corpus.py"


@pytest.fixture
def as_shim(monkeypatch):
    module = sys.modules[__name__]
    monkeypatch.setattr(module, "SHIMS", frozenset({SHIM}))
    monkeypatch.setattr(module, "_CLI_MODULES", (*_CLI_MODULES, module_name(SHIM)))
    return lambda source: violations(source, SHIM)


def test_a_shim_importing_outside_the_cli_layer_is_a_violation(as_shim):
    source = '"""Shim."""\nfrom chitragupta import ledger\n'
    assert as_shim(source) == {"shim imports outside the cli layer"}
    assert as_shim('"""Shim."""\nimport sys\n') == {"shim imports outside the cli layer"}


def test_a_shim_doing_more_than_delegating_is_a_violation(as_shim):
    for body in (
        "X = 1\n",
        "def main():\n    pass\n",
        "main()\nmain()\n",
        "main(1)\n",
        "raise SystemExit\n",
        "if __name__ == '__main__':\n    main()\nelse:\n    main()\n",
        "if __name__ == '__main__':\n    main()\n    main()\n",
        "if DEBUG:\n    main()\n",
        "'''Second string.'''\n",
    ):
        source = '"""Shim."""\nfrom chitragupta.cli.corpus import main\n' + body
        assert as_shim(source) == {"shim does more than delegate"}, body


@pytest.mark.parametrize(
    "call",
    ["main(True)", "main(configure_logging=flag)", "main(**options)"],
    ids=["positional", "non-constant-keyword", "double-star"],
)
def test_a_shim_forwarding_more_than_a_constant_keyword_is_a_violation(as_shim, call):
    for body in (f"{call}\n", f"if __name__ == '__main__':\n    raise SystemExit({call})\n"):
        source = '"""Shim."""\nfrom chitragupta.cli.corpus import main\n' + body
        assert as_shim(source) == {"shim does more than delegate"}, body


def test_a_shim_forwarding_a_constant_keyword_only_delegates(as_shim):
    for body in (
        "main(configure_logging=True)\n",
        "if __name__ == '__main__':\n    raise SystemExit(main(configure_logging=True))\n",
    ):
        source = '"""Shim."""\nfrom chitragupta.cli.corpus import main\n' + body
        assert as_shim(source) == set(), body


def test_a_shim_may_bind_main_to_a_launcher_of_constants(as_shim):
    head = '"""Shim."""\nfrom chitragupta.cli.entry import launcher\n'
    guard = "if __name__ == '__main__':\n    raise SystemExit(main())\n"
    assert as_shim(head + "main = launcher('chitragupta.cli.corpus', 'corpus')\n" + guard) == set()
    for line in (
        "main = launcher(name)\n",
        "main = launcher('a', flag=True)\n",
        "main = other('a')\n",
        "other = launcher('a')\n",
    ):
        assert as_shim(head + line + guard) == {"shim does more than delegate"}, line
    twice = "main = launcher('a')\n" * 2
    assert as_shim(head + twice + guard) == {"shim does more than delegate"}


def test_a_shim_that_only_delegates_is_not_a_violation(as_shim):
    for body in (
        "",
        "main()\n",
        "raise SystemExit(main())\n",
        "if __name__ == '__main__':\n    raise SystemExit(main())\n",
    ):
        source = '"""Shim."""\nfrom chitragupta.cli.corpus import main\n' + body
        assert as_shim(source) == set(), body
    assert as_shim("from chitragupta.cli.corpus import *\n") == set()


def test_a_test_importing_a_layer_its_directory_forbids_is_a_violation():
    assert violations("from chitragupta.cli import draft\n", "tests/core/test_x.py") == {
        "tests/core imports cli"
    }
    assert violations("from chitragupta import webapp\n", "tests/core/test_x.py") == {
        "tests/core imports webapp"
    }
    assert violations("from chitragupta.webapp import app\n", "tests/cli/test_x.py") == {
        "tests/cli imports webapp"
    }
    assert violations("from chitragupta.corpus import main\n", "tests/webapp/test_x.py") == {
        "tests/webapp imports cli"
    }


def test_a_test_importing_what_its_directory_allows_is_not_a_violation():
    everything = (
        "import pytest\nfrom chitragupta import ledger\nfrom chitragupta.cli import draft\n"
        "from chitragupta.webapp import app\nprint('x')\n"
    )
    assert violations("import pytest\nfrom chitragupta import ledger\n", "tests/core/t.py") == set()
    assert violations("from chitragupta.cli import draft\n", "tests/cli/t.py") == set()
    assert violations("from chitragupta.webapp import app\n", "tests/webapp/t.py") == set()
    assert violations(everything, "tests/feature-parity/t.py") == set()


def test_an_unclassified_file_is_not_checked():
    assert violations("import argparse\nprint('x')\n", "tests/test_x.py") == set()


_PROBE = (
    "import contextlib, io, json, sys\n"
    "{prelude}"
    "from chitragupta.__main__ import main\n"
    "with contextlib.redirect_stdout(io.StringIO()), contextlib.suppress(SystemExit):\n"
    "    main(['--help'])\n"
    "sys.stdout.write(json.dumps(sorted(sys.modules)))\n"
)


def _web_modules_loaded_by_help(prelude=""):
    result = run_python("-c", _PROBE.format(prelude=prelude), check=True)
    loaded = json.loads(result.stdout)
    assert "chitragupta.__main__" in loaded
    return sorted(name for name in loaded if target_layer(name) in ("web", "webapp"))


def test_chitragupta_help_loads_no_web_dependency():
    assert _web_modules_loaded_by_help() == []


def test_the_help_probe_sees_a_web_module_when_one_is_loaded():
    assert "chitragupta.webapp" in _web_modules_loaded_by_help("import chitragupta.webapp\n")


def binds_main(source):
    try:
        symbol = symtable.symtable(source, "<core>", "exec").lookup("main")
    except KeyError:
        return False
    return symbol.is_assigned() or symbol.is_imported()


def lazy_main(module):
    lazy = vars(module).get("__getattr__")
    if lazy is None:
        return False
    try:
        lazy("main")
    except AttributeError:
        return False
    return True


def _defines_getattr(source):
    return any(
        isinstance(stmt, ast.FunctionDef) and stmt.name == "__getattr__"
        for stmt in ast.parse(source).body
    )


def test_no_core_module_defines_or_lazily_returns_main():
    core = {
        _relative(path): path.read_text(encoding="utf-8")
        for path in _python_files(("chitragupta",))
        if file_layer(_relative(path)) == "core"
    }
    assert "chitragupta/__init__.py" in core
    assert sorted(path for path, source in core.items() if binds_main(source)) == []
    lazy = sorted(path for path, source in core.items() if _defines_getattr(source))
    assert lazy == ["chitragupta/__init__.py"]
    assert not any(lazy_main(importlib.import_module(module_name(path))) for path in lazy)


@pytest.mark.parametrize(
    "source",
    ["def main():\n    pass\n", "from x import main\n", "main = run\n", "import main\n"],
    ids=["defined", "imported-by-name", "assigned", "imported"],
)
def test_a_module_binding_main_is_found(source):
    assert binds_main(source)


def test_a_module_only_calling_main_does_not_bind_it():
    assert not binds_main("x.main()\nrun(main)\n")
    assert not binds_main("x = 1\n")


def _load(path):
    spec = importlib.util.spec_from_file_location(path.parent.name, path)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@pytest.mark.parametrize(
    "source, found",
    [
        ("def __getattr__(name):\n    return print\n", True),
        ("def __getattr__(name):\n    raise AttributeError(name)\n", False),
        ("", False),
    ],
    ids=["returns-one", "refuses", "no-getattr"],
)
def test_a_module_getattr_returning_main_is_found(tmp_path, source, found):
    _plant(tmp_path, "pkg/__init__.py", source)
    assert lazy_main(_load(tmp_path / "pkg" / "__init__.py")) is found
