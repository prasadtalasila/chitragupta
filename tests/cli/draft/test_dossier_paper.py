import pytest

from chitragupta.cli.draft import dossier as dossier_cli
from chitragupta.core.draft import dossier


@pytest.fixture
def paper(paper_draft):
    return paper_draft


def test_research_paper_is_a_genre_init_records(paper):
    assert "research-paper" in dossier.GENRES
    assert dossier_cli.main(["init", str(paper), "--genre", "research-paper"]) == 0
    scope = (dossier.dossier_dir(paper) / "scope.md").read_text(encoding="utf-8")
    assert "- genre: research-paper" in scope
