"""Every reader of the reference section agrees on a heading with closing hashes or attributes."""

import pytest

from chitragupta.core.draft import references
from chitragupta.core.draft.style import _typeset
from chitragupta.core.draft.dossier import _skeleton
from chitragupta.core.draft.dossier._sections import sections
from chitragupta.core.draft.dossier._steps_facts import references_state, sections_state
from chitragupta.core.draft.render_output import _citeproc
from chitragupta.core.markup.structure import is_reference_title, without_references
from chitragupta.core.review import _claims
from chitragupta.core.review.verbatim_check import _masking
from chitragupta.core.corpus import ledger
from tests.conftest import make_reference

KEY = "sample_dt_overview_2024"
marked = pytest.mark.parametrize(
    "heading", ["## References {-}", "## References ##", "## 6. References ## {#refs .x}"]
)


def _text(heading: str, listed: str = "[1] The listed entry.") -> str:
    return f"# D\n\n## One\n\nA claim [@{KEY}].\n\n{heading}\n\n{listed}\n\n## Appendix\n\nKept.\n"


@marked
def test_the_claims_stop_at_it(heading):
    text = " ".join(sentence for _, _, sentence in _claims.claim_blocks(_text(heading)))
    assert "A claim" in text and "listed entry" not in text


@marked
def test_the_verbatim_check_masks_it(heading):
    masked = _masking._mask_for_scan(_text(heading))
    assert "A claim" in masked and "Kept." in masked and "listed entry" not in masked


@marked
def test_the_pdf_keeps_the_heading_and_drops_the_list(heading):
    swapped = _citeproc._swap_manual_refs_for_citeproc(_text(heading))
    assert f"{heading}\n\n::: {{#refs}}" in swapped
    assert "listed entry" not in swapped and "Kept." in swapped
    assert "listed entry" not in _citeproc.drop_manual_refs(_text(heading))


@marked
def test_the_numbered_copy_rebuilds_it_under_its_own_heading(heading, ledger_con):
    ledger.upsert_reference(ledger_con, make_reference(citekey=KEY))
    out = references.numbered_markdown(_text(heading), ledger_con)
    assert out.count(f"\n{heading}\n") == 1
    assert "listed entry" not in out and out.index(heading) < out.index("## Appendix")


@marked
def test_the_steps_find_it_and_ask_no_row_for_it(heading, tmp_path):
    outline = sections(_text(heading))
    assert references_state(outline)[0] == "done"
    only = [section for section in outline if "References" in section.title]
    (tmp_path / "sections.md").write_text("", encoding="utf-8")
    assert sections_state(1, tmp_path, only)[0] == "done"


@marked
def test_the_outline_leaves_it_out(heading, tmp_path):
    draft = tmp_path / "d.md"
    draft.write_text(_text(heading), encoding="utf-8")
    assert "References" not in _skeleton.skeleton_text(draft)


@marked
def test_the_style_checks_leave_its_entries_alone(heading):
    listed = f"[1] The entry, https://example.org/a. `{KEY}`"
    assert _typeset._bare_urls(*[_text(heading, listed)] * 2) == []
    kept = without_references(_text(heading, "`sample_dt_sync_2023`"))
    assert "sample_dt_sync_2023" not in kept and "Kept." in kept
    assert is_reference_title(sections(_text(heading))[-2].title)
