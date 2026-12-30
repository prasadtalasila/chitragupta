import json

import pytest

from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import DossierError
from chitragupta.core.draft.dossier._points_command import build_dossier_points
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import SKELETON, SKELETON_EDITED, list_versions
from chitragupta.core.refusals import Conflict, NotFound, UsageRefused
from tests.skeleton_kit import INTEROP, SYNC, baselined, dossier_with, edit, set_line, skeleton

pytestmark = pytest.mark.usefixtures("isolated_config")

SHADOW = "A shadow is not a twin."


def faults(found):
    return [(one["entry"]["text"], one["fault"], one["missing"]) for one in found["unsupported"]]


def test_before_any_snapshot_the_points_are_listed_and_nothing_is_compared():
    found = build_dossier_points(str(skeleton()))
    assert (found["stage"], found["baseline"], found["read_from"]) == (None, None, None)
    assert (found["genre"], len(found["entries"])) == ("survey", 4)
    assert found["kept"] == found["new"] == found["unsupported"] == found["prunable"] == []


def test_the_draft_is_compared_with_the_newest_skeleton():
    draft = baselined()
    edit(draft, "**Point:** Staleness is a budget.\n", "**Point:** Staleness is a budget.\nNew. ")
    edit(draft, f"**Point:** {SHADOW}\nThe taxonomy separates", "**Point:** Reworded.\nIt keeps")
    found = build_dossier_points(str(draft))
    assert (found["stage"], found["baseline"]) == ("skeleton", "001-skeleton")
    assert [pair["was"]["text"] for pair in found["uncertain"]] == [SHADOW]
    assert [pair["now"]["text"] for pair in found["support_changed"]] == ["Staleness is a budget."]


def test_a_cut_papers_block_can_be_pruned():
    draft = baselined()
    edit(draft, "**Point:** Interoperability has levels, and each fails in its own way.\n", "")
    edit(draft, f"A field guide lists them [@{INTEROP}].\n", "")
    found = build_dossier_points(str(draft))
    assert ([one["text"][:16] for one in found["cut"]], found["prunable"]) == (
        ["Interoperability"],
        [INTEROP],
    )


def test_a_point_stands_on_its_citation_and_that_keys_evidence_block_alone():
    draft = skeleton()
    target = dossier.dossier_dir(draft)
    outline = target / "outline.md"
    outline.write_text("## Keeping State\n\nclaim: c\n\npicks:\n", encoding="utf-8")
    assert faults(build_dossier_points(str(draft))) == []
    outline.unlink()
    assert faults(build_dossier_points(str(draft))) == []
    edit(draft, f" [@{SYNC}]", "")
    assert faults(build_dossier_points(str(draft))) == [("Staleness is a budget.", "no_source", [])]
    edit(target / "evidence.md", f"## `{INTEROP}`", "## removed")
    assert faults(build_dossier_points(str(draft)))[0][1:] == ("no_evidence", [INTEROP])


@pytest.mark.parametrize(
    "genre, expected",
    [("survey", ["uncited_in_survey"]), ("textbook-chapter", []), ("thesis-chapter", [])],
)
def test_only_a_survey_refuses_uncited(genre, expected):
    draft = skeleton("**Point:** a\nb (uncited)\n\n**Your result:** r\n", genre=genre)
    assert [fault for _, fault, _ in faults(build_dossier_points(str(draft)))] == expected


def test_a_textbook_objective_that_nothing_names_is_reported():
    text = (
        "## Before You Start\n\n1. One.\n2. Two.\n3. Three.\n4. Four.\n5. Five.\n\n"
        "## Teach\n\n**Serves:** Objectives 1 and 2\n\n**Point:** About objective 5.\nx (uncited)\n\n"
        "**Exercise:** Try it (Objectives 3-4).\n"
    )
    draft = skeleton(text, genre="textbook-chapter")
    assert build_dossier_points(str(draft))["objectives_unserved"] == [
        {"number": 5, "text": "Five.", "line": 7}
    ]
    survey = skeleton(text, name="topic/other.md")
    assert build_dossier_points(str(survey))["objectives_unserved"] == []


def test_once_expanded_the_authors_version_is_read_from_its_snapshot():
    draft = baselined()
    edit(draft, f"**Point:** {SHADOW}\n", "**Point:** Mine.\n")
    take(draft, trigger=SKELETON_EDITED, label="skeleton-edited", with_dossier=True)
    scope = dossier.dossier_dir(draft) / "scope.md"
    edit(scope, "- stage: skeleton", "- stage: expanding")
    draft.write_text("# T\n\nProse now.\n", encoding="utf-8")
    found = build_dossier_points(str(draft))
    assert (found["read_from"], found["unparsed"]) == ("002-skeleton-edited", [])
    assert found["approved"] == list_versions(draft)[-1].taken_at
    assert found["uncertain"][0]["now"]["text"] == "Mine."


def test_an_older_skeletons_edited_version_is_not_the_newest_ones():
    draft = baselined()
    for trigger, label in ((SKELETON_EDITED, "skeleton-edited"), (SKELETON, "skeleton-2")):
        take(draft, trigger=trigger, label=label)
    edit(dossier.dossier_dir(draft) / "scope.md", "- stage: skeleton", "- stage: expanding")
    found = build_dossier_points(str(draft))
    assert (found["baseline"], found["read_from"]) == ("003-skeleton-2", None)


class TestSettle:
    def asked(self):
        draft = baselined()
        edit(draft, SHADOW, "A shadow is no twin.")
        return draft, build_dossier_points(str(draft))["uncertain"][0]["id"]

    def test_an_answer_is_kept_and_can_be_changed(self):
        draft, one = self.asked()
        same = build_dossier_points(str(draft), [one, "same"])
        assert (same["uncertain"], same["cut"]) == ([], [])
        assert "--settle" in same["command"]
        cut = build_dossier_points(str(draft), [one, "cut"])
        assert [entry["text"] for entry in cut["cut"]] == [SHADOW]
        held = dossier.dossier_dir(draft) / "skeleton-settled.json"
        assert json.loads(held.read_text("utf-8")) == {one: "cut"}

    @pytest.mark.parametrize("given", [["abc"], ["abc", "maybe"]])
    def test_an_answer_that_is_neither_is_refused(self, given):
        draft, _ = self.asked()
        with pytest.raises(UsageRefused):
            build_dossier_points(str(draft), given)

    def test_an_unknown_id_settles_nothing(self):
        draft, one = self.asked()
        with pytest.raises(NotFound, match="00000000"):
            build_dossier_points(str(draft), [one, "same", "00000000", "cut"])
        assert not (dossier.dossier_dir(draft) / "skeleton-settled.json").exists()

    def test_with_no_snapshot_there_is_nothing_to_settle(self):
        draft = skeleton()
        set_line(draft, "skeleton")
        with pytest.raises(NotFound):
            build_dossier_points(str(draft), ["00000000", "cut"])

    def test_answers_are_taken_only_while_it_is_a_skeleton(self):
        with pytest.raises(Conflict, match="no stage"):
            build_dossier_points(str(skeleton()), ["00000000", "cut"])

    @pytest.mark.parametrize("held", ["{", '{"a": "maybe"}', "[]"])
    def test_a_damaged_answers_file_is_named(self, held):
        draft, _ = self.asked()
        (dossier.dossier_dir(draft) / "skeleton-settled.json").write_text(held, "utf-8")
        with pytest.raises(DossierError, match="skeleton-settled.json"):
            build_dossier_points(str(draft))


def test_a_missing_draft_is_refused():
    with pytest.raises(NotFound):
        build_dossier_points("content/drafts/none.md")


def test_a_stage_that_is_no_stage_reads_as_none():
    draft = skeleton()
    set_line(draft, "nearly")
    assert build_dossier_points(str(draft))["stage"] is None


def test_a_stage_line_under_a_section_is_not_the_drafts_stage():
    draft = skeleton()
    edit(dossier.dossier_dir(draft) / "scope.md", "## Covers\n", "## Covers\n\n- stage: draft\n")
    assert build_dossier_points(str(draft))["stage"] is None


def test_a_dossier_with_no_scope_has_no_stage():
    draft = dossier_with("topic/survey.md", "survey")
    draft.write_text("**Point:** a\n", encoding="utf-8")
    (dossier.dossier_dir(draft) / "scope.md").unlink()
    found = build_dossier_points(str(draft))
    assert (found["stage"], found["genre"]) == (None, None)
