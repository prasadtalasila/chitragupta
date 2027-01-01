import shutil

import pytest

from chitragupta.core import config
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style import check as style_check, live
from chitragupta.core.draft.style.actions import build_style_dismiss
from chitragupta.core.draft.style.spelling import check as spelling
from chitragupta.core.refusals import UsageRefused
from tests.conftest import content_draft

real_vale = pytest.mark.skipif(shutil.which("vale") is None, reason="vale is not installed")
TEXT = "We recieve the data.\n\nAnd teh rest.\n"


@pytest.fixture
def draft(isolated_config):
    path = content_draft(isolated_config, "drafts/topic/survey.md")
    path.write_text(TEXT, encoding="utf-8")
    dossier.init(path, "survey")
    return path


def tree():
    return {p: p.read_bytes() for p in config.CONTENT_DIR.rglob("*") if p.is_file()}


@real_vale
class TestLive:
    def test_findings_are_placed_in_the_text_it_was_given(self, draft):
        payload = live.build_style_live(str(draft), "Line one.\r\nWe recieve it.\r\n")
        (found,) = payload["findings"]
        assert found == {
            "id": found["id"],
            "check": "spelling",
            "rule": "chitragupta.Spelling",
            "severity": "warning",
            "message": "'recieve' may be misspelt.",
            "match": "recieve",
            "line": 2,
            "column": 4,
            "end_line": 2,
            "end_column": 10,
        }
        assert (payload["draft"], payload["warnings"]) == (str(draft), [])

    def test_the_ids_are_the_ones_draft_style_gives(self, draft):
        saved = [
            occurrence["id"]
            for finding in style_check.check(draft)["findings"]
            if finding["rule"] == "chitragupta.Spelling"
            for occurrence in finding["occurrences"]
        ]
        assert [f["id"] for f in live.build_style_live(str(draft), TEXT)["findings"]] == saved

    def test_a_dismissed_occurrence_is_left_out(self, draft):
        first, second = live.build_style_live(str(draft), TEXT)["findings"]
        build_style_dismiss(str(draft), first["id"])
        assert live.build_style_live(str(draft), TEXT)["findings"] == [second]

    def test_it_writes_nothing(self, draft):
        before = tree()
        live.build_style_live(str(draft), "teh unsaved text")
        assert tree() == before


def test_without_vale_it_says_so(draft, monkeypatch):
    def unavailable(text, path):
        raise spelling.SpellingUnavailable("spelling was not checked")

    monkeypatch.setattr(spelling, "findings", unavailable)
    payload = live.build_style_live(str(draft), TEXT)
    assert (payload["findings"], payload["warnings"]) == ([], ["spelling was not checked"])


def test_a_finding_about_no_place_or_a_whole_line_and_a_fix(draft, monkeypatch):
    rows = [
        {"rule": "r", "match": "a", "line": 0, "message": "m", "severity": "warning"},
        {"rule": "r", "match": "b", "line": 3, "message": "m", "severity": "warning"},
        {
            "Check": "r",
            "Match": "teh",
            "Line": 3,
            "Span": [5, 7],
            "Message": "m",
            "Severity": "warning",
            "Action": {"Name": "replace", "Params": ["the"]},
        },
    ]
    monkeypatch.setattr(spelling, "findings", lambda text, path: rows)
    nowhere, whole, fixed = live.build_style_live(str(draft), TEXT)["findings"]
    assert "line" not in nowhere
    assert (whole["line"], whole["end_line"], "column" in whole) == (3, 3, False)
    assert fixed["fix"]["replacements"] == ["the"]


def test_a_damaged_preferences_file_is_refused(draft, monkeypatch):
    monkeypatch.setattr(spelling, "findings", lambda text, path: [])
    config.PREFERENCES_PATH.parent.mkdir(parents=True, exist_ok=True)
    config.PREFERENCES_PATH.write_text("{", encoding="utf-8")
    with pytest.raises(UsageRefused):
        live.build_style_live(str(draft), TEXT)


def test_a_file_that_will_not_decode_is_left_to_the_caller(draft, monkeypatch):
    monkeypatch.setattr(spelling, "findings", lambda text, path: [])
    (dossier.dossier_dir(draft) / "style-dismissed.md").write_bytes(b"\xff\n")
    with pytest.raises(UnicodeDecodeError):
        live.build_style_live(str(draft), TEXT)
