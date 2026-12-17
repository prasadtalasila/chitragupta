import os
from types import SimpleNamespace

import pytest

from tests import shard

ITEMS = [SimpleNamespace(nodeid=f"tests/test_{name}.py::test_it") for name in "dacbe"]


def _names(items):
    return [item.nodeid.removeprefix("tests/test_")[0] for item in items]


def test_the_shards_are_disjoint_and_together_every_test():
    parts = [shard.split(ITEMS, f"{index}/3")[0] for index in (1, 2, 3)]
    assert [_names(part) for part in parts] == [["d", "a"], ["b", "e"], ["c"]]


def test_a_shard_takes_every_nth_test_in_name_order_and_keeps_collection_order():
    kept, dropped = shard.split(ITEMS, "2/2")
    assert _names(kept) == ["d", "b"]
    assert _names(dropped) == ["a", "c", "e"]


@pytest.mark.parametrize("spec", ["", "1", "0/3", "4/3", "a/3", "1/b", "1/0", "-1/3"])
def test_a_malformed_spec_is_refused(spec):
    with pytest.raises(ValueError, match=shard.VARIABLE):
        shard.parse(spec)


def test_the_hook_keeps_one_shard_and_reports_the_rest(monkeypatch):
    reported = []
    hook = SimpleNamespace(pytest_deselected=lambda items: reported.extend(items))
    items = list(ITEMS)
    monkeypatch.setenv(shard.VARIABLE, "1/2")
    shard.pytest_collection_modifyitems(SimpleNamespace(hook=hook), items)
    assert _names(items) == ["a", "c", "e"]
    assert _names(reported) == ["d", "b"]


def test_the_hook_consumes_the_variable_so_a_nested_pytest_runs_everything(monkeypatch):
    monkeypatch.setenv(shard.VARIABLE, "1/2")
    shard.pytest_collection_modifyitems(
        SimpleNamespace(hook=SimpleNamespace(pytest_deselected=lambda items: None)), []
    )
    assert shard.VARIABLE not in os.environ


def test_the_hook_does_nothing_without_the_variable(monkeypatch):
    items = list(ITEMS)
    monkeypatch.delenv(shard.VARIABLE, raising=False)
    shard.pytest_collection_modifyitems(SimpleNamespace(hook=SimpleNamespace()), items)
    assert items == ITEMS
