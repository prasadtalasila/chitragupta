import contextlib
import io
import json

import pytest

from chitragupta.cli import draft
from tests.cli._same_dict import assert_same_dict


@pytest.fixture(autouse=True)
def _project(isolated_config):
    return isolated_config


def test_list_prints_each_action_with_its_kind(capsys):
    assert draft.main(["actions", "list"]) == 0
    out = capsys.readouterr().out
    assert out.startswith("tighten (built in)\n  Say the same in fewer words.\n")
    assert "ground (built in)" in out


def test_save_then_change_then_delete_print_what_is_kept(capsys):
    assert draft.main(["actions", "save", "Plain", "--instruction", "Use plain words."]) == 0
    assert "Plain (saved)\n  Use plain words.\n" in capsys.readouterr().out
    assert draft.main(["actions", "save", "tighten", "--instruction", "Halve it."]) == 0
    assert "tighten (changed)\n  Halve it.\n" in capsys.readouterr().out
    assert draft.main(["actions", "delete", "Tighten"]) == 0
    assert "tighten (built in)" in capsys.readouterr().out
    assert draft.main(["actions", "delete", "plain"]) == 0
    assert "Plain" not in capsys.readouterr().out


def test_json_prints_the_payload(capsys):
    assert draft.main(["actions", "save", "Plain", "--instruction", "Words.", "--json"]) == 0
    found = json.loads(capsys.readouterr().out)
    assert found["verb"] == "draft actions save"
    assert [row["id"] for row in found["actions"]][-1] == "Plain"


def test_the_text_of_a_list_is_rendered_from_the_printed_document(capsys):
    draft.main(["actions", "save", "tighten", "--instruction", "Halve it."])
    capsys.readouterr()
    assert_same_dict("draft actions list", [], capsys)


def test_the_text_of_a_save_is_rendered_from_the_printed_document(capsys):
    assert_same_dict("draft actions save", ["Plain", "--instruction", "Words."], capsys)


def _save_quietly():
    with contextlib.redirect_stdout(io.StringIO()):
        draft.main(["actions", "save", "Plain", "--instruction", "Words."])


def test_the_text_of_a_delete_is_rendered_from_the_printed_document(capsys):
    draft.main(["actions", "save", "Plain", "--instruction", "Words."])
    capsys.readouterr()
    assert_same_dict(
        "draft actions delete",
        ["Plain"],
        capsys,
        between=_save_quietly,
    )


def test_a_refusal_exits_with_its_code_and_a_line(capsys):
    assert draft.main(["actions", "delete", "nothing"]) == 1
    assert "nothing" in capsys.readouterr().err
    assert draft.main(["actions", "save", "own", "--instruction", "x"]) == 2
