import ast
import tomllib
from collections import Counter
from pathlib import Path

import pytest

TESTS = Path(__file__).resolve().parent
REGISTER = TESTS / "private_patches.toml"
HOME = "tests/substitutes.py"
BY_NAME = {"setattr", "delattr", "object"}
BY_TARGET = {"setitem", "delitem", "patch"}
NOT_OURS = "os._exit"


def _target(call):
    verb = call.func.attr if isinstance(call.func, ast.Attribute) else getattr(call.func, "id", "")
    args = [a.value if isinstance(a, ast.Constant) else ast.unparse(a) for a in call.args[:2]]
    if not args or not isinstance(args[0], str):
        return ""
    is_path = verb in BY_TARGET or isinstance(call.args[0], ast.Constant)
    if is_path and verb in BY_NAME | BY_TARGET:
        return args[0]
    named = verb in BY_NAME and len(args) == 2 and isinstance(call.args[1], ast.Constant)
    return f"{args[0]}.{args[1]}" if named else ""


def private_patches(source):
    found = []
    for node in ast.walk(ast.parse(source)):
        if isinstance(node, ast.Call):
            owner_and_name = ".".join(_target(node).split(".")[-2:])
            name = owner_and_name.rpartition(".")[2]
            if name[:1] == "_" and name[:2] != "__" and owner_and_name != NOT_OURS:
                found.append(owner_and_name)
    return found


def _sources():
    return {
        path.relative_to(TESTS.parent).as_posix(): path.read_text(encoding="utf-8")
        for path in sorted(TESTS.rglob("*.py"))
    }


def drift(found, register):
    lines = []
    for path in sorted(found.keys() | register.keys()):
        now, held = found.get(path, 0), register.get(path, 0)
        if now > held:
            lines.append(
                f"{path} patches private names {now} times, {held} allowed: "
                f"use a public name, or patch it once in {HOME} and call that"
            )
        elif now < held:
            fix = f'set "{path}" = {now}' if now else f'delete the "{path}" line'
            lines.append(f"{path} is down from {held} to {now}: {fix} in tests/{REGISTER.name}")
    return lines


def test_no_file_patches_more_private_names_than_registered():
    counts = {path: len(private_patches(source)) for path, source in _sources().items()}
    found = {path: count for path, count in counts.items() if count and path != HOME}
    lines = drift(found, tomllib.loads(REGISTER.read_text(encoding="utf-8")))
    assert not lines, "\n".join(lines)


def test_the_shared_file_patches_each_private_name_once():
    repeated = [name for name, n in Counter(private_patches(_sources()[HOME])).items() if n > 1]
    assert not repeated


@pytest.mark.parametrize(
    ("source", "expected"),
    [
        ('monkeypatch.setattr(config_load, "_toml", {})', ["config_load._toml"]),
        ('patched.setattr(a.b, "_c", 1)', ["b._c"]),
        ('monkeypatch.setattr("chitragupta.core.x._y", 1)', ["x._y"]),
        ('monkeypatch.delattr(x, "_y")', ["x._y"]),
        ('mock.patch("chitragupta.core.x._y")', ["x._y"]),
        ('mock.patch.object(x, "_y")', ["x._y"]),
        ('monkeypatch.setitem(x._TABLE, "a", 1)', ["x._TABLE"]),
        ('monkeypatch.setattr(_x, "public", 1)', []),
        ('monkeypatch.setattr(x, "__file__", "a")', []),
        ('monkeypatch.setattr(os, "_exit", f)', []),
        ("monkeypatch.setattr(x, name, 1)", []),
        ("x._y(1)", []),
    ],
)
def test_what_counts_as_a_private_patch(source, expected):
    assert private_patches(source) == expected


def test_a_rise_and_a_fall_each_say_what_to_do():
    assert drift({"a.py": 2, "b.py": 1, "same.py": 1}, {"b.py": 3, "gone.py": 1, "same.py": 1}) == [
        "a.py patches private names 2 times, 0 allowed: use a public name, or patch it once in "
        "tests/substitutes.py and call that",
        'b.py is down from 3 to 1: set "b.py" = 1 in tests/private_patches.toml',
        'gone.py is down from 1 to 0: delete the "gone.py" line in tests/private_patches.toml',
    ]
