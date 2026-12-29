import json
import shlex
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core import review
from chitragupta.core.refusals import UsageRefused
from chitragupta.core.review import _digest_match as match
from chitragupta.core.review import _digest_recheck as recheck
from chitragupta.core.review import _digest_render as render
from chitragupta.core.review import verbatim_digest
from chitragupta.core.review._digest_runs import Run
from tests.conftest import add_item
from tests.core.review.test_review_quotation import a_source
from tests.core.review.test_review_units import draft_at

KEY = "shao_analysis_2023"
AID_ENVELOPE = ["notice", "aid", "verb", "draft", "command", "version"]
SOURCE = (
    "Layered twins separate the physical entity from its models. "
    "Each layer exposes one interface to the next."
)


@pytest.fixture(autouse=True)
def _a_synced_ledger(isolated_config):
    ledger.connect().close()


def a_digest(body: str, name: str = "notes.md") -> Path:
    draft = draft_at(name)
    draft.write_text(body, encoding="utf-8")
    return draft


DIGEST = (
    "# Layered twins\n\n"
    "## Layers\n\n"
    f"Layered twins separate the physical entity from its models. [@{KEY}, p. 4]\n"
    "My own bridge sentence about pelicans.\n"
    f"Each layer exposes one interface to the next. [@{KEY}, p. 4]\n"
    "And a closing thought of mine.\n"
)


def a_checked() -> match.Checked:
    checked = match.Checked()
    run = Run(
        5, (5,), ("Layered twins separate the physical entity from its models.",), (KEY,), (4, 4)
    )
    checked.spans.append(match.Span(5, (KEY,), run.text, "exact", (4,), (4, 4), None))
    bridge = "My own bridge sentence about pelicans."
    closing = "And a closing thought of mine."
    unsupported = {"support_score": 0.0, "page": None}
    checked.findings.append(match.Finding("unquoted-text", 6, bridge, (KEY,)))
    checked.findings.append(match.Finding("unsupported-text", 6, bridge, (KEY,), unsupported))
    checked.findings.append(match.Finding("unquoted-text", 8, closing, ()))
    checked.findings.append(match.Finding("unsupported-text", 8, closing, (), unsupported))
    checked.words_total = 25
    return checked


class TestItems:
    def test_one_item_per_finding_worst_class_first_then_by_line(self):
        rows = render.items(a_checked(), DIGEST)
        assert [(r["class"], r["line"]) for r in rows] == [
            ("unsupported-text", 6),
            ("unsupported-text", 8),
            ("unquoted-text", 6),
            ("unquoted-text", 8),
        ]
        assert all(r["disposition"] == "surfaced" for r in rows)
        assert rows[0]["section"] == "Layers"
        assert rows[0]["citekeys"] == [KEY]
        assert rows[1]["citekeys"] == []

    def test_ids_are_twelve_hex_characters_and_stable_across_runs(self):
        first = [r["id"] for r in render.items(a_checked(), DIGEST)]
        second = [r["id"] for r in render.items(a_checked(), DIGEST)]
        assert first == second
        assert all(len(i) == 12 and int(i, 16) >= 0 for i in first)
        assert len(set(first)) == 4

    def test_a_copy_mismatch_summary_names_the_missing_words(self):
        checked = match.Checked()
        sentence = "Layered twins separate the physical entity from its blueprints."
        detail = {"page": 4, "share": 0.9, "missing": ["blueprints"]}
        checked.findings.append(match.Finding("copy-mismatch", 5, sentence, (KEY,), detail))
        (row,) = render.items(checked, DIGEST)
        assert "missing: blueprints" in row["summary"]
        assert "p. 4" in row["summary"]

    @pytest.mark.parametrize(
        ("finding", "suffix"),
        [
            (
                match.Finding(
                    "unsupported-text", 5, "Own words.", (), {"support_score": 0.0, "page": None}
                ),
                "no citation covers it",
            ),
            (
                match.Finding(
                    "unsupported-text", 5, "Own words.", (KEY,), {"support_score": 0.1, "page": 4}
                ),
                "lexical support 0.1 in the cited source",
            ),
            (match.Finding("unquoted-text", 5, "Own words.", (KEY,)), "not verified as copied"),
            (
                match.Finding(
                    "dangling-reference",
                    5,
                    "See Fig. 2.",
                    (KEY,),
                    {"kind": "cross-reference", "match": "Fig. 2"},
                ),
                "names Fig. 2, which the digest does not contain",
            ),
            (
                match.Finding(
                    "dangling-reference",
                    5,
                    "Boxes [2].",
                    (KEY,),
                    {"kind": "reference-marker", "match": "[2]"},
                ),
                "keeps the source's reference marker [2]",
            ),
            (
                match.Finding(
                    "dangling-reference",
                    5,
                    "Thus it holds.",
                    (KEY,),
                    {"kind": "opener", "match": "Thus"},
                ),
                'opens on "Thus" with nothing before it from the same source',
            ),
            (
                match.Finding("repeated-text", 9, "Copied again.", (KEY,), {"first_line": 5}),
                "already copied at line 5",
            ),
        ],
    )
    def test_each_class_has_its_own_summary_suffix(self, finding, suffix):
        (row,) = render.items(a_payload_checked(finding), DIGEST)
        assert row["summary"].endswith(suffix)

    def test_a_long_sentence_is_excerpted_on_the_line_and_whole_in_detail(self):
        checked = match.Checked()
        long = "Word " * 40
        checked.findings.append(match.Finding("unquoted-text", 5, long.strip(), ()))
        (row,) = render.items(checked, DIGEST)
        assert row["summary"].count("Word") < 40 and row["summary"].count("...") == 1
        assert row["detail"]["text"] == long.strip()


class TestPayload:
    def test_carries_the_envelope_the_fractions_and_the_counts(self):
        draft = a_digest(DIGEST)
        data = render.payload(draft, "cmd", a_checked(), render.items(a_checked(), DIGEST))
        assert data["aid"] == "digest" and data["draft"] == str(draft) and data["command"] == "cmd"
        assert data["notice"] == review.notice()
        assert list(data)[4:7] == ["version", "view", "unsupported_fraction"]
        assert data["view"] == "report"
        assert (
            data["words_total"] == 25 and data["words_copied"] == 9 and data["words_flagged"] == 12
        )
        assert data["unsupported_fraction"] == 0.48
        assert data["copied_fraction"] == 0.36
        assert data["unverifiable_fraction"] == 0.0 and data["words_unverifiable"] == 0
        assert data["counts"] == {
            "unsupported-text": 2,
            "copy-mismatch": 0,
            "dangling-reference": 0,
            "repeated-text": 0,
            "unquoted-text": 2,
        }
        assert data["own_fraction"] == 0.0 and data["words_own"] == 0
        assert data["spans"] == [
            {
                "line": 5,
                "citekeys": [KEY],
                "text": "Layered twins separate the physical entity from its models.",
                "tier": "exact",
                "pages": [4],
                "cited": [4, 4],
                "note": None,
            }
        ]
        assert data["unverifiable"] == []
        assert len(data["items"]) == 4

    def test_an_unverifiable_runs_citekeys_are_a_list_as_its_schema_says(self):
        checked = a_checked()
        checked.unverifiable.append(match.Unverifiable(9, (KEY,), 4, "no passages"))
        data = render.payload(a_digest(DIGEST), "cmd", checked, render.items(checked, DIGEST))
        assert data["unverifiable"] == [
            {"line": 9, "citekeys": [KEY], "words": 4, "reason": "no passages"}
        ]

    def test_is_json_serialisable(self):
        draft = a_digest(DIGEST)
        json.dumps(render.payload(draft, "cmd", a_checked(), render.items(a_checked(), DIGEST)))


class TestMarkdown:
    def test_opens_with_the_header_and_leads_with_the_unsupported_fraction(self):
        draft = a_digest(DIGEST)
        checked = a_checked()
        text = render.render_markdown(draft, "cmd", checked, render.items(checked, DIGEST))
        assert text.startswith(f"# Verbatim digest: {draft}\n")
        assert review.BANNER in text
        summary = text.index("## Summary")
        unsupported = text.index("- Unsupported fraction: 0.48 (12 of 25 words)")
        assert unsupported < text.index("- Copied fraction: 0.36 (9 of 25 words)")
        assert text.index("- Not checkable: 0.0 (0 of 25 words, 0 runs)") > summary
        assert "- Own words, supported or declared: 0.0 (0 of 25 words)" in text
        assert "`dangling-reference` and `repeated-text` count in no fraction" in text
        assert "- unsupported-text: 2" in text

    def test_item_lines_use_the_agendas_format(self):
        checked = a_checked()
        rows = render.items(checked, DIGEST)
        text = render.render_markdown(a_digest(DIGEST), "cmd", checked, rows)
        assert f"- `{rows[0]['id']}` [surfaced] (Layers): {rows[0]['summary']}" in text

    def test_lists_copied_spans_and_unverifiable_runs(self):
        checked = a_checked()
        reason = f"{KEY}: no reading-ordered passages -- run the Docling stage"
        checked.unverifiable.append(match.Unverifiable(9, (KEY,), 4, reason))
        text = render.render_markdown(
            a_digest(DIGEST), "cmd", checked, render.items(checked, DIGEST)
        )
        assert "## Copied spans" in text and f"line 5, `{KEY}`, p. 4, exact" in text
        assert "## Not checkable" in text and "line 9" in text

    def test_a_clean_digest_says_so(self):
        checked = match.Checked()
        checked.words_total = 12
        text = render.render_markdown(a_digest(DIGEST), "cmd", checked, [])
        assert "No findings." in text
        assert "- Unsupported fraction: 0.0 (0 of 12 words)" in text
        assert "None." in text
        assert "No prose found" not in text

    def test_an_empty_digest_says_there_was_nothing_to_check(self):
        text = render.render_markdown(a_digest(DIGEST), "cmd", match.Checked(), [])
        assert "- Unsupported fraction: 0.0 (0 of 0 words)" in text
        assert "- No prose found: nothing to check" in text

    def test_carries_no_date(self):
        import datetime

        text = render.render_markdown(a_digest(DIGEST), "cmd", match.Checked(), [])
        assert str(datetime.date.today().year) not in text.replace(review.version(), "")


def a_payload(draft: Path, *findings: match.Finding, total: int = 20) -> dict:
    checked = match.Checked()
    checked.findings.extend(findings)
    checked.words_total = total
    return render.payload(draft, "cmd", checked, render.items(checked, DIGEST))


def a_payload_checked(*findings: match.Finding) -> match.Checked:
    checked = match.Checked()
    checked.findings.extend(findings)
    return checked


class TestLoadBaseline:
    def test_a_payload_missing_a_metric_is_refused(self, tmp_path):
        data = a_payload(a_digest(DIGEST))
        for key in ("counts", "unsupported_fraction", "copied_fraction"):
            path = tmp_path / f"no-{key}.json"
            path.write_text(
                json.dumps({k: v for k, v in data.items() if k != key}), encoding="utf-8"
            )
            with pytest.raises(ValueError, match=f"lacks '{key}'"):
                recheck.load_baseline(path)

    def test_reads_a_digest_payload_back(self, tmp_path):
        data = a_payload(a_digest(DIGEST))
        path = tmp_path / "notes.digest.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        assert recheck.load_baseline(path)["aid"] == "digest"

    def test_reads_a_payload_filed_without_view(self, tmp_path):
        data = a_payload(a_digest(DIGEST))
        path = tmp_path / "notes.digest.json"
        path.write_text(
            json.dumps({k: v for k, v in data.items() if k != "view"}), encoding="utf-8"
        )
        assert "view" not in recheck.load_baseline(path)

    def test_an_unreadable_path_is_refused(self, tmp_path):
        with pytest.raises(ValueError, match="Cannot read the baseline"):
            recheck.load_baseline(tmp_path / "missing.json")

    def test_non_json_is_refused(self, tmp_path):
        path = tmp_path / "x.json"
        path.write_text("not json", encoding="utf-8")
        with pytest.raises(ValueError, match="not valid JSON"):
            recheck.load_baseline(path)

    def test_another_aids_payload_is_refused(self, tmp_path):
        path = tmp_path / "notes.agenda.json"
        path.write_text(
            json.dumps({"aid": "agenda", "items": [], "command": "x"}), encoding="utf-8"
        )
        with pytest.raises(ValueError, match="not a digest payload"):
            recheck.load_baseline(path)


class TestCompare:
    def test_resolved_persisting_new_by_id_and_the_counts(self):
        draft = a_digest(DIGEST)
        gone = match.Finding("unquoted-text", 6, "Gone sentence.", (KEY,))
        stays = match.Finding("unquoted-text", 8, "Stays sentence.", (KEY,))
        detail = {"page": 4, "share": 0.9, "missing": []}
        fresh = match.Finding("copy-mismatch", 9, "Fresh sentence.", (KEY,), detail)
        before = a_payload(draft, gone, stays)
        after = a_payload(draft, stays, fresh)
        result = recheck.compare(after, before)
        assert [i["detail"]["text"] for i in result["resolved"]] == ["Gone sentence."]
        assert [i["detail"]["text"] for i in result["persisting"]] == ["Stays sentence."]
        assert [i["detail"]["text"] for i in result["new"]] == ["Fresh sentence."]
        assert result["counts_before"]["unquoted-text"] == 2
        assert result["counts_after"] == {
            "unsupported-text": 0,
            "copy-mismatch": 1,
            "dangling-reference": 0,
            "repeated-text": 0,
            "unquoted-text": 1,
        }
        assert result["fell"] is False

    def test_fell_means_no_class_rose_one_fell_nothing_new_and_the_fraction_did_not_rise(self):
        draft = a_digest(DIGEST)
        gone = match.Finding("unquoted-text", 6, "Gone sentence.", (KEY,))
        stays = match.Finding("unquoted-text", 8, "Stays sentence.", (KEY,))
        assert (
            recheck.compare(a_payload(draft, stays), a_payload(draft, gone, stays))["fell"] is True
        )
        assert recheck.compare(a_payload(draft, stays), a_payload(draft, stays))["fell"] is False
        shrunk = a_payload(draft, stays, total=2)
        assert recheck.compare(shrunk, a_payload(draft, gone, stays))["fell"] is False

    def test_fell_is_false_when_a_new_item_appeared_even_if_counts_fell(self):
        draft = a_digest(DIGEST)
        gone = match.Finding("unquoted-text", 6, "Gone sentence.", (KEY,))
        gone_too = match.Finding("unquoted-text", 7, "Gone as well.", (KEY,))
        stays = match.Finding("unquoted-text", 8, "Stays sentence.", (KEY,))
        fresh = match.Finding("unquoted-text", 9, "Fresh sentence.", (KEY,))
        after, before = a_payload(draft, stays, fresh), a_payload(draft, gone, gone_too, stays)
        result = recheck.compare(after, before)
        assert result["counts_after"]["unquoted-text"] < result["counts_before"]["unquoted-text"]
        assert len(result["new"]) == 1
        assert result["fell"] is False

    def test_two_identical_sentences_in_one_section_share_an_id(self):
        draft = a_digest(DIGEST)
        twice = (
            match.Finding("unquoted-text", 6, "In summary.", (KEY,)),
            match.Finding("unquoted-text", 8, "In summary.", (KEY,)),
        )
        rows = render.items(a_payload_checked(*twice), DIGEST)
        assert rows[0]["id"] == rows[1]["id"]
        result = recheck.compare(a_payload(draft, twice[0]), a_payload(draft, *twice))
        assert (len(result["resolved"]), len(result["persisting"])) == (0, 1)

    def test_both_fractions_travel(self):
        draft = a_digest(DIGEST)
        stays = match.Finding("unquoted-text", 8, "Stays sentence.", (KEY,))
        result = recheck.compare(
            a_payload(draft, stays, total=10), a_payload(draft, stays, total=20)
        )
        assert (result["unsupported_before"], result["unsupported_after"]) == (0.1, 0.2)
        assert (result["copied_before"], result["copied_after"]) == (0.0, 0.0)


class TestRecheckOutput:
    def test_command_names_the_baseline_and_json(self):
        draft = Path("content/drafts/t/notes.md")
        arguments = {"draft": draft, "formats": ["md", "tex", "pdf"], "baseline": "b.json"}
        assert verbatim_digest.INVOCATION.command(arguments) == shlex.join(
            ["python", "-m", "chitragupta.review", "digest", str(draft)]
            + ["--baseline", "b.json", "--json"]
        )


class TestRegistration:
    def test_the_report_lands_under_the_ordinary_rule(self, isolated_config):
        draft = config.DRAFTS_DIR / "t" / "notes.md"
        assert review.report_path(draft, "digest") == config.REVIEW_DIR / "t" / "notes.digest.md"

    def test_agenda_does_not_read_it(self):
        from chitragupta.core.review.agenda import _sources

        assert "digest" not in _sources.AID_NAMES

    def test_the_moved_path_helpers_keep_their_names(self):
        from chitragupta.core.review import _paths

        assert review.require_reviewable is _paths.require_reviewable
        assert review.report_dir is _paths.report_dir


class TestRun:
    def test_passages_are_looked_up_once_per_citekey(self, monkeypatch):
        from chitragupta.core.corpus import passages as passages_mod

        calls = []
        real = passages_mod.source_passages

        def counting(con, citekey):
            calls.append(citekey)
            return real(con, citekey)

        monkeypatch.setattr(verbatim_digest.passages, "source_passages", counting)
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        verbatim_digest.build_report(draft)
        assert calls == [KEY]

    def test_a_page_level_parse_is_not_checkable_and_names_the_stage(self):
        add_item(KEY, parsed_text=f"Front matter only.\f{SOURCE}")
        checked, _ = verbatim_digest.build_report(a_digest(DIGEST))
        assert checked.spans == [] and len(checked.unverifiable) == 2
        assert "enrich --stages docling" in checked.unverifiable[0].reason
        assert checked.words_unverifiable == 23 and checked.words_copied == 0


class TestBuildDigest:
    def test_it_files_and_returns_the_document_with_what_it_wrote(self, emitted):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        payload = verbatim_digest.build_digest(draft, formats=["md"])
        js = config.REVIEW_DIR / "dt" / "notes.digest.json"
        [event] = emitted
        filed = json.loads(js.read_text(encoding="utf-8"))
        assert event["report"] == {k: v for k, v in filed.items() if k != "notes"}
        assert {k: v for k, v in payload.items() if k != "written"} == filed
        assert list(payload)[:8] == [*AID_ENVELOPE, "view", "unsupported_fraction"]
        assert payload["view"] == "report"
        assert payload["written"] == {
            "md": str(config.REVIEW_DIR / "dt" / "notes.digest.md"),
            "json": str(js),
        }
        assert payload["command"].endswith("--formats md --json")

    def test_a_bad_baseline_is_a_usage_refusal(self, tmp_path):
        bad = tmp_path / "notes.agenda.json"
        bad.write_text(json.dumps({"aid": "agenda", "items": []}), encoding="utf-8")
        with pytest.raises(UsageRefused, match="not a digest payload") as raised:
            verbatim_digest.build_digest_recheck(a_digest(DIGEST), bad)
        assert raised.value.exit_code == 2

    def test_the_recheck_shows_the_comparison_and_files_the_report(self, emitted):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        baseline = verbatim_digest.build_digest(draft, formats=["md"])["written"]["json"]
        emitted.clear()
        payload = verbatim_digest.build_digest_recheck(draft, baseline, formats=["md"])
        [event] = emitted
        assert event["report"]["baseline"] == baseline
        assert {k: v for k, v in payload.items() if k not in ("written", "notes")} == event[
            "report"
        ]
        assert set(payload["written"]) == {"md", "json"}
        assert list(payload)[:8] == [*AID_ENVELOPE, "view", "baseline"]
        assert payload["view"] == "recheck"
        filed = json.loads(Path(payload["written"]["json"]).read_text(encoding="utf-8"))
        assert filed["view"] == "report"

    def test_a_report_filed_without_view_still_rechecks(self, tmp_path):
        a_source(KEY, (4, SOURCE))
        draft = a_digest(DIGEST)
        filed = verbatim_digest.build_digest(draft, formats=["md"])
        older = tmp_path / "older.digest.json"
        kept = {k: v for k, v in filed.items() if k not in ("view", "written")}
        older.write_text(json.dumps(kept), encoding="utf-8")
        payload = verbatim_digest.build_digest_recheck(draft, older, formats=["md"])
        assert payload["view"] == "recheck"
        assert payload["counts_before"] == payload["counts_after"] == filed["counts"]
        assert len(payload["persisting"]) == len(filed["items"]) > 0
        assert payload["resolved"] == [] and payload["new"] == []
