import json
import os
import shutil

import pytest

from chitragupta.core.policy import scope
from chitragupta.core.refusals import WriteScopeRefused
from tests.conftest import REPO_ROOT, run_python

SAMPLE = REPO_ROOT / "docs" / "examples" / "sample-project"
NONCE = "0123456789abcdef"
SURVEY = "content/drafts/dt-overview/survey.md"
SKELETON = ["-m", "chitragupta.draft", "dossier", "skeleton", SURVEY]
OUTLINE = "content/dossiers/dt-overview/survey/outline.md"


@pytest.fixture
def project(tmp_path):
    found = tmp_path / "sample"
    shutil.copytree(SAMPLE, found)
    return found


def _run(project, tmp_path, argv, *lines):
    scope_file = tmp_path / "scope"
    scope_file.write_text("\n".join(lines) + "\n", encoding="utf-8")
    env = {**os.environ, scope.VARIABLE: str(scope_file), "CHITRAGUPTA_PROJECT": str(project)}
    return run_python(*argv, cwd=project, env=env)


@pytest.mark.parametrize(
    "lines",
    [
        ["read"],
        [f"draft:{SURVEY}"],
        ["read", f"once {NONCE} {json.dumps(SKELETON)}"],
        [f"draft:{SURVEY}", f"once {NONCE} {json.dumps(SKELETON)}"],
    ],
    ids=["read", "draft", "read-once", "draft-once"],
)
def test_the_outline_generator_is_refused_under_every_scope_even_with_a_one_shot_entry(
    project, tmp_path, lines
):
    ran = _run(project, tmp_path, SKELETON, *lines)
    assert ran.returncode == WriteScopeRefused.exit_code, ran.stderr
    assert "is a person's to run, never an agent's" in ran.stderr
    assert not (project / OUTLINE).exists()
    assert not list(tmp_path.glob("scope.used-*"))


def test_a_person_with_no_scope_writes_it(project):
    ran = run_python(*SKELETON, cwd=project)
    assert ran.returncode == 0, ran.stderr
    assert (project / OUTLINE).is_file()


BOOK = "content/drafts/twin-basics"
UNIT_DRAFT = "content/drafts/twin-basics/ch-staleness.md"
SIGNOFF = "content/specs/twin-basics/signoff.md"
RECORD = "content/specs/twin-basics/units/ch-staleness.json"
SIGN = ["-m", "chitragupta.draft", "spec", "sign", BOOK, "--by", "Ada"]
ACCEPT = ["-m", "chitragupta.draft", "unit", "accept", BOOK, "ch-staleness"]


@pytest.mark.parametrize(
    "argv, written", [(SIGN, SIGNOFF), (ACCEPT, RECORD)], ids=["sign", "accept"]
)
@pytest.mark.parametrize("lines", [["read"], [f"draft:{UNIT_DRAFT}"]], ids=["read", "draft"])
def test_a_sign_off_is_refused_by_the_guard_under_read_and_the_bound_draft(
    project, tmp_path, argv, written, lines
):
    (project / written).unlink()
    ran = _run(project, tmp_path, argv, *lines)
    assert ran.returncode == WriteScopeRefused.exit_code, ran.stderr
    assert not (project / written).exists()


def test_a_one_shot_entry_for_exactly_that_line_signs_once(project, tmp_path):
    (project / SIGNOFF).unlink()
    entry = f"once {NONCE} {json.dumps(SIGN)}"
    ran = _run(project, tmp_path, SIGN, f"draft:{UNIT_DRAFT}", entry)
    assert ran.returncode == 0, ran.stderr
    assert (project / SIGNOFF).is_file()
    (project / SIGNOFF).unlink()
    again = _run(project, tmp_path, SIGN, f"draft:{UNIT_DRAFT}", entry)
    assert again.returncode == WriteScopeRefused.exit_code
    assert not (project / SIGNOFF).exists()


def test_a_one_shot_entry_lets_an_accept_past_the_guard_to_the_cores_own_checks(project, tmp_path):
    ran = _run(
        project, tmp_path, ACCEPT, f"draft:{UNIT_DRAFT}", f"once {NONCE} {json.dumps(ACCEPT)}"
    )
    assert "No ledger" in ran.stderr
    assert "never an agent's" not in ran.stderr and "writes, and" not in ran.stderr
    assert len(list(tmp_path.glob("scope.used-*"))) == 1
