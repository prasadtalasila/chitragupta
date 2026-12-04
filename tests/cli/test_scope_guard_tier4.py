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
