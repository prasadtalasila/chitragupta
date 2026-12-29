import pytest

from chitragupta.core.review.feedback._rewrite_evidence import (
    MAX_EVIDENCE,
    Kept,
    _cites,
    kept_for,
    support_of,
)
from tests.conftest import add_citable
from tests.core.review.rewrite_kit import FACTORY, SURVEY, SYNC, block, evidence, made

ANOMALY = "sample_ml_anomaly_2023"
INTEROP = "sample_std_interop_2021"


@pytest.fixture(autouse=True)
def corpus(ledger_con):
    for key in (SYNC, SURVEY, FACTORY, ANOMALY, INTEROP):
        add_citable(ledger_con, key, title=key)


def test_the_sections_papers_go_first_then_the_most_shared_words_then_the_files_order():
    blocks = [
        block(SURVEY, claim="nothing alike"),
        block(FACTORY, claim="stale stale stale"),
        block(ANOMALY, claim="Stale twins mislead"),
        block(INTEROP, claim="nothing alike"),
        block(SYNC, claim="nothing alike"),
    ]
    found = kept_for(made(evidence=evidence(*blocks)), "Stale twins mislead people.", {SYNC})
    assert list(found.blocks) == [SYNC, ANOMALY, FACTORY, SURVEY, INTEROP]
    assert found.blocks[ANOMALY] == blocks[2]
    assert found.total == 5


def test_a_block_that_does_not_fit_is_skipped_and_the_total_still_counts_it():
    empty = len(block(SURVEY, claim="").encode())
    blocks = [
        block(SYNC, claim="é" * 6_000),
        block(FACTORY, claim="x" * MAX_EVIDENCE),
        block(SURVEY, claim="y" * (MAX_EVIDENCE - len(block(SYNC, claim="é" * 6_000).encode()))),
    ]
    blocks[2] = blocks[2][:-empty]
    draft = made(evidence=evidence(*blocks))
    found = kept_for(draft, "words", set())
    assert (list(found.blocks), found.total) == ([SYNC, SURVEY], 3)
    assert sum(len(each.encode()) for each in found.blocks.values()) == MAX_EVIDENCE
    made(evidence=evidence(blocks[0], blocks[1], blocks[2] + "y"))
    assert list(kept_for(draft, "words", set()).blocks) == [SYNC]


def test_a_paper_that_left_the_ledger_is_not_sent():
    draft = made(evidence=evidence(block("not_in_ledger_2020", claim="a"), block(SYNC, claim="b")))
    found = kept_for(draft, "words", set())
    assert (list(found.blocks), found.total) == ([SYNC], 2)


def test_no_evidence_file_keeps_nothing():
    assert kept_for(made(), "words", {SYNC}) == Kept({}, 0)


def test_each_paper_newly_cited_shows_its_quote_or_its_claim_in_the_order_cited():
    kept = Kept(
        {
            SYNC: block(SYNC, claim="ours", quote='"their words" (p. 4)'),
            SURVEY: block(SURVEY, claim="our summary"),
            FACTORY: block(FACTORY, relevance="neither"),
        },
        3,
    )
    after = f"A [@{SURVEY}]. B [@{SYNC}; @{FACTORY}]. C [@{ANOMALY}]."
    survey = {"citekey": SURVEY, "kind": "claim", "text": "our summary"}
    sync = {"citekey": SYNC, "kind": "quote", "text": "their words"}
    assert support_of(kept, "B.", after) == [survey, sync]
    assert support_of(kept, f"B [@{SYNC}].", after) == [survey]
    assert support_of(kept, "B.", rf"Up 5\% \citep{{{SYNC}}}, \citep{{{SURVEY}}}.") == [
        sync,
        survey,
    ]


def test_the_cited_papers_are_in_the_order_they_stand():
    longer = SYNC + "b"
    assert _cites(f"[@{longer}; @{SYNC}]") == [longer, SYNC]
    assert _cites(f"[@{SYNC}; @{longer}]") == [SYNC, longer]
