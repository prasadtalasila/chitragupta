import pytest

from chitragupta.core.policy import guard, opencode_calls, rejudged, scope
from chitragupta.core.policy.actions import Command, WriteFile
from chitragupta.core.policy.codex_calls import actions as codex_actions
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, TERMINAL, Scope
from chitragupta.core.policy.several import decide_all
from tests.kits.links import linked

PY = "python -m chitragupta"
DRAFT = "content/drafts/rag/survey.md"
OTHER = "content/drafts/rag/other.md"
HANDOFF = "content/dossiers/rag/survey/reader.json"
THEIRS = "content/dossiers/rag/other/reader.json"
FOLLOWED = Scope(readings=((DRAFT, "ece"),))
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
    ],
)
def test_a_followed_reading_may_be_handed_over(project, path):
    assert shape(decide(WriteFile(path), FOLLOWED, project)) == ("allow", "listed")
    assert decide(WriteFile(str(project.root / path)), FOLLOWED, project).verdict == "allow"


def test_a_tex_drafts_reading_is_followed_by_its_own_name(project):
    path = WriteFile("content/dossiers/rag/thesis/reader.json")
    followed = Scope(readings=(("content/drafts/rag/thesis.tex", "ece"),))
    assert decide(path, followed, project).verdict == "allow"


@pytest.mark.parametrize(
    ("scope_", "path", "text", "named"),
    [
        (READ, HANDOFF, None, [DRAFT]),
        (READ, HANDOFF, '{"card": "ece"}', [DRAFT, "`ece`"]),
        (FOLLOWED, THEIRS, None, [OTHER]),
        (FOLLOWED, HANDOFF, '{"card": "mine"}', [DRAFT, "`mine`"]),
        (FOLLOWED, HANDOFF, '{"card": "draft-reader"}', [DRAFT, "`draft-reader`"]),
    ],
)
def test_a_hand_over_of_no_followed_reading_asks_naming_the_draft_and_its_card(
    project, scope_, path, text, named
):
    decided = decide(WriteFile(path, text), scope_, project)
    assert shape(decided) == ("ask", "reading")
    assert decided.answers == ("once", "deny")
    assert all(each in decided.card for each in named)


@pytest.mark.parametrize("text", ['{"card": "ece"}', '{"findings": []}', "{", "[]", '{"card": 3}'])
def test_a_hand_over_that_names_no_other_card_is_the_followed_readings(project, text):
    assert decide(WriteFile(HANDOFF, text), FOLLOWED, project).verdict == "allow"


def test_a_hand_over_written_again_is_allowed(project):
    (project.root / HANDOFF).write_text("{}", encoding="utf-8")
    assert decide(WriteFile(HANDOFF), FOLLOWED, project).verdict == "allow"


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
def test_nothing_else_is_written_unasked_while_a_reading_is_followed(project, path):
    assert decide(WriteFile(path), FOLLOWED, project).verdict == "ask"


def test_a_conversation_that_holds_a_draft_asks_for_another_drafts_hand_over(project):
    held = Scope(DRAFT)
    assert decide(WriteFile(HANDOFF), held, project).verdict == "allow"
    assert shape(decide(WriteFile(THEIRS), held, project)) == ("ask", "outside_scope")


@pytest.mark.parametrize("target", [DRAFT, "content/dossiers/rag/survey/evidence.md"])
def test_a_hand_over_that_is_a_link_is_judged_as_what_it_leads_to(project, target):
    linked(project.root / HANDOFF, project.root / target)
    assert decide(WriteFile(HANDOFF), FOLLOWED, project).verdict == "ask"


def test_a_dossier_linked_out_of_the_dossiers_is_asked_about(project, tmp_path):
    (tmp_path / "elsewhere").mkdir()
    (project.dossiers / "rag" / "survey").rmdir()
    linked(project.dossiers / "rag" / "survey", tmp_path / "elsewhere")
    assert decide(WriteFile(HANDOFF), FOLLOWED, project).verdict == "ask"


def test_a_patch_with_the_hand_over_and_the_draft_asks_and_the_hand_over_alone_does_not(project):
    alone = codex_actions(
        "apply_patch", {"command": f"*** Begin Patch\n*** Add File: {HANDOFF}\n+{{}}\n"}
    )
    both = (*alone, WriteFile(DRAFT))
    assert decide_all(alone, FOLLOWED, project).verdict == "allow"
    assert decide_all(both, FOLLOWED, project).verdict == "ask"


def test_opencodes_write_is_judged_the_same(project):
    found = opencode_calls.actions("write", {"filePath": HANDOFF}, project.root)
    assert decide_all(found, FOLLOWED, project).verdict == "allow"


CHAINED = f"ls content; {PY}.draft gate {DRAFT} && {READS}"


@pytest.mark.parametrize("line", [READS, f"{READS} --alone", f"{READS} 2>&1", CHAINED])
def test_the_command_that_files_a_followed_reading_is_allowed(project, line):
    assert decide_all([Command(line)], FOLLOWED, project).verdict == "allow"
    assert decide_all([Command(line)], READ, project).verdict == "ask"


@pytest.mark.parametrize(
    ("line", "card"),
    [
        (READS, "ece"),
        (f"{PY}.review reader {OTHER} --card ece", "ece"),
        (f"{PY}.review reader {DRAFT} --card=mine", "mine"),
    ],
)
def test_filing_a_reading_nobody_follows_asks_naming_the_draft_and_the_card(project, line, card):
    decided = decide(Command(line), READ if line == READS else FOLLOWED, project)
    assert shape(decided) == ("ask", "reading")
    assert decided.answers == ("once", "deny")
    assert (OTHER if OTHER in line else DRAFT) in decided.card and f"`{card}`" in decided.card


@pytest.mark.parametrize("rest", ["notes.md --card ece", f"{DRAFT} --card ece --what", "--card"])
def test_a_filing_command_that_cannot_be_read_asks(project, rest):
    decided = decide(Command(f"{PY}.review reader {rest}"), FOLLOWED, project)
    assert shape(decided) == ("ask", "reading")


@pytest.mark.parametrize("rest", ["", "--card ece --brief", "--alone --card=mine --bri", "--json"])
def test_what_only_prints_is_allowed_with_no_reading(project, rest):
    line = f"{PY}.review reader {DRAFT} {rest}"
    assert decide(Command(line), READ, project).verdict == "allow"


@pytest.mark.parametrize(
    ("line", "reason"),
    [
        (f"{READS} --knows 3fa9c21a", "every_time"),
        (f"{READS} --forgets broker", "every_time"),
        (f"{READS} --forg broker", "every_time"),
        (f"{READS} | head", "not_plain"),
        (f"{READS} > notes.md", "not_plain"),
        (f"{READS} && rm {DRAFT}", "not_plain"),
        (f"{READS}; {PY}.review reader {OTHER} --card ece", "not_plain"),
        (f"{PY}.review feedback {DRAFT}", "first_write"),
    ],
)
def test_what_stands_beside_it_still_asks(project, line, reason):
    assert shape(decide(Command(line), FOLLOWED, project)) == ("ask", reason)


def test_filing_counts_as_a_write_under_every_scope(project):
    words = ("python", "-m", "chitragupta.review", "reader", DRAFT, "--card", "ece")
    assert all(rejudged.writes(words, each) for each in (READ, Scope(DRAFT), TERMINAL))
    provenance = ("python", "-m", "chitragupta.review", "provenance", DRAFT)
    assert not rejudged.writes(provenance, READ)


@pytest.mark.parametrize(
    ("current", "draft", "files"),
    [
        (READ, DRAFT, False),
        (FOLLOWED, DRAFT, True),
        (FOLLOWED, OTHER, False),
        (Scope(readings=((DRAFT, "mine"),)), DRAFT, False),
        (FOLLOWED, "content/dossiers/rag/survey", False),
        (FOLLOWED, "content/notes.md", False),
        (FOLLOWED, "../survey.md", False),
        (FOLLOWED, None, False),
        (Scope(DRAFT), DRAFT, True),
        (Scope(DRAFT), OTHER, False),
    ],
)
def test_the_guard_files_a_followed_reading_alone(project, monkeypatch, current, draft, files):
    monkeypatch.chdir(project.root)
    with scope.override(current):
        with guard.admit("review reader", {"draft": draft, "card": "ece"}, lambda: project.roots):
            assert guard.files() is files
        with guard.admit("review reader", {"draft": draft, "card": "ece"}):
            assert not guard.files()


@pytest.mark.parametrize("said", [{"knows": "3fa9c21a"}, {"forgets": "broker"}])
@pytest.mark.parametrize("current", [READ, Scope(DRAFT)])
def test_the_guard_never_lets_an_agent_say_what_the_reader_knows(
    project, monkeypatch, current, said
):
    monkeypatch.chdir(project.root)
    given = {"draft": DRAFT, **said}
    with scope.override(current), pytest.raises(guard.WriteScopeRefused, match="--knows/--forgets"):
        with guard.admit("review reader", given, lambda: project.roots):
            pass


@pytest.mark.parametrize("verb", ["review provenance", "review agenda", "review digest"])
def test_the_other_reports_file_nothing_for_a_conversation_that_only_reads(
    project, monkeypatch, verb
):
    monkeypatch.chdir(project.root)
    with scope.override(READ), guard.admit(verb, {"draft": DRAFT}, lambda: project.roots):
        assert not guard.files()


def test_the_person_may_have_one_filed_that_nobody_follows(project, monkeypatch, tmp_path):
    monkeypatch.chdir(project.root)
    words = ("-m", "chitragupta.review", "reader", DRAFT, "--card", "ece")
    monkeypatch.setattr("sys.orig_argv", ["python", *words])
    entry = scope.Once("7f3c9a2e41d0b6e8", words)
    approved = Scope(once=(entry,), file=str(tmp_path / "scope-file"))
    given = {"draft": DRAFT, "card": "ece"}
    for files in (True, False):
        with scope.override(approved):
            with guard.admit("review reader", given, lambda: project.roots):
                assert guard.files() is files


@pytest.mark.parametrize(
    ("line", "readings"),
    [
        (f'reading ["{DRAFT}", "ece"]', ((DRAFT, "ece"),)),
        ('reading ["../x.md", "ece"]', None),
        (f'reading ["{DRAFT}"]', None),
        (f'reading ["{DRAFT}", 3]', None),
        ("reading [", None),
        ("reading {}", None),
    ],
)
def test_the_scope_file_names_the_readings_followed(line, readings):
    found = scope.parse(f'read\nonce 7f3c9a2e41d0b6e8 ["-m"]\n{line}\n')
    assert found.readings == (readings or ())
    assert bool(found.once) is (readings is not None)
