from tests.conftest import REPO_ROOT
from tests.test_import_direction_scan import LEGACY_CLI, SHIMS

PACKAGE = REPO_ROOT / "chitragupta"

SHIM_FILES = {
    "review.py",
    "enrich.py",
    "figure.py",
    "doctor.py",
    "init.py",
    "install.py",
    "corpus.py",
    "sync.py",
}
DISPATCHERS = {"draft.py"}
CLI_HELPERS = {"command_help.py", "help_format.py"}
PARTS = {"cli", "core", "webapp"}
TOP_LEVEL = {"__init__.py", "__main__.py", *SHIM_FILES, *DISPATCHERS, *CLI_HELPERS, *PARTS}


def _entries():
    return {entry.name: entry for entry in PACKAGE.iterdir() if entry.name != "__pycache__"}


def test_the_top_level_holds_only_the_listed_entries():
    assert set(_entries()) == TOP_LEVEL


def test_the_parts_are_directories_and_the_rest_are_modules():
    entries = _entries()
    assert {name for name, entry in entries.items() if entry.is_dir()} == PARTS
    assert all(entries[name].is_file() for name in TOP_LEVEL - PARTS)


def test_the_shims_are_the_ratchets_shims():
    assert {f"chitragupta/{name}" for name in SHIM_FILES} == SHIMS


def test_main_the_dispatchers_and_the_help_modules_are_still_legacy_cli():
    names = {"__main__.py", *DISPATCHERS, *CLI_HELPERS}
    assert {f"chitragupta/{name}" for name in names} <= LEGACY_CLI
