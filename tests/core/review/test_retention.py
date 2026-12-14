import json

import pytest

from chitragupta.core import config
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.dossier._versions import AGENT_RUN, MANUAL, MARK_REVISION, RunMark, take
from chitragupta.core.review import retention
from chitragupta.core.review._retention_words import words
from chitragupta.core.review.agenda._sources import AID_NAMES

TEN = "one two three four five six seven eight nine ten"


def _draft(name="ch.md", text=""):
    path = config.DRAFTS_DIR / "book" / name
    path.parent.mkdir(parents=True, exist_ok=True)
    if text:
        path.write_text(text, encoding="utf-8")
    dossier_dir(path).mkdir(parents=True, exist_ok=True)
    (dossier_dir(path) / "scope.md").write_text("scope\n", encoding="utf-8")
    return path


def _start(draft, session="s1"):
    take(
        draft,
        trigger=AGENT_RUN,
        with_dossier=True,
        run=RunMark(phase="start", harness="codex", session=session),
    )


def _end(draft, skill="survey-writer", session="s1"):
    return take(
        draft,
        trigger=AGENT_RUN,
        with_dossier=True,
        run=RunMark(phase="end", skill=skill, harness="codex", session=session),
    )


def _write(draft, text):
    draft.write_text(text, encoding="utf-8")


def _report(draft):
    return retention.build_retention(draft)


def _row(report, section=None):
    rows = [row for row in report["rows"] if section is None or row["section"] == section]
    (row,) = rows
    return row


def test_new_draft_all_agent(isolated_config):
    draft = _draft()
    _start(draft)
    _write(draft, f"# S\n\n{TEN}\n")
    _end(draft)

    row = _row(_report(draft))

    assert (row["section"], row["written"], row["kept"], row["percent"]) == ("S", 11, 11, 100)
    assert row["skill"] == "survey-writer"


def test_person_edit_after_run_lowers_kept(isolated_config):
    draft = _draft()
    _start(draft)
    _write(draft, f"# S\n\n{TEN}\n")
    _end(draft)
    _write(draft, "# S\n\none two three four five six seven mine yours ours\n")

    row = _row(_report(draft))

    assert (row["written"], row["kept"], row["percent"]) == (11, 8, 73)


def test_unknown_origin_is_person(isolated_config):
    draft = _draft(text="# S\n\nold\n")
    take(draft, trigger=MANUAL, label="webapp-edit-20261214-102100-0b2c", with_dossier=True)
    _write(draft, f"# S\n\n{TEN}\n")
    _end(draft)

    report = _report(draft)

    assert report["rows"] == [] and report["tint"] == []


def test_save_mid_turn_breaks_pair(isolated_config):
    draft = _draft(text="# S\n\nold\n")
    _start(draft)
    _write(draft, "# S\n\nold person words\n")
    take(draft, trigger=MANUAL, label="webapp-edit-20261214-102100-0b2c", with_dossier=True)
    _write(draft, f"# S\n\nold person words {TEN}\n")
    _end(draft)

    assert _report(draft)["rows"] == []


def test_two_ends_in_one_session_both_count(isolated_config):
    draft = _draft()
    _start(draft)
    _write(draft, "# S\n\nalpha beta\n")
    _end(draft, skill="draft-reviser")
    _write(draft, "# S\n\nalpha beta gamma\n")
    _end(draft, skill=None)

    report = _report(draft)

    assert [(row["skill"], row["written"]) for row in report["rows"]] == [
        ("draft-reviser", 3),
        ("webapp turn (codex)", 1),
    ]


def test_an_end_from_another_session_is_person(isolated_config):
    draft = _draft()
    _start(draft)
    _write(draft, "# S\n\nalpha\n")
    _end(draft, session="s1")
    _write(draft, "# S\n\nalpha beta\n")
    _end(draft, session="s2")

    assert [row["written"] for row in _report(draft)["rows"]] == [2]


def test_mark_revision_with_session_is_a_start(isolated_config):
    draft = _draft(text="# S\n\nmine\n")
    take(
        draft, trigger=MARK_REVISION, with_dossier=True, run=RunMark(harness="codex", session="s1")
    )
    _write(draft, "# S\n\nmine and theirs\n")
    _end(draft, skill="draft-reviser")

    row = _row(_report(draft))

    assert (row["written"], row["skill"]) == (2, "draft-reviser")


def test_mark_revision_by_hand_is_not_a_start(isolated_config):
    draft = _draft(text="# S\n\nmine\n")
    take(draft, trigger=MARK_REVISION, with_dossier=True)
    _write(draft, "# S\n\nmine and theirs\n")
    _end(draft, skill="draft-reviser")

    assert _report(draft)["rows"] == []


def test_later_agent_rewrite_counts_as_not_kept(isolated_config):
    draft = _draft()
    _start(draft)
    _write(draft, "# S\n\na b c d\n")
    first = _end(draft, skill="survey-writer")
    _start(draft)
    _write(draft, "# S\n\na b x y\n")
    _end(draft, skill="draft-reviser")

    rows = {row["run"]: row for row in _report(draft)["rows"]}

    assert (rows[first.ref]["written"], rows[first.ref]["kept"]) == (5, 3)


def test_rollback_restores_labels(isolated_config):
    draft = _draft()
    _start(draft)
    _write(draft, f"# S\n\n{TEN}\n")
    _end(draft)
    _write(draft, "# S\n\nall mine now\n")
    take(draft, trigger=MANUAL, label="before-rollback-20261214-104000-ffff", with_dossier=True)
    _write(draft, f"# S\n\n{TEN}\n")

    row = _row(_report(draft))

    assert (row["written"], row["kept"]) == (11, 11)


def test_renamed_section_listed_last(isolated_config):
    draft = _draft()
    _start(draft)
    _write(draft, "# Old\n\nalpha\n\n# Kept\n\nbeta\n")
    _end(draft)
    _write(draft, "# New\n\nalpha\n\n# Kept\n\nbeta\n")

    assert [row["section"] for row in _report(draft)["rows"]] == ["Kept", "Old"]


def test_tex_draft(isolated_config):
    draft = _draft("ch.tex")
    _start(draft)
    _write(draft, "\\section{Intro}\nTwins sync state \\citep{k} with $x$.\n")
    _end(draft)

    row = _row(_report(draft))

    assert (row["section"], row["written"]) == ("Intro", 5)


def test_old_snapshots_never_agent(isolated_config):
    draft = _draft(text="# S\n\nalpha\n")
    take(draft, trigger=MARK_REVISION, with_dossier=True)
    _write(draft, "# S\n\nalpha beta\n")
    take(draft, trigger=MANUAL, label="sent", with_dossier=True)

    assert _report(draft)["rows"] == []


def test_no_checkpoints_says_how(isolated_config, capsys):
    draft = _draft(text="# S\n\nalpha\n")

    payload = _report(draft)

    assert payload["rows"] == [] and payload["total"] == {"written": 0, "kept": 0, "percent": 0}
    assert any("draft tokens mark" in note for note in payload["notes"])


def test_tint_merges_a_line_and_names_the_run(isolated_config):
    draft = _draft()
    _start(draft)
    _write(draft, "# S\n\nkept words here\n")
    end = _end(draft)
    _write(draft, "# S\n\nkept words here mine\n")

    tint = _report(draft)["tint"]

    assert tint == [
        {"line": 1, "start": 2, "end": 3, "run": end.ref, "text": "S"},
        {"line": 3, "start": 0, "end": 15, "run": end.ref, "text": "kept words here"},
    ]


def test_runs_list_only_runs_with_rows(isolated_config):
    draft = _draft()
    _start(draft)
    _write(draft, "# S\n\nalpha\n")
    end = _end(draft)

    assert _report(draft)["runs"] == [
        {"run": end.ref, "skill": "survey-writer", "taken_at": end.taken_at}
    ]


def test_citekeys_and_math_are_not_words():
    text = "# T\n\nTwins [@sample_key] sync $x^2$ and @other here.\n\n<!-- figure: figures/a -->\n"
    assert [word.text for word in words(text, False)] == ["T", "Twins", "sync", "and", "here"]


def test_retention_not_in_agenda_sources():
    assert "retention" not in AID_NAMES


def test_report_files_markdown_and_json(isolated_config):
    draft = _draft()
    _start(draft)
    _write(draft, "# S\n\nalpha\n")
    _end(draft)

    payload = retention.build_retention(draft, write=True, formats=["md"])

    md = config.REVIEW_DIR / "book" / "ch.retention.md"
    assert "survey-writer" in md.read_text()
    assert json.loads((config.REVIEW_DIR / "book" / "ch.retention.json").read_text())["rows"]
    assert payload["written"]


def test_markdown_without_runs(isolated_config):
    draft = _draft(text="# S\n\nalpha\n")

    retention.build_retention(draft, write=True, formats=["md"])

    assert (
        "No agent-run checkpoints yet"
        in (config.REVIEW_DIR / "book" / "ch.retention.md").read_text()
    )


@pytest.mark.parametrize("written", [0, 4])
def test_percent_of_nothing_is_zero(written):
    from chitragupta.core.review._retention_render import percent

    assert percent(0, written) == 0


def test_an_agent_run_that_restores_an_earlier_text_is_still_credited(isolated_config):
    draft = _draft(text=f"# S\n\n{TEN}\n")
    take(draft, trigger=MARK_REVISION, with_dossier=True)
    _write(draft, "# S\n\n")
    _start(draft)
    _write(draft, f"# S\n\n{TEN}\n")
    _end(draft, skill="draft-reviser")

    assert _row(_report(draft))["written"] == 10


def test_a_skill_end_after_another_in_the_same_session_is_person(isolated_config):
    draft = _draft()
    _start(draft)
    _write(draft, "# S\n\nalpha\n")
    _end(draft, skill="survey-writer")
    _write(draft, "# S\n\nalpha typed in an editor\n")
    _end(draft, skill="corpus-reviser")

    assert [(row["skill"], row["written"]) for row in _report(draft)["rows"]] == [
        ("survey-writer", 2)
    ]


def test_an_unreadable_snapshot_is_skipped_with_a_note(isolated_config):
    draft = _draft()
    _start(draft)
    _write(draft, "# S\n\nalpha\n")
    end = _end(draft)
    take(draft, trigger=MANUAL, label="later", with_dossier=True).source.unlink()

    payload = _report(draft)

    assert _row(payload)["run"] == end.ref
    assert any("no readable draft copy" in note for note in payload["notes"])


def test_a_live_draft_that_is_not_utf8_is_refused(isolated_config):
    from chitragupta.core.refusals import UsageRefused

    draft = _draft()
    draft.write_bytes("# S\n\ncaf\xe9\n".encode("latin-1"))

    with pytest.raises(UsageRefused, match="not readable UTF-8"):
        _report(draft)


def test_a_heading_in_code_is_no_section_and_a_url_is_no_word():
    from chitragupta.core.review._retention_words import headings

    text = "# Real `x`\n\nsee https://example.com/a here\n\n```sh\n# not a heading\n```\n"
    assert headings(text, False) == [(0, "Real `x`")]
    assert [word.text for word in words(text, False)] == ["Real", "see", "here"]
