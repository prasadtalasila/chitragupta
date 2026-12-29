import json
import shutil

import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.cli.draft._dossier_run import RENDERS
from chitragupta.core.draft import dossier
from chitragupta.core.draft.dossier import _drift
from tests.cli._same_dict import assert_same_dict
from tests.kits.draft import drift_payload, seed_renames


@pytest.fixture
def draft(renames_draft):
    return renames_draft


class TestStatus:
    def test_printed(self, draft):
        seed_renames(["new_2023"], [("old_2023", "new_2023", False)])
        out = RENDERS["status"](drift_payload(_drift.drift(dossier.dossier_dir(draft))))
        assert "1 citekey(s) renamed" in out
        assert "old_2023 -> new_2023 (different PDF)" in out
        assert f"chitragupta draft dossier apply-renames {dossier.draft_relpath(draft)}" in out


class TestPrintedCommand:
    def test_a_missing_draft_shows_a_placeholder(self, draft):
        seed_renames(["new_2023"], [("old_2023", "new_2023", True)])
        report = _drift.drift(dossier.dossier_dir(draft))
        report.draft = None
        assert "chitragupta draft dossier apply-renames <draft>" in RENDERS["status"](
            drift_payload(report)
        )


class TestCli:
    def test_prints_each_swap_and_the_quote_recheck(self, draft, capsys):
        seed_renames(["new_2023"], [("old_2023", "new_2023", False)])
        assert dossier_cli.main(["apply-renames", str(draft)]) == 0
        out = capsys.readouterr().out
        assert "renamed old_2023 -> new_2023 in 3 file(s)" in out
        assert f"chitragupta review quotation {draft}" in out

    def test_json(self, draft, capsys):
        seed_renames(["new_2023"], [("old_2023", "new_2023", True)])
        assert dossier_cli.main(["apply-renames", str(draft), "--json"]) == 0
        (row,) = json.loads(capsys.readouterr().out)["applied"]
        assert row["old"] == "old_2023" and row["same_pdf"] is True

    def test_nothing_to_apply_says_so(self, draft, capsys):
        seed_renames([], [])
        assert dossier_cli.main(["apply-renames", str(draft)]) == 0
        assert "No recorded rename applies to this draft." in capsys.readouterr().out

    def test_the_text_is_rendered_from_the_printed_document(self, draft, capsys):
        seed_renames([], [])
        document = assert_same_dict("draft dossier apply-renames", [str(draft)], capsys)
        assert (document["applied"], document["refused"]) == ([], {})

    def test_a_refusal_exits_1(self, draft, capsys):
        seed_renames([], [("old_2023", "new_2023", True)])
        assert dossier_cli.main(["apply-renames", str(draft)]) == 1
        assert "not citable" in capsys.readouterr().err


class TestNoDossier:
    def test_refuses_on_one_line_and_leaves_the_draft_alone(self, draft, capsys):
        shutil.rmtree(dossier.dossier_dir(draft))
        seed_renames(["new_2023"], [("old_2023", "new_2023", True)])
        before = draft.read_bytes()
        assert dossier_cli.main(["apply-renames", str(draft)]) == 1
        captured = capsys.readouterr()
        assert captured.out == ""
        assert captured.err == (
            f"[error] no dossier for {draft}; run `dossier init` first; nothing was changed\n"
        )
        assert draft.read_bytes() == before


class TestPartialApply:
    def test_the_cli_exits_1_after_applying_the_rest(self, draft, capsys):
        draft.write_text("[@old_2023] and [@other_2020].\n", encoding="utf-8")
        seed_renames(
            ["fine_2020"], [("old_2023", "gone_2023", True), ("other_2020", "fine_2020", True)]
        )
        assert dossier_cli.main(["apply-renames", str(draft)]) == 1
        captured = capsys.readouterr()
        assert "renamed other_2020 -> fine_2020" in captured.out
        assert "old_2023" in captured.err and "handle it as missing" in captured.err


class TestKeptAndRejected:
    def test_the_text_names_a_key_removed_from_rejected_md(self, draft, capsys):
        target = dossier.dossier_dir(draft)
        (target / "rejected.md").write_text("| `old_2023-1` | q | duplicate |\n", encoding="utf-8")
        draft.write_text("As [@old_2023].\n", encoding="utf-8")
        seed_renames(["old_2023"], [("old_2023-1", "old_2023", False)])
        assert dossier_cli.main(["apply-renames", str(draft)]) == 0
        assert "removed old_2023-1 from rejected.md" in capsys.readouterr().out
        assert (target / "rejected.md").read_text() == ""
