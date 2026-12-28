import re
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parent.parent
CI_WORKFLOW = REPO_ROOT / ".github" / "workflows" / "ci.yml"
SCRIPT = REPO_ROOT / "scripts" / "check_local.sh"

_STEP_LINE_RE = re.compile(r'^(run|need|instead) "([^"]+)" (.+)$')

_CI_ONLY_ACTIONS = (
    "actions/checkout@",
    "actions/setup-python@",
    "actions/setup-node@",
    "actions/upload-artifact@",
)

_PINNED_JOBS = ("lint", "frontend")

_INSTEAD_STEPS = {
    "Create config.toml from the tracked example": "cp config.toml.example config.toml",
    "Fetch main and tags for the version check": (
        'git fetch --quiet --depth=1 origin "+refs/heads/main:refs/remotes/origin/main" '
        '"+refs/tags/*:refs/tags/*"'
    ),
}

# The lint job's own part of the test suite, which the script leaves to pytest.
_SUITE_STEPS = (
    "Name the runner image for the package cache",
    "Restore the packages the parity tests need",
    "Install what the parity tests and the source scans need",
    "Run the parity tests and the source scans",
)

_INSTALL_PREFIXES = (
    "python -m pip install ",
    "npm install -g ",
    "bash scripts/install_full_pipeline.sh ",
)

_PULL_REQUEST_ONLY = "github.event_name == 'pull_request'"

_STEP_KEYS = {"name", "run", "if", "shell"}
_ACTION_KEYS = {"name", "uses", "with"}


def _collapse(text: str) -> str:
    return " ".join(text.split())


def _unpinnable_steps(steps: list[dict]) -> list[str]:
    problems = []
    for step in steps:
        label = step.get("name") or step.get("uses")
        if "uses" in step and not step["uses"].startswith(_CI_ONLY_ACTIONS):
            problems.append(f"{label!r}: an action the script cannot run locally")
        elif "uses" in step and set(step) - _ACTION_KEYS:
            problems.append(f"{label!r}: keys this test does not pin: {sorted(step)}")
        elif "run" in step and (set(step) - _STEP_KEYS or step.get("shell", "bash") != "bash"):
            problems.append(f"{label!r}: keys this test does not pin: {sorted(step)}")
    return problems


def _script_steps(script_text: str) -> list[tuple[str, str, str]]:
    found = []
    for line in script_text.splitlines():
        match = _STEP_LINE_RE.match(line)
        if match:
            found.append(match.groups())
    return found


def _divergences(workflow_text: str, script_text: str) -> list[str]:
    jobs = yaml.safe_load(workflow_text)["jobs"]
    every = [step for job in _PINNED_JOBS if job in jobs for step in jobs[job]["steps"]]
    steps = [step for step in every if step.get("name") not in _SUITE_STEPS]
    problems = _unpinnable_steps(steps)
    ci_steps = [step for step in steps if "run" in step]
    local_steps = _script_steps(script_text)
    ci_names = [step["name"] for step in ci_steps]
    local_names = [name for _, name, _ in local_steps]
    if ci_names != local_names:
        return [*problems, f"step names differ:\n  ci.yml: {ci_names}\n  script: {local_names}"]
    for ci, (verb, name, rest) in zip(ci_steps, local_steps):
        problems.extend(_step_divergences(ci, verb, name, rest))
    return problems


def _need_divergences(name: str, ci_run: str, rest: str) -> list[str]:
    prefix = next((p for p in _INSTALL_PREFIXES if ci_run.startswith(p)), None)
    if prefix is None:
        return [f"{name!r}: `need` stands in for an install, but ci.yml runs `{ci_run}`"]
    ci_targets = {
        token for token in ci_run.removeprefix(prefix).split() if not token.startswith("-")
    }
    script_targets = {spec.removeprefix("py:") for spec in rest.split()}
    if script_targets != ci_targets:
        return [
            f"{name!r}: script checks {sorted(script_targets)}, ci.yml installs {sorted(ci_targets)}"
        ]
    return []


def _guard_divergences(ci: dict, verb: str, name: str, guarded: bool) -> list[str]:
    condition = ci.get("if")
    if condition is not None and (condition != _PULL_REQUEST_ONLY or verb != "run"):
        return [f"{name!r}: no local form for ci.yml's `if: {condition}`"]
    if guarded != (condition is not None):
        return [f"{name!r}: `off_main` must match ci.yml's `if:` ({condition!r})"]
    return []


def _step_divergences(ci: dict, verb: str, name: str, rest: str) -> list[str]:
    ci_run = _collapse(ci["run"])
    guarded = verb == "run" and rest.startswith("off_main ")
    problems = _guard_divergences(ci, verb, name, guarded)
    if verb == "need":
        return problems + _need_divergences(name, ci_run, rest)
    if verb == "instead":
        if _INSTEAD_STEPS.get(name) != ci_run:
            problems.append(
                f"{name!r}: `instead` is reserved for {sorted(_INSTEAD_STEPS)} at their CI form"
            )
        return problems
    command = rest.removeprefix("off_main ") if guarded else rest
    if _collapse(command) != ci_run:
        problems.append(f"{name!r}: script runs `{command}`, ci.yml runs `{ci_run}`")
    return problems


class TestTheScriptMatchesTheLintJob:
    def test_ci_lint_set_matches_local_script(self):
        problems = _divergences(
            CI_WORKFLOW.read_text(encoding="utf-8"), SCRIPT.read_text(encoding="utf-8")
        )
        assert not problems, (
            "scripts/check_local.sh no longer runs what ci.yml's lint job runs. "
            "Change both in the same commit:\n" + "\n".join(problems)
        )

    def test_the_script_states_at_least_one_step_of_each_shape(self):
        verbs = {verb for verb, _, _ in _script_steps(SCRIPT.read_text(encoding="utf-8"))}
        assert verbs == {"run", "need", "instead"}

    def test_the_steps_left_to_pytest_are_still_the_lint_jobs(self):
        steps = yaml.safe_load(CI_WORKFLOW.read_text(encoding="utf-8"))["jobs"]["lint"]["steps"]
        assert set(_SUITE_STEPS) <= {step.get("name") for step in steps}

    def test_the_script_is_under_shellchecks_glob(self):
        assert SCRIPT.parent.name == "scripts" and SCRIPT.suffix == ".sh"


_WORKFLOW = """
jobs:
  lint:
    steps:
      - uses: actions/checkout@v4
      - uses: actions/setup-node@v4
        with:
          node-version: "20"
      - name: Install ruff
        run: python -m pip install ruff==0.16.4
      - name: Install actionlint
        run: bash scripts/install_full_pipeline.sh actionlint
      - name: Version check
        if: github.event_name == 'pull_request'
        run: python3 scripts/check_version_bump.py
      - name: ruff
        run: ruff check chitragupta scripts
      - name: Create config.toml from the tracked example
        run: cp config.toml.example config.toml
"""

_MATCHING_SCRIPT = """
need "Install ruff" ruff==0.16.4
need "Install actionlint" actionlint
run "Version check" off_main python3 scripts/check_version_bump.py
run "ruff" ruff check   chitragupta scripts
instead "Create config.toml from the tracked example" copy_config_if_absent
"""


class TestEachDriftShapeReddens:
    def test_matching_lists_report_nothing(self):
        assert _divergences(_WORKFLOW, _MATCHING_SCRIPT) == []

    @pytest.mark.parametrize(
        ("old", "new", "expect"),
        [
            ("ruff check   chitragupta scripts", "ruff check chitragupta", "script runs"),
            ('run "ruff"', 'run "ruff lint"', "step names differ"),
            ("ruff==0.16.4", "ruff==0.16.3", "script checks"),
            ("off_main ", "", "must match ci.yml's `if:`"),
            ('run "ruff" ruff check   chitragupta scripts', 'instead "ruff" true', "reserved"),
            ('run "ruff" ruff check   chitragupta scripts', 'need "ruff" ruff', "stands in for"),
        ],
    )
    def test_a_script_side_change_is_reported(self, old, new, expect):
        assert expect in "\n".join(_divergences(_WORKFLOW, _MATCHING_SCRIPT.replace(old, new)))

    def test_a_frontend_job_step_is_pinned_like_a_lint_one(self):
        workflow = (
            _WORKFLOW
            + "  frontend:\n    steps:\n"
            + "      - name: Build the frontend\n        run: npm --prefix frontend run build\n"
        )
        assert "step names differ" in "\n".join(_divergences(workflow, _MATCHING_SCRIPT))
        script = _MATCHING_SCRIPT + 'run "Build the frontend" npm --prefix frontend run build\n'
        assert _divergences(workflow, script) == []

    def test_an_artifact_upload_needs_no_local_form(self):
        workflow = _WORKFLOW + "  frontend:\n    steps:\n      - uses: actions/upload-artifact@v7\n"
        assert _divergences(workflow, _MATCHING_SCRIPT) == []

    def test_a_new_ci_step_is_reported(self):
        workflow = _WORKFLOW + "      - name: shellcheck\n        run: shellcheck scripts/*.sh\n"
        assert "step names differ" in "\n".join(_divergences(workflow, _MATCHING_SCRIPT))

    @pytest.mark.parametrize(
        ("old", "new", "expect"),
        [
            ("ruff==0.16.4", "ruff==0.16.4 bibtexparser==1.4.4", "script checks"),
            ("cp config.toml.example", "cp -f config.toml.example", "reserved"),
            (
                "run: ruff check",
                "env: {X: 1}\n        run: ruff check",
                "keys this test does not pin",
            ),
            (
                "run: ruff check",
                "shell: pwsh\n        run: ruff check",
                "keys this test does not pin",
            ),
            ("'pull_request'", "'push'", "no local form"),
            ("actions/checkout@v4", "reviewdog/action-ruff@v1", "cannot run locally"),
            ("actions/checkout@v4", "actions/checkout@v4\n        env: {X: 1}", "keys this test"),
            (
                "actions/checkout@v4",
                "actions/checkout@v4\n        if: github.event_name == 'push'",
                "keys this test",
            ),
            ("pipeline.sh actionlint", "pipeline.sh vale", "script checks"),
            (
                "run: bash scripts/install_full_pipeline.sh",
                "if: github.event_name == 'pull_request'\n        run: bash scripts/install_full_pipeline.sh",
                "no local form",
            ),
            (
                "run: cp config.toml.example",
                "if: github.event_name == 'pull_request'\n        run: cp config.toml.example",
                "no local form",
            ),
        ],
    )
    def test_a_ci_side_change_is_reported(self, old, new, expect):
        workflow = _WORKFLOW.replace(old, new)
        assert expect in "\n".join(_divergences(workflow, _MATCHING_SCRIPT))

    def test_a_python_package_pin_is_matched_without_its_prefix(self):
        workflow = _WORKFLOW.replace("ruff==0.16.4", "ruff==0.16.4 bibtexparser==1.4.4")
        script = _MATCHING_SCRIPT.replace("ruff==0.16.4", "ruff==0.16.4 py:bibtexparser==1.4.4")
        assert _divergences(workflow, script) == []

    def test_reordered_ci_steps_are_reported(self):
        lines = _MATCHING_SCRIPT.strip().splitlines()
        reordered = "\n".join([lines[1], lines[0], *lines[2:]])
        assert "step names differ" in "\n".join(_divergences(_WORKFLOW, reordered))
