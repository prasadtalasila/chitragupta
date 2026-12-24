import json

import pytest

from chitragupta.core import config, review
from chitragupta.core.refusals import NotFound
from chitragupta.core.review import _coverage_reject, _filed_reports
from tests.conftest import content_draft


@pytest.fixture
def twins(isolated_config):
    markdown = content_draft(config, "drafts/t/survey.md")
    markdown.write_text("# Survey\n", encoding="utf-8")
    latex = markdown.with_suffix(".tex")
    latex.write_text("\\section{Survey}\n", encoding="utf-8")
    return markdown, latex


def file_for(draft, aid, recorded, **fields):
    payload = {"aid": aid, "findings": [], **fields}
    if recorded is not None:
        payload["draft"] = recorded
    return review.write_json(draft, aid, payload)


class TestFiledFor:
    @pytest.mark.parametrize(
        "recorded",
        [
            "content/drafts/t/survey.md",
            "/moved/project/content/drafts/t/survey.md",
            "content\\drafts\\t\\survey.md",
        ],
    )
    def test_a_report_naming_this_draft_anywhere_is_its_own(self, twins, recorded):
        assert review.filed_for(twins[0], {"draft": recorded}) is True

    @pytest.mark.parametrize("payload", [{}, {"draft": None}, {"draft": 3}])
    def test_a_report_naming_no_draft_is_read_as_before(self, twins, payload):
        assert review.filed_for(twins[0], payload) is True

    def test_a_report_naming_the_other_suffix_is_not_its_own(self, twins):
        assert review.filed_for(twins[1], {"draft": "content/drafts/t/survey.md"}) is False


class TestFiled:
    def test_a_report_filed_for_the_other_draft_reads_as_absent(self, twins):
        markdown, latex = twins
        file_for(markdown, "verbatim", str(markdown))
        assert _filed_reports.filed(latex, "verbatim") is None
        assert _filed_reports.filed(markdown, "verbatim")["draft"] == str(markdown)

    def test_a_report_with_no_draft_field_is_still_read(self, twins):
        file_for(twins[1], "verbatim", None)
        assert _filed_reports.filed(twins[1], "verbatim") == {"aid": "verbatim", "findings": []}

    def test_a_coverage_reject_for_the_other_draft_finds_no_current_report(self, twins):
        markdown, latex = twins
        path = file_for(markdown, "coverage", str(markdown))
        assert json.loads(path.read_text(encoding="utf-8"))["draft"] == str(markdown)
        with pytest.raises(NotFound, match="--write"):
            _coverage_reject.current_report(latex)
