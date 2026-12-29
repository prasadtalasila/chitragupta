import re
from functools import cache

import pytest

ALWAYS = ("tests/feature-parity/", "tests/test_wheel_contents.py")
# Ubuntu runs the same tests. A file that names Windows stays: it may check what only Windows does.
UNLESS_IT_NAMES_WINDOWS = (
    "tests/webapp/",
    "tests/core/policy/",
    "tests/core/review/",
    "tests/core/tikz/",
)
_NAMES_WINDOWS = re.compile(r"windows|win32|os\.name|sys\.platform", re.IGNORECASE)


def is_windows_redundant(path: str, source: str) -> bool:
    if path.startswith(ALWAYS):
        return True
    return path.startswith(UNLESS_IT_NAMES_WINDOWS) and not _NAMES_WINDOWS.search(source)


@cache
def _source(path) -> str:
    return path.read_text(encoding="utf-8")


def pytest_collection_modifyitems(config, items):
    for item in items:
        try:
            relative = item.path.relative_to(config.rootpath).as_posix()
        except ValueError:
            continue
        if is_windows_redundant(relative, _source(item.path)):
            item.add_marker(pytest.mark.windows_redundant)
