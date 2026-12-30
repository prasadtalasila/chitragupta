import json

import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from chitragupta.core.draft.dossier._versions import take
from chitragupta.core.draft.snapshots import SKELETON_EDITED
from tests.cli._same_dict import assert_same_dict
from tests.skeleton_kit import INTEROP, OVERVIEW, baselined, edit, skeleton

pytestmark = pytest.mark.usefixtures("isolated_config")


def printed(capsys, *argv):
    assert dossier_cli.main(["points", *map(str, argv)]) == 0
    return capsys.readouterr().out


def test_with_no_snapshot_the_points_are_listed(capsys):
    draft = skeleton("**Point:** alone\n")
    text = printed(capsys, draft)
    assert f"{draft_relpath(draft)}: 1 entry\n" in text
    assert "nothing to compare with" in text
    assert "\nEntries: 1\n  line 1  (no heading): Point: alone\n" in text
    assert "alone -- cites nothing and is not marked (uncited)\n" in text


NOTED = (
    "## A\n\n**Serves:** Objective 1\n\n**Gap:** one\n\n**Not grounded:** Twins save money\n\n"
    f"**Unused pick:** `{OVERVIEW}`, p. 1: a shadow\n"
)
CLAIM = "\nClaims without a source: 1\n  line 7  A: Twins save money\n"
PICK = f"\nPicks not used: 1\n  line 9  A: `{OVERVIEW}`, p. 1: a shadow\n"


def test_claims_and_picks_have_headings_of_their_own(capsys):
    draft = skeleton(NOTED)
    text = printed(capsys, draft)
    assert f"{draft_relpath(draft)}: 3 entries\n" in text
    assert "\nEntries: 1\n  line 5  A: Gap: one\n" in text
    assert CLAIM in text
    assert PICK in text


def test_claims_and_picks_are_listed_beside_a_comparison(capsys):
    draft = baselined(NOTED)
    text = printed(capsys, draft)
    assert f"{draft_relpath(draft)}: 3 entries\n" in text
    assert "\nKept: 1\n" in text
    assert CLAIM in text
    assert PICK in text


def test_an_entry_that_only_serves_an_objective_is_not_counted(capsys):
    draft = skeleton("**Serves:** Objective 1\n")
    assert f"{draft_relpath(draft)}: 0 entries\n" in printed(capsys, draft)


def test_the_changes_are_grouped_by_class(capsys):
    draft = baselined()
    edit(draft, "**Figure idea:** The levels as a ladder.\n", "")
    edit(draft, "A shadow is not a twin.", "A shadow is no twin.")
    edit(draft, "## Why Twins", "## Why All Twins")
    edit(
        draft,
        "## Keeping State\n",
        "## Keeping State\n\nStray prose.\n\n**Point:** Added.\nx (uncited)\n",
    )
    text = printed(capsys, draft)
    assert "4 entries\nCompared with 001-skeleton.\n" in text
    assert "\nReworded, or cut? 2\n" in text
    assert "--settle <id> same" in text
    assert "\nNeither a point nor a one-line entry: 1\n  line 14  Stray prose.\n" in text
    assert "\nNew: 1\n" in text
    assert "is marked (uncited), which a survey may not use" in text


def test_a_cut_a_move_and_a_changed_support_are_printed(capsys):
    draft = baselined()
    edit(
        draft,
        f"\n**Point:** A shadow is not a twin.\nThe taxonomy separates the two [@{OVERVIEW}].\n",
        "",
    )
    edit(draft, "**Figure idea:** The levels as a ladder.\n", "")
    edit(
        draft,
        "A strategy sets it",
        "**Figure idea:** The levels as a ladder.\n\nA strategy sets it",
    )
    edit(draft, f"A field guide lists them [@{INTEROP}].", "")
    text = printed(capsys, draft)
    assert "\nCut: 1\n  line 8  Why Twins Need Standards: Point: A shadow is not a twin.\n" in text
    assert "The levels as a ladder. (was under Why Twins Need Standards)\n" in text
    assert "      now  (none)\n" in text
    assert f"  {OVERVIEW}, {INTEROP}\n" in text


def test_a_point_moved_within_its_section_names_no_other(capsys):
    draft = baselined("## A\n\n**Gap:** one\n\n**Gap:** two\n")
    draft.write_text("## A\n\n**Gap:** two\n\n**Gap:** one\n", encoding="utf-8")
    assert "\nMoved: 1\n  line 3  A: Gap: two\n" in printed(capsys, draft)


def test_a_point_from_before_any_heading_says_so(capsys):
    draft = baselined("**Gap:** one\n\n## A\n\n**Gap:** two\n\n## B\n\n**Gap:** three\n")
    draft.write_text("**Gap:** x\n\n## A\n\n**Gap:** two\n\n**Gap:** one\n", encoding="utf-8")
    assert "Gap: one (was under no heading)\n" in printed(capsys, draft)


def test_objectives_missing_evidence_and_the_snapshot_read_are_printed(capsys):
    text = f"## Before You Start\n\n1. One.\n\n## T\n\n**Point:** a [@{OVERVIEW}]\n"
    draft = baselined(text, genre="textbook-chapter")
    take(draft, trigger=SKELETON_EDITED, label="skeleton-edited")
    edit(dossier_dir(draft) / "scope.md", "- stage: skeleton", "- stage: draft")
    edit(dossier_dir(draft) / "evidence.md", f"## `{OVERVIEW}`", "## gone")
    text = printed(capsys, draft)
    assert ", as kept in 002-skeleton-edited: 1 entry\n" in text
    assert "\nObjectives nothing serves: 1\n  Objective 1: One.\n" in text
    assert f"no evidence.md block for {OVERVIEW}\n" in text


def test_settle_is_repeatable_and_json_is_the_payload(capsys):
    draft = baselined()
    edit(draft, "A shadow is not a twin.", "A shadow is no twin.")
    edit(draft, "Staleness is a budget.", "Staleness is spent.")
    ids = [one["id"] for one in json.loads(printed(capsys, draft, "--json"))["uncertain"]]
    settling = ["--settle", ids[0], "same", "--settle", ids[1], "cut"]
    found = json.loads(printed(capsys, draft, *settling, "--json"))
    assert (len(found["uncertain"]), len(found["cut"])) == (0, 1)
    assert found["command"].endswith(" ".join([*settling, "--json"]))


def test_the_text_is_rendered_from_the_printed_document(capsys):
    draft = baselined()
    edit(draft, "A shadow is not a twin.", "A shadow is no twin.")
    document = assert_same_dict("draft dossier points", [str(draft)], capsys)
    assert len(document["uncertain"]) == 1


def test_a_refusal_is_printed_on_stderr(capsys):
    assert dossier_cli.main(["points", str(skeleton()), "--settle", "x", "maybe"]) == 2
    assert capsys.readouterr().err.startswith("[error] --settle takes an id")
