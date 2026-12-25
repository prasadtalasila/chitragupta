import json
import shlex
from pathlib import Path

import pytest

from chitragupta.core import config
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import dossier
from chitragupta.core import review
from chitragupta.core.refusals import NotFound
from chitragupta.core.review import _quotation_match as match
from chitragupta.core.review import _quotation_render, quotation
from tests.conftest import add_item
from tests.core.review.test_review_units import draft_at

KEY = "shao_analysis_2023"
SPAN = "four interconnected layers of domains"


@pytest.fixture(autouse=True)
def _a_synced_ledger(isolated_config):
    ledger.connect().close()


def a_dossier(draft: Path, blocks: str) -> Path:
    where = dossier.dossier_dir(draft)
    where.mkdir(parents=True, exist_ok=True)
    (where / dossier.EVIDENCE_MD).write_text(blocks, encoding="utf-8")
    return where


def a_source(citekey: str, *records: tuple[int, str]) -> Path:
    add_item(citekey)
    path = config.PARSED_DIR / f"{citekey}.passages.json"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(
        json.dumps([{"text": t, "page": p, "label": "text"} for p, t in records]),
        encoding="utf-8",
    )
    return path


def a_page_level_source(citekey: str, *pages: str) -> Path:
    path = config.PARSED_DIR / f"{citekey}.txt"
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text("\f".join(pages), encoding="utf-8")
    return path


def a_draft(citekeys: str = f"[@{KEY}]", name: str = "survey.md") -> Path:
    draft = draft_at(name)
    draft.write_text(f"Layered twins are the norm {citekeys}.\n", encoding="utf-8")
    return draft


def block(citekey: str, quote: str, claim: str = "The standard has layers.") -> str:
    return f"## `{citekey}`\n\nrelevance: bears on layering\nclaim: {claim}\nquote: {quote}\n"


def checked(draft: Path) -> list[quotation.Checked]:
    return quotation.build_report(draft).checked


def universe_of(draft: Path) -> str:
    return quotation.build_report(draft).universe


def verdict_of(draft: Path) -> str:
    return checked(draft)[0].verdict


def payload_of(draft: Path) -> dict:
    report = quotation.build_report(draft)
    return _quotation_render.quotation_payload(report, "cmd", quotation.findings(report))


def body_of(draft: Path) -> str:
    return "\n".join(_quotation_render.body(payload_of(draft)))


class TestRegistration:
    def test_it_files_its_report_beside_the_others(self, isolated_config):
        draft = config.DRAFTS_DIR / "dt" / "survey.md"
        assert review.report_path(draft, "quotation") == (
            config.REVIEW_DIR / "dt" / "survey.quotation.md"
        )


class TestTheUniverse:
    def test_a_pre_a2_dossier_checks_nothing(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, "# Kept evidence\n\n## `%s`\n\nSome prose.\n" % KEY)
        assert checked(draft) == []
        assert universe_of(draft) == "no-quotes"
        assert quotation.build_quotation(draft)["written"] == {}

    def test_a_legacy_support_block_is_not_a_quote(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, f"## `{KEY}`\n\nrelevance: x\nsupport: {SPAN}\n")
        a_source(KEY, (4, f"It has {SPAN} in it."))
        assert checked(draft) == []

    def test_a_draft_outside_drafts_dir_checks_nothing(self, isolated_config):
        draft = config.CONTENT_DIR / "elsewhere.md"
        draft.parent.mkdir(parents=True, exist_ok=True)
        draft.write_text(f"Layered twins are the norm [@{KEY}].\n", encoding="utf-8")
        assert checked(draft) == []
        assert universe_of(draft) == "no-dossier"
        assert quotation.build_quotation(draft)["written"] == {}

    def test_a_quote_for_a_commented_out_tex_citation_is_not_checked(self, isolated_config):
        draft = draft_at("survey.tex")
        draft.write_text(f"Layered twins.\n% Dropped: \\citep{{{KEY}}}\n", encoding="utf-8")
        a_dossier(draft, block(KEY, SPAN))
        a_source(KEY, (4, f"It has {SPAN} in it."))
        assert checked(draft) == []

    def test_a_quote_the_draft_no_longer_cites_is_not_checked(self, isolated_config):
        draft = a_draft(citekeys="[@other_paper_2020]")
        a_dossier(draft, block(KEY, SPAN))
        a_source(KEY, (4, f"It has {SPAN} in it."))
        assert checked(draft) == []
        assert universe_of(draft) == "no-quotes"

    def test_the_three_universes_are_the_published_vocabulary(self):
        assert quotation.UNIVERSES == ("no-dossier", "no-quotes", "checked")

    def test_a_draft_with_no_dossier_directory_is_no_dossier(self, isolated_config):
        draft = a_draft()
        assert not dossier.dossier_dir(draft).exists()
        assert universe_of(draft) == "no-dossier"
        assert checked(draft) == []

    def test_a_dossier_without_evidence_md_is_no_quotes(self, isolated_config):
        draft = a_draft()
        dossier.dossier_dir(draft).mkdir(parents=True)
        assert universe_of(draft) == "no-quotes"

    def test_a_checked_run_is_checked(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, SPAN))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        assert universe_of(draft) == "checked"


class TestFoundAndAbsent:
    def test_an_exact_span_is_found_and_its_page_reported(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, SPAN))
        a_source(KEY, (2, "Unrelated opening."), (7, f"ISO 23247 defines {SPAN}."))
        one = checked(draft)[0]
        assert (one.verdict, one.pages, one.tier) == ("found", [7], "exact")

    def test_an_absent_span_is_a_finding(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "a claim this paper never makes anywhere"))
        a_source(KEY, (3, "Wholly different subject matter entirely."))
        report = quotation.build_report(draft)
        assert report.checked[0].verdict == "absent"
        assert [f["citekey"] for f in quotation.findings(report)] == [KEY]

    def test_only_absent_spans_are_findings(self, isolated_config):
        draft = a_draft(citekeys=f"[@{KEY}] [@other_paper_2020]")
        a_dossier(draft, block(KEY, SPAN) + "\n" + block("other_paper_2020", "never written"))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        a_source("other_paper_2020", (1, "Something else."))
        assert [f["citekey"] for f in quotation.findings(quotation.build_report(draft))] == [
            "other_paper_2020"
        ]

    def test_an_absent_finding_carries_a_near_miss_page(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "interconnected layers of governance domains here"))
        a_source(KEY, (2, "Nothing relevant."), (9, "The interconnected governance layers."))
        one = checked(draft)[0]
        assert one.verdict == "absent"
        assert one.near_miss_page == 9
        assert one.near_miss_score > 0
        assert "concentrate on p.9" in body_of(draft)


class TestNormalisation:
    def test_a_line_wrapped_and_hyphenated_span_is_still_found(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "the operating environment of the twin"))
        a_source(KEY, (5, "We model the operating environ-\nment of the twin closely."))
        assert checked(draft)[0].verdict == "found"

    def test_a_ligature_and_a_curly_quote_are_found(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, 'the "fidelity" of the field model'))
        a_source(KEY, (5, "We assess the “ﬁdelity” of the ﬁeld model."))
        assert checked(draft)[0].verdict == "found"

    def test_an_inline_reference_marker_does_not_break_a_span(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "in different circumstances and hypotheses."))
        a_source(KEY, (2, "Used in different circumstances and hypotheses [30]. Should it fail,"))
        assert checked(draft)[0].verdict == "found"

    def test_a_bare_bracketed_word_in_the_source_is_not_stripped(self, isolated_config):
        assert match.strip_markers("layers [30], [1, 2] and [1-3] here") == (
            "layers  ,   and   here"
        )
        assert match.strip_markers("layers [sic] here") == "layers [sic] here"


SENTENCE = "The filter attenuates the band by 1.5 dB when α ≥ 0.05 holds."
ELSEWHERE = "A second stage adds 15 dB when β ≤ 0.05 is met."


def passages(*texts: str, page: int = 4) -> list:
    return [match.Passage(page=page, words=set(), text=text) for text in texts]


class TestNumbersAndSymbols:
    @pytest.mark.parametrize(
        "quote",
        [
            "attenuates the band by 15 dB when α ≥ 0.05 holds",
            "attenuates the band by 1.5 dB when β ≥ 0.05 holds",
            "attenuates the band by 1.5 dB when α ≤ 0.05 holds",
            "attenuates the band by 1.5 dB when α ≥ 0.5 holds",
            "attenuates the band by 1.5 dB when α ≥ 00.5 holds",
        ],
    )
    def test_an_altered_number_letter_or_operator_is_not_found(self, quote):
        assert match.locate(quote, passages(SENTENCE)) is None

    @pytest.mark.parametrize(
        ("quote", "located"),
        [
            ("the gain falls to 3 dB at the edge", None),
            ("the gain falls to −3 dB at the edge", ("exact", [4])),
            ("the gain falls to -3 dB at the edge", ("exact", [4])),
        ],
    )
    def test_a_dropped_minus_sign_is_caught_and_a_hyphen_minus_is_one(self, quote, located):
        assert match.locate(quote, passages("So the gain falls to −3 dB at the edge.")) == located

    def test_the_right_numbers_elsewhere_on_the_page_do_not_rescue_it(self):
        quote = "attenuates the band by 15 dB when α ≥ 0.05 holds"
        assert match.locate(quote, passages(f"{SENTENCE} {ELSEWHERE}")) is None

    def test_the_right_numbers_in_another_passage_of_the_page_do_not_rescue_it(self):
        quote = "attenuates the band by 15 dB when α ≥ 0.05 holds"
        assert match.locate(quote, passages(SENTENCE, ELSEWHERE)) is None

    def test_a_faithful_quote_with_numbers_is_found(self):
        quote = "attenuates the band by 1.5 dB when α ≥ 0.05 holds"
        assert match.locate(quote, passages(f"{ELSEWHERE} {SENTENCE}")) == ("exact", [4])

    def test_a_faithful_quote_is_found_at_its_second_flattened_twin(self):
        twin = "The filter attenuates the band by 15 dB when α ≥ 0.05 holds."
        quote = "attenuates the band by 1.5 dB when α ≥ 0.05 holds"
        assert match.locate(quote, passages(twin, SENTENCE, page=6)) == ("exact", [6])

    def test_a_faithful_quote_across_two_passages_is_found(self):
        quote = "by 1.5 dB when α ≥ 0.05 holds. A second stage adds 15 dB"
        assert match.locate(quote, passages(SENTENCE, ELSEWHERE)) == ("exact-pair", [4])

    def test_a_quote_with_no_number_or_symbol_is_unchanged(self):
        assert match.locate("the band by", passages(SENTENCE)) == ("exact", [4])

    @pytest.mark.parametrize(
        ("source", "quote", "located"),
        [
            ("holds 1,200,000 papers on twins", "holds 1200000 papers on twins", ("exact", [4])),
            ("holds 1,200.5 papers on twins", "holds 1200.5 papers on twins", ("exact", [4])),
            ("holds 1,200 papers on twins", "holds 1,200 papers on twins", ("exact", [4])),
            ("holds 1,200 papers on twins", "holds 1200 papers on twins", None),
            ("holds 1200 papers on twins", "holds 1,200 papers on twins", None),
            ("an error rate of 1,5 percent here", "an error rate of 15 percent here", None),
            (
                "an error rate of 1,5 percent here",
                "an error rate of 1.5 percent here",
                ("exact", [4]),
            ),
            (
                "an error rate of 1.5 percent here",
                "an error rate of 1,5 percent here",
                ("exact", [4]),
            ),
            ("an error rate of 1,25 percent here", "an error rate of 125 percent here", None),
            (
                "an error rate of 1,5 percent here",
                "an error rate of 1,5 percent here",
                ("exact", [4]),
            ),
        ],
    )
    def test_a_comma_is_a_decimal_point_unless_it_is_surely_a_thousands_separator(
        self, source, quote, located
    ):
        assert match.locate(quote, passages(source)) == located

    @pytest.mark.parametrize(
        ("source", "quote"),
        [
            (
                "the bound holds when x ≥ 4 for every input",
                "the bound holds when x >= 4 for every input",
            ),
            (
                "the bound holds when x >= 4 for every input",
                "the bound holds when x ≥ 4 for every input",
            ),
            (
                "the bound holds when x ≤ 4 for every input",
                "the bound holds when x <= 4 for every input",
            ),
            (
                "the bound holds when x ≠ 4 for every input",
                "the bound holds when x != 4 for every input",
            ),
            (
                "the bound holds when x != 4 for every input",
                "the bound holds when x ≠ 4 for every input",
            ),
        ],
    )
    def test_a_two_character_comparison_is_its_one_character_sign(self, source, quote):
        assert match.locate(quote, passages(source)) == ("exact", [4])

    @pytest.mark.parametrize(
        ("source", "quote"),
        [
            (
                "the bound holds when x ≠ 4 for every input",
                "the bound holds when x = 4 for every input",
            ),
            (
                "the bound holds when x = 4 for every input",
                "the bound holds when x ≠ 4 for every input",
            ),
            (
                "the bound holds when x ≥ 4 for every input",
                "the bound holds when x > 4 for every input",
            ),
            (
                "the bound holds when x ≮ 4 for every input",
                "the bound holds when x < 4 for every input",
            ),
        ],
    )
    def test_a_dropped_negation_or_equality_is_not_found(self, source, quote):
        assert match.locate(quote, passages(source)) is None

    def test_an_elided_piece_with_an_altered_number_is_not_found(self):
        quote = "attenuates the band by 15 dB ... a second stage adds 15 dB"
        assert match.locate(quote, passages(f"{SENTENCE} {ELSEWHERE}")) is None

    def test_a_faithful_elided_quote_with_numbers_is_found(self):
        quote = "attenuates the band by 1.5 dB ... a second stage adds 15 dB"
        assert match.locate(quote, passages(f"{SENTENCE} {ELSEWHERE}")) == ("elided", [4])

    def test_the_report_says_absent_for_an_altered_number(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "attenuates the band by 15 dB when α ≥ 0.05 holds"))
        a_source(KEY, (4, f"{SENTENCE} {ELSEWHERE}"))
        assert verdict_of(draft) == "absent"


class TestElision:
    def test_an_elided_quote_whose_fragments_are_in_order_is_found(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "PE refers to the physical entity ... CN is the connection"))
        a_source(
            KEY,
            (
                3,
                "Here PE refers to the physical entity, VE the virtual one, "
                "and CN is the connection that ties them.",
            ),
        )
        one = checked(draft)[0]
        assert (one.verdict, one.tier) == ("found", "elided")

    def test_fragments_out_of_order_are_absent(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "CN is the connection ... PE refers to the physical entity"))
        a_source(
            KEY,
            (
                3,
                "Here PE refers to the physical entity, VE the virtual one, "
                "and CN is the connection that ties them.",
            ),
        )
        assert checked(draft)[0].verdict == "absent"

    def test_an_editorial_insertion_is_treated_as_an_elision(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "operators [who] can start developing twins in-house"))
        a_source(KEY, (8, "Small operators with low budget can start developing twins in-house."))
        assert checked(draft)[0].verdict == "found"


class TestElisionAtAnEnd:
    def test_a_trailing_editorial_substitution_is_found(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "For data-driven models the topic is [unresolved]."))
        a_source(KEY, (5, "For data-driven models the topic is still being debated today."))
        one = checked(draft)[0]
        assert (one.verdict, one.tier) == ("found", "elided")

    def test_a_leading_ellipsis_is_found(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "... CN is the connection that ties them"))
        a_source(
            KEY, (3, "Here PE is the physical entity and CN is the connection that ties them.")
        )
        assert checked(draft)[0].verdict == "found"

    def test_a_quote_with_no_elision_at_all_is_still_absent(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "the four interconnected layers of no such paper"))
        a_source(KEY, (2, "ISO 23247 defines four interconnected layers of domains."))
        assert checked(draft)[0].verdict == "absent"

    def test_the_surviving_fragment_must_still_appear_exactly(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "the twin predicted failure eight hours ahead [emphasis mine]"))
        a_source(KEY, (2, "ISO 23247 defines four interconnected layers of domains."))
        assert checked(draft)[0].verdict == "absent"

    @pytest.mark.parametrize(
        "quote",
        [
            "It is not ... shown that the method works",
            "do[es] not ... shown that the method works",
            "We have shown that the method ... fails",
            "a ... shown that the method works",
        ],
    )
    def test_a_short_piece_the_source_lacks_is_absent(self, quote):
        source = passages("We have shown that the method works in every case we tried.")
        assert match.check_one(KEY, quote, source, None).verdict == "absent"

    @pytest.mark.parametrize(
        ("quote", "source"),
        [
            (
                "do[es] not ... include an active connection",
                "They do not yet include an active connection.",
            ),
            (
                "discuss[es] using a system-of-systems twin",
                "Both discuss using a system-of-systems twin.",
            ),
            ("We have shown that the [algorithm] works", "We have shown that the method works."),
            (
                "lack ... ways to describe the deployment",
                "Platforms lack clear ways to describe the deployment.",
            ),
            ("used [the standard] to develop a twin", "They used ISO 23247 to develop a twin."),
        ],
    )
    def test_a_short_piece_the_source_has_as_whole_words_is_found(self, quote, source):
        assert match.locate(quote, passages(source))[0] == "elided"

    def test_a_short_piece_must_be_a_whole_word_not_part_of_one(self):
        assert (
            match.locate(
                "not ... shown that the method works",
                passages("Another result: we have shown that the method works."),
            )
            is None
        )

    def test_fragments_drops_slivers_but_keeps_a_lone_survivor(self, isolated_config):
        assert match.fragments("the topic is [unresolved]") == ["thetopicis"]
        assert match.fragments("no elision here at all") == ["noelisionhereatall"]


class TestPassageSeams:
    def test_a_span_straddling_a_seam_is_not_reported_found_on_one_page(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "the layers are fixedThe user domain sits above"))
        a_source(KEY, (4, "In ISO 23247 the layers are fixed"), (5, "The user domain sits above."))
        one = checked(draft)[0]
        assert one.tier != "exact"
        assert one.pages != [4]

    def test_a_genuine_span_across_adjacent_passages_is_found_with_both_pages(
        self, isolated_config
    ):
        draft = a_draft()
        a_dossier(draft, block(KEY, "the layers are fixed. The user domain sits above"))
        a_source(KEY, (4, "In ISO 23247 the layers are fixed."), (5, "The user domain sits above."))
        one = checked(draft)[0]
        assert (one.verdict, one.tier, one.pages) == ("found", "exact-pair", [4, 5])


class TestUnverifiable:
    def test_a_page_level_source_is_unverifiable_never_absent(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "a span this page-level text cannot confirm"))
        a_page_level_source(KEY, "column spliced text one", "column spliced text two")
        report = quotation.build_report(draft)
        assert report.checked[0].verdict == "unverifiable"
        assert quotation.findings(report) == []

    def test_a_source_with_no_text_at_all_is_unverifiable(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, SPAN))
        report = quotation.build_report(draft)
        assert report.checked[0].verdict == "unverifiable"
        assert report.checked[0].reason
        assert quotation.findings(report) == []


class TestIdentity:
    def test_a_finding_id_is_stable_across_runs(self, isolated_config):
        assert _quotation_render.finding_id(KEY, SPAN) == _quotation_render.finding_id(KEY, SPAN)

    def test_editing_the_quote_or_reattributing_it_renames_the_finding(self, isolated_config):
        assert _quotation_render.finding_id(KEY, SPAN) != _quotation_render.finding_id(
            KEY, SPAN + " here"
        )
        assert _quotation_render.finding_id(KEY, SPAN) != _quotation_render.finding_id(
            "other_2020", SPAN
        )


class TestOutput:
    def test_two_runs_over_an_unchanged_draft_are_byte_identical(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, SPAN))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        first = body_of(draft)
        assert first == body_of(draft)
        assert "202" not in first.split("chitragupta")[-1][:40]

    def test_json_carries_the_counts_the_tiers_and_no_timestamp(self, isolated_config):
        draft = a_draft(citekeys=f"[@{KEY}] [@other_paper_2020]")
        a_dossier(draft, block(KEY, SPAN) + "\n" + block("other_paper_2020", "never written"))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        a_source("other_paper_2020", (1, "Something else."))
        report = quotation.build_report(draft)
        payload = _quotation_render.quotation_payload(report, "cmd", quotation.findings(report))
        assert (payload["quotes_total"], payload["found"], payload["absent"]) == (2, 1, 1)
        assert payload["unverifiable"] == 0
        assert [c["tier"] for c in payload["quotes"] if c["verdict"] == "found"] == ["exact"]
        assert "timestamp" not in json.dumps(payload)

    @pytest.mark.parametrize(
        "setup, universe, says",
        [
            ("none", "no-dossier", "No dossier for this draft"),
            ("bare", "no-quotes", "No `quote:` in this draft's dossier"),
            ("quoted", "checked", "Quotes checked: 1"),
        ],
    )
    def test_each_universe_is_named_in_json_and_markdown(
        self, isolated_config, setup, universe, says
    ):
        draft = a_draft()
        if setup == "bare":
            a_dossier(draft, f"## `{KEY}`\n\nSome prose.\n")
        if setup == "quoted":
            a_dossier(draft, block(KEY, SPAN))
            a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        report = quotation.build_report(draft)
        found = quotation.findings(report)
        assert _quotation_render.quotation_payload(report, "cmd", found)["universe"] == universe
        markdown = _quotation_render.render_markdown(
            _quotation_render.quotation_payload(report, "cmd", found)
        )
        assert f"- Universe: `{universe}`" in markdown
        assert says in markdown
        assert f"- Universe: `{universe}`" in body_of(draft)

    def test_all_unverifiable_does_not_claim_every_quote_was_found(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, SPAN))
        a_page_level_source(KEY, f"It has {SPAN} in it.")
        text = body_of(draft)
        assert "Every checked quote was found" not in text
        assert "1 could not be checked from this parse" in text


class TestDegenerateInput:
    def test_a_quote_that_flattens_to_nothing_is_absent_not_a_crash(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "### ---"))
        a_source(KEY, (3, "Real prose about layered architectures."))
        one = checked(draft)[0]
        assert (one.verdict, one.near_miss_page) == ("absent", None)

    def test_a_quote_of_only_stopwords_reports_no_near_miss_page(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "of the and to be as by it"))
        a_source(KEY, (3, "Real prose about layered architectures."))
        one = checked(draft)[0]
        assert one.near_miss_page is None
        assert "appear on no page" in body_of(draft)

    def test_a_passage_with_no_page_number_still_matches(self, isolated_config):
        draft = a_draft()
        add_item(KEY)
        path = config.PARSED_DIR / f"{KEY}.passages.json"
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(
            json.dumps([{"text": f"ISO 23247 defines {SPAN}.", "page": None}]), encoding="utf-8"
        )
        a_dossier(draft, block(KEY, SPAN))
        one = checked(draft)[0]
        assert (one.verdict, one.pages) == ("found", [])
        assert "page unknown" in body_of(draft)

    def test_a_pair_on_one_page_reports_that_page_once(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "the layers are fixed. The user domain sits above"))
        a_source(KEY, (4, "In ISO 23247 the layers are fixed."), (4, "The user domain sits above."))
        one = checked(draft)[0]
        assert (one.tier, one.pages) == ("exact-pair", [4])


class TestCommandSurface:
    def test_the_recorded_command_carries_the_flags_it_was_given(self, isolated_config):
        draft = a_draft()
        assert quotation.INVOCATION.command({"draft": draft, "write": True}).endswith(
            " --write --json"
        )
        assert quotation.INVOCATION.command({"draft": draft}).endswith(
            f"{shlex.quote(str(draft))} --json"
        )


class TestTierPrecedence:
    def test_a_contiguous_pair_match_beats_an_elided_single_one(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, "alpha beta ... gamma delta"))
        a_source(KEY, (4, "alpha beta xx gamma delta yy alpha beta"), (5, "gamma delta zz"))
        one = checked(draft)[0]
        assert (one.verdict, one.tier, one.pages) == ("found", "exact-pair", [4, 5])


SECOND = "a digital twin framework for manufacturing"


def two_quotes(citekey: str, first: str, second: str) -> str:
    return block(citekey, first) + f"quote: {second}\n"


class TestSeveralQuotesPerBlock:
    def test_every_quote_in_a_block_is_checked_with_its_position(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, two_quotes(KEY, SPAN, SECOND))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."), (9, f"It is {SECOND}."))
        got = [(c.quote, c.verdict, c.pages, c.index, c.of) for c in checked(draft)]
        assert got == [(SPAN, "found", [7], 1, 2), (SECOND, "found", [9], 2, 2)]

    def test_a_second_absent_quote_is_its_own_finding(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, two_quotes(KEY, SPAN, "never written anywhere at all"))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        [finding] = quotation.findings(quotation.build_report(draft))
        assert (finding["index"], finding["of"]) == (2, 2)

    def test_the_first_quotes_id_is_what_it_was_with_one_quote(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, two_quotes(KEY, SPAN, SECOND))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        report = quotation.build_report(draft)
        payload = _quotation_render.quotation_payload(report, "cmd", quotation.findings(report))
        assert payload["quotes"][0]["id"] == _quotation_render.finding_id(KEY, SPAN)
        assert [(q["index"], q["of"]) for q in payload["quotes"]] == [(1, 2), (2, 2)]

    def test_each_printed_line_names_which_quote(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, two_quotes(KEY, SPAN, "never written anywhere at all"))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        text = body_of(draft)
        assert f"### `{KEY}` (quote 2 of 2)" in text
        assert f"- `{KEY}` (quote 1 of 2) -- p.7 (exact)" in text

    def test_a_lone_quote_prints_as_before(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, SPAN))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        assert f"- `{KEY}` -- p.7 (exact)" in body_of(draft)

    def test_unverifiable_lines_name_which_quote_too(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, two_quotes(KEY, SPAN, SECOND))
        a_page_level_source(KEY, f"ISO 23247 defines {SPAN}.")
        text = body_of(draft)
        assert f"- `{KEY}` (quote 1 of 2) -- " in text
        assert f"- `{KEY}` (quote 2 of 2) -- " in text

    def test_a_sources_passages_are_read_once_not_once_per_quote(
        self, isolated_config, monkeypatch
    ):
        calls = []
        real = quotation.passages.source_passages

        def counting(con, citekey):
            calls.append(citekey)
            return real(con, citekey)

        monkeypatch.setattr(quotation.passages, "source_passages", counting)
        draft = a_draft()
        a_dossier(draft, two_quotes(KEY, SPAN, SECOND))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        quotation.build_report(draft)
        assert calls == [KEY]


class TestAWrappedQuote:
    @pytest.mark.parametrize(
        "written",
        [
            f"{SPAN} (p. 7)",
            f"{SPAN} (p.7)",
            f'"{SPAN}" (p. 7)',
            f"“{SPAN}”",
            f"{SPAN}. (pp. 7-8).",
        ],
    )
    def test_it_is_found(self, isolated_config, written):
        draft = a_draft()
        a_dossier(draft, block(KEY, written))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        one = checked(draft)[0]
        assert (one.verdict, one.tier) == ("found", "exact")

    def test_a_trailing_bracketed_page_is_now_exact_not_elided(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, f"{SPAN} [p. 7]"))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        assert checked(draft)[0].tier == "exact"

    def test_it_is_re_keyed_once_under_its_normalised_text(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, f'"{SPAN}" (p. 7)'))
        a_source(KEY, (7, "Something else entirely."))
        [finding] = quotation.findings(quotation.build_report(draft))
        assert finding["id"] == _quotation_render.finding_id(KEY, SPAN)
        assert finding["id"] != _quotation_render.finding_id(KEY, f'"{SPAN}" (p. 7)')


class TestBuildQuotation:
    def test_it_returns_the_json_document_with_what_it_wrote(self, isolated_config):
        draft = a_draft()
        a_dossier(draft, block(KEY, SPAN))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        payload = quotation.build_quotation(draft, formats=["md"], write=True)
        filed = json.loads(review.report_path(draft, "quotation", "json").read_text("utf-8"))
        assert {k: v for k, v in payload.items() if k != "written"} == filed
        assert payload["written"] == {
            "md": str(review.report_path(draft, "quotation")),
            "json": str(review.report_path(draft, "quotation", "json")),
        }

    def test_it_shows_the_report_before_filing_it(self, isolated_config, emitted):
        draft = a_draft()
        payload = quotation.build_quotation(draft)
        [event] = emitted
        assert event["kind"] == review.REPORT_READY
        assert event["report"] == {
            k: v for k, v in payload.items() if k not in ("written", "notes")
        }

    def test_the_command_records_json_and_write(self, isolated_config):
        draft = a_draft()
        command = quotation.build_quotation(draft)["command"]
        assert command.endswith("--json")

    def test_a_missing_draft_is_not_found(self, isolated_config):
        with pytest.raises(NotFound):
            quotation.build_quotation(config.DRAFTS_DIR / "nope.md")
