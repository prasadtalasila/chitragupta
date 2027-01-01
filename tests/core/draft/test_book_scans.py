import pytest

from chitragupta.core import config
from chitragupta.core.draft.style._preference_store import DAMAGED
from chitragupta.core.draft.book import _scans
from chitragupta.core.refusals import NotFound
from tests.conftest import write_preferences
from tests.core.draft import book_kit

BOOK_SPEC = book_kit.OUTLINE


def styled(drafts, *counts, silenced=0, warnings=()):
    findings = [{"rule": "chitragupta.Just", "count": count} for count in counts]
    return {
        "drafts": [{"draft": d, "findings": findings, "silenced": silenced} for d in drafts],
        "warnings": list(warnings),
    }


@pytest.fixture
def ctx(signed_book):
    book_kit.write_units(signed_book)
    return book_kit.context(signed_book)


def test_neither_scan_selected_is_skipped(ctx):
    outcome = _scans.scan(ctx)
    assert (outcome.state, outcome.summary, outcome.lines) == ("skipped", "not selected", [])


def test_the_style_check_reports_each_chapters_findings_and_its_warnings(ctx, monkeypatch):
    ctx.status.doc["options"]["style"] = True
    seen = []

    def style(drafts):
        seen.extend(drafts)
        return styled(drafts, 1, 3, 0, warnings=["Vale is not installed"])

    monkeypatch.setattr(_scans, "build_style", style)
    outcome = _scans.scan(ctx)
    assert outcome.state == "ok" and len(seen) == 5
    assert outcome.lines[0] == "Style: preface: 2 finding(s)"
    assert outcome.lines[-1] == "Style: Vale is not installed"
    assert outcome.summary == "6 line(s)"


def test_spelling_findings_are_left_out_of_a_chapters_count(ctx, monkeypatch):
    ctx.status.doc["options"]["style"] = True

    def style(drafts):
        found = styled(drafts, 1)
        found["drafts"][0]["findings"].append({"rule": "chitragupta.Spelling", "count": 4})
        return found

    monkeypatch.setattr(_scans, "build_style", style)
    assert _scans.scan(ctx).lines[0] == "Style: preface: 1 finding(s)"


def test_a_chapter_says_how_many_findings_the_preferences_hid(ctx, monkeypatch):
    ctx.status.doc["options"]["style"] = True
    monkeypatch.setattr(_scans, "build_style", lambda drafts: styled(drafts, 0, silenced=2))
    assert _scans.scan(ctx).lines[0] == (
        "Style: preface: 0 finding(s), 2 findings not shown: your preferences"
    )


def test_a_damaged_preferences_file_leaves_the_verbatim_scan_to_run(ctx, monkeypatch):
    ctx.status.doc["options"].update(style=True, verbatim=True)
    write_preferences("{")
    monkeypatch.setattr(_scans, "build_dossier_sections", lambda draft, citekeys, write: None)
    ctx.scan_verbatim = lambda draft: {"findings": []}
    lines = _scans.scan(ctx).lines
    assert [line.split(":")[0] for line in lines] == ["Style"] * 5 + ["Verbatim"] * 5
    reason = DAMAGED.format(path=config.PREFERENCES_PATH)
    assert lines[0] == f"Style: preface: not checked ({reason})"


def test_the_verbatim_scan_rebuilds_each_sections_table_then_scans_and_survives_a_refusal(
    ctx, monkeypatch
):
    ctx.status.doc["options"]["verbatim"] = True
    made = []

    def sections(draft, citekeys, write):
        made.append((draft, citekeys, write))
        if draft.endswith("ch-cost.md"):
            raise NotFound("No dossier for ch-cost.md -- run `init` first.")

    monkeypatch.setattr(_scans, "build_dossier_sections", sections)
    ctx.scan_verbatim = lambda draft: {"findings": [1]}
    outcome = _scans.scan(ctx)
    assert all(citekeys and write for _, citekeys, write in made)
    assert "Verbatim: preface: 1 finding(s)" in outcome.lines
    assert (
        "Verbatim: ch-cost: not scanned (No dossier for ch-cost.md -- run `init` first.)"
        in outcome.lines
    )
    assert len(outcome.lines) == 5


def test_both_scans_run_in_order_when_both_are_selected(ctx, monkeypatch):
    ctx.status.doc["options"].update(style=True, verbatim=True)
    monkeypatch.setattr(_scans, "build_style", lambda drafts: {"drafts": [], "warnings": []})
    monkeypatch.setattr(_scans, "build_dossier_sections", lambda draft, citekeys, write: None)
    ctx.scan_verbatim = lambda draft: {"findings": []}
    outcome = _scans.scan(ctx)
    assert [line.split(":")[0] for line in outcome.lines] == ["Verbatim"] * 5
