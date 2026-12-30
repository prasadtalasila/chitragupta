from pathlib import Path

import pytest

from chitragupta.core.draft import dossier, spec
from chitragupta.core.review._named import LeftOut
from chitragupta.core.review._reader_checks import (
    Place,
    carried,
    checked,
    finding_id,
    glossary_line,
    same,
)
from chitragupta.core.review._taught import taught
from chitragupta.core.review.feedback import MAX_TEXT
from tests.kits.book import write_unit_glossary

KEY = "sample_dt_sync_2023"
DRAFT = f"""# Twins

## Cost

A cold-path report should not be reading a message broker [@{KEY}]. It is four thousand times
smaller than the hot path.

| Load | Rate |
|---|---|
| 10 MB a day | 926 bit/s and 12 s |

It repeats. It repeats.

## Other

A sentence in another section.
"""
BOOK_SPEC = """# Composable Twins

- solutions: none

## Part I {#part-i}

### What a twin is {#ch-one}

Chapter one.

### What a twin costs {#ch-two}

Chapter two.

### What a twin does {#ch-three}

Chapter three.
"""


def at(text=DRAFT, card="novice", **more):
    return Place(Path("survey.md"), text, card, {KEY}, **more)


def said(quote="a message broker", **more):
    return {
        "kind": "wording",
        "term": "broker",
        "quote": quote,
        "rule": "Explain a term at first use.",
        "why": "New to this reader.",
        "fix": "a message broker, a program that relays messages",
        **more,
    }


def correction(quote="926 bit/s", **more):
    return {
        "kind": "correction",
        "quote": quote,
        "why": "10 MB / 86400 s is 926 bit/s.",
        "fix": "926 bit/s assumes 8 bits a byte, 10^6 bytes.",
        **more,
    }


def finding(**more):
    place = "A cold-path report should not be reading a message broker."
    base = {
        "kind": "wording",
        "card": "novice",
        "section": None,
        "place": place,
        "term": "broker",
        "quote": "a message broker",
    }
    made = {**base, **more}
    own = finding_id(
        made["kind"], made["card"], made["section"], made["place"], made["term"], made["quote"]
    )
    return {"id": own, "line": 5, "span": {}, "rule": "r", "why": "w", "fix": "f", **made}


def test_a_wording_finding_is_placed_and_given_an_id():
    found = checked(said(), at())
    assert found["quote"] == "a message broker"
    assert found["place"] == f"A cold-path report should not be reading a message broker [@{KEY}]."
    assert (found["kind"], found["card"], found["section"], found["term"]) == (
        "wording",
        "novice",
        None,
        "broker",
    )
    assert found["line"] == 5 and found["span"]["from_line"] == 5
    assert found["rule"] == "Explain a term at first use."
    assert found["id"] == finding_id(
        "wording", "novice", None, found["place"], "broker", found["quote"]
    )


def test_a_findings_line_is_its_quotes_and_its_span_and_id_the_places():
    found = checked(said("smaller than the hot path", term=None), at())
    assert (found["line"], found["span"]["from_line"], found["span"]["to_line"]) == (6, 5, 6)
    assert found["id"] == finding_id(
        "wording", "novice", None, found["place"], None, found["quote"]
    )


def test_a_quote_is_given_as_the_draft_spells_it():
    found = checked(said("four  thousand\ntimes smaller", term=None), at())
    assert found["quote"] == "four thousand times\nsmaller"
    assert found["term"] is None


def test_a_wording_finding_may_have_no_term_and_a_correction_has_no_rule():
    assert checked(said(term=None), at())["term"] is None
    assert checked(said(term="  "), at())["term"] is None
    assert checked({k: v for k, v in said().items() if k != "term"}, at())["term"] is None
    one = checked(correction(rule="Not a card line."), at())
    assert one["rule"] is None and one["kind"] == "correction"


@pytest.mark.parametrize(
    ("entry", "word"),
    [
        ("quote", "object"),
        (None, "object"),
        ({**said(), "kind": "opinion"}, "kind"),
        ({**said(), "kind": ["wording"]}, "kind"),
        ({k: v for k, v in said().items() if k != "kind"}, "kind"),
        ({k: v for k, v in said().items() if k != "quote"}, "quote"),
        (said(quote=5), "quote"),
        (said(quote="   "), "quote"),
        (said(why=None), "why"),
        (said(fix=["x"]), "fix"),
        (said(term=5), "term"),
        (said(rule=5), "rule"),
    ],
)
def test_a_badly_formed_entry_is_left_out_with_what_to_correct(entry, word):
    with pytest.raises(LeftOut, match=word):
        checked(entry, at())


def test_a_quote_not_in_the_draft_is_left_out():
    with pytest.raises(LeftOut, match="not in the draft as written"):
        checked(said("a message bus"), at())


def test_a_quote_found_twice_is_left_out_and_told_to_quote_more():
    with pytest.raises(LeftOut, match="2 times; quote more of the sentence"):
        checked(said("It repeats."), at())


def test_a_quote_outside_the_section_is_left_out():
    inside = at(section="Cost", first=3, last=11)
    assert checked(said(), inside)["section"] == "Cost"
    with pytest.raises(LeftOut, match="outside the section"):
        checked(said("another section", term=None), inside)
    with pytest.raises(LeftOut, match="outside the section"):
        checked(said(), at(section="Other", first=14))


@pytest.mark.parametrize("field", ["why", "fix", "term", "rule"])
@pytest.mark.parametrize(
    "key", ["smith_unknown_2020", "Sample_dt_sync_2023", "sample_dt_sync_2024"]
)
def test_a_finding_naming_a_citekey_not_in_the_ledger_is_left_out(field, key):
    with pytest.raises(LeftOut, match=f"names {key}, which is not a parsed paper"):
        checked(said(**{field: f"see [@{key}] or {key}"}), at())


def test_a_finding_naming_a_ledger_citekey_is_kept():
    found = checked(said(why=f"Compare [@{KEY}]."), at())
    assert KEY in found["why"]


def test_a_correction_has_one_id_under_every_card():
    a, b = (checked(correction(), at(card=card)) for card in ("novice", "expert"))
    assert a["id"] == b["id"] and a["card"] != b["card"]
    one, two = (checked(said(), at(card=card)) for card in ("novice", "expert"))
    assert one["id"] != two["id"]


def test_an_id_follows_the_class_section_place_and_term_or_quote():
    base = finding_id("wording", "c", None, "A place.", "Broker", "a quote")
    assert base == finding_id("wording", "c", None, "A  place.", " broker", "another quote")
    assert base != finding_id("wording", "c", "Cost", "A place.", "broker", "a quote")
    assert base != finding_id("wording", "c", None, "Other place.", "broker", "a quote")
    assert base != finding_id("wording", "c", None, "A place.", "bus", "a quote")
    assert base != finding_id("correction", "c", None, "A place.", "broker", "a quote")
    assert finding_id("wording", "c", None, "P", None, "a  quote") == finding_id(
        "wording", "c", None, "P", None, "a quote"
    )
    assert finding_id("wording", "c", None, "P", None, "a quote") != finding_id(
        "wording", "c", None, "P", None, "a quote!"
    )


def test_a_reworded_rerun_keeps_the_earlier_id():
    before = finding(term=None, quote="four thousand times smaller")
    after = finding(term=None, quote="thousand times smaller", why="other words")
    assert after["id"] != before["id"]
    assert carried([after], [before])[0]["id"] == before["id"]
    assert carried([after], [before])[0]["why"] == "other words"


def test_a_second_error_in_one_row_has_its_own_id():
    row = "| 10 MB a day | 926 bit/s and 12 s |"
    one = finding(kind="correction", place=row, term=None, quote="926 bit/s")
    two = finding(kind="correction", place=row, term=None, quote="12 s")
    assert not same(one, two)
    assert carried([two], [one])[0]["id"] == two["id"] != one["id"]


def test_the_same_term_in_other_words_is_the_same_finding_and_another_term_is_not():
    one = finding(quote="a message broker")
    assert same(one, finding(quote="message broker", term="Broker"))
    assert not same(one, finding(term="relay"))
    assert not same(one, finding(term=None))
    assert not same(finding(term=None), one)


def test_findings_differ_by_kind_place_and_for_wording_by_card():
    one = finding()
    assert not same(one, finding(kind="correction"))
    assert not same(one, finding(place="Another place."))
    assert not same(one, finding(card="expert"))
    assert same(
        finding(kind="correction", card="a", term=None),
        finding(kind="correction", card="b", term=None),
    )


def test_quotes_that_only_touch_or_are_not_in_the_place_are_not_the_same():
    one = finding(term=None, quote="a message")
    assert not same(one, finding(term=None, quote="broker"))
    assert not same(one, finding(term=None, quote="not in the place at all"))
    assert not same(finding(term=None, quote="not in the place at all"), one)
    assert same(one, finding(term=None, quote="message broker"))


def test_one_earlier_finding_hands_its_id_to_one_new_finding():
    earlier = finding(term="broker")
    first = finding(term="broker", quote="a message broker", why="one")
    second = finding(term="broker", quote="message broker", why="two")
    one, two = carried([first, second], [earlier])
    assert one["id"] == earlier["id"] and two["id"] != earlier["id"]
    assert len({one["id"], two["id"]}) == 2
    assert two["why"] == "two"


def test_two_new_findings_never_end_with_one_id():
    same_id = [finding(why=str(n)) for n in range(3)]
    ids = [f["id"] for f in carried(same_id, [])]
    assert len(set(ids)) == 3 and ids[0] == same_id[0]["id"]
    assert [f["id"] for f in carried(same_id, [])] == ids


def test_a_finding_that_did_not_change_keeps_its_id_before_a_looser_one_takes_it():
    exact = finding(term=None, quote="a message broker")
    looser = finding(term=None, quote="message broker", why="x")
    old_exact, old_looser = exact, finding(term=None, quote="a message")
    got = carried([looser, exact], [old_exact, old_looser])
    assert got[1]["id"] == old_exact["id"] and got[0]["id"] == old_looser["id"]


def test_an_unmatched_finding_keeps_its_own_id_and_an_empty_earlier_changes_nothing():
    new = finding()
    assert carried([new], [finding(term="relay")])[0]["id"] == new["id"]
    assert carried([], [new]) == []


def chapters(book, one=None, two=None):
    spec.spec_path(book).write_text(BOOK_SPEC, encoding="utf-8")
    for name, glossary in (("ch-one", one), ("ch-two", two), ("ch-three", None)):
        path = book / f"{name}.md"
        path.write_text(
            f"# {name}\n\nBrokers relay messages. A broker is a relay.\n", encoding="utf-8"
        )
        if glossary is not None:
            write_unit_glossary(path, glossary)
        else:
            dossier.init(path, "textbook")
    return taught(book / "ch-three.md")


def line(**more):
    return {
        "term": "broker",
        "unit": "ch-one",
        "sentence": "A broker is a relay.",
        "definition": "a  program\nthat relays",
        **more,
    }


def test_a_glossary_line_needs_its_sentence_once_and_the_term_missing(book):
    earlier = chapters(book, "- **dose** -- an amount")
    found = glossary_line(line(), earlier, {KEY})
    assert found == {
        "term": "broker",
        "definition": "a program that relays",
        "unit": "ch-one",
        "title": "What a twin is",
        "sentence": "A broker is a relay.",
    }
    (book / "ch-one.md").write_text("# one\n\nA relay. A relay.\n", encoding="utf-8")
    with pytest.raises(LeftOut, match="0 times"):
        glossary_line(line(), earlier, {KEY})
    with pytest.raises(LeftOut, match="2 times"):
        glossary_line(line(sentence="A relay."), earlier, {KEY})


def test_a_glossary_line_for_a_term_the_glossary_has_is_left_out(book):
    earlier = chapters(book, "- **Broker (MB)** -- a relay")
    with pytest.raises(LeftOut, match="already has broker"):
        glossary_line(line(), earlier, {KEY})


def test_a_glossary_line_for_a_chapter_with_no_glossary_names_it(book):
    assert glossary_line(line(unit="ch-two"), chapters(book), {KEY})["title"] == "What a twin costs"


@pytest.mark.parametrize(
    ("entry", "word"),
    [
        (None, "object"),
        (line(unit="ch-three"), "not an earlier chapter"),
        (line(unit="nowhere"), "not an earlier chapter"),
        (line(term=3), "term"),
        (line(unit=None), "unit"),
        (line(sentence=""), "sentence"),
        (line(definition=" "), "definition"),
        (line(definition="x" * (MAX_TEXT + 1)), "`definition` is longer than"),
    ],
)
def test_a_bad_glossary_line_is_left_out(book, entry, word):
    with pytest.raises(LeftOut, match=word):
        glossary_line(entry, chapters(book), {KEY})


def test_a_chapter_that_cannot_be_read_or_an_outline_that_cannot_is_left_out(book):
    earlier = chapters(book)
    (book / "ch-one.md").write_bytes(b"\xff\xfe\x00bad")
    with pytest.raises(LeftOut, match="cannot be read"):
        glossary_line(line(), earlier, {KEY})
    (book / "ch-one.md").write_text("# one\n\nA broker is a relay.\n", encoding="utf-8")
    spec.spec_path(book).write_text("# x\n\n#### Twice {#a}\n#### Twice {#a}\n", encoding="utf-8")
    with pytest.raises(LeftOut, match="outline"):
        glossary_line(line(), earlier, {KEY})


def test_a_wording_finding_with_no_rule_is_kept_without_one():
    no_rule = {k: v for k, v in said().items() if k != "rule"}
    assert checked(no_rule, at())["rule"] is None
    assert checked(said(rule=None), at())["rule"] is None
    assert checked(said(rule=" "), at())["rule"] is None


@pytest.mark.parametrize("field", ["term", "why", "fix", "quote", "rule"])
def test_text_that_cannot_be_written_is_left_out(field):
    with pytest.raises(LeftOut, match=f"`{field}` holds a character"):
        checked(said(**{field: "bad \ud800 text"}), at())


def test_a_glossary_line_naming_a_citekey_not_in_the_ledger_is_left_out(book):
    earlier = chapters(book)
    for field in ("term", "definition"):
        with pytest.raises(LeftOut, match="names smith_unknown_2020, which is not a parsed"):
            glossary_line(line(**{field: "x [@smith_unknown_2020]"}), earlier, {KEY})
    assert glossary_line(line(definition=f"x [@{KEY}]"), earlier, {KEY})["unit"] == "ch-one"


ROW = "| 10 MB a day | 926 bit/s and 12 s |"


def rate(quote, **more):
    return finding(kind="correction", place=ROW, term="rate", quote=quote, **more)


def test_another_error_in_the_row_never_takes_a_dismissed_ones_id():
    a, b = rate("926 bit/s"), rate("12 s")
    assert not same(a, b)
    old_a, old_b = carried([a, b], [])
    assert old_a["id"] != old_b["id"]
    assert carried([b], [old_a, old_b])[0]["id"] == old_b["id"]
    assert carried([a], [old_a, old_b])[0]["id"] == old_a["id"]
    assert carried([b], [old_a])[0]["id"] != old_a["id"]


def test_the_order_of_the_new_findings_does_not_swap_their_ids():
    a, b = rate("926 bit/s"), rate("12 s")
    old_a, old_b = carried([a, b], [])
    swapped = carried([b, a], [old_a, old_b])
    assert [f["id"] for f in swapped] == [old_b["id"], old_a["id"]]


def test_a_correction_with_a_term_still_needs_overlapping_quotes():
    assert not same(rate("926 bit/s"), rate("12 s"))
    assert same(rate("926 bit/s"), rate("926 bit/s and"))


def test_the_nearest_earlier_finding_is_matched_first():
    far = finding(term=None, quote="a message broker")
    near = finding(term=None, quote="message broker")
    assert far["id"] != near["id"]
    exact = finding(term=None, quote="message broker", why="exact")
    assert carried([exact], [far, near])[0]["id"] == near["id"]
    overlapping = finding(term=None, quote="broker", why="new")
    assert carried([overlapping], [far, near])[0]["id"] == far["id"]


def test_the_same_term_alone_is_matched_after_a_nearer_quote():
    one = finding(term="broker", quote="a message broker")
    other = finding(term="broker", quote="the report")
    assert one["id"] == other["id"]
    new = finding(term="Broker", quote="the report", why="again")
    assert carried([new], [one])[0]["id"] == one["id"]


def test_one_correction_found_under_two_cards_hands_its_id_once():
    on_novice = finding(kind="correction", term=None, quote="926 bit/s", card="novice", place=ROW)
    on_expert = {**on_novice, "card": "expert", "why": "again"}
    assert on_novice["id"] == on_expert["id"]
    new = [
        {**on_novice, "why": "n1"},
        {**on_novice, "why": "n2"},
    ]
    ids = [f["id"] for f in carried(new, [on_novice, on_expert])]
    assert len(set(ids)) == 2 and ids[0] == on_novice["id"]
