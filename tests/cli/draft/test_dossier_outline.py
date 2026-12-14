import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core.draft import dossier


@pytest.fixture
def draft(outline_draft):
    return outline_draft


class TestOutlineCli:
    def test_no_outline_file_exits_nonzero(self, draft, capsys):
        dossier.init(draft, "survey")
        assert dossier_cli.main(["outline", str(draft)]) == 1
        assert "No outline.md" in capsys.readouterr().err

    def test_prints_the_parsed_sections(self, draft, capsys):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "outline.md"
        path.write_text("## Failure modes\n\nbrief: Focus on timestep mismatch.\n")
        assert dossier_cli.main(["outline", str(draft)]) == 0
        out = capsys.readouterr().out
        assert "Failure modes" in out
        assert "Focus on timestep mismatch." in out

    def test_prints_claims_and_queries_for_a_brief_less_section(self, draft, capsys):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "outline.md"
        path.write_text(
            "## Why calibration matters\n\nclaim: Calibration dominates error.\n\n"
            "queries:\n- calibration error\n"
        )
        assert dossier_cli.main(["outline", str(draft)]) == 0
        out = capsys.readouterr().out
        assert "claim: Calibration dominates error." in out
        assert "query: calibration error" in out

    def test_check_suppresses_the_printed_sections(self, draft, capsys):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "outline.md"
        path.write_text("## Failure modes\n\nbrief: text\n")
        assert dossier_cli.main(["outline", str(draft), "--check"]) == 0
        assert "Failure modes" not in capsys.readouterr().out

    def test_a_malformed_file_exits_nonzero_and_reports_why(self, draft, capsys):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "outline.md"
        path.write_text("## Empty section\n")
        assert dossier_cli.main(["outline", str(draft)]) == 1
        assert "nothing declared" in capsys.readouterr().err

    def test_a_queries_only_outline_passes_check(self, draft):
        dossier.init(draft, "survey")
        path = dossier.dossier_dir(draft) / "outline.md"
        path.write_text("## Searched\n\nqueries:\n- q\n")
        assert dossier_cli.main(["outline", str(draft), "--check"]) == 0

    def test_the_freshly_created_skeleton_passes_check(self, draft, capsys):
        assert dossier_cli.main(["init", str(draft), "--genre", "survey", "--outline"]) == 0
        assert dossier_cli.main(["outline", str(draft), "--check"]) == 0
        assert "0 section(s), 0 problem(s)" in capsys.readouterr().err
