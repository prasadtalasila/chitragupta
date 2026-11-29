import importlib
import sys

import pytest

import chitragupta


@pytest.mark.parametrize("name", ["hook_launchers", "launcher_configs"])
def test_a_moved_name_is_the_core_module_itself(name):
    assert getattr(chitragupta, name) is importlib.import_module(f"chitragupta.core.{name}")
    assert f"chitragupta.{name}" not in sys.modules


def test_any_other_missing_name_is_still_an_attribute_error():
    with pytest.raises(AttributeError, match="has no attribute 'nothing'"):
        _ = chitragupta.nothing
