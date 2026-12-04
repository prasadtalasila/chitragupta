import json
import os
import shutil

import pytest

from chitragupta.core.policy import cards, rows, scope
from chitragupta.core.policy.actions import Command
from chitragupta.core.policy.decide import decide
from chitragupta.core.policy.scope import READ, TERMINAL, Scope
from chitragupta.core.refusals import WriteScopeRefused
from tests.conftest import REPO_ROOT, run_python

PY = "python -m chitragupta"
BOUND = "content/drafts/rag/survey.md"
SCOPES = [READ, Scope(BOUND), TERMINAL]
TIER_3 = {row.number for row in rows.ROWS if row.tier == 3}
LINES = {
    1: [f"{PY}.corpus sync", "chitragupta corpus sync", "cg corpus sync", f"{PY} corpus sync"],
    2: [f"{PY}.corpus sync --reparse", "chitragupta corpus sync --rep"],
    3: [f"{PY}.corpus sync --remove-stale", f"{PY}.corpus sync --remove-s"],
    86: [f"{PY}.enrich --stages embed", "chitragupta enrich", f"{PY} enrich --for-draft {BOUND}"],
}
EXTRA = [f"{PY}.sync"]
WRAPPERS = ["{}", "cd x && {}", 'bash -c "{}"', "uv run {}"]
SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
NONCE = "0123456789abcdef"
ENTRIES = {
    1: ["-m", "chitragupta.corpus", "sync"],
    3: ["-m", "chitragupta.corpus", "sync", "--remove-stale"],
    86: ["-m", "chitragupta.enrich", "--stages", "seed-topics"],
}


def _all_lines():
    return [wrap.format(line) for line in sum(LINES.values(), EXTRA) for wrap in WRAPPERS]


def test_every_tier_3_row_has_sample_lines_and_selects_its_row():
    assert set(LINES) == TIER_3 == {1, 2, 3, 86}
    for number in (2, 3):
        row = next(row for row in rows.ROWS if row.number == number)
        assert any(row.flags[0] in line for line in LINES[number])


@pytest.mark.parametrize("scope_", SCOPES, ids=["read", "draft", "terminal"])
@pytest.mark.parametrize("line", _all_lines())
def test_every_tier_3_spelling_is_denied_under_every_scope_with_no_card(layout, scope_, line):
    decision = decide(Command(line), scope_, layout)
    assert (decision.verdict, decision.reason) == ("deny", "always_denied")
    assert decision.message == cards.MESSAGES["always_denied"]
    assert decision.card is None and decision.grant is None and decision.bind is None


@pytest.mark.parametrize("number", sorted(ENTRIES))
def test_a_one_shot_entry_for_the_same_words_is_refused_by_the_guard(tmp_path, number):
    project = tmp_path / "sample"
    shutil.copytree(SAMPLE, project)
    scope_file = tmp_path / "scope"
    scope_file.write_text(f"read\nonce {NONCE} {json.dumps(ENTRIES[number])}\n", encoding="utf-8")
    env = {**os.environ, scope.VARIABLE: str(scope_file), "CHITRAGUPTA_PROJECT": str(project)}
    ran = run_python(*ENTRIES[number], cwd=project, env=env)
    assert ran.returncode == WriteScopeRefused.exit_code, ran.stderr
    assert "is a person's to run, never an agent's" in ran.stderr
    assert not (project / "content" / "pipeline.lock.db").exists()
    assert not list(tmp_path.glob("scope.used-*"))
