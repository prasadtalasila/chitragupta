import re

import pytest

from chitragupta.core import events
from chitragupta.core.corpus import ledger
from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.citation_gate_report import format_file
from chitragupta.core.draft.dossier._steps_facts import read_gate
from chitragupta.core.draft.render_output._gate import UngatedDraft, gated_warnings
from chitragupta.core.draft.spec._commands import build_spec_sign
from chitragupta.core.draft.unit import UnitError
from chitragupta.core.draft.unit._commands import build_unit_accept
from chitragupta.core.ledger_citable import STALE
from tests.conftest import add_citable, make_reference

CITABLE = "sample_dt_sync_2023"
UNPARSED = "sample_dt_factory_2022"
STALE_KEY = "sample_ml_anomaly_2023"
ABSENT = "sample_std_interop_2021"
REASONS = {UNPARSED: "discovered", STALE_KEY: STALE, ABSENT: None}

CHAPTER = (
    "# What a twin is\n\n## The model half\n\n"
    f"Shown [@{CITABLE}] and [@{UNPARSED}] and [@{STALE_KEY}] and [@{ABSENT}].\n\n"
    "## The data half\n\nEstablish the link.\n"
)


@pytest.fixture
def chapter(fresh_book, ledger_con):
    add_citable(ledger_con, CITABLE)
    ledger.upsert_reference(ledger_con, make_reference(citekey=UNPARSED))
    ledger_con.execute("UPDATE items SET status = 'discovered' WHERE citekey = ?", (UNPARSED,))
    add_citable(ledger_con, STALE_KEY)
    ledger_con.execute("INSERT INTO stale_citekeys VALUES (?)", (STALE_KEY,))
    ledger_con.commit()
    build_spec_sign(str(fresh_book))
    path = fresh_book / "ch-what.md"
    path.write_text(CHAPTER, encoding="utf-8")
    return path


def _reasons(checked):
    return {key["citekey"]: key["status"] for key in checked["unknown"]}


def test_the_gate_render_unit_accept_and_dossier_steps_give_one_reason_per_key(chapter):
    (gated,) = citation_gate.build_gate([str(chapter)])["files"]
    assert _reasons(gated) == REASONS

    with pytest.raises(UngatedDraft) as refused:
        gated_warnings(CHAPTER, chapter)
    assert format_file(gated) in str(refused.value)

    seen = []
    with events.sink(seen.append), pytest.raises(UnitError):
        build_unit_accept(str(chapter.parent), "ch-what", sources=[])
    (accepted,) = [event["file"] for event in seen if event.get("kind") == citation_gate.CHECKED]
    assert _reasons(accepted) == REASONS

    stepped, problem = read_gate(chapter)
    assert problem is None and _reasons(stepped) == REASONS


@pytest.mark.parametrize(
    "source, reason",
    [
        (STALE_KEY, "is no longer in the bib file"),
        (UNPARSED, "has no parsed PDF (status discovered)"),
    ],
)
def test_unit_accept_names_why_a_source_is_refused(chapter, source, reason):
    with pytest.raises(UnitError, match=re.escape(reason)):
        build_unit_accept(str(chapter.parent), "ch-what", sources=[source])


def test_citability_is_read_in_one_statement(ledger_con):
    from chitragupta.core import ledger_citable

    add_citable(ledger_con, CITABLE)
    statements = []
    ledger_con.set_trace_callback(statements.append)
    known, reasons = ledger_citable.citability(ledger_con)
    assert (known, reasons) == ({CITABLE}, {})
    assert len([s for s in statements if s.lstrip().upper().startswith("SELECT")]) == 1
