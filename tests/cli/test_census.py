from typing import TypedDict

import pytest

from chitragupta.cli.figure import check
from chitragupta.cli.draft import dossier
from tests.cli._census import (
    builder_name,
    builders,
    is_split,
    leaves,
    names_follow_the_rule,
    render_takes_its_payload,
    stale,
    unaccounted,
)

NOT_YET_SPLIT = frozenset(
    {
        "corpus sync",
        "corpus ledger",
        "corpus topics",
        "corpus discover",
        "draft gate",
        "draft dossier init",
        "draft dossier status",
        "draft dossier mark-revision",
        "draft dossier apply-renames",
        "draft dossier snapshot",
        "draft dossier versions",
        "draft dossier stamp",
        "draft dossier sections",
        "draft dossier prune",
        "draft dossier outline",
        "draft dossier brief",
        "draft dossier set-language",
        "draft dossier acronyms-suggest",
        "draft dossier check-evidence",
        "draft dossier list",
        "draft dossier export",
        "draft dossier restore",
        "draft retrieve search",
        "draft retrieve evidence",
        "draft references",
        "draft evidence",
        "draft render",
        "draft style",
        "draft spec init",
        "draft spec show",
        "draft spec sign",
        "draft spec status",
        "draft spec align",
        "draft spec seed",
        "draft unit contract",
        "draft unit accept",
        "draft unit status",
        "draft registry build",
        "draft registry index",
        "draft registry check",
        "draft registry excerpt",
        "draft tldr write",
        "draft tldr show",
        "draft figures",
        "draft diff",
        "review provenance",
        "review verbatim overlap",
        "review verbatim scan",
        "review verbatim recheck",
        "review verbatim locate",
        "review coverage",
        "review synthesis",
        "review figure",
        "review uncited",
        "review quotation",
        "review agenda",
        "review support",
        "review union",
        "review digest",
        "enrich",
        "init",
        "doctor",
        "install",
        "figure sync",
        "figure new",
        "figure look",
        "figure check",
    }
)

SERVES = frozenset({"webapp"})


@pytest.fixture(scope="module")
def found():
    return leaves()


def test_the_census_walks_the_parsers_down_to_every_mode(found):
    assert len(found) == len(set(found)) == 68
    assert {"draft gate", "draft dossier set-language", "review verbatim locate"} <= set(found)
    assert {"draft dossier", "review verbatim", "draft"} & set(found) == set()


def test_every_leaf_is_split_or_listed_as_not_yet_split(found):
    split = [path for path in found if is_split(path)]
    assert unaccounted(found, split, NOT_YET_SPLIT | SERVES) == []


def test_the_not_yet_split_set_holds_only_leaves_still_waiting(found):
    split = [path for path in found if is_split(path)]
    assert stale(found, split, NOT_YET_SPLIT) == []
    assert stale(found, split, SERVES) == []


def test_a_leaf_neither_split_nor_listed_is_reported():
    assert unaccounted(["a b", "c", "d"], ["c"], {"d"}) == ["a b"]
    assert unaccounted(["a b"], [], set()) == ["a b"]


def test_a_listed_leaf_that_is_split_or_gone_is_reported():
    assert stale(["a b", "c"], ["c"], {"a b", "c", "gone"}) == ["c", "gone"]


@pytest.mark.parametrize(
    "path, name",
    [
        ("corpus sync", "build_sync"),
        ("corpus ledger", "build_ledger"),
        ("draft dossier status", "build_dossier_status"),
        ("draft dossier set-language", "build_dossier_set_language"),
        ("draft retrieve search", "build_retrieve_search"),
        ("review verbatim scan", "build_verbatim_scan"),
        ("review agenda", "build_agenda"),
        ("figure check", "build_figure_check"),
        ("doctor", "build_doctor"),
    ],
)
def test_a_builder_is_named_for_its_help_path(path, name):
    assert builder_name(path) == name


def test_every_split_leaf_names_its_builders_by_the_rule(found):
    for path in found:
        if is_split(path):
            assert names_follow_the_rule(path, [build for _, build in builders(path)]), path


def test_a_builder_may_add_the_meaning_of_a_flag_but_nothing_else():
    def build_agenda():
        pass

    def build_agenda_recheck():
        pass

    def build_agendas():
        pass

    assert names_follow_the_rule("review agenda", [build_agenda, build_agenda_recheck])
    assert not names_follow_the_rule("review agenda", [build_agendas])


class FigureCheckPayload(TypedDict):
    path: str


class OtherPayload(TypedDict):
    path: str


def build_figure_check() -> FigureCheckPayload:
    return {"path": "x"}


def _render(payload: FigureCheckPayload) -> str:
    return payload["path"]


def _render_other(payload: OtherPayload) -> str:
    return payload["path"]


def _render_two(payload: FigureCheckPayload, extra: str) -> str:
    return payload["path"] + extra


def test_render_text_takes_one_parameter_typed_as_its_builders_payload():
    assert render_takes_its_payload(_render, build_figure_check)
    assert not render_takes_its_payload(_render_other, build_figure_check)
    assert not render_takes_its_payload(_render_two, build_figure_check)


def test_every_split_leafs_render_text_takes_its_builders_payload(found):
    for path in found:
        if is_split(path):
            assert all(render_takes_its_payload(r, b) for r, b in builders(path)), path


def test_a_verb_module_declaring_build_is_split(monkeypatch):
    assert not is_split("figure check")
    monkeypatch.setattr(check, "BUILD", build_figure_check, raising=False)
    monkeypatch.setattr(check, "render_text", _render, raising=False)
    assert is_split("figure check")
    assert builders("figure check") == [(_render, build_figure_check)]


def test_a_mode_is_split_when_its_verb_module_lists_it_in_builds(monkeypatch):
    monkeypatch.setattr(dossier, "BUILDS", {"status": build_figure_check}, raising=False)
    monkeypatch.setattr(dossier, "RENDERS", {"status": _render}, raising=False)
    assert is_split("draft dossier status")
    assert not is_split("draft dossier versions")
    assert builders("draft dossier status") == [(_render, build_figure_check)]
