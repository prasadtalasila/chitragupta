import re
from collections import Counter

import pytest

from chitragupta.core.policy import display, rows
from tests.conftest import REPO_ROOT

ALWAYS_DENIED = {
    1,
    2,
    3,
    86,
    87,
    88,
    90,
    97,
    98,
    131,
    137,
    168,
    169,
}
EVERY_TIME = {
    25,
    27,
    30,
    32,
    41,
    47,
    51,
    52,
    53,
    80,
    83,
    103,
    106,
    112,
    113,
    114,
    119,
    120,
    122,
    123,
    126,
    127,
    129,
    130,
    132,
    139,
    142,
    143,
    145,
    147,
    148,
    150,
    151,
    152,
    158,
    160,
    173,
    174,
    175,
    177,
}
SIGN_OFF = {43, 49}
UNFILED = {61, 81, 84, 176}


def _numbers(predicate):
    return {row.number for row in rows.ROWS if predicate(row)}


def test_the_table_holds_175_rows_numbered_in_order():
    assert [row.number for row in rows.ROWS] == [n for n in range(1, 178) if n not in (8, 9)]


def test_the_rows_fall_into_the_tiers_as_1269_b1_counts_them():
    assert Counter(row.tier for row in rows.ROWS) == {1: 76, 2: 28, 3: 4, 4: 61, "X": 6}


def test_77_rows_are_on_the_read_list_and_115_on_the_draft_list():
    assert len(_numbers(lambda row: row.read)) == 77
    assert len(_numbers(lambda row: row.draft)) == 115


def test_every_read_row_is_also_a_draft_row():
    assert _numbers(lambda row: row.read) <= _numbers(lambda row: row.draft)


def test_a_read_row_is_tier_1_or_one_of_the_four_always_filing_aids():
    assert _numbers(lambda row: row.read and row.tier != 1) == UNFILED
    assert _numbers(lambda row: row.unfiled_under_read) == UNFILED


def test_the_always_denied_rows_are_tier_3_the_excluded_ones_and_the_outline_generator():
    assert _numbers(lambda row: row.always_denied) == ALWAYS_DENIED
    assert all(rows.BY_NUMBER[n].entry is None for n in ALWAYS_DENIED)
    assert _numbers(lambda row: row.refused) == {98, 131, 137, 168, 169}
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
    assert {row.number for row in bound if row.draft_arg == rows.FIGURES} == {91, 93, 94, 95}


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


APPROVAL_MODEL = REPO_ROOT / "docs" / "APPROVAL-MODEL.md"
_TABLE_SENTENCE = re.compile(
    r"The tier table has (\d+) rows \((\d+) commands, (\d+) flag-selected modes\) in five "
    r"classes: (\d+) read, (\d+) regenerable output, (\d+) pipeline writers, (\d+) authored "
    r"content, (\d+) excluded\."
)


def _stated_sizes(text):
    match = _TABLE_SENTENCE.search(" ".join(text.split()))
    assert match, (
        "docs/APPROVAL-MODEL.md no longer has the sentence 'The tier table has N rows (N commands, "
        "N flag-selected modes) in five classes: ...'. Restore it or teach this test the new shape."
    )
    return tuple(int(group) for group in match.groups())


def test_approval_model_states_the_table_sizes_the_code_has():
    commands = len({row.verb for row in rows.ROWS})
    tiers = Counter(row.tier for row in rows.ROWS)
    measured = (len(rows.ROWS), commands, len(rows.ROWS) - commands)
    measured += tuple(tiers[tier] for tier in (1, 2, 3, 4, "X"))
    stated = _stated_sizes(APPROVAL_MODEL.read_text(encoding="utf-8"))
    assert stated == measured, (
        f"docs/APPROVAL-MODEL.md's sentence 'The tier table has {stated[0]} rows ...' states "
        f"{stated}; core/policy/rows.py has {measured}. Correct the sentence."
    )


def test_a_reworded_table_sentence_fails_loudly():
    with pytest.raises(AssertionError, match="docs/APPROVAL-MODEL.md"):
        _stated_sizes("The table has many rows.")
