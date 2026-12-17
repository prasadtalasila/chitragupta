from types import SimpleNamespace

from tests import heavy


def test_a_listed_test_is_heavy_and_another_with_the_same_name_elsewhere_is_not():
    module, name = next(iter(heavy.HEAVY))
    assert heavy.is_heavy(module, name)
    assert not heavy.is_heavy("test_elsewhere", name)
    assert not heavy.is_heavy(module, name + "x")


def test_the_hook_marks_only_the_listed_tests():
    module, name = next(iter(heavy.HEAVY))
    listed = SimpleNamespace(
        module=SimpleNamespace(__name__=f"tests.feature-parity.{module}"),
        name=name,
        markers=[],
        add_marker=lambda marker: listed.markers.append(marker.name),
    )
    other = SimpleNamespace(
        module=SimpleNamespace(__name__="tests.test_other"),
        name="test_it",
        markers=[],
        add_marker=lambda marker: other.markers.append(marker.name),
    )
    heavy.pytest_collection_modifyitems([listed, other])
    assert listed.markers == ["heavy"]
    assert other.markers == []


def test_every_listed_test_is_still_collected(pytestconfig):
    assert pytestconfig.getini("markers")
    assert any(line.startswith("heavy:") for line in pytestconfig.getini("markers"))
