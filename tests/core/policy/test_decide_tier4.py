import pytest

from chitragupta.core.policy import cards, rows
from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, TERMINAL, Scope
from chitragupta.core.policy.several import decide_all

PY = "python -m chitragupta"
BOUND = "content/drafts/rag/survey.md"
OTHER = "content/drafts/agents/chapter.md"
BOOK = "content/drafts/twin-basics"
SCOPES = [READ, Scope(BOUND)]
TIER_4 = {row.number for row in rows.ROWS if row.tier == 4}
THEIRS = {100, 101, 103, 106, 113, 114}
OURS = TIER_4 - THEIRS
LINES = {
    11: f"{PY}.draft dossier init {{d}} --genre survey",
    12: f"{PY}.draft dossier init {{d}} --genre survey --outline",
    14: f"{PY}.draft dossier mark-revision {{d}}",
    15: f"{PY}.draft dossier apply-renames {{d}}",
    16: f"{PY}.draft dossier snapshot {{d}} --label before",
    18: f"{PY}.draft dossier stamp {{d}}",
    22: f"{PY}.draft dossier prune {{d}} --apply",
    25: f"{PY}.draft dossier set-language {{d}} en-GB",
    27: f"{PY}.draft dossier acronyms-suggest {{d}} --apply",
    32: f"{PY}.draft dossier restore drafts-rag.tar.gz --force",
    34: f"{PY}.draft retrieve search drift --log {{d}}",
    36: f"{PY}.draft retrieve evidence drift --citekey sample_dt_sync_2023 --log {{d}}",
    37: f"{PY}.draft references {{d}}",
    41: f"{PY}.draft spec init {BOOK}",
    43: f"{PY}.draft spec sign {BOOK} --by Ada",
    47: f"{PY}.draft spec seed {BOOK} --genre survey",
    49: f"{PY}.draft unit accept {BOOK} ch-staleness --source sample_dt_sync_2023",
    56: f"{PY}.draft tldr write sample_dt_sync_2023",
    83: f"{PY}.review agenda {{d}} --accept a1",
    91: f"{PY}.figure sync {{f}}/flow.tex",
    93: f"{PY}.figure new {{f}} flow --layout pipeline",
    98: f"{PY}.draft dossier skeleton {{d}}",
    109: f"{PY}.draft tokens mark {{d}} --skill draft-reviser",
    112: f"{PY}.draft dossier rollback {{d}} 001-before --force",
    115: f"{PY}.draft style fix {{d}} 3fa9c21",
    116: f"{PY}.draft style dismiss {{d}} 3fa9c21.a7b2 --reason quoted",
    117: f"{PY}.draft style restore {{d}} 3fa9c21.a7b2",
    119: f"{PY}.draft carry {{d}} {OTHER} --section Intro --apply",
    120: f"{PY}.draft carry {{d}} {OTHER} --section Intro --apply --move",
    123: f"{PY}.review agenda {{d}} --unaccept a1",
    126: f"{PY}.review coverage {{d}} --reject sample_dt_sync_2023",
    127: f"{PY}.review coverage {{d}} --unreject sample_dt_sync_2023",
    129: f"{PY}.draft carry {{d}} {OTHER} --section Intro --apply --add-to-spec",
    130: f"{PY}.draft spec write {BOOK}",
    131: f"{PY}.draft unit accept-many {BOOK} ch-one ch-two",
    136: f"{PY}.review feedback {{d}} --json",
    154: f"{PY}.draft dossier points {{d}} --settle 3fa9c21a same",
    155: f"{PY}.draft dossier stage {{d}} expanding",
    156: f"{PY}.draft dossier init {{d}} --genre survey --skeleton",
    158: f"{PY}.draft dossier rename-heading {{d}} --from Old --to New --apply",
    169: f"{PY}.profile card copy ece my-ece",
    170: f"{PY}.profile card knows my-ece broker",
    171: f"{PY}.profile card delete my-ece",
    173: f"{PY}.review reader {{d}} --card ece --move-to my-ece",
    160: f"{PY}.draft dossier drop-pick {{d}} --heading Gaps --citekey sample_dt_sync_2023"
    " --digest 0a1b2c3d4e5f --apply",
    137: f"{PY}.draft dossier declare-author {{d}} --author agents",
    139: f"{PY}.draft query run twins --save",
    142: f"{PY}.draft query summary 20261223-twins-0a1b2c",
    143: f"{PY}.draft query delete 20261223-twins-0a1b2c",
    147: f"{PY}.draft actions save Mine --instruction Words",
    148: f"{PY}.draft actions delete Mine",
    150: f"{PY}.draft preferences accept p7adf710",
    151: f"{PY}.draft preferences decline p7adf710",
    152: f"{PY}.draft preferences remove p7adf710",
    145: f"{PY}.draft query send 20261223-twins-0a1b2c --draft {{d}} --heading Gaps --apply",
}
BOUND_ROWS = {11, 12, 14, 15, 16, 18, 22, 37, 91, 93, 109, 115, 116, 117, 136, 154, 155, 156}
LOGGED = {34, 36}
HUMAN = {
    25,
    27,
    32,
    41,
    47,
    83,
    112,
    119,
    120,
    123,
    126,
    127,
    129,
    130,
    139,
    142,
    143,
    145,
    147,
    148,
    150,
    151,
    152,
    158,
    160,
    169,
    170,
    171,
    173,
}
SIGN_OFF = {43, 49}
SKELETON = [
    f"{PY}.draft dossier skeleton {BOUND}",
    f"chitragupta draft dossier skeleton {BOUND}",
    f"cg draft dossier skeleton {BOUND}",
    f"{PY} draft dossier skeleton {BOUND}",
    f"cd x && {PY}.draft dossier skeleton {BOUND}",
    f'bash -c "{PY}.draft dossier skeleton {BOUND}"',
    f"uv run {PY}.draft dossier skeleton {BOUND}",
]
DECLARE = "draft dossier declare-author"
DECLARE_LINES = [
    f"{PY}.{DECLARE} {BOUND} --author agents",
    f"chitragupta {DECLARE} {BOUND} --author agents --at 003",
    f"cg {DECLARE} {BOUND} --author ben --unrecorded",
    f"{PY} {DECLARE} {BOUND} --author agents",
    f"cd x && {PY}.{DECLARE} {BOUND} --author agents",
    f'bash -c "{PY}.{DECLARE} {BOUND} --author agents"',
    f"uv run {PY}.{DECLARE} {BOUND} --author agents",
    f"cg draft --json dossier declare-author {BOUND} --author agents",
]
GRANTS = [("command", "python", "-m", "chitragupta.draft", "dossier", "skeleton")]


def _line(number, draft=BOUND):
    figures = draft.rsplit("/", 1)[0] + "/figures"
    return LINES[number].format(d=draft, f=figures)


def _decided(layout, number, scope, draft=BOUND):
    return decide(Command(_line(number, draft)), scope, layout)


def test_every_tier_4_row_of_this_issue_has_a_sample_line():
    assert set(LINES) == OURS
    assert len(OURS) == 55
    assert BOUND_ROWS | LOGGED | HUMAN | SIGN_OFF | {56, 98, 131, 137} == OURS


@pytest.mark.parametrize("number", sorted(OURS - {98, 131, 137}))
def test_every_tier_4_row_but_the_generator_asks_under_read(layout, number):
    assert _decided(layout, number, READ).verdict == "ask"


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
def test_a_figure_sync_without_check_is_its_write_and_asks_off_the_bound_draft(layout, scope):
    decision = _decided(layout, 91, scope, OTHER)
    assert (decision.verdict, decision.reason, decision.row) == ("ask", "outside_scope", 91)


@pytest.mark.parametrize("number", sorted(BOUND_ROWS))
def test_the_draft_scopes_rows_run_without_a_card_on_the_bound_draft(layout, number):
    decision = _decided(layout, number, Scope(BOUND))
    assert (decision.verdict, decision.reason, decision.card) == ("allow", "listed", None)


@pytest.mark.parametrize("number", sorted(BOUND_ROWS - {91, 93}))
def test_the_same_rows_on_another_draft_ask_to_bind_it(layout, number):
    decision = _decided(layout, number, Scope(BOUND), OTHER)
    assert (decision.verdict, decision.reason, decision.bind) == ("ask", "other_draft", OTHER)


def test_a_new_figure_in_another_drafts_figures_asks(layout):
    assert _decided(layout, 93, Scope(BOUND), OTHER).verdict == "ask"


@pytest.mark.parametrize("number", sorted(LOGGED))
def test_a_logged_search_is_the_draft_scopes_and_the_guard_places_its_log(layout, number):
    assert _decided(layout, number, Scope(BOUND)).verdict == "allow"


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize("number", sorted(HUMAN))
def test_the_human_rows_ask_every_time_with_no_grant(layout, scope, number):
    decision = _decided(layout, number, scope)
    assert (decision.verdict, decision.reason, decision.grant) == ("ask", "every_time", None)


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize("number", sorted(SIGN_OFF))
def test_a_sign_off_asks_with_its_own_reason_and_no_grant_to_hold(layout, scope, number):
    decision = _decided(layout, number, scope)
    assert (decision.verdict, decision.reason, decision.grant) == ("ask", "sign_off", None)
    assert cards.answers(decision.grants) == ("once", "deny")


@pytest.mark.parametrize("scope", [READ, Scope(BOUND), TERMINAL], ids=["read", "draft", "terminal"])
@pytest.mark.parametrize("line", SKELETON)
def test_the_outline_generator_is_denied_in_every_spelling_and_scope(layout, scope, line):
    decision = decide(Command(line), scope, layout)
    assert (decision.verdict, decision.reason) == ("deny", "always_denied")
    assert decision.card is None and decision.grant is None and decision.bind is None


@pytest.mark.parametrize("scope", [READ, Scope(BOUND), TERMINAL], ids=["read", "draft", "terminal"])
@pytest.mark.parametrize("line", DECLARE_LINES)
def test_a_declared_author_is_denied_in_every_spelling_and_scope(layout, scope, line):
    decision = decide(Command(line), scope, layout)
    assert (decision.verdict, decision.reason) == ("deny", "always_denied")
    assert decision.card is None and decision.grant is None and decision.bind is None


def test_row_136_is_tier_4_and_always_denied_and_runs_no_entry():
    row = rows.BY_NUMBER[137]
    assert (row.verb, row.tier, row.always_denied, row.entry) == (DECLARE, 4, True, None)


@pytest.mark.parametrize("scope", [READ, Scope(BOUND), TERMINAL], ids=["read", "draft", "terminal"])
def test_bulk_accept_is_denied_to_an_agent_in_every_scope(layout, scope):
    decision = _decided(layout, 131, scope)
    assert (decision.verdict, decision.reason) == ("deny", "always_denied")
    assert decision.card is None and decision.grant is None


def test_row_131_is_tier_4_and_always_denied_and_runs_no_entry():
    row = rows.BY_NUMBER[131]
    assert (row.verb, row.tier, row.always_denied, row.entry) == (
        "draft unit accept-many",
        4,
        True,
        None,
    )


def test_row_98_is_tier_4_and_always_denied_and_runs_no_entry():
    row = rows.BY_NUMBER[98]
    assert (row.number, row.verb, row.tier) == (98, "draft dossier skeleton", 4)
    assert row.always_denied and row.entry is None
    assert GRANTS[0][3:] not in rows.ENTRIES


CARRY = f"{PY}.draft carry {BOUND} {OTHER}"


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize("tail", ["--section Intro --move", "--move --section Intro"])
def test_a_move_dry_run_is_the_read_row(layout, scope, tail):
    decision = decide(Command(f"{CARRY} {tail}"), scope, layout)
    assert (decision.verdict, decision.row) == ("allow", 118)


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize(
    "tail",
    [
        "--section Intro --apply",
        "--section Intro --apply --move",
        "--section Intro --move --apply",
        "--section Intro --appl",
        "--section Intro --ap --move",
        "--section=Intro --apply --mov",
        "--section Intro -- --apply",
    ],
)
def test_any_apply_asks_every_time(layout, scope, tail):
    decision = decide(Command(f"{CARRY} {tail}"), scope, layout)
    assert (decision.verdict, decision.reason, decision.grant) == ("ask", "every_time", None)


GATE = f"{PY}.draft gate {BOUND}"


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize("tail", ["| head -5", f"&& {GATE}"])
def test_a_piped_or_chained_move_dry_run_is_judged_as_the_dry_run(layout, scope, tail):
    decision = decide_all([Command(f"{CARRY} --section Intro --move {tail}")], scope, layout)
    assert (decision.verdict, decision.reason) == ("allow", "listed")


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize("flags", ["--apply", "--apply --move", "--move --apply"])
@pytest.mark.parametrize("tail", ["| head -5", f"&& {GATE}"])
def test_a_piped_or_chained_apply_still_asks(layout, scope, flags, tail):
    line = f"{CARRY} --section Intro {flags} {tail}"
    assert decide_all([Command(line)], scope, layout).verdict == "ask"


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize("tail", ["| head", f"&& {GATE}"])
def test_a_registry_build_of_one_part_still_asks_when_piped_or_chained(layout, scope, tail):
    line = f"{PY}.draft registry build {BOOK} --glossary {tail}"
    assert decide_all([Command(line)], scope, layout).verdict == "ask"
