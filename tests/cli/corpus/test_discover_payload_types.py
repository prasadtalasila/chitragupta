from functools import partial
from pathlib import Path
from typing import NotRequired, TypedDict, get_args, get_type_hints

import pytest

from chitragupta.core.results import printed
from chitragupta.core.corpus.discover import NOT_YET_PRINTED, DiscoverPayload, build_discover
from chitragupta.core.corpus.discover import _overview, _resolve

from tests.cli._typed import keys_declared, keys_seen, mismatches, untyped_regions
from tests.cli.corpus.test_discover import VIEWS, a_view, one_hit
from tests.cli.corpus.test_discover_path_cli import prepare as prepare_paths
from tests.core.corpus.test_discover import TOPIC_SET, TOPICS_JSON, FakeModel, degrade, prepare
from tests.core.corpus.test_discover import write_artefacts
from tests.core.corpus.test_discover_brokerage import analysed_graph
from tests.core.corpus.test_discover_compare import prepare_three
from tests.core.corpus.test_discover_precision import FakeReranker

MEMBERS = {
    get_type_hints(member)["view"].__args__[0]: member for member in get_args(DiscoverPayload)
}


def with_brokerage(cfg, monkeypatch, tmp_path):
    prepare(cfg)
    write_artefacts(cfg, graph=analysed_graph(), topic_set=TOPIC_SET, topics=TOPICS_JSON)
    return build_discover(["digital twin"])


def with_neighbourhood(cfg, monkeypatch, tmp_path):
    prepare(cfg)
    monkeypatch.setattr(FakeModel, "VECTORS", {"twin learning systems": [0.4, -0.1]})
    monkeypatch.setattr(_resolve, "_load_model", lambda: FakeModel())
    monkeypatch.setattr(FakeReranker, "SCORES", {})
    monkeypatch.setattr(_resolve, "_load_reranker", lambda: FakeReranker())
    return build_discover(["twin learning systems"])


def with_a_note(cfg, monkeypatch, tmp_path):
    prepare(cfg)
    degrade(monkeypatch)
    return build_discover(["simulation twin"])


def with_an_out_error(cfg, monkeypatch, tmp_path):
    prepare(cfg)
    monkeypatch.setattr(_overview, "_load_model", lambda: None)
    return build_discover(["digital twin"], out=str(tmp_path / "no-such-dir" / "overview.md"))


def search_without_a_note(cfg, monkeypatch, tmp_path):
    prepare(cfg)
    monkeypatch.setattr(FakeModel, "VECTORS", {"far away phrase": [0.5, 0.5]})
    monkeypatch.setattr(_resolve, "_load_model", lambda: FakeModel())
    one_hit(monkeypatch)
    return build_discover(["far away phrase"])


def nothing_shared(cfg, monkeypatch, tmp_path):
    prepare_three(cfg)
    return build_discover(why=["digital twin", "formal methods"])


def no_path(cfg, monkeypatch, tmp_path):
    prepare_paths(cfg)
    return build_discover(path=["B", "Z"], family="semantic")


def hops_over_one_family(cfg, monkeypatch, tmp_path):
    prepare(cfg)
    return build_discover(["digital twin"], hops="1", family="overlap")


def an_app(cfg, monkeypatch, tmp_path):
    prepare(cfg)
    return build_discover(app=str(tmp_path / "app"))


VARIANTS = {
    "topic with brokerage": ("topic", with_brokerage),
    "topic with a neighbourhood": ("topic", with_neighbourhood),
    "topic with a note": ("topic", with_a_note),
    "topic with an out error": ("topic", with_an_out_error),
    "search without a note": ("search", search_without_a_note),
    "why with nothing shared": ("why", nothing_shared),
    "path with no path": ("path", no_path),
    "hops over one family": ("hops", hops_over_one_family),
    "written app": ("written", an_app),
}


def moved(cfg, monkeypatch, root: Path) -> None:
    home = cfg.CONTENT_DIR
    for name in dir(cfg):
        value = getattr(cfg, name)
        if isinstance(value, Path) and value.is_relative_to(home):
            monkeypatch.setattr(cfg, name, root / value.relative_to(home))


def documents_of(view, cfg, monkeypatch, tmp_path) -> list:
    builders = [partial(a_view, view)]
    builders += [build for shown, build in VARIANTS.values() if shown == view]
    built = []
    for index, build in enumerate(builders):
        moved(cfg, monkeypatch, tmp_path / f"run-{index}" / "content")
        built.append(build(cfg, monkeypatch, tmp_path / f"run-{index}"))
    return built + [printed(payload, NOT_YET_PRINTED) for payload in built]


class TestTheTypes:
    def test_no_region_of_any_view_is_untyped(self):
        assert untyped_regions(DiscoverPayload) == []

    def test_the_union_holds_one_member_per_view(self):
        assert sorted(MEMBERS) == sorted(VIEWS)


class TestEveryDocumentConforms:
    @pytest.mark.parametrize("view", VIEWS)
    def test_each_views_document_matches_its_member(
        self, view, isolated_config, monkeypatch, tmp_path
    ):
        payload = a_view(view, isolated_config, monkeypatch, tmp_path)
        assert mismatches(payload, MEMBERS[view]) == []
        assert mismatches(printed(payload, NOT_YET_PRINTED), DiscoverPayload) == []

    @pytest.mark.parametrize("variant", VARIANTS)
    def test_each_optional_shape_matches_its_member(
        self, variant, isolated_config, monkeypatch, tmp_path
    ):
        view, build = VARIANTS[variant]
        payload = build(isolated_config, monkeypatch, tmp_path)
        assert payload["view"] == view
        assert mismatches(payload, MEMBERS[view]) == []

    @pytest.mark.parametrize("view", VIEWS)
    def test_every_declared_key_appears_in_some_document(
        self, view, isolated_config, monkeypatch, tmp_path
    ):
        seen = set()
        for document in documents_of(view, isolated_config, monkeypatch, tmp_path):
            seen |= keys_seen(document, MEMBERS[view])
        assert keys_declared(MEMBERS[view]) - seen == set()


class Row(TypedDict):
    name: str
    size: NotRequired[int]


class TestTheChecker:
    @pytest.mark.parametrize(
        "hint, found",
        [
            (dict, ["$: <class 'dict'>"]),
            (list[dict], ["$[]: <class 'dict'>"]),
            (dict[str, list], ["${}: <class 'list'>"]),
            (dict[int, str], ["$: dict[int, str]"]),
            (int | object, ["$: <class 'object'>"]),
            (Row, []),
        ],
    )
    def test_an_untyped_region_is_named_by_its_path(self, hint, found):
        assert untyped_regions(hint) == found

    @pytest.mark.parametrize(
        "value, hint, found",
        [
            ({"name": "a"}, Row, []),
            ({"name": "a", "size": 1.5}, Row, ["$.size: 1.5 is not int"]),
            ({"size": 1}, Row, ["$.name: missing"]),
            ({"name": "a", "extra": 1}, Row, ["$.extra: undeclared"]),
            (["a"], Row, ["$: list, not an object"]),
            (True, int, ["$: True is not int"]),
            (1, float, []),
            ("b", list[str], ["$: str, not a list"]),
            ([1], list[str], ["$[0]: 1 is not str"]),
            ({1: "a"}, dict[str, str], ["$: key 1 is not a str"]),
            ({"k": 1}, dict[str, str], ["${k}: 1 is not str"]),
            ("x", int | None, ["$: 'x' matches no member of int | None"]),
            (1, object, ["$: <class 'object'> is untyped"]),
        ],
    )
    def test_a_mismatch_is_named_by_its_path(self, value, hint, found):
        assert mismatches(value, hint) == found

    def test_a_key_is_seen_only_where_it_is_declared(self):
        assert keys_seen([{"name": "a", "stray": 1}], list[Row]) == {"$[].name"}
        assert keys_seen({"k": {"name": "a"}}, dict[str, Row] | None) == {"${}.name"}
        assert keys_seen("x", Row | int) == set()
        assert keys_declared(dict[str, Row]) == {"${}.name", "${}.size"}
