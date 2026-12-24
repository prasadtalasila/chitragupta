import pytest

from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._heading_mismatch import heading_mismatches
from chitragupta.core.draft.dossier._points_command import build_dossier_points
from chitragupta.core.draft.dossier._stage_command import build_dossier_stage
from chitragupta.core.draft.dossier._status import build_dossier_status
from tests.skeleton_kit import INTEROP, OVERVIEW, SYNC, baselined, dossier_with, edit, skeleton

pytestmark = pytest.mark.usefixtures("isolated_config")

WHY = "Why Twins Need Standards"
STATE = "Keeping State"


def outlined(draft, *headings, picks=None):
    held = picks or {}
    text = "# Mine\n\n" + "".join(
        f"## {heading}\n\nclaim: c\n\n"
        + (f"picks:\n- `{held[heading]}`, p. 1: span\n\n" if heading in held else "")
        for heading in headings
    )
    (dossier_dir(draft) / "outline.md").write_text(text, encoding="utf-8")
    return draft


def written(text, *headings, picks=None, name="topic/survey.md"):
    draft = dossier_with(name, "survey")
    draft.write_text(text, encoding="utf-8")
    return outlined(draft, *headings, picks=picks)


def pairs(draft):
    return [(one["outline"], one["draft"], one["reason"]) for one in heading_mismatches(draft)]


def test_headings_in_both_files_are_no_mismatch_in_any_order():
    assert heading_mismatches(outlined(baselined(), STATE, WHY)) == []


def test_with_no_outline_there_is_none():
    assert heading_mismatches(skeleton()) == []


def test_a_draft_with_no_section_yet_has_none():
    assert heading_mismatches(written("# Title\n", "A", "B")) == []


def test_a_heading_renamed_in_the_draft_is_paired_by_its_points():
    draft = outlined(baselined(), WHY, STATE)
    edit(draft, f"## {STATE}", "## Staying Fresh")
    edit(draft, "**Figure idea:** The levels as a ladder.\n", "\n## Gaps\n\n**Gap:** g\n")
    assert pairs(draft) == [(STATE, "Staying Fresh", "shared_points")]


def test_a_heading_renamed_in_the_outline_is_paired_too():
    draft = outlined(baselined(), WHY, "Staying Fresh")
    assert pairs(draft) == [("Staying Fresh", STATE, "position")]


def test_points_decide_before_citekeys_and_position():
    draft = baselined(
        f"## A\n\n**Point:** one\nx [@{SYNC}]\n\n## B\n\n**Point:** two\nx [@{OVERVIEW}]\n"
    )
    outlined(draft, "A", "B", picks={"A": OVERVIEW, "B": SYNC})
    edit(draft, "## A", "## A2")
    edit(draft, "## B", "## B2")
    assert pairs(draft) == [("A", "A2", "shared_points"), ("B", "B2", "shared_points")]


def test_serving_the_same_objective_is_no_shared_point():
    serves = "**Serves:** Objective 1\n\n"
    draft = baselined(f"## A\n\n{serves}## B\n\n{serves}**Point:** b\n")
    outlined(draft, "A", "B")
    draft.write_text(f"## B\n\n**Point:** b\n\n## Z\n\nz\n\n## A2\n\n{serves}", encoding="utf-8")
    assert pairs(draft) == [("A", None, "no_match")]


def test_prose_is_paired_by_the_citekeys_of_the_picks():
    text = f"# T\n\n## Intro\n\ni\n\n## X\n\nx [@{SYNC}]\n\n## Y\n\ny [@{INTEROP}]\n"
    draft = written(text, "Old", picks={"Old": INTEROP})
    assert pairs(draft) == [("Old", "Y", "shared_citekeys")]


def test_prose_is_paired_by_the_citekeys_the_section_map_recorded():
    text = f"## Intro\n\ni\n\n## X\n\nx [@{SYNC}]\n\n## Y\n\ny [@{INTEROP}]\n"
    draft = written(text, "Old")
    rows = f"| section | citekeys |\n|---|---|\n| Old | `{SYNC}` |\n"
    (dossier_dir(draft) / "sections.md").write_text(rows, encoding="utf-8")
    assert pairs(draft) == [("Old", "X", "shared_citekeys")]


def test_a_tex_draft_is_read_as_latex():
    text = f"\\section{{Intro}}\n\ni\n\n\\section{{New}}\n\nx \\citep{{{SYNC}}}\n"
    draft = written(text, "Old", picks={"Old": SYNC}, name="topic/chapter.tex")
    assert pairs(draft) == [("Old", "New", "shared_citekeys")]


@pytest.mark.parametrize(
    "outline, draft, expected",
    [
        (["A", "Old", "B"], ["Intro", "A", "New", "B", "Gaps"], ("Old", "New", "position")),
        (["A", "Old"], ["Intro", "A", "New", "Gaps"], ("Old", "New", "position")),
        (["Old", "B"], ["Intro", "New", "B"], ("Old", "New", "position")),
        (["Old"], ["New"], ("Old", "New", "position")),
        (["Old"], ["Intro", "New"], ("Old", None, "no_match")),
        (["A", "Old"], ["A"], ("Old", None, "no_match")),
    ],
)
def test_the_heading_beside_the_same_neighbour_is_the_likeliest(outline, draft, expected):
    text = "# T\n\n" + "".join(f"## {heading}\n\nw\n\n" for heading in draft)
    assert pairs(written(text, *outline)) == [expected]


def test_the_title_and_the_references_are_no_candidate():
    text = "# T\n\n## A\n\nw\n\n## References\n\n1. x\n"
    assert pairs(written(text, "A", "Old")) == [("Old", None, "no_match")]


def test_a_draft_heading_is_the_new_name_of_one_section_only():
    text = "## A\n\nw\n\n## New\n\nw\n\n## B\n\nw\n"
    assert pairs(written(text, "A", "Old", "Older", "B")) == [
        ("Old", "New", "position"),
        ("Older", None, "no_match"),
    ]


def test_a_section_the_author_cut_is_not_paired_with_one_the_skeleton_had():
    text = "## A\n\n**Point:** a\n\n## Old\n\n**Point:** o\n\n## Gaps\n\n**Gap:** g\n"
    draft = outlined(baselined(text), "A", "Old")
    edit(draft, "## Old\n\n**Point:** o\n\n", "")
    assert pairs(draft) == [("Old", None, "no_match")]


def test_once_expanded_the_points_are_read_from_the_authors_version():
    draft = outlined(baselined(), WHY, STATE)
    edit(draft, f"## {STATE}", "## Staying Fresh")
    build_dossier_stage(str(draft), "expanding")
    draft.write_text("## Intro\n\nw\n\n## Staying Fresh\n\nProse.\n", encoding="utf-8")
    assert pairs(draft) == [
        (WHY, None, "no_match"),
        (STATE, "Staying Fresh", "shared_points"),
    ]


def test_a_snapshot_that_cannot_be_read_leaves_the_other_evidence():
    draft = outlined(baselined(), WHY, STATE)
    edit(draft, f"## {STATE}", "## Staying Fresh")
    held = dossier_dir(draft) / "versions" / "001-skeleton" / "snapshot.json"
    assert held.is_file()
    held.write_text("{", encoding="utf-8")
    assert pairs(draft) == [(STATE, "Staying Fresh", "position")]


def test_points_status_and_its_json_carry_the_mismatch():
    draft = outlined(baselined(), WHY, STATE)
    edit(draft, f"## {STATE}", "## Staying Fresh")
    expected = heading_mismatches(draft)
    assert len(expected) == 1
    assert build_dossier_points(str(draft))["heading_mismatches"] == expected
    for as_json in (False, True):
        (entry,) = build_dossier_status(str(draft), as_json=as_json)["dossiers"]
        assert entry["heading_mismatches"] == expected
    draft.unlink()
    (entry,) = build_dossier_status(str(dossier_dir(draft)))["dossiers"]
    assert entry["heading_mismatches"] == []
