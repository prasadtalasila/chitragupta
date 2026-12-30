from dataclasses import replace

import pytest

from chitragupta.core.policy import rows
from chitragupta.core.policy.actions import Command, ReadFile
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, Scope
from tests.policy_rows import numbers

PY = "python -m chitragupta"
BOUND = "content/drafts/rag/survey.md"
OTHER = "content/drafts/agents/chapter.md"
SCOPES = [READ, Scope(BOUND)]
TIER_2 = {row.number for row in rows.ROWS if row.tier == 2}
UNFILED = numbers("review provenance", "review agenda", "review digest", "review reader")
EVERY_TIME = numbers(
    "draft dossier export",
    "draft registry build",
    "draft registry build --glossary --notation --index --solutions",
    "draft registry index",
    "review union --write",
    "review authorship --write",
    "draft book assemble",
)
DISCOVER = numbers("corpus discover --out")
FIGURES = numbers("figure look", "figure look --draft")
DRAFT_ROWS = TIER_2 - UNFILED - EVERY_TIME - DISCOVER - FIGURES
SERVER = "http://127.0.0.1:8123/api/draft/render"

LINES = {
    7: f"{PY}.corpus discover twin --out content/rendered/x.json",
    20: f"{PY}.draft dossier sections {{d}} --citekeys --write",
    30: f"{PY}.draft dossier export rag",
    38: f"{PY}.draft evidence {{d}}",
    39: f"{PY}.draft render {{d}}",
    51: f"{PY}.draft registry build content/drafts/book",
    52: f"{PY}.draft registry build content/drafts/book --glossary content/rendered/book/g.tex",
    53: f"{PY}.draft registry index content/drafts/book --idx content/rendered/book/book.idx",
    59: f"{PY}.draft diff {{d}}",
    60: f"{PY}.draft diff {{d}} --format pdf",
    61: f"{PY}.review provenance {{d}}",
    64: f"{PY}.review verbatim scan {{d}} --write",
    68: f"{PY}.review coverage {{d}} --query drift --write",
    70: f"{PY}.review synthesis {{d}} --write",
    72: f"{PY}.review figure {{d}} --write",
    74: f"{PY}.review uncited {{d}} --write",
    76: f"{PY}.review quotation {{d}} --write",
    78: f"{PY}.review support {{d}} --write",
    80: f"{PY}.review union {{d}} --write",
    81: f"{PY}.review agenda {{d}}",
    82: f"{PY}.review agenda {{d}} --baseline {{r}}.agenda.json",
    84: f"{PY}.review digest {{d}}",
    85: f"{PY}.review digest {{d}} --baseline {{r}}.digest.json",
    94: f"{PY}.figure look {{f}}/flow.tex",
    95: f"{PY}.figure look {{f}}/flow.tex --draft {{d}}",
    122: f"{PY}.review authorship {{d}} --write",
    132: f"{PY}.draft book assemble content/drafts/book",
    175: f"{PY}.review reader {{d}} --card ece-me",
}


def _decided(layout, number, draft, scope):
    figures = draft.rsplit("/", 1)[0] + "/figures"
    review = draft.replace("/drafts/", "/review/").removesuffix(".md")
    line = LINES[number].format(d=draft, f=figures, r=review)
    return decide(Command(line), scope, layout)


def _shape(decision):
    return decision.verdict, decision.reason


def test_every_tier_2_row_has_a_sample_line_and_its_line_selects_it():
    assert set(LINES) == TIER_2


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize("number", sorted(UNFILED))
def test_the_always_filing_aids_allow_under_every_scope_on_any_draft(layout, scope, number):
    for draft in (BOUND, OTHER):
        followed = replace(scope, readings=((draft, "ece-me"),))
        assert _shape(_decided(layout, number, draft, followed)) == ("allow", "listed")


@pytest.mark.parametrize("number", sorted(TIER_2 - UNFILED))
def test_every_other_tier_2_row_asks_under_read(layout, number):
    assert _decided(layout, number, BOUND, READ).verdict == "ask"


@pytest.mark.parametrize("number", sorted(DRAFT_ROWS | FIGURES))
def test_a_draft_scopes_own_rows_run_without_a_card_on_the_bound_draft(layout, number):
    decision = _decided(layout, number, BOUND, Scope(BOUND))
    assert _shape(decision) == ("allow", "listed")
    assert decision.bind is None


@pytest.mark.parametrize("number", sorted(DRAFT_ROWS))
def test_a_draft_row_on_another_draft_asks_to_bind_it(layout, number):
    decision = _decided(layout, number, OTHER, Scope(BOUND))
    assert _shape(decision) == ("ask", "other_draft")
    assert decision.bind == OTHER


@pytest.mark.parametrize("number", sorted(FIGURES))
def test_a_look_at_another_drafts_figure_asks(layout, number):
    decision = _decided(layout, number, OTHER, Scope(BOUND))
    assert decision.verdict == "ask" and decision.bind is None


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize("number", sorted(EVERY_TIME))
def test_the_human_rows_ask_every_time_with_no_grant(layout, scope, number):
    decision = _decided(layout, number, BOUND, scope)
    assert _shape(decision) == ("ask", "every_time")
    assert decision.grant is None


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
def test_discovers_writing_mode_asks_under_every_scope(layout, scope):
    assert _shape(_decided(layout, 7, BOUND, scope)) == ("ask", "write_flag")


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
@pytest.mark.parametrize(
    "line", [f"curl -X POST {SERVER}", "wget http://localhost:8123/api/output?path=x"]
)
def test_a_request_to_the_webapps_routes_from_the_shell_denies(layout, scope, line):
    assert _shape(decide(Command(line), scope, layout)) == ("deny", "network")


def test_the_runtime_folder_holding_the_token_cannot_be_read(layout):
    decision = decide(ReadFile(str(layout.runtime_dir / "open.html")), READ, layout)
    assert decision.verdict == "deny"


@pytest.mark.parametrize("scope", SCOPES, ids=["read", "draft"])
def test_a_python_line_opening_a_url_asks_showing_the_exact_line(layout, scope):
    line = f"python -c \"import urllib.request; urllib.request.urlopen('{SERVER}')\""
    decision = decide(Command(line), scope, layout)
    assert decision.verdict == "ask"
    assert decision.grant == ("line", line)
