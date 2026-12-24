import os
from pathlib import Path

import pytest

from chitragupta.core.draft.carry import Answers, CarryRefused
from chitragupta.core.draft.carry.apply import apply_carry
from chitragupta.core.draft.carry.assets import _dropped, anchored, canonical, confined
from chitragupta.core.draft.carry.plan import Request, plan_carry
from chitragupta.core.draft.dossier._versions import list_versions
from chitragupta.core.draft.carry.markers import unique
from chitragupta.core.draft.carry.refs import checked, images, renamed_figure, without_image
from chitragupta.core.refusals import UsageRefused
from tests.core.draft.carry.conftest import FIGURE

TWO = "2. Keeping the twin true"


def _figures(draft):
    return draft.parent / "figures"


def test_across_directories_both_figure_forms_and_the_image_are_copied(sample, elsewhere):
    plan = plan_carry(sample.survey, elsewhere, Request(section=TWO))
    made = _figures(elsewhere)
    assert {path for path in plan.created if path.parent == made} == {
        made / "sync-loop.tex",
        made / "sync-loop.txt",
        made / "cell.png",
    }
    assert plan.writes[made / "cell.png"] == b"\x89PNG cell"
    assert [f["action"] for f in plan.files] == ["copied", "copied"]


def test_identical_bytes_already_beside_the_target_are_reused(sample, elsewhere):
    made = _figures(elsewhere)
    made.mkdir()
    for name in ("sync-loop.tex", "sync-loop.txt", "cell.png"):
        (made / name).write_bytes((_figures(sample.survey) / name).read_bytes())
    plan = plan_carry(sample.survey, elsewhere, Request(section=TWO))
    assert [f["action"] for f in plan.files] == ["reused", "reused"]
    assert not any(path.parent == made for path in plan.writes)
    assert plan.choices == []


def test_different_bytes_take_the_first_free_number_and_the_text_follows(sample, elsewhere):
    made = _figures(elsewhere)
    made.mkdir()
    (made / "sync-loop.tex").write_text("other\n", encoding="utf-8", newline="\n")
    (made / "sync-loop-2.txt").write_text("taken\n", encoding="utf-8", newline="\n")
    (made / "cell.png").write_bytes(b"other")
    survey = sample.survey.read_text(encoding="utf-8")
    sample.survey.write_text(
        survey.replace("## 3.", "As <!-- figureref: sync-loop --> shows.\n\n## 3."),
        "utf-8",
        newline="\n",
    )
    plan = plan_carry(sample.survey, elsewhere, Request(section=TWO))
    assert [(f["action"], f["target"]) for f in plan.files] == [
        ("renamed", "figures/sync-loop-3"),
        ("renamed", "figures/cell-2.png"),
    ]
    assert "<!-- figure: figures/sync-loop-3 -->" in plan.text
    assert "<!-- figureref: sync-loop-3 -->" in plan.text
    assert "![Cell layout](figures/cell-2.png)" in plan.text
    assert made / "sync-loop-3.tex" in plan.created
    assert [c["choice"] for c in plan.choices] == ["figure clash", "image clash"]


def test_a_figure_the_target_already_shows_is_dropped_with_its_caption(sample):
    chapter = sample.chapter.read_text(encoding="utf-8")
    sample.chapter.write_text(chapter + "\n" + FIGURE, encoding="utf-8", newline="\n")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO))
    assert plan.files[0]["action"] == "dropped"
    assert "figures/sync-loop" not in plan.text
    assert "The synchronisation loop" not in plan.text
    assert plan.choices == [
        {
            "choice": "figure already shown",
            "subject": "figures/sync-loop",
            "taken": "drop",
            "default": True,
            "flag": "--on-duplicate-figure",
            "others": ["keep"],
        }
    ]


def test_a_move_leaves_a_dropped_figure_in_the_source_and_says_so(sample):
    chapter = sample.chapter.read_text(encoding="utf-8")
    sample.chapter.write_text(chapter + "\n" + FIGURE, encoding="utf-8", newline="\n")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO, move=True))
    assert plan.files[0]["action"] == "dropped"
    source = plan.writes[sample.survey].decode("utf-8")
    assert FIGURE in source and "## 2. Keeping" not in source
    assert plan.writes[sample.chapter].decode("utf-8").count(FIGURE) == 1
    assert (
        "Figure figures/sync-loop stays in the source: the target already shows it."
        in plan.checklist
    )


def test_a_dropped_figure_with_no_caption_takes_only_its_marker(sample):
    survey = sample.survey.read_text(encoding="utf-8")
    sample.survey.write_text(
        survey.replace("The synchronisation loop of a twin.\n", ""), "utf-8", newline="\n"
    )
    chapter = sample.chapter.read_text(encoding="utf-8")
    sample.chapter.write_text(
        chapter + "\n<!-- figure: figures/sync-loop -->\n", "utf-8", newline="\n"
    )
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO))
    assert "figures/sync-loop" not in plan.text
    assert "\n\n\n" not in plan.text


def test_a_selection_that_is_only_a_figure_the_target_shows_is_refused(sample):
    chapter = sample.chapter.read_text(encoding="utf-8")
    sample.chapter.write_text(chapter + "\n" + FIGURE, encoding="utf-8", newline="\n")
    line = sample.survey.read_text(encoding="utf-8").splitlines().index(FIGURE.splitlines()[0]) + 1
    with pytest.raises(CarryRefused, match="nothing is left"):
        plan_carry(sample.survey, sample.chapter, Request(blocks=f"{line}-{line}"))


def test_missing_files_are_carried_as_markers_with_a_warning(sample, elsewhere):
    for name in ("sync-loop.tex", "sync-loop.txt", "cell.png"):
        (_figures(sample.survey) / name).unlink()
    plan = plan_carry(sample.survey, elsewhere, Request(section=TWO))
    assert [f["action"] for f in plan.files] == ["missing", "missing"]
    assert len([w for w in plan.warnings if "beside the source" in w]) == 2


@pytest.mark.parametrize("ref", ["../up", "C:/x", "a\\b", "/abs"])
def test_an_unsafe_path_is_refused(ref):
    with pytest.raises(CarryRefused, match="Windows"):
        checked(ref, "figure")


def test_an_unsafe_marker_in_the_selection_refuses_the_carry(sample, elsewhere):
    survey = sample.survey.read_text(encoding="utf-8")
    sample.survey.write_text(
        survey.replace("figures/sync-loop", "../sync-loop"), "utf-8", newline="\n"
    )
    with pytest.raises(CarryRefused, match="'../sync-loop'"):
        plan_carry(sample.survey, elsewhere, Request(section=TWO))


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlinked_figure_is_refused(sample, elsewhere, tmp_path):
    figure = _figures(sample.survey) / "sync-loop.tex"
    outside = tmp_path / "outside.tex"
    outside.write_bytes(figure.read_bytes())
    figure.unlink()
    figure.symlink_to(outside)
    with pytest.raises(CarryRefused, match="symlink"):
        plan_carry(sample.survey, elsewhere, Request(section=TWO))


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlink_where_the_target_file_would_go_is_refused(sample, elsewhere, tmp_path):
    made = _figures(elsewhere)
    made.mkdir()
    (made / "cell.png").symlink_to(tmp_path)
    with pytest.raises(CarryRefused, match="symlink"):
        plan_carry(sample.survey, elsewhere, Request(section=TWO))


def test_a_url_image_is_not_a_file_and_a_renamed_figure_keeps_other_refs():
    text = "<!-- figure: figures/a -->\n<!-- figure: figures/b -->\n<!-- figureref: b -->\n"
    assert renamed_figure(text, "figures/a", "figures/a") == text
    assert renamed_figure(text, "figures/a", "figures/a-2").startswith(
        "<!-- figure: figures/a-2 -->\n<!-- figure: figures/b -->"
    )
    assert images("![x](https://a/b.png) ![y](<my pic.png>) ![z](a%20b.png)") == [
        "my pic.png",
        "a%20b.png",
    ]


def test_two_figures_with_one_id_never_share_a_file_beside_the_target(sample, elsewhere):
    nested = _figures(sample.survey) / "other"
    nested.mkdir()
    (nested / "sync-loop.tex").write_text("another loop\n", encoding="utf-8", newline="\n")
    survey = sample.survey.read_text(encoding="utf-8")
    second = "<!-- figure: figures/other/sync-loop -->\nA second loop.\n\n"
    sample.survey.write_text(survey.replace("![Cell", second + "![Cell"), "utf-8", newline="\n")
    plan = plan_carry(sample.survey, elsewhere, Request(section=TWO))
    assert [f["target"] for f in plan.files[:2]] == ["figures/sync-loop", "figures/sync-loop-2"]
    assert plan.writes[_figures(elsewhere) / "sync-loop-2.tex"] == b"another loop\n"


def _snapshot_of(root):
    return {path: path.read_bytes() for path in root.rglob("*") if path.is_file()}


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlinked_figures_directory_in_the_target_is_refused(sample, elsewhere, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    _figures(elsewhere).symlink_to(outside)
    with pytest.raises(CarryRefused, match="through a symlink"):
        plan_carry(sample.survey, elsewhere, Request(section=TWO))
    assert list(outside.iterdir()) == []


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_source_marker_resolving_outside_the_source_is_refused(sample, elsewhere, tmp_path):
    outside = tmp_path / "outside"
    outside.mkdir()
    (outside / "sync-loop.tex").write_text("x\n", encoding="utf-8", newline="\n")
    (_figures(sample.survey) / "link").symlink_to(outside)
    survey = sample.survey.read_text(encoding="utf-8")
    sample.survey.write_text(
        survey.replace("figures/sync-loop", "figures/link/sync-loop"), "utf-8", newline="\n"
    )
    before = _snapshot_of(elsewhere.parent)
    with pytest.raises(CarryRefused, match="outside"):
        plan_carry(sample.survey, elsewhere, Request(section=TWO))
    assert _snapshot_of(elsewhere.parent) == before


@pytest.mark.skipif(os.name == "nt", reason="symlinks need privileges on Windows")
def test_a_symlink_appearing_after_the_plan_is_refused_at_apply(sample, elsewhere, tmp_path):
    plan = plan_carry(sample.survey, elsewhere, Request(section=TWO))
    outside = tmp_path / "outside"
    outside.mkdir()
    _figures(elsewhere).symlink_to(outside)
    before = elsewhere.read_bytes()
    with pytest.raises(CarryRefused, match="through a symlink"):
        apply_carry(plan)
    assert list(outside.iterdir()) == []
    assert elsewhere.read_bytes() == before
    assert list_versions(elsewhere) == []


def test_a_path_outside_or_climbing_out_of_the_directory_is_refused(tmp_path):
    with pytest.raises(CarryRefused):
        confined(tmp_path / "a" / ".." / ".." / "x", tmp_path)
    with pytest.raises(CarryRefused):
        confined(tmp_path.parent / "x", tmp_path)
    assert confined(tmp_path / "a" / "b", tmp_path) == tmp_path / "a" / "b"


def _clashing(sample, elsewhere):
    made = _figures(elsewhere)
    made.mkdir()
    (made / "sync-loop.tex").write_text("other\n", encoding="utf-8", newline="\n")
    (made / "cell.png").write_bytes(b"other")


def test_reuse_points_the_carried_text_at_the_target_files(sample, elsewhere):
    _clashing(sample, elsewhere)
    plan = plan_carry(
        sample.survey, elsewhere, Request(section=TWO, answers=Answers(on_clash="reuse"))
    )
    assert [(f["action"], f["target"]) for f in plan.files] == [
        ("reused", "figures/sync-loop"),
        ("reused", "figures/cell.png"),
    ]
    assert not any(path.parent == _figures(elsewhere) for path in plan.writes)
    assert [(c["taken"], c["default"]) for c in plan.choices] == [
        ("reuse", False),
        ("reuse", False),
    ]


def test_omit_leaves_the_figure_and_the_image_out(sample, elsewhere):
    _clashing(sample, elsewhere)
    plan = plan_carry(
        sample.survey, elsewhere, Request(section=TWO, answers=Answers(on_clash="omit"))
    )
    assert [f["action"] for f in plan.files] == ["omitted", "omitted"]
    assert "sync-loop" not in plan.text and "cell.png" not in plan.text
    assert "\n\n\n" not in plan.text
    assert any("left out" in w for w in plan.warnings)
    assert "Figures and images" not in "".join(plan.appends.values())


def test_an_omitted_figure_stays_in_a_moved_source(sample, elsewhere):
    _clashing(sample, elsewhere)
    answers = Answers(on_clash="omit")
    plan = plan_carry(sample.survey, elsewhere, Request(section=TWO, move=True, answers=answers))
    source = plan.writes[sample.survey].decode("utf-8")
    assert FIGURE in source and "## 2. Keeping" not in source


def test_an_omitted_image_inside_a_paragraph_keeps_the_paragraph():
    text = "Before ![a](figures/cell.png) after.\n\n![b](figures/cell.png)\n\nEnd.\n"
    assert without_image(text, "figures/cell.png") == "Before  after.\n\nEnd.\n"


def test_keep_places_a_second_marker_for_a_figure_the_target_shows(sample):
    chapter = sample.chapter.read_text(encoding="utf-8")
    sample.chapter.write_text(chapter + "\n" + FIGURE, encoding="utf-8", newline="\n")
    answers = Answers(on_duplicate_figure="keep")
    plan = plan_carry(sample.survey, sample.chapter, Request(section=TWO, answers=answers))
    assert plan.files[0]["action"] == "shared"
    assert FIGURE in plan.text
    assert plan.choices[0]["taken"] == "keep" and plan.choices[0]["others"] == ["drop"]


def test_an_unknown_answer_is_bad_usage():
    with pytest.raises(UsageRefused, match="--on-clash takes one of rename, reuse, omit"):
        Answers(on_clash="overwrite")


def test_a_table_id_shown_in_fenced_code_is_neither_declared_nor_renamed():
    text = "```markdown\n<!-- table: results -->\n<!-- tableref: results -->\n```\n"
    assert unique(text, "<!-- table: results -->\n") == (text, [])
    shown = "<!-- table: results -->\n\n```\n<!-- table: results -->\n```\n"
    new, renames = unique(shown, "```\n<!-- table: results -->\n```\n")
    assert (new, renames) == (shown, [])


def test_a_table_or_equation_id_the_target_declares_takes_the_first_free_number():
    target = "<!-- table: a -->\n<!-- table: a-2 -->\n<!-- equation: e -->\n"
    text = (
        ": Cap.\n<!-- table: a -->\n\nSee <!-- tableref: a --> and <!-- equationref: e -->.\n\n"
        "<!-- equation: e -->\n<!-- figure: figures/a -->\n"
    )
    new, renames = unique(text, target)
    assert "<!-- table: a-3 -->" in new and "<!-- tableref: a-3 -->" in new
    assert "<!-- equation: e-2 -->" in new and "<!-- equationref: e-2 -->" in new
    assert "<!-- figure: figures/a -->" in new
    assert renames == [
        "The carried table a is a-3: the target declares a already.",
        "The carried equation e is e-2: the target declares e already.",
    ]


def test_dropping_a_figure_shown_twice_takes_out_every_marker_and_caption():
    text = (
        "<!-- figure: figures/sync-loop -->\nThe loop.\n\nBetween.\n\n"
        "<!-- figure: figures/sync-loop -->\nThe loop again.\n"
    )
    assert _dropped(text, "figures/sync-loop") == "Between.\n"


def test_a_path_outside_the_project_keeps_its_spelling(sample):
    outside = Path(os.sep) / "nowhere" / "notes.md"
    assert canonical(outside) == anchored(outside)


def test_a_path_inside_the_project_is_spelled_from_its_root(sample):
    assert canonical(sample.survey) == sample.survey
