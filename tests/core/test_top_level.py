from tests.conftest import REPO_ROOT
from tests.test_import_direction_scan import SHIMS

PACKAGE = REPO_ROOT / "chitragupta"

SHIM_FILES = {
    "review.py",
    "enrich.py",
    "figure.py",
    "doctor.py",
    "init.py",
    "install.py",
    "profile.py",
    "config.py",
    "corpus.py",
    "sync.py",
    "draft.py",
    "terminal_hook.py",
}
PARTS = {"cli", "core", "webapp"}
TOP_LEVEL = {"__init__.py", "__main__.py", *SHIM_FILES, *PARTS}


def _entries():
    return {entry.name: entry for entry in PACKAGE.iterdir() if entry.name != "__pycache__"}


def test_the_top_level_holds_only_the_listed_entries():
    assert set(_entries()) == TOP_LEVEL


def test_the_parts_are_directories_and_the_rest_are_modules():
    entries = _entries()
    assert {name for name, entry in entries.items() if entry.is_dir()} == PARTS
    assert all(entries[name].is_file() for name in TOP_LEVEL - PARTS)


def test_the_shims_are_the_ratchets_shims():
    assert {f"chitragupta/{name}" for name in {"__main__.py", *SHIM_FILES}} == SHIMS
