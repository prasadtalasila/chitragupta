import json
import os
import shutil
from pathlib import Path

import pytest

from chitragupta.core import config, review
from chitragupta.core.corpus import ledger
from chitragupta.core.draft.dossier._retrieval import log_retrieval
from chitragupta.core.refusals import Refusal, UsageRefused
from chitragupta.core.results import INVOCATIONS
from chitragupta.core.review import _aids, entailment
from chitragupta.core.review.results_view import CHECKS, SLOW, build_results
from tests.conftest import add_item, drafted_as, plant_sidecar, write_book_spec
from tests.core.draft.authorship.helpers import writing_as
from tests.core.review.test_authorship import _second_example
from tests.core.review.test_review_citekey_union import SPEC_MD, assemble, write_record
from tests.core.review.test_sources import FakeEntailer

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"
BOOK_SPEC = SPEC_MD
SAMPLE = Path(__file__).resolve().parents[3] / "docs/examples/sample-project/content"

MATCHED = "Digital twins mirror a physical asset in real time and keep a full log."
SECOND = "a physical asset in real time."
MIRROR = "Digital twins mirror a physical asset."
OLDER = "Filed by an older version. Run it again."


@pytest.fixture(autouse=True)
def _corpus(isolated_config, monkeypatch):
    monkeypatch.setattr(config, "PROJECT_ROOT", config.CONTENT_DIR.parent)
    ledger.connect().close()
    add_item(OVERVIEW, title="An overview")
    plant_sidecar(OVERVIEW, [{"text": MATCHED, "page": 2, "label": "text"}])
    add_item(SYNC, title="Synchronisation")
    plant_sidecar(SYNC, [{"text": "The twin keeps logs.", "page": 3, "label": "text"}])


def scoped(draft, genre):
    folder = config.DOSSIERS_DIR / "dt" / draft.stem
    folder.mkdir(parents=True, exist_ok=True)
    (folder / "scope.md").write_text(f"# Scope\n\n- genre: {genre}\n", encoding="utf-8")
    return draft


def filed(draft, aid, *args, **options):
    if "write" in INVOCATIONS_OF[aid]:
        options["write"] = True
    _aids.builder(aid)(draft, *args, formats=["md"], **options)


INVOCATIONS_OF = {
    aid: _aids.builder(aid).__wrapped__.__code__.co_varnames for aid in (*CHECKS, "digest", "union")
}


def checks(draft, aid=None):
    return {check["aid"]: check for check in build_results(draft, aid=aid)["checks"]}


def said(draft, aid):
    return checks(draft)[aid]["said"]


def found(draft, aid):
    return checks(draft, aid)[aid]["findings"]


def edited(draft, aid, change):
    path = review.report_path(draft, aid, "json")
    report = json.loads(path.read_text(encoding="utf-8"))
    change(report)
    path.write_text(json.dumps(report), encoding="utf-8")


def aged(draft, aid, seconds):
    then = draft.stat().st_mtime + seconds
    for fmt in ("md", "json"):
        os.utime(review.report_path(draft, aid, fmt), (then, then))


class TestTheChecks:
    def test_they_come_in_the_pages_order(self):
        draft = drafted_as("# A\n")
        assert [check["aid"] for check in build_results(draft)["checks"]] == [
            "provenance",
            "support",
            "quotation",
            "coverage",
            "verbatim",
            "uncited",
            "synthesis",
            "authorship",
        ]

    def test_a_check_never_run_has_no_sentence(self):
        for check in checks(drafted_as("# A\n")).values():
            assert check["said"] is None and check["modified"] is None
            assert (check["stale"], check["files"], check["findings"]) == (False, {}, [])

    def test_the_slow_ones_are_those_whose_own_command_is(self):
        verbs = {"verbatim": "review verbatim scan"}
        slow = {a for a in INVOCATIONS_OF if INVOCATIONS[verbs.get(a, f"review {a}")].slow}
        assert slow == SLOW
        assert {a for a, check in checks(drafted_as("# A\n")).items() if check["slow"]} == slow

    def test_the_draft_is_named_from_the_project_with_forward_slashes(self):
        payload = build_results(drafted_as("# A\n"))
        assert payload["draft"] == "content/drafts/dt/survey.md"
        assert payload["notes"] == []

    @pytest.mark.parametrize("asked", ["figure", "agenda", "digest", "union", "nope"])
    def test_a_check_the_draft_does_not_have_is_refused(self, asked):
        with pytest.raises(UsageRefused, match=f"no {asked} check"):
            build_results(drafted_as("# A\n"), aid=asked)

    def test_a_draft_that_is_not_there_is_refused(self):
        with pytest.raises(Refusal, match="No such draft"):
            build_results(config.DRAFTS_DIR / "none.md")

    def test_it_writes_nothing(self):
        draft = drafted_as(f"{MIRROR[:-1]} [@{OVERVIEW}].\n")
        filed(draft, "provenance")
        before = {p: p.stat().st_mtime_ns for p in config.CONTENT_DIR.rglob("*")}
        build_results(draft, aid="provenance")
        assert {p: p.stat().st_mtime_ns for p in config.CONTENT_DIR.rglob("*")} == before


class TestTheFiledReport:
    def test_a_report_older_than_the_draft_is_stale(self):
        draft = drafted_as(f"# A\n\n{MIRROR}\n")
        filed(draft, "uncited")
        aged(draft, "uncited", 10)
        assert checks(draft)["uncited"]["stale"] is False
        aged(draft, "uncited", -10)
        check = checks(draft)["uncited"]
        assert check["stale"] is True
        assert check["modified"].endswith("Z")
        assert check["said"] == "The only sentence cites nothing."

    def test_the_files_are_those_beside_the_report(self):
        draft = drafted_as(f"{MIRROR}\n")
        filed(draft, "uncited")
        stem = "content/review/dt/survey.uncited"
        assert checks(draft)["uncited"]["files"] == {"md": f"{stem}.md", "json": f"{stem}.json"}
        for fmt in ("tex", "pdf"):
            review.report_path(draft, "uncited", fmt).write_bytes(b"x")
        assert checks(draft)["uncited"]["files"] == {
            fmt: f"{stem}.{fmt}" for fmt in ("pdf", "md", "tex", "json")
        }

    def test_a_report_from_an_older_release_says_to_run_it_again(self):
        draft = drafted_as(f"{MIRROR[:-1]} [@{OVERVIEW}].\n")
        filed(draft, "provenance")
        edited(draft, "provenance", lambda report: report["findings"][0].pop("band"))
        check = checks(draft, "provenance")["provenance"]
        assert (check["said"], check["findings"]) == (OLDER, [])
        assert set(check["files"]) == {"md", "json"} and check["modified"]

    @pytest.mark.parametrize(
        ("aid", "field"),
        [
            ("support", "scored"),
            ("quotation", "unverifiable"),
            ("coverage", "candidates_total"),
            ("verbatim", "tiers_not_run"),
            ("uncited", "sentences_total"),
            ("synthesis", "multi_source"),
            ("authorship", "rows"),
        ],
    )
    def test_each_check_needs_the_fields_its_sentence_counts(self, aid, field):
        draft = drafted_as("# A\n")
        report = {"draft": str(draft), "findings": []}
        path = review.report_path(draft, aid, "json")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report), encoding="utf-8")
        assert said(draft, aid) == OLDER
        assert field not in report

    def test_a_field_of_another_kind_is_read_as_an_older_release(self):
        draft = drafted_as(f"{MIRROR}\n")
        filed(draft, "uncited")
        edited(draft, "uncited", lambda report: report.update(uncited="many"))
        assert said(draft, "uncited") == OLDER

    def test_a_damaged_report_keeps_its_files_and_gives_the_reason(self):
        draft = drafted_as(f"{MIRROR}\n")
        filed(draft, "uncited")
        review.report_path(draft, "uncited", "json").write_text("{", encoding="utf-8")
        check = checks(draft, "uncited")["uncited"]
        assert check["said"].startswith("The filed report was not read: Expecting property name")
        assert str(config.CONTENT_DIR) not in check["said"]
        assert set(check["files"]) == {"md", "json"} and check["findings"] == []

    def test_the_report_of_the_other_file_of_the_stem_is_named_and_not_offered(self):
        filed(drafted_as(f"{MIRROR}\n"), "uncited")
        check = checks(drafted_as("Words.\n", "survey.tex"))["uncited"]
        assert check["said"] == (
            "The filed report was not read: filed for survey.md, not survey.tex."
        )
        assert (check["files"], check["modified"], check["stale"]) == ({}, None, False)

    def test_a_report_with_no_data_file_says_so(self):
        draft = drafted_as(f"{MIRROR}\n")
        filed(draft, "uncited")
        review.report_path(draft, "uncited", "json").unlink()
        check = checks(draft)["uncited"]
        assert check["said"] == "The report's data file is missing. Run it again."
        assert set(check["files"]) == {"md"}

    def test_findings_come_only_for_the_aid_asked_for(self):
        draft = drafted_as(f"# A\n\n{MIRROR} It logs.\n\nTwins [@{OVERVIEW}].\n")
        filed(draft, "uncited")
        filed(draft, "provenance")
        assert all(check["findings"] == [] for check in checks(draft).values())
        by_aid = checks(draft, "uncited")
        assert len(by_aid["uncited"]["findings"]) == 2
        assert by_aid["provenance"]["findings"] == []

    def test_a_stale_report_gives_no_section_it_does_not_hold(self):
        draft = drafted_as(f"# A\n\n{MIRROR[:-1]} [@{OVERVIEW}].\n")
        filed(draft, "provenance")
        aged(draft, "provenance", 10)
        assert found(draft, "provenance")[0]["section"] == "A"
        aged(draft, "provenance", -10)
        assert found(draft, "provenance")[0]["section"] is None
        assert found(draft, "provenance")[0]["line"] == 3


class TestProvenance:
    def test_the_sentence_counts_citations(self):
        draft = drafted_as("# A\n")
        filed(draft, "provenance")
        assert said(draft, "provenance") == "No citation to check."
        draft = drafted_as(f"{MIRROR[:-1]} [@{OVERVIEW}; @{SYNC}].\n")
        filed(draft, "provenance")
        assert said(draft, "provenance") == "2 citations checked."
        draft = drafted_as(f"{MIRROR[:-1]} [@{OVERVIEW}].\n")
        filed(draft, "provenance")
        assert said(draft, "provenance") == "1 citation checked."

    def test_a_source_with_no_text_is_counted(self):
        draft = drafted_as(f"{MIRROR[:-1]} [@{OVERVIEW}; @{FACTORY}].\n")
        filed(draft, "provenance")
        assert said(draft, "provenance") == ("2 citations checked, 1 with no readable source text.")
        draft = drafted_as(f"{MIRROR[:-1]} [@{FACTORY}].\n")
        filed(draft, "provenance")
        assert said(draft, "provenance") == "The only citation could not be checked."
        draft = drafted_as(f"{MIRROR[:-1]} [@{FACTORY}].\n\nLogs help [@{FACTORY}].\n")
        filed(draft, "provenance")
        assert said(draft, "provenance") == "None of 2 citations could be checked."

    def test_its_findings_hold_the_sentence_and_what_the_match_was(self):
        draft = drafted_as(
            f"# A\n\n{MIRROR[:-1]} [@{OVERVIEW}].\nPenguins swim [@{SYNC}; @{FACTORY}].\n"
        )
        filed(draft, "provenance")
        rows = {row["citekey"]: row for row in found(draft, "provenance")}
        assert rows[OVERVIEW]["text"] == MIRROR
        assert (rows[OVERVIEW]["line"], rows[OVERVIEW]["section"]) == (3, "A")
        assert rows[OVERVIEW]["note"] == "supported: best match on p.2"
        assert rows[SYNC]["note"] == "no support found: no passage shares its words"
        assert rows[FACTORY]["note"].startswith("source unavailable: ")


class TestSupport:
    def _filed(self, monkeypatch, body):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (FakeEntailer({}), None))
        draft = drafted_as(body)
        filed(draft, "support")
        return draft

    @pytest.mark.parametrize(
        ("body", "sentence"),
        [
            ("# A\n", "No claim to score."),
            (f"{MIRROR[:-1]} [@{OVERVIEW}].\n", "1 claim scored."),
            (f"{MIRROR[:-1]} [@{OVERVIEW}; @{SYNC}].\n", "2 claims scored."),
            (f"{MIRROR[:-1]} [@{OVERVIEW}; @{FACTORY}].\n", "1 claim scored, 1 could not be."),
            (f"{MIRROR[:-1]} [@{FACTORY}].\n", "The only claim could not be scored."),
            (
                f"{MIRROR[:-1]} [@{FACTORY}].\n\nLogs help [@{FACTORY}].\n",
                "None of 2 claims could be scored.",
            ),
        ],
    )
    def test_the_sentence_counts_claims_scored_and_not(self, monkeypatch, body, sentence):
        assert said(self._filed(monkeypatch, body), "support") == sentence

    def test_its_findings_never_give_a_score_to_a_claim_not_scored(self, monkeypatch):
        draft = self._filed(monkeypatch, f"{MIRROR[:-1]} [@{OVERVIEW}; @{FACTORY}].\n")
        unscored, scored = found(draft, "support")
        assert unscored["note"].startswith("not scored: ")
        assert (scored["note"], scored["text"]) == ("scored 50%", MIRROR)


class TestQuotation:
    def _filed(self, body, name="survey.md"):
        draft = drafted_as(body, name)
        filed(draft, "quotation")
        return draft

    @pytest.mark.parametrize(
        ("quotes", "sentence"),
        [
            ([], "No quote to check."),
            ([(MATCHED, OVERVIEW)], "The only quote was found in its source."),
            ([("made up words in here", OVERVIEW)], "The only quote was not found in its source."),
            ([(MATCHED, FACTORY)], "The only quote could not be checked."),
            ([(MATCHED, FACTORY), (SECOND, FACTORY)], "None of 2 quotes could be checked."),
            ([(MATCHED, OVERVIEW), (SECOND, OVERVIEW)], "2 quotes: 2 found in their source."),
            (
                [(MATCHED, OVERVIEW), ("made up words in here", OVERVIEW)],
                "2 quotes: 1 found in their source, 1 not found.",
            ),
            (
                [("made up words in here", OVERVIEW), (MATCHED, FACTORY)],
                "2 quotes: 1 not found in their source, 1 could not be checked.",
            ),
        ],
    )
    def test_the_sentence_counts_each_outcome(self, quotes, sentence):
        body = "\n\n".join(f'It says "{quote[:-1]}" [@{key}].' for quote, key in quotes)
        assert said(self._filed(body + "\n"), "quotation") == sentence

    def test_a_digest_says_its_copied_words_were_not_looked_at(self):
        draft = scoped(drafted_as("# A\n"), "digest")
        filed(draft, "quotation")
        assert said(draft, "quotation") == (
            "No quote to check. A digest's copied words are for its Digest check."
        )

    def test_a_report_from_before_prose_quotations_says_so(self):
        draft = self._filed(f'It says "{MATCHED[:-1]}" [@{FACTORY}].\n')
        edited(draft, "quotation", lambda report: report.pop("prose_universe"))
        assert said(draft, "quotation") == (
            "The only quote could not be checked. "
            "The quotations in the draft's own text were not looked at."
        )

    def test_its_findings_are_the_quotes_not_found(self):
        draft = self._filed(f'It says "made up words in here" [@{OVERVIEW}].\n')
        (row,) = found(draft, "quotation")
        assert (row["text"], row["citekey"]) == ("made up words in here", OVERVIEW)
        assert (row["line"], row["section"]) == (None, None)
        assert row["note"].startswith("not found verbatim; its words appear on no page")


class TestCoverage:
    def _filed(self, body, *queries):
        draft = drafted_as(body)
        filed(draft, "coverage", list(queries))
        return draft

    @pytest.mark.parametrize(
        ("body", "queries", "sentence"),
        [
            ("# A\n", ["penguins"], "Your searches found no paper."),
            ("# A\n", ["overview"], "The only paper your searches found is not cited."),
            (
                f"A [@{OVERVIEW}].\n",
                ["overview"],
                "The only paper your searches found is cited.",
            ),
            (
                "# A\n",
                ["overview", "synchronisation"],
                "None of the 2 papers your searches found is cited.",
            ),
            (
                f"A [@{OVERVIEW}].\n",
                ["overview", "synchronisation"],
                "1 of the 2 papers your searches found is cited.",
            ),
            (
                f"A [@{OVERVIEW}; @{SYNC}].\n",
                ["overview", "synchronisation"],
                "2 of the 2 papers your searches found are cited.",
            ),
        ],
    )
    def test_the_sentence_counts_papers_found_and_cited(self, body, queries, sentence):
        assert said(self._filed(body, *queries), "coverage") == sentence

    def test_it_needs_a_recorded_search(self):
        draft = drafted_as("# A\n")
        assert checks(draft)["coverage"]["needs"] == (
            "No search is recorded for this draft, so there is nothing to compare its citations "
            "with."
        )
        log_retrieval(draft, "search", "overview", 5, 1, 10)
        assert {check["needs"] for check in checks(draft).values()} == {None}

    def test_its_findings_name_the_paper_and_the_search(self):
        draft = self._filed(f"A [@{SYNC}].\n", "overview", "overview twins")
        uncited, outside = found(draft, "coverage")
        assert (uncited["citekey"], uncited["text"]) == (OVERVIEW, "An overview")
        assert uncited["note"] == "not cited; found by: overview; overview twins"
        assert (outside["citekey"], outside["text"]) == (SYNC, "")
        assert outside["note"] == "cited, but none of these searches found it"

    def test_an_older_report_names_no_search(self):
        draft = self._filed("# A\n", "overview")
        edited(draft, "coverage", lambda report: report["findings"][0].pop("queries"))
        assert found(draft, "coverage")[0]["note"] == "not cited"


RUN = "alpha bexo gamov delka epsilo zenith etaro thelos iotara kappor lambdo muvex"


class TestVerbatim:
    @pytest.fixture(autouse=True)
    def _source(self, paper):
        paper(OVERVIEW, f"{RUN} and more words of its own.")
        paper(SYNC, "Nothing alike.")

    def _filed(self, body, **options):
        draft = drafted_as(body)
        filed(draft, "verbatim", **options)
        return draft

    def _reported(self, body, **fields):
        draft = self._filed(body)
        edited(draft, "verbatim", lambda report: report.update(tiers_not_run=[], **fields))
        return draft

    def test_a_tier_that_did_not_run_is_said_beside_the_count(self):
        draft = self._filed(f"It says {RUN} here [@{OVERVIEW}].\n")
        assert said(draft, "verbatim") == (
            "1 run of words shared with a paper. The meaning-based tier did not run."
        )
        assert said(self._filed("Nothing copied.\n"), "verbatim") == (
            "No run of words shared with a paper. The meaning-based tier did not run."
        )

    def test_several_runs_are_plural(self):
        draft = self._reported(f"It says {RUN} here.\n\nAgain {RUN} there.\n")
        assert said(draft, "verbatim") == "2 runs of words shared with a paper."

    def test_a_restated_passage_is_not_called_shared_words(self):
        def restated(count):
            def change(report):
                row = {**report["findings"][0], "tier": "embedding", "score": 0.8}
                report.update(tiers_not_run=[], findings=report["findings"] + [row] * count)

            return change

        draft = self._filed(f"It says {RUN} here.\n")
        edited(draft, "verbatim", restated(1))
        assert said(draft, "verbatim") == (
            "1 run of words shared with a paper, and 1 passage close in meaning to one."
        )
        edited(draft, "verbatim", restated(1))
        assert said(draft, "verbatim").endswith("and 2 passages close in meaning to one.")

    @pytest.mark.parametrize(
        ("entry", "caveat"),
        [
            (
                {"tier": "embedding", "partial": True},
                "The meaning-based tier did not compare everything.",
            ),
            (
                {"tier": "embedding", "partial": True, "earlier": True},
                "The meaning-based tier did not run on this text.",
            ),
            (
                {"tier": "exact", "partial": True},
                "The word-matching tiers did not compare everything.",
            ),
            ({"tier": "embedding"}, "The meaning-based tier did not run."),
        ],
    )
    def test_what_was_not_compared_is_said(self, entry, caveat):
        draft = self._filed("Nothing copied.\n")
        edited(
            draft,
            "verbatim",
            lambda report: report.update(tiers_not_run=[{"reason": "r", **entry}]),
        )
        assert said(draft, "verbatim") == f"No run of words shared with a paper. {caveat}"

    def test_a_scan_that_compared_nothing_counts_nothing(self):
        for key in (OVERVIEW, SYNC):
            (config.PARSED_DIR / f"{key}.txt").unlink()
        draft = self._filed("Nothing copied.\n")
        assert said(draft, "verbatim") == (
            "No words were compared with a paper. The meaning-based tier did not run."
        )

    def test_a_restatement_beside_unread_words_says_which_tier_ran(self):
        draft = self._filed(f"It says {RUN} here.\n")

        def change(report):
            row = {**report["findings"][0], "tier": "embedding", "score": 0.8}
            gaps = [{"tier": "exact", "reason": "r", "partial": False}]
            report.update(tiers_not_run=gaps, findings=[row])

        edited(draft, "verbatim", change)
        assert said(draft, "verbatim").endswith(
            "1 passage close in meaning to one. The word-matching tiers did not run."
        )

    def test_what_a_limit_or_the_allowlist_left_out_is_said(self):
        draft = self._reported(f"It says {RUN} here.\n\nAgain {RUN} there.\n", limit=2)
        assert said(draft, "verbatim") == (
            "2 runs of words shared with a paper. The report stops at the 2 longest."
        )
        draft = self._reported("Nothing.\n", limit=2, suppressed=1)
        assert said(draft, "verbatim") == (
            "No run of words shared with a paper. The allowlist left out 1 more."
        )

    def test_its_findings_quote_the_draft_and_give_the_page(self):
        (row,) = found(self._filed(f"# A\n\nIt says {RUN} here.\n"), "verbatim")
        assert (row["text"], row["citekey"], row["line"]) == (RUN, OVERVIEW, 3)
        assert row["note"] == "12 words, p.1, tier=exact, UNCITED SOURCE"


class TestUncited:
    @pytest.mark.parametrize(
        ("body", "sentence"),
        [
            ("# A\n", "No sentence to check."),
            (f"{MIRROR}\n", "The only sentence cites nothing."),
            (f"{MIRROR[:-1]} [@{OVERVIEW}].\n", "The only sentence cites a paper."),
            (f"{MIRROR} It keeps logs.\n", "2 of 2 sentences cite nothing."),
            (
                f"{MIRROR} It keeps logs [@{OVERVIEW}].\n",
                "1 of 2 sentences cites nothing.",
            ),
            (
                f"{MIRROR[:-1]} [@{OVERVIEW}]. It keeps logs [@{OVERVIEW}].\n",
                "Each of 2 sentences cites a paper.",
            ),
        ],
    )
    def test_the_sentence_counts_sentences_that_cite_nothing(self, body, sentence):
        draft = drafted_as(body)
        filed(draft, "uncited")
        assert said(draft, "uncited") == sentence

    def test_a_genre_of_original_prose_says_why_none_is_listed(self):
        draft = scoped(drafted_as(f"{MIRROR} It keeps logs.\n"), "tutorial")
        filed(draft, "uncited")
        assert said(draft, "uncited") == (
            "2 of 2 sentences cite nothing. None is listed: uncited prose is ordinary in "
            "this genre."
        )
        assert found(draft, "uncited") == []

    def test_its_findings_keep_the_reports_order_and_section(self):
        draft = drafted_as(f"# A\n\n{MIRROR} It logs [@{OVERVIEW}].\n\n## B\n\nPenguins swim.\n")
        filed(draft, "uncited")
        aged(draft, "uncited", -10)
        rows = found(draft, "uncited")
        assert [(r["section"], r["text"], r["note"]) for r in rows] == [
            ("B", "Penguins swim.", "its paragraph cites nothing"),
            ("A", MIRROR, "its paragraph cites a paper elsewhere"),
        ]


class TestSynthesis:
    ONE = f"{MIRROR[:-1]} [@{OVERVIEW}].\n"
    TWO = f"{MIRROR[:-1]} [@{OVERVIEW}; @{SYNC}].\n"

    @pytest.mark.parametrize(
        ("genre", "body", "sentence"),
        [
            ("survey", "Penguins.\n", "No paragraph cites a paper."),
            ("survey", ONE, "The only citing paragraph rests on one paper."),
            ("survey", TWO, "The only citing paragraph rests on several papers."),
            ("survey", f"{ONE}\nX.\n\n{TWO}", "1 of 2 citing paragraphs rests on one paper."),
            ("survey", f"{ONE}\n{ONE}", "2 of 2 citing paragraphs rest on one paper."),
            ("survey", f"{TWO}\n{TWO}", "None of 2 citing paragraphs rests on one paper."),
            (
                "textbook-chapter",
                f"## A\n\n{ONE}\n## B\n\n{TWO}",
                "1 of 2 citing sections rests on one paper.",
            ),
            ("tutorial", TWO, "The document rests on several papers."),
            ("tutorial", ONE, "The document rests on one paper."),
            ("tutorial", "Penguins.\n", "The document cites no paper."),
        ],
    )
    def test_the_sentence_uses_the_reports_unit(self, genre, body, sentence):
        draft = scoped(drafted_as(body), genre)
        filed(draft, "synthesis")
        assert said(draft, "synthesis") == sentence

    def test_its_findings_say_which_paper_and_what_was_declared(self):
        run = "".join(f"{MIRROR[:-1]} [@{OVERVIEW}].\n\n" for _ in range(3))
        body = (
            f"## A\n\n{run}{MIRROR[:-1]} [@{SYNC}].\n\n"
            f"## B\n\n<!-- single-source: only one exists -->\n{self.ONE}\n## C\n\n{self.ONE}"
        )
        draft = scoped(drafted_as(body), "textbook-chapter")
        filed(draft, "synthesis")
        rows = {row["section"]: row for row in found(draft, "synthesis")}
        assert (rows["C"]["citekey"], rows["C"]["note"]) == (
            OVERVIEW,
            "this section rests on one paper",
        )
        assert rows["B"]["note"] == ("this section rests on one paper; declared: only one exists")
        assert rows["A"]["citekey"] is None
        assert rows["A"]["note"] == (
            f"3 paragraphs in a row on one paper, in a section citing {OVERVIEW}, {SYNC}"
        )
        assert {row["text"] for row in rows.values()} == {""}


def _row(author, kept, share, **counts):
    return {
        "author": author,
        "words": kept,
        "equations": 0,
        "code": 0,
        "figures": 0,
        "written": kept,
        "kept": kept,
        "share": share,
        "declared": 0,
        **counts,
    }


class TestAuthorship:
    def test_each_author_with_a_share_is_named(self):
        draft = _second_example()
        filed(draft, "authorship")
        assert said(draft, "authorship") == "You 68%, agents 32%."
        yours, theirs = found(draft, "authorship")
        assert (yours["id"], yours["text"], yours["line"]) == ("person", "You", None)
        assert yours["note"] == "68%: 16 words, 1 equation"
        assert theirs["note"] == "32%: 6 words, 1 code block, 1 figure"

    def test_no_agent_run_on_record_is_said_beside_the_share(self):
        draft = drafted_as("One two three.\n")
        filed(draft, "authorship")
        assert said(draft, "authorship") == "You 100%. No agent run is on record."

    def test_a_run_still_open_is_said(self):
        draft = drafted_as("One two three.\n")
        filed(draft, "authorship")
        note = "An agent run is open: what changed since counts elsewhere."
        edited(draft, "authorship", lambda report: report.update(notes=[note]))
        assert said(draft, "authorship") == "You 100%. An agent run was open."

    @pytest.mark.parametrize(
        ("here", "rows", "sentence"),
        [
            (
                "person",
                [_row("person", 999, 100), _row("agents", 1, 0)],
                "You over 99%, agents under 1%.",
            ),
            ("person", [_row("person", 0, 0), _row("agents", 0, 0)], "Nothing to count."),
            ("person", [_row("person", 0, 0), _row("agents", 5, 100)], "Agents 100%."),
            (
                "jane",
                [_row("jane", 1, 33), _row("bob", 1, 33), _row("person", 1, 33)],
                "You 33%, bob 33%, no name set 33%.",
            ),
            (
                "person",
                [_row("jane", 1, 50), _row("person", 1, 50)],
                "jane 50%, no name set 50%.",
            ),
        ],
    )
    def test_names_and_small_shares_read_right(self, here, rows, sentence):
        draft = drafted_as("One two three.\n")
        filed(draft, "authorship")
        edited(draft, "authorship", lambda report: report.update(rows=rows, notes=[]))
        with writing_as(here):
            assert said(draft, "authorship") == sentence

    def test_declared_words_are_told_apart_in_a_finding(self):
        draft = drafted_as("One two three.\n")
        filed(draft, "authorship")
        rows = [_row("person", 1, 50), _row("agents", 1, 50, declared=1)]
        edited(draft, "authorship", lambda report: report.update(rows=rows))
        assert found(draft, "authorship")[1]["note"] == "50%: 1 word; 1 declared, not recorded"


class TestDigest:
    def _filed(self, body):
        draft = scoped(drafted_as(body), "digest")
        filed(draft, "digest")
        return draft

    @pytest.mark.parametrize(
        ("body", "sentence"),
        [
            ("# A\n", "No prose to check."),
            (
                f"{MATCHED} [@{OVERVIEW}, p. 2]\n",
                "0 of 14 words are neither verified as copied nor supported by a source.",
            ),
            (
                f"Penguins swim. [@{FACTORY}]\n",
                "0 of 2 words are neither verified as copied nor supported by a source. "
                "2 could not be checked.",
            ),
            (
                "Penguins swim.\n",
                "2 of 2 words are neither verified as copied nor supported by a source.",
            ),
            (
                "Penguins.\n",
                "1 of 1 word is neither verified as copied nor supported by a source.",
            ),
        ],
    )
    def test_the_sentence_counts_words(self, body, sentence):
        assert said(self._filed(body), "digest") == sentence

    def test_its_findings_give_the_class_and_the_reason(self):
        rows = found(self._filed("# A\n\nPenguins swim.\n"), "digest")
        assert rows[0]["text"] == "Penguins swim."
        assert (rows[0]["section"], rows[0]["line"], rows[0]["citekey"]) == ("A", 3, None)
        assert rows[0]["note"] == "unsupported-text: no citation covers it"


class TestUnion:
    def _filed(self, book, *units, **options):
        path = assemble(book, units, **options)
        filed(path, "union")
        return path

    def test_no_loss_is_a_count_of_none(self, book):
        write_record(book, "ch-model", [OVERVIEW])
        write_record(book, "ch-data", [SYNC])
        path = self._filed(book, "ch-model", "ch-data")
        assert said(path, "union") == "No paper lost in assembly."

    def test_losses_and_papers_from_outside_are_counted(self, book):
        write_record(book, "ch-model", [OVERVIEW])
        write_record(book, "ch-data", [SYNC])
        path = self._filed(book, "ch-model", beside={"cover.tex": f"\\cite{{{FACTORY}}}\n"})
        assert said(path, "union") == "1 paper lost in assembly, 1 cited outside any unit."
        lost, outside = found(path, "union")
        assert (lost["citekey"], lost["note"]) == (SYNC, "lost in assembly with ch-data")
        assert (outside["citekey"], outside["note"]) == (FACTORY, "cited outside any unit")

    def test_what_was_not_compared_is_said(self, book):
        write_record(book, "ch-model", [OVERVIEW])
        path = self._filed(book, "ch-model", unresolved=["gone.tex"])
        assert said(path, "union") == (
            "No paper lost in assembly. 1 of 2 units was not compared. "
            "1 included file was not read."
        )
        path = self._filed(book, unresolved=["gone.tex", "lost.tex"])
        write_record(book, "ch-model", [OVERVIEW]).unlink()
        filed(path, "union")
        assert said(path, "union") == (
            "None of 2 units could be compared. 2 included files were not read."
        )

    def test_an_outline_of_no_unit_has_nothing_to_compare(self, book):
        path = self._filed(book)
        edited(path, "union", lambda report: report.update(units_checked=[], units_unchecked=[]))
        assert said(path, "union") == "No unit to compare."


class TestWhereDigestAndUnionShow:
    def test_digest_only_in_a_digest(self):
        assert list(checks(scoped(drafted_as("# A\n"), "digest")))[-1] == "digest"
        assert "digest" not in checks(scoped(drafted_as("# A\n"), "survey"))

    @pytest.mark.parametrize("name", ["book.tex", "book.md"])
    def test_union_in_an_assembled_book(self, isolated_config, name):
        write_book_spec(config.DRAFTS_DIR / "twins", SPEC_MD)
        path = config.RENDERED_DIR / "twins" / name
        path.parent.mkdir(parents=True)
        path.write_text("Words.\n", encoding="utf-8")
        shown = checks(path)
        assert list(shown)[-1] == "union"
        assert shown["coverage"]["needs"]

    def test_union_in_no_other_file(self, isolated_config):
        write_book_spec(config.DRAFTS_DIR / "twins", SPEC_MD)
        unit = config.DRAFTS_DIR / "twins" / "ch-model.md"
        unit.write_text("Words.\n", encoding="utf-8")
        no_outline = drafted_as("Words.\n", "book.tex")
        unmirrored = config.CONTENT_DIR / "loose" / "book.tex"
        unmirrored.parent.mkdir()
        unmirrored.write_text("Words.\n", encoding="utf-8")
        for path in (unit, no_outline, unmirrored):
            assert "union" not in checks(path)


def test_the_sample_surveys_filed_reports_read_as_written(isolated_config):
    for folder in ("drafts", "review", "dossiers"):
        shutil.copytree(SAMPLE / folder, config.CONTENT_DIR / folder, dirs_exist_ok=True)
    draft = config.DRAFTS_DIR / "dt-overview" / "survey.md"
    assert {aid: check["said"] for aid, check in checks(draft).items()} == {
        "provenance": "20 citations checked.",
        "support": "None of 20 claims could be scored.",
        "quotation": (
            "None of 5 quotes could be checked. "
            "The quotations in the draft's own text were not looked at."
        ),
        "coverage": "5 of the 5 papers your searches found are cited.",
        "verbatim": ("11 runs of words shared with a paper. The meaning-based tier did not run."),
        "uncited": "8 of 23 sentences cite nothing.",
        "synthesis": "4 of 7 citing paragraphs rest on one paper.",
        "authorship": None,
    }
