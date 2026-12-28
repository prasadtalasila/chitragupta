import re

import pytest

from tests.heavy import is_heavy

SCANS = re.compile(r"tests/test_\w+_scan\.py")
PARITY = "tests/feature-parity/"
# With no TeX or enrich extra, which the lint job lacks, these compare two refusals.
NEED_THE_FULL_INSTALL = (
    "test_a_server_started_in_another_directory_resolves_every_path_against_the_root",
    "test_no_command_the_views_answer_for_changes_a_file_but_the_named_caches",
    "test_the_verbatim_views_change_nothing_but_the_named_caches_against_an_embedding_index",
)
SUPPORT = ": review support "


def runs_in_the_lint_job(path: str, name: str) -> bool:
    if SCANS.fullmatch(path):
        return True
    needs_more = name in NEED_THE_FULL_INSTALL or SUPPORT in name
    module = path.rpartition("/")[2].removesuffix(".py")
    return path.startswith(PARITY) and not needs_more and not is_heavy(module, name)


def pytest_collection_modifyitems(config, items):
    for item in items:
        try:
            relative = item.path.relative_to(config.rootpath).as_posix()
        except ValueError:
            continue
        if runs_in_the_lint_job(relative, item.name) and not item.get_closest_marker("slow"):
            item.add_marker(pytest.mark.lint_job)
