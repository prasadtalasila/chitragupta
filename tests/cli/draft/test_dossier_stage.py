import json

import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core.draft.dossier import dossier_dir
from tests.cli._same_dict import assert_same_dict
from tests.skeleton_kit import SURVEY, baselined, edit, set_line, skeleton

pytestmark = pytest.mark.usefixtures("isolated_config")


def run(capsys, *argv, code=0):
    assert dossier_cli.main([*map(str, argv)]) == code
    return capsys.readouterr().out


def test_the_skeleton_is_checked_and_snapshotted(capsys):
    text = run(capsys, "stage", skeleton(), "skeleton")
    assert "is at skeleton.\n  snapshot 001-skeleton, 4 entries\n" in text


def test_the_cuts_are_printed_as_they_were_recorded(capsys):
    draft = baselined()
    edit(draft, "**Figure idea:** The levels as a ladder.\n", "")
    text = run(capsys, "stage", draft, "expanding")
    assert "  3 kept, 0 moved, 1 cut, 0 new\n" in text
    assert "recorded in steering.md" in text
    assert "    - Figure idea under Why Twins Need Standards: The levels" in text
    assert "is already at expanding.\n" in run(capsys, "stage", draft, "expanding")


def test_a_cut_that_came_back_is_said(capsys):
    draft = baselined()
    line = "- Figure idea under Why Twins Need Standards: The levels as a ladder."
    steering = dossier_dir(draft) / "steering.md"
    steering.write_text(f"# S\n\n## Cut from the skeleton (2026-12-24)\n\n{line}\n", "utf-8")
    text = run(capsys, "stage", draft, "expanding")
    assert f"  taken out of steering.md, since the point is back:\n    {line}\n" in text


def test_an_open_question_exits_1_and_the_json_lists_it(capsys):
    draft = baselined()
    edit(draft, "A shadow is not a twin.", "A shadow is no twin.")
    text = run(capsys, "stage", draft, "expanding", code=1)
    assert "stays at skeleton. The author's version is saved as 002-skeleton-edited; " in text
    assert "nothing else changed.\n" in text
    assert "\nReworded, or cut? 1\n" in text
    document = json.loads(run(capsys, "stage", draft, "expanding", "--json", code=1))
    assert (document["asked"], document["stage"]) == ("expanding", "skeleton")
    assert len(document["points"]["uncertain"]) == 1


def test_the_text_is_rendered_from_the_printed_document(capsys):
    draft = baselined()
    edit(draft, "A shadow is not a twin.", "A shadow is no twin.")
    assert_same_dict("draft dossier stage", [str(draft), "expanding"], capsys)


def test_a_refusal_is_printed_on_stderr(capsys):
    assert dossier_cli.main(["stage", str(skeleton()), "expanding"]) == 1
    assert capsys.readouterr().err.startswith("[error] ")


def test_init_says_that_a_skeleton_is_planned(capsys):
    draft = skeleton("# T\n")
    planned = "  a skeleton is planned: "
    argv = ["init", draft, "--genre", "survey", "--skeleton"]
    assert planned in run(capsys, *argv)
    (dossier_dir(draft) / "retrieval.md").unlink()
    assert planned in run(capsys, *argv)


@pytest.mark.parametrize(
    "stage, said",
    [
        ("skeleton-planned", "Stage: skeleton-planned -- write its points, then run"),
        ("skeleton", "survey.md expanding`\n"),
        ("expanding", "dossier stamp"),
        ("draft", "Stage: draft\n"),
        ("revised", "Stage: revised\n"),
    ],
)
def test_status_prints_the_stage_and_the_next_command(capsys, stage, said):
    draft = skeleton()
    set_line(draft, stage)
    assert said in run(capsys, "status", draft)
    assert f"\nStage: {stage}\n" in run(capsys, "status", draft, "--steps")
    draft.unlink()
    assert f"Stage: {stage}" in run(capsys, "status", dossier_dir(draft))


def test_status_of_a_draft_with_no_stage_prints_none(capsys):
    draft = skeleton()
    assert "Stage:" not in run(capsys, "status", draft)
    assert "Stage:" not in run(capsys, "status", draft, "--steps")


def test_stamp_prints_the_stage_and_the_results_still_to_write(capsys):
    draft = skeleton("# T\n\nProse.\n\n**Your result:** r\n")
    text = run(capsys, "stamp", draft)
    assert "  stage: draft\n  your own results are still to write, on line 5\n" in text
    draft.write_text("# T\n\nProse.\n", encoding="utf-8")
    assert "your own results" not in run(capsys, "stamp", draft)


def test_a_refused_stamp_is_on_stderr(capsys):
    draft = skeleton(SURVEY)
    set_line(draft, "skeleton")
    assert dossier_cli.main(["stamp", str(draft)]) == 1
    assert "still has skeleton markers on lines 5, 8, 11, 15." in capsys.readouterr().err
