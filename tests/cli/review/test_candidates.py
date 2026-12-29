import pytest

from chitragupta.cli import review as review_main
from chitragupta.cli.review import candidates as cards_cli
from chitragupta.core import review
from tests.cli._same_dict import assert_same_dict
from tests.core.review.citation_coverage.test_candidates import ANOMALY, _corpus, _draft, _filed

pytestmark = pytest.mark.usefixtures(_corpus.__name__)


def test_candidates_is_a_verb_not_an_aid():
    assert "candidates" not in review.AIDS
    assert "candidates" in review_main.VERBS


def test_an_unrun_draft_says_so(isolated_config, capsys):
    draft = _draft()
    assert review_main.main(["candidates", str(draft)]) == 0
    assert "coverage report: missing" in capsys.readouterr().out


def test_the_text_is_the_json_document_rendered(isolated_config, capsys):
    draft = _draft()
    _filed(draft)
    document = assert_same_dict("review candidates", [str(draft)], capsys)
    text = cards_cli.render_text(document)
    assert "## Keeping the twin true (line 3) · 2 to judge" in text
    assert f"  2  {ANOMALY}" in text
