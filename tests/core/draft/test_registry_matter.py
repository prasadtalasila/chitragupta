import pytest

from chitragupta.core.draft import registry
from tests.conftest import MODEL_GLOSSARY
from tests.conftest import accept_unit as accept

BOOK_SPEC = """# Composable Twins

- solutions: none

## Front matter {#front}

### Preface {#preface}

## Part I {#part-i}

### What a twin costs {#ch-cost}

## Appendices {#appendices}

### Installing the toolchain {#app-install}

## Back matter {#back}

### About the author {#about}

### Glossary {#glossary}
"""


@pytest.fixture
def book(signed_book):
    return signed_book


def test_a_hand_written_front_or_back_unit_needs_no_glossary(book):
    accept(book, "preface", "Why I wrote this.\n")
    accept(book, "about", "Who I am.\n")
    accept(book, "ch-cost", "The bill.\n")
    found = registry.findings(registry.build(book))
    assert ("glossary", "ch-cost has no ## Glossary in scope.md") in found
    assert not [message for _, message in found if message.startswith(("preface", "about"))]


def test_an_appendix_is_numbered_so_it_still_needs_one(book):
    accept(book, "app-install", "Install it.\n")
    found = registry.findings(registry.build(book))
    assert ("glossary", "app-install has no ## Glossary in scope.md") in found


def test_a_term_defined_in_unnumbered_matter_is_a_finding(book):
    accept(book, "preface", "Why I wrote this.\n", glossary=MODEL_GLOSSARY)
    found = registry.findings(registry.build(book))
    assert (
        "glossary",
        "preface is front or back matter, which LaTeX does not number, so a "
        "glossary definition's \\Cref to it prints no chapter: define "
        "`digital twin` in a numbered chapter or appendix",
    ) in found


@pytest.mark.parametrize("part", ["front", "appendices", "back"])
def test_a_link_to_a_reserved_part_is_a_finding(book, part):
    accept(book, "ch-cost", f"See [there](#{part}).\n")
    built = registry.build(book)
    assert (
        "xref",
        f"ch-cost points at `{part}`, a reserved part, which prints no page to link to: "
        "link to one of its chapters",
    ) in registry.findings(built)
    assert part not in built["anchors"]


def test_a_link_to_an_ordinary_part_or_a_front_matter_chapter_resolves(book):
    accept(book, "ch-cost", "See [there](#part-i) and [there](#preface).\n")
    assert not [text for kind, text in registry.findings(registry.build(book)) if kind == "xref"]


def test_a_link_to_a_generated_page_says_the_page_carries_no_label(book):
    accept(book, "ch-cost", "See [the glossary](#glossary).\n")
    assert (
        "xref",
        "ch-cost points at `glossary`, a page the assembler generates, which carries no label "
        "to link to: name the page in the text instead",
    ) in registry.findings(registry.build(book))
