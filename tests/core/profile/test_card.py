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


def freed(term):
    return CARD.replace(f"- {term}\n", "").replace("- calculus\n", f"- calculus\n- {term}\n")


def test_only_a_new_free_term_is_no_change():
    was = basis(parse(CARD)[0])
    assert not changed(was, basis(parse(freed("broker"))[0]))
    assert not changed(was, basis(parse(freed("queue"))[0]))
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
