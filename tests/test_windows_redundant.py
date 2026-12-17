from pathlib import Path
from types import SimpleNamespace

from tests import windows_redundant

ROOT = Path("/repo")


def _item(relative):
    marks = []
    return SimpleNamespace(
        path=ROOT / relative, marks=marks, add_marker=lambda m: marks.append(m.name)
    )


def test_the_parity_suites_and_the_wheel_test_are_redundant_on_windows():
    for name in ("tests/feature-parity/test_parity_read.py", "tests/test_wheel_contents.py"):
        assert windows_redundant.is_windows_redundant(name)


def test_everything_else_is_not():
    for name in (
        "tests/core/test_file_lock.py",
        "tests/webapp/test_webapp_writes.py",
        "tests/test_content_guard.py",
        "tests/test_wheel_contents_other.py",
    ):
        assert not windows_redundant.is_windows_redundant(name)


def test_a_test_outside_the_root_is_left_alone():
    outside = _item("tests/feature-parity/test_parity_write.py")
    outside.path = Path("/elsewhere/tests/feature-parity/test_parity_write.py")
    windows_redundant.pytest_collection_modifyitems(SimpleNamespace(rootpath=ROOT), [outside])
    assert outside.marks == []


def test_the_hook_marks_only_those_tests():
    parity = _item("tests/feature-parity/test_parity_write.py")
    other = _item("tests/core/test_file_lock.py")
    windows_redundant.pytest_collection_modifyitems(SimpleNamespace(rootpath=ROOT), [parity, other])
    assert parity.marks == ["windows_redundant"]
    assert other.marks == []
