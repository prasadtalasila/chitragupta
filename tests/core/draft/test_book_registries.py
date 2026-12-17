from dataclasses import replace

import pytest

from chitragupta.core.draft.book import _registries
from chitragupta.core.draft.book._context import Stop
from chitragupta.core.draft.book._plan import Entry, Part
from chitragupta.core.draft.registry import RegistryProblems
from tests.core.draft import book_kit

BOOK_SPEC = book_kit.OUTLINE


def test_the_registries_are_built_with_a_page_for_each_generated_entry_the_outline_has(
    accepted_book,
):
    ctx = book_kit.context(accepted_book)
    outcome = _registries.build_pages(ctx)
    assert outcome.state == "ok"
    assert (ctx.folder).is_dir() and ctx.index_terms is True


def test_the_targets_follow_the_outline(accepted_book, monkeypatch):
    seen = {}
    monkeypatch.setattr(
        _registries,
        "build_registry_build",
        lambda path, **targets: (
            seen.update(targets)
            or {"index": None, "pages": [], "written": [], "accepted": [], "skipped": []}
        ),
    )
    ctx = book_kit.context(accepted_book)
    _registries.build_pages(ctx)
    assert sorted(seen) == ["glossary", "index", "notation"]
    assert seen["index"].endswith("index-terms.json") and seen["glossary"].endswith("glossary.tex")
    assert ctx.index_terms is False


def test_a_solutions_page_and_no_index_change_the_targets(accepted_book, monkeypatch):
    seen = {}
    monkeypatch.setattr(
        _registries,
        "build_registry_build",
        lambda path, **targets: (
            seen.update(targets)
            or {"index": None, "pages": [], "written": [], "accepted": [], "skipped": []}
        ),
    )
    ctx = book_kit.context(accepted_book)
    back = Part("back", "Back matter", (Entry("solutions", None, "Solutions", "back", "back"),))
    ctx.plan = replace(ctx.plan, parts=(back,))
    _registries.build_pages(ctx)
    assert sorted(seen) == ["glossary", "notation", "solutions"]


def test_the_pages_written_are_named_and_a_page_left_out_is_not(accepted_book, monkeypatch):
    monkeypatch.setattr(
        _registries,
        "build_registry_build",
        lambda path, **targets: {
            "index": {"target": "x/index-terms.json", "problems": []},
            "pages": [
                {"target": "x/glossary.tex", "what": "glossary", "written": True},
                {"target": "x/notation.tex", "what": "symbol", "written": False},
            ],
        },
    )
    outcome = _registries.build_pages(book_kit.context(accepted_book))
    assert outcome.summary == "glossary.tex, index-terms.json"


def test_nothing_written_says_so(accepted_book, monkeypatch):
    monkeypatch.setattr(
        _registries, "build_registry_build", lambda path, **targets: {"index": None, "pages": []}
    )
    assert _registries.build_pages(book_kit.context(accepted_book)).summary == (
        "no generated page has anything to show"
    )


def test_a_page_that_cannot_be_printed_stops_the_run_and_sends_the_author_to_the_chapter(
    accepted_book, monkeypatch
):
    def refuse(path, **targets):
        raise RegistryProblems(
            [("glossary", "ch-cost: a bullet it cannot print")], "no page written."
        )

    monkeypatch.setattr(_registries, "build_registry_build", refuse)
    with pytest.raises(Stop) as stopped:
        _registries.build_pages(book_kit.context(accepted_book))
    assert stopped.value.stage == "chapters"
    assert stopped.value.lines == ["[glossary] ch-cost: a bullet it cannot print"]


def test_an_index_toml_that_names_a_term_no_unit_defines_stops_the_run_with_no_stage(
    accepted_book, monkeypatch
):
    monkeypatch.setattr(
        _registries,
        "build_registry_build",
        lambda path, **targets: {
            "index": {"target": "x/index-terms.json", "problems": ["no such term: foo"]},
            "pages": [],
        },
    )
    with pytest.raises(Stop) as stopped:
        _registries.build_pages(book_kit.context(accepted_book))
    assert stopped.value.stage is None
    assert stopped.value.lines == ["[index] no such term: foo"]
