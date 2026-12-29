import pytest

from chitragupta.core import config
from chitragupta.core.corpus.passages import Passage, distinctive
from chitragupta.core.review.verbatim_digest import _match as match
from chitragupta.core.review.verbatim_digest._runs import Run

KEY = "shao_analysis_2023"

SOURCE_P4 = (
    "Layered twins separate the physical entity from its models. "
    "Each layer exposes one interface to the next."
)
SOURCE_P7 = "Operators can start developing against the interface alone."


def passage(page: int, text: str) -> Passage:
    return Passage(page, distinctive(text), text)


def a_lookup(*passages: Passage, reason: str | None = None):
    calls = []

    def lookup(citekey: str):
        calls.append(citekey)
        return list(passages), reason

    lookup.calls = calls
    return lookup


def a_run(*sentences: str, citekeys=(KEY,), cited=None, line=3) -> Run:
    lines = tuple(range(line, line + len(sentences)))
    return Run(line, lines, tuple(sentences), tuple(citekeys), cited)


def test_a_run_found_whole_is_one_span_and_no_finding():
    checked = match.Checked()
    run = a_run(
        "Layered twins separate the physical entity from its models.",
        "Each layer exposes one interface to the next.",
        cited=(4, 4),
    )
    match.check_run(run, a_lookup(passage(4, SOURCE_P4)), checked)
    assert checked.findings == []
    assert len(checked.spans) == 1
    span = checked.spans[0]
    assert (span.tier, span.pages, span.note) == ("exact", (4,), None)
    assert checked.words_total == run.words
    assert checked.words_copied == run.words
    assert checked.words_flagged == 0
    assert (checked.unsupported_fraction, checked.copied_fraction) == (0.0, 1.0)


def test_a_page_hint_the_text_is_not_on_becomes_a_note():
    checked = match.Checked()
    run = a_run("Operators can start developing against the interface alone.", cited=(4, 5))
    match.check_run(run, a_lookup(passage(7, SOURCE_P7)), checked)
    assert checked.spans[0].note == "cited p. 4-5, found on p. 7"


def test_sentences_found_in_different_places_are_one_assembled_span():
    checked = match.Checked()
    run = a_run(
        "Each layer exposes one interface to the next.",
        "Operators can start developing against the interface alone.",
    )
    between = passage(5, "An unrelated paragraph about something else entirely.")
    match.check_run(run, a_lookup(passage(4, SOURCE_P4), between, passage(7, SOURCE_P7)), checked)
    assert checked.findings == []
    assert len(checked.spans) == 1
    assert checked.spans[0].pages == (4, 7)
    assert checked.spans[0].tier == "assembled"
    assert checked.spans[0].note == "assembled from 2 places"


def test_an_assembled_span_keeps_the_page_note_and_says_within_for_one_page():
    checked = match.Checked()
    run = a_run(
        "Each layer exposes one interface to the next.",
        "Layered twins separate the physical entity from its models.",
        cited=(9, 9),
    )
    match.check_run(run, a_lookup(passage(4, SOURCE_P4)), checked)
    (span,) = checked.spans
    assert span.note == "cited p. 9, found on p. 4; assembled within p. 4"


def test_findings_carry_each_sentences_own_line():
    checked = match.Checked()
    run = a_run(
        "Each layer exposes one interface to the next.",
        "Pelicans migrate in autumn along the coast.",
        line=10,
    )
    match.check_run(run, a_lookup(passage(4, SOURCE_P4)), checked)
    assert [s.line for s in checked.spans] == [10]
    assert {f.line for f in checked.findings} == {11}


def test_a_sentence_exactly_at_the_mismatch_share_is_a_copy_mismatch():
    words = "alpha bravo charlie delta echo foxtrot golf hotel india juliet"
    on_page = passage(2, words.replace("india juliet", "kilo lima"))
    checked = match.Checked()
    match.check_run(a_run(f"{words}."), a_lookup(on_page), checked)
    assert [f.cls for f in checked.findings] == ["copy-mismatch"]
    assert checked.findings[0].detail["share"] == match.MISMATCH_SHARE


def test_a_nearly_matching_sentence_is_a_copy_mismatch_naming_the_missing_words():
    checked = match.Checked()
    run = a_run("Layered twins separate the physical entity from its blueprints.")
    match.check_run(run, a_lookup(passage(4, SOURCE_P4)), checked)
    assert [f.cls for f in checked.findings] == ["copy-mismatch"]
    finding = checked.findings[0]
    assert finding.detail["page"] == 4
    assert finding.detail["missing"] == ["blueprints"]
    assert finding.detail["share"] >= match.MISMATCH_SHARE
    assert checked.spans == []
    assert checked.words_flagged == run.words
    assert checked.unsupported_fraction == 1.0


def test_the_drafters_own_supported_sentence_is_unquoted_only():
    checked = match.Checked()
    run = a_run("Twins that are layered keep the physical entity apart from models of it.")
    match.check_run(run, a_lookup(passage(4, SOURCE_P4)), checked)
    assert [f.cls for f in checked.findings] == ["unquoted-text"]


def test_an_unsupported_sentence_carries_both_classes_and_is_counted_once():
    checked = match.Checked()
    run = a_run("Pelicans migrate in autumn along the coast.")
    match.check_run(run, a_lookup(passage(4, SOURCE_P4)), checked)
    assert [f.cls for f in checked.findings] == ["unquoted-text", "unsupported-text"]
    assert checked.findings[1].detail["support_score"] < config.PROVENANCE_WEAK_SCORE
    assert checked.words_flagged == run.words


def test_an_uncited_tail_is_unquoted_and_unsupported_without_a_lookup():
    checked = match.Checked()
    lookup = a_lookup(passage(4, SOURCE_P4))
    match.check_run(a_run("My own closing thought.", citekeys=()), lookup, checked)
    assert [f.cls for f in checked.findings] == ["unquoted-text", "unsupported-text"]
    assert lookup.calls == []
    assert checked.findings[0].citekeys == ()


def test_a_mixed_run_keeps_the_found_sentences_as_spans():
    checked = match.Checked()
    run = a_run(
        "Each layer exposes one interface to the next.",
        "Pelicans migrate in autumn along the coast.",
    )
    match.check_run(run, a_lookup(passage(4, SOURCE_P4)), checked)
    assert [s.text for s in checked.spans] == ["Each layer exposes one interface to the next."]
    assert [f.cls for f in checked.findings] == ["unquoted-text", "unsupported-text"]
    assert checked.words_copied == 8
    assert checked.words_flagged == 7
    assert checked.words_total == 15
    assert checked.unsupported_fraction == round(7 / 15, 3)


def test_a_source_without_reading_order_is_unverifiable():
    checked = match.Checked()
    page_only = Passage(4, distinctive(SOURCE_P4), None)
    run = a_run("Layered twins separate the physical entity from its models.")
    match.check_run(run, a_lookup(page_only), checked)
    assert checked.spans == [] and checked.findings == []
    assert checked.unverifiable == [
        match.Unverifiable(3, (KEY,), run.words, f"{KEY}: {match._NO_READING_ORDER}")
    ]
    assert checked.words_total == run.words
    assert checked.words_unverifiable == run.words
    assert checked.unverifiable_fraction == 1.0
    assert checked.words_flagged == 0


def test_a_citekey_the_ledger_lacks_carries_the_lookups_reason():
    checked = match.Checked()
    lookup = a_lookup(reason="not found in the corpus")
    match.check_run(a_run("Anything."), lookup, checked)
    assert checked.unverifiable[0].reason == f"{KEY}: not found in the corpus"


def test_two_citekeys_pool_their_passages():
    checked = match.Checked()
    seen = {}

    def lookup(citekey):
        seen[citekey] = True
        return ([passage(4, SOURCE_P4)] if citekey == KEY else [passage(2, SOURCE_P7)]), None

    run = a_run(
        "Operators can start developing against the interface alone.",
        citekeys=(KEY, "smith_example_2024"),
    )
    match.check_run(run, lookup, checked)
    assert set(seen) == {KEY, "smith_example_2024"}
    assert checked.spans[0].pages == (2,)
    assert checked.spans[0].citekeys == (KEY, "smith_example_2024")


def test_a_run_with_one_unreadable_source_is_not_checkable_as_a_whole():
    checked = match.Checked()

    def lookup(citekey):
        if citekey == KEY:
            return [passage(4, SOURCE_P4)], None
        return [Passage(1, distinctive(SOURCE_P7), None)], None

    run = a_run(SOURCE_P7, citekeys=(KEY, "smith_example_2024"))
    match.check_run(run, lookup, checked)
    assert checked.spans == [] and checked.findings == []
    (entry,) = checked.unverifiable
    assert entry.citekeys == (KEY, "smith_example_2024")
    assert entry.reason.startswith("smith_example_2024: no reading-ordered passages")
    assert checked.words_unverifiable == run.words


def test_a_finding_outside_the_classes_is_refused_at_construction():
    with pytest.raises(ValueError, match="unknown digest class"):
        match.Finding("made-up", 1, "x", ())


def test_an_empty_digest_has_fractions_zero():
    checked = match.Checked()
    assert (
        checked.unsupported_fraction,
        checked.copied_fraction,
        checked.unverifiable_fraction,
    ) == (
        0.0,
        0.0,
        0.0,
    )


class TestPageNote:
    @pytest.mark.parametrize(
        ("cited", "pages", "expected"),
        [
            (None, [4], None),
            ((4, 5), [], None),
            ((4, 5), [5], None),
            ((4, 4), [7], "cited p. 4, found on p. 7"),
            ((4, 5), [7, 8], "cited p. 4-5, found on p. 7, 8"),
        ],
    )
    def test_notes_only_a_disagreement(self, cited, pages, expected):
        assert match.page_note(cited, pages) == expected


def an_own_run(*sentences: str, citekeys=(KEY,), line=3) -> Run:
    lines = tuple(range(line, line + len(sentences)))
    return Run(line, lines, tuple(sentences), tuple(citekeys), None, True)


class TestOwnRuns:
    def test_a_supported_own_sentence_raises_nothing_and_counts_as_own(self):
        checked = match.Checked()
        run = an_own_run(
            "Layered twins separate the physical entity from its models, one layer each."
        )
        match.check_run(run, a_lookup(passage(4, SOURCE_P4)), checked)
        assert checked.findings == [] and checked.spans == []
        assert checked.words_own == run.words and checked.own_fraction == 1.0
        assert checked.own[0].citekeys == (KEY,)

    def test_an_unsupported_own_sentence_is_unsupported_text_only(self):
        checked = match.Checked()
        run = an_own_run("Quantum annealers schedule bakery deliveries.")
        match.check_run(run, a_lookup(passage(4, SOURCE_P4)), checked)
        assert [f.cls for f in checked.findings] == ["unsupported-text"]
        assert checked.findings[0].detail == {"support_score": 0.0, "page": None}
        assert checked.words_flagged == run.words and checked.words_own == 0

    def test_an_uncited_own_run_is_declared_own(self):
        checked = match.Checked()
        lookup = a_lookup()
        match.check_run(
            an_own_run("The corpus says nothing on cost.", citekeys=()), lookup, checked
        )
        assert checked.findings == [] and checked.words_own == 6
        assert lookup.calls == []

    def test_page_level_passages_are_enough_for_support(self):
        checked = match.Checked()
        page_only = Passage(4, distinctive(SOURCE_P4))
        run = an_own_run("Layered twins separate the physical entity from its models.")
        match.check_run(run, a_lookup(page_only), checked)
        assert checked.findings == [] and checked.words_own == run.words

    def test_a_source_with_no_passages_at_all_is_not_checkable(self):
        checked = match.Checked()
        run = an_own_run("Layered twins separate things.")
        match.check_run(run, a_lookup(reason="not parsed"), checked)
        assert checked.unverifiable[0].reason == f"{KEY}: not parsed"
        assert checked.words_unverifiable == run.words

    def test_no_reason_still_says_why(self):
        checked = match.Checked()
        match.check_run(an_own_run("Layered twins."), a_lookup(), checked)
        assert checked.unverifiable[0].reason == f"{KEY}: no passages"


class TestDanglingInTheMatcher:
    def test_a_dangling_copied_run_stays_copied_and_counts_in_no_fraction(self):
        checked = match.Checked()
        source = "Each layer exposes one interface to the next [2]."
        match.check_run(
            a_run("Each layer exposes one interface to the next [2]."),
            a_lookup(passage(4, source)),
            checked,
        )
        assert [f.cls for f in checked.findings] == ["dangling-reference"]
        assert checked.words_flagged == 0
        assert checked.words_copied == checked.words_total
        assert checked.unsupported_fraction == 0.0

    def test_the_four_shares_partition_the_digest(self):
        checked = match.Checked()
        lookup = a_lookup(passage(4, SOURCE_P4), passage(7, SOURCE_P7))
        match.check_run(
            a_run("Operators can start developing against the interface alone."), lookup, checked
        )
        match.check_run(
            an_own_run("Quantum annealers schedule bakery deliveries."), lookup, checked
        )
        match.check_run(an_own_run("A gap nobody filled.", citekeys=()), lookup, checked)
        match.check_run(an_own_run("Hidden.", citekeys=("gone",)), a_lookup(), checked)
        total = (
            checked.words_copied
            + checked.words_own
            + checked.words_flagged
            + checked.words_unverifiable
        )
        assert total == checked.words_total


def test_a_weakly_supported_own_sentence_names_the_nearest_page():
    checked = match.Checked()
    run = an_own_run("Layered stacks of bakery ovens and quantum annealers deliver bread nightly.")
    match.check_run(run, a_lookup(passage(4, SOURCE_P4)), checked)
    assert [f.cls for f in checked.findings] == ["unsupported-text"]
    assert checked.findings[0].detail["page"] == 4


def test_the_same_sentence_twice_on_one_line_counts_twice():
    checked = match.Checked()
    run = Run(3, (3, 3), ("Yes it is.", "Yes it is."), (), None)
    match.check_run(run, a_lookup(), checked)
    assert checked.words_total == 6
    assert checked.words_flagged == 6


def test_a_mapped_symbol_in_a_copied_run_matches_the_math_italic_source():
    from chitragupta.core.review.verbatim_digest import _runs

    source = "The value 𝑇 ℎ is the temperature of the heater (measured in ◦ C )."
    (run,) = _runs.runs(
        f"The value `T_h` is the temperature of the heater (measured in °C). [@{KEY}]\n"
    )
    checked = match.Checked()
    match.check_run(run, a_lookup(passage(4, source)), checked)
    assert checked.findings == [] and checked.words_copied == checked.words_total


def test_a_copied_run_with_an_altered_decimal_is_not_an_exact_copy():
    source = "The filter attenuates the band by 1.5 dB when α ≥ 0.05 holds."
    run = a_run("The filter attenuates the band by 15 dB when β ≤ 0.05 holds.")
    checked = match.Checked()
    match.check_run(run, a_lookup(passage(4, source)), checked)
    assert checked.spans == []
    assert checked.words_copied == 0


def test_a_faithful_copied_run_with_numbers_and_a_minus_sign_is_an_exact_copy():
    source = "The gain falls to −3 dB when α ≥ 0.05 holds."
    run = a_run("The gain falls to −3 dB when α ≥ 0.05 holds.")
    checked = match.Checked()
    match.check_run(run, a_lookup(passage(4, source)), checked)
    assert [span.tier for span in checked.spans] == ["exact"]
