import json

import pytest

from chitragupta.cli import draft
from chitragupta.core import config
from tests.cli._same_dict import assert_same_dict
from tests.core.draft._chosen import chose

PROPOSED = "p7adf710  You dismissed “very” 6 times in 2 drafts. Stop reporting “very”?\n"
HELD = "p7adf710  Not reported: “very”\n"
NOTHING = "No preferences, and nothing to propose.\n"


@pytest.fixture(autouse=True)
def _project(isolated_config):
    for name in ("one", "two"):
        chose(name, "proselint.Very", "very", 3)


def _run(capsys, *words):
    code = draft.main(["preferences", *words])
    return code, capsys.readouterr().out


def test_a_proposal_then_yes_then_remove(capsys):
    assert _run(capsys, "list") == (0, f"Proposals\n{PROPOSED}")
    assert _run(capsys, "accept", "p7adf710") == (0, f"Preferences\n{HELD}")
    assert _run(capsys, "remove", "p7adf710") == (0, NOTHING)


def test_not_now(capsys):
    assert _run(capsys, "decline", "p7adf710") == (0, NOTHING)
    assert _run(capsys, "list") == (0, NOTHING)


def test_both_parts_with_a_line_between(capsys):
    draft.main(["preferences", "accept", "p7adf710"])
    for name in ("one", "two"):
        chose(name, "chitragupta.LightVerbs", "make a decision", 3, replacement="decide")
    capsys.readouterr()
    code, out = _run(capsys, "list")
    proposals, preferences = out.split("\n\n")
    assert proposals.startswith("Proposals\np")
    assert proposals.endswith("in 2 drafts. Tell the skills to write “decide”?")
    assert preferences == f"Preferences\n{HELD}"


def test_json_prints_the_payload(capsys):
    code, out = _run(capsys, "accept", "p7adf710", "--json")
    found = json.loads(out)
    assert (code, found["verb"], found["proposals"]) == (0, "draft preferences accept", [])
    assert [row["says"] for row in found["preferences"]] == ["Not reported: “very”"]


def test_the_text_of_each_is_rendered_from_the_printed_document(capsys):
    def put_back():
        config.PREFERENCES_PATH.write_bytes(before)

    assert_same_dict("draft preferences list", [], capsys)
    config.STYLE_DIR.mkdir(parents=True)
    before = b'{"v": 1, "preferences": [], "declined": []}'
    put_back()
    assert_same_dict("draft preferences decline", ["p7adf710"], capsys, between=put_back)
    put_back()
    assert_same_dict("draft preferences accept", ["p7adf710"], capsys, between=put_back)
    before = config.PREFERENCES_PATH.read_bytes()
    assert_same_dict("draft preferences remove", ["p7adf710"], capsys, between=put_back)


@pytest.mark.parametrize(
    ("verb", "said"),
    [("accept", "proposal"), ("decline", "proposal"), ("remove", "preference")],
)
def test_an_unknown_id_exits_1_and_says_so(verb, said, capsys):
    assert draft.main(["preferences", verb, "p0000000"]) == 1
    assert f"There is no {said} p0000000." in capsys.readouterr().err
