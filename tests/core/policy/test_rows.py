from collections import Counter

import pytest

from chitragupta.core.policy import display, rows
from tests.policy_rows import numbers

ALWAYS_DENIED = numbers(
    "corpus sync",
    "corpus sync --reparse",
    "corpus sync --remove-stale",
    "enrich",
    "init",
    "init --dry-run",
    "install",
    "webapp",
    "draft dossier skeleton",
    "draft unit accept-many",
    "draft dossier declare-author",
    "config set",
    "config wizard",
)
EVERY_TIME = numbers(
    "draft style add-word",
    "draft style remove-word",
    "draft dossier set-language",
    "draft dossier set-card",
    "draft dossier acronyms-suggest --apply",
    "draft dossier export",
    "draft dossier restore --force",
    "draft spec init",
    "draft spec seed",
    "draft registry build",
    "draft registry build --glossary --notation --index --solutions",
    "draft registry index",
    "review union --write",
    "review agenda --accept",
    "draft dossier init --style-from",
    "draft dossier pick --apply",
    "draft dossier rollback --force",
    "draft dossier init --title",
    "draft dossier init --style-like",
    "draft carry --apply",
    "draft carry --apply --move",
    "review authorship --write",
    "review agenda --unaccept",
    "review coverage --reject",
    "review coverage --unreject",
    "draft carry --apply --add-to-spec",
    "draft spec write",
    "draft book assemble",
    "draft query run --save",
    "draft query summary",
    "draft query delete",
    "draft query send --apply",
    "draft actions save",
    "draft actions delete",
    "draft preferences accept",
    "draft preferences decline",
    "draft preferences remove",
    "draft dossier rename-heading --apply",
    "draft dossier drop-pick --apply",
    "profile card copy",
    "profile card delete",
    "review reader --knows --forgets",
)
SIGN_OFF = numbers("draft spec sign", "draft unit accept")
UNFILED = numbers("review provenance", "review agenda", "review digest", "review reader")
REFUSED = numbers(
    "draft dossier skeleton",
    "draft unit accept-many",
    "draft dossier declare-author",
    "config set",
    "config wizard",
)
OFF_THE_READ_LIST = numbers(
    "draft dossier prune", "draft dossier restore", "draft spec seed --dry-run"
)
REMOVED = {8, 9}


def _numbers(predicate):
    return {row.number for row in rows.ROWS if predicate(row)}


def test_every_number_below_the_last_is_a_row_in_order_or_was_removed():
    held = [row.number for row in rows.ROWS]
    assert held == sorted(set(held))
    assert set(range(1, held[-1] + 1)) - set(held) == REMOVED


def test_every_tier_1_row_is_on_the_read_list_but_the_named_ones():
    assert _numbers(lambda row: row.tier == 1 and not row.read) == OFF_THE_READ_LIST


def test_every_read_row_is_also_a_draft_row():
    assert _numbers(lambda row: row.read) <= _numbers(lambda row: row.draft)


def test_a_read_row_is_tier_1_or_one_of_the_always_filing_aids():
    assert _numbers(lambda row: row.read and row.tier != 1) == UNFILED
    assert _numbers(lambda row: row.unfiled_under_read) == UNFILED


def test_the_always_denied_rows_are_tier_3_the_excluded_ones_and_the_outline_generator():
    assert _numbers(lambda row: row.always_denied) == ALWAYS_DENIED
    assert all(rows.BY_NUMBER[n].entry is None for n in ALWAYS_DENIED)
    assert _numbers(lambda row: row.refused) == REFUSED
    assert rows.BY_NUMBER[98].tier == 4


def test_the_human_only_rows_ask_every_time_and_the_sign_offs_carry_their_mark():
    assert _numbers(lambda row: row.every_time) == EVERY_TIME
    assert _numbers(lambda row: row.sign_off) == SIGN_OFF


def test_no_row_that_asks_every_time_is_on_either_list():
    marked = EVERY_TIME | SIGN_OFF | ALWAYS_DENIED
    assert not marked & _numbers(lambda row: row.read or row.draft)


def test_every_verb_has_exactly_one_base_row():
    bases = Counter(row.verb for row in rows.ROWS if row.base)
    assert set(bases) == {row.verb for row in rows.ROWS}
    assert set(bases.values()) == {1}


def test_base_row_returns_the_verbs_row_with_no_predicate():
    assert rows.base_row("figure sync").number == 92
    assert rows.base_row("draft spec seed").number == 47
    assert rows.base_row("review agenda").number == 81


def test_rows_of_returns_every_row_of_a_verb_in_order():
    assert [row.number for row in rows.rows_of("corpus discover")] == [6, 7]


@pytest.mark.parametrize(
    "number, entry",
    [
        (4, "python -m chitragupta.corpus ledger"),
        (13, "python -m chitragupta.draft dossier status"),
        (89, "python -m chitragupta.doctor"),
        (92, "python -m chitragupta.figure sync"),
        (83, "python -m chitragupta.review agenda"),
    ],
)
def test_an_entry_is_the_module_form_of_its_verb(number, entry):
    assert rows.BY_NUMBER[number].entry == entry


def test_entries_maps_each_entrys_words_to_its_verb():
    assert rows.ENTRIES[("python", "-m", "chitragupta.review", "verbatim", "scan")] == (
        "review verbatim scan"
    )
    assert len(rows.ENTRIES) == len({row.verb for row in rows.ROWS if row.entry})


def test_every_flag_selected_write_row_names_its_flags():
    selected = [
        row
        for row in rows.ROWS
        if not row.base and row.tier in (2, 3, 4) and (row.when_any or all(row.when.values()))
    ]
    assert selected
    assert all(row.flags for row in selected)


def test_a_row_with_flags_is_never_a_base_row():
    assert not [row.number for row in rows.ROWS if row.flags and row.base]


def test_only_draft_rows_bind_an_argument_and_only_to_the_draft_or_its_figures():
    bound = [row for row in rows.ROWS if row.draft_arg]
    assert all(row.draft for row in bound)
    assert {row.draft_arg for row in bound} == {rows.DRAFT, rows.FIGURES}
    assert {row.number for row in bound if row.draft_arg == rows.FIGURES} == numbers(
        "figure sync", "figure new", "figure look", "figure look --draft"
    )


def test_a_predicate_is_read_only():
    with pytest.raises(TypeError):
        rows.BY_NUMBER[2].when["reparse"] = False


@pytest.mark.parametrize(
    "verb, arguments, numbers",
    [
        ("draft render", {"input_path": "d.md", "output_format": "pdf"}, (39,)),
        ("draft diff", {"draft": "d.md", "output_format": "md"}, (59,)),
        ("draft diff", {"draft": "d.md", "output_format": "pdf"}, (59, 60)),
        ("review coverage", {"draft": "d.md", "write": False}, (67,)),
        ("review coverage", {"draft": "d.md", "write": True}, (67, 68)),
        ("review agenda", {"draft": "d.md", "accept": (), "baseline": None}, (81,)),
        ("review uncited-cards", {"draft": "d.md", "genre": "survey"}, (128,)),
        ("review verbatim-cards", {"draft": "d.md"}, (135,)),
        ("review verbatim scan", {"draft": "d.md", "line": 5, "write": False}, (63,)),
        ("review verbatim scan", {"draft": "d.md", "line": 5, "write": True}, (63, 64)),
        ("review uncited", {"draft": "d.md", "line": 17, "write": False}, (73,)),
        ("review uncited", {"draft": "d.md", "line": 17, "write": True}, (73, 74)),
        ("review agenda", {"draft": "d.md", "accept": (), "baseline": "b.json"}, (81, 82)),
        ("review agenda", {"draft": "d.md", "accept": ("a1",)}, (81, 83)),
        ("draft registry build", {"book": "b", "glossary": None}, (51,)),
        ("draft registry build", {"book": "b", "notation": "n.tex"}, (51, 52)),
        ("figure sync", {"paths": (), "check": True}, (92,)),
        ("figure sync", {"paths": (), "check": False}, (91, 92)),
    ],
)
def test_matching_gives_the_base_row_and_each_mode_whose_predicate_holds(verb, arguments, numbers):
    assert tuple(row.number for row in rows.matching(verb, arguments)) == numbers


def test_the_uncited_card_read_is_a_tier_1_read():
    row = rows.base_row("review uncited-cards")
    assert (row.number, row.tier, row.read, row.draft) == (128, 1, True, True)


def test_line_and_genre_select_no_row():
    assert "line" in display.DISPLAY["review uncited"]
    assert display.DISPLAY["review uncited-cards"] == {"genre"}


def test_the_verbatim_card_read_is_a_tier_1_read():
    row = rows.base_row("review verbatim-cards")
    assert (row.number, row.tier, row.read, row.draft) == (135, 1, True, True)


def test_line_selects_no_row_of_the_verbatim_scan():
    assert "line" in display.DISPLAY["review verbatim scan"]
