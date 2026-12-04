import re
from pathlib import Path

import scripts.release as release
from tests.conftest import REPO_ROOT

NOTICES = REPO_ROOT / "THIRD-PARTY-NOTICES.md"

VENDORED = ("assets/webapp/vendor/", "assets/csl/", "assets/vale/styles/")

FIRST_PARTY = ("assets/vale/styles/profile/",)

MARKER = re.compile(rb"Copyright \(c\)|Adapted from")


def _text():
    return NOTICES.read_text(encoding="utf-8")


def _named():
    blocks = re.findall(r"^- \*\*Where:\*\*(.*?)(?=^- |^$)", _text(), re.M | re.S)
    return {p for block in blocks for p in re.findall(r"`([^`]*/[^`]*)`", block)}


def _covered(path, named):
    return any(path == n or (n.endswith("/") and path.startswith(n)) for n in named)


def _licence_files():
    return sorted(p.relative_to(REPO_ROOT).as_posix() for p in (REPO_ROOT / "licenses").glob("*"))


def _ours(path):
    return path in {"LICENSE", NOTICES.name} or path.startswith("licenses/")


def test_every_path_the_notices_name_exists():
    named = _named()
    assert named
    assert sorted(p for p in named if not (REPO_ROOT / p).exists()) == []


def test_every_vendored_file_is_named():
    named = _named()
    loose = [
        p
        for p in release.tracked_files()
        if p.startswith(VENDORED)
        and not p.startswith(FIRST_PARTY)
        and Path(p).name != "README.md"
        and not _covered(p, named)
    ]
    assert loose == []


def test_every_shipped_file_carrying_another_projects_notice_is_named():
    named = _named()
    loose = [
        p
        for p in release.tracked_files()
        if not _ours(p)
        and Path(p).name != "README.md"
        and MARKER.search((REPO_ROOT / p).read_bytes())
        and not _covered(p, named)
    ]
    assert loose == []


def test_every_licence_text_is_linked_from_the_notices():
    files = _licence_files()
    assert files
    assert [f for f in files if f"]({f})" not in _text()] == []


def test_every_linked_licence_text_exists():
    linked = re.findall(r"\]\((licenses/[^)]+)\)", _text())
    assert linked
    assert [f for f in linked if not (REPO_ROOT / f).is_file()] == []


def test_the_release_archive_carries_the_licence_and_the_notices():
    tracked = set(release.tracked_files())
    assert {"LICENSE", NOTICES.name, *_licence_files()} - tracked == set()
