import json
import shlex

import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.cli.draft._dossier_outline_edits import render_rename_heading
from chitragupta.core.draft.dossier import dossier_dir, draft_relpath
from tests.cli._same_dict import assert_same_dict
from tests.skeleton_kit import SYNC, baselined, edit

pytestmark = pytest.mark.usefixtures("isolated_config")

STATE = "Keeping State"
OUTLINE = f"## Why Twins Need Standards\n\nclaim: c\n\n## {STATE}\n\npicks:\n- `{SYNC}`, p. 1: s\n"


@pytest.fixture
def draft():
    found = baselined()
    (dossier_dir(found) / "outline.md").write_text(OUTLINE, encoding="utf-8")
    edit(found, f"## {STATE}", "## Author's State")
    evidence = dossier_dir(found) / "evidence.md"
    text = evidence.read_text(encoding="utf-8")
    evidence.write_text(f"{text}- figures ({STATE}): Figure 1 of [@{SYNC}]\n", encoding="utf-8")
    return found


def printed(capsys, *argv):
    assert dossier_cli.main([str(word) for word in argv]) == 0
    return capsys.readouterr().out


@pytest.mark.parametrize("verb", ["points", "status"])
def test_a_mismatch_prints_the_command_that_renames_it(draft, capsys, verb):
    text = printed(capsys, verb, draft)
    assert "\nOutline headings the draft does not have: 1\n" in text
    assert "  Keeping State -- now Author's State? To rename it in the outline:\n" in text
    assert (
        f"    python -m chitragupta.draft dossier rename-heading {shlex.quote(draft_relpath(draft))} "
        "--from 'Keeping State' --to 'Author'\"'\"'s State' --apply\n"
    ) in text


def test_a_heading_nothing_fits_says_so(draft, capsys):
    edit(dossier_dir(draft) / "outline.md", f"## {STATE}", "## Elsewhere\n\nclaim: x\n\n## Lost")
    assert "  Elsewhere -- no heading of the draft fits\n" in printed(capsys, "points", draft)


def test_a_rename_is_a_dry_run_until_it_is_applied(draft, capsys):
    argv = ["rename-heading", draft, "--from", STATE, "--to", "Author's State"]
    said = "from  Keeping State\n  to    Author's State\n  and in evidence.md, on 1 `figures"
    dry = printed(capsys, *argv)
    assert dry.startswith("Would rename in ") and said in dry and "Dry run" in dry
    done = printed(capsys, *argv, "--apply")
    assert done.startswith("Renamed in ") and said in done and "Dry run" not in done
    assert "Outline headings the draft does not have" not in printed(capsys, "status", draft)


def test_a_file_still_to_be_placed_is_printed(draft, capsys):
    argv = ["rename-heading", draft, "--from", STATE, "--to", "Author's State", "--json"]
    document = json.loads(printed(capsys, *argv))
    left = [{"path": "content/x", "reason": "held"}]
    text = render_rename_heading(document | {"figures": 0, "unplaced": left})
    assert "still to be placed: content/x." in text and "evidence.md" not in text


def test_a_pick_is_dropped_by_the_digest_outline_json_gives(draft, capsys):
    outline = json.loads(printed(capsys, "outline", draft, "--json"))
    (pick,) = outline["sections"][1]["picks"]
    argv = ["drop-pick", draft, "--heading", STATE, "--citekey", SYNC, "--digest", pick["digest"]]
    dry = printed(capsys, *argv)
    assert dry.startswith("Would remove from `Keeping State` in ") and "Dry run" in dry
    assert "its picks: label" in dry and "dossier prune" not in dry
    edit(draft, f" [@{SYNC}]", "")
    done = printed(capsys, *argv, "--apply")
    assert done.startswith("Removed from ") and f"- `{SYNC}`, p. 1: s\n" in done
    assert "`dossier prune` can remove its evidence.md block" in done
    assert dossier_cli.main([*map(str, argv)]) == 1
    assert capsys.readouterr().err.startswith("[error] The outline section")


def test_a_pick_with_others_beside_it_keeps_the_label(draft, capsys):
    edit(dossier_dir(draft) / "outline.md", "p. 1: s\n", f"p. 1: s\n- `{SYNC}`, p. 2: t\n")
    outline = json.loads(printed(capsys, "outline", draft, "--json"))
    pick = outline["sections"][1]["picks"][0]
    argv = ["drop-pick", draft, "--heading", STATE, "--citekey", SYNC, "--digest", pick["digest"]]
    assert "label" not in printed(capsys, *argv)


def test_the_text_is_rendered_from_the_printed_document(draft, capsys):
    argv = [str(draft), "--from", STATE, "--to", "Author's State"]
    assert_same_dict("draft dossier rename-heading", argv, capsys)
    outline = json.loads(printed(capsys, "outline", draft, "--json"))
    digest = outline["sections"][1]["picks"][0]["digest"]
    argv = [str(draft), "--heading", STATE, "--citekey", SYNC, "--digest", digest]
    assert_same_dict("draft dossier drop-pick", argv, capsys)
