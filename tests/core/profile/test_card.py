import json
import time

import pytest

from chitragupta.core.profile import (
    MAX_PROBLEMS,
    HEADINGS,
    Card,
    Term,
    basis,
    changed,
    parse,
    term_key,
    with_known,
)
from tests.conftest import REPO_ROOT

CASES = json.loads((REPO_ROOT / "tests/fixtures/reader_card_cases.json").read_text("utf-8"))

CARD = """# ECE + ME

## Reader
An engineering graduate, mechanical or electronics. ...

## Use freely
- calculus
- Bayes' theorem

## Remind in one clause
- time constant

## Explain at first use
### software
- API
- broker

## Say which meaning is intended
- load: force, electrical power, or data traffic

## Start from
- Models: a warm body cooling, beside a capacitor discharging

## Wrong beliefs
- a live link makes a digital twin

## By chapter
### Data for digital twins
New, in this order: tuple, binding, broker, schema.
Shorten: aliasing, quantisation.
"""


def test_a_card_reads_whole():
    card, problems = parse(CARD)
    assert problems == [] and card.title == "ECE + ME"
    assert [t.term for t in card.free] == ["calculus", "Bayes' theorem"]
    assert card.explain[1] == Term("broker", "software", 16)
    assert card.remind == (Term("time constant", None, 11),)
    assert card.reader == "An engineering graduate, mechanical or electronics. ..."
    assert card.meanings == ("load: force, electrical power, or data traffic",)
    assert card.start == ("Models: a warm body cooling, beside a capacitor discharging",)
    assert card.beliefs == ("a live link makes a digital twin",)
    assert card.chapters.splitlines()[0] == "### Data for digital twins"
    assert card.chapters.endswith("Shorten: aliasing, quantisation.")


def test_the_headings_are_in_the_order_of_a_card():
    assert HEADINGS[0] == "Reader" and HEADINGS[-1] == "By chapter" and len(HEADINGS) == 8


@pytest.mark.parametrize(
    ("text", "said"),
    [
        (CARD.replace("## Reader", "## Readers"), "`Readers` is not a heading of a card"),
        (
            CARD.replace("- time constant", "- broker"),
            "`broker` is also under Explain at first use",
        ),
        (CARD.replace("- API", "API"), "not a bullet"),
        (CARD.replace("# ECE + ME", ""), "a card starts with its title"),
        (CARD.replace("- API", "-"), "not a bullet"),
        (CARD + "## Start from\n- again\n", "`Start from` comes twice"),
        ("# T\nloose\n## Reader\nx\n## Use freely\n- a\n", "under no heading"),
        (CARD.replace("- API\n", "- API\n- api\n"), "`api` is also under Explain at first use"),
        (CARD.replace("- load: force", "### g\n- load: force"), "not a bullet"),
    ],
)
def test_each_fault_is_named_with_its_line(text, said):
    found = parse(text)[1]
    assert any(said in p.text and p.line > 0 for p in found)


def test_reader_and_one_list_are_required():
    card, problems = parse("# T\n")
    assert card.title == "T" and len(problems) == 2
    assert [p.text.split()[:3] for p in problems] == [
        ["the", "card", "has"],
        ["the", "card", "needs"],
    ]


def test_an_empty_text_is_read_without_raising():
    card, problems = parse("")
    assert card.title == "" and len(problems) == 3


def test_problems_come_in_line_order():
    problems = parse(CARD.replace("- API", "API").replace("## Reader", "## Readers"))[1]
    assert problems == sorted(problems)


def test_crlf_and_a_bom_read_as_the_same_card():
    assert parse("﻿" + CARD.replace("\n", "\r\n")) == parse(CARD)


def test_terms_compare_without_case_or_white_space():
    assert term_key("  Bayes'   Theorem ") == term_key("bayes' theorem")
    assert term_key("a,b (c)") == "a,b (c)"


def test_a_known_term_moves_and_nothing_else_changes():
    after = with_known(CARD, "Broker")
    assert "- broker\n" in after.split("## Remind")[0]
    assert "broker" not in after.split("## Explain")[1].split("## Say")[0]
    assert after.replace("- broker\n", "") == CARD.replace("- broker\n", "")


def test_a_term_on_no_list_is_added_and_line_ends_are_kept():
    crlf = CARD.replace("\n", "\r\n")
    after = with_known(crlf, "  small   programs ")
    assert after.replace("- small programs\r\n", "") == crlf
    assert "- small programs\r\n- calculus" not in after
    assert after.split("## Remind")[0].endswith("- Bayes' theorem\r\n- small programs\r\n\r\n")
    assert "\n" not in after.replace("\r\n", "")


def test_a_term_already_free_changes_nothing():
    assert with_known(CARD, "CALCULUS") == CARD


def test_a_card_without_use_freely_gets_the_section_before_the_next_one():
    text = CARD.replace("## Use freely\n- calculus\n- Bayes' theorem\n\n", "")
    after = with_known(text, "queue")
    head = "## Reader\nAn engineering graduate, mechanical or electronics. ...\n\n"
    assert f"{head}## Use freely\n- queue\n\n## Remind" in after
    assert parse(after)[0].free == (Term("queue", None, 7),)
    tight = with_known("# T\n## Reader\nx\n## Explain at first use\n- a\n", "b")
    assert tight == "# T\n## Reader\nx\n\n## Use freely\n- b\n\n## Explain at first use\n- a\n"


def test_a_card_with_no_later_section_gets_it_at_the_end():
    assert with_known("# T\n## Reader\nx\n", "b") == "# T\n## Reader\nx\n\n## Use freely\n- b\n"
    assert with_known("# T\n## Reader\nx", "b") == "# T\n## Reader\nx\n\n## Use freely\n- b"
    assert with_known("", "b") == "\n## Use freely\n- b\n"


def test_a_last_line_without_a_newline_leaves_no_stray_return():
    text = "# T\r\n## Reader\r\nx\r\n## Explain at first use\r\n- a\r\n- b"
    after = with_known(text, "b")
    assert not after.endswith("\r") and parse(after)[0].free[0].term == "b"
    assert with_known("# T\n## Use freely\n- a", "b") == "# T\n## Use freely\n- a\n- b"
    assert with_known("# T\r\n## Use freely\r\n- a", "b").endswith("- b")


def test_only_a_new_free_term_is_no_change():
    was = basis(parse(CARD)[0])
    assert not changed(was, basis(parse(with_known(CARD, "broker"))[0]))
    assert not changed(was, basis(parse(with_known(CARD, "queue"))[0]))
    assert changed(was, basis(parse(CARD.replace("- calculus\n", ""))[0]))
    assert changed(was, basis(parse(CARD.replace("- API\n", "- API\n- cache\n"))[0]))


@pytest.mark.parametrize(
    "now",
    [
        CARD.replace("- time constant\n", ""),
        CARD.replace("An engineering", "A mechanical"),
        CARD.replace("# ECE + ME", "# Other"),
        CARD.replace("- load:", "- load again:"),
        CARD.replace("tuple,", "tuple, cache,"),
        CARD.replace("- time constant\n", "").replace("- API\n", "- API\n- time constant\n"),
    ],
)
def test_any_other_edit_is_a_change(now):
    assert changed(basis(parse(CARD)[0]), basis(parse(now)[0]))


def test_a_regrouped_term_is_no_change():
    was = basis(parse(CARD)[0])
    assert not changed(was, basis(parse(CARD.replace("### software\n", ""))[0]))
    assert was["free"] == ["calculus", "bayes' theorem"] and len(was["text"]) == 64


def test_a_crlf_file_without_a_final_newline_keeps_one_line_end_throughout():
    text = "# T\r\n## Reader\r\nx\r\n## Use freely\r\n- a"
    after = with_known(text, "b")
    assert after == "# T\r\n## Reader\r\nx\r\n## Use freely\r\n- a\r\n- b"
    assert after.count("\n") == after.count("\r\n")


def test_a_bom_stays_when_a_term_is_added():
    text = "﻿" + CARD.replace("\n", "\r\n")
    after = with_known(text, "queue")
    assert after.startswith("﻿# ECE + ME\r\n")
    assert parse(after)[0].free[-1].term == "queue"
    assert with_known("﻿# T\n## Use freely\n- a", "b") == "﻿# T\n## Use freely\n- a\n- b"


def test_a_term_repeated_thousands_of_times_is_read_in_linear_time_and_listed_briefly():
    text = "# T\n\n## Reader\nx\n\n## Use freely\n" + "- a\n" * 25_000
    started = time.perf_counter()
    problems = parse(text)[1]
    assert time.perf_counter() - started < 2
    assert len(problems) == MAX_PROBLEMS
    assert problems[-1].text == f"{25_000 - MAX_PROBLEMS + 1} more problems are not listed"
    assert all("is also under" in each.text for each in problems[:-1])


def test_a_normal_cards_problems_are_all_listed():
    text = "# T\n" + "".join(f"## {n}\n" for n in range(30)) + "- x\n"
    problems = parse(text)[1]
    assert len(problems) == 32
    assert not any("not listed" in each.text for each in problems)


cases = pytest.mark.parametrize("case", CASES, ids=[case["name"] for case in CASES])
FIELDS = dict(zip(HEADINGS, Card._fields[1:], strict=True))


def holders(lines, at):
    card = parse("\n".join([*lines[: at - 1], "- a probe", *lines[at:]]))[0]
    return [name for name, field in FIELDS.items() if "a probe" in str(getattr(card, field))]


@cases
def test_the_webapps_editor_and_the_core_put_a_term_in_the_same_place(case):
    assert with_known(case["text"], case["term"]) == case["after"]


@cases
def test_the_webapps_editor_and_the_core_give_each_line_to_the_same_section(case):
    lines = case["text"].split("\n")
    owners, seen = {}, set()
    for name, line, end in case["sections"]:
        assert lines[line - 1].removeprefix("\ufeff").strip() == f"## {name}"
        held = [name] if name in FIELDS and name not in seen else []
        owners |= {no: held for no in range(line, end + 1)}
        seen.add(name)
    heads = {line for _, line, _ in case["sections"]}
    asked = [no for no in range(1, len(lines) + 1) if no not in heads]
    assert {no: holders(lines, no) for no in asked} == {no: owners.get(no, []) for no in asked}
