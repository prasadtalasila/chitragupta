import os

import pytest

from chitragupta.core import config
from chitragupta.core.refusals import OutsideProject
from chitragupta.webapp import _paths
from chitragupta.webapp._paths import OUTPUTS, PROJECT, RENDERED, confined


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
    assert confined("content/drafts/a.md", "draft") == "content/drafts/a.md"


def test_a_path_is_stated_from_the_working_directory_below_the_root(root, monkeypatch):
    monkeypatch.chdir(root / "content" / "drafts")
    assert confined("content/drafts/a.md", "draft") == "a.md"
    assert confined("content/drafts/../../x.md", "draft") == "../../x.md"


def test_an_absolute_path_inside_the_project_is_kept(root):
    absolute = str(root / "content" / "drafts" / "a.md")
    assert confined(absolute, "draft") == "content/drafts/a.md"


def test_a_missing_path_inside_the_project_is_left_to_the_core(root):
    assert confined("content/drafts/nope.md", "draft") == "content/drafts/nope.md"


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


@pytest.fixture
def mirrors(root, monkeypatch):
    for name, folder in (("RENDERED_DIR", "rendered"), ("REVIEW_DIR", "review")):
        monkeypatch.setattr(config, name, root / "content" / folder)
    return root


@pytest.mark.parametrize(
    "value",
    [
        "content/rendered/dt/survey.pdf",
        "content/review/dt/survey.agenda.md",
        "content/rendered",
        "./content/review/../rendered/x.md",
    ],
)
def test_a_path_in_either_output_mirror_is_inside_the_outputs(mirrors, value):
    assert confined(value, "out", OUTPUTS) == os.path.normpath(value).replace(os.sep, "/")


@pytest.mark.parametrize(
    "value",
    [
        "content/drafts/a.md",
        "content/renderedx/a.md",
        "content/rendered/../drafts/a.md",
        "config.toml",
        "../outside/secret.md",
    ],
)
def test_a_path_outside_both_mirrors_is_refused_naming_the_outputs(mirrors, value):
    with pytest.raises(
        OutsideProject, match="^`out` resolves outside the rendered and review folders.$"
    ):
        confined(value, "out", OUTPUTS)


def test_a_symlink_from_a_mirror_into_the_drafts_is_outside_the_outputs(mirrors):
    (mirrors / "content" / "rendered").mkdir(parents=True)
    (mirrors / "content" / "rendered" / "a.md").symlink_to(mirrors / "content" / "drafts" / "a.md")
    with pytest.raises(OutsideProject):
        confined("content/rendered/a.md", "out", OUTPUTS)


def test_the_rendered_area_holds_the_rendered_mirror_alone(mirrors):
    assert confined("content/rendered/b/glossary.tex", "glossary", RENDERED) == (
        "content/rendered/b/glossary.tex"
    )
    with pytest.raises(OutsideProject, match="^`glossary` resolves outside the rendered folder.$"):
        confined("content/review/b/glossary.tex", "glossary", RENDERED)


def test_a_project_whose_root_sits_behind_a_symlink_is_not_refused(root, tmp_path, monkeypatch):
    os.symlink(root, tmp_path / "link")
    monkeypatch.setattr(config, "PROJECT_ROOT", tmp_path / "link")
    assert _paths.unlinked("content/drafts/a.md", "draft") is None


def test_a_symlink_below_the_root_is_refused(root):
    os.symlink(root / "content" / "drafts" / "a.md", root / "content" / "drafts" / "b.md")
    with pytest.raises(OutsideProject, match="symlink below the project root"):
        _paths.unlinked("content/drafts/b.md", "draft")


def test_a_path_outside_the_project_is_refused_before_any_symlink_is_looked_at(root, tmp_path):
    with pytest.raises(OutsideProject, match="resolves outside the project"):
        _paths.unlinked(str(tmp_path / "outside" / "secret.md"), "draft")
