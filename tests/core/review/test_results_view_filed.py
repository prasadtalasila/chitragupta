import json
import os

import pytest

from chitragupta.core import config, review
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.dossier._retrieval import log_retrieval
from chitragupta.core.review._aids import builder
from chitragupta.core.review.results_view import build_results
from tests.conftest import add_item
from tests.kits.draft import drafted_as

OVERVIEW = "sample_dt_overview_2024"
SECOND = 1_000_000_000


@pytest.fixture(autouse=True)
def _corpus(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    ledger.connect().close()
    add_item(OVERVIEW, title="An overview")


def filed(draft, aid, *args, **options):
    builder(aid)(draft, *args, formats=["md"], write=True, **options)


def check(draft, aid):
    return {each["aid"]: each for each in build_results(draft)["checks"]}[aid]


def rendered(draft, aid, fmt, nanoseconds):
    path = review.report_path(draft, aid, fmt)
    path.write_bytes(b"x")
    then = review.report_path(draft, aid).stat().st_mtime_ns + nanoseconds
    os.utime(path, ns=(then, then))


class TestTheRendersOffered:
    @pytest.mark.parametrize("fmt", ["pdf", "tex"])
    def test_one_older_than_the_report_is_not_offered(self, fmt):
        draft = drafted_as("Words.\n")
        filed(draft, "uncited")
        rendered(draft, "uncited", fmt, -100)
        assert set(check(draft, "uncited")["files"]) == {"md", "json"}
        rendered(draft, "uncited", fmt, 0)
        assert set(check(draft, "uncited")["files"]) == {"md", "json", fmt}

    def test_a_run_leaves_its_own_renders_current(self, monkeypatch):
        from chitragupta.core.draft import render_output

        def render(request):
            path = request.output_dir / f"survey.uncited.{request.output_format}"
            path.write_bytes(b"x")
            return path

        monkeypatch.setattr(render_output, "render", render)
        draft = drafted_as("Words.\n")
        builder("uncited")(draft, formats=["md", "tex", "pdf"], write=True)
        assert list(check(draft, "uncited")["files"]) == ["pdf", "md", "tex", "json"]
        filed(draft, "uncited")
        then = review.report_path(draft, "uncited").stat().st_mtime_ns + SECOND
        os.utime(review.report_path(draft, "uncited"), ns=(then, then))
        assert set(check(draft, "uncited")["files"]) == {"md", "json"}

    def test_one_with_no_report_to_be_newer_than_is_not_offered(self):
        draft = drafted_as("Words.\n")
        filed(draft, "uncited")
        rendered(draft, "uncited", "pdf", SECOND)
        review.report_path(draft, "uncited").unlink()
        assert set(check(draft, "uncited")["files"]) == {"json"}


def chosen(names):
    return f"Filed with a chosen {names}. Another run uses the defaults unless you choose again."


class TestTheOptionsAReportWasFiledWith:
    def test_the_defaults_are_not_mentioned(self):
        draft = drafted_as("Words.\n")
        log_retrieval(draft, "search", "overview", 5, 1, 10)
        for aid in ("uncited", "synthesis", "coverage"):
            assert check(draft, aid)["chosen"] is None
            filed(draft, aid, *([[]] if aid == "coverage" else []))
            assert check(draft, aid)["chosen"] is None

    def test_a_genre_and_a_unit(self):
        draft = drafted_as("Words.\n")
        filed(draft, "uncited", genre="tutorial")
        filed(draft, "synthesis", unit="section")
        assert check(draft, "uncited")["chosen"] == chosen("genre")
        assert check(draft, "synthesis")["chosen"] == chosen("unit")

    def test_a_query_that_is_not_recorded_and_a_number_of_results(self):
        draft = drafted_as("Words.\n")
        log_retrieval(draft, "search", "overview", 5, 1, 10)
        filed(draft, "coverage", ["overview"])
        log_retrieval(draft, "search", "twins", 5, 1, 10)
        assert check(draft, "coverage")["chosen"] is None
        filed(draft, "coverage", ["penguins"])
        assert check(draft, "coverage")["chosen"] == chosen("query")
        filed(draft, "coverage", ["penguins"], k=2)
        assert check(draft, "coverage")["chosen"] == chosen("query and number of results")

    def test_nothing_is_said_of_a_query_while_every_run_needs_one(self):
        draft = drafted_as("Words.\n")
        filed(draft, "coverage", ["penguins"])
        assert check(draft, "coverage")["chosen"] is None

    @pytest.mark.parametrize(
        ("options", "names"),
        [
            ({}, None),
            ({"min_run": 8, "gap": 1}, None),
            ({"min_run": 12}, "run length"),
            ({"gap": 0, "limit": 3}, "gap and limit"),
            ({"min_run": 12, "gap": 2, "limit": 3}, "run length, gap and limit"),
        ],
    )
    def test_a_scans_own(self, options, names):
        draft = drafted_as("Words.\n")
        filed(draft, "verbatim", **options)
        assert check(draft, "verbatim")["chosen"] == (chosen(names) if names else None)

    def test_a_report_that_cannot_be_read_says_nothing_of_them(self):
        draft = drafted_as("Words.\n")
        filed(draft, "uncited", genre="tutorial")
        path = review.report_path(draft, "uncited", "json")
        path.write_text(json.dumps({"aid": "uncited", "draft": "survey.md"}), encoding="utf-8")
        assert check(draft, "uncited")["chosen"] is None


def others(draft):
    return build_results(draft)["others"]


class TestTheReportsOfNoCheck:
    def test_one_of_a_kind_the_page_does_not_know_is_listed_with_its_files(self):
        draft = drafted_as("# A\n")
        folder = review.report_path(draft, "uncited").parent
        folder.mkdir(parents=True)
        for name in ("survey.retention.json", "survey.retention.md", "survey.retention.pdf"):
            (folder / name).write_text("{}", encoding="utf-8")
        os.utime(folder / "survey.retention.pdf", ns=(1, 1))
        old = draft.stat().st_mtime - 60
        for name in ("survey.retention.json", "survey.retention.md"):
            os.utime(folder / name, (old, old))
        [report] = others(draft)
        assert (report["kind"], report["stale"]) == ("retention", True)
        assert report["modified"]
        assert report["files"] == {
            "md": "content/review/dt/survey.retention.md",
            "json": "content/review/dt/survey.retention.json",
        }

    def test_a_check_this_draft_does_not_have_is_there_once_filed(self):
        draft = drafted_as("# A\n\nPenguins swim.\n")
        builder("digest")(draft, formats=["md"])
        assert [report["kind"] for report in others(draft)] == ["digest"]

    def test_a_check_of_the_draft_and_the_agenda_are_not(self):
        draft = drafted_as("# A\n\nPenguins swim.\n")
        filed(draft, "uncited")
        agenda = review.report_path(draft, "agenda")
        agenda.write_text("# Agenda\n", encoding="utf-8")
        assert others(draft) == []
