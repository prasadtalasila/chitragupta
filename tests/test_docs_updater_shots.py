import importlib.util
import io
import subprocess

import pytest

from tests.conftest import REPO_ROOT

SCRIPT = REPO_ROOT / ".claude" / "skills" / "docs-updater" / "scripts" / "shots.py"
_SPEC = importlib.util.spec_from_file_location("docs_updater_shots", SCRIPT)
shots = importlib.util.module_from_spec(_SPEC)
_SPEC.loader.exec_module(shots)


def test_every_picture_of_the_docs_has_a_maker_and_a_page():
    lines, problems = shots.problems_in(REPO_ROOT)
    assert len(lines) >= 50
    assert problems == []


def test_the_pictures_listed_as_made_by_hand_exist():
    assert [name for name in shots.BY_HAND if not (REPO_ROOT / name).is_file()] == []


@pytest.fixture
def project(tmp_path):
    for folder in ("docs/images/web", "frontend/e2e"):
        (tmp_path / folder).mkdir(parents=True)
    (tmp_path / "README.md").write_text("# Home\n", encoding="utf-8")
    (tmp_path / "docs" / "A.md").write_text("![x](images/web/taken.png)\n", encoding="utf-8")
    (tmp_path / "frontend/e2e/docs-a.test.ts").write_text('shot(p, WEB, "taken");\n', "utf-8")
    return tmp_path


def test_a_picture_no_test_takes_and_no_page_shows_is_two_problems(project, capsys):
    (project / "docs/images/web/taken.png").write_bytes(b"x")
    assert shots.main(["list"], project) == 0
    (project / "docs/images/web/stray.png").write_bytes(b"x")
    assert shots.main(["list"], project) == 1
    said = capsys.readouterr().err
    assert "stray.png: no docs-*.test.ts takes it" in said
    assert "stray.png: no page shows it" in said


def test_a_page_showing_a_longer_name_does_not_count_for_a_shorter_one(project):
    pages = {"A.md": "![x](images/web/taken.png.old)"}
    assert shots.pages_showing("docs/images/web/taken.png", pages) == []


def _png(marks=(), size=(1408, 200)):
    image = pytest.importorskip("PIL.Image").new("L", size, 255)
    for mark in marks:
        image.putpixel(mark, 0)
    out = io.BytesIO()
    image.save(out, "PNG")
    return out.getvalue()


def test_only_pixels_below_the_top_bar_count():
    assert shots.changed_share(_png(), _png([(5, 47)])) == 0
    assert shots.changed_share(_png(), _png([(5, 48)])) > 0
    assert shots.changed_share(_png(), _png(size=(1408, 201))) is None


def test_compare_restores_only_what_the_top_bar_changed(project):
    folder = project / "docs/images/web"

    def git(*args):
        who = ("-c", "user.name=t", "-c", "user.email=t@example.org")
        subprocess.run(["git", *who, *args], cwd=project, check=True, capture_output=True)

    for name in ("bar", "body", "gone"):
        (folder / f"{name}.png").write_bytes(_png())
    git("init", "-q")
    git("add", "-A")
    git("commit", "-q", "-m", "x")
    (folder / "bar.png").write_bytes(_png([(5, 5)]))
    (folder / "body.png").write_bytes(_png([(5, 150)]))
    (folder / "gone.png").unlink()
    kept = shots.compare(project, restore=False)
    assert kept[-1].startswith("1 picture(s) differ only in the top bar")
    assert (folder / "bar.png").read_bytes() != _png()
    lines = shots.compare(project, restore=True)
    assert (folder / "bar.png").read_bytes() == _png()
    assert (folder / "body.png").read_bytes() != _png()
    assert any(line.endswith("body.png") for line in lines)
    assert "DELETED  docs/images/web/gone.png" in lines
