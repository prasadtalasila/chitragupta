import pytest

from chitragupta.core import config
from chitragupta.core.review import _verbatim_quote
from chitragupta.core.review.verbatim_check import _lexical, _scan
from tests.conftest import add_parsed_item, content_draft

OVERVIEW = "sample_dt_overview_2024"
SYNC = "sample_dt_sync_2023"
HEAD = "alpha bexo gamov delka epsilo zenith"
TAIL = "etaro thelos iotara kappor lambdo muvex"
RUN = f"{HEAD} {TAIL}"


@pytest.fixture
def papers(ledger_con, tmp_path):
    add_parsed_item(ledger_con, tmp_path, OVERVIEW, f"{RUN}\n")
    add_parsed_item(ledger_con, tmp_path, SYNC, "nothing here is shared with any draft at all\n")


def offered(text, latex=False, **over):
    draft = content_draft(config, f"drafts/d.{'tex' if latex else 'md'}")
    draft.write_text(text, encoding="utf-8")
    scanned = _lexical.scan(draft, 8, 1)
    [finding] = [f for f in scanned.findings if f["span_words"] >= 12]
    return _verbatim_quote.quote_edit(_scan.published(finding) | over, scanned, latex=latex)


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


def test_matched_emphasis_inside_the_run_is_kept(papers):
    text = f"{HEAD} **etaro** _thelos_ iotara kappor lambdo muvex"
    assert offered(f"Some say {text} now. [@{OVERVIEW}]\n") == {"match": text, "text": f'"{text}"'}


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
        f"{HEAD} \N{GREEK SMALL LETTER DELTA} {TAIL}",
        f"{HEAD} \N{NOT EQUAL TO} {TAIL}",
        f"over-{RUN}",
        f"the o'{RUN}",
        f"na\N{LATIN SMALL LETTER I WITH DIAERESIS}{RUN}",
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
