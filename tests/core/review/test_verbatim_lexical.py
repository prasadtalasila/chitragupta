import json

import pytest

from chitragupta.core import config, overlap
from chitragupta.core import review
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _run_record, _verbatim_run
from chitragupta.core.review import verbatim_check as vc
from chitragupta.core.review.verbatim_check import lexical_scan, _scan, _scan_notes
from chitragupta.core.review.verbatim_cards import build_verbatim_cards
from chitragupta.core.corpus.pdf_text._backends import _extract_pdftotext
from tests.conftest import REPO_ROOT, add_parsed_item, content_draft, pdftotext_available

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
SOURCE = "alpha bexo gamov delka epsilo zenith etaro thelos iotara kappor lambdo muvex"
RESTATED = "quartz ember lantern harbor willow summit pebble orchard meadow glacier thistle canyon"


def filed(text, passage, **over):
    at = text.index(passage)
    return {
        "id": "aaaaaaaaaaaa",
        "citekey": OVERVIEW,
        "page": 1,
        "end_page": 1,
        "tier": "embedding",
        "span_words": 12,
        "matched_words": 12,
        "start": 0,
        "line": 1,
        "paragraph": 1,
        "end_paragraph": 1,
        "char_start": at,
        "char_end": at + len(passage),
        "draft_text": passage,
        "fragment": passage,
        "context": passage,
        "cites_source": False,
        "quoted": False,
        "score": 0.5,
        "source_text": "src",
        "names": False,
        "aligned_citekeys": [OVERVIEW, SYNC],
        "severity": "short",
    } | over


@pytest.fixture
def source(ledger_con, tmp_path):
    add_parsed_item(ledger_con, tmp_path, OVERVIEW, SOURCE)


def scanned(text, name="d.md"):
    draft = content_draft(config, f"drafts/{name}")
    draft.write_text(text, encoding="utf-8")
    return lexical_scan.scan(draft, 8, 1)


class TestKeptEmbeddingFindings:
    def test_kept_finding_moves_with_its_words(self, source):
        before = f"Opening line.\n\nSome words, {RESTATED} done.\n"
        old = filed(before, RESTATED, line=3, paragraph=2, end_paragraph=2)
        now = scanned("Inserted.\n" + before)

        kept, dropped = lexical_scan.kept_embedding([old], now)

        [moved] = kept
        assert dropped == 0
        assert moved["id"] == old["id"]
        assert moved["line"] == 4
        assert moved["paragraph"] == 2 and moved["end_paragraph"] == 2
        assert now.context.text[moved["char_start"] : moved["char_end"]] == RESTATED
        assert now.context.word_strs[moved["start"]] == "quartz"
        assert moved["span_words"] == 12
        assert RESTATED.split()[0] in moved["context"]
        assert moved["fragment"] == RESTATED

    def test_repeated_words_take_the_nearest_occurrence(self, source):
        text = f"{RESTATED} one.\n\nmiddle.\n\n{RESTATED} two.\n"
        now = scanned(text)
        second = text.rindex(RESTATED)

        [near_second], _ = lexical_scan.kept_embedding(
            [filed(text, RESTATED, char_start=second + 3, char_end=second + 3 + len(RESTATED))],
            now,
        )
        [near_first], _ = lexical_scan.kept_embedding([filed(text, RESTATED, char_start=2)], now)

        assert near_second["char_start"] == second
        assert near_second["paragraph"] == 3
        assert near_first["char_start"] == 0
        assert near_first["paragraph"] == 1

    def test_changed_words_are_dropped_and_counted(self, source):
        old = filed(f"Intro.\n\n{RESTATED} tail.\n", RESTATED)
        now = scanned("Intro.\n\nnothing alike remains here at all.\n")

        assert lexical_scan.kept_embedding([old], now) == ([], 1)

    def test_words_inside_a_word_are_not_a_match(self, source):
        old = filed(f"{RESTATED}\n", RESTATED)
        now = scanned(f"x{RESTATED}\n")

        assert lexical_scan.kept_embedding([old], now) == ([], 1)

    def test_a_finding_a_lexical_run_now_overlaps_is_dropped(self, source):
        text = f"[@{OVERVIEW}] {SOURCE} end.\n"
        now = scanned(text)
        same = filed(text, SOURCE)
        other = filed(text, SOURCE, citekey=SYNC)

        assert [f["tier"] for f in now.findings] == ["exact"]
        assert lexical_scan.kept_embedding([same], now) == ([], 0)
        assert lexical_scan.kept_embedding([other], now)[1] == 0
        assert len(lexical_scan.kept_embedding([other], now)[0]) == 1

    def test_only_embedding_findings_are_kept(self, source):
        text = f"Intro.\n\n{RESTATED} tail.\n"

        assert lexical_scan.kept_embedding(
            [filed(text, RESTATED, tier="exact")], scanned(text)
        ) == (
            [],
            0,
        )

    @pytest.mark.parametrize("key", [OVERVIEW, SYNC])
    def test_adding_the_citation_makes_a_kept_finding_cited(self, source, key):
        bare = f"Intro.\n\n{RESTATED} tail.\n"
        old = filed(bare, RESTATED)
        cited = f"Intro.\n\n{RESTATED} tail [@{key}].\n"

        assert old["aligned_citekeys"] == [OVERVIEW, SYNC]
        assert lexical_scan.kept_embedding([old], scanned(bare))[0][0]["cites_source"] is False
        assert lexical_scan.kept_embedding([old], scanned(cited))[0][0]["cites_source"] is True

    def test_removing_the_citation_makes_a_kept_finding_uncited(self, source):
        cited = f"Intro.\n\n{RESTATED} tail [@{OVERVIEW}].\n"
        bare = f"Intro.\n\n{RESTATED} tail.\n"
        old = filed(cited, RESTATED, cites_source=True)

        assert lexical_scan.kept_embedding([old], scanned(bare))[0][0]["cites_source"] is False

    def test_an_older_finding_keeps_its_filed_citation(self, source):
        bare = f"Intro.\n\n{RESTATED} tail.\n"
        own = f"Intro.\n\n{RESTATED} tail [@{OVERVIEW}].\n"
        other = f"Intro.\n\n{RESTATED} tail [@{SYNC}].\n"

        def older(text, **over):
            old = filed(text, RESTATED, **over)
            del old["aligned_citekeys"]
            return old

        assert lexical_scan.kept_embedding([older(bare, cites_source=True)], scanned(bare))[0][0][
            "cites_source"
        ]
        assert lexical_scan.kept_embedding([older(bare)], scanned(own))[0][0]["cites_source"]
        assert not lexical_scan.kept_embedding([older(bare)], scanned(other))[0][0]["cites_source"]
        assert not lexical_scan.kept_embedding([older(bare)], scanned(bare))[0][0]["cites_source"]
        assert (
            lexical_scan.kept_embedding([older(bare)], scanned(bare))[0][0]["aligned_citekeys"]
            == []
        )

    def test_quoting_a_kept_finding_marks_it_quoted(self, source):
        bare = f"Intro.\n\n{RESTATED} tail.\n"
        quoted = f'Intro.\n\n"{RESTATED}" tail.\n'
        old = filed(bare, RESTATED)

        assert lexical_scan.kept_embedding([old], scanned(bare))[0][0]["quoted"] is False
        assert lexical_scan.kept_embedding([old], scanned(quoted))[0][0]["quoted"] is True


def embedding(monkeypatch, found, not_run=()):
    def tier(*_args):
        return found, 0, list(not_run)

    monkeypatch.setattr(_scan, "_embed_tier_findings", tier)


def published_dict(finding):
    return {k: v for k, v in finding.items() if k != "severity"}


def printed(payload):
    return json.loads(json.dumps({k: v for k, v in payload.items() if k != "written"}))


@pytest.fixture
def written_draft(source, monkeypatch):
    text = f"Intro.\n\n{RESTATED} tail.\n"
    draft = content_draft(config, "drafts/w.md")
    draft.write_text(text, encoding="utf-8")
    embedding(monkeypatch, [published_dict(filed(text, RESTATED))])
    return draft


def refile(draft, **options):
    return printed(vc.build_verbatim_scan(draft, write=True, lexical=True, **options))


class TestLexicalRefile:
    def test_the_filed_restatements_are_kept_and_called_older(self, written_draft, monkeypatch):
        vc.build_verbatim_scan(written_draft, write=True)
        draft_text = written_draft.read_text(encoding="utf-8")
        written_draft.write_text("Inserted.\n" + draft_text, encoding="utf-8")

        def refuse(*_args):
            raise AssertionError("the embedder was loaded")

        monkeypatch.setattr(_scan, "_embed_tier_findings", refuse)
        payload = refile(written_draft)

        [entry] = payload["tiers_not_run"]
        assert entry["tier"] == "embedding" and entry["partial"] is True
        assert "from an earlier run" in entry["reason"]
        [found] = payload["findings"]
        assert found["tier"] == "embedding" and found["line"] == 4
        assert found["aligned_citekeys"] == [OVERVIEW, SYNC]

    def test_with_no_filed_report_the_tier_did_not_run(self, source, monkeypatch):
        draft = content_draft(config, "drafts/n.md")
        draft.write_text("Plain words only.\n", encoding="utf-8")

        payload = refile(draft)

        assert payload["findings"] == []
        [entry] = payload["tiers_not_run"]
        assert entry["partial"] is False and "did not run" in entry["reason"]

    def test_the_filed_reasons_stay_and_the_new_one_is_added_once(self, source, monkeypatch):
        draft = content_draft(config, "drafts/r.md")
        draft.write_text("Plain words only.\n", encoding="utf-8")
        embedding(monkeypatch, [], [{"reason": "renamed", "partial": True}])
        vc.build_verbatim_scan(draft, write=True)

        refile(draft)
        payload = refile(draft)

        entries = payload["tiers_not_run"]
        assert [e["reason"] for e in entries][0] == "renamed"
        assert len(entries) == 2
        assert "from an earlier run" in entries[1]["reason"]
        assert entries[1]["earlier"] is True and entries[1]["partial"] is True

    def test_the_dropped_restatements_add_up_until_a_full_scan(self, source, monkeypatch):
        second = "ferry gravel hinge ivory jacket kettle ladder marble needle oyster parcel quiver"
        text = f"Intro.\n\n{RESTATED} tail.\n\n{second} tail.\n"
        draft = content_draft(config, "drafts/c.md")
        draft.write_text(text, encoding="utf-8")
        found = [
            published_dict(filed(text, RESTATED)),
            published_dict(filed(text, second, id="bbbbbbbbbbbb")),
        ]
        embedding(monkeypatch, found)
        vc.build_verbatim_scan(draft, write=True)
        assert lexical_scan.filed_changed({"tiers_not_run": refile(draft)["tiers_not_run"]}) == 0

        draft.write_text(text.replace("quartz", "topaz"), encoding="utf-8")
        [entry] = refile(draft)["tiers_not_run"]
        assert entry["changed"] == 1
        [entry] = refile(draft)["tiers_not_run"]
        assert entry["changed"] == 1

        draft.write_text("Nothing is left of either.\n", encoding="utf-8")
        [entry] = refile(draft)["tiers_not_run"]
        assert entry["changed"] == 2

        embedding(monkeypatch, [])
        assert vc.build_verbatim_scan(draft, write=True)["tiers_not_run"] == []

    def test_an_earlier_entry_worded_otherwise_is_replaced_not_repeated(self, source):
        draft = content_draft(config, "drafts/e.md")
        draft.write_text("Plain words only.\n", encoding="utf-8")
        old = {"tier": "embedding", "reason": "older words", "partial": True, "earlier": True}
        review.write_json(draft, "verbatim", {"tiers_not_run": [old], "findings": []})

        [entry] = refile(draft)["tiers_not_run"]

        assert "from an earlier run" in entry["reason"]
        assert entry["changed"] == 0

    def test_a_reason_filed_without_partial_is_filed_again_with_it(self, source):
        draft = content_draft(config, "drafts/p.md")
        draft.write_text("Plain words only.\n", encoding="utf-8")
        path = review.report_path(draft, "verbatim", "json")
        path.parent.mkdir(parents=True, exist_ok=True)
        old = {"tier": "embedding", "reason": "none"}
        path.write_text(json.dumps({"tiers_not_run": [old], "findings": []}), encoding="utf-8")
        assert refile(draft)["tiers_not_run"] == [old | {"partial": False}]
        assert json.loads(path.read_text("utf-8"))["tiers_not_run"] == [old | {"partial": False}]

    def test_a_tier_that_never_ran_is_not_called_an_earlier_run(self, source, monkeypatch):
        draft = content_draft(config, "drafts/s.md")
        draft.write_text("Plain words only.\n", encoding="utf-8")
        never = {"tier": "embedding", "reason": "no dossier", "partial": False}
        embedding(monkeypatch, [], [{"reason": "no dossier", "partial": False}])
        vc.build_verbatim_scan(draft, write=True)

        assert refile(draft)["tiers_not_run"] == [never]

    def test_with_no_filed_report_refiling_twice_says_it_once(self, source):
        draft = content_draft(config, "drafts/t.md")
        draft.write_text("Plain words only.\n", encoding="utf-8")

        refile(draft)
        payload = refile(draft)

        [entry] = payload["tiers_not_run"]
        assert "did not run" in entry["reason"]

    def test_the_filed_floor_is_used_and_the_limit_is_dropped(self, source, monkeypatch):
        draft = content_draft(config, "drafts/f.md")
        draft.write_text(f"[@{OVERVIEW}] {SOURCE} end.\n", encoding="utf-8")
        embedding(monkeypatch, [])
        vc.build_verbatim_scan(draft, min_run=10, gap=0, limit=1, write=True)

        payload = refile(draft)

        assert (payload["min_run"], payload["gap"], payload["limit"]) == (10, 0, None)
        assert [f["tier"] for f in payload["findings"]] == ["exact"]

    def test_the_filed_formats_are_kept(self, written_draft, monkeypatch):
        asked = []
        monkeypatch.setattr(review, "filed_formats", lambda *_args: ["md", "tex"])
        monkeypatch.setattr(
            review, "write", lambda _d, _a, _b, formats: asked.append(formats) or {}
        )

        refile(written_draft)

        assert asked == [["md", "tex"]]

    def test_an_unreadable_filed_report_counts_as_none(self, source):
        draft = content_draft(config, "drafts/u.md")
        draft.write_text("Plain words only.\n", encoding="utf-8")
        review.write_json(draft, "verbatim", {})
        review.report_path(draft, "verbatim", "json").write_text("{", encoding="utf-8")

        [entry] = refile(draft)["tiers_not_run"]

        assert entry["partial"] is False

    def test_a_filed_report_without_a_floor_takes_the_defaults(self, source):
        draft = content_draft(config, "drafts/x.md")
        draft.write_text("Plain words only.\n", encoding="utf-8")
        review.write_json(draft, "verbatim", {"findings": []})

        payload = refile(draft)

        assert (payload["min_run"], payload["gap"]) == (overlap.DEFAULT_N, 1)

    @pytest.mark.parametrize(
        ("option", "flag"),
        [
            ({"min_run": 8}, "--min-run"),
            ({"gap": 1}, "--gap"),
            ({"limit": 5}, "--limit"),
            ({"formats": ["md"]}, "--formats"),
        ],
    )
    def test_an_option_the_refile_takes_from_the_report_is_refused(self, source, option, flag):
        draft = content_draft(config, "drafts/y.md")
        draft.write_text("Plain words only.\n", encoding="utf-8")

        with pytest.raises(UsageRefused, match=f"--lexical takes no {flag}:"):
            refile(draft, **option)

        assert not review.report_path(draft, "verbatim", "json").exists()

    def test_every_refused_option_is_named_and_line_is_not(self, source):
        draft = content_draft(config, "drafts/z.md")
        draft.write_text("Plain words only.\n", encoding="utf-8")

        with pytest.raises(UsageRefused, match="--lexical takes no --min-run, --gap:"):
            refile(draft, min_run=9, gap=2, line=1)
        assert refile(draft, line=1)["line"] == 1


class TestRunTime:
    def test_a_full_written_scan_records_its_time_and_a_lexical_one_does_not(
        self, written_draft, monkeypatch
    ):
        assert _verbatim_run.last(written_draft) == (None, None)
        embedding(monkeypatch, [])

        vc.build_verbatim_scan(written_draft, write=True)
        at, seconds = _verbatim_run.last(written_draft)
        assert isinstance(at, str) and seconds >= 0

        _run_record.run_path(written_draft, "verbatim").unlink()
        refile(written_draft)
        assert _verbatim_run.last(written_draft) == (None, None)

    def test_a_scan_that_was_not_written_records_nothing(self, written_draft, monkeypatch):
        embedding(monkeypatch, [])
        vc.build_verbatim_scan(written_draft)
        assert _verbatim_run.last(written_draft) == (None, None)

    def test_a_scan_whose_tier_did_not_run_records_nothing(self, written_draft, monkeypatch):
        embedding(monkeypatch, [], [{"reason": "no dossier", "partial": False}])
        vc.build_verbatim_scan(written_draft, write=True)
        assert _verbatim_run.last(written_draft) == (None, None)

    def test_a_scan_whose_tier_ran_in_part_records_its_time(self, written_draft, monkeypatch):
        embedding(monkeypatch, [], [{"reason": "renamed", "partial": True}])
        vc.build_verbatim_scan(written_draft, write=True)
        assert _verbatim_run.last(written_draft)[1] is not None

    @pytest.mark.parametrize(
        "body", ["{", "[]", '{"at": 3, "seconds": "x"}', '{"at": "t", "seconds": -1}']
    )
    def test_a_damaged_record_reads_as_nothing(self, written_draft, body):
        path = _run_record.run_path(written_draft, "verbatim")
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(body, encoding="utf-8")

        assert _verbatim_run.last(written_draft) == (None, None)


class TestPlainScanIsUnchanged:
    def test_every_finding_names_the_papers_aligned_there(self, source):
        text = f"[@{OVERVIEW}] {SOURCE} end.\n"
        draft = content_draft(config, "drafts/p.md")
        draft.write_text(text, encoding="utf-8")

        findings, _, _, _ = vc.scan_findings(draft, min_run=8)

        assert [f["aligned_citekeys"] for f in findings] == [[OVERVIEW]]
        assert vc._PAYLOAD_FIELDS[-1] == "aligned_citekeys"


class TestScanOfGivenText:
    def test_the_default_floor_and_the_text_given_are_used(self, source):
        draft = content_draft(config, "drafts/g.md")
        draft.write_text("Nothing here.\n", encoding="utf-8")

        now = lexical_scan.scan(draft, None, 1, text=f"[@{OVERVIEW}] {SOURCE} end.\n")

        assert [f["tier"] for f in now.findings] == ["exact"]
        assert now.context.text.startswith("[@")


class TestOlderReports:
    def test_a_report_without_the_newer_fields_is_refiled(self, source):
        text = f"Intro.\n\n{RESTATED} tail.\n"
        draft = content_draft(config, "drafts/o.md")
        draft.write_text("Inserted.\n" + text, encoding="utf-8")
        old = filed(text, RESTATED, line=3)
        for field in ("names", "source_text", "score", "aligned_citekeys", "severity"):
            del old[field]
        payload = {"aid": "verbatim", "min_run": 8, "gap": 1, "limit": None, "findings": [old]}
        review.write_json(draft, "verbatim", payload)

        [found] = refile(draft)["findings"]

        assert found["names"] is False
        assert found["source_text"] is None and found["score"] is None
        assert found["aligned_citekeys"] == []
        assert found["line"] == 4


class TestOneIdTwoPlaces:
    TEXT = f"{RESTATED} one.\n\nmiddle.\n\n{RESTATED} two.\n"

    def two(self):
        second = self.TEXT.rindex(RESTATED)
        return [
            filed(self.TEXT, RESTATED),
            filed(
                self.TEXT,
                RESTATED,
                char_start=second,
                char_end=second + len(RESTATED),
            ),
        ]

    def test_each_lands_on_its_own_occurrence_after_a_large_insertion(self, source):
        now = scanned("x" * 300 + "\n\n" + self.TEXT)

        kept, dropped = lexical_scan.kept_embedding(self.two(), now)

        assert dropped == 0
        assert [f["char_start"] for f in kept] == [302, 302 + self.TEXT.rindex(RESTATED)]

    def test_deleting_one_occurrence_drops_one_finding_not_duplicates_it(self, source):
        now = scanned(f"{RESTATED} one.\n")

        kept, dropped = lexical_scan.kept_embedding(self.two(), now)

        assert dropped == 1
        assert [f["char_start"] for f in kept] == [0]

    def test_two_findings_over_three_occurrences_take_the_nearest_pair(self, source):
        text = f"{RESTATED} a.\n\nmid.\n\n{RESTATED} b.\n\nmid.\n\n{RESTATED} c.\n"
        now = scanned(text)
        third = text.rindex(RESTATED)
        old = [
            filed(text, RESTATED),
            filed(text, RESTATED, char_start=third, char_end=third + len(RESTATED)),
        ]

        kept, dropped = lexical_scan.kept_embedding(old, now)

        assert dropped == 0
        assert [f["char_start"] for f in kept] == [0, third]

    def test_three_findings_over_two_occurrences_drop_the_farthest(self, source):
        now = scanned(self.TEXT)
        second = self.TEXT.rindex(RESTATED)
        old = [
            filed(self.TEXT, RESTATED),
            filed(self.TEXT, RESTATED, char_start=second - 2),
            filed(self.TEXT, RESTATED, char_start=second),
        ]

        kept, dropped = lexical_scan.kept_embedding(old, now)

        assert dropped == 1
        assert [f["char_start"] for f in kept] == [0, second]


class TestARefiledCappedReport:
    def _capped(self, written_draft, limit):
        vc.build_verbatim_scan(written_draft, limit=limit, write=True)
        return refile(written_draft)

    def test_it_says_the_run_was_capped_however_often_it_is_refiled(self, written_draft):
        self._capped(written_draft, 1)
        [entry] = refile(written_draft)["tiers_not_run"]

        assert entry["capped"] == 1
        assert "that run was capped at --limit 1" in _scan_notes._not_run_line(entry)

    def test_a_limit_that_cut_nothing_is_not_mentioned(self, written_draft):
        [entry] = self._capped(written_draft, 50)["tiers_not_run"]

        assert "capped" not in entry
        assert "capped" not in _scan_notes._not_run_line(entry)

    def test_it_is_refused_as_a_baseline_as_the_capped_scan_is(self, written_draft):
        self._capped(written_draft, 1)

        with pytest.raises(ValueError, match="written with --limit 1"):
            vc.load_baseline(review.report_path(written_draft, "verbatim", "json"))


class TestAnAllowlistThatGrewSinceTheFullScan:
    @pytest.fixture
    def allowed(self, written_draft, monkeypatch, tmp_path):
        vc.build_verbatim_scan(written_draft, write=True)
        path = tmp_path / "allow.toml"
        path.write_text(f'phrases = ["{RESTATED}"]\n', encoding="utf-8")
        monkeypatch.setattr(config, "VERBATIM_ALLOWLIST_PATH", path)
        return written_draft

    def test_a_refile_suppresses_the_kept_restatement_and_counts_it(self, allowed):
        payload = refile(allowed)

        assert payload["findings"] == []
        assert payload["suppressed"] == 1

    def test_the_cards_leave_it_out(self, allowed):
        assert build_verbatim_cards(allowed)["cards"] == []

    def test_a_restatement_under_the_floor_that_no_phrase_covers_is_kept(self, source):
        short = "quartz ember lantern"
        now = scanned(f"{short} done.\n")
        kept, _ = lexical_scan.kept_embedding([filed(now.context.text, short)], now)

        assert lexical_scan.not_allowlisted(kept, now) == (kept, 0)
        assert len(kept) == 1


SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
SAMPLE_IDS = {
    "dt-overview/survey.md": None,
    "dt-overview/staleness-chapter.md": None,
    "dt-overview/staleness-tutorial.md": None,
    "dt-overview/trust-chapter.tex": None,
    "twin-basics/ch-staleness.md": {"dcb1bf8621d0"},
}


def _filed_lexical_ids(name):
    path = SAMPLE / "content" / "review" / name.rsplit(".", 1)[0]
    filed = json.loads(path.with_name(f"{path.name}.verbatim.json").read_text(encoding="utf-8"))
    return {f["id"] for f in filed["findings"] if f["tier"] in lexical_scan.LEXICAL_TIERS}


@pytest.mark.skipif(not pdftotext_available, reason="needs pdftotext")
class TestTheSampleProjectsIds:
    def test_every_lexical_finding_keeps_its_id(self, ledger_con, tmp_path):
        for pdf in sorted((SAMPLE / "papers" / "files").glob("*.pdf")):
            out = tmp_path / f"{pdf.stem}.txt"
            _extract_pdftotext(str(pdf), out)
            add_parsed_item(ledger_con, tmp_path, pdf.stem, out.read_text(encoding="utf-8"))
        ledger_con.commit()
        found = {}
        for name, pinned in SAMPLE_IDS.items():
            draft = content_draft(config, f"drafts/{name}")
            draft.write_text((SAMPLE / "content" / "drafts" / name).read_text("utf-8"), "utf-8")
            expected = _filed_lexical_ids(name) if pinned is None else pinned
            found[name] = ({f["id"] for f in lexical_scan.scan(draft, None, 1).findings}, expected)
        assert {name: got for name, (got, _) in found.items()} == {
            name: expected for name, (_, expected) in found.items()
        }
        assert sum(len(got) for got, _ in found.values()) == 12
