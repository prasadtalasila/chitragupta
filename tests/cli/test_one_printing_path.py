import ast
from pathlib import Path

import chitragupta.cli

CLI = Path(chitragupta.cli.__file__).parent

PRINTING_PATH = frozenset(
    {"_run.py", "command_help.py", "front.py", "help_format.py", "terminal_hook.py"}
)

WRITES_LEFT_TO_MOVE = {
    "config/setting.py": 2,
    "config/wizard.py": 2,
    "corpus/discover.py": 5,
    "corpus/sync.py": 3,
    "draft/__init__.py": 1,
    "draft/_dossier_run.py": 2,
    "draft/diff.py": 4,
    "draft/figures.py": 3,
    "draft/gate.py": 3,
    "draft/retrieve.py": 6,
    "enrich.py": 2,
    "figure/look.py": 1,
    "install.py": 1,
    "review/__init__.py": 1,
    "review/_emit.py": 3,
    "review/verbatim.py": 2,
}


def _is_stream(node):
    return isinstance(node, ast.Attribute) and node.attr in ("stdout", "stderr")


def writes(tree):
    found = []
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call):
            continue
        func = node.func
        if isinstance(func, ast.Name) and func.id == "print":
            found.append(node.lineno)
        elif isinstance(func, ast.Attribute) and (
            (func.attr in ("dump", "dumps") and getattr(func.value, "id", None) == "json")
            or (func.attr in ("write", "writelines") and _is_stream(func.value))
        ):
            found.append(node.lineno)
    return found


def test_outside_the_printing_path_only_the_registered_modules_write_and_none_more():
    found = {}
    for path in sorted(CLI.rglob("*.py")):
        name = path.relative_to(CLI).as_posix()
        lines = writes(ast.parse(path.read_text(encoding="utf-8")))
        if lines and name not in PRINTING_PATH:
            found[name] = len(lines)
    assert found == WRITES_LEFT_TO_MOVE


def test_the_scan_finds_each_way_of_writing_a_stream():
    tree = ast.parse(
        "print('x')\n"
        "sys.stdout.write('x')\n"
        "sys.stderr.writelines(['x'])\n"
        "json.dump({}, handle)\n"
        "text = json.dumps({})\n"
        "handle.write('x')\n"
    )
    assert writes(tree) == [1, 2, 3, 4, 5]
