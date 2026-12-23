import json

import pytest

from chitragupta.cli import review as review_main
from chitragupta.core import config, review
from chitragupta.core.draft.dossier import FEEDBACK_JSON, dossier_dir
from chitragupta.core.review import feedback
from tests.cli._same_dict import assert_same_dict
from tests.conftest import add_citable

SYNC = "sample_dt_sync_2023"


@pytest.fixture
def draft(ledger_con):
    add_citable(ledger_con, SYNC, title="s")
    path = config.DRAFTS_DIR / "dt" / "survey.md"
    path.parent.mkdir(parents=True)
    path.write_text(f"## One\n\nIt drifts\nslowly [@{SYNC}]. It stops.\n", encoding="utf-8")
    dossier_dir(path).mkdir(parents=True)
    return path


def hand_over(draft, *comments, section="One"):
    raw = {"section": section, "comments": comments}
    (dossier_dir(draft) / FEEDBACK_JSON).write_text(json.dumps(raw), encoding="utf-8")


def test_feedback_is_a_verb_and_no_aid():
    assert "feedback" in review_main.VERBS
    assert "feedback" not in review.AIDS


def test_the_json_and_the_text_hold_the_same_comments(draft, capsys):
    comments = [
        {"kind": "rewrite", "quote": f"It drifts slowly [@{SYNC}].", "text": "It drifts."},
        {"kind": "note", "quote": "It stops.", "text": "Say when."},
        {"kind": "note", "quote": "Nowhere.", "text": "Lost."},
    ]
    hand_over(draft, *comments)
    document = assert_same_dict(
        "review feedback", [str(draft)], capsys, between=lambda: hand_over(draft, *comments)
    )
    assert document["verb"] == "review feedback"
    from chitragupta.cli.review.feedback import render_text

    text = render_text(document)
    assert f"1. line 3  rewrite\n   “It drifts slowly [@{SYNC}].”\n   → It drifts.\n" in text
    assert f"   ! Drops the citation [@{SYNC}]" in text
    assert "2. line 4  note\n   “It stops.”\n   Say when." in text
    assert (
        "Comment 3 of those given was left out: its quote is not in the draft as written.\n" in text
    )


def test_ground_allows_the_kept_papers(draft, ledger_con, capsys):
    kept = "sample_dt_overview_2024"
    add_citable(ledger_con, kept, title="o")
    body = f"## `{kept}`\n\nclaim: twins stop\n"
    (dossier_dir(draft) / "evidence.md").write_text(body, encoding="utf-8")
    comment = {"kind": "rewrite", "quote": "It stops.", "text": f"It halts [@{kept}]."}
    for flags, count in (([], 0), (["--ground"], 1)):
        hand_over(draft, comment)
        assert review_main.main(["feedback", str(draft), "--json", *flags]) == 0
        said = json.loads(capsys.readouterr().out)
        assert (said["ground"], len(said["comments"])) == (bool(flags), count)


def test_text_above_the_first_section_is_named_so(draft, capsys):
    draft.write_text("Opening words.\n", encoding="utf-8")
    hand_over(draft, {"kind": "note", "quote": "Opening words.", "text": "x"}, section=None)
    assert review_main.main(["feedback", str(draft)]) == 0
    said = capsys.readouterr().out
    assert "Feedback on the text above the first section" in said
    assert said.split("\n")[0].endswith(": 1 comment")


def test_a_missing_handoff_is_a_refusal(draft, capsys):
    assert review_main.main(["feedback", str(draft)]) == 1
    assert "Write feedback.json" in capsys.readouterr().err


def test_help_shows_the_handoffs_shape(capsys):
    with pytest.raises(SystemExit):
        review_main.main(["feedback", "--help"])
    said = capsys.readouterr().out
    assert '"comments": [{"kind": "question"' in said
    assert f"At most {feedback.MAX_COMMENTS} comments" in said
