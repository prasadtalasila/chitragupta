import json

import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.cli.draft._dossier_run import RENDERS
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _picks, dossier_dir
from chitragupta.core.draft.paper_passages import paper_passages, passage_digest
from tests.cli._refusal import refusal_in
from tests.cli._same_dict import assert_same_dict
from tests.core.draft.test_dossier_picks import OUTLINE, SURVEY
from tests.kits.draft import versioned_draft
from tests.webapp._papers import FACTORY, OVERVIEW, SYNC, write
from tests.webapp._tree import tree_state


@pytest.fixture
def outlined(isolated_config):
    write((OVERVIEW, SYNC, FACTORY))
    draft = versioned_draft(text=SURVEY)
    dossier.init(draft, "survey")
    (dossier_dir(draft) / "outline.md").write_text(OUTLINE, encoding="utf-8")
    return draft


def _digest(index=1, key=OVERVIEW):
    return passage_digest(paper_passages(key)["passages"][index]["text"])


def _options(index=1, key=OVERVIEW, digest=None):
    prefix = digest or _digest(index, key)[:8]
    return [
        "--heading",
        "Failure modes",
        "--citekey",
        key,
        "--passage",
        str(index),
        "--digest",
        prefix,
    ]


def _json(argv, capsys):
    code = dossier_cli.main(["pick", *argv, "--json"])
    return code, json.loads(capsys.readouterr().out)


def test_targets_are_the_outlines_sections(outlined, capsys):
    code, document = _json([str(outlined)], capsys)
    assert code == 0
    assert document["targets"] == _picks.pick_targets(outlined)
    assert document["would_add"] is None
    assert document["verb"] == "draft dossier pick"


def test_the_four_options_without_apply_show_the_line_and_write_nothing(outlined, capsys):
    before = tree_state(outlined.parent.parent)
    code, document = _json([str(outlined), *_options()], capsys)
    assert code == 0
    assert document["would_add"] == _picks.pick_line(_picks.chosen(OVERVIEW, 1, _digest()))
    assert tree_state(outlined.parent.parent) == before


def test_apply_files_the_pick(outlined, capsys):
    code, document = _json([str(outlined), *_options(), "--apply"], capsys)
    assert code == 0
    assert document["added"] is True
    assert document["command"].endswith(" --apply --json")
    assert document["entry"] in (dossier_dir(outlined) / "outline.md").read_text("utf-8")


@pytest.mark.parametrize("dropped", ["--heading", "--citekey", "--passage", "--digest"])
def test_apply_without_one_option_is_exit_2_and_writes_nothing(outlined, capsys, dropped):
    options = _options()
    at = options.index(dropped)
    del options[at : at + 2]
    before = tree_state(outlined.parent.parent)
    assert dossier_cli.main(["pick", str(outlined), *options, "--apply"]) == 2
    assert "or none of them" in capsys.readouterr().err
    assert tree_state(outlined.parent.parent) == before


def test_apply_without_a_draft_is_exit_2(outlined, capsys):
    assert dossier_cli.main(["pick", *_options(), "--apply"]) == 2
    assert "--apply needs the draft" in capsys.readouterr().err


def test_a_short_digest_is_exit_2(outlined, capsys):
    assert dossier_cli.main(["pick", str(outlined), *_options(digest="abc"), "--apply"]) == 2
    assert "8 to 64" in capsys.readouterr().err


def test_a_whole_page_is_refused_as_not_quotable(outlined, capsys):
    options = _options(0, FACTORY, _digest(0, FACTORY)[:8])
    code = dossier_cli.main(["pick", str(outlined), *options, "--apply", "--json"])
    refusal_in(capsys.readouterr().out, "draft dossier pick", "usage", 2)
    assert code == 2


def test_an_index_past_the_last_passage_is_not_found(outlined, capsys):
    count = len(paper_passages(OVERVIEW)["passages"])
    options = _options(1, OVERVIEW, _digest()[:8])
    options[options.index("--passage") + 1] = str(count)
    code = dossier_cli.main(["pick", str(outlined), *options, "--apply", "--json"])
    refusal_in(capsys.readouterr().out, "draft dossier pick", "not_found", 1)
    assert code == 1


def test_a_changed_paper_is_a_conflict(outlined, capsys):
    other = "0" * 8 if not _digest().startswith("0" * 8) else "1" * 8
    code = dossier_cli.main(["pick", str(outlined), *_options(digest=other), "--apply", "--json"])
    refusal_in(capsys.readouterr().out, "draft dossier pick", "conflict", 1)
    assert code == 1


def test_the_targets_text_is_rendered_from_the_printed_document(outlined, capsys):
    document = assert_same_dict("draft dossier pick", [str(outlined)], capsys)
    assert len(document["targets"]["sections"]) == 2


def test_the_targets_text_names_each_section_and_its_picks(outlined, capsys):
    assert dossier_cli.main(["pick", str(outlined)]) == 0
    out = capsys.readouterr().out
    assert "1. Failure modes (0 picks)" in out
    assert "2. Gaps (0 picks)" in out


def test_the_added_text_names_the_section_and_the_line(outlined, capsys):
    assert dossier_cli.main(["pick", str(outlined), *_options(), "--apply"]) == 0
    out = capsys.readouterr().out
    assert "Picked into §1 Failure modes" in out
    assert f"`{OVERVIEW}`" in out


def test_a_repeated_pick_says_nothing_was_added(outlined, capsys):
    dossier_cli.main(["pick", str(outlined), *_options(), "--apply"])
    capsys.readouterr()
    assert dossier_cli.main(["pick", str(outlined), *_options(), "--apply"]) == 0
    assert "Already picked under §1" in capsys.readouterr().out


def test_the_preview_text_shows_the_line_it_would_add(outlined, capsys):
    assert dossier_cli.main(["pick", str(outlined), *_options()]) == 0
    assert "Would add:\n  - `" in capsys.readouterr().out


def test_with_no_draft_the_text_names_each_draft_without_a_dossier():
    payload = {"view": "targets", "targets": None, "would_add": None, "undossiered": ["a.md"]}
    assert RENDERS["pick"](payload) == "No dossier yet: a.md\n"


def test_a_draft_outside_content_drafts_is_an_error_line_not_a_traceback(
    outlined, capsys, tmp_path
):
    elsewhere = tmp_path / "elsewhere.md"
    elsewhere.write_text("# Elsewhere\n", encoding="utf-8")
    assert dossier_cli.main(["pick", str(elsewhere)]) == 1
    assert capsys.readouterr().err.startswith("[error] ")
