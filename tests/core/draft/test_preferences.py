import json

import pytest

from chitragupta.core import _file_lock, config
from chitragupta.core.draft import _preference_store as store
from chitragupta.core.draft import preferences
from chitragupta.core.draft.preferences import (
    build_preferences_accept,
    build_preferences_decline,
    build_preferences_list,
    build_preferences_remove,
)
from chitragupta.core.refusals import Conflict, NotFound
from tests.conftest import write_preferences
from tests.core.draft._chosen import chose
from tests.fixed_day import DAY, fix_day

VERY = "proselint.Very"
JUST = "chitragupta.Just"
LIGHT = "chitragupta.LightVerbs"
DEFECT = "chitragupta.DefectMarkers"
DASH = "chitragupta.DashOveruse"
DASH_PHRASE = "more than one pair of dashes in a sentence"
SOUND = {
    "id": "p7adf710",
    "kind": "silence",
    "rule": VERY,
    "match": "very",
    "date": "2026-12-23",
    "count": 7,
    "drafts": 3,
}
WRITES = {**SOUND, "kind": "write", "replacement": "quite"}

pytestmark = pytest.mark.usefixtures("isolated_config")


def without(entry, *names):
    return {name: value for name, value in entry.items() if name not in names}


def holding(*entries, declined=()):
    write_preferences(json.dumps({"v": 1, "preferences": entries, "declined": declined}))


def saved():
    return json.loads(config.PREFERENCES_PATH.read_text("utf-8"))


def says(rows):
    return [row["says"] for row in rows]


def very_seven_times():
    for draft, times in (("dt/one", 3), ("two", 2), ("three", 2)):
        chose(draft, VERY, "Very", times)


def dashes(times=6, start=0):
    for number in range(start, start + times):
        chose(("one", "two")[number % 2], DASH, f"stretch {number}", 1)


def only_proposal():
    [row] = build_preferences_list()["proposals"]
    return row


def accept_only():
    return build_preferences_accept(only_proposal()["id"])


class TestList:
    def test_nothing_with_no_evidence_and_no_file(self):
        payload = build_preferences_list()
        assert (payload["proposals"], payload["preferences"]) == ([], [])
        assert not config.PREFERENCES_PATH.exists()

    def test_a_proposal_carries_its_parts_and_its_places(self):
        very_seven_times()
        row = only_proposal()
        assert without(row, "places") == {
            "id": "p7adf710",
            "kind": "silence",
            "rule": VERY,
            "match": "very",
            "replacement": None,
            "count": 7,
            "drafts": 3,
            "says": "You dismissed “very” 7 times in 3 drafts.",
            "asks": "Stop reporting “very”?",
            "done": "“very” is no longer reported.",
        }
        assert len(row["places"]) == 7
        assert row["places"][0]["draft"] == "dt/one"

    def test_it_says_how_many_choices_were_made_and_counts_the_net(self):
        for draft in ("one", "two"):
            chose(draft, VERY, "very", 3)
        chose("one", VERY, "very", 1, replacement="")
        row = only_proposal()
        assert row["says"] == "You dismissed “very” 6 times in 2 drafts."
        assert (row["count"], len(row["places"])) == (5, 6)

    @pytest.mark.parametrize(
        ("rule", "match", "replacement", "said"),
        [
            (LIGHT, "make a decision", "decide", "You fixed “make a decision” → “decide” 6 times"),
            (DEFECT, "clearly", "", "You removed “clearly” 6 times"),
        ],
    )
    def test_so_does_a_fix(self, rule, match, replacement, said):
        for draft in ("one", "two"):
            chose(draft, rule, match, 3, replacement=replacement)
        chose("one", rule, match, 1)
        row = only_proposal()
        assert row["says"] == f"{said} in 2 drafts."
        assert row["count"] == 5

    def test_so_does_a_whole_rule(self):
        dashes()
        chose("one", DASH, "stretch 0", 1)
        chose("one", DASH, "stretch 0", 1, replacement="")
        row = only_proposal()
        assert row["says"].startswith("You dismissed 7 findings about ")
        assert row["count"] == 6

    def test_five_in_one_draft_are_not_proposed(self):
        chose("one", VERY, "very", 5)
        assert build_preferences_list()["proposals"] == []


class TestWords:
    def test_a_whole_rule(self):
        dashes()
        row = only_proposal()
        assert (row["match"], row["replacement"]) == (None, None)
        assert (row["says"], row["asks"], row["done"]) == (
            f"You dismissed 6 findings about {DASH_PHRASE} in 2 drafts.",
            f"Stop reporting {DASH_PHRASE}?",
            f"No longer reported: {DASH_PHRASE}.",
        )
        assert says(accept_only()["preferences"]) == [f"Not reported: {DASH_PHRASE}"]

    def test_a_replacement(self):
        for draft in ("one", "two"):
            chose(draft, LIGHT, "make a decision", 3, replacement="decide")
        row = only_proposal()
        assert (row["kind"], row["replacement"]) == ("write", "decide")
        assert (row["says"], row["asks"], row["done"]) == (
            "You fixed “make a decision” → “decide” 6 times in 2 drafts.",
            "Tell the skills to write “decide”?",
            "The skills will write “decide”.",
        )
        assert says(accept_only()["preferences"]) == ["Write “decide”, not “make a decision”"]

    def test_a_removal(self):
        for draft in ("one", "two"):
            chose(draft, DEFECT, "clearly", 3, replacement="")
        row = only_proposal()
        assert (row["kind"], row["replacement"]) == ("write", "")
        assert (row["says"], row["asks"], row["done"]) == (
            "You removed “clearly” 6 times in 2 drafts.",
            "Tell the skills to leave out “clearly”?",
            "The skills will leave out “clearly”.",
        )
        assert says(accept_only()["preferences"]) == ["Leave out “clearly”"]

    def test_a_silenced_word(self):
        very_seven_times()
        assert says(accept_only()["preferences"]) == ["Not reported: “very”"]

    @pytest.mark.parametrize("rule", ["proselint.Gone", "chitragupta.Prove"])
    @pytest.mark.parametrize("silence", [SOUND, without(SOUND, "match")])
    def test_a_silence_for_a_rule_that_is_always_reported_says_so(self, rule, silence):
        holding({**silence, "rule": rule}, SOUND, {**WRITES, "rule": rule})
        rows = build_preferences_list()["preferences"]
        assert says(rows) == [
            f"No effect: {rule} is always reported",
            "Not reported: “very”",
            "Write “quite”, not “very”",
        ]
        assert [row["applies"] for row in rows] == [False, True, True]


class TestAccept:
    def test_it_writes_the_file_and_the_payload(self, monkeypatch):
        fix_day(monkeypatch, preferences)
        very_seven_times()
        payload = accept_only()
        assert saved() == {
            "v": 1,
            "preferences": [{**SOUND, "date": DAY}],
            "declined": [],
        }
        assert payload["proposals"] == []
        assert without(payload["preferences"][0], "says") == {
            **SOUND,
            "date": DAY,
            "replacement": None,
            "applies": True,
        }

    def test_it_keeps_how_many_choices_were_made_not_the_net(self):
        for draft in ("one", "two"):
            chose(draft, VERY, "very", 3)
        chose("one", VERY, "very", 1, replacement="")
        assert only_proposal()["count"] == 5
        [row] = accept_only()["preferences"]
        assert (row["count"], saved()["preferences"][0]["count"]) == (6, 6)
        build_preferences_remove(row["id"])
        assert [each["count"] for each in saved()["declined"]] == [5]

    def test_a_whole_rule_has_no_match_in_the_file(self):
        dashes()
        accept_only()
        [entry] = saved()["preferences"]
        assert not {"match", "replacement"} & entry.keys()

    @pytest.mark.parametrize("replacement", ["quite", ""])
    def test_a_fix_keeps_its_replacement_in_the_file(self, replacement):
        for draft in ("one", "two"):
            chose(draft, DEFECT, "clearly", 3, replacement=replacement)
        accept_only()
        [entry] = saved()["preferences"]
        assert (entry["match"], entry["replacement"]) == ("clearly", replacement)
        assert build_preferences_list()["proposals"] == []

    def test_two_in_a_row_keep_both(self):
        very_seven_times()
        for draft in ("one", "two"):
            chose(draft, JUST, "just", 3)
        first, second = build_preferences_list()["proposals"]
        build_preferences_accept(first["id"])
        payload = build_preferences_accept(second["id"])
        assert [row["id"] for row in payload["preferences"]] == [first["id"], second["id"]]

    def test_an_id_that_is_not_proposed_is_not_found(self):
        very_seven_times()
        accept_only()
        before = config.PREFERENCES_PATH.read_bytes()
        for ident in ("p0000000", "p7adf710"):
            with pytest.raises(NotFound, match=f"^There is no proposal {ident}\\.$"):
                build_preferences_accept(ident)
        assert config.PREFERENCES_PATH.read_bytes() == before

    def test_it_replaces_the_one_held_for_the_same_rule_and_word(self):
        same = {**WRITES, "id": "p1", "match": "Very"}
        other_rule = {**WRITES, "id": "p2", "rule": JUST}
        other_word = {**WRITES, "id": "p3", "match": "quite"}
        holding(same, other_rule, other_word)
        very_seven_times()
        payload = accept_only()
        assert [row["id"] for row in payload["preferences"]] == ["p2", "p3", "p7adf710"]

    def test_a_whole_rule_keeps_the_preferences_for_its_words(self):
        word = {**SOUND, "id": "p1", "rule": DASH, "match": "stretch 9"}
        fix = {**word, "id": "p2", "kind": "write", "replacement": "x"}
        other = {**SOUND, "id": "p3"}
        holding(word, fix, other)
        dashes()
        kept = [row["id"] for row in accept_only()["preferences"]]
        assert kept == ["p1", "p2", "p3", saved()["preferences"][-1]["id"]]

    def test_taking_a_whole_rule_back_leaves_what_was_there_before_it(self):
        for draft in ("one", "two"):
            chose(draft, DASH, "often", 3)
        before = accept_only()["preferences"]
        dashes()
        [_, rule] = accept_only()["preferences"]
        payload = build_preferences_remove(rule["id"])
        assert (payload["preferences"], payload["proposals"]) == (before, [])

    def test_it_forgets_that_it_was_declined(self):
        very_seven_times()
        holding(
            declined=[
                {"id": "p7adf710", "date": "2026-12-01", "count": 2},
                {"id": "p1", "date": "2026-12-01", "count": 5},
            ]
        )
        accept_only()
        assert [each["id"] for each in saved()["declined"]] == ["p1"]


class TestDecline:
    def test_it_returns_after_five_more(self, monkeypatch):
        fix_day(monkeypatch, preferences)
        very_seven_times()
        payload = build_preferences_decline("p7adf710")
        assert (payload["proposals"], payload["preferences"]) == ([], [])
        assert saved()["declined"] == [{"id": "p7adf710", "date": DAY, "count": 7}]
        chose("two", VERY, "very", 4)
        assert build_preferences_list()["proposals"] == []
        chose("two", VERY, "very", 1)
        assert only_proposal()["count"] == 12
        build_preferences_decline("p7adf710")
        assert [each["count"] for each in saved()["declined"]] == [12]

    def test_a_whole_rule_returns_after_five_more(self):
        dashes()
        build_preferences_decline(only_proposal()["id"])
        dashes(4, start=6)
        assert build_preferences_list()["proposals"] == []
        dashes(1, start=10)
        assert only_proposal()["count"] == 11

    def test_an_id_that_is_not_proposed_is_not_found(self):
        with pytest.raises(NotFound, match=r"^There is no proposal p0000000\.$"):
            build_preferences_decline("p0000000")
        assert not config.PREFERENCES_PATH.exists()


class TestRemove:
    def test_a_word_is_not_proposed_again_until_five_more(self):
        very_seven_times()
        accept_only()
        chose("two", VERY, "very", 1)
        payload = build_preferences_remove("p7adf710")
        assert (payload["proposals"], payload["preferences"]) == ([], [])
        assert [each["count"] for each in saved()["declined"]] == [8]
        chose("two", VERY, "very", 4)
        assert build_preferences_list()["proposals"] == []
        chose("two", VERY, "very", 1)
        assert only_proposal()["count"] == 13

    def test_nor_is_a_whole_rule(self):
        dashes()
        ident = accept_only()["preferences"][0]["id"]
        assert build_preferences_remove(ident)["proposals"] == []
        assert [each["count"] for each in saved()["declined"]] == [6]
        dashes(5, start=6)
        assert only_proposal()["count"] == 11

    def test_a_net_count_below_none_is_recorded_as_none(self):
        holding(SOUND, declined=[{"id": "p7adf710", "date": "2026-12-01", "count": 9}])
        chose("one", VERY, "very", 1)
        chose("one", VERY, "very", 3, replacement="")
        build_preferences_remove("p7adf710")
        assert [each["count"] for each in saved()["declined"]] == [0]

    def test_the_others_stay(self):
        holding(SOUND, {**WRITES, "id": "p1"})
        payload = build_preferences_remove("p7adf710")
        assert [row["id"] for row in payload["preferences"]] == ["p1"]

    def test_one_that_is_not_held_is_not_found(self):
        very_seven_times()
        with pytest.raises(NotFound, match=r"^There is no preference p7adf710\.$"):
            build_preferences_remove("p7adf710")
        assert not config.PREFERENCES_PATH.exists()


class TestWording:
    def test_only_the_lines_a_skill_follows(self):
        removal = {**without(WRITES, "replacement"), "id": "p2", "match": "clearly"}
        holding(SOUND, WRITES, removal)
        assert preferences.wording() == ["Write “quite”, not “very”", "Leave out “clearly”"]

    def test_none_without_a_file(self):
        assert preferences.wording() == []


def every_call():
    return (
        build_preferences_list,
        preferences.wording,
        lambda: build_preferences_accept("p7adf710"),
        lambda: build_preferences_decline("p7adf710"),
        lambda: build_preferences_remove("p7adf710"),
    )


def file_of(preference=None, declined=None, **changed):
    kept = {
        "v": 1,
        "preferences": [] if preference is None else [preference],
        "declined": [] if declined is None else [declined],
    }
    return json.dumps({**kept, **changed})


DECLINED = {"id": "p1", "date": "2026-12-01", "count": 5}
UNFIT = ["a\nb", "```\nb", "a\u2028b", "a\x07b", "x" * 201]
DAMAGED = [
    *(
        file_of({**WRITES, name: text})
        for name in ("id", "rule", "match", "replacement")
        for text in UNFIT
    ),
    *(file_of({**WRITES, name: ""}) for name in ("id", "rule", "match")),
    *(file_of({**SOUND, "match": text}) for text in UNFIT),
    *(file_of(None, {**DECLINED, "id": text}) for text in ("", *UNFIT)),
    "not json",
    "[]",
    "{}",
    '{"v": 1, "preferences": []}',
    '{"v": 1, "declined": []}',
    file_of(v="1"),
    file_of(v=0),
    file_of(v=True),
    file_of(preferences={}),
    file_of(declined=1),
    file_of([]),
    *(file_of(without(SOUND, name)) for name in ("id", "kind", "rule", "date", "count", "drafts")),
    file_of({**SOUND, "kind": "hide"}),
    file_of({**SOUND, "kind": ["silence"]}),
    file_of({**SOUND, "rule": 1}),
    file_of({**SOUND, "count": "7"}),
    file_of({**SOUND, "count": True}),
    file_of({**SOUND, "match": None}),
    file_of({**WRITES, "replacement": 1}),
    file_of(without(WRITES, "match")),
    file_of(declined=[7]),
    file_of(None, without(DECLINED, "count")),
    file_of(None, {**DECLINED, "date": 1}),
]


class TestTheFile:
    def test_the_sound_entries_the_damaged_ones_are_made_from_are_read(self):
        write_preferences(file_of(SOUND, DECLINED))
        assert store.read() == ([SOUND], [DECLINED])

    @pytest.mark.parametrize("replacement", ["", "x" * 200])
    def test_an_entry_at_the_bounds_is_sound(self, replacement):
        entry = {**WRITES, "match": "y" * 200, "replacement": replacement}
        write_preferences(file_of(entry))
        assert store.read() == ([entry], [])

    @pytest.mark.parametrize("text", DAMAGED)
    def test_a_damaged_one_is_refused_and_left_alone(self, text):
        very_seven_times()
        write_preferences(text)
        for call in every_call():
            with pytest.raises(store.Unreadable) as refused:
                call()
            assert str(refused.value) == (
                f"{config.PREFERENCES_PATH} is damaged and cannot be read. Delete it or restore "
                "it from a backup; nothing was changed."
            )
        assert config.PREFERENCES_PATH.read_text("utf-8") == text

    def test_bytes_that_are_not_text_are_damage(self):
        write_preferences("")
        config.PREFERENCES_PATH.write_bytes(b"\xff")
        with pytest.raises(store.Unreadable):
            build_preferences_list()

    def test_one_from_a_later_version_is_refused_and_left_alone(self):
        very_seven_times()
        text = '{"v": 2, "other": 1}'
        write_preferences(text)
        for call in every_call():
            with pytest.raises(store.Unreadable) as refused:
                call()
            assert str(refused.value) == (
                f"{config.PREFERENCES_PATH} was written by a later version of chitragupta. "
                "Update chitragupta to read it."
            )
        assert config.PREFERENCES_PATH.read_text("utf-8") == text

    def test_a_reader_may_catch_it_as_a_value_error(self):
        write_preferences("not json")
        with pytest.raises(ValueError, match="damaged"):
            store.read()

    def test_a_second_writer_is_refused_and_writes_nothing(self):
        very_seven_times()
        with _file_lock.held(config.STYLE_DIR / ".preferences.lock"):
            for call in every_call()[2:]:
                with pytest.raises(
                    Conflict,
                    match=r"^Another change to the preferences is under way\. "
                    r"Try again in a moment\.$",
                ):
                    call()
            assert len(build_preferences_list()["proposals"]) == 1
        assert not config.PREFERENCES_PATH.exists()

    def test_a_change_keeps_what_else_it_holds(self):
        holding({**SOUND, "note": "kept"}, declined=[DECLINED])
        store.change(lambda held, declined: (held, declined))
        assert saved()["preferences"][0]["note"] == "kept"
        assert saved()["declined"] == [DECLINED]
