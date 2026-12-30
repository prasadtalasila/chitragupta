import pytest

from chitragupta.core.policy import binding, cards, draft_paths, rows
from chitragupta.core.policy import decide as policy_decide
from chitragupta.core.policy.actions import Command, ReadFile, WriteFile
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, Scope
from tests.policy_rows import numbers

PY = "python -m chitragupta"
BOUND = "content/drafts/rag/survey.md"
OTHER = "content/drafts/rag/other.md"
TOPIC = "content/drafts/agents/chapter.tex"
SCOPE = Scope(BOUND)
DRAFT_ROWS = [row for row in rows.ROWS if row.draft and row.draft_arg == rows.DRAFT]
FIGURE_ROWS = [row for row in rows.ROWS if row.draft_arg == rows.FIGURES and row.number != 91]


def _shape(decision):
    return decision.verdict, decision.reason


def _line(row, first):
    return " ".join([row.entry, first, *row.flags])


def _spellings(layout, path):
    return [
        path,
        f"./{path}",
        (layout.root / path).as_posix(),
        path.replace("/rag/", "/rag/../rag/"),
    ]


def test_the_draft_rows_are_b4s_rows_whose_first_word_is_the_draft():
    assert {row.number for row in DRAFT_ROWS} == numbers(
        "draft dossier init",
        "draft dossier init --outline",
        "draft dossier mark-revision",
        "draft dossier apply-renames",
        "draft dossier snapshot",
        "draft dossier stamp",
        "draft dossier sections --write",
        "draft dossier prune",
        "draft dossier prune --apply",
        "draft references",
        "draft evidence",
        "draft render",
        "draft diff",
        "draft diff --format",
        "review verbatim scan --write",
        "review coverage --write",
        "review synthesis --write",
        "review figure --write",
        "review uncited --write",
        "review quotation --write",
        "review support --write",
        "review agenda --baseline",
        "review digest --baseline",
        "draft dossier style --from",
        "draft tokens mark",
        "draft style fix",
        "draft style dismiss",
        "draft style restore",
        "review feedback",
        "draft dossier points --settle",
        "draft dossier stage",
        "draft dossier init --skeleton",
    )


def test_the_rows_whose_draft_is_a_flags_value_each_have_that_flag_as_their_one_role():
    flagged = [row for row in rows.ROWS if row.draft and not row.read and row.draft_arg is None]
    assert {row.number for row in flagged} == numbers(
        "draft retrieve search --log", "draft retrieve evidence --log"
    )
    for row in flagged:
        assert [f"--{name}" for name in binding.ROLES[row.number]] == list(row.flags)


@pytest.mark.parametrize("row", DRAFT_ROWS, ids=lambda row: f"row{row.number}")
def test_every_draft_row_allows_for_the_bound_draft_in_every_spelling(layout, row):
    for first in _spellings(layout, BOUND):
        decision = decide(Command(_line(row, first)), SCOPE, layout)
        assert _shape(decision) == ("allow", "listed"), first
        assert decision.bind is None


@pytest.mark.parametrize("row", DRAFT_ROWS, ids=lambda row: f"row{row.number}")
def test_every_draft_row_asks_to_move_to_another_draft_in_every_spelling(layout, row):
    for first in _spellings(layout, OTHER):
        decision = decide(Command(_line(row, first)), SCOPE, layout)
        assert _shape(decision) == ("ask", "other_draft"), first
        assert (decision.bind, decision.grant) == (OTHER, None)
        assert decision.answers == ("once", "draft", "deny")


@pytest.mark.parametrize("row", DRAFT_ROWS, ids=lambda row: f"row{row.number}")
def test_every_draft_row_asks_for_a_first_write_under_read(layout, row):
    decision = decide(Command(_line(row, TOPIC)), READ, layout)
    assert _shape(decision) == ("ask", "first_write")
    assert (decision.bind, decision.grant) == (TOPIC, None)


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.figure sync content/drafts/rag/figures",
        f"{PY}.figure sync content/drafts/rag/figures/flow.tex",
        f"{PY}.figure new content/drafts/rag/figures flow --layout pipeline",
        f"{PY}.figure look content/drafts/rag/figures/flow.tex",
        f"{PY}.figure look ./content/drafts/rag/figures/flow.tex --draft {BOUND}",
    ],
)
def test_a_figure_row_allows_for_the_bound_drafts_figures(layout, line):
    decision = decide(Command(line), SCOPE, layout)
    assert _shape(decision) == ("allow", "listed") and decision.bind is None


@pytest.mark.parametrize("row", FIGURE_ROWS, ids=lambda row: f"row{row.number}")
def test_a_figure_row_for_another_directory_asks_with_no_draft_to_bind(layout, row):
    line = f"{row.entry} content/drafts/x/figures/flow.tex"
    decision = decide(Command(line), SCOPE, layout)
    assert decision.verdict == "ask" and decision.bind is None


@pytest.mark.parametrize("scope", [READ, SCOPE])
@pytest.mark.parametrize("paths", ["content/drafts/x/figures", "", "/etc", "-- --check"])
def test_figure_sync_without_check_asks_outside_the_bound_drafts_figures(layout, scope, paths):
    decision = decide(Command(f"{PY}.figure sync {paths}".rstrip()), scope, layout)
    assert (decision.verdict, decision.row, decision.bind) == ("ask", 91, None)
    if paths == "/etc":
        assert (decision.reason, decision.grant) == ("read_outside", None)
    else:
        assert decision.reason == "outside_scope"
        assert decision.grant == ("command", "python", "-m", "chitragupta.figure", "sync")


@pytest.mark.parametrize("scope", [READ, SCOPE])
@pytest.mark.parametrize("check", ["--check", "--che", "--check content/drafts/x/figures"])
def test_figure_sync_check_stays_a_read(layout, scope, check):
    decision = decide(Command(f"{PY}.figure sync {check}"), scope, layout)
    assert _shape(decision) == ("allow", "listed")


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.draft retrieve search q --log {BOUND}",
        f"{PY}.draft retrieve search q --log ./{BOUND}",
        f"{PY}.draft retrieve search --log {BOUND} q",
        f"{PY}.draft retrieve evidence q --log={BOUND}",
        f"{PY}.draft retrieve evidence q --lo content/dossiers/rag/survey",
    ],
)
def test_a_log_flag_naming_the_bound_draft_allows(layout, line):
    assert _shape(decide(Command(line), SCOPE, layout)) == ("allow", "listed")
    decision = decide(Command(line), READ, layout)
    assert _shape(decision) == ("ask", "write_flag") and decision.bind is None


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.draft retrieve search q --log {OTHER}",
        f"{PY}.draft retrieve evidence q --log={OTHER}",
        f"{PY}.draft retrieve search q --lo {TOPIC}",
        f"{PY}.draft retrieve search q --log {BOUND} --log {OTHER}",
        f"{PY}.draft retrieve search q --log content/dossiers/rag/other",
        f"{PY}.draft retrieve search q --log",
        f"{PY}.draft retrieve search q --log=",
    ],
)
def test_a_log_flag_naming_another_draft_asks(layout, line):
    decision = decide(Command(line), SCOPE, layout)
    assert _shape(decision) == ("ask", "write_flag")
    assert (decision.bind, decision.row) == (None, 36 if "evidence" in line else 34)


UNPLACED = Scope("notes/a.md")


def test_a_draft_scope_whose_paths_do_not_resolve_still_allows_a_read_row(layout):
    assert draft_paths.of(layout.roots, UNPLACED.draft) is None
    for line in (f"{PY}.draft gate {BOUND}", f"{PY}.draft retrieve search q"):
        assert _shape(decide(Command(line), UNPLACED, layout)) == ("allow", "listed")


@pytest.mark.parametrize("number", [10, 33])
def test_a_row_with_no_flag_is_bound_before_the_drafts_paths_are_read(layout, number):
    row = rows.BY_NUMBER[number]
    assert row.draft_arg is None and not row.flags
    call = policy_decide._Call(row.verb, ("python",), ("q",), UNPLACED, layout)
    assert policy_decide._bound(row, call, UNPLACED.draft) is True


def test_a_log_flag_under_a_draft_outside_the_drafts_asks(layout):
    line = f"{PY}.draft retrieve search q --log notes/a.md"
    decision = decide(Command(line), Scope("notes/a.md"), layout)
    assert _shape(decision) == ("ask", "write_flag")


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.review agenda {OTHER} --accept 3",
        f"{PY}.review agenda {OTHER} --baseline b.json --accept 3",
        f"{PY}.review union {OTHER} --write",
        f"{PY}.draft dossier acronyms-suggest {OTHER} --apply",
        f"{PY}.draft dossier set-language {OTHER} en-GB",
    ],
)
@pytest.mark.parametrize("scope", [READ, SCOPE])
def test_a_human_only_mode_on_a_draft_asks_every_time_and_binds_nothing(layout, line, scope):
    decision = decide(Command(line), scope, layout)
    assert _shape(decision) == ("ask", "every_time")
    assert (decision.bind, decision.grant) == (None, None)


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.draft spec sign dt --by Ann",
        f"{PY}.draft unit accept dt sec-1",
        f"{PY}.draft spec seed dt --genre survey",
        f"{PY}.draft registry build dt",
        f"{PY}.draft dossier restore a.tar.gz --force",
        f"{PY}.corpus sync",
        f"{PY}.enrich",
        "curl https://example.org",
        "cat ../state/chitragupta/5f0c2a9e41b7d3a8/open.html",
    ],
)
def test_the_denied_and_human_rows_answer_alike_under_both_scopes(layout, line):
    under_read, under_draft = (decide(Command(line), scope, layout) for scope in (READ, SCOPE))
    assert under_read == under_draft
    assert under_read.bind is None and under_read.verdict != "allow"


@pytest.mark.parametrize(
    "relative",
    [
        BOUND,
        "content/dossiers/rag/survey/steering.md",
        "content/drafts/rag/figures/flow.tex",
        "content/drafts/rag/figures/flow.txt",
    ],
)
def test_a_file_write_to_the_bound_drafts_paths_allows(layout, relative):
    for given in (relative, layout.root / relative):
        decision = decide(WriteFile(str(given)), SCOPE, layout)
        assert _shape(decision) == ("allow", "listed")


@pytest.mark.parametrize(
    "relative",
    [
        "content/dossiers/rag/survey/outline.md",
        "content/dossiers/rag/survey/scope.md",
        "content/dossiers/rag/survey/versions/v1/survey.md",
        "content/dossiers/rag/survey/carries/20261214-101010-abcd.json",
        "content/rendered/rag/survey.pdf",
        "content/review/rag/survey.agenda.md",
        "content/drafts/rag/figures/flow.pdf",
    ],
)
@pytest.mark.parametrize("scope", [READ, SCOPE])
def test_a_file_write_to_the_rest_asks_with_its_path(layout, relative, scope):
    decision = decide(WriteFile(relative), scope, layout)
    assert _shape(decision) == ("ask", "outside_scope")
    assert decision.grant == ("write", str((layout.root / relative).resolve()))
    assert decision.bind is None


def test_a_file_write_to_a_sibling_draft_asks_to_move_with_its_path(layout):
    decision = decide(WriteFile(OTHER), SCOPE, layout)
    assert _shape(decision) == ("ask", "other_draft")
    assert decision.bind == OTHER
    assert decision.grant == ("write", str((layout.root / OTHER).resolve()))
    assert decision.answers == ("once", "draft", "conversation", "deny")


def test_a_file_write_to_a_draft_under_read_asks_for_a_first_write(layout):
    decision = decide(WriteFile(str(layout.root / TOPIC)), READ, layout)
    assert _shape(decision) == ("ask", "first_write")
    assert decision.bind == TOPIC


def test_a_draft_scope_the_layout_cannot_place_allows_no_file_write(layout, tmp_path):
    bound = Scope("content/drafts/x/survey.md")
    try:
        (layout.drafts / "x").symlink_to(tmp_path)
    except OSError:
        pytest.skip("no symbolic link here")
    decision = decide(WriteFile("content/drafts/x/survey.md"), bound, layout)
    assert _shape(decision) == ("ask", "outside_scope")


@pytest.mark.parametrize("action", [ReadFile, WriteFile])
@pytest.mark.parametrize("scope", [READ, SCOPE])
def test_the_runtime_directory_denies_every_file_tool(layout, action, scope):
    runtime = layout.runtime_dir
    for path in (runtime / "open.html", runtime, runtime / "server.json", runtime / "server.lock"):
        assert _shape(decide(action(str(path)), scope, layout)) == ("deny", "scope_file")


@pytest.mark.parametrize("scope", [READ, SCOPE])
def test_a_line_naming_the_runtime_directory_denies(layout, scope):
    runtime = layout.runtime_dir
    for line in (
        f"cat {runtime / 'open.html'}",
        f"cat {runtime.as_posix()}/server.json",
        f"ls {runtime.parent}",
        f"cat {runtime.parent}/*/open.html",
    ):
        assert _shape(decide(Command(line), scope, layout)) == ("deny", "scope_file"), line


def test_a_runtime_directory_of_another_name_is_still_named_by_a_line(layout):
    moved = type(layout)(**{**layout.__dict__, "runtime_dir": layout.root.parent / "run" / "abc"})
    line = f"cat {moved.runtime_dir.as_posix()}/open.html"
    assert _shape(decide(Command(line), READ, moved)) == ("deny", "scope_file")
    found = decide(ReadFile(str(moved.runtime_dir / "x")), READ, moved)
    assert _shape(found) == ("deny", "scope_file")


@pytest.mark.parametrize("scope", [READ, SCOPE])
def test_nothing_under_content_is_the_webapps_any_more(layout, scope):
    (layout.content / ".webapp").mkdir(parents=True)
    for path in ("content/.webapp/server.json", "content/.webapp/open.html"):
        assert _shape(decide(ReadFile(path), scope, layout)) == ("allow", "read_root")
    assert decide(Command("cat content/.webapp/server.json"), scope, layout).reason != "scope_file"


def _bound_cases(layout):
    commands = [
        Command(_line(row, first))
        for row in DRAFT_ROWS
        for first in (BOUND, OTHER, TOPIC, "notes/x.md")
    ]
    flagged = [
        Command(f"{PY}.review agenda {OTHER} --baseline b.json --accept 3"),
        Command(f"{PY}.review coverage {OTHER} --wri"),
        Command(f"{PY}.draft dossier prune {OTHER} --apply --citekeys k"),
        Command(f"{PY}.draft render {OTHER} --format pdf --output-dir x"),
    ]
    writes = [WriteFile(path) for path in (BOUND, OTHER, TOPIC, "content/notes.md")]
    return [*commands, *flagged, *writes]


@pytest.mark.parametrize("scope", [READ, SCOPE, Scope(TOPIC)])
def test_a_decision_that_offers_a_draft_would_allow_under_it(layout, scope):
    offered = 0
    for action in _bound_cases(layout):
        decision = decide(action, scope, layout)
        if decision.bind is None:
            continue
        offered += 1
        assert decision.verdict == "ask"
        assert decide(action, Scope(decision.bind), layout).verdict == "allow", action
    assert offered


def test_the_card_names_the_draft_to_bind_and_the_one_left(layout):
    first = decide(WriteFile(TOPIC), READ, layout)
    assert first.card == cards.why("first_write", TOPIC, None)
    assert f"First write to `{TOPIC}`" in first.card
    other = decide(WriteFile(OTHER), SCOPE, layout)
    assert f"Outside the bound draft, `{BOUND}`" in other.card
    assert f"moves the conversation to `{OTHER}`" in other.card


ESCAPING = [
    f"{PY}.draft dossier init {TOPIC} {OTHER}",
    f"{PY}.draft dossier init {TOPIC} papers/x",
    f"{PY}.draft render {TOPIC} --output-dir ../x",
    f"{PY}.draft render {TOPIC} --out ../x",
    f"{PY}.draft render {TOPIC} --ou papers/x",
    f"{PY}.draft render {TOPIC} --output-dir=content/rendered",
    f"{PY}.draft render {TOPIC} -o../x",
    f"{PY}.draft dossier init {TOPIC} --ou ../outline.md",
    f"{PY}.review coverage {TOPIC} --wri papers/x",
    f"{PY}.review coverage {TOPIC} --wri {OTHER}",
    f"{PY}.draft render {TOPIC} --output-dir ~/x",
    f"{PY}.draft render {TOPIC} --output-dir $HOME",
    f"{PY}.draft render {TOPIC} --output-dir x",
    f"{PY}.draft render {TOPIC} -o x",
    f"{PY}.draft dossier snapshot {TOPIC} --label ../x",
]


@pytest.mark.parametrize("line", ESCAPING)
@pytest.mark.parametrize("scope", [READ, SCOPE])
def test_a_command_writing_beyond_the_draft_it_names_is_offered_no_bind(layout, line, scope):
    decision = decide(Command(line), scope, layout)
    assert decision.bind is None, line
    assert "draft" not in decision.answers


@pytest.mark.parametrize(
    "line",
    [
        f"{PY}.draft render {TOPIC}",
        f"{PY}.draft render {TOPIC} --output-dir content/rendered/agents",
        f"{PY}.draft dossier init {TOPIC} --outline content/dossiers/agents/chapter/outline.md",
        f"{PY}.review coverage {TOPIC} --write",
        f"{PY}.draft dossier snapshot {TOPIC}",
        f"{PY}.draft dossier snapshot {TOPIC} --label probe",
        f"{PY}.draft dossier snapshot {TOPIC} --label=probe",
    ],
)
def test_a_command_kept_to_the_draft_it_names_is_offered_the_bind(layout, line):
    decision = decide(Command(line), READ, layout)
    assert decision.bind == TOPIC, line
    assert "draft" in decision.answers
    assert decide(Command(line), Scope(TOPIC), layout).verdict == "allow"
