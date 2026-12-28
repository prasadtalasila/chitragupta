from pathlib import Path

import pytest
import yaml

from tests import lint_job

ROOT = Path(__file__).resolve().parent.parent
PARITY = "tests/feature-parity/test_parity_write.py"


@pytest.mark.parametrize(
    ("path", "name"),
    [
        ("tests/test_bare_launch_scan.py", "test_a"),
        (PARITY, "test_a[30: draft dossier export dt-overview]"),
    ],
)
def test_a_scan_and_a_parity_test_run_in_the_lint_job(path, name):
    assert lint_job.runs_in_the_lint_job(path, name)


@pytest.mark.parametrize(
    ("path", "name"),
    [
        ("tests/webapp/test_core_calls_scan.py", "test_a"),
        ("tests/test_code_standards.py", "test_a"),
        (PARITY, "test_a[78: review support content/drafts/a.md --write]"),
        ("tests/feature-parity/test_parity_read.py", lint_job.NEED_THE_FULL_INSTALL[0]),
        (
            "tests/feature-parity/test_parity_read.py",
            "test_answers_follow_a_corpus_change_made_by_another_process",
        ),
    ],
)
def test_what_needs_the_full_install_or_is_heavy_does_not(path, name):
    assert not lint_job.runs_in_the_lint_job(path, name)


def test_the_tests_that_need_the_full_install_still_have_those_names():
    source = "".join(p.read_text("utf-8") for p in (ROOT / lint_job.PARITY).glob("test_*.py"))
    assert all(f"def {name}(" in source for name in lint_job.NEED_THE_FULL_INSTALL)


def test_ubuntu_leaves_out_exactly_what_the_lint_job_runs():
    jobs = yaml.safe_load((ROOT / ".github/workflows/ci.yml").read_text("utf-8"))["jobs"]
    steps = {step.get("name"): step for job in ("test", "lint") for step in jobs[job]["steps"]}
    ubuntu = steps["Run test suite with coverage"]["env"]["MARKERS"]
    assert ubuntu.count("not slow") == ubuntu.count("not lint_job") == 2
    windows = steps["Run this slice of the test suite"]["env"]["MARKERS"]
    assert "lint_job" not in windows
    assert "-m lint_job" in steps["Run the parity tests and the source scans"]["run"]
