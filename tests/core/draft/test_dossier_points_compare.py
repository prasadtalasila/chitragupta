from pathlib import Path

import pytest

from chitragupta.core.draft.dossier._points import parse
from chitragupta.core.draft.dossier._points_compare import compare, question_id


def points(*sections):
    text = "".join(
        f"## {name}\n\n" + "".join(f"**Point:** {point}\n\n" for point in held)
        for name, held in sections
    )
    return parse(Path("a.md"), text)


def diff(old, new, settled=None):
    return compare(old, new, settled or {})


def texts(found):
    return [getattr(one, "now", one).text for one in found]


def test_an_unchanged_skeleton_is_all_kept():
    old = points(("A", ["one", "two"]), ("B", ["three"]))
    found = diff(old, old)
    assert texts(found.kept) == ["one", "two", "three"]
    assert (found.moved, found.cut, found.new, found.uncertain, found.support_changed) == (
        ((),) * 5
    )


def test_case_spacing_and_markup_are_folded():
    found = diff(points(("A", ["One *two*  three"])), points(("A", ["one **two** three"])))
    assert texts(found.kept) == ["one **two** three"]


def test_a_changed_symbol_is_not_markup():
    old = points(("A", ["set $\\alpha$"]))
    assert len(diff(old, points(("A", ["set $\\beta$"]))).uncertain) == 1


def test_the_same_text_in_another_section_is_moved():
    old = points(("A", ["one", "two"]), ("B", ["three"]))
    found = diff(old, points(("A", ["one"]), ("B", ["three", "two"])))
    assert texts(found.kept) == ["one", "three"]
    assert [(p.was.section, p.now.section) for p in found.moved] == [("A", "B")]


def test_a_changed_order_in_a_section_is_moved():
    old = points(("A", ["one", "two", "three", "four"]))
    found = diff(old, points(("A", ["four", "one", "two", "three"])))
    assert texts(found.moved) == ["four"]
    assert texts(found.kept) == ["one", "two", "three"]


def test_reordered_sections_move_nothing():
    old = points(("A", ["one"]), ("B", ["two"]))
    assert diff(old, points(("B", ["two"]), ("A", ["one"]))).moved == ()


def test_a_renamed_heading_moves_none_of_its_points():
    old = points(("A", ["one", "two"]), ("B", ["three"]))
    found = diff(old, points(("New name", ["one", "two"]), ("B", ["three"])))
    assert (found.moved, len(found.kept)) == ((), 3)


def test_a_point_reworded_under_a_renamed_heading_is_uncertain_and_never_a_silent_cut():
    old = points(("A", ["twins need standards"]), ("B", ["three"]))
    found = diff(old, points(("New name", ["twins do need standards"]), ("B", ["three"])))
    assert (len(found.uncertain), found.cut) == (1, ())


def test_two_identical_points_are_matched_one_to_one():
    old = points(("A", ["same", "same"]), ("B", ["other"]))
    found = diff(old, points(("A", ["same"]), ("B", ["other"])))
    assert (len(found.kept), len(found.cut), found.moved) == (2, 1, ())
    both = diff(old, points(("A", ["same"]), ("B", ["other", "same"])))
    assert (len(both.kept), len(both.moved), both.cut) == (2, 1, ())


def test_an_entry_of_the_same_kind_is_matched_first():
    old = parse(Path("a.md"), "**Gap:** same\n\n**Point:** same\n")
    new = parse(Path("a.md"), "**Point:** same\n\n**Gap:** same\n")
    pairs = [*diff(old, new).kept, *diff(old, new).moved]
    assert all(pair.was.kind == pair.now.kind for pair in pairs)
    only = diff(old, parse(Path("a.md"), "**Point:** same\n\n**Table idea:** same\n"))
    assert (len(only.kept) + len(only.moved), only.cut) == (2, ())


def test_a_cut_beside_a_new_point_is_uncertain():
    old = points(("A", ["one", "two"]))
    found = diff(old, points(("A", ["one", "utterly different"])))
    (asked,) = found.uncertain
    assert (asked.was.text, asked.now.text) == ("two", "utterly different")
    assert asked.id == question_id(asked.was, asked.now)
    assert (found.cut, found.new) == ((), ())


def test_a_cut_alone_is_a_cut():
    old = points(("A", ["one", "two"]), ("B", ["three"]))
    found = diff(old, points(("A", ["one"]), ("B", ["three", "four"])))
    assert (texts(found.cut), texts(found.new), found.uncertain) == (["two"], ["four"], ())


def test_a_settled_pair_is_kept_or_cut():
    old, new = points(("A", ["one", "two"])), points(("A", ["one", "too"]))
    (asked,) = diff(old, new).uncertain
    same = diff(old, new, {asked.id: "same"})
    assert (texts(same.kept), same.cut, same.new) == (["one", "too"], (), ())
    cut = diff(old, new, {asked.id: "cut"})
    assert (texts(cut.kept), texts(cut.cut), texts(cut.new)) == (["one"], ["two"], ["too"])
    assert same.uncertain == cut.uncertain == ()


def test_an_answer_stops_applying_when_either_text_changes():
    old, new = points(("A", ["one"])), points(("A", ["won"]))
    (asked,) = diff(old, new).uncertain
    assert len(diff(old, points(("A", ["wun"])), {asked.id: "same"}).uncertain) == 1


def test_similarity_only_orders_the_pairs():
    old = points(("A", ["the cat sat", "standards have levels"]))
    new = points(("A", ["standards do have levels", "zzz"]))
    asked = {pair.was.text: pair.now.text for pair in diff(old, new).uncertain}
    assert asked == {
        "standards have levels": "standards do have levels",
        "the cat sat": "zzz",
    }


def test_every_missing_point_is_asked_about_when_there_are_fewer_new_ones():
    old = points(("A", ["first point", "second point", "third"]))
    found = diff(old, points(("A", ["first and second point"])))
    assert [pair.was.text for pair in found.uncertain] == ["first point", "second point", "third"]
    merged = {pair.id: "same" for pair in found.uncertain[:2]} | {found.uncertain[2].id: "cut"}
    after = diff(old, points(("A", ["first and second point"])), merged)
    assert (len(after.kept), texts(after.cut), after.new) == (2, ["third"], ())


def test_a_changed_support_or_citekey_is_reported_on_a_kept_and_a_moved_point():
    old = parse(Path("a.md"), "## A\n\n**Point:** a\nx\n\n**Point:** b\ny\n\n## B\n\n**Gap:** g\n")
    new = parse(Path("a.md"), "## A\n\n**Point:** a\nX\n\n## B\n\n**Gap:** g\n\n**Point:** b\nz\n")
    found = diff(old, new)
    assert [pair.now.text for pair in found.support_changed] == ["b"]


def test_the_writers_notes_are_never_compared():
    old = parse(
        Path("a.md"),
        "## A\n\n**Serves:** Objective 1\n\n**Not grounded:** c\n\n**Unused pick:** p\n\n**Point:** a\n",
    )
    found = diff(old, parse(Path("a.md"), "## A\n\n**Point:** a\n\n**Point:** c\n"))
    assert (found.cut, found.uncertain, texts(found.new)) == ((), (), ["c"])


LEVELS = "Interoperability has levels, and each level fails in its own way."


@pytest.mark.parametrize(
    "was, now",
    [
        ("A stale twin must say that it is stale.", "A twin that is stale says so on every read."),
        (
            "Following the framework does not show that a twin's results can be trusted.",
            "The framework does not cover whether a twin's results are correct.",
        ),
        (
            "Translating between two description formats can lose information.",
            "Translating between them can lose a distinction without causing an error.",
        ),
        ("DTs drift.", "The DTs drift."),
    ],
)
def test_a_point_moved_and_reworded_is_uncertain(was, now):
    old = points(("A", [was, "kept"]), ("B", ["three"]))
    found = diff(old, points(("A", ["kept"]), ("B", ["three", now])))
    ((asked,), cut, new) = found.uncertain, found.cut, found.new
    assert (asked.was.text, asked.now.text, cut, new) == (was, now, (), ())
    settled = diff(old, points(("A", ["kept"]), ("B", ["three", now])), {asked.id: "cut"})
    assert (texts(settled.cut), texts(settled.new)) == ([was], [now])


@pytest.mark.parametrize(
    "was, now",
    [
        (LEVELS, "Start from the exchanges your twin needs, not from a list of standards."),
        ("A packaged model can be shared.", "The framework leaves the technology to you."),
        ("A standard has a status and a version.", "No single standard covers digital twins."),
    ],
)
def test_an_unrelated_point_in_another_section_is_not_asked_about(was, now):
    old = points(("A", [was, "kept"]), ("B", ["three"]))
    found = diff(old, points(("A", ["kept"]), ("B", ["three", now])))
    assert (found.uncertain, texts(found.cut), texts(found.new)) == ((), [was], [now])


def test_the_likely_rewording_elsewhere_is_asked_about_before_an_unlike_one_in_the_section():
    old = points(("A", [LEVELS, "kept"]), ("B", ["three"]))
    now = "Each level of interoperability fails its own way."
    found = diff(old, points(("A", ["kept", "zzz"]), ("B", ["three", now])))
    assert [pair.now.text for pair in found.uncertain] == [now]
    assert texts(found.new) == ["zzz"]


@pytest.mark.parametrize(
    "support, asked", [("Two of the forty readings differ.", 1), ("[@a_b]", 0)]
)
def test_the_same_supporting_sentence_makes_two_points_alike(support, asked):
    kept = "## A\n\n**Gap:** h\n\n{}## B\n\n**Gap:** g\n\n{}"
    old = parse(Path("a.md"), kept.format(f"**Point:** xxxx\n{support}\n\n", ""))
    new = parse(Path("a.md"), kept.format("", f"**Point:** yyyy\n{support}\n"))
    assert len(diff(old, new).uncertain) == asked


@pytest.mark.parametrize(
    "new",
    [
        "**Gap:** kept\nA shadow is not a twin.\n",
        "**Gap:** kept\n\n**Not grounded:** A shadow is *not* a twin.\n",
        "**Gap:** kept\n\n## Before You Start\n\nMind that a shadow is not a twin.\n",
    ],
    ids=["swallowed", "a note", "background"],
)
def test_a_point_whose_words_are_still_in_the_file_is_asked_about(new):
    old = parse(Path("a.md"), "**Gap:** kept\n\n**Point:** A shadow is not a twin.\n")
    parsed = parse(Path("a.md"), new)
    (asked,) = diff(old, parsed).uncertain
    assert diff(old, parsed).cut == ()
    assert texts(diff(old, parsed, {asked.id: "cut"}).cut) == ["A shadow is not a twin."]
    assert diff(old, parsed, {asked.id: "same"}).cut == ()


def test_a_point_in_an_unparsed_paragraph_is_no_cut():
    old = parse(Path("a.md"), "**Gap:** kept\n\n**Point:** A shadow is not a twin.\n")
    new = parse(Path("a.md"), "**Gap:** kept\n\n- A shadow is not a twin.\n")
    assert (diff(old, new).cut, len(new.unparsed)) == ((), 1)
