import io
import os
import json
import sys
from datetime import date

import pytest

from chitragupta.cli.draft import carry as carry_cli
from chitragupta.core import _journal_steps, config
from chitragupta.core.draft.carry import dossier_edits
from chitragupta.core.draft.carry.command import build_carry
from chitragupta.core.draft.dossier._versions import list_versions
from chitragupta.core.refusals import UsageRefused
from tests.cli._same_dict import assert_same_dict
from tests.core.draft.carry.conftest import FIGURE, elsewhere, extend, sample  # noqa: F401
from tests.core.draft.conftest import project  # noqa: F401

FOUR = "4. Integrating with everything else"


def test_the_dry_run_text_is_rendered_from_the_printed_document(sample, capsys):
    argv = [str(sample.survey), str(sample.chapter), "--section", FOUR, "--before", "Exercises"]
    document = assert_same_dict("draft carry", argv, capsys)
    assert document["applied"] is False
    assert (document["unplaced"], document["overwritten"]) == ([], [])
    assert document["reopened"][0]["citekey"] == "sample_std_interop_2021"


def test_the_dry_run_names_what_travels_and_writes_nothing(sample, elsewhere, capsys):
    before = elsewhere.read_bytes()
    argv = [str(sample.survey), str(elsewhere), "--section", "2. Keeping the twin true", "--move"]
    assert carry_cli.main(argv) == 0
    out = capsys.readouterr().out
    assert out.startswith(
        "Carry (move, dry run): content/drafts/dt-overview/survey.md -> "
        "content/drafts/other-topic/notes.md\n"
    )
    assert "Goes: at the end of the target (line 90; the default)\n" in out
    assert "  sample_dt_sync_2023 (target's evidence)\n" in out
    assert "  figures/sync-loop: copied as figures/sync-loop\n" in out
    assert "  create content/drafts/other-topic/figures/sync-loop.tex\n" in out
    assert "Left for you:\n  figures/sync-loop is no longer used" in out
    assert out.endswith("add --apply to carry.\n")
    assert elsewhere.read_bytes() == before


def test_apply_carries_and_names_the_record_and_snapshot(sample, capsys):
    argv = [
        str(sample.survey),
        str(sample.chapter),
        "--blocks",
        "60-61",
        "--after",
        "3.1 Motivation",
    ]
    assert carry_cli.main([*argv, "--apply", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["applied"] is True
    assert (document["unplaced"], document["overwritten"]) == ([], [])
    assert document["position"]["kind"] == "after"
    [snapshot] = list_versions(sample.chapter)
    assert document["snapshots"] == [snapshot.path.name]
    assert document["command"].endswith("--after '3.1 Motivation' --apply --json")
    *_, carried, undo = carry_cli.render_text(document).splitlines()
    assert carried.startswith(f"Carried as {document['carry']} (")
    assert undo == (
        "To undo it, open the target in the webapp and use Undo on this carry; "
        "no command rolls a carry back."
    )


def test_a_refusal_is_one_error_line(sample, capsys):
    assert carry_cli.main([str(sample.survey), str(sample.chapter), "--section", "Nope"]) == 1
    assert capsys.readouterr().err.startswith("[error] survey.md has no heading 'Nope'")


def test_end_with_a_heading_is_bad_usage(sample):
    with pytest.raises(UsageRefused):
        build_carry(str(sample.survey), str(sample.chapter), FOUR, before="Exercises", end=True)
    with pytest.raises(SystemExit):
        carry_cli.main(
            [str(sample.survey), str(sample.chapter), "--section", FOUR, "--end", "--before", "x"]
        )


def test_the_dry_run_lists_each_default_with_the_flag_that_changes_it(sample, capsys):
    extend(sample)
    scope = sample.dossier(sample.chapter) / "scope.md"
    held = scope.read_text(encoding="utf-8")
    scope.write_text(
        held.replace("- **Staleness** -- the age of a reading at", "at"), "utf-8", newline="\n"
    )
    argv = [str(sample.survey), str(sample.chapter), "--section", "2. Keeping the twin true"]
    assert carry_cli.main([*argv, "--on-duplicate-figure", "keep"]) == 0
    out = capsys.readouterr().out
    assert (
        "Choices:\n  cited outside the selection table strategies: bring "
        "(the default; --on-ref cut|leave changes it)\n"
    ) in out
    assert "Brought along (cited from outside the selection):\n  table strategies\n" in out
    assert "Glossary terms:\n  Staleness\n" in out
    assert "math.md rows:\n  `s = t_r - t_w`\n" in out
    chapter = sample.chapter.read_text(encoding="utf-8")
    sample.chapter.write_text(chapter + "\n" + FIGURE, encoding="utf-8", newline="\n")
    assert carry_cli.main([*argv, "--on-duplicate-figure", "keep", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["command"].endswith("--on-duplicate-figure keep --json")
    assert "figure already shown figures/sync-loop: keep (--on-duplicate-figure keep)" in (
        carry_cli.render_text(document)
    )


def test_an_outline_entry_is_listed(sample, capsys):
    outline = "## 4. Integrating with everything else\n\nbrief: integration\n"
    (sample.dossier(sample.survey) / "outline.md").write_text(
        outline, encoding="utf-8", newline="\n"
    )
    (sample.dossier(sample.chapter) / "outline.md").write_text("", encoding="utf-8", newline="\n")
    assert carry_cli.main([str(sample.survey), str(sample.chapter), "--section", FOUR]) == 0
    assert "Outline entries:\n  4. Integrating with everything else\n" in capsys.readouterr().out


def test_a_bad_answer_is_bad_usage(sample):
    with pytest.raises(SystemExit):
        carry_cli.main(
            [str(sample.survey), str(sample.chapter), "--section", FOUR, "--on-ref", "x"]
        )
    with pytest.raises(UsageRefused, match="--on-ref takes one of"):
        build_carry(str(sample.survey), str(sample.chapter), FOUR, on_ref="x")


def test_the_dry_run_warns_of_an_acronym_the_target_never_expands(sample, monkeypatch, capsys):
    monkeypatch.setattr(config, "ACRONYMS_PATH", config.ACRONYMS_DEFAULT_PATH)
    text = sample.survey.read_text(encoding="utf-8")
    text = text.replace("## 2. Keeping", "A Digital Twin (DT) mirrors one asset.\n\n## 2. Keeping")
    text = text.replace("Trust is behavioural", "Every DT keeps step.\n\nTrust is behavioural")
    sample.survey.write_text(text, encoding="utf-8", newline="\n")
    argv = [str(sample.survey), str(sample.chapter), "--section", "2. Keeping the twin true"]
    assert carry_cli.main(argv) == 0
    out = capsys.readouterr().out
    never = (
        'The carried text uses DT, which the target never expands as "Name (DT)"; '
        "expand it at its first use."
    )
    assert "Warnings:\n" in out.split("Left for you:")[0] and f"  {never}\n" in out
    assert f"  {never}\n" in out.split("Left for you:")[1]


def test_a_ref_answers_one_block_and_the_command_reproduces_it(sample, capsys):
    extend(sample)
    argv = [str(sample.survey), str(sample.chapter), "--section", "2. Keeping the twin true"]
    assert carry_cli.main([*argv, "--ref", "table strategies=leave", "--json"]) == 0
    document = json.loads(capsys.readouterr().out)
    assert document["brought"] == []
    on_ref = [(c["subject"], c["taken"]) for c in document["choices"] if c["flag"] == "--on-ref"]
    assert on_ref == [("table strategies", "leave")]
    assert document["command"].endswith("--ref 'table strategies=leave' --json")


@pytest.mark.parametrize("ref", ["table strategies", "=leave", "table strategies=keep"])
def test_a_malformed_ref_is_bad_usage(sample, ref):
    with pytest.raises(UsageRefused, match="--ref takes BLOCK=bring, cut or leave"):
        build_carry(str(sample.survey), str(sample.chapter), FOUR, refs=[ref])


TWO = "2. Keeping the twin true"


def _ticked(sample, *refs):
    extend(sample)
    return build_carry(str(sample.survey), str(sample.chapter), TWO, refs=list(refs))


def _on_ref(found):
    return [(c["subject"], c["taken"]) for c in found["choices"] if c["flag"] == "--on-ref"]


def test_a_ref_is_read_without_the_spaces_around_its_block_and_answer(sample):
    found = _ticked(sample, " table strategies = leave ")
    assert _on_ref(found) == [("table strategies", "leave")]
    assert found["command"].endswith("--ref 'table strategies=leave' --json")


def test_the_same_ref_given_twice_is_echoed_once(sample):
    found = _ticked(sample, "table strategies=leave", "table strategies = leave")
    assert found["command"].count("--ref") == 1


@pytest.mark.parametrize(
    "refs, said",
    [
        (["table strategy=leave"], "table strategy, which the selection does not cite"),
        (["table strategies=leave=cut"], "--ref takes BLOCK=bring, cut or leave"),
        (["table strategies=leave", "table strategies=bring"], "two answers for table strategies"),
    ],
)
def test_a_ref_matching_no_cited_block_or_answered_twice_is_bad_usage(sample, refs, said):
    with pytest.raises(UsageRefused, match=said):
        _ticked(sample, *refs)


def test_a_ref_for_no_cited_block_exits_2(sample):
    extend(sample)
    argv = [str(sample.survey), str(sample.chapter), "--section", TWO]
    assert carry_cli.main([*argv, "--ref", "figure nowhere=cut"]) == 2


def test_a_ref_for_a_block_reached_only_through_a_brought_one_is_accepted(sample):
    found = _ticked(sample, "equation staleness=leave")
    assert ("equation staleness", "leave") in _on_ref(found)


def test_a_plan_shown_before_midnight_applies_after_it(sample, monkeypatch):
    class Day(date):
        today_is = date(2026, 12, 14)

        @classmethod
        def today(cls):
            return cls.today_is

    monkeypatch.setattr(dossier_edits, "date", Day)
    shown = build_carry(str(sample.survey), str(sample.chapter), FOUR)
    Day.today_is = date(2026, 12, 15)
    applied = build_carry(
        str(sample.survey),
        str(sample.chapter),
        FOUR,
        apply=True,
        expect=shown["expect"],
        plan_digest=shown["plan_digest"],
    )
    assert applied["applied"] is True
    log = (sample.dossier(sample.chapter) / "revisions.md").read_text(encoding="utf-8")
    assert "## 2026-12-15 -- " in log


@pytest.mark.parametrize("as_json", [True, False])
def test_carry_exits_3_and_warns_when_a_file_is_unplaced(sample, capsys, monkeypatch, as_json):
    real = _journal_steps._place_one

    def failing(entry, guard, overwritten):
        if entry["path"] == "content/drafts/dt-overview/staleness-chapter.md":
            raise OSError("disk full")
        real(entry, guard, overwritten)

    monkeypatch.setattr(_journal_steps, "_place_one", failing)
    argv = [str(sample.survey), str(sample.chapter), "--section", FOUR, "--apply"]
    assert carry_cli.main([*argv, "--json"] if as_json else argv) == 3
    captured = capsys.readouterr()
    assert [line for line in captured.err.splitlines() if line.startswith("[warning] ")] == [
        "[warning] Carried, but 1 file is still to be placed: "
        "content/drafts/dt-overview/staleness-chapter.md. The next carry, Undo or rollback on "
        "these "
        "drafts, or the next webapp start, places them."
    ]
    if as_json:
        assert json.loads(captured.out)["unplaced"] == [
            {"path": "content/drafts/dt-overview/staleness-chapter.md", "reason": "disk full"}
        ]
    else:
        assert "Carried as " in captured.out


def test_the_unplaced_warning_follows_the_result(sample, monkeypatch):
    real = _journal_steps._place_one

    def failing(entry, guard, overwritten):
        if entry["path"] == "content/drafts/dt-overview/staleness-chapter.md":
            raise OSError("disk full")
        real(entry, guard, overwritten)

    monkeypatch.setattr(_journal_steps, "_place_one", failing)
    both = io.StringIO()
    monkeypatch.setattr(sys, "stdout", both)
    monkeypatch.setattr(sys, "stderr", both)
    argv = [str(sample.survey), str(sample.chapter), "--section", FOUR, "--apply"]
    assert carry_cli.main(argv) == 3
    lines = both.getvalue().splitlines()
    assert lines[-1].startswith("[warning] Carried, but 1 file is still to be placed")
    assert lines[-2].startswith("To undo it,")


@pytest.mark.parametrize("as_json", [True, False])
def test_carry_warns_of_each_file_it_overwrote_after_it_began(sample, capsys, monkeypatch, as_json):
    real = os.replace

    def edit_on_commit(src, dst):
        real(src, dst)
        if str(src).endswith(".pending.json"):
            sample.chapter.write_text("edited meanwhile\n", encoding="utf-8")

    monkeypatch.setattr(os, "replace", edit_on_commit)
    argv = [str(sample.survey), str(sample.chapter), "--section", FOUR, "--apply"]
    assert carry_cli.main([*argv, "--json"] if as_json else argv) == 0
    captured = capsys.readouterr()
    assert [line for line in captured.err.splitlines() if line.startswith("[warning] ")] == [
        "[warning] These files were changed after the carry began and were overwritten by it: "
        "content/drafts/dt-overview/staleness-chapter.md."
    ]
    assert "edited meanwhile" not in sample.chapter.read_text(encoding="utf-8")


@pytest.fixture
def book_chapter(sample):
    import shutil

    from chitragupta.core import config

    draft = config.DRAFTS_DIR / "twin-basics" / "ch-staleness.md"
    shutil.copytree(sample.dossier(sample.chapter), sample.dossier(draft))
    return draft


def test_the_text_report_names_the_book_part_and_how_to_add_to_the_spec(
    sample, book_chapter, capsys
):
    assert carry_cli.main([str(sample.survey), str(book_chapter), "--section", FOUR]) == 0
    out = capsys.readouterr().out
    assert "Book content/drafts/twin-basics:\n" in out
    assert "  ch-staleness (target): accepted -> stale: draft changed since accepted\n" in out
    assert "  [align] ch-staleness: `" + FOUR + "` is written and not declared" in out
    assert f"  Sections not in the outline: {FOUR}\n" in out
    assert "  --add-to-spec declares them" in out
    assert "  Left for you: Accept ch-staleness again" in out


def test_add_to_spec_reports_the_sections_as_declared(sample, book_chapter, capsys):
    argv = [str(sample.survey), str(book_chapter), "--section", FOUR, "--add-to-spec"]
    assert carry_cli.main(argv) == 0
    out = capsys.readouterr().out
    assert f"  Sections declared in the outline: {FOUR}\n" in out
    assert "--add-to-spec declares them" not in out
    assert "  [registry]" not in out


def test_a_book_chapter_the_outline_does_not_describe_prints_no_outline_lines(
    sample, book_chapter, capsys
):
    from chitragupta.core import config
    from chitragupta.core.draft import spec

    path = spec.spec_path(config.DRAFTS_DIR / "twin-basics")
    text = path.read_text(encoding="utf-8")
    path.write_text(text[: text.index("#### Synchronisation strategies")].rstrip() + "\n")
    assert carry_cli.main([str(sample.survey), str(book_chapter), "--section", FOUR]) == 0
    out = capsys.readouterr().out
    assert "Book content/drafts/twin-basics:" in out
    assert "Sections not in the outline" not in out
