import os

import pytest

from chitragupta.core.policy import guard, opencode_calls, rejudged, scope
from chitragupta.core.policy.actions import Command, WriteFile
from chitragupta.core.policy.codex_calls import actions as codex_actions
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, TERMINAL, Scope
from chitragupta.core.policy.several import decide_all

PY = "python -m chitragupta"
DRAFT = "content/drafts/rag/survey.md"
OTHER = "content/drafts/rag/other.md"
HANDOFF = "content/dossiers/rag/survey/reader.json"
THEIRS = "content/dossiers/rag/other/reader.json"
READS = f"{PY}.review reader {DRAFT} --card ece"


def shape(decision):
    return decision.verdict, decision.reason


@pytest.fixture
def project(layout):
    for draft in (DRAFT, OTHER, "content/drafts/rag/thesis.tex"):
        (layout.root / draft).write_text("# A draft\n", encoding="utf-8")
    for name in ("survey", "other", "thesis", "gone"):
        (layout.dossiers / "rag" / name).mkdir(parents=True)
    return layout


@pytest.mark.parametrize(
    "path",
    [
        HANDOFF,
        f"./{HANDOFF}",
        "content/dossiers/rag/../rag/survey/reader.json",
        THEIRS,
        "content/dossiers/rag/thesis/reader.json",
    ],
)
def test_a_conversation_that_only_reads_may_hand_a_reading_over(project, path):
    assert shape(decide(WriteFile(path), READ, project)) == ("allow", "listed")
    assert decide(WriteFile(str(project.root / path)), READ, project).verdict == "allow"


def test_a_hand_over_written_again_is_allowed(project):
    (project.root / HANDOFF).write_text("{}", encoding="utf-8")
    assert decide(WriteFile(HANDOFF), READ, project).verdict == "allow"


@pytest.mark.parametrize(
    "path",
    [
        DRAFT,
        "content/dossiers/rag/survey/feedback.json",
        "content/dossiers/rag/survey/evidence.md",
        "content/dossiers/rag/survey/scope.md",
        "content/dossiers/rag/survey/Reader.json",
        "content/dossiers/rag/survey/reader.json.md",
        "content/dossiers/rag/survey/versions/reader.json",
        "content/dossiers/rag/survey/versions/one/reader.json",
        "content/dossiers/rag/gone/reader.json",
        "content/dossiers/rag/reader.json",
        "content/dossiers/reader.json",
        "content/drafts/rag/reader.json",
        "content/drafts/rag/figures/reader.json",
        "content/review/rag/reader.json",
        "content/review/rag/survey.reader.json",
        "content/profiles/readers/cards/mine.md",
        "reader.json",
        "../reader.json",
    ],
)
def test_nothing_else_is_written_unasked_by_a_conversation_that_only_reads(project, path):
    assert decide(WriteFile(path), READ, project).verdict == "ask"


def test_a_conversation_that_holds_a_draft_asks_for_another_drafts_hand_over(project):
    held = Scope(DRAFT)
    assert decide(WriteFile(HANDOFF), held, project).verdict == "allow"
    assert shape(decide(WriteFile(THEIRS), held, project)) == ("ask", "outside_scope")


def linked(link, target):
    try:
        os.symlink(target, link)
    except OSError:
        pytest.skip("no symlinks here")


@pytest.mark.parametrize("target", [DRAFT, "content/dossiers/rag/survey/evidence.md"])
def test_a_hand_over_that_is_a_link_is_judged_as_what_it_leads_to(project, target):
    linked(project.root / HANDOFF, project.root / target)
    assert decide(WriteFile(HANDOFF), READ, project).verdict == "ask"


def test_a_dossier_linked_out_of_the_dossiers_is_asked_about(project, tmp_path):
    (tmp_path / "elsewhere").mkdir()
    (project.dossiers / "rag" / "survey").rmdir()
    linked(project.dossiers / "rag" / "survey", tmp_path / "elsewhere")
    assert decide(WriteFile(HANDOFF), READ, project).verdict == "ask"


def test_a_patch_with_the_hand_over_and_the_draft_asks_and_the_hand_over_alone_does_not(project):
    alone = codex_actions(
        "apply_patch", {"command": f"*** Begin Patch\n*** Add File: {HANDOFF}\n+{{}}\n"}
    )
    both = (*alone, WriteFile(DRAFT))
    assert decide_all(alone, READ, project).verdict == "allow"
    assert decide_all(both, READ, project).verdict == "ask"


def test_opencodes_write_is_judged_the_same(project):
    found = opencode_calls.actions("write", {"filePath": HANDOFF}, project.root)
    assert decide_all(found, READ, project).verdict == "allow"


@pytest.mark.parametrize("line", [READS, f"{READS} --alone", f"{READS} 2>&1", f"{READS} --brief"])
def test_the_command_that_files_the_reading_is_allowed(project, line):
    assert decide(Command(line), READ, project).verdict == "allow"


@pytest.mark.parametrize(
    ("line", "reason"),
    [
        (f"{READS} --move-to my-ece", "every_time"),
        (f"{READS} --mov my-ece", "every_time"),
        (f"{READS} | head", "not_plain"),
        (f"{READS} > notes.md", "not_plain"),
        (f"{READS} && rm {DRAFT}", "not_plain"),
        (f"{READS}; {PY}.review reader {OTHER} --card ece", "not_plain"),
        (f"{PY}.review feedback {DRAFT}", "first_write"),
    ],
)
def test_what_stands_beside_it_still_asks(project, line, reason):
    assert shape(decide(Command(line), READ, project)) == ("ask", reason)


def test_filing_counts_as_a_write_under_every_scope(project):
    words = ("python", "-m", "chitragupta.review", "reader", DRAFT, "--card", "ece")
    assert all(rejudged.writes(words, each) for each in (READ, Scope(DRAFT), TERMINAL))
    provenance = ("python", "-m", "chitragupta.review", "provenance", DRAFT)
    assert not rejudged.writes(provenance, READ)


@pytest.mark.parametrize(
    ("current", "draft", "files"),
    [
        (READ, DRAFT, True),
        (READ, OTHER, True),
        (READ, "content/dossiers/rag/survey", False),
        (READ, "content/notes.md", False),
        (READ, "../survey.md", False),
        (READ, None, False),
        (Scope(DRAFT), DRAFT, True),
        (Scope(DRAFT), OTHER, False),
    ],
)
def test_the_guard_lets_the_reading_be_filed_for_a_draft_alone(
    project, monkeypatch, current, draft, files
):
    monkeypatch.chdir(project.root)
    with scope.override(current):
        with guard.admit("review reader", {"draft": draft}, lambda: project.roots):
            assert guard.files() is files
        with guard.admit("review reader", {"draft": draft}):
            assert not guard.files()


@pytest.mark.parametrize("current", [READ, Scope(DRAFT)])
def test_the_guard_never_lets_an_agent_move_findings(project, monkeypatch, current):
    monkeypatch.chdir(project.root)
    given = {"draft": DRAFT, "move_to": "my-ece"}
    with scope.override(current), pytest.raises(guard.WriteScopeRefused, match="--move-to"):
        with guard.admit("review reader", given, lambda: project.roots):
            pass


@pytest.mark.parametrize("verb", ["review provenance", "review agenda", "review digest"])
def test_the_other_reports_file_nothing_for_a_conversation_that_only_reads(
    project, monkeypatch, verb
):
    monkeypatch.chdir(project.root)
    with scope.override(READ), guard.admit(verb, {"draft": DRAFT}, lambda: project.roots):
        assert not guard.files()
