import pytest

from chitragupta.core import events
from chitragupta.core.profile import authors
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused
from chitragupta.core.verdicts import exit_code
from tests.kits.author_profiles import PROFILE, write


def listed():
    return {row["name"]: row for row in authors.build_author_list()["profiles"]}


def problems(name):
    return authors.build_author_check(name)["problems"]


def test_the_list_holds_the_samples_and_ones_own(profiles):
    write(profiles, "mine")
    rows = listed()
    assert list(rows) == ["mine", "plain"]
    assert rows["mine"] == {
        "name": "mine",
        "title": "Mine",
        "summary": "My own way.",
        "genres": ["textbook-chapter", "thesis-chapter"],
        "sample": False,
        "hides_sample": False,
        "problems": 0,
    }
    assert rows["plain"]["sample"]


def test_ones_own_profile_wins_over_a_sample_of_its_name(profiles):
    write(profiles, "plain")
    assert list(listed()) == ["plain"]
    assert listed()["plain"]["title"] == "Mine"
    assert listed()["plain"]["hides_sample"]


@pytest.mark.parametrize("raw", [b"title = ", b'title = "caf\xe9"', b"title = 3"])
def test_a_broken_profile_leaves_the_others_listed(profiles, raw):
    write(profiles, "mine")
    (profiles / "broken.toml").write_bytes(raw)
    rows = listed()
    assert list(rows) == ["broken", "mine", "plain"]
    assert rows["broken"]["title"] == "broken"
    assert rows["broken"]["genres"] == []
    assert rows["broken"]["problems"] > 0


def test_a_symlink_is_said_and_left_out(profiles, tmp_path):
    (tmp_path / "elsewhere.toml").write_text(PROFILE, encoding="utf-8", newline="\n")
    (profiles / "linked.toml").symlink_to(tmp_path / "elsewhere.toml")
    said = []
    with events.sink(lambda event: said.append(event["text"])):
        assert list(listed()) == ["plain"]
    assert any("symlink" in each for each in said)


def test_the_file_of_ones_own_techniques_is_no_profile(profiles):
    write(profiles, "techniques", '[X-riddle]\nname = "R"\ndoes = "d"\ncheck = "c"\n')
    said = []
    with events.sink(lambda event: said.append(event["text"])):
        assert list(listed()) == ["plain"]
    assert said == []
    with pytest.raises(UsageRefused, match="your own techniques"):
        authors.build_author_show("techniques")


def test_show_gives_the_text_as_it_is(profiles):
    path = write(profiles, "mine", "# a note\n" + PROFILE)
    found = authors.build_author_show("mine")
    assert found["text"].startswith("# a note\n")
    assert found["path"] == str(path)
    assert found["row"]["name"] == "mine"


def test_a_sound_profile_has_no_problem(profiles):
    write(profiles, "mine")
    payload = authors.build_author_check("mine")
    assert payload["problems"] == []
    assert exit_code("profile author check", payload) == 0


def test_a_check_names_each_wrong_key_and_id(profiles):
    write(profiles, "mine", PROFILE.replace("WE1", "ZZ9"))
    assert [each["key"] for each in problems("mine")] == ["ZZ9"]
    write(profiles, "mine", "colour = 3\n" + PROFILE)
    assert [each["key"] for each in problems("mine")] == ["colour"]
    assert exit_code("profile author check", authors.build_author_check("mine")) == 1


def test_a_file_that_is_not_toml_is_one_problem_with_its_line(profiles):
    write(profiles, "mine", PROFILE + "title\n")
    (only,) = problems("mine")
    assert only["key"] == ""
    assert "line 9" in only["text"]


def test_a_file_that_is_not_utf8_is_one_problem(profiles):
    (profiles / "mine.toml").write_bytes(b'title = "caf\xe9"\n')
    (only,) = problems("mine")
    assert "UTF-8" in only["text"]


def test_a_byte_order_mark_is_read(profiles):
    (profiles / "mine.toml").write_bytes(b"\xef\xbb\xbf" + PROFILE.encode())
    assert problems("mine") == []


def test_a_profile_may_choose_ones_own_technique(profiles):
    write(profiles, "techniques", '[X-riddle]\nname = "R"\ndoes = "d"\ncheck = "c"\n')
    write(profiles, "mine", PROFILE.replace("WE1", "X-riddle"))
    assert problems("mine") == []
    assert "X-riddle" in authors.usable("mine").catalogue.techniques


def test_broken_techniques_of_ones_own_are_said_once_and_stop_no_other_profile(profiles):
    write(profiles, "techniques", "[X-riddle]\nname = 3\n")
    write(profiles, "mine")
    write(profiles, "riddler", PROFILE.replace("WE1", "X-riddle"))
    said = []
    with events.sink(lambda event: said.append(event["text"])):
        rows = listed()
    assert rows["mine"]["problems"] == 0
    assert rows["riddler"]["problems"] == 1
    assert len([each for each in said if "X-riddle" in each]) == 1


def test_usable_refuses_a_profile_with_a_problem_and_says_each(profiles):
    write(profiles, "mine", PROFILE.replace("WE1", "ZZ9"))
    with pytest.raises(UsageRefused, match="ZZ9") as refused:
        authors.usable("mine")
    assert "profile author check mine" in str(refused.value)


def test_a_copy_is_ones_own_and_keeps_every_byte_of_text(profiles):
    done = authors.build_author_copy("plain", "mine")
    assert done["name"] == "mine"
    assert (profiles / "mine.toml").read_text(encoding="utf-8") == PROFILE.replace("Mine", "Plain")
    with pytest.raises(Conflict):
        authors.build_author_copy("plain", "mine")


def test_a_sample_is_never_deleted(profiles):
    with pytest.raises(UsageRefused, match="profile author copy plain"):
        authors.build_author_delete("plain")
    write(profiles, "mine")
    authors.build_author_delete("mine")
    assert list(listed()) == ["plain"]


def test_a_name_no_file_may_have_is_refused(profiles):
    with pytest.raises(UsageRefused, match="cannot name an author profile"):
        authors.build_author_copy("plain", "My Own")


def test_an_unknown_name_is_not_found(profiles):
    with pytest.raises(NotFound, match="no author profile named `gone`"):
        authors.build_author_show("gone")


def test_a_card_is_made_for_a_genre_the_profile_suits(profiles):
    write(profiles, "mine")
    found = authors.build_author_card("mine", genre="thesis-chapter")
    assert (found["name"], found["genre"]) == ("mine", "thesis-chapter")
    assert found["text"].startswith("# Author card: Mine (thesis chapter)\n")
    with pytest.raises(UsageRefused, match="does not suit a survey"):
        authors.build_author_card("mine", genre="survey")


def test_a_profile_with_a_problem_gives_no_card(profiles):
    write(profiles, "mine", PROFILE.replace("WE1", "ZZ9"))
    with pytest.raises(UsageRefused, match="ZZ9"):
        authors.build_author_card("mine", genre="textbook-chapter")
