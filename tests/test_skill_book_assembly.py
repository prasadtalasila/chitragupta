import re
from pathlib import Path

from chitragupta.core.draft.book._types import STEPS
from tests.skill_text import collapsed, skill_text

ROOT = Path(__file__).resolve().parent.parent
SKILL = ROOT / ".claude" / "skills" / "book-assembler" / "SKILL.md"
CONVENTIONS = SKILL.parent / "references" / "latex-conventions.md"
COMMAND = "python -m chitragupta.draft book assemble content/drafts/<book>"


def _body() -> str:
    return skill_text(SKILL)


def _steps() -> list[str]:
    text = SKILL.read_text(encoding="utf-8").split("## What the command does")[1]
    text = text.split("## Conventions as data")[0]
    return re.findall(r"^\d+\. (.*?)\((stops|reports)\);?\.?$", re.sub(r"\n   ", " ", text), re.M)


def test_the_skill_runs_the_command_and_does_none_of_its_steps_by_hand():
    body = _body()
    assert f"```bash {COMMAND}" in body
    for by_hand in ("lualatex -interaction", "bibtexu book", "grep -ho", "book-skeleton"):
        assert by_hand not in body
    assert "--json" not in body, "the skill reads the printed steps, not the JSON Lines"


def test_the_skill_lists_the_commands_ten_steps_with_the_rule_each_has():
    found = _steps()
    assert [rule for _, rule in found] == [rule for _, _, rule in STEPS]
    assert len(found) == len(STEPS) == 10


def test_it_writes_no_prose_edits_nothing_it_did_not_write_and_invents_no_author():
    body = _body()
    assert "**It writes no prose.**" in body
    assert "never edits a unit's prose, a fragment or `book.tex`" in body
    assert "Never invent an author" in body
    assert "the command stops without one" in body


def test_a_stop_is_routed_to_its_owner_and_the_fix_is_never_made_here():
    body = _body()
    assert "fix nothing here, and run the command again once the owner has" in body
    for owner in (
        "`draft-reviser`",
        "`unit accept`",
        "`index.toml`",
        "install os-deps",
    ):
        assert owner in body
    assert "Never invent or alter a citekey" in body


def test_every_finding_is_reported_in_full_and_the_registry_check_cannot_block():
    body = _body()
    assert "Report every finding, in full" in body
    assert "`check` exits 0 whatever it finds" in body
    assert "chitragupta float page:" in body and "never a failed build" in body


def test_it_stops_at_the_second_sign_off_and_never_says_the_book_is_finished():
    body = _body()
    assert "there is no command for it" in body
    assert "**Do not say the book is finished.**" in body
    assert "python -m chitragupta.draft book status content/drafts/<book>" in body


def test_the_conventions_describe_what_the_command_writes_and_no_asset_is_left_behind():
    conventions = CONVENTIONS.read_text(encoding="utf-8")
    assert r"\documentclass" not in conventions
    assert "book-skeleton" not in conventions
    assert not (SKILL.parent / "assets").exists()
    assert "`python -m chitragupta.draft book assemble` does what this file" in collapsed(
        conventions
    )


def test_the_conventions_place_every_reserved_id_and_keep_old_books_working():
    body = collapsed(CONVENTIONS.read_text(encoding="utf-8"))
    for entry in (
        "{#front}",
        "{#appendices}",
        "{#back}",
        "{#glossary}",
        "{#symbols}",
        "{#figures}",
        "{#tables}",
    ):
        assert entry in body
    assert "**An outline with none of the three reserved parts** is one" in body
    assert "only if it has something to show" in body
    assert "**The index** (docs/book/BOOK-INDEX.md)" in body
    assert "Front and back matter" in body


def test_the_brace_protection_requirement_is_documented():
    book_doc = (ROOT / "docs" / "book" / "ASSEMBLE.md").read_text(encoding="utf-8")
    assert "Brace-protect acronyms" in book_doc
    assert "{IoT}" in book_doc


def test_the_two_review_aids_are_reached_through_the_commands_flags_and_their_references():
    body = _body()
    assert "`--style` and `--verbatim` only when the user asked" in body
    assert "`.claude/skills-common/references/prose-check.md`" in body
    assert "`.claude/skills-common/references/verbatim-scan.md`" in body
