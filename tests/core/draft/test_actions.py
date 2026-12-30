import json
import os

import pytest

from chitragupta.core import _file_lock, config, results
from chitragupta.core.draft import _versioned_json, actions
from chitragupta.core.draft.actions import (
    BUILT_IN,
    action_of,
    build_actions_delete,
    build_actions_list,
    build_actions_save,
)
from chitragupta.core.refusals import Conflict, EnvironmentRefused, NotFound, UsageRefused

IDS = ["tighten", "clarify", "ground"]


@pytest.fixture(autouse=True)
def _project(isolated_config):
    return isolated_config


def _ids(payload):
    return [row["id"] for row in payload["actions"]]


def test_the_three_built_in_ones_come_first_with_no_file():
    payload = build_actions_list()
    assert _ids(payload) == IDS
    assert [(r["label"], r["built_in"], r["changed"]) for r in payload["actions"]] == [
        ("Tighten", True, False),
        ("Clarify", True, False),
        ("Add citation", True, False),
    ]
    assert payload["actions"][0]["instruction"] == "Say the same in fewer words."
    said = "Make this clear to this draft's reader, in words they know."
    assert payload["actions"][1]["instruction"] == said
    assert BUILT_IN["ground"][0] == "Add citation"
    assert not config.ACTIONS_PATH.exists()


def test_a_saved_one_follows_the_built_in_ones_and_is_kept_in_the_file():
    payload = build_actions_save("Plain  words", instruction="  Use plain words.  ")
    assert _ids(payload) == [*IDS, "Plain words"]
    row = payload["actions"][-1]
    assert (row["label"], row["instruction"], row["built_in"], row["changed"]) == (
        "Plain words",
        "Use plain words.",
        False,
        False,
    )
    assert json.loads(config.ACTIONS_PATH.read_text("utf-8")) == {
        "v": 1,
        "actions": [{"name": "Plain words", "instruction": "Use plain words."}],
    }
    assert _ids(build_actions_list()) == [*IDS, "Plain words"]


def test_saving_under_a_name_that_matches_but_for_case_and_spacing_changes_it():
    build_actions_save("Plain words", instruction="One.")
    payload = build_actions_save("  PLAIN\tWORDS ", instruction="Two.")
    assert [(r["id"], r["instruction"]) for r in payload["actions"][3:]] == [
        ("Plain words", "Two.")
    ]


def test_saving_under_a_built_in_id_or_label_changes_that_one_and_keeps_its_id_and_label():
    build_actions_save("tighten", instruction="Cut it by half.")
    payload = build_actions_save("GROUND  IT", instruction="Cite it.")
    assert _ids(payload) == IDS
    assert [(r["label"], r["instruction"], r["changed"]) for r in payload["actions"]] == [
        ("Tighten", "Cut it by half.", True),
        ("Clarify", BUILT_IN["clarify"][1], False),
        ("Add citation", "Cite it.", True),
    ]


def test_saving_a_built_in_with_its_own_words_restores_it():
    build_actions_save("tighten", instruction="Cut it by half.")
    payload = build_actions_save("Tighten", instruction=BUILT_IN["tighten"][1])
    assert payload["actions"][0]["changed"] is False
    assert json.loads(config.ACTIONS_PATH.read_text("utf-8"))["actions"] == []


def test_deleting_a_changed_built_in_restores_it_and_deleting_a_saved_one_removes_it():
    build_actions_save("clarify", instruction="Be clear.")
    build_actions_save("Mine", instruction="Mine.")
    assert _ids(build_actions_delete("CLARIFY")) == [*IDS, "Mine"]
    assert build_actions_list()["actions"][1]["changed"] is False
    assert _ids(build_actions_delete(" mine ")) == IDS


def test_deleting_one_that_is_not_there_is_not_found_even_a_built_in_never_changed():
    for name in ("nothing", "tighten"):
        with pytest.raises(NotFound):
            build_actions_delete(name)


def test_action_of_finds_a_row_by_id_and_refuses_an_unknown_one():
    build_actions_save("Mine", instruction="Mine.")
    assert action_of("tighten")["label"] == "Tighten"
    assert action_of("Mine")["instruction"] == "Mine."
    with pytest.raises(NotFound):
        action_of("nothing")


@pytest.mark.parametrize(
    "name",
    ["x" * 25, "", "   ", "two\nlines", "two\rlines", "own", "OWN", "  Own "],
)
def test_a_name_that_is_too_long_empty_broken_over_lines_or_own_is_refused(name):
    with pytest.raises(UsageRefused):
        build_actions_save(name, instruction="Fine.")
    assert not config.ACTIONS_PATH.exists()


def test_a_name_of_24_characters_and_an_instruction_of_500_are_kept():
    payload = build_actions_save("x" * 24, instruction="y" * 500)
    assert len(payload["actions"][-1]["instruction"]) == 500


@pytest.mark.parametrize("name", ["a\u200bb", "a\x07", "a\u202eb", "a\u200cb"])
def test_a_name_with_a_character_nobody_sees_is_refused(name):
    with pytest.raises(UsageRefused, match="invisible"):
        build_actions_save(name, instruction="Say it.")
    assert not config.ACTIONS_PATH.exists()


@pytest.mark.parametrize("said", ["a\nb\tc", "a\r\nb", "a\u200cb", "a\u200db"])
def test_an_instruction_may_hold_lines_tabs_and_joiners(said):
    assert build_actions_save("Mine", instruction=said)["actions"][-1]["instruction"] == said


@pytest.mark.parametrize("said", ["a\x00b", "a\u200bb", "a\u202eb"])
def test_an_instruction_with_any_other_character_nobody_sees_is_refused(said):
    with pytest.raises(UsageRefused, match="invisible"):
        build_actions_save("Mine", instruction=said)


def test_a_length_refusal_says_how_long_it_was():
    with pytest.raises(UsageRefused, match="It has 25"):
        build_actions_save("x" * 25, instruction="Fine.")
    with pytest.raises(UsageRefused, match="It has 501"):
        build_actions_save("Mine", instruction="x" * 501)


def test_the_old_name_still_means_the_same_action():
    assert action_of("Ground it")["id"] == action_of("Add citation")["id"] == "ground"


def test_an_action_of_ones_own_with_the_new_name_stays_ones_own():
    config.ACTIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    held = {"v": 1, "actions": [{"name": "add  Citation", "instruction": "Mine."}]}
    config.ACTIONS_PATH.write_text(json.dumps(held), encoding="utf-8")
    rows = {row["label"]: row for row in build_actions_list()["actions"]}
    assert (rows["Add citation"]["changed"], rows["Add citation"]["built_in"]) == (False, True)
    assert rows["Add citation (mine)"]["instruction"] == "Mine."
    assert action_of("Add citation (mine)")["built_in"] is False
    build_actions_save("Add citation", instruction="Cite it.")
    names = [each["name"] for each in json.loads(config.ACTIONS_PATH.read_text("utf-8"))["actions"]]
    assert names == ["Add citation (mine)", "ground"]


def test_ones_own_with_the_new_name_beside_a_changed_built_in_one_is_not_damage():
    config.ACTIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    held = [("ground", "Cite it."), ("Add citation", "Mine.")]
    actions = [{"name": name, "instruction": said} for name, said in held]
    config.ACTIONS_PATH.write_text(json.dumps({"v": 1, "actions": actions}), encoding="utf-8")
    rows = {row["label"]: row["instruction"] for row in build_actions_list()["actions"]}
    assert (rows["Add citation"], rows["Add citation (mine)"]) == ("Cite it.", "Mine.")


@pytest.mark.parametrize("instruction", ["z" * 501, "", "  \n "])
def test_an_instruction_that_is_too_long_or_empty_is_refused(instruction):
    with pytest.raises(UsageRefused):
        build_actions_save("Fine", instruction=instruction)


def test_a_21st_saved_action_is_refused_but_changing_one_or_a_built_in_is_not():
    for number in range(20):
        build_actions_save(f"Own {number}", instruction="Words.")
    with pytest.raises(UsageRefused):
        build_actions_save("One more", instruction="Words.")
    build_actions_save("own 3", instruction="Other words.")
    build_actions_save("tighten", instruction="Other words.")
    assert len(build_actions_list()["actions"]) == 23


@pytest.mark.parametrize(
    "text",
    [
        "not json",
        "[]",
        '{"v": 1}',
        '{"v": 1, "actions": [1]}',
        '{"v": 1, "actions": [{"name": 1, "instruction": "x"}]}',
        '{"v": "1", "actions": []}',
        '{"v": 0, "actions": []}',
        '{"v": true, "actions": []}',
        '{"v": 1, "actions": [{"name": "A", "instruction": "x"}, {"name": " a", "instruction": "y"}]}',
    ],
)
def test_a_damaged_file_is_refused_naming_it_and_is_never_overwritten(text):
    config.ACTIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.ACTIONS_PATH.write_text(text, encoding="utf-8")
    for call in (
        build_actions_list,
        lambda: build_actions_save("Mine", instruction="Mine."),
        lambda: build_actions_delete("Mine"),
    ):
        with pytest.raises(Conflict, match="actions.json"):
            call()
    assert config.ACTIONS_PATH.read_text("utf-8") == text


def test_a_file_of_a_later_version_is_refused_and_left_alone():
    text = '{"v": 2, "actions": []}'
    config.ACTIONS_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.ACTIONS_PATH.write_text(text, encoding="utf-8")
    with pytest.raises(Conflict, match="later version"):
        build_actions_save("Mine", instruction="Mine.")
    assert config.ACTIONS_PATH.read_text("utf-8") == text


def test_a_second_writer_gets_a_conflict_while_the_first_holds_the_lock():
    with _file_lock.held(actions.lock_path()):
        with pytest.raises(Conflict):
            build_actions_save("Mine", instruction="Mine.")
        with pytest.raises(Conflict):
            build_actions_delete("Mine")
        assert _ids(build_actions_list()) == IDS


def test_the_lock_file_sits_beside_the_actions_and_is_not_named_like_content():
    build_actions_save("Mine", instruction="Mine.")
    assert actions.lock_path().parent == config.ACTIONS_PATH.parent
    assert actions.lock_path().name.startswith(".")


def test_changing_a_saved_one_keeps_its_place():
    for name in ("One", "Two", "Three"):
        build_actions_save(name, instruction="Words.")
    payload = build_actions_save("two", instruction="Other.")
    assert _ids(payload)[3:] == ["One", "Two", "Three"]


MINE = '{"v": 1, "actions": [{"name": "Mine", "instruction": "Mine."}]}'
CUT = '{"v": 1, "actions": [{"name": "tighten", "instruction": "Cut it."}]}'
OLD_READ = (
    "[note] content/actions.json is read, but its place is now content/style/actions.json. "
    "Move it there."
)
OLD_NOT_READ = (
    "[note] content/actions.json is not read: content/style/actions.json is. "
    "Merge the two, then delete the old one."
)


class TestTheMove:
    @pytest.fixture(autouse=True)
    def named_from_the_project(self, monkeypatch):
        monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)

    @pytest.fixture
    def old(self):
        path = config.CONTENT_DIR / "actions.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(MINE, encoding="utf-8")
        return path

    @pytest.fixture
    def new(self):
        path = config.CONTENT_DIR / "style" / "actions.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(CUT, encoding="utf-8")
        return path

    def test_the_old_one_alone_is_listed_with_one_note_and_left_there(self, old):
        payload = build_actions_list()
        assert _ids(payload) == [*IDS, "Mine"]
        assert payload["notes"] == [OLD_READ]
        assert action_of("Mine")["instruction"] == "Mine."
        assert old.read_text("utf-8") == MINE
        assert not config.ACTIONS_PATH.exists()

    @pytest.mark.parametrize(
        "change, names",
        [
            (lambda: build_actions_save("Plain", instruction="Plain."), ["Mine", "Plain"]),
            (lambda: build_actions_delete("tighten"), ["Mine"]),
        ],
        ids=["save", "delete"],
    )
    def test_a_change_moves_every_action_and_deletes_the_old_file(self, old, change, names):
        old.write_text(
            '{"v": 1, "actions": [{"name": "Mine", "instruction": "Mine."},'
            ' {"name": "tighten", "instruction": "Cut it."}]}',
            encoding="utf-8",
        )
        payload = change()
        assert _ids(payload) == [*IDS, *names]
        assert payload["notes"] == []
        kept = json.loads((config.CONTENT_DIR / "style" / "actions.json").read_text("utf-8"))
        assert {each["name"] for each in kept["actions"]} >= set(names)
        assert not old.exists()
        assert build_actions_list()["notes"] == []

    @pytest.mark.parametrize(
        "change",
        [
            lambda: build_actions_save("Plain", instruction="Plain."),
            lambda: build_actions_delete("Mine"),
        ],
        ids=["save", "delete"],
    )
    def test_a_move_waits_for_no_earlier_release_that_is_saving(self, old, change):
        with _file_lock.held(old.with_name(".actions.lock")):
            with pytest.raises(Conflict) as raised:
                change()
        assert str(raised.value) == actions.BUSY
        assert old.read_text("utf-8") == MINE
        assert not config.ACTIONS_PATH.exists()
        change()
        assert not old.exists()

    def test_the_old_lock_is_held_until_the_old_file_is_deleted(self, old, monkeypatch):
        held = []

        def seen(name, real):
            def call(*args):
                locks = (actions.lock_path(), old.with_name(".actions.lock"))
                held.append((name, *map(_file_lock.is_held, locks)))
                return real(*args)

            return call

        monkeypatch.setattr(actions, "_read", seen("read", actions._read))
        monkeypatch.setattr(actions, "_write", seen("write", actions._write))
        monkeypatch.setattr(actions._moved, "delete_old", seen("delete", actions._moved.delete_old))
        build_actions_save("Plain", instruction="Plain.")
        assert held == [(name, True, True) for name in ("read", "write", "delete")]

    def test_the_old_lock_is_not_taken_once_the_new_file_is_there(self, new):
        with _file_lock.held(config.OLD_ACTIONS_PATH.with_name(".actions.lock")):
            assert _ids(build_actions_save("Plain", instruction="Plain.")) == [*IDS, "Plain"]

    @pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
    def test_an_old_file_that_is_the_new_one_under_a_link_is_kept_and_sends_no_note(self, new):
        config.OLD_ACTIONS_PATH.symlink_to(new)
        assert build_actions_list()["notes"] == []
        assert _ids(build_actions_save("Plain", instruction="Plain.")) == [*IDS, "Plain"]
        assert build_actions_list()["notes"] == []

    def test_a_refused_change_moves_nothing(self, old):
        with pytest.raises(NotFound):
            build_actions_delete("nothing")
        assert old.read_text("utf-8") == MINE
        assert not config.ACTIONS_PATH.exists()

    def test_a_write_that_fails_keeps_the_old_file(self, old, monkeypatch):
        def full(path, _text):
            raise OSError(28, "No space left on device", str(path))

        monkeypatch.setattr(_versioned_json, "write_atomically", full)
        with pytest.raises(EnvironmentRefused, match="The disk is full"):
            build_actions_save("Plain", instruction="Plain.")
        assert old.read_text("utf-8") == MINE

    def test_with_both_the_new_one_is_read_and_changed_and_the_old_one_left_alone(self, old, new):
        assert action_of("tighten")["instruction"] == "Cut it."
        listed = build_actions_list()
        assert (_ids(listed), listed["notes"]) == (IDS, [OLD_NOT_READ])
        saved = build_actions_save("Plain", instruction="Plain.")
        assert (_ids(saved), saved["notes"]) == ([*IDS, "Plain"], [OLD_NOT_READ])
        assert old.read_text("utf-8") == MINE

    @pytest.mark.parametrize("text", ["", "not json"])
    def test_a_damaged_new_file_is_refused_and_never_falls_back(self, old, new, text):
        new.write_text(text, encoding="utf-8")
        for call in (build_actions_list, lambda: build_actions_save("Plain", instruction="P.")):
            with pytest.raises(Conflict) as raised:
                call()
            assert str(new) in str(raised.value)
        assert (new.read_text("utf-8"), old.read_text("utf-8")) == (text, MINE)

    def test_a_damaged_old_file_refuses_a_change_and_is_not_deleted(self, old):
        old.write_text("not json", encoding="utf-8")
        for call in (build_actions_list, lambda: build_actions_save("Plain", instruction="P.")):
            with pytest.raises(Conflict) as raised:
                call()
            assert str(old) in str(raised.value)
        assert old.read_text("utf-8") == "not json"
        assert not config.ACTIONS_PATH.exists()

    def test_an_old_file_that_cannot_be_deleted_is_a_note_and_the_change_stands(
        self, old, monkeypatch
    ):
        def denied(path, missing_ok=False):
            raise PermissionError(13, "Permission denied", str(path))

        monkeypatch.setattr(type(old), "unlink", denied)
        payload = build_actions_save("Plain", instruction="Plain.")
        assert payload["notes"] == [
            "[note] content/actions.json could not be deleted (Permission denied). "
            "content/style/actions.json is read now, so delete the old one."
        ]
        assert _ids(build_actions_list()) == [*IDS, "Mine", "Plain"]

    def test_a_list_read_while_another_change_moves_the_file_still_shows_every_action(
        self, old, monkeypatch
    ):
        once = results.once

        def moved_meanwhile(key):
            build_actions_save("Plain", instruction="Plain.")
            monkeypatch.setattr(results, "once", once)
            return once(key)

        monkeypatch.setattr(results, "once", moved_meanwhile)
        assert _ids(build_actions_list()) == [*IDS, "Mine", "Plain"]

    def test_an_old_file_that_goes_with_no_new_one_leaves_the_built_in_actions(
        self, old, monkeypatch
    ):
        monkeypatch.setattr(results, "once", lambda _key: old.unlink() or False)
        assert _ids(build_actions_list()) == IDS
