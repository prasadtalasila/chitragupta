import pytest

from chitragupta.core.draft.authorship import Accepted
from chitragupta.core.draft import revision_log
from chitragupta.core.draft.dossier import dossier_dir
from chitragupta.core.draft.revision_log import log_accepted
from chitragupta.core.draft.draft_diff import _revlog
from chitragupta.core.refusals import Conflict
from tests.core.draft.authorship.helpers import make_draft
from tests.fixed_day import DAY, fix_day

pytestmark = pytest.mark.usefixtures("isolated_config")

RUN = "r0123456789ab"
LONG = "Comparing periodic pull, threshold push and event-driven updates matched by 71 percent."
TRUST = "Trust is behavioural as much as technical."
BEFORE = f"""# Twins

Above it all.

## 2. Keeping the twin true

{LONG} It ends.

## Other

{TRUST}
"""


@pytest.fixture(autouse=True)
def _one_day(monkeypatch):
    fix_day(monkeypatch, revision_log)


def one(quote, text, action="tighten", label="Tighten", ident="aaaa1111"):
    return Accepted(ident, quote, text, RUN, "claude-code", "s1", action, label)


def drafted(text=BEFORE, log="# Revisions\n\n", name="ch.md"):
    draft = make_draft(text, name)
    if log is not None:
        (dossier_dir(draft) / "revisions.md").write_bytes(log.encode("utf-8"))
    return draft


def logged(draft, after, *taken, before=BEFORE):
    log_accepted(draft, before, after, list(taken))
    return (dossier_dir(draft) / "revisions.md").read_bytes().decode("utf-8")


def test_the_entry_names_the_sections_once_and_each_rewrite_by_its_label():
    first = one(LONG, "It matched.")
    second = one(TRUST, "Trust is behavioural.", "own", 'Own instruction, "lead with it"', "b")
    third = one("It ends.", "It stops.", "clarify", "Clarify", "c")
    after = BEFORE.replace(LONG, "It matched.").replace(TRUST, "Trust is behavioural.")
    after = after.replace("It ends.", "It stops.")
    assert logged(drafted(), after, first, second, third, before=BEFORE) == (
        "# Revisions\n\n"
        f"## {DAY} -- 3 rewrites accepted in the webapp\n\n"
        "Sections: 2. Keeping the twin true, Other\n"
        '- Tighten: "Comparing periodic pull, threshold push and event-driven updates…"\n'
        '- Own instruction, "lead with it": "Trust is behavioural as much as technical."\n'
        '- Clarify: "It ends."\n'
    )


def test_one_rewrite_is_singular_and_a_section_comes_from_its_heading():
    draft = drafted()
    text = logged(draft, BEFORE.replace("It ends.", "It stops."), one("It ends.", "It stops."))
    assert f"## {DAY} -- 1 rewrite accepted in the webapp\n" in text
    entry = _revlog.entries(text)[0]
    assert (entry.date, entry.sections) == (DAY, "2. Keeping the twin true")


def test_text_above_the_first_heading_names_no_section():
    draft = drafted()
    text = logged(draft, BEFORE.replace("Above it all.", "Below."), one("Above it all.", "Below."))
    assert "Sections:" not in text
    assert text.endswith('- Tighten: "Above it all."\n')


def test_a_rewrite_undone_is_left_out_and_all_undone_writes_nothing():
    draft = drafted()
    done, undone = one("It ends.", "It stops."), one(TRUST, "Trust holds.", ident="b")
    text = logged(draft, BEFORE.replace("It ends.", "It stops."), done, undone)
    assert "1 rewrite accepted" in text and "Trust" not in text
    plain = drafted(name="other.md")
    assert logged(plain, BEFORE, done, undone) == "# Revisions\n\n"


def test_a_comment_rewrite_is_not_logged_but_still_moves_the_text_for_the_next():
    draft = drafted()
    note = one("It ends.", "It stops.", "", "", "n")
    later = one("It stops.", "It halts.", "ground", "Add citation", "m")
    text = logged(draft, BEFORE.replace("It ends.", "It halts."), note, later)
    assert text.count("\n- ") == 1 and '- Add citation: "It stops."' in text


def test_nothing_is_written_with_no_revisions_file():
    draft = drafted(log=None)
    log_accepted(
        draft, BEFORE, BEFORE.replace("It ends.", "It stops."), [one("It ends.", "It stops.")]
    )
    assert not (dossier_dir(draft) / "revisions.md").exists()


@pytest.mark.parametrize(
    "log, kept",
    [
        ("# Revisions", "# Revisions\n\n"),
        ("# Revisions\n", "# Revisions\n\n"),
        ("", ""),
        ("# Revisions\n\n\n", "# Revisions\n\n\n"),
    ],
)
def test_the_entry_follows_a_blank_line_whatever_the_file_ended_with(log, kept):
    draft = drafted(log=log)
    text = logged(draft, BEFORE.replace("It ends.", "It stops."), one("It ends.", "It stops."))
    assert text.startswith(kept + "## ") and text.count("## ") == 1


def test_a_file_with_windows_line_ends_keeps_them():
    draft = drafted(log="# Revisions\r\n\r\nOld.\r\n")
    text = logged(draft, BEFORE.replace("It ends.", "It stops."), one("It ends.", "It stops."))
    assert text.startswith("# Revisions\r\n\r\nOld.\r\n\r\n## ")
    assert "\n" not in text.replace("\r\n", "")


@pytest.mark.parametrize(
    "label",
    ['Own\ninstruction,\r\n"x"', "# Heading <!-- hides\n- item", "  spaced \t out  "],
)
def test_a_label_is_one_line_that_starts_nothing(label):
    draft = drafted()
    text = logged(
        draft, BEFORE.replace("It ends.", "It stops."), one("It ends.", "It stops.", label=label)
    )
    (line,) = [row for row in text.splitlines() if row.startswith("- ")]
    assert line.count("<!--") == 0 and "\n" not in line
    assert _revlog.entries(text)[0].sections == "2. Keeping the twin true"


def test_the_words_quoted_cannot_hide_or_split_the_entry():
    risky = "<!-- Own words\n\n# Not a heading\n- not an item"
    before = BEFORE.replace("It ends.", risky)
    draft = drafted(before)
    text = logged(draft, before.replace(risky, "Done."), one(risky, "Done."), before=before)
    (line,) = [row for row in text.splitlines() if row.startswith("- ")]
    assert "<!--" not in line
    assert len(_revlog.entries(text)) == 1


def test_an_empty_label_falls_back_to_the_action():
    draft = drafted()
    text = logged(
        draft, BEFORE.replace("It ends.", "It stops."), one("It ends.", "It stops.", label=" ")
    )
    assert '- tighten: "It ends."' in text


COMMA = "## 3. Keeping it, truly\n\nIt ends.\n\n## Plain, titled\n\nIt holds.\n"


def test_a_title_with_a_comma_is_named_whole():
    before = f"# T\n\n{COMMA}"
    draft = drafted(before)
    after = before.replace("It ends.", "It stops.").replace("It holds.", "It stays.")
    text = logged(
        draft,
        after,
        one("It ends.", "It stops."),
        one("It holds.", "It stays.", ident="b"),
        before=before,
    )
    assert "Sections: 3. Keeping it, truly, Plain, titled\n" in text
    titles = ["T", "3. Keeping it, truly", "Plain, titled"]
    assert _revlog.section_names(_revlog.entries(text)[0].sections, titles) == titles[1:]


def _meddling(monkeypatch, times):
    write, left = revision_log.write_unchanged, [times]

    def meddled(what, path, held, data):
        if left[0]:
            left[0] -= 1
            path.write_bytes(path.read_bytes() + b"## 2026-01-01 -- theirs\n")
        write(what, path, held, data)

    monkeypatch.setattr(revision_log, "write_unchanged", meddled)


def test_an_entry_written_meanwhile_is_kept_and_ours_follows(monkeypatch):
    _meddling(monkeypatch, 1)
    text = logged(drafted(), BEFORE.replace("It ends.", "It stops."), one("It ends.", "It stops."))
    assert text.index("-- theirs") < text.index("-- 1 rewrite accepted")


def test_a_log_that_keeps_moving_is_refused_after_the_second_try(monkeypatch):
    _meddling(monkeypatch, 3)
    draft = drafted()
    with pytest.raises(Conflict):
        logged(draft, BEFORE.replace("It ends.", "It stops."), one("It ends.", "It stops."))
    text = (dossier_dir(draft) / "revisions.md").read_text(encoding="utf-8")
    assert text.count("-- theirs") == 2 and "accepted" not in text


def test_a_latex_section_is_named_as_the_report_names_it():
    before = "\\section{Keeping it true}\n\nIt ends.\n"
    draft = drafted(before, name="ch.tex")
    text = logged(
        draft, before.replace("It ends.", "It stops."), one("It ends.", "It stops."), before=before
    )
    assert "Sections: Keeping it true\n" in text


def test_a_draft_outside_the_drafts_folder_is_refused(tmp_path):
    from chitragupta.core.refusals import Refusal

    with pytest.raises(Refusal):
        log_accepted(tmp_path / "x.md", BEFORE, BEFORE, [one("It ends.", "It stops.")])


def test_a_revisions_path_that_is_a_folder_writes_nothing():
    draft = drafted(log=None)
    (dossier_dir(draft) / "revisions.md").mkdir()
    log_accepted(
        draft, BEFORE, BEFORE.replace("It ends.", "It stops."), [one("It ends.", "It stops.")]
    )
