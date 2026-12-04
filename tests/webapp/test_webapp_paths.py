import os

import pytest

from chitragupta.core import config
from chitragupta.core.refusals import OutsideProject
from chitragupta.webapp import _paths
from chitragupta.webapp._paths import PROJECT, confined


@pytest.fixture
def root(tmp_path, monkeypatch):
    found = tmp_path / "project"
    (found / "content" / "drafts").mkdir(parents=True)
    (found / "content" / "drafts" / "a.md").write_text("# A\n", encoding="utf-8")
    (tmp_path / "outside").mkdir()
    (tmp_path / "outside" / "secret.md").write_text("x\n", encoding="utf-8")
    monkeypatch.setattr(config, "PROJECT_ROOT", found)
    monkeypatch.chdir(found)
    return found


def test_a_path_inside_the_project_reaches_the_core_unchanged_from_the_root(root):
    assert confined("content/drafts/a.md", "draft") == os.path.join("content", "drafts", "a.md")


def test_a_path_is_stated_from_the_working_directory_below_the_root(root, monkeypatch):
    monkeypatch.chdir(root / "content" / "drafts")
    assert confined("content/drafts/a.md", "draft") == "a.md"
    assert confined("content/drafts/../../x.md", "draft") == os.path.join("..", "..", "x.md")


def test_an_absolute_path_inside_the_project_is_kept(root):
    absolute = str(root / "content" / "drafts" / "a.md")
    assert confined(absolute, "draft") == os.path.join("content", "drafts", "a.md")


def test_a_missing_path_inside_the_project_is_left_to_the_core(root):
    assert confined("content/drafts/nope.md", "draft") == os.path.join(
        "content", "drafts", "nope.md"
    )


def _symlinked(root, tmp_path):
    (root / "content" / "drafts" / "out.md").symlink_to(tmp_path / "outside" / "secret.md")
    (root / "content" / "drafts" / "out").symlink_to(tmp_path / "outside")
    (root / "content" / "drafts" / "loop").symlink_to(root / "content" / "drafts" / "loop")


@pytest.mark.parametrize(
    "value",
    [
        "../outside/secret.md",
        "content/../../outside/secret.md",
        "content/drafts/out.md",
        "content/drafts/out/secret.md",
        "content/drafts/loop",
        "content/drafts/a\0.md",
    ],
)
def test_a_path_that_lands_outside_the_project_is_refused_naming_its_field(root, tmp_path, value):
    _symlinked(root, tmp_path)
    with pytest.raises(OutsideProject, match="^`book` resolves outside the project.$"):
        confined(value, "book")


def test_an_absolute_path_outside_the_project_is_refused(root, tmp_path):
    with pytest.raises(OutsideProject):
        confined(str(tmp_path / "outside" / "secret.md"), "draft", PROJECT)


def test_a_path_with_no_relative_form_is_passed_whole(root, monkeypatch):
    def no_relative_path(path, start):
        raise ValueError(f"path is on mount {path!r}, start on mount {start!r}")

    monkeypatch.setattr(_paths.os.path, "relpath", no_relative_path)
    assert confined("content/drafts/a.md", "draft") == str(root / "content" / "drafts" / "a.md")


def test_a_path_that_cannot_be_resolved_is_refused(root, monkeypatch):
    def unreadable(path, root):
        raise OSError("unreadable")

    monkeypatch.setattr(config, "resolves_inside", unreadable)
    with pytest.raises(OutsideProject):
        confined("content/drafts/a.md", "draft")
