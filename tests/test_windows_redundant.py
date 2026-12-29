from types import SimpleNamespace

import pytest

from tests import windows_redundant

PLAIN = "def test_it():\n    assert True\n"


def _item(root, relative, source=PLAIN):
    path = root / relative
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(source, encoding="utf-8")
    marks = []
    return SimpleNamespace(path=path, marks=marks, add_marker=lambda m: marks.append(m.name))


@pytest.mark.parametrize(
    "name", ["tests/feature-parity/test_parity_read.py", "tests/test_wheel_contents.py"]
)
def test_the_parity_suites_and_the_wheel_test_are_redundant_whatever_they_name(name):
    assert windows_redundant.is_windows_redundant(name, "# Windows")


@pytest.mark.parametrize(
    "name",
    [
        "tests/webapp/test_webapp_writes.py",
        "tests/core/policy/test_guard.py",
        "tests/core/review/feedback/test_rewrite.py",
        "tests/core/tikz/test_tikz_scan.py",
    ],
)
def test_a_webapp_policy_review_or_tikz_test_is_redundant_unless_it_names_windows(name):
    assert windows_redundant.is_windows_redundant(name, PLAIN)
    for word in ("Windows", 'os.name == "nt"', 'sys.platform == "win32"'):
        assert not windows_redundant.is_windows_redundant(name, PLAIN + word)


@pytest.mark.parametrize(
    "name",
    [
        "tests/core/test_file_lock.py",
        "tests/core/draft/test_render_output.py",
        "tests/test_content_guard.py",
        "tests/test_wheel_contents_other.py",
    ],
)
def test_everything_else_is_not(name):
    assert not windows_redundant.is_windows_redundant(name, PLAIN)


def test_a_test_outside_the_root_is_left_alone(tmp_path):
    outside = _item(tmp_path / "elsewhere", "tests/feature-parity/test_parity_write.py")
    windows_redundant.pytest_collection_modifyitems(
        SimpleNamespace(rootpath=tmp_path / "repo"), [outside]
    )
    assert outside.marks == []


def test_the_hook_marks_only_those_tests(tmp_path):
    parity = _item(tmp_path, "tests/feature-parity/test_parity_write.py")
    webapp = _item(tmp_path, "tests/webapp/test_webapp_writes.py")
    named = _item(tmp_path, "tests/webapp/test_webapp_paths.py", "# Windows\n")
    other = _item(tmp_path, "tests/core/test_file_lock.py")
    items = [parity, webapp, named, other]
    windows_redundant.pytest_collection_modifyitems(SimpleNamespace(rootpath=tmp_path), items)
    assert parity.marks == webapp.marks == ["windows_redundant"]
    assert named.marks == other.marks == []
