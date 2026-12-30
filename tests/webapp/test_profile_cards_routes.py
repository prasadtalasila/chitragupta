import json
import time

import pytest

from chitragupta.core import config
from chitragupta.core.profile import MAX_PROBLEMS, parse
from chitragupta.core.profile.cards import (
    build_card_check,
    build_card_copy,
    build_card_delete,
    build_card_knows,
    build_card_list,
    build_card_show,
    held,
)
from chitragupta.core.refusals import Refusal
from chitragupta.webapp._routes import profile_cards
from tests.core.review.reader_kit import made_card
from tests.kits.cards import CARD
from tests.webapp._tree import tree_state
from tests.webapp.authored import HEADERS, confirm, confirm_as_text, confirmed, query_for
from tests.webapp.conftest import AUTH

BASE = "/api/profile/card"
HOSTILE = ["a/b", "..", "a\x00b", "\ud800", "x" * 10_000, "A", "-a", "../etc/passwd"]
SAVED = "\ufeff" + CARD.replace("A reader.", "A reader.\n<!-- a note -->")
BROKEN = "# Mine\n\n## Use freely\n- calculus\n"
STRAY = (
    "﻿# Mine\r\nstray words\r\n<!-- a note -->\r\n\r\n## Reader\r\nA reader.\r\n\r\n"
    "## Use freely\r\n- calculus\r\n\r\n## Odd\r\n- x\r\n## Explain at first use\r\n- broker"
)


def _post(client, path, body, headers=None):
    sent = {**(HEADERS if headers is None else headers), "Content-Type": "application/json"}
    return client.post(f"{BASE}/{path}", content=json.dumps(body), headers=sent)


def _get(client, path, **params):
    return client.get(f"{BASE}/{path}", params=params, headers=AUTH)


def _expect(client, name="mine"):
    return _get(client, "show", name=name).json()["expect"]


def _message(answer):
    return answer.json()["refusal"]["message"]


@pytest.fixture
def mine(project):
    return made_card("mine", CARD)


def test_the_list_is_the_builders_payload(mine, client):
    answer = _get(client, "list")
    assert answer.status_code == 200
    assert answer.json() == build_card_list()
    assert "mine" in [row["name"] for row in answer.json()["cards"]]


@pytest.mark.parametrize("name", ["mine", "ece"])
def test_show_and_check_are_the_builders_payloads(mine, client, name):
    assert _get(client, "show", name=name).json() == build_card_show(name)
    assert _get(client, "check", name=name).json() == build_card_check(name)


def test_a_card_that_is_not_there_is_404(project, client):
    for path in ("show", "check"):
        assert _get(client, path, name="nope").status_code == 404


def test_a_card_with_problems_is_checked_with_its_lines(project, client):
    made_card("broken", BROKEN)
    problems = _get(client, "check", name="broken").json()["problems"]
    assert problems and all(set(each) == {"line", "text"} for each in problems)


@pytest.mark.parametrize("name", HOSTILE)
def test_a_hostile_name_is_a_400_on_every_read(project, client, name):
    for path in ("show", "check"):
        answer = client.get(f"{BASE}/{path}?{query_for(('name', name))}", headers=AUTH)
        assert answer.status_code == 400, answer.text


def test_a_copy_goes_through_its_confirmation(mine, client):
    body = {"name": "mine", "new_name": "yours"}
    said = confirm(client, f"{BASE}/copy", body)
    assert said.status_code == 200
    assert not (config.READER_CARDS_DIR / "yours.md").exists()
    answer = confirmed(client, f"{BASE}/copy", body)
    assert answer.status_code == 200, answer.text
    assert answer.json()["payload"]["name"] == "yours"
    assert held("yours").text == held("mine").text


def test_a_sample_is_copied_to_a_name_of_its_own(project, client):
    answer = confirmed(client, f"{BASE}/copy", {"name": "ece", "new_name": "my-ece"})
    assert answer.status_code == 200, answer.text
    assert held("my-ece").sample is False


def test_a_copy_onto_a_taken_name_is_409(mine, client):
    answer = confirm(client, f"{BASE}/copy", {"name": "mine", "new_name": "ece"})
    assert answer.status_code == 200
    posted = confirmed(client, f"{BASE}/copy", {"name": "mine", "new_name": "ece"})
    assert posted.status_code == 409
    assert "already the name of a card" in _message(posted)


@pytest.mark.parametrize("name", HOSTILE)
def test_a_hostile_name_is_a_400_on_every_write(mine, client, name):
    before = tree_state(config.READER_CARDS_DIR)
    bodies = {
        "copy": {"name": name, "new_name": "yours"},
        "copy ": {"name": "mine", "new_name": name},
        "knows": {"name": name, "terms": ["x"]},
        "delete": {"name": name},
    }
    for path, body in bodies.items():
        answer = confirm_as_text(client, f"{BASE}/{path.strip()}", body)
        assert answer.status_code == 400, (path, answer.text)
    save = {"name": name, "text": CARD, "expect": None}
    assert _post(client, "save", save).status_code == 400
    assert tree_state(config.READER_CARDS_DIR) == before


def test_knows_moves_a_term_and_refuses_a_sample(mine, client):
    answer = confirmed(client, f"{BASE}/knows", {"name": "mine", "terms": ["broker"]})
    assert answer.status_code == 200, answer.text
    assert "- broker" in held("mine").text.split("## Use freely")[1].split("## Explain")[0]
    refused = confirmed(client, f"{BASE}/knows", {"name": "ece", "terms": ["broker"]})
    assert refused.status_code == 400
    assert "copy it first" in _message(refused)


@pytest.mark.parametrize("terms", [["a\ud800"], ["a\x00"], [], [" "], ["x" * 513], ["x"] * 65])
def test_a_term_that_cannot_be_kept_is_refused_before_anything_is_written(mine, client, terms):
    before = tree_state(config.READER_CARDS_DIR)
    answer = confirm_as_text(client, f"{BASE}/knows", {"name": "mine", "terms": terms})
    assert answer.status_code in (400, 422)
    assert tree_state(config.READER_CARDS_DIR) == before


def test_a_delete_removes_the_file_after_its_confirmation(mine, client):
    answer = confirmed(client, f"{BASE}/delete", {"name": "mine"})
    assert answer.status_code == 200, answer.text
    assert not (config.READER_CARDS_DIR / "mine.md").exists()
    assert confirmed(client, f"{BASE}/delete", {"name": "ece"}).status_code == 400


def test_a_write_posted_without_its_confirmation_is_refused(mine, client):
    answer = client.post(f"{BASE}/delete", json={"name": "mine"}, headers=HEADERS)
    assert answer.status_code == 422
    assert (config.READER_CARDS_DIR / "mine.md").is_file()


def test_a_save_writes_the_text_as_sent(mine, client):
    sent = SAVED.replace("\n", "\r\n")
    answer = _post(client, "save", {"name": "mine", "text": sent, "expect": _expect(client)})
    assert answer.status_code == 200, answer.text
    assert (config.READER_CARDS_DIR / "mine.md").read_bytes() == sent.encode("utf-8")
    assert answer.json()["expect"] == _expect(client)
    assert set(answer.json()) == {"name", "path", "expect"}


def test_a_save_without_expect_makes_a_new_card_and_refuses_a_taken_name(mine, client):
    made = _post(client, "save", {"name": "fresh", "text": CARD, "expect": None})
    assert made.status_code == 200, made.text
    taken = _post(client, "save", {"name": "mine", "text": CARD, "expect": None})
    assert taken.status_code == 409


def test_a_save_over_a_file_that_changed_is_409_and_keeps_the_file(mine, client):
    stale = _expect(client)
    mine.write_text(CARD + "- added\n", encoding="utf-8", newline="\n")
    answer = _post(client, "save", {"name": "mine", "text": CARD, "expect": stale})
    assert answer.status_code == 409
    assert "changed since it was opened" in _message(answer)
    assert mine.read_text(encoding="utf-8").endswith("- added\n")


def test_a_save_with_problems_or_over_a_sample_is_400_and_writes_nothing(mine, client):
    bad = _post(client, "save", {"name": "mine", "text": BROKEN, "expect": _expect(client)})
    assert bad.status_code == 400 and "was not saved" in _message(bad)
    sample = _post(client, "save", {"name": "ece", "text": CARD, "expect": _expect(client, "ece")})
    assert sample.status_code == 400 and "copy it first" in _message(sample)
    assert mine.read_text(encoding="utf-8") == CARD


@pytest.mark.parametrize("text", ["a\ud800b" + CARD, CARD + "\x00"])
def test_a_text_that_cannot_be_written_is_400(mine, client, text):
    answer = _post(client, "save", {"name": "mine", "text": text, "expect": _expect(client)})
    assert answer.status_code == 400
    assert mine.read_text(encoding="utf-8") == CARD
    assert _post(client, "problems", {"text": text}).status_code == 400


def test_a_text_over_the_size_limit_is_refused(mine, client):
    text = CARD + "x" * profile_cards.MAX_CARD
    assert _post(client, "save", {"name": "mine", "text": text, "expect": None}).status_code == 400
    assert _post(client, "problems", {"text": text}).status_code == 400


def test_a_save_needs_the_token_and_the_origin(mine, client):
    body = {"name": "mine", "text": CARD, "expect": _expect(client)}
    no_token = {"Origin": HEADERS["Origin"]}
    assert _post(client, "save", body, no_token).status_code in (401, 403)
    assert _post(client, "save", body, {**AUTH, "Origin": "http://evil.example"}).status_code == 403
    assert _post(client, "problems", {"text": CARD}, AUTH).status_code == 403


def test_the_problems_of_text_not_saved_come_with_the_card_and_each_sections_lines(mine, client):
    before = tree_state(config.READER_CARDS_DIR)
    answer = _post(client, "problems", {"text": STRAY})
    assert answer.status_code == 200, answer.text
    found = answer.json()
    assert found["card"]["reader"] == "A reader."
    assert [(t["term"], t["line"]) for t in found["card"]["free"]] == [("calculus", 9)]
    assert found["problems"] == [{"line": p.line, "text": p.text} for p in parse(STRAY)[1]]
    assert any("Odd" in each["text"] for each in found["problems"])
    assert [(s["heading"], s["line"], s["end"]) for s in found["sections"]] == [
        ("Reader", 5, 7),
        ("Use freely", 8, 10),
        ("Odd", 11, 12),
        ("Explain at first use", 13, 14),
    ]
    assert tree_state(config.READER_CARDS_DIR) == before


def test_the_ranges_let_a_section_change_and_the_text_come_back_whole(mine, client):
    found = _post(client, "problems", {"text": STRAY}).json()
    lines = STRAY.split("\n")
    first = found["sections"][0]["line"] - 1
    pieces = [lines[:first]]
    for each in found["sections"]:
        body = lines[each["line"] - 1 : each["end"]]
        pieces.append(body)
    assert "\n".join(line for piece in pieces for line in piece) == STRAY
    assert lines[:first] == ["﻿# Mine\r", "stray words\r", "<!-- a note -->\r", "\r"]


def test_the_problems_of_a_good_card_are_empty(mine, client):
    found = _post(client, "problems", {"text": CARD}).json()
    assert found["problems"] == [] and found["card"]["title"] == "Mine"


def test_a_text_of_one_term_repeated_is_answered_quickly_and_briefly(project, client):
    text = ("# T\n\n## Reader\nx\n\n## Use freely\n" + "- a\n" * 25_000)[:100_000]
    started = time.perf_counter()
    answer = _post(client, "problems", {"text": text})
    assert time.perf_counter() - started < 3
    assert answer.status_code == 200
    assert len(answer.content) < 100_000
    found = answer.json()
    assert len(found["problems"]) == MAX_PROBLEMS
    assert len(found["card"]["free"]) == profile_cards.MAX_SHOWN


BLOCKED = [
    ("copy", {"name": "nope", "new_name": "yours"}, "no card named"),
    ("copy", {"name": "mine", "new_name": "ece"}, "already the name of a card"),
    ("knows", {"name": "ece", "terms": ["x"]}, "copy it first"),
    ("knows", {"name": "nope", "terms": ["x"]}, "no card named"),
    ("delete", {"name": "ece"}, "copy it first"),
    ("delete", {"name": "nope"}, "no card named"),
]
OPEN = [
    ("copy", {"name": "mine", "new_name": "yours"}),
    ("copy", {"name": "ece", "new_name": "yours"}),
    ("knows", {"name": "mine", "terms": ["x"]}),
    ("delete", {"name": "mine"}),
]


@pytest.mark.parametrize("path, body, why", BLOCKED)
def test_a_write_that_must_fail_is_blocked_at_its_confirmation(mine, client, path, body, why):
    said = confirm(client, f"{BASE}/{path}", body).json()
    assert said["blocked"] is True and why in said["text"]


@pytest.mark.parametrize("path, body", OPEN)
def test_a_write_that_can_go_ahead_is_not_blocked(mine, client, path, body):
    assert confirm(client, f"{BASE}/{path}", body).json()["blocked"] is False


def _core_says(build, *arguments):
    with pytest.raises(Refusal) as refused:
        build(*arguments)
    return str(refused.value)


@pytest.fixture
def damaged(project):
    path = config.READER_CARDS_DIR / "damaged.md"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(CARD.encode("utf-8") + b"\xff")
    return path


@pytest.fixture
def linked(project, tmp_path):
    outside = tmp_path / "elsewhere.md"
    outside.write_text(CARD, encoding="utf-8", newline="\n")
    link = config.READER_CARDS_DIR / "linked.md"
    link.parent.mkdir(parents=True, exist_ok=True)
    link.symlink_to(outside)
    return link


def test_a_card_that_is_not_utf8_can_be_deleted_end_to_end(damaged, client):
    said = confirm(client, f"{BASE}/delete", {"name": "damaged"}).json()
    assert said["blocked"] is False
    assert confirmed(client, f"{BASE}/delete", {"name": "damaged"}).status_code == 200
    assert not damaged.exists()


@pytest.mark.parametrize(
    "path, body, build, args",
    [
        ("copy", {"name": "damaged", "new_name": "yours"}, build_card_copy, ("damaged", "yours")),
        ("knows", {"name": "damaged", "terms": ["x"]}, build_card_knows, ("damaged", ["x"])),
    ],
)
def test_copy_and_knows_on_a_card_that_is_not_utf8_say_what_the_core_says(
    damaged, client, path, body, build, args
):
    said = confirm(client, f"{BASE}/{path}", body).json()
    assert said["blocked"] is True
    assert said["text"] == _core_says(build, *args)


def test_knows_on_a_sample_that_is_not_utf8_names_the_sample_first(project, client, monkeypatch):
    sample = config.SAMPLE_CARDS_DIR / "ece.md"
    real = sample.read_bytes()
    monkeypatch.setattr(config, "SAMPLE_CARDS_DIR", project / "samples")
    (project / "samples").mkdir()
    (project / "samples" / "ece.md").write_bytes(real + b"\xff")
    said = confirm(client, f"{BASE}/knows", {"name": "ece", "terms": ["x"]}).json()
    assert said["text"] == _core_says(build_card_knows, "ece", ["x"])
    assert "sample" in said["text"]


@pytest.mark.parametrize(
    "path, body, build, args",
    [
        ("copy", {"name": "linked", "new_name": "yours"}, build_card_copy, ("linked", "yours")),
        ("knows", {"name": "linked", "terms": ["x"]}, build_card_knows, ("linked", ["x"])),
        ("delete", {"name": "linked"}, build_card_delete, ("linked",)),
        ("copy", {"name": "ece", "new_name": "linked"}, build_card_copy, ("ece", "linked")),
    ],
)
def test_a_symlinked_card_is_said_as_the_core_says_it(linked, client, path, body, build, args):
    said = confirm(client, f"{BASE}/{path}", body).json()
    assert said["blocked"] is True
    assert said["text"] == _core_says(build, *args)
