import pytest

from chitragupta.core.corpus import ledger
from chitragupta.core.review import _quotation_prose, _quotation_render, quotation
from chitragupta.core.review._quotation_match import Checked
from chitragupta.core.review import agenda
from chitragupta.core.review.agenda import _items_findings, _render, _sources
from tests.core.review.test_review_quotation import (
    KEY,
    SPAN,
    a_dossier,
    a_page_level_source,
    a_source,
    block,
    payload_of,
)
from tests.core.review.test_review_agenda import _sources_stub
from tests.core.review.test_review_units import draft_at, write_scope
from tests.kits.draft import drafted_as

OTHER = "other_paper_2020"


@pytest.fixture(autouse=True)
def _a_synced_ledger(isolated_config):
    ledger.connect().close()


def prose_checks(draft):
    return [c for c in quotation.build_report(draft).checked if c.origin == "prose"]


class TestProseQuotes:
    def test_a_prose_quotation_found_in_its_source(self, isolated_config):
        draft = drafted_as(f'The standard has "{SPAN}" [@{KEY}].\n')
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        [one] = prose_checks(draft)
        assert (one.citekey, one.verdict, one.pages, one.origin) == (KEY, "found", [7], "prose")

    def test_a_prose_quotation_that_drops_not_is_absent(self, isolated_config):
        draft = drafted_as(f'They say "the coupled model is stable under load" [@{KEY}].\n')
        a_source(KEY, (3, "We find the coupled model is not stable under load."))
        [one] = prose_checks(draft)
        assert one.verdict == "absent"
        [finding] = quotation.findings(quotation.build_report(draft))
        assert (finding["citekey"], finding["origin"]) == (KEY, "prose")

    def test_a_prose_quotation_that_drops_never_is_absent(self, isolated_config):
        draft = drafted_as(f'They say "the coupled model has converged under load" [@{KEY}].\n')
        a_source(KEY, (3, "We find the coupled model has never converged under load."))
        assert [c.verdict for c in prose_checks(draft)] == ["absent"]

    def test_one_quotation_cited_two_ways_is_one_finding(self, isolated_config):
        draft = drafted_as(
            f'First "the coupled model is stable under load" [@{KEY}]. '
            f'Again "the coupled model is stable under load" [@{KEY}; @{OTHER}].\n'
        )
        a_source(KEY, (3, "We find the coupled model is not stable under load."))
        a_source(OTHER, (1, "Something else entirely."))
        found = quotation.findings(quotation.build_report(draft))
        assert len(found) == 1
        assert len({f["id"] for f in found}) == 1

    def test_an_ellipsis_and_brackets_are_allowed(self, isolated_config):
        draft = drafted_as(
            f'They write that "the coupled model ... remains [fully] stable under load" [@{KEY}].\n'
        )
        a_source(KEY, (3, "We find the coupled model, once tuned, remains stable under load."))
        assert prose_checks(draft)[0].verdict == "found"

    def test_a_short_scare_quote_is_skipped(self, isolated_config):
        draft = drafted_as(f'The "digital shadow twin" is common [@{KEY}].\n')
        a_source(KEY, (3, "Nothing here."))
        assert prose_checks(draft) == []
        assert quotation.build_report(draft).prose_universe == "no-prose-quotes"

    def test_a_quote_in_a_sentence_without_a_citation_is_skipped(self, isolated_config):
        draft = drafted_as(
            f'Some say "the coupled model is stable under load". Others differ [@{KEY}].\n'
        )
        a_source(KEY, (3, "Nothing here."))
        assert prose_checks(draft) == []

    def test_a_latex_quotation_is_checked(self, isolated_config):
        draft = drafted_as(f"The standard has ``{SPAN}'' \\citep{{{KEY}}}.\n", name="survey.tex")
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        assert [c.verdict for c in prose_checks(draft)] == ["found"]

    def test_a_block_quotation_introduced_by_a_citing_sentence_is_checked(self, isolated_config):
        draft = drafted_as(f"As @{KEY} puts it:\n\n> ISO 23247 defines {SPAN}.\n\nAfter.\n")
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        assert [c.verdict for c in prose_checks(draft)] == ["found"]

    def test_a_latex_block_quotation_citing_in_its_paragraph_is_checked(self, isolated_config):
        draft = drafted_as(
            f"Before.\n\n\\begin{{quote}}\nISO 23247 defines \\emph{{{SPAN}}} \\citep{{{KEY}}}.\n"
            "\\end{quote}\n",
            name="survey.tex",
        )
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        assert [c.verdict for c in prose_checks(draft)] == ["found"]

    def test_a_block_quotation_with_no_citation_is_skipped(self, isolated_config):
        draft = drafted_as(f"Plain words.\n\n> ISO 23247 defines {SPAN}.\n\nAfter [@{KEY}].\n")
        assert prose_checks(draft) == []

    def test_two_keys_found_in_either_is_found(self, isolated_config):
        draft = drafted_as(f'The standard has "{SPAN}" [@{OTHER}; @{KEY}].\n')
        a_source(OTHER, (1, "Something else entirely."))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        [one] = prose_checks(draft)
        assert (one.verdict, one.citekey) == ("found", KEY)

    def test_unverifiable_and_absent_combine_to_absent(self, isolated_config):
        draft = drafted_as(f'The standard has "{SPAN}" [@{KEY}; @{OTHER}].\n')
        a_page_level_source(KEY, f"It has {SPAN} in it.")
        a_source(OTHER, (1, "Something else entirely."))
        [one] = prose_checks(draft)
        assert (one.verdict, one.citekey) == ("absent", OTHER)

    def test_a_prose_quote_equal_to_a_dossier_quote_is_checked_once(self, isolated_config):
        draft = drafted_as(f"The standard has \u201c{SPAN}\u201d [@{KEY}].\n")
        a_dossier(draft, block(KEY, f'"{SPAN}"'))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        report = quotation.build_report(draft)
        assert [c.origin for c in report.checked] == ["dossier"]
        assert report.prose_universe == "checked"
        prose = "\n".join(_quotation_render.body(payload_of(draft))).split("## Prose quotations")[1]
        assert "Every checked quote was found" not in prose
        assert "reported above under the dossier" in prose

    def test_a_digest_is_not_checked_for_prose_quotations(self, isolated_config):
        draft = drafted_as(f'The standard has "{SPAN}" [@{KEY}].\n')
        write_scope(draft, "digest")
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        report = quotation.build_report(draft)
        assert (report.checked, report.prose_universe) == ([], "digest")

    def test_a_draft_without_a_dossier_still_checks_prose(self, isolated_config):
        draft = drafted_as(f'They say "the coupled model is stable under load" [@{KEY}].\n')
        a_source(KEY, (3, "We find the coupled model is not stable under load."))
        payload = payload_of(draft)
        assert (payload["universe"], payload["prose_universe"]) == ("no-dossier", "checked")
        assert (payload["quotes_total"], payload["absent"]) == (1, 1)
        assert [q["origin"] for q in payload["quotes"]] == ["prose"]
        body = "\n".join(_quotation_render.body(payload))
        assert "## Prose quotations" in body
        assert "the coupled model is stable under load" in body

    def test_a_confirmed_prose_quotation_is_listed(self, isolated_config):
        draft = drafted_as(f'The standard has "{SPAN}" [@{KEY}].\n')
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        prose = "\n".join(_quotation_render.body(payload_of(draft))).split("## Prose quotations")[1]
        assert "Every checked quote was found in its cited source." in prose
        assert f"- `{KEY}` -- p.7 (exact)" in prose

    def test_a_quotation_inside_a_block_quotation_is_checked_once(self, isolated_config):
        draft = drafted_as(f'As @{KEY} puts it:\n\n> ISO 23247 defines "{SPAN}".\n')
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        assert [c.quote for c in prose_checks(draft)] == [f'ISO 23247 defines "{SPAN}".']

    def test_the_prose_universe_is_named_in_the_report(self, isolated_config):
        draft = drafted_as("No quotation here.\n")
        payload = payload_of(draft)
        assert payload["prose_universe"] == "no-prose-quotes"
        assert "- Prose universe: `no-prose-quotes`" in _quotation_render.body(payload)

    def test_prose_quotations_render_after_the_dossier_quotes(self, isolated_config):
        draft = drafted_as(
            f'The standard has "{SPAN}" [@{KEY}]. They add "the coupled model is stable '
            f'under load" [@{OTHER}].\n'
        )
        a_dossier(draft, block(KEY, SPAN))
        a_source(KEY, (7, f"ISO 23247 defines {SPAN}."))
        a_source(OTHER, (1, "Something else entirely."))
        body = "\n".join(_quotation_render.body(payload_of(draft)))
        assert body.index("## Confirmed") < body.index("## Prose quotations")
        assert "Not found verbatim" in body.split("## Prose quotations")[1]


class TestProseQuotesFunction:
    def test_it_returns_each_quotation_with_its_keys(self):
        text = f'One "{SPAN}" [@{KEY}; @{OTHER}]. Two "a b c" [@{KEY}].\n'
        assert _quotation_prose.prose_quotes(text, latex=False) == [(SPAN, (KEY, OTHER))]

    def test_a_quote_ending_a_sentence_takes_only_the_citation_after_it(self):
        text = f'One "the coupled model is stable." [@{KEY}] Next sentence [@{OTHER}].\n'
        assert _quotation_prose.prose_quotes(text, latex=False) == [
            ("the coupled model is stable.", (KEY,))
        ]

    def test_a_quote_with_no_sentence_end_reaches_the_end_of_the_text(self):
        text = f'One "{SPAN}" [@{KEY}]'
        assert _quotation_prose.prose_quotes(text, latex=False) == [(SPAN, (KEY,))]

    @pytest.mark.parametrize(
        "opening",
        ["- First item ends here.\n    ", "Text.[^1]\n\n[^1]: A note ends here.\n    "],
    )
    def test_a_sentence_opening_on_a_continuation_line_keeps_its_keys(self, opening):
        text = f'# T\n\n{opening}It says "{SPAN}" [@{KEY}].\n'
        assert _quotation_prose.prose_quotes(text, latex=False) == [(SPAN, (KEY,))]

    def test_a_block_takes_only_its_introducing_sentence(self):
        text = f"First [@{OTHER}]. Then [@{KEY}].\n\n> ISO 23247 defines {SPAN} (p. 7)\n"
        assert _quotation_prose.prose_quotes(text, latex=False) == [
            (f"ISO 23247 defines {SPAN}", (KEY,))
        ]

    def test_a_commented_out_latex_quotation_is_not_a_quotation(self):
        text = f"Kept. % ``{SPAN}'' \\citep{{{KEY}}}\n"
        assert _quotation_prose.prose_quotes(text, latex=True) == []

    def test_a_quoted_question_is_the_authors_own(self):
        text = f'They ask "what does the twin cost to run?" [@{KEY}].\n'
        assert _quotation_prose.prose_quotes(text, latex=False) == []

    def test_a_latex_quoted_question_is_the_authors_own(self):
        text = f"We ask ``what does the twin cost to run?'' \\citep{{{KEY}}}.\n"
        assert _quotation_prose.prose_quotes(text, latex=True) == []

    def test_a_latex_umlaut_does_not_open_a_quotation(self):
        text = f'M\\"uller runs the twin every day. He has "{SPAN}" \\citep{{{KEY}}}.\n'
        assert _quotation_prose.prose_quotes(text, latex=True) == [(SPAN, (KEY,))]

    def test_a_quote_in_a_code_span_is_not_a_quotation(self):
        text = f'Run `print("the coupled model is stable")` [@{KEY}].\n'
        assert _quotation_prose.prose_quotes(text, latex=False) == []


class TestVocabulary:
    def test_the_prose_universes_are_the_published_vocabulary(self):
        assert quotation.PROSE_UNIVERSES == ("no-prose-quotes", "checked", "digest")


class TestCombine:
    def test_found_wins(self):
        checks = [Checked(OTHER, "q", "absent"), Checked(KEY, "q", "found")]
        assert _quotation_prose.combine(checks).citekey == KEY

    def test_all_unverifiable_is_unverifiable(self):
        checks = [Checked(OTHER, "q", "unverifiable"), Checked(KEY, "q", "unverifiable")]
        assert _quotation_prose.combine(checks).verdict == "unverifiable"


class TestAgenda:
    def test_agenda_names_a_prose_misquote_as_prose(self):
        finding = {"id": "q1", "citekey": KEY, "quote": "a span", "origin": "prose"}
        source = _sources.AidSource(available=True, data={"findings": [finding]})
        [item] = _items_findings.misquoted_items(source)
        assert "in the draft's prose" in item.summary

    def test_a_dossier_misquote_reads_as_before(self):
        finding = {"id": "q1", "citekey": KEY, "quote": "a span", "origin": "dossier"}
        source = _sources.AidSource(available=True, data={"findings": [finding]})
        [item] = _items_findings.misquoted_items(source)
        assert item.summary == f"`[@{KEY}]`'s quoted span was not found in its source: `a span`"

    def test_a_run_with_no_dossier_but_checked_prose_says_so(self):
        data = {"universe": "no-dossier", "prose_universe": "checked", "findings": []}
        sources = _sources_stub(aids={"quotation": _sources.AidSource(available=True, data=data)})
        rendered = _render.render_markdown(
            agenda.Agenda(draft=draft_at(), sources=sources, items=[]), "cmd"
        )
        assert (
            "- Quotation integrity: read, only prose quotations checked -- no dossier" in rendered
        )
