import json
import os

import pytest

from chitragupta.core import config, review
from chitragupta.core.refusals import Conflict, NotFound
from chitragupta.core.review import _filed_reports, _run_record, _verbatim_run
from chitragupta.core.review.citation_coverage import _reject
from chitragupta.core.review._report_files import report_files
from chitragupta.core.text_digest import file_digest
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
            _reject.current_report(latex)


class TestFilingOverTheOtherDraftsReport:
    def test_the_json_is_refused_and_left_as_it_was(self, twins):
        markdown, latex = twins
        path = file_for(markdown, "verbatim", str(markdown))
        before = path.read_bytes()
        with pytest.raises(Conflict) as refused:
            file_for(latex, "verbatim", str(latex))
        assert path.read_bytes() == before
        assert "survey.md" in str(refused.value)
        assert "nothing was written" in str(refused.value).lower()

    def test_the_markdown_render_is_refused_before_it_is_written(self, twins):
        markdown, latex = twins
        file_for(markdown, "verbatim", str(markdown))
        review.write(markdown, "verbatim", "mine\n", ["md"])
        with pytest.raises(Conflict):
            review.write(latex, "verbatim", "theirs\n", ["md"])
        assert review.report_path(markdown, "verbatim").read_text(encoding="utf-8") == "mine\n"

    def test_the_drafts_own_report_is_replaced(self, twins):
        markdown = twins[0]
        file_for(markdown, "verbatim", str(markdown))
        path = file_for(markdown, "verbatim", str(markdown), findings=[{"id": "a"}])
        assert json.loads(path.read_text(encoding="utf-8"))["findings"] == [{"id": "a"}]

    @pytest.mark.parametrize("held", ["{}", "[]", "not json", '{"draft": 3}'])
    def test_a_report_naming_no_draft_is_replaced(self, twins, held):
        path = review.report_path(twins[1], "verbatim", "json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(held, encoding="utf-8")
        file_for(twins[1], "verbatim", str(twins[1]))
        assert json.loads(path.read_text(encoding="utf-8"))["draft"] == str(twins[1])

    def test_a_thesis_chapter_files_beside_its_rendered_preview(self, isolated_config):
        chapter = content_draft(config, "drafts/t/methods.tex")
        chapter.write_text("\\section{Methods}\n", encoding="utf-8")
        preview = content_draft(config, "rendered/t/methods.md")
        preview.write_text("# Methods\n", encoding="utf-8")
        assert review.report_path(preview, "verbatim", "json") == review.report_path(
            chapter, "verbatim", "json"
        )
        for _ in range(2):
            review.write(chapter, "verbatim", "report\n", ["md"])
            file_for(chapter, "verbatim", "content/drafts/t/methods.tex")
        assert _filed_reports.filed(chapter, "verbatim")["draft"].endswith("methods.tex")


RUNS = {
    "verbatim": (_verbatim_run.record, lambda draft: _verbatim_run.last(draft)[1]),
    "coverage": (
        lambda draft, seconds: _run_record.record(draft, "coverage", seconds),
        lambda draft: _run_record.last_seconds(draft, "coverage"),
    ),
    "support": (
        lambda draft, seconds: _run_record.record(draft, "support", seconds),
        lambda draft: _run_record.last_seconds(draft, "support"),
    ),
}


class TestRunRecords:
    @pytest.mark.parametrize("aid", sorted(RUNS))
    def test_a_run_of_the_other_draft_is_not_this_drafts(self, twins, aid):
        record, last = RUNS[aid]
        record(twins[0], 12.0)
        assert last(twins[0]) == 12.0
        assert last(twins[1]) is None

    @pytest.mark.parametrize("aid", sorted(RUNS))
    def test_a_run_recorded_before_it_named_its_draft_is_read(self, twins, aid):
        record, last = RUNS[aid]
        record(twins[0], 12.0)
        path = _run_record.run_path(twins[1], aid)
        kept = json.loads(path.read_text(encoding="utf-8"))
        del kept["draft"]
        path.write_text(json.dumps(kept), encoding="utf-8")
        assert last(twins[1]) == 12.0

    @pytest.mark.parametrize("aid", sorted(RUNS))
    def test_a_run_record_that_is_not_an_object_is_absent(self, twins, aid):
        record, last = RUNS[aid]
        record(twins[0], 12.0)
        _run_record.run_path(twins[0], aid).write_text("[12]", encoding="utf-8")
        assert last(twins[0]) is None


class TestReportFiles:
    def test_the_other_drafts_report_is_not_listed(self, twins):
        markdown, latex = twins
        file_for(markdown, "verbatim", str(markdown))
        review.write(markdown, "verbatim", "mine\n", ["md"])
        theirs = {r["kind"]: r for r in report_files(latex)}["verbatim"]
        mine = {r["kind"]: r for r in report_files(markdown)}["verbatim"]
        assert (theirs["md"], theirs["json"], theirs["modified"], theirs["stale"]) == (
            None,
            None,
            None,
            False,
        )
        assert mine["json"] is not None and mine["md"] is not None


class TestOlderThanTheDraft:
    def filed(self, draft, **fields):
        path = review.write_json(
            draft, "uncited", {"aid": "uncited", "draft": str(draft), "findings": [], **fields}
        )
        return path

    def states(self, draft):
        listed = next(each for each in report_files(draft) if each["kind"] == "uncited")
        data = _filed_reports.filed(draft, "uncited")
        return listed["stale"], _filed_reports.report_state(draft, "uncited", data)

    def test_a_touched_draft_with_the_same_bytes_is_current(self, twins):
        draft = twins[0]
        self.filed(draft, draft_digest=file_digest(draft))
        os.utime(draft, (2_000_000_000, 2_000_000_000))
        assert self.states(draft) == (False, "current")

    def test_an_edited_draft_with_an_earlier_mtime_is_stale(self, twins):
        draft = twins[0]
        self.filed(draft, draft_digest=file_digest(draft))
        draft.write_text("# Edited\n", encoding="utf-8")
        os.utime(draft, (1, 1))
        assert self.states(draft) == (True, "stale")

    def test_a_report_with_no_digest_is_judged_by_file_time(self, twins):
        draft = twins[0]
        self.filed(draft)
        os.utime(draft, (2_000_000_000, 2_000_000_000))
        assert self.states(draft) == (True, "stale")

    def test_a_markdown_report_alone_is_judged_by_file_time(self, twins):
        draft = twins[0]
        review.write(draft, "uncited", "body", ["md"])
        os.utime(draft, (2_000_000_000, 2_000_000_000))
        listed = next(each for each in report_files(draft) if each["kind"] == "uncited")
        assert listed["stale"] is True
