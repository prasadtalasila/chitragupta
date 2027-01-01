import shutil

import pytest

from chitragupta.core import programs
from chitragupta.core.draft import dossier
from chitragupta.core.draft.style.spelling import check as spelling
from chitragupta.core.draft.style import check as style_check, report as style_report
from chitragupta.core.draft.style.actions import build_style_dismiss, build_style_restore
from chitragupta.core.refusals import UsageRefused
from tests.conftest import content_draft

real_vale = pytest.mark.skipif(shutil.which("vale") is None, reason="vale is not installed")


@pytest.fixture
def draft(isolated_config):
    path = content_draft(isolated_config, "drafts/topic/survey.md")
    path.write_text("We recieve the data.\n", encoding="utf-8")
    dossier.init(path, "survey")
    return path


def spelt(report):
    return [f for f in report["findings"] if f["rule"] == "chitragupta.Spelling"]


def unavailable(text, draft):
    raise spelling.SpellingUnavailable("spelling was not checked: broken")


@real_vale
class TestInDraftStyle:
    def test_a_finding_has_columns_an_id_and_is_for_review(self, draft):
        (found,) = spelt(style_check.check(draft))
        (occurrence,) = found["occurrences"]
        assert (occurrence["column"], occurrence["end_column"]) == (4, 10)
        assert occurrence["id"].startswith(f"{found['id']}.")
        assert (found["repair"], found["severity"]) == ("review", "warning")

    def test_it_can_be_dismissed_and_restored(self, draft):
        ident = spelt(style_check.check(draft))[0]["occurrences"][0]["id"]
        build_style_dismiss(str(draft), ident)
        assert spelt(style_check.check(draft))[0]["count"] == 0
        build_style_restore(str(draft), ident)
        assert spelt(style_check.check(draft))[0]["count"] == 1

    def test_a_spelling_run_that_fails_keeps_its_dismissals_from_lapsing(self, draft, monkeypatch):
        ident = spelt(style_check.check(draft))[0]["occurrences"][0]["id"]
        build_style_dismiss(str(draft), ident)
        monkeypatch.setattr(spelling, "findings", unavailable)
        report = style_check.check(draft)
        assert report["vale_error"] is None
        assert report["spelling_error"] == "spelling was not checked: broken"
        assert report["lapsed"] == []
        assert "  spelling: not checked -- vale failed." in style_report.report(draft, report)

    def test_the_command_warns_once(self, draft, monkeypatch):
        monkeypatch.setattr(spelling, "findings", unavailable)
        payload = style_check.build_style([str(draft), str(draft)])
        assert payload["warnings"] == ["spelling was not checked: broken"]

    def test_an_unknown_id_is_refused_for_the_failed_run(self, draft, monkeypatch):
        monkeypatch.setattr(spelling, "findings", unavailable)
        with pytest.raises(UsageRefused, match="broken"):
            build_style_dismiss(str(draft), "abcdef0.abcd")


def test_without_vale_one_warning_says_spelling_was_not_checked(draft, monkeypatch):
    monkeypatch.setattr(programs, "resolve_program", lambda name: None)
    payload = style_check.build_style([str(draft)])
    (warning,) = payload["warnings"]
    assert "spelling" in warning
    assert payload["drafts"][0]["spelling_error"] is None
