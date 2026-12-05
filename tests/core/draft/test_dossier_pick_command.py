import json
import sys

import pytest

from chitragupta.core.draft.dossier import _pick_command, _picks, dossier_dir, draft_relpath
from chitragupta.core.draft.paper_passages import paper_passages, passage_digest
from chitragupta.core.policy import scope
from chitragupta.core.refusals import Conflict, UsageRefused, WriteScopeRefused
from tests.core.draft.test_dossier_picks import OUTLINE
from tests.webapp._papers import OVERVIEW
from tests.webapp._tree import tree_state

NONCE = "0123456789abcdef"


@pytest.fixture
def outlined(drafted):
    (dossier_dir(drafted) / "outline.md").write_text(OUTLINE, encoding="utf-8")
    return drafted


def _digest(index=1, key=OVERVIEW):
    return passage_digest(paper_passages(key)["passages"][index]["text"])


def _pick(draft, digest=None, **extra):
    return _pick_command.build_dossier_pick(
        str(draft), "Failure modes", OVERVIEW, 1, digest or _digest(), apply=True, **extra
    )


@pytest.mark.usefixtures("drafted")
@pytest.mark.parametrize("length", [8, 20, 64])
def test_a_prefix_of_eight_or_more_digits_names_the_passage(length):
    pick = _picks.chosen_by_prefix(OVERVIEW, 1, _digest()[:length])
    assert pick == _picks.chosen(OVERVIEW, 1, _digest())


@pytest.mark.usefixtures("drafted")
@pytest.mark.parametrize("digest", ["abc", "a" * 7, "zzzzzzzz", "ABCDEF12", "a" * 65])
def test_a_digest_that_is_not_eight_to_64_lower_hex_digits_is_a_usage_refusal(digest):
    with pytest.raises(UsageRefused, match="8 to 64"):
        _picks.chosen_by_prefix(OVERVIEW, 1, digest)


@pytest.mark.usefixtures("drafted")
def test_a_prefix_of_another_text_is_the_changed_paper_conflict():
    other = "0" * 8 if not _digest().startswith("0" * 8) else "1" * 8
    with pytest.raises(Conflict, match="changed since it was shown"):
        _picks.chosen_by_prefix(OVERVIEW, 1, other)


def test_targets_without_a_draft_list_only_the_undossiered(drafted):
    payload = _pick_command.build_dossier_pick()
    assert payload["targets"] is None
    assert payload["would_add"] is None
    assert payload["undossiered"] == _picks.undossiered()


def test_targets_name_the_sections_and_the_line_a_pick_would_add(outlined):
    before = tree_state(outlined.parent.parent)
    payload = _pick_command.build_dossier_pick(
        str(outlined), "Failure modes", OVERVIEW, 1, _digest()[:8]
    )
    assert payload["targets"] == _picks.pick_targets(outlined)
    assert payload["would_add"] == _picks.pick_line(_picks.chosen(OVERVIEW, 1, _digest()))
    assert tree_state(outlined.parent.parent) == before


def test_a_pick_files_the_line_under_its_section(outlined):
    payload = _pick(outlined, _digest()[:8])
    assert payload["added"] is True
    assert payload["entry"] in (dossier_dir(outlined) / "outline.md").read_text("utf-8")


def test_a_second_identical_pick_adds_nothing(outlined):
    _pick(outlined)
    outline = dossier_dir(outlined) / "outline.md"
    before = outline.read_bytes()
    assert _pick(outlined)["added"] is False
    assert outline.read_bytes() == before


def test_a_person_picking_where_no_outline_exists_writes_the_skeleton_first(drafted):
    payload = _pick(drafted, write_scope=scope.UNRESTRICTED)
    assert payload["skeleton"] is True
    assert (dossier_dir(drafted) / "outline.md").is_file()


def _approved(scope_file, monkeypatch, draft):
    words = ["-m", "chitragupta.draft", "dossier", "pick", draft_relpath(draft), "--apply"]
    monkeypatch.setattr(sys, "orig_argv", ["python", *words])
    scope_file.write_text(f"read\nonce {NONCE} {json.dumps(words)}\n", encoding="utf-8")


def test_an_approved_agents_pick_where_no_outline_exists_is_refused_and_writes_nothing(
    drafted, scope_file, monkeypatch
):
    _approved(scope_file, monkeypatch, drafted)
    before = tree_state(drafted.parent.parent)
    with pytest.raises(WriteScopeRefused, match="draft dossier skeleton"):
        _pick(drafted)
    assert tree_state(drafted.parent.parent) == before


def test_an_approved_agents_pick_into_an_existing_outline_is_filed(
    outlined, scope_file, monkeypatch
):
    _approved(scope_file, monkeypatch, outlined)
    assert _pick(outlined)["added"] is True


def test_an_unapproved_agents_pick_is_the_scopes_refusal(outlined, scope_file):
    scope_file.write_text("read\n", encoding="utf-8")
    with pytest.raises(WriteScopeRefused, match="may only read"):
        _pick(outlined)


def test_a_read_only_conversations_pick_is_the_scopes_refusal(outlined):
    before = tree_state(outlined.parent.parent)
    with pytest.raises(WriteScopeRefused, match="may only read"):
        _pick(outlined, write_scope=scope.READ)
    assert tree_state(outlined.parent.parent) == before


def test_a_pick_on_another_draft_is_the_scopes_refusal(outlined):
    with pytest.raises(WriteScopeRefused, match="does not cover"):
        _pick(outlined, write_scope=scope.Scope(draft="content/drafts/dt/other.md"))


@pytest.mark.parametrize(
    "given",
    [
        {"draft": None},
        {"heading": None},
        {"citekey": None},
        {"passage": None},
        {"digest": None},
    ],
)
def test_apply_without_the_draft_or_any_pick_option_is_a_usage_refusal(outlined, given):
    values = {
        "draft": str(outlined),
        "heading": "Failure modes",
        "citekey": OVERVIEW,
        "passage": 1,
        "digest": _digest(),
        **given,
    }
    before = tree_state(outlined.parent.parent)
    with pytest.raises(UsageRefused):
        _pick_command.build_dossier_pick(**values, apply=True)
    assert tree_state(outlined.parent.parent) == before


def test_some_but_not_all_pick_options_is_a_usage_refusal(outlined):
    with pytest.raises(UsageRefused, match="or none of them"):
        _pick_command.build_dossier_pick(str(outlined), "Failure modes")


@pytest.mark.parametrize(
    "heading",
    ["Gaps\n## Injected", "Gaps\r", "Tab\there", "", "   ", "#Gaps", "\x00", " Failure modes "],
)
def test_a_heading_that_is_not_one_line_of_printable_text_is_refused(outlined, heading):
    before = tree_state(outlined.parent.parent)
    with pytest.raises(UsageRefused, match="one line"):
        _pick_command.build_dossier_pick(str(outlined), heading, OVERVIEW, 1, _digest(), apply=True)
    assert tree_state(outlined.parent.parent) == before
