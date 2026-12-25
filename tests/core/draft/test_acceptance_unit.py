import pytest

from chitragupta.core.draft import spec, unit
from chitragupta.core.draft.spec._commands import build_spec_sign
from chitragupta.core.draft.unit._commands import build_unit_accept
from tests.conftest import FRESH_OUTLINE as FRESH
from tests.conftest import make_spec_book

RETROFIT = """# Digital Twins

- solutions: none

## Part I {#part-1}

### Chapter 1 -- Why anyone pays {#ch-01}

#### Chapter 1 -- Why anyone pays {#01-why-anyone-pays}

One chapter, one unit, drafted before this outline existed.
"""


@pytest.fixture
def fresh(fresh_book):
    return fresh_book


@pytest.fixture
def retrofit(isolated_config):
    return make_spec_book(isolated_config, RETROFIT)


def test_a_section_described_chapter_is_the_acceptance_unit(fresh):
    ids = [entry["id"] for entry in unit.acceptance_units(fresh)]
    assert ids == ["ch-what"]


def test_a_retrofitted_chapter_leaves_its_section_as_the_unit(retrofit):
    ids = [entry["id"] for entry in unit.acceptance_units(retrofit)]
    assert ids == ["01-why-anyone-pays"]


def test_the_structural_units_are_unchanged_by_any_of_this(fresh):
    assert [entry["id"] for entry in unit.sections(fresh)] == ["sec-model", "sec-data"]


def test_a_contract_can_be_built_for_a_chapter(fresh):
    built = unit.contract(fresh, "ch-what", [])
    assert built["title"] == "What a twin is"
    assert built["draft"].endswith("twins/ch-what.md")
    assert built["ancestors"] == ["part-1"]


def test_a_structural_section_is_refused_by_name(fresh):
    with pytest.raises(unit.UnitError, match="not a unit"):
        unit.contract(fresh, "sec-model", [])


def test_a_part_is_still_refused(fresh):
    with pytest.raises(unit.UnitError, match="not a unit"):
        unit.contract(fresh, "part-1", [])


def test_a_chapter_reads_its_own_sign_off_not_its_parts(fresh):
    build_spec_sign(str(fresh))
    assert unit.contract(fresh, "ch-what", [])["signed_off"] is True


def test_a_retrofitted_section_still_reads_its_chapters_sign_off(retrofit):
    build_spec_sign(str(retrofit))
    assert unit.contract(retrofit, "01-why-anyone-pays", [])["signed_off"] is True


def test_editing_one_chapter_does_not_unsign_another(isolated_config):
    book = make_spec_book(
        isolated_config,
        FRESH.replace(
            "#### The data half {#sec-data}\n\nEstablish the link.\n",
            "#### The data half {#sec-data}\n\nEstablish the link.\n\n"
            "### What a twin costs {#ch-cost}\n\n#### The bill {#sec-bill}\n\nWho pays.\n",
        ),
    )
    build_spec_sign(str(book))
    spec.spec_path(book).write_text(
        spec.spec_path(book).read_text(encoding="utf-8").replace("Who pays.", "Who pays, exactly."),
        encoding="utf-8",
    )
    assert unit.contract(book, "ch-cost", [])["signed_off"] is False
    assert unit.contract(book, "ch-what", [])["signed_off"] is True


WHAT = "# What a twin is\n\n## The model half\n\nP.\n\n## The data half\n\nP.\n"


def _accepted(book):
    build_spec_sign(str(book))
    (book / "ch-what.md").write_text(WHAT, encoding="utf-8")
    build_unit_accept(str(book), "ch-what", sources=[])
    assert unit.state(book, "ch-what") == "accepted"


def _edit(book, old, new):
    path = spec.spec_path(book)
    text = path.read_text(encoding="utf-8")
    assert old in text
    path.write_text(text.replace(old, new), encoding="utf-8")


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("#### The data half {#sec-data}", "#### The link half {#sec-data}"),
        ("#### The data half {#sec-data}\n\nEstablish the link.\n", "#### Else {#sec-else}\n"),
        ("Establish the link.\n", "Establish the link.\n\n#### The bill {#sec-bill}\n"),
        (
            "#### The model half {#sec-model}\n\nEstablish the model.\n\n"
            "#### The data half {#sec-data}\n",
            "#### The data half {#sec-data}\n\n#### The model half {#sec-model}\n",
        ),
    ],
    ids=["renamed", "replaced", "added", "reordered"],
)
@pytest.mark.parametrize("resigned", [False, True])
def test_a_section_change_accept_would_refuse_makes_the_accepted_chapter_stale(
    fresh, example_ledger, old, new, resigned
):
    _accepted(fresh)
    _edit(fresh, old, new)
    if resigned:
        build_spec_sign(str(fresh))
    assert unit.state(fresh, "ch-what") == "stale: inputs changed"
    with pytest.raises(unit.UnitError):
        build_unit_accept(str(fresh), "ch-what", sources=[])


def test_a_section_change_accept_would_allow_leaves_the_chapter_accepted(fresh, example_ledger):
    _accepted(fresh)
    _edit(fresh, "Establish the link.", "Establish the link, briefly.")
    assert unit.state(fresh, "ch-what") == "accepted"
    build_spec_sign(str(fresh))
    build_unit_accept(str(fresh), "ch-what", sources=[])


def test_prose_that_moved_away_from_the_outline_is_stale_for_the_prose(fresh, example_ledger):
    _accepted(fresh)
    (fresh / "ch-what.md").write_text("# What a twin is\n\n## Else\n", encoding="utf-8")
    assert unit.state(fresh, "ch-what") == "stale: draft changed since accepted"


def test_a_retrofitted_section_is_never_stale_for_its_own_headings(retrofit, example_ledger):
    build_spec_sign(str(retrofit))
    (retrofit / "01-why-anyone-pays.md").write_text("# T\n\n## Any heading\n", encoding="utf-8")
    build_unit_accept(str(retrofit), "01-why-anyone-pays", sources=[])
    assert unit.state(retrofit, "01-why-anyone-pays") == "accepted"


TWO_PARTS = FRESH + (
    "\n## Part II: Practice {#part-2}\n\nWhat it costs to run one.\n\n"
    "### What a twin costs {#ch-cost}\n\n#### The bill {#sec-bill}\n\nWho pays.\n"
)


@pytest.fixture
def two_parts(isolated_config):
    book = make_spec_book(isolated_config, TWO_PARTS)
    build_spec_sign(str(book))
    return book


@pytest.mark.parametrize(
    ("old", "new", "part"),
    [
        ("What it costs to run one.", "What it costs to run one, and who decides.", "part-2"),
        ("## Part II: Practice {#part-2}", "## Part II: Running one {#part-2}", "part-2"),
        ("## Part II: Practice {#part-2}", "## Part II: Practice {#part-ii}", "part-ii"),
    ],
    ids=["brief", "heading", "id"],
)
def test_a_change_to_a_chapters_part_unsigns_that_chapter_only(two_parts, old, new, part):
    _edit(two_parts, old, new)
    assert unit.contract(two_parts, "ch-cost", [])["signed_off"] is False
    assert unit.contract(two_parts, "ch-what", [])["signed_off"] is True
    assert unit.changed_part(two_parts, "ch-cost") == part
    assert unit.changed_part(two_parts, "ch-what") is None


def test_a_chapter_moved_to_another_part_is_unsigned(two_parts):
    text = spec.spec_path(two_parts).read_text(encoding="utf-8")
    what = text[text.index("### What a twin is") : text.index("## Part II")]
    moved = text.replace(what, "").replace("### What a twin costs", what + "### What a twin costs")
    spec.spec_path(two_parts).write_text(moved, encoding="utf-8")
    assert spec.signed_off_chapters(two_parts, moved) == {"ch-what", "ch-cost"}
    assert unit.contract(two_parts, "ch-what", [])["signed_off"] is False
    assert unit.contract(two_parts, "ch-cost", [])["signed_off"] is True
    assert unit.changed_part(two_parts, "ch-what") == "part-2"


def test_a_re_sign_clears_a_changed_part(two_parts):
    _edit(two_parts, "What it costs to run one.", "What it costs.")
    build_spec_sign(str(two_parts))
    assert unit.contract(two_parts, "ch-cost", [])["signed_off"] is True


def test_the_book_policy_and_author_lines_unsign_no_chapter(two_parts):
    _edit(two_parts, "- solutions: none\n", "- solutions: chapter-end\n- author: A. Author\n")
    assert unit.contract(two_parts, "ch-cost", [])["signed_off"] is True
    assert unit.contract(two_parts, "ch-what", [])["signed_off"] is True


def test_with_no_signed_copy_a_changed_part_reads_as_today(two_parts):
    signed = spec.spec_dir(two_parts) / "spec.signed.md"
    signed.unlink()
    _edit(two_parts, "What it costs to run one.", "What it costs.")
    assert unit.contract(two_parts, "ch-cost", [])["signed_off"] is True
    assert unit.changed_part(two_parts, "ch-cost") is None


def test_a_signed_copy_that_is_not_what_was_signed_is_not_trusted(two_parts):
    signed = spec.spec_dir(two_parts) / "spec.signed.md"
    signed.write_text(TWO_PARTS.replace("What it costs to run one.", "Other."), encoding="utf-8")
    assert unit.contract(two_parts, "ch-cost", [])["signed_off"] is True


def test_an_accepted_chapter_stays_accepted_when_its_part_changes(two_parts, example_ledger):
    (two_parts / "ch-cost.md").write_text("# What a twin costs\n\n## The bill\n\nP.\n", "utf-8")
    build_unit_accept(str(two_parts), "ch-cost", sources=[])
    _edit(two_parts, "What it costs to run one.", "What it costs.")
    assert unit.state(two_parts, "ch-cost") == "accepted"
    with pytest.raises(unit.UnitError) as refused:
        build_unit_accept(str(two_parts), "ch-cost", sources=[])
    assert str(refused.value) == (
        f"{two_parts}'s outline is not signed off for ch-cost: its part `part-2` changed "
        "after the outline was signed. A re-sign clears it: "
        f"`python -m chitragupta.draft spec sign {two_parts}`."
    )
