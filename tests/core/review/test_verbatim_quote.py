import pytest

from chitragupta.core import config
from chitragupta.core.review import _verbatim_quote
from chitragupta.core.review.verbatim_check import lexical_scan, _scan
from tests.conftest import add_parsed_item, content_draft

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
HEAD = "alpha bexo gamov delka epsilo zenith"
TAIL = "etaro thelos iotara kappor lambdo muvex"
RUN = f"{HEAD} {TAIL}"
SAME = object()


@pytest.fixture
def papers(ledger_con, tmp_path):
    add_parsed_item(ledger_con, tmp_path, OVERVIEW, f"{RUN}\n")
    add_parsed_item(ledger_con, tmp_path, SYNC, "nothing here is shared with any draft at all\n")


def offered(text, latex=False, source=SAME, **over):
    draft = content_draft(config, f"drafts/d.{'tex' if latex else 'md'}")
    draft.write_text(text, encoding="utf-8")
    scanned = lexical_scan.scan(draft, 8, 1)
    [finding] = [f for f in scanned.findings if f["span_words"] >= 12]
    source = text if source is SAME else source
    found = _scan.published(finding) | over
    return _verbatim_quote.quote_edit(found, scanned, source, latex=latex)


def test_an_exact_cited_run_is_offered_in_quotation_marks(papers):
    text = f"Some say {RUN}. [@{OVERVIEW}]\n"
    assert offered(text) == {"match": RUN, "text": f'"{RUN}"'}


def test_latex_takes_its_own_quotation_marks(papers):
    text = f"Some say {RUN}. \\citep{{{OVERVIEW}}}\n"
    assert offered(text, latex=True) == {"match": RUN, "text": f"``{RUN}''"}


def test_a_wrapped_run_is_one_quotation(papers):
    edit = offered(f"Some say {HEAD}\n{TAIL}. [@{OVERVIEW}]\n")
    assert edit == {"match": f"{HEAD}\n{TAIL}", "text": f'"{HEAD}\n{TAIL}"'}


def test_balanced_brackets_inside_the_run_are_kept(papers):
    match = f"{HEAD} ({TAIL.replace(' iotara', ') [iotara]')}"
    assert offered(f"Some say {match}. [@{OVERVIEW}]\n")["match"] == match


@pytest.mark.parametrize("tier", ["skip-gram", "embedding"])
def test_only_an_exact_run_is_offered(papers, tier):
    assert offered(f"Some say {RUN}. [@{OVERVIEW}]\n", tier=tier) is None


def test_a_run_with_an_unmatched_word_is_not_offered(papers):
    assert offered(f"Some say {RUN}. [@{OVERVIEW}]\n", matched_words=11) is None


@pytest.mark.parametrize("cite", ["", f" [@{SYNC}]", f"\n\nLater [@{OVERVIEW}]"])
def test_the_paragraph_must_cite_the_shown_paper(papers, cite):
    assert offered(f"Some say {RUN}{cite}.\n") is None


@pytest.mark.parametrize(
    "passage",
    [
        f'"{RUN}"',
        f'{HEAD} "etaro thelos" iotara kappor lambdo muvex',
        f"> {RUN}",
        f'{HEAD} " {TAIL}',
        f"{HEAD} “ {TAIL}",
        f"{HEAD}\n\n{TAIL}",
        f"{HEAD} [@{OVERVIEW}] {TAIL}",
        f"{HEAD} * {TAIL}",
        f"{HEAD} \N{CJK UNIFIED IDEOGRAPH-4E2D}, {TAIL}",
        f"{HEAD} ** {TAIL}",
        f"{HEAD} _ {TAIL}",
        f"{HEAD} ` {TAIL}",
        f"{HEAD} {{ {TAIL}",
        f"{HEAD} }}{{ {TAIL}",
        f"{HEAD}] {TAIL}",
        f"{HEAD} ({TAIL}",
        f"{HEAD}\n- {TAIL}",
        f"{HEAD} | {TAIL}",
        f"{HEAD} `own code` {TAIL}",
        f"{HEAD} \N{CJK UNIFIED IDEOGRAPH-4E2D} {TAIL}",
        f"{HEAD} \N{NOT EQUAL TO} {TAIL}",
        f"over-{RUN}",
        f"the o'{RUN}",
        f"\N{CJK UNIFIED IDEOGRAPH-4E2D}{RUN}",
        f"{RUN}'s",
        f"{RUN}-like",
        f"1.{RUN}",
        f"{RUN}.5",
    ],
)
def test_a_doubtful_passage_is_not_offered(papers, passage):
    assert offered(f"{passage} end. [@{OVERVIEW}]\n") is None


@pytest.mark.parametrize(
    "passage",
    [
        f"``{RUN}''",
        f"{HEAD} \\cite{{{OVERVIEW}}} {TAIL}",
        f"{HEAD} `` {TAIL}",
        f"{HEAD} ``{TAIL.replace(' ', ' ``', 1)}",
        f"{HEAD} '' {TAIL}",
        f"\\{RUN}",
        f"{HEAD} \\{TAIL}",
        f"{HEAD} $ {TAIL}",
        f"{HEAD} & {TAIL}",
        f"{HEAD} % aside\n{TAIL}",
    ],
)
def test_a_doubtful_latex_passage_is_not_offered(papers, passage):
    assert offered(f"Some say {passage} end \\citep{{{OVERVIEW}}}.\n", latex=True) is None


@pytest.mark.parametrize(
    "source",
    [
        None,
        "",
        f"{HEAD} \N{GREEK SMALL LETTER DELTA} {TAIL}",
        f"{HEAD} \N{NOT EQUAL TO} {TAIL}",
        f"{HEAD} = {TAIL}",
        f"{HEAD} other {TAIL}",
        RUN.replace("delka", "del-\nka"),
        f"over{RUN}",
        f"{RUN}s",
    ],
)
def test_a_source_that_reads_otherwise_offers_nothing(papers, source):
    assert offered(f"Some say {RUN}. [@{OVERVIEW}]\n", source=source) is None


@pytest.mark.parametrize(
    "source",
    [
        RUN.upper(),
        f"So {HEAD}, {TAIL}.",
        f"{HEAD}\n{TAIL}",
        f"{HEAD} \N{EM DASH} ({TAIL})",
    ],
)
def test_case_punctuation_and_layout_in_the_source_do_not_matter(papers, source):
    assert offered(f"Some say {RUN}. [@{OVERVIEW}]\n", source=source)["match"] == RUN


def test_a_ligature_in_the_source_is_its_letters(ledger_con, tmp_path):
    run = RUN.replace("bexo", "fixed")
    add_parsed_item(ledger_con, tmp_path, OVERVIEW, run)
    source = run.replace("fixed", "\N{LATIN SMALL LIGATURE FI}xed")
    assert offered(f"Some say {run}. [@{OVERVIEW}]\n", source=source)["match"] == run


@pytest.mark.parametrize(
    "run",
    [
        RUN.replace("bexo", "café").replace("thelos", "naïve"),
        RUN.replace("bexo", "λόγος"),
        RUN.replace("gamov", "лиса"),
    ],
)
def test_a_run_with_letters_outside_a_z_is_offered(ledger_con, tmp_path, run):
    add_parsed_item(ledger_con, tmp_path, OVERVIEW, run)
    assert offered(f"Some say {run}. [@{OVERVIEW}]\n")["match"] == run


def test_a_latex_tie_is_a_space(papers):
    match = f"{HEAD}~{TAIL}"
    edit = offered(f"Some say {match}. \\citep{{{OVERVIEW}}}\n", latex=True, source=RUN)
    assert edit["match"] == match


EN, EM = "\N{EN DASH}", "\N{EM DASH}"
CURLY = "\N{RIGHT SINGLE QUOTATION MARK}"


def offered_between(ledger_con, tmp_path, draft, source, latex=False):
    run = f"{HEAD} {draft} {TAIL}"
    add_parsed_item(ledger_con, tmp_path, OVERVIEW, run.replace("\\", ""))
    cite = f"\\citep{{{OVERVIEW}}}" if latex else f"[@{OVERVIEW}]"
    return offered(f"Some say {run}. {cite}\n", latex=latex, source=f"{HEAD} {source} {TAIL}")


@pytest.mark.parametrize(
    ("draft", "source"),
    [
        ("grew by 5 and more", "grew by 5% and more"),
        ("a b", "a - b"),
        ("a b", "a & b"),
        ("a b", "a / b"),
        ("a b", "a # b"),
        ("a b", "a @ b"),
        ("a b", "a * b"),
        ("a b", "a \N{MINUS SIGN} b"),
        ("a - b", "a b"),
        ("3 14 value", "3.14 value"),
        ("3.14 value", "3 14 value"),
        ("1 000 parts", "1,000 parts"),
        ("2 4 parts", f"2{EN}4 parts"),
        ("2-4 parts", f"2{EN}4 parts"),
        ("5 6 parts", "5), (6 parts"),
        ("well known fact", "well-known fact"),
        ("don t say", "don't say"),
        ("about 5 .5 more", "about 5.5 more"),
        ("about 5. 5 more", "about 5.5 more"),
        ("about 5.5 more", "about 5 .5 more"),
        ("values 3, 4 more", "values 3,4 more"),
        ("range 5 - 3 more", "range 5-3 more"),
        ("range 5 -3 more", "range 5-3 more"),
        ("a *b* c", "a b c"),
        ("a _b_ c", "a b c"),
    ],
)
def test_a_difference_that_carries_meaning_offers_nothing(ledger_con, tmp_path, draft, source):
    assert offered_between(ledger_con, tmp_path, draft, source) is None


@pytest.mark.parametrize(
    ("draft", "source"),
    [
        ("one -- two", f"one{EN}two"),
        ("one --- two", f"one {EM} two"),
        ("one two", f"one {EM} two"),
        ("by 5% more", "by 5% more"),
        ("about 3.14 more", "about 3.14 more"),
        ("about 1,000 more", "about 1,000 more"),
        ("some 2--4 parts", f"some 2{EN}4 parts"),
        ("one two", "one, two"),
        ("one two", "one. Two"),
        ("one two", "(one) [two]"),
        ("about 5\n6 more", "about 5  6 more"),
        ("values 3,\n4 more", "values 3, 4 more"),
        ("one two", "one\N{HORIZONTAL ELLIPSIS} two"),
        ("one two", f"{CURLY}one{CURLY} two"),
        ("I don't say", f"I don{CURLY}t say"),
        (f"I don{CURLY}t say", "I don't say"),
        ("well-known fact", "well\N{HYPHEN}known fact"),
    ],
)
def test_ignorable_punctuation_does_not_stop_the_offer(ledger_con, tmp_path, draft, source):
    edit = offered_between(ledger_con, tmp_path, draft, source)
    assert edit["match"] == f"{HEAD} {draft} {TAIL}"


@pytest.mark.parametrize(
    ("draft", "source"), [("by 5\\% more", "by 5% more"), ("R\\&D more", "R&D more")]
)
def test_a_latex_escape_is_its_symbol(ledger_con, tmp_path, draft, source):
    assert offered_between(ledger_con, tmp_path, draft, source, latex=True) is not None


def test_a_latex_comment_is_no_percent_sign(ledger_con, tmp_path):
    assert offered_between(ledger_con, tmp_path, "by 5%\nmore", "by 5% more", latex=True) is None


@pytest.mark.parametrize(
    "source",
    [f"non-{RUN}", f"-{RUN}", f"{RUN}%", f"{RUN}-like", f"{RUN}/or", f"o'{RUN}", f"{RUN}'s"],
)
def test_a_run_cut_out_of_a_longer_term_offers_nothing(papers, source):
    assert offered(f"Some say {RUN}. [@{OVERVIEW}]\n", source=source) is None


@pytest.mark.parametrize(
    "source", [f"({RUN})", f"{EM}{RUN}{EM}", f"[5]{RUN}.6", f"non-{RUN} and {RUN}"]
)
def test_a_run_beside_ignorable_punctuation_is_offered(papers, source):
    assert offered(f"Some say {RUN}. [@{OVERVIEW}]\n", source=source) is not None


@pytest.mark.parametrize("source", ["3.{}", "3 {}", "{}.7", "2\N{EN DASH}{}"])
def test_a_run_cut_out_of_a_number_offers_nothing(ledger_con, tmp_path, source):
    run = f"5 {RUN} 6"
    add_parsed_item(ledger_con, tmp_path, OVERVIEW, run)
    draft = f"Some say {run} now. [@{OVERVIEW}]\n"
    assert offered(draft, source=run) is not None
    assert offered(draft, source=source.format(run)) is None
