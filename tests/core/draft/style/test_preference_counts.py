import re
import shutil

import pytest

from chitragupta.core import config
from chitragupta.core.draft.style import _preference_counts as counts
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style._preference_counts import Counted, Key
from chitragupta.core.draft.style._preference_rules import PROTECTED
from tests.core.draft._chosen import chose, draft_file

VERY = "proselint.Very"
WORDY = "chitragupta.WordyPhrases"
NONWORDS = "proselint.Nonwords"
DASH = "chitragupta.DashOveruse"

pytestmark = pytest.mark.usefixtures("isolated_config")


def silence(match, rule=VERY):
    return Key("silence", rule, match, None)


def write(match, replacement, rule=NONWORDS):
    return Key("write", rule, match, replacement)


def proposed(*held):
    return [(c.key, c.count) for c in counts.recurring(counts.counted(), held)]


class TestAWord:
    def test_five_in_two_drafts_is_proposed(self):
        chose("dt/one", VERY, "very", 3)
        chose("two", VERY, "very", 2)
        assert proposed() == [(silence("very"), 5)]

    @pytest.mark.parametrize("split", [(2, 2), (5, 0)])
    def test_four_or_one_draft_is_not(self, split):
        chose("one", VERY, "very", split[0])
        chose("two", VERY, "very", split[1])
        assert proposed() == []

    def test_case_is_ignored(self):
        chose("one", VERY, "Very", 3)
        chose("two", VERY, "very", 2)
        assert proposed() == [(silence("very"), 5)]

    @pytest.mark.parametrize(("dismissals", "expected"), [(5, []), (6, [(silence("very"), 5)])])
    def test_a_fix_cancels_a_dismissal(self, dismissals, expected):
        chose("one", VERY, "very", dismissals - 1)
        chose("two", VERY, "very", 1)
        chose("two", VERY, "very", 1, replacement="")
        assert proposed() == expected

    def test_a_dismissal_cancels_a_fix(self):
        chose("one", NONWORDS, "irregardless", 4, replacement="regardless")
        chose("two", NONWORDS, "irregardless", 2, replacement="regardless")
        assert proposed() == [(write("irregardless", "regardless"), 6)]
        chose("two", NONWORDS, "irregardless", 2)
        assert proposed() == []

    @pytest.mark.parametrize(
        ("fixes", "expected"), [(6, []), (7, [(write("discomfiture", "discomfort"), 5)])]
    )
    def test_two_replacements_count_against_each_other(self, fixes, expected):
        chose("one", NONWORDS, "discomfiture", fixes - 1, replacement="discomfort")
        chose("two", NONWORDS, "discomfiture", 1, replacement="discomfort")
        chose("two", NONWORDS, "discomfiture", 2, replacement="discomfit")
        assert proposed() == expected

    def test_a_removal_is_proposed_for_writing(self):
        chose("one", WORDY, "clearly", 3, replacement="")
        chose("two", WORDY, "clearly", 3, replacement="")
        assert proposed() == [(write("clearly", "", WORDY), 6)]

    def test_the_agents_choices_are_not_counted(self):
        for draft in ("one", "two"):
            chose(draft, VERY, "very", 5, by="agent")
            chose(draft, NONWORDS, "irregardless", 5, replacement="regardless", by="agent")
        assert counts.counted() == {}

    def test_one_word_under_two_rules_is_two(self):
        chose("one", VERY, "very", 3)
        chose("two", "chitragupta.Qualifiers", "very", 3)
        assert proposed() == []


class TestWhatIsNeverProposed:
    @pytest.mark.parametrize(
        "rule", [*sorted(PROTECTED), "chitragupta.DefectMarkers", "chitragupta.DialectGB"]
    )
    def test_silence_for_a_rule_that_cannot_be_silenced(self, rule):
        for draft in ("one", "two"):
            for match in ("a", "b", "c"):
                chose(draft, rule, match, 5)
        assert proposed() == []

    def test_such_a_rules_fixes_can_be(self):
        for draft in ("one", "two"):
            chose(draft, "chitragupta.DefectMarkers", "clearly", 3, replacement="")
        assert proposed() == [(write("clearly", "", "chitragupta.DefectMarkers"), 6)]

    @pytest.mark.parametrize("rule", ["chitragupta.DialectGB", "chitragupta.DialectUS"])
    def test_a_dialect_rules_fixes(self, rule):
        for draft in ("one", "two"):
            chose(draft, rule, "color", 5, replacement="colour")
        assert proposed() == []

    def test_a_replacement_another_rule_reports(self):
        for draft in ("one", "two"):
            chose(draft, NONWORDS, "undoubtably", 5, replacement="undoubtedly")
        assert proposed() == []

    def test_its_fixes_still_count_against_the_words_silence(self):
        for draft in ("one", "two"):
            chose(draft, NONWORDS, "undoubtably", 3)
        chose("two", NONWORDS, "undoubtably", 2, replacement="undoubtedly")
        assert proposed() == []


class TestAWholeRule:
    def test_six_matches_in_two_drafts_propose_it(self):
        for number in range(6):
            chose(("one", "two")[number % 2], DASH, f"stretch {number}", 1)
        assert proposed() == [(silence(None, DASH), 6)]

    @pytest.mark.parametrize("times", [(3, 3), (4, 4)])
    def test_two_matches_do_not(self, times):
        for number, count in enumerate(times):
            chose(("one", "two")[number % 2], DASH, f"stretch {number}", count)
        assert proposed() == []

    def test_one_draft_does_not(self):
        for number in range(6):
            chose("one", DASH, f"stretch {number}", 1)
        assert proposed() == []

    def test_a_proposed_word_is_not_counted_for_it_again(self):
        for draft in ("one", "two"):
            chose(draft, DASH, "often", 3)
        for number in range(4):
            chose(("one", "two")[number % 2], DASH, f"stretch {number}", 1)
        assert proposed() == [(silence("often", DASH), 6)]
        chose("one", DASH, "stretch 4", 1)
        assert proposed() == [(silence("often", DASH), 6), (silence(None, DASH), 5)]

    def test_a_word_often_dismissed_in_one_draft_only_still_counts_for_it(self):
        chose("one", DASH, "often", 5)
        for number in range(2):
            chose("two", DASH, f"stretch {number}", 1)
        assert proposed() == [(silence(None, DASH), 7)]

    def test_nor_is_a_held_word(self):
        for number in range(5):
            chose(("one", "two")[number % 2], DASH, f"stretch {number}", 1)
        assert proposed(silence("stretch 0", DASH)) == []

    def test_a_word_fixed_as_often_as_dismissed_adds_nothing(self):
        for number in range(5):
            chose(("one", "two")[number % 2], DASH, f"stretch {number}", 1)
        chose("one", DASH, "undone", 1)
        chose("one", DASH, "undone", 3, replacement="")
        [found] = counts.recurring(counts.counted(), ())
        assert found.count == len(found.places) == 5


class TestHeld:
    def test_a_held_word_is_not_proposed(self):
        chose("one", VERY, "very", 3)
        chose("two", VERY, "very", 3)
        assert proposed(silence("very")) == []

    def test_a_held_rule_stops_itself_and_its_words_but_not_its_fixes(self):
        for draft in ("one", "two"):
            chose(draft, NONWORDS, "alright", 3)
            chose(draft, NONWORDS, "irregardless", 3, replacement="regardless")
            for match in ("a", "b", "c"):
                chose(draft, NONWORDS, match, 1)
        assert proposed(silence(None, NONWORDS)) == [(write("irregardless", "regardless"), 6)]


class TestTally:
    def test_a_word_below_the_threshold(self):
        chose("one", VERY, "very", 2)
        chose("one", VERY, "very", 1, replacement="")
        found = counts.tally(silence("very"), counts.counted(), ())
        assert (found.key, found.count, len(found.places)) == (silence("very"), 1, 2)

    def test_a_word_with_no_choice(self):
        assert counts.tally(silence("very"), {}, ()) == Counted(silence("very"), 0, [])

    def test_a_rule_is_counted_the_same_once_it_is_held(self):
        for number in range(3):
            chose("one", DASH, f"stretch {number}", 1)
        chose("one", VERY, "very", 1)
        rule, found = silence(None, DASH), counts.counted()
        assert counts.tally(rule, found, ()).count == 3
        assert counts.tally(rule, found, {rule}).count == 3
        assert counts.tally(rule, found, {rule, silence("stretch 0", DASH)}).count == 2


class TestPlaces:
    def test_newest_first_then_by_draft(self):
        chose("two", VERY, "very", 1, date="2026-12-02", reason="")
        chose("dt/one", VERY, "very", 1, date="2026-12-02")
        chose("dt/one", VERY, "very", 1, date="2026-12-03")
        places = counts.counted()[silence("very")].places
        assert places == [
            {"draft": "dt/one", "date": "2026-12-03", "sentence": "sentence 2.", "reason": "meant"},
            {"draft": "dt/one", "date": "2026-12-02", "sentence": "sentence 0.", "reason": "meant"},
            {"draft": "two", "date": "2026-12-02", "sentence": "sentence 0.", "reason": None},
        ]

    def test_of_a_replacement_are_its_own_fixes(self):
        chose("one", NONWORDS, "discomfiture", 1, replacement="discomfort")
        chose("two", NONWORDS, "discomfiture", 1, replacement="discomfit")
        chose("two", NONWORDS, "discomfiture", 1)
        [place] = counts.counted()[write("discomfiture", "discomfort")].places
        assert (place["draft"], place["reason"]) == ("one", None)

    def test_of_a_rule_are_its_words_newest_first(self):
        for number in range(3):
            chose("one", DASH, f"stretch {number}", 1, date=f"2026-12-0{number + 1}")
        found = counts.tally(silence(None, DASH), counts.counted(), ())
        assert [p["date"] for p in found.places] == ["2026-12-03", "2026-12-02", "2026-12-01"]


class TestWhichDossiers:
    def test_a_snapshots_copy_is_not_counted(self):
        chose("one", VERY, "very", 3)
        copy = config.DOSSIERS_DIR / "one" / "versions" / "20261201T000000Z" / "dossier"
        shutil.copytree(config.DOSSIERS_DIR / "one", copy)
        assert counts.counted()[silence("very")].count == 3

    @pytest.mark.parametrize("name", [dossier.STYLE_DISMISSED_MD, dossier.STYLE_FIXED_MD])
    def test_one_with_a_damaged_table_is_skipped(self, name):
        chose("bad", VERY, "very", 3)
        chose("good", VERY, "very", 1)
        (config.DOSSIERS_DIR / "bad" / name).write_bytes(b"| \xff |\n")
        assert counts.counted()[silence("very")].count == 1

    def test_one_whose_draft_is_gone_is_not_counted(self):
        chose("dt/gone", VERY, "very", 3)
        chose("kept", VERY, "very", 1)
        draft_file("dt/gone").unlink()
        assert counts.counted()[silence("very")].count == 1
        draft_file("dt/gone").with_suffix(".tex").touch()
        assert counts.counted()[silence("very")].count == 4


UNFIT = [
    "a\nb",
    "```\nb",
    "a\u2028b",
    "a\x07b",
    "x" * 201,
]


class TestARowOutsideTheBound:
    @pytest.mark.parametrize("text", UNFIT)
    @pytest.mark.parametrize("field", ["rule", "match", "replacement"])
    def test_a_fix_is_left_out(self, field, text):
        parts = {"rule": NONWORDS, "match": "irregardless", "replacement": "regardless"}
        for draft in ("one", "two"):
            chose(draft, **{**parts, field: text}, times=5)
        assert counts.counted() == {}

    @pytest.mark.parametrize("text", ["", *UNFIT])
    def test_a_dismissal_is_left_out(self, text):
        chose("one", VERY, text, 5)
        assert counts.counted() == {}

    def test_one_that_case_folding_takes_past_the_bound_is_left_out(self):
        chose("one", VERY, "ß" * 101, 1)
        assert counts.counted() == {}

    def test_one_of_200_characters_is_counted(self):
        chose("one", NONWORDS, "x" * 200, 1, replacement="y" * 200)
        assert counts.counted()[write("x" * 200, "y" * 200)].count == 1


class TestOrderAndIds:
    def test_largest_first_then_by_id(self):
        for draft in ("one", "two"):
            chose(draft, VERY, "very", 3)
            chose(draft, NONWORDS, "alright", 4)
            chose(draft, WORDY, "clearly", 3, replacement="")
        tied = sorted([silence("very"), write("clearly", "", WORDY)], key=counts.id_of)
        assert proposed() == [(silence("alright", NONWORDS), 8), *((key, 6) for key in tied)]

    def test_an_id_is_kept_between_runs(self):
        assert counts.id_of(silence("very")) == "p7adf710"

    def test_ids_differ_by_every_part(self):
        keys = [
            silence("very"),
            silence(None),
            silence(""),
            silence("very", NONWORDS),
            write("very", "", VERY),
            write("very", "quite", VERY),
        ]
        ids = {counts.id_of(key) for key in keys}
        assert len(ids) == len(keys)
        assert all(re.fullmatch(r"p[0-9a-f]{7}", ident) for ident in ids)
