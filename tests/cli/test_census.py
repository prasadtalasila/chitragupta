import re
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
)
from tests.conftest import REPO_ROOT

SERVES = frozenset({"webapp"})
CODE_STANDARDS = REPO_ROOT / "docs" / "CODE-STANDARDS.md"
_LEAVES_SENTENCE = re.compile(
    r"`tests/cli/test_census\.py` walks the parsers to every command and mode \((\d+) leaves\)"
)


@pytest.fixture(scope="module")
def found():
    return leaves()


def test_the_census_walks_the_parsers_down_to_every_mode(found):
    assert len(found) == len(set(found)) == 112
    assert {"draft gate", "draft dossier set-language", "review verbatim locate"} <= set(found)
    assert {"draft dossier", "review verbatim", "draft"} & set(found) == set()


def _stated_leaves(text):
    match = _LEAVES_SENTENCE.search(" ".join(text.split()))
    assert match, (
        "docs/CODE-STANDARDS.md no longer has the sentence '`tests/cli/test_census.py` walks the "
        "parsers to every command and mode (N leaves)'. Restore it or teach this test its shape."
    )
    return int(match.group(1))


def test_code_standards_states_the_census_size(found):
    stated = _stated_leaves(CODE_STANDARDS.read_text(encoding="utf-8"))
    assert stated == len(found), (
        f"docs/CODE-STANDARDS.md says the census walks {stated} leaves; it walks {len(found)}. "
        "Correct the number in the sentence '`tests/cli/test_census.py` walks the parsers ...'."
    )


def test_a_reworded_census_sentence_fails_loudly():
    with pytest.raises(AssertionError, match="docs/CODE-STANDARDS.md"):
        _stated_leaves("The census walks many leaves.")


def test_every_leaf_but_the_server_is_split(found):
    assert {path for path in found if not is_split(path)} == SERVES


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
    monkeypatch.delattr(check, "BUILD")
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
