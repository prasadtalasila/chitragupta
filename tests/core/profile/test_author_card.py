import re

import pytest

from chitragupta.core.profile import catalogue as entries
from chitragupta.core.profile._author_card import card
from chitragupta.core.profile._author_profile import AuthorProfile, Avoids, Order, Prefers
from chitragupta.core.refusals import UsageRefused


@pytest.fixture(scope="module")
def shipped():
    return entries.load()


def profile(*prefers, **changed):
    given = {
        "title": "Rule and practice",
        "summary": "S",
        "basis": "",
        "genres": ("textbook-chapter", "thesis-chapter"),
        "never_say": (),
        "shapes": {},
        "avoids": (),
    } | changed
    chosen = prefers or (Prefers("WE4", "section", True, ""),)
    return AuthorProfile(prefers=chosen, **given)


def text(shipped, *prefers, genre="textbook-chapter", **changed):
    return card(profile(*prefers, **changed), genre, shipped)


def part(said, title):
    found = re.search(rf"^## {title}\n\n(.*?)(?=\n## |\Z)", said, re.MULTILINE | re.DOTALL)
    if found is None:
        return None
    if title.startswith(("Chapter", "Order")):
        return " > ".join(" ".join(each.split()) for each in found[1].split("- ")[1:])
    return " ".join(found[1].split())


def test_each_step_of_an_order_is_a_line_of_a_list(shipped):
    said = text(shipped, **orders("CS1"))
    assert "## Chapter order\n\n- Raise the need\n- Announce the route and keep to it\n" in said


def orders(chapter="", sections=(), genre="textbook-chapter"):
    return {"shapes": {genre: Order(chapter, tuple(sections))}}


def test_it_opens_with_its_title_and_the_order_of_precedence(shipped):
    said = text(shipped)
    assert said.startswith("# Author card: Rule and practice (textbook chapter)\n\n")
    assert "The writing standards and the genre come first, then the reader" in said


def test_it_forbids_the_words_of_its_method_as_labels(shipped):
    said = " ".join(text(shipped, never_say=("case", "rule", "practice")).split())
    assert '"case", "rule" and "practice" are not running labels' in said
    assert "the reader is not told how the text is built" in said
    assert "running labels" not in text(shipped)


def test_one_word_of_its_method_reads_as_one(shipped):
    assert '"case" is not a running label' in " ".join(text(shipped, never_say=("case",)).split())


def test_with_no_shape_the_order_is_the_genres(shipped):
    assert part(text(shipped), "Chapter order") == "Keep the genre's own order"


def test_a_shape_gives_the_order_in_words(shipped):
    assert part(text(shipped, **orders("CS1")), "Chapter order") == (
        "Raise the need > Announce the route and keep to it > Climb by repair > "
        "Show the fault that the repair creates > Close with a summary > "
        "Hand the work to the reader"
    )


def test_a_shape_inside_a_shape_is_told_as_a_section(shipped):
    said = text(shipped, **orders("CS4", ["SS2"]))
    assert "> Its sections >" in part(said, "Chapter order")
    assert part(said, "Order inside a section").startswith("State aims and serve each one >")
    assert text(shipped, **orders("CS4")) == said


@pytest.mark.parametrize("shape", [{}, orders("CS6", genre="thesis-chapter")])
def test_a_genre_that_fixes_its_ends_keeps_them(shipped, shape):
    said = part(text(shipped, genre="thesis-chapter", **shape), "Chapter order")
    assert said.startswith("The genre's four opening moves > ")
    assert said.endswith("> An answer to the opening's problem, and a concrete next question")


def test_what_the_fixed_ends_already_do_is_not_required_again(shipped):
    said = part(text(shipped, genre="thesis-chapter"), "Required by the genre")
    for name in ("Raise the need", "Answer the opening question", "Hand over to the next chapter"):
        assert name not in said
    assert "Admit what is left out" in said
    assert "Raise the need" in part(text(shipped), "Required by the genre")


def test_two_orders_of_a_section_say_when_each_is_used(shipped):
    said = text(shipped, **orders(sections=["SS1", "SS2"]))
    assert "\nUse it when a skill has to be trained.\n\n- State aims and serve each one\n" in said
    assert said.count("Use it when") == 2


def test_a_core_choice_has_its_place_note_and_check(shipped):
    core = Prefers("WE4", "section", True, "Use two oven readings.")
    assert part(text(shipped, core), "Core") == (
        "Each check is for you, before you finish a section. Do not write it in the text. "
        "- Section: set two look-alikes side by side, with a case in which only one applies. "
        "Use two oven readings. Check: the case that separates them is on the page."
    )


def test_the_other_choices_are_used_only_where_needed(shipped):
    other = Prefers("WE9", "anywhere", False, "Two lines at most.")
    said = part(text(shipped, other), "Use one only where the passage needs it")
    assert said == (
        "- Put the idea in ordinary words, then in symbols or a formal term. Two lines at most."
    )


def test_a_step_already_in_the_order_is_not_asked_for_twice(shipped):
    plain, noted = Prefers("CA8", "chapter", False, ""), Prefers("CA2", "chapter", False, "Early.")
    said = part(
        text(shipped, plain, noted, **orders("CS1")), "Use one only where the passage needs it"
    )
    assert said is None


def test_a_part_with_nothing_in_it_is_left_out(shipped):
    said = text(shipped)
    for title in ("Avoid", "Take care", "Ask the author, never invent", "Order inside a section"):
        assert f"## {title}" not in said
    assert "## Core" not in text(shipped, Prefers("WE9", "anywhere", False, ""))


def test_what_to_avoid_is_named(shipped):
    assert (
        part(text(shipped, avoids=(Avoids("WE10", ""),)), "Avoid")
        == "- Explain by something ordinary."
    )


def test_what_to_avoid_may_say_what_to_do_instead(shipped):
    avoids = (Avoids("WE10", "Stay with the numbers."),)
    assert part(text(shipped, avoids=avoids), "Avoid") == (
        "- Explain by something ordinary. Stay with the numbers."
    )


def test_an_order_of_ones_own_is_told_in_its_order(shipped):
    own = Order("", (), ("CA2", "EX1", "sections", "TH5"), ("SA3", "SA5"))
    said = text(shipped, shapes={"textbook-chapter": own})
    assert part(said, "Chapter order") == (
        "Raise the need > State aims and serve each one > Its sections > Answer the opening "
        "question"
    )
    assert part(said, "Order inside a section") == (
        "A concrete case before the rule > Gather the case into a rule"
    )


def test_a_note_on_a_step_stands_beside_it(shipped):
    noted = Prefers("CA5", "chapter", False, "With numbers.")
    core = Prefers("CA4", "chapter", True, "Slowly.")
    own = Order("", (), ("CA5", "CA4"), ())
    said = text(shipped, noted, core, shapes={"textbook-chapter": own})
    assert part(said, "Chapter order") == (
        "Principle, then the real system (with numbers) > Climb by repair"
    )
    assert "Slowly." in part(said, "Core")
    assert part(said, "Use one only where the passage needs it") is None


def test_the_genres_demands_that_the_profile_does_not_name(shipped):
    said = part(text(shipped, **orders("CS1")), "Required by the genre")
    assert "State aims and serve each one" in said
    assert "Hand the work to the reader" not in said
    assert "Admit what is left out" in said


def test_a_strained_standard_is_given_in_words(shipped):
    said = part(text(shipped, Prefers("CA3", "chapter", False, "")), "Take care")
    assert said == (
        '- Announce the route and keep to it, if it opens "this chapter discusses". '
        'The standard: Do not open on a generality ("in recent years", "this chapter discusses").'
    )


def test_a_standard_that_has_no_text_here_keeps_its_number(shipped):
    mine = shipped.techniques["WE9"]._replace(id="X-mine", strains=(entries.Strain("§1.1", ""),))
    held = shipped._replace(techniques={**shipped.techniques, "X-mine": mine})
    said = card(profile(Prefers("X-mine", "anywhere", False, "")), "textbook-chapter", held)
    assert "The standard: §1.1 of the writing standards." in part(said, "Take care")


def test_what_only_the_author_can_give_is_asked_for(shipped):
    said = part(
        text(shipped, Prefers("CA7", "chapter", False, ""), Prefers("WE15", "section", False, "")),
        "Ask the author, never invent",
    )
    assert "Take a position, with its limits: true material." in said
    assert "Give a rule of thumb its reason and its exception: standing." in said


def test_an_invented_case_has_to_look_invented(shipped):
    said = part(
        text(shipped, Prefers("WE10", "section", False, "")), "Ask the author, never invent"
    )
    assert said == "An invented case must be plainly invented, and no evidence rests on it."


def test_a_step_of_a_shape_counts_as_a_choice(shipped):
    said = text(shipped, **orders(sections=["SS1"]))
    assert "End on a verdict or an event: true material." in part(
        said, "Ask the author, never invent"
    )
    assert "End on a verdict or an event" in part(said, "Take care")


def test_a_genre_that_the_profile_does_not_suit_is_refused(shipped):
    with pytest.raises(UsageRefused, match="textbook chapter and thesis chapter"):
        text(shipped, genre="survey")


def test_a_card_holds_no_id_and_no_number_of_a_rule(shipped):
    every = [
        Prefers(each.id, "section", at < 5, "")
        for at, each in enumerate(shipped.techniques.values())
        if each.fit["textbook-chapter"] != "must not"
    ]
    said = text(shipped, *every, **orders("CS4", ["SS2"]))
    assert re.findall(r"\b[A-Z]{2}\d+\b|§\d|\bT\d+\b", said) == []
    assert max(len(line) for line in said.splitlines()) <= 80


def test_the_same_choices_give_the_same_card(shipped):
    assert text(shipped, **orders("CS4")) == text(shipped, **orders("CS4"))
