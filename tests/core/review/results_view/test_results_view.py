import inspect
import json
import os
import re
import shutil
from pathlib import Path

import pytest

from chitragupta.core import config, review
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import unit
from chitragupta.core.draft.dossier._retrieval import log_retrieval
from chitragupta.core.refusals import Refusal, UsageRefused
from chitragupta.core.results import INVOCATIONS
from chitragupta.core.review import _aids, entailment
from chitragupta.core.review.verbatim_check import _embed_match
from chitragupta.core.review.results_view import _shape, build_results, CHECKS, SLOW
from chitragupta.core.review.results_view._phrases import REASONS
from tests.conftest import add_item, plant_sidecar
from tests.core.draft.authorship.helpers import writing_as
from tests.core.review.test_authorship import _second_example
from tests.core.review.test_review_citekey_union import SPEC_MD, assemble, write_record
from tests.core.review.test_sources import FakeEntailer
from tests.kits.book import write_book_spec
from tests.kits.draft import drafted_as

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
FACTORY = "sample_dt_factory_2022"
BOOK_SPEC = SPEC_MD
SAMPLE = Path(__file__).resolve().parents[4] / "docs/examples/sample-project/content"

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
    aid: inspect.signature(_aids.builder(aid)).parameters for aid in (*CHECKS, "digest", "union")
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
            "reader",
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
        draft.write_text(f"# B\n\n{MIRROR}\n", encoding="utf-8")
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
        [(aid, field) for aid in CHECKS[:-1] for field in _shape.needed(aid)],
    )
    def test_each_field_a_sentence_counts_is_needed(self, aid, field, monkeypatch, paper):
        monkeypatch.setattr(entailment, "open_entailer", lambda: (FakeEntailer({}), None))
        paper(OVERVIEW, "overview of twins")
        draft = drafted_as(f"{MIRROR[:-1]} [@{OVERVIEW}].\n")
        filed(draft, aid, *([["overview"]] if aid == "coverage" else []))
        assert said(draft, aid) not in (None, OLDER)
        edited(draft, aid, lambda report: report.pop(field))
        assert said(draft, aid) == OLDER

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
        draft.write_text(draft.read_text(encoding="utf-8") + "\nMore.\n", encoding="utf-8")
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
        assert said(draft, "provenance") == (
            "2 citations looked at, 1 with no readable source text."
        )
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
        assert rows[FACTORY]["note"] == "source unavailable: not found in the corpus"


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
        assert unscored["note"] == "not scored: not found in the corpus"
        assert (scored["note"], scored["text"]) == ("support score 50%, from p.2", MIRROR)
        edited(draft, "support", lambda report: report["findings"][1].pop("passage"))
        assert found(draft, "support")[1]["note"] == "support score 50%"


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

    def test_quotes_not_checked_follow_with_the_reason(self):
        draft = self._filed(
            f'It says "{MATCHED[:-1]}" [@{FACTORY}].\n\n'
            f'And "made up words in here" [@{OVERVIEW}].\n'
        )
        absent, unchecked = found(draft, "quotation")
        assert absent["text"] == "made up words in here"
        assert (unchecked["citekey"], unchecked["text"], unchecked["line"]) == (FACTORY, "", None)
        assert unchecked["note"] == (
            "quotation in the draft could not be checked: not found in the corpus"
        )

    def test_a_report_that_gives_no_reason_for_a_quote_is_of_an_older_release(self):
        draft = self._filed(f'It says "{MATCHED[:-1]}" [@{FACTORY}].\n')
        edited(draft, "quotation", lambda report: report["quotes"][0].pop("reason"))
        assert said(draft, "quotation") == OLDER

    def test_a_dossier_quote_not_checked_says_which_and_why_in_plain_words(self):
        for folder in ("drafts", "review", "dossiers"):
            shutil.copytree(SAMPLE / folder, config.CONTENT_DIR / folder, dirs_exist_ok=True)
        draft = config.DRAFTS_DIR / "dt-overview" / "survey.md"
        rows = found(draft, "quotation")
        assert len(rows) == 5
        assert {row["note"] for row in rows} == {
            "quote in the dossier could not be checked: the paper's text is known only page by "
            "page, with no sure reading order"
        }

        def second(report):
            report["quotes"][0].update(index=2, of=3)

        edited(draft, "quotation", second)
        assert found(draft, "quotation")[0]["note"].startswith(
            "quote in the dossier (quote 2 of 3)"
        )


@pytest.mark.parametrize("opening", [opening for opening, _ in REASONS])
def test_each_reason_put_in_plain_words_is_one_an_aid_gives(opening):
    core = Path(review.__file__).parents[1]
    files = ("corpus/passages/__init__.py", "review/claim_support.py", "review/_quotation_match.py")
    source = "".join((core / name).read_text(encoding="utf-8") for name in files)
    assert opening in re.sub(r'"\n\s*f?"', "", source)


BOTH = ["overview", "synchronisation"]


class TestCoverage:
    def _filed(self, body, *queries, **options):
        draft = drafted_as(body)
        filed(draft, "coverage", list(queries), **options)
        return draft

    @pytest.mark.parametrize(
        ("body", "queries", "sentence"),
        [
            ("# A\n", ["penguins"], "The top 5 results of the search give no paper."),
            (
                "# A\n",
                ["overview"],
                "The top 5 results of the search give 1 paper; it is not cited.",
            ),
            (
                f"A [@{OVERVIEW}].\n",
                ["overview"],
                "The top 5 results of the search give 1 paper; it is cited.",
            ),
            (
                "# A\n",
                BOTH,
                "Together, the top 5 results of each search give 2 different papers; "
                "none is cited.",
            ),
            (
                f"A [@{OVERVIEW}].\n",
                BOTH,
                "Together, the top 5 results of each search give 2 different papers; 1 is cited.",
            ),
            (
                f"A [@{OVERVIEW}; @{SYNC}].\n",
                BOTH,
                "Together, the top 5 results of each search give 2 different papers; "
                "all are cited.",
            ),
        ],
    )
    def test_the_sentence_counts_papers_found_and_cited(self, body, queries, sentence):
        assert said(self._filed(body, *queries), "coverage") == sentence

    def test_it_needs_a_recorded_search_even_with_a_report_on_file(self):
        draft = drafted_as("# A\n")
        needs = (
            "No search is recorded for this draft, so this check needs a query each time it runs."
        )
        assert checks(draft)["coverage"]["needs"] == needs
        filed(draft, "coverage", ["overview"])
        check = checks(draft, "coverage")["coverage"]
        assert check["needs"] == needs
        assert check["said"] == "The top 5 results of the search give 1 paper; it is not cited."
        assert check["modified"] and set(check["files"]) == {"md", "json"} and check["findings"]
        log_retrieval(draft, "search", "overview", 5, 1, 10)
        assert {check["needs"] for check in checks(draft).values()} == {None}

    def test_a_report_of_the_first_result_alone_reads_right(self):
        draft = self._filed(f"A [@{SYNC}].\n", *BOTH, k=1)
        assert said(draft, "coverage") == (
            "Together, the top result of each search gives 2 different papers; 1 is cited."
        )
        assert found(draft, "coverage")[0]["note"] == "not cited; the top result of: overview"

    def test_one_search_alone_is_not_added_up(self):
        draft = self._filed(f"A [@{SYNC}].\n", "synchronisation", k=1)
        assert said(draft, "coverage") == "The top result of the search gives 1 paper; it is cited."
        draft = self._filed("# A\n", "twins")
        edited(draft, "coverage", lambda report: report.update(candidates_total=3))
        assert said(draft, "coverage") == (
            "The top 5 results of the search give 3 papers; none is cited."
        )
        assert said(self._filed("# A\n", "penguins", "whales"), "coverage") == (
            "Together, the top 5 results of each search give no paper."
        )

    def test_more_than_one_but_not_all_is_plural(self):
        draft = self._filed("# A\n", *BOTH)

        def seven(report):
            report.update(candidates_total=9, cited_candidates_total=7)

        edited(draft, "coverage", seven)
        assert said(draft, "coverage") == (
            "Together, the top 5 results of each search give 9 different papers; 7 are cited."
        )

    def test_its_findings_name_the_paper_and_the_search(self):
        draft = self._filed(f"A [@{SYNC}].\n", "overview", "overview twins")
        uncited, outside = found(draft, "coverage")
        assert (uncited["citekey"], uncited["text"]) == (OVERVIEW, "An overview")
        assert uncited["note"] == "not cited; in the top 5 results of: overview; overview twins"
        assert (outside["citekey"], outside["text"]) == (SYNC, "")
        assert outside["note"] == "cited, but not in the top 5 results of any search"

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

    def _restated(self, body, count, **fields):
        draft = self._filed(body)

        def change(report):
            row = {**report["findings"][0], "tier": "embedding", "score": 0.8}
            kept = report["findings"] if fields.pop("keep", True) else []
            report.update({"tiers_not_run": [], "findings": kept + [row] * count, **fields})

        edited(draft, "verbatim", change)
        return draft

    def test_what_was_not_looked_for_is_said_beside_the_count(self):
        draft = self._filed(f"It says {RUN} here [@{OVERVIEW}].\n")
        assert said(draft, "verbatim") == (
            "1 run of 8 or more words is shared with a paper. "
            "Passages reworded from a paper were not looked for."
        )
        assert said(self._filed("Nothing copied.\n"), "verbatim") == (
            "No run of 8 or more words is shared with a paper. "
            "Passages reworded from a paper were not looked for."
        )

    def test_the_length_is_the_reports_own(self):
        draft = self._filed(
            "It says alpha bexo gamov delka epsilo zenith etaro thelos.\n", min_run=9
        )
        assert said(draft, "verbatim").startswith("No run of 9 or more words is shared")

    def test_several_runs_are_plural(self):
        draft = self._reported(f"It says {RUN} here.\n\nAgain {RUN} there.\n")
        assert said(draft, "verbatim") == "2 runs of 8 or more words are shared with a paper."

    def test_a_run_with_words_changed_is_not_called_the_same(self):
        near = " ".join(w if n % 2 else f"z{n}" for n, w in enumerate(RUN.split(), 1))
        draft = self._reported(f"It says {near} here.\n")
        assert said(draft, "verbatim") == (
            "1 run of 8 or more words is shared with a paper, but not word for word."
        )
        (row,) = found(draft, "verbatim")
        assert row["note"].startswith("11 words, nearly the same on p.1")
        other = " ".join(f"y{n}" if n % 2 else w for n, w in enumerate(RUN.split(), 1))
        draft = self._reported(f"It says {near} here.\n\nAgain {other} there.\n")
        assert said(draft, "verbatim") == (
            "2 runs of 8 or more words are shared with a paper, none of them word for word."
        )
        draft = self._reported(f"It says {near} here.\n\nAgain {RUN} there.\n")
        assert said(draft, "verbatim") == (
            "2 runs of 8 or more words are shared with a paper, 1 of them not word for word."
        )

    def test_a_reworded_passage_is_counted_apart_with_its_bound(self):
        assert _embed_match.SECTION_LIMIT == 1
        body = f"It says {RUN} here.\n"
        assert said(self._restated(body, 1), "verbatim") == (
            "1 run of 8 or more words is shared with a paper. "
            "1 passage is close in meaning to a paper; at most one is listed for each section."
        )
        assert "2 passages are close in meaning" in said(self._restated(body, 2), "verbatim")
        row = found(self._restated(body, 1), "verbatim")[1]
        assert row["note"] == (
            "12 words, close in meaning to p.1 of the paper, its paragraph does not cite the paper"
        )

    @pytest.mark.parametrize(
        ("gaps", "caveat"),
        [
            (
                [{"tier": "embedding", "partial": True}],
                "Not every cited paper and section was searched for reworded passages.",
            ),
            (
                [{"tier": "embedding", "partial": True, "earlier": True}],
                "Reworded passages are from an earlier run, kept where the draft's words are "
                "unchanged.",
            ),
            (
                [
                    {
                        "tier": "embedding",
                        "partial": True,
                        "earlier": True,
                        "changed": 1,
                        "capped": 1,
                    }
                ],
                "Reworded passages are from an earlier run, kept where the draft's words are "
                "unchanged; 1 was left out since its words changed. That run stopped at its "
                "longest finding, so it may have missed others.",
            ),
            (
                [
                    {"tier": "embedding", "partial": True},
                    {"tier": "embedding", "partial": True, "earlier": True, "changed": 2}
                    | {"capped": 5},
                ],
                "Not every cited paper and section was searched for reworded passages. "
                "Reworded passages are from an earlier run, kept where the draft's words are "
                "unchanged; 2 were left out since their words changed. That run stopped at its 5 "
                "longest findings, so it may have missed others.",
            ),
            (
                [{"tier": "exact", "partial": True}],
                "Some text could not be read, so copied words may be missing.",
            ),
            ([{"tier": "embedding"}], "Passages reworded from a paper were not looked for."),
        ],
    )
    def test_what_was_not_compared_is_said(self, gaps, caveat):
        draft = self._filed("Nothing copied.\n")
        gaps = [{"reason": "r", **gap} for gap in gaps]
        edited(draft, "verbatim", lambda report: report.update(tiers_not_run=gaps))
        assert said(draft, "verbatim") == (
            f"No run of 8 or more words is shared with a paper. {caveat}"
        )

    def test_a_real_refile_carries_the_earlier_runs_cap_and_changes(self):
        draft = self._restated(f"It says {RUN} here.\n", 1, limit=2)

        def elsewhere(report):
            report["findings"][1].update(draft_text="gone words", char_start=0, char_end=5)

        edited(draft, "verbatim", elsewhere)
        _aids.builder("verbatim")(draft, write=True, lexical=True)
        assert said(draft, "verbatim") == (
            "1 run of 8 or more words is shared with a paper. Reworded passages are from an "
            "earlier run, kept where the draft's words are unchanged; 1 was left out since its "
            "words changed. That run stopped at its 2 longest findings, so it may have missed "
            "others."
        )

    def test_a_scan_that_compared_nothing_counts_nothing(self):
        for key in (OVERVIEW, SYNC):
            (config.PARSED_DIR / f"{key}.txt").unlink()
        draft = self._filed("Nothing copied.\n")
        assert said(draft, "verbatim") == (
            "Copied words could not be looked for. "
            "Passages reworded from a paper were not looked for."
        )

    def test_a_cut_list_makes_no_claim_of_no_run(self):
        body = f"It says {RUN} here.\n"
        assert said(self._restated(body, 1, keep=False, limit=1), "verbatim") == (
            "1 passage is close in meaning to a paper; at most one is listed for each section. "
            "The report stops at its longest finding, so others may be missing."
        )
        draft = self._reported(f"It says {RUN} here.\n\nAgain {RUN} there.\n", limit=2)
        assert said(draft, "verbatim") == (
            "2 runs of 8 or more words are shared with a paper. "
            "The report stops at its 2 longest findings, so others may be missing."
        )
        assert said(self._reported("Nothing.\n", limit=2), "verbatim") == (
            "No run of 8 or more words is shared with a paper."
        )

    def test_a_limit_of_none_at_all_lists_nothing_and_says_so(self):
        draft = drafted_as(f"It says {RUN} here.\n")
        filed(draft, "verbatim", limit=0)
        assert said(draft, "verbatim") == (
            "The report was told to list nothing. "
            "Passages reworded from a paper were not looked for."
        )

    def test_what_the_allowlist_or_the_declared_terms_cover_is_said(self):
        for count, tail in (
            (1, "1 match was left out: the allowlist or the project's declared terms cover it."),
            (
                2,
                "2 matches were left out: the allowlist or the project's declared terms cover "
                "them.",
            ),
        ):
            draft = self._reported("Nothing.\n", suppressed=count)
            assert said(draft, "verbatim") == (
                f"No run of 8 or more words is listed as shared with a paper. {tail}"
            )

    def test_its_findings_quote_the_draft_and_give_the_page(self):
        (row,) = found(self._filed(f"# A\n\nIt says {RUN} here.\n"), "verbatim")
        assert (row["text"], row["citekey"], row["line"]) == (RUN, OVERVIEW, 3)
        assert row["note"] == (
            "12 words, the same on p.1 of the paper, its paragraph does not cite the paper"
        )
        (row,) = found(self._filed(f'It says "{RUN}" [@{OVERVIEW}].\n'), "verbatim")
        assert row["note"] == "12 words, the same on p.1 of the paper, touches quotation marks"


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
        assert authors(draft)[1]["note"] == "1 declared, not recorded"

    def test_every_author_has_its_counts_when_the_check_is_asked_for(self):
        draft = drafted_as("One two three.\n")
        filed(draft, "authorship")
        rows = [_row("person", 0, 0), _row("jane", 999, 100), _row("agents", 1, 0)]
        edited(draft, "authorship", lambda report: report.update(rows=rows))
        assert authors(draft) == [
            _counts("You", 0, "0%"),
            _counts("jane", 999, "over 99%"),
            _counts("agents", 1, "under 1%"),
        ]
        assert checks(draft)["authorship"]["authors"] == []

    def test_a_report_that_cannot_be_read_gives_no_author(self):
        draft = drafted_as("One two three.\n")
        filed(draft, "authorship")
        edited(draft, "authorship", lambda report: report.pop("rows"))
        assert authors(draft) == []


def authors(draft):
    return checks(draft, "authorship")["authorship"]["authors"]


def _counts(author, words, share):
    counts = dict.fromkeys(("equations", "code", "figures"), 0)
    return {"author": author, "words": words, **counts, "kept": words, "share": share, "note": None}


SOURCE = (
    "Layered twins separate the physical entity from its models. "
    "Each layer exposes one interface to the next."
)
COPIED = "Layered twins separate the physical entity from its models."
NEARLY = "Layered twins separate the physical entity from its many models."
REWORDED = "Twins separate the physical entity, by layers, using machines, sensors and people."
NONE_LISTED = "No sentence was nearly copied, reworded or without support."


class TestDigest:
    @pytest.fixture(autouse=True)
    def _source(self, _corpus):
        plant_sidecar(OVERVIEW, [{"text": SOURCE, "page": 2, "label": "text"}])

    def _filed(self, body):
        draft = scoped(drafted_as(body), "digest")
        filed(draft, "digest")
        return draft

    def _cited(self, *sentences):
        return self._filed("# A\n\n" + "\n\n".join(f"{s} [@{OVERVIEW}, p. 2]" for s in sentences))

    def test_a_digest_of_exact_copies(self):
        assert said(self._cited(COPIED), "digest") == NONE_LISTED
        assert said(self._filed("# A\n"), "digest") == "No prose to check."

    @pytest.mark.parametrize(
        ("sentence", "part", "note"),
        [
            (
                "Penguins swim south.",
                "1 with no support found in a paper",
                "few of its words are in any one passage of the paper it cites",
            ),
            (NEARLY, "1 nearly copied", "nearly copied from p. 2; missing: many"),
            (REWORDED, "1 in other words than the paper's", "not copied word for word"),
        ],
    )
    def test_each_class_is_counted_as_what_it_is(self, sentence, part, note):
        draft = self._cited(sentence)
        assert said(draft, "digest") == f"Sentences not copied word for word: {part}."
        assert note in [row["note"] for row in found(draft, "digest")][0]

    def test_the_classes_stand_side_by_side(self):
        draft = self._cited(COPIED, "Penguins swim south.", "Dogs bark at night.", NEARLY, REWORDED)
        assert said(draft, "digest") == (
            "Sentences not copied word for word: 2 with no support found in a paper, 1 nearly "
            "copied, 1 in other words than the paper's."
        )

    def test_a_sentence_under_no_citation_says_so(self):
        rows = found(self._filed("# A\n\nPenguins swim.\n"), "digest")
        assert rows[0]["text"] == "Penguins swim."
        assert (rows[0]["section"], rows[0]["line"], rows[0]["citekey"]) == ("A", 3, None)
        assert rows[0]["note"] == "no support found: no citation covers it"

    def test_a_loose_reference_is_said_and_listed(self):
        draft = self._cited(f"{COPIED} As Fig. 7 shows, twins differ.")
        dangling = [r for r in found(draft, "digest") if "Fig. 7" in (r["note"] or "")]
        assert dangling[0]["note"] == "names Fig. 7, which the digest does not contain"
        assert said(draft, "digest").endswith("1 phrase points to something not in the digest.")

    def test_a_repeated_passage_is_said_and_listed(self):
        draft = self._cited(COPIED, COPIED)
        assert said(draft, "digest") == f"{NONE_LISTED} 1 sentence repeats earlier text."
        assert found(draft, "digest")[0]["note"] == "already copied at line 3"
        draft = self._cited(COPIED, COPIED, COPIED)
        assert said(draft, "digest").endswith("2 sentences repeat earlier text.")

    def test_words_not_checked_and_the_authors_own_are_said(self):
        assert said(self._filed(f"Penguins swim. [@{FACTORY}]\n"), "digest") == (
            "None of 2 words could be checked."
        )
        others = "No other sentence was nearly copied, reworded or without support."
        body = f"{COPIED} [@{OVERVIEW}, p. 2]\n\nPenguins swim. [@{FACTORY}]\n"
        assert said(self._filed(body), "digest") == f"2 words could not be checked. {others}"
        body = f"{COPIED} [@{OVERVIEW}, p. 2]\n\n<!-- own: mine -->\nPenguins swim.\n"
        assert said(self._filed(body), "digest") == (
            f"2 words are marked as the author's own. {others}"
        )

    def test_nothing_is_claimed_of_words_never_looked_at(self):
        own = "<!-- own: mine -->\nPenguins swim south in winter.\n"
        marked = "5 words are marked as the author's own."
        assert said(self._filed(own), "digest") == marked
        body = f"{own}\nPenguins swim. [@{FACTORY}]\n"
        assert said(self._filed(body), "digest") == f"{marked} 2 words could not be checked."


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
        assert said(path, "union") == (
            "1 paper lost in assembly, 1 cited outside any chapter or section."
        )
        lost, outside = found(path, "union")
        assert (lost["citekey"], lost["note"]) == (
            SYNC,
            "cited by ch-data, which the book leaves out",
        )
        assert (outside["citekey"], outside["note"]) == (
            FACTORY,
            "cited outside any chapter or section",
        )

    def test_what_was_not_compared_is_said(self, book):
        write_record(book, "ch-model", [OVERVIEW])
        path = self._filed(book, "ch-model", unresolved=["gone.tex"])
        assert said(path, "union") == (
            "No paper is known to be lost in assembly. 1 of 2 chapters or sections was not "
            "compared, so papers cited outside them could not be worked out. "
            "1 included file was not read."
        )
        path = self._filed(book, unresolved=["gone.tex", "lost.tex"])
        write_record(book, "ch-model", [OVERVIEW]).unlink()
        filed(path, "union")
        assert said(path, "union") == (
            "None of 2 chapters or sections could be compared. 2 included files were not read."
        )

    @pytest.mark.parametrize("unread", [False, True])
    def test_a_paper_that_may_still_be_in_the_book_is_not_called_lost(self, book, unread):
        write_record(book, "ch-data", [SYNC, OVERVIEW])
        text = f"## What a model is\n\nA claim [@{SYNC}; @{OVERVIEW}].\n"
        if unread:
            write_record(book, "ch-model", [FACTORY])
        else:
            unit.draft_path(book, "ch-model").write_text(text, encoding="utf-8")
        path = self._filed(book, "ch-model", unresolved=["gone.tex"] if unread else [])
        assert said(path, "union").startswith(
            "2 papers may be lost in assembly, or be in a part of the book not compared or read."
        )
        assert {row["note"] for row in found(path, "union")} == {
            "cited by ch-data, which the book leaves out; it may still be in a part not compared "
            "or read"
        }

    def test_papers_from_outside_are_told_apart_from_a_loss_in_doubt(self, book):
        write_record(book, "ch-model", [OVERVIEW])
        write_record(book, "ch-data", [SYNC])
        beside = {"cover.tex": f"\\cite{{{FACTORY}}}\n"}
        path = self._filed(book, "ch-model", beside=beside, unresolved=["gone.tex"])
        assert said(path, "union") == (
            "1 paper may be lost in assembly, or be in a part of the book not compared or read. "
            "1 is cited outside any chapter or section. 1 included file was not read."
        )

    def test_a_chapter_left_out_and_not_compared_cannot_hold_the_paper(self, book):
        write_record(book, "ch-data", [SYNC])
        path = self._filed(book)
        assert said(path, "union").startswith("1 paper lost in assembly. 1 of 2 chapters")

    def test_one_chapter_not_compared_is_singular(self, book):
        path = self._filed(book)
        edited(path, "union", lambda report: report["units_unchecked"].pop())
        assert said(path, "union") == "The only chapter or section could not be compared."

    def test_an_outline_of_no_unit_has_nothing_to_compare(self, book):
        path = self._filed(book)
        edited(path, "union", lambda report: report.update(units_checked=[], units_unchecked=[]))
        assert said(path, "union") == "No chapter or section to compare."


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
        chapter = config.DRAFTS_DIR / "twins" / "ch-model.md"
        chapter.write_text("Words.\n", encoding="utf-8")
        no_outline = drafted_as("Words.\n", "book.tex")
        unmirrored = config.CONTENT_DIR / "loose" / "book.tex"
        unmirrored.parent.mkdir()
        unmirrored.write_text("Words.\n", encoding="utf-8")
        for path in (chapter, no_outline, unmirrored):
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
        "coverage": (
            "Together, the top 5 results of each search give 5 different papers; all are cited."
        ),
        "verbatim": (
            "11 runs of 8 or more words are shared with a paper, 3 of them not word for word. "
            "Passages reworded from a paper were not looked for."
        ),
        "uncited": "8 of 23 sentences cite nothing.",
        "reader": None,
        "synthesis": "4 of 7 citing paragraphs rest on one paper.",
        "authorship": None,
    }
