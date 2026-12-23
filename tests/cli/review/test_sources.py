import json

import pytest

from chitragupta.cli import review as review_main
from chitragupta.cli.review import sources as sources_cli
from chitragupta.core import config, review
from tests.cli._purity import assert_renders_from_its_payload
from tests.cli._same_dict import assert_same_dict
from tests.core.review.test_sources import FACTORY, OVERVIEW, _corpus, _draft, _provenance

pytestmark = pytest.mark.usefixtures(_corpus.__name__)


def test_sources_is_a_verb_not_an_aid():
    assert "sources" not in review.AIDS
    assert "sources" in review_main.VERBS


def test_an_unchecked_draft_says_so_and_has_a_card_for_each_citation(isolated_config, capsys):
    _draft()
    assert review_main.main(["sources", str(config.DRAFTS_DIR / "dt" / "survey.md")]) == 0
    out = capsys.readouterr().out
    assert out.startswith(f"Sources for {config.DRAFTS_DIR / 'dt' / 'survey.md'}: 3 citations\n")
    assert "provenance report: missing\nsupport report: none filed\n" in out
    assert out.count("]  not checked yet\n") == 3
    assert out.count("  wording: not checked yet\n") == 3


def test_the_text_is_the_json_document_rendered(isolated_config, capsys):
    draft = _draft()
    _provenance(draft)
    document = assert_same_dict("review sources", [str(draft)], capsys)
    assert document["verb"] == "review sources"
    assert [card["citekey"] for card in document["cards"]][0] == OVERVIEW
    text = sources_cli.render_text(document)
    assert f"line 10: [@{FACTORY}]  no support" in text


def test_a_support_report_is_described(isolated_config, capsys):
    payload = {"support_report": "stale", "changed_since_support": 2}
    assert sources_cli._support(payload) == "support report: stale, 2 sentences changed since"


def test_a_missing_draft_exits_one(isolated_config, capsys):
    assert sources_cli.main([str(config.CONTENT_DIR / "nope.md"), "--json"]) == 1
    assert json.loads(capsys.readouterr().out)["refusal"]["reason"] == "not_found"


def test_it_renders_from_its_payload(isolated_config, tmp_path, monkeypatch, capsys):
    draft = _draft()
    _provenance(draft)
    assert sources_cli.main([str(draft), "--json"]) == 0
    payload = json.loads(capsys.readouterr().out)
    assert_renders_from_its_payload(sources_cli.render_text, payload, tmp_path, monkeypatch)
