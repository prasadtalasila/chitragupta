"""The citation gate, run on the text `draft render` is about to render, before any format is
chosen, so nothing can render around it. Deliberately no flag to skip it.
"""

from pathlib import Path

from chitragupta.core.draft import citation_gate
from chitragupta.core.draft.citation_gate_report import format_file
from chitragupta.core.corpus import ledger
from chitragupta.core.ledger_citable import citable_citekeys, unparsed_citekeys
from chitragupta.core.draft.render_output._substitution import _draft_warnings


class UngatedDraft(ValueError):
    """str() is the gate's report."""


def gated_warnings(draft_text: str, input_path: Path) -> "list[tuple[str, str]]":
    """A citation-free draft never opens the ledger, so it renders pre-sync. A citing draft with no
    ledger raises `ledger.NoLedger`.
    """
    if citation_gate.extract_citekeys_for(input_path, draft_text):
        with ledger.reading() as con:
            known, unparsed = citable_citekeys(con), unparsed_citekeys(con)
        result = citation_gate.check_text(input_path, draft_text, known, unparsed)
        if not result.ok:
            raise UngatedDraft(_report(input_path, result))
    return _draft_warnings(draft_text, input_path)


def _report(input_path: Path, result: citation_gate.GateResult) -> str:
    # The gate's own wording: the refusal names each bad key and line, never a "closest" one.
    checked = citation_gate.file_result(str(input_path), result)
    return "the citation gate refuses this draft, so it was not rendered.\n" + format_file(checked)
