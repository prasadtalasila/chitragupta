import pytest


def is_windows_redundant(path: str) -> bool:
    return path.startswith("tests/feature-parity/") or path == "tests/test_wheel_contents.py"


def pytest_collection_modifyitems(config, items):
    for item in items:
        try:
            relative = item.path.relative_to(config.rootpath).as_posix()
        except ValueError:
            continue
        if is_windows_redundant(relative):
            item.add_marker(pytest.mark.windows_redundant)
