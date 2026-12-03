import pytest

from chitragupta.core.policy.actions import Layout


@pytest.fixture
def layout(tmp_path):
    root = tmp_path / "project"
    content = root / "content"
    (content / "drafts" / "rag" / "figures").mkdir(parents=True)
    papers = root / "papers"
    papers.mkdir()
    scope_dir = tmp_path / "chitragupta-webapp-k3j9x2"
    scope_dir.mkdir()
    return Layout(
        root=root,
        content=content,
        papers=papers,
        bib=papers / "bibliography.bib",
        ledger=content / "ledger.sqlite",
        scope_dir=scope_dir,
        drafts=content / "drafts",
        dossiers=content / "dossiers",
        rendered=content / "rendered",
        review=content / "review",
        runtime_dir=tmp_path / "state" / "chitragupta" / "5f0c2a9e41b7d3a8",
    )
