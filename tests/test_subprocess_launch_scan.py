import ast
import os
from pathlib import Path

from tests.conftest import REPO_ROOT, run_python

TESTS = Path(__file__).resolve().parent

_WHERE = "import chitragupta, os; print(os.path.dirname(os.path.dirname(chitragupta.__file__)))"


class TestRunPython:
    def test_a_child_outside_the_repository_imports_this_checkout(self, system_python, tmp_path):
        env = {"PATH": os.environ.get("PATH", "")}
        result = run_python("-c", _WHERE, python=system_python, cwd=tmp_path, env=env)
        assert result.returncode == 0, result.stderr
        assert Path(result.stdout.strip()) == REPO_ROOT

    def test_a_callers_own_pythonpath_stays_ahead_of_the_checkout(self, tmp_path):
        lib = tmp_path / "lib"
        (lib / "chitragupta").mkdir(parents=True)
        (lib / "chitragupta" / "__init__.py").write_text("", encoding="utf-8")
        env = {**os.environ, "PYTHONPATH": str(lib)}
        result = run_python("-c", _WHERE, cwd=tmp_path, env=env)
        assert result.returncode == 0, result.stderr
        assert Path(result.stdout.strip()) == lib

    def test_coverage_follows_the_child_only_from_the_root(self, tmp_path):
        probe = "import os; print(sorted(k for k in os.environ if k.startswith('COV_CORE')))"
        datafile = str(tmp_path / ".coverage")
        env = {**os.environ, "COV_CORE_SOURCE": ":", "COV_CORE_DATAFILE": datafile}
        elsewhere = run_python("-c", probe, cwd=tmp_path, env=env)
        at_root = run_python("-c", probe, env=env)
        assert elsewhere.stdout.strip() == "[]"
        assert "COV_CORE_SOURCE" in at_root.stdout


EXEMPT = {
    "test_citation_gate_hook.py::test_interpreter_that_cannot_import_chitragupta_is_named_as_the_fault": (
        "Probes whether a bare interpreter can import chitragupta *without* "
        "this checkout on its path; run_python would put it there and make "
        "the probe pass for the wrong reason."
    ),
    "test_session_start_hook.py::run": (
        "PreflightRepo.run() launches the SessionStart hook script by path "
        "(not the package itself) with a *python_args splat for interpreter "
        "flags like -S, and this file's tests manage their own env/PYTHONPATH "
        "per case -- including #891 gap 2's no-installed-chitragupta test, "
        "which specifically needs run_python's always-appended PYTHONPATH "
        "absent to simulate that state."
    ),
    "webapp/test_webapp_server.py::_start_webapp": (
        "Starts a long-running `chitragupta webapp` child, in its own process "
        "group, for a test to signal mid-run; run_python waits for the child to "
        "exit. It puts this checkout on the child's PYTHONPATH itself, as "
        "run_python would."
    ),
    "cli/corpus/test_sync_json_lines.py::test_sigint_during_the_pool_ends_the_stream_with_interrupted_and_130": (
        "Reads a running `corpus sync --json` child's lines until its pool "
        "starts, then signals it; run_python waits for the child to exit. "
        "It puts this checkout on the child's PYTHONPATH itself."
    ),
    "core/corpus/test_pdf_text.py::test_sigint_during_a_line_still_ends_the_stream_with_interrupted": (
        "Signals a child that writes lines in a loop once it has written some; "
        "run_python waits for the child to exit. It puts this checkout on the "
        "child's PYTHONPATH itself."
    ),
    "fake_pipeline.py::_orphan": (
        "The scripted job child leaves a process behind on purpose, holding its "
        "pipes past its own exit; that process imports nothing from chitragupta."
    ),
    "fake_pipeline.py::_stray": (
        "The scripted job child leaves a process in its group that ignores "
        "SIGINT and SIGTERM, on purpose; that process imports nothing from "
        "chitragupta."
    ),
    "webapp/test_webapp_spare.py::_cut": (
        "Stands in for a slow-verb child, as a spawn the lane talks to over "
        "its pipes, and dies part-way through its answer; it imports nothing "
        "from chitragupta."
    ),
    "cli/test_enrich_json_lines.py::test_sigint_during_a_stage_ends_the_stream_with_interrupted_and_130": (
        "Reads a running `enrich --json` child's lines until a stage starts, "
        "then signals it; run_python waits for the child to exit. It puts "
        "this checkout on the child's PYTHONPATH itself."
    ),
    "webapp/test_searcher.py::__call__": (
        "Starts a scripted long-lived child that answers over its pipes until it "
        "is closed; run_python waits for the child to exit. It puts this checkout "
        "on the child's PYTHONPATH itself."
    ),
}

_LAUNCHERS = {"run", "Popen", "call", "check_call", "check_output"}


def _is_interpreter(node) -> bool:
    if isinstance(node, ast.BoolOp):
        return any(_is_interpreter(value) for value in node.values)
    if isinstance(node, ast.Call):
        return any(isinstance(a, ast.Constant) and "python" in str(a.value) for a in node.args)
    if isinstance(node, ast.Attribute):
        is_sys = node.attr == "executable" and getattr(node.value, "id", None) == "sys"
        return is_sys or "python" in node.attr
    return isinstance(node, ast.Name) and "python" in node.id


def _launches_the_package(elements: list) -> bool:
    if not elements or not _is_interpreter(elements[0]):
        return False
    if len(elements) > 1 and isinstance(elements[1], ast.Starred):
        return True
    for i, element in enumerate(elements[1:], start=1):
        value = element.value if isinstance(element, ast.Constant) else None
        if value == "-c" or str(value).startswith("-mchitragupta"):
            return True
        if value == "-m" and i + 1 < len(elements):
            target = elements[i + 1]
            if not isinstance(target, ast.Constant):
                return True
            return str(target.value).startswith("chitragupta")
    return False


def _subprocess_names(tree) -> "tuple[set, set]":
    modules, functions = {"subprocess"}, set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            modules |= {a.asname or a.name for a in node.names if a.name == "subprocess"}
        elif isinstance(node, ast.ImportFrom) and node.module == "subprocess":
            functions |= {a.asname or a.name for a in node.names if a.name in _LAUNCHERS}
    return modules, functions


def _is_launch_call(node, modules, functions) -> bool:
    if not (isinstance(node, ast.Call) and node.args):
        return False
    func = node.func
    if isinstance(func, ast.Name):
        return func.id in functions
    return (
        isinstance(func, ast.Attribute)
        and func.attr in _LAUNCHERS
        and getattr(func.value, "id", None) in modules
    )


def _argv_elements(arg, scope) -> "list | None":
    if isinstance(arg, (ast.List, ast.Tuple)):
        return arg.elts
    if isinstance(arg, ast.Name):
        for node in ast.walk(scope):
            if isinstance(node, ast.Assign) and any(
                isinstance(t, ast.Name) and t.id == arg.id for t in node.targets
            ):
                if isinstance(node.value, (ast.List, ast.Tuple)):
                    return node.value.elts
    return None


def _scopes(tree):
    yield "<module>", tree
    for node in ast.walk(tree):
        if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef, ast.ClassDef)):
            yield node.name, node


def direct_launches(source: str) -> "list[tuple[str, int]]":
    tree = ast.parse(source)
    modules, functions = _subprocess_names(tree)
    found = {}
    for name, scope in _scopes(tree):
        for node in ast.walk(scope):
            if not _is_launch_call(node, modules, functions):
                continue
            elements = _argv_elements(node.args[0], scope)
            if elements is not None and _launches_the_package(elements):
                found[node.lineno] = name  # later, inner scopes overwrite outer ones
    return sorted(((name, line) for line, name in found.items()), key=lambda item: item[1])


def _test_files():
    return {p.relative_to(TESTS).as_posix(): p for p in sorted(TESTS.rglob("*.py"))}


def test_the_scan_reaches_tests_in_subdirectories():
    assert "webapp/test_webapp_server.py" in _test_files()


def test_every_package_launch_goes_through_run_python():
    offenders = []
    for name, path in _test_files().items():
        if name == "conftest.py":  # run_python itself
            continue
        for function, line in direct_launches(path.read_text(encoding="utf-8")):
            if f"{name}::{function}" not in EXEMPT:
                offenders.append(f"{name}:{line} in {function}()")
    assert not offenders, (
        "launch the package through tests.conftest.run_python, which puts "
        "this checkout on the child's PYTHONPATH:\n  " + "\n  ".join(offenders)
    )


def test_every_exemption_still_names_a_direct_launch():
    for key in EXEMPT:
        filename, function = key.split("::")
        launches = direct_launches((TESTS / filename).read_text(encoding="utf-8"))
        assert function in {name for name, _line in launches}, f"stale exemption: {key}"


class TestTheDetectorSeesTheShapesItWasWrittenFor:
    def test_the_entrypoint_modules_run_helper(self):
        old = (
            "def _run(*argv):\n"
            "    return subprocess.run(\n"
            "        [sys.executable, *argv],\n"
            "        cwd=str(REPO_ROOT),\n"
            "        capture_output=True,\n"
            "        text=True,\n"
            "    )\n"
        )
        assert direct_launches(old) == [("_run", 2)]

    def test_a_dash_m_launch_and_a_system_python_one(self):
        old = (
            "def test_a(self):\n"
            '    subprocess.run([sys.executable, "-m", "chitragupta.corpus", "sync", "--help"])\n'
            "def test_b(self, system_python):\n"
            '    subprocess.run([system_python, "-m", "chitragupta.draft", "gate", str(d)])\n'
            "def test_c(self, layer):\n"
            '    subprocess.run([sys.executable, "-m", f"chitragupta.{layer}", "--help"])\n'
        )
        assert [name for name, _line in direct_launches(old)] == ["test_a", "test_b", "test_c"]

    def test_a_dash_c_program(self):
        old = 'def test_d(self):\n    subprocess.run([sys.executable, "-c", program], env=env)\n'
        assert direct_launches(old) == [("test_d", 2)]

    def test_what_is_not_the_package_is_left_alone(self):
        source = (
            "def test_e(self):\n"
            '    subprocess.run(["git", "init", "-q", "."])\n'
            "    subprocess.run([sys.executable, str(self.hook)])\n"
            '    subprocess.run(["kpsewhich", "tikz.sty"])\n'
            '    subprocess.run([sys.executable, "-m", "pip", "--version"])\n'
            '    run_python("-m", "chitragupta.corpus", "sync", "--help")\n'
            '    subprocess.run([sys.executable, str(REPO_ROOT / "scripts" / "x.py"), *args])\n'
        )
        assert direct_launches(source) == []

    def test_a_module_named_by_a_variable(self):
        old = (
            "def _help(module_path):\n"
            '    return subprocess.run([sys.executable, "-m", module_path, "--help"])\n'
        )
        assert direct_launches(old) == [("_help", 2)]

    def test_an_argv_bound_to_a_name_first(self):
        old = (
            "def test_f(self):\n"
            '    cmd = [sys.executable, "-m", "chitragupta.draft", "gate"]\n'
            "    subprocess.run(cmd, capture_output=True)\n"
        )
        assert direct_launches(old) == [("test_f", 3)]

    def test_a_tuple_argv_and_a_fused_dash_m(self):
        old = 'def test_g(self):\n    subprocess.run((sys.executable, "-mchitragupta.corpus"))\n'
        assert direct_launches(old) == [("test_g", 2)]

    def test_an_aliased_module_or_a_bare_imported_run(self):
        old = (
            "import subprocess as sp\n"
            "from subprocess import run\n"
            "def test_h(self):\n"
            '    sp.run([sys.executable, "-m", "chitragupta.corpus"])\n'
            '    run([sys.executable, "-m", "chitragupta.review"])\n'
        )
        assert direct_launches(old) == [("test_h", 4), ("test_h", 5)]

    def test_an_interpreter_found_by_which_or_held_on_self(self):
        old = (
            "class TestI:\n"
            "    def test_i(self):\n"
            '        subprocess.run([shutil.which("python3"), "-m", "chitragupta"])\n'
            '        subprocess.run([self.python, "-c", "import chitragupta"])\n'
        )
        assert direct_launches(old) == [("test_i", 3), ("test_i", 4)]

    def test_a_launch_outside_any_function(self):
        old = 'PROBE = subprocess.run([sys.executable, "-c", "import chitragupta"])\n'
        assert direct_launches(old) == [("<module>", 1)]
