# #1534 Implementation Plan

Outcome: built on branch `1534-install-and-agent-prompt`. Task 3 was
dropped: the terminal policy refuses an agent's `chitragupta install`
inside a project, so the ai-images skill keeps its pip line. The prompt
runs every install step before `init`, hands the person the
`chitragupta webapp` command, and offers to start it in the background.
The GPU step is skipped on Windows, where `bash` is often WSL's
launcher. The new page is published but not in the mkdocs nav, at the
owner's request. Shipped as PATCH 9.28.2, not the planned MINOR, and
merged without a release, at the owner's request.

> **For agentic workers:** REQUIRED SUB-SKILL: Use
superpowers:subagent-driven-development (recommended) or
superpowers:executing-plans to implement this plan task-by-task. Steps use
checkbox (`- [ ]`) syntax for tracking.

**Goal:** `pip install chitragupta-cli` runs the webapp; optional features
install as `chitragupta install os-deps|enrich|images`; a downloadable agent
prompt does the whole install.

**Architecture:** Two dependency lines move in `pyproject.toml`.
`chitragupta/core/install.py` changes from one command per stage to a list
of steps per stage, and `enrich`/`images` append the install script's
`gpu-torch` stage as their last step. The prompt is a plain-text file under
`docs/`, which mkdocs serves raw.

**Tech Stack:** Python 3.12+, argparse, uv, mkdocs-material.

**Spec:** [1534-install-and-agent-prompt.md](1534-install-and-agent-prompt.md)

## Global Constraints

- `fastapi>=0.165,<0.166` and `uvicorn>=0.54,<0.55` move unchanged into
  `[project].dependencies`; `webapp = []` stays.
- Stage names run: `os-deps`, `enrich`, `images`. Refused by name:
  `python-deps`, `dev-deps`, `all`, `gpu-torch` (`gpu-torch`'s refusal names
  `chitragupta install enrich`).
- The script's own `gpu-torch` stage in `scripts/install_full_pipeline.sh` is
  unchanged; only the CLI stage goes.
- No comments or docstrings except for critical constraints; none in tests
  (house style).
- One MINOR bump for the PR: 9.28.1 → 9.29.0.
- Worktree: `cp config.toml.example config.toml` before any test run.

## Review Focus

1. **Host without bash (Windows):** `install enrich`/`install images` still
   pip-install the extra; the GPU step is skipped with a note naming
   <https://pytorch.org/get-started/locally/>. Pinned in Task 2.
2. **pip fails:** the GPU step does not run, and the exit code is pip's. Pinned
   in Task 2.
3. **No GPU (the Docker image):** the GPU step runs and the script returns at
   once; nothing in Python special-cases it. No new test; the script behaviour
   is existing.
4. **Old commands:** `pip install 'chitragupta-cli[webapp]'` still resolves.
   Pinned in Task 1 by asserting `webapp` stays in
   `[project.optional-dependencies]` as `[]`.
5. **Git checkout:** `install images` refuses before running anything and names
   `uv sync --inexact --extra images`. Pinned in Task 2.

---

### Task 1: Webapp in the base install

**Files:**

- Modify: `pyproject.toml` (dependencies, `webapp = []`), `uv.lock` (`uv lock`)
- Modify: `chitragupta/webapp/serve.py:25` (`INSTALL_HINT`),
  `chitragupta/core/webapp_build.py:29`
- Modify: `scripts/install_full_pipeline.sh:826,1084` (drop `--extra webapp`)
- Test: `tests/webapp/test_webapp_serve.py:39`,
  `tests/core/test_webapp_build.py:58`, new `tests/test_base_dependencies.py`

**Interfaces:** Produces nothing later tasks call.

- [ ] **Step 1: Write the failing test** `tests/test_base_dependencies.py`:

```python
def test_the_webapp_needs_no_extra():
    project = tomllib.loads((REPO_ROOT / "pyproject.toml").read_text())["project"]
    names = {re.split(r"[<>=\[]", d)[0] for d in project["dependencies"]}
    assert {"fastapi", "uvicorn"} <= names
    assert project["optional-dependencies"]["webapp"] == []
```

- [ ] **Step 2:** Run `.venv-full/bin/python -m pytest
      tests/test_base_dependencies.py -q`. Expected: FAIL.
- [ ] **Step 3:** Move the two lines, set `webapp = []`, run `uv lock`.
- [ ] **Step 4:** Change both hints to say the install is broken and to
      reinstall `chitragupta-cli` (no extra); `INSTALL_HINT = "pip install
      --force-reinstall chitragupta-cli"`. Update the two asserting tests to
      that string.
- [ ] **Step 5:** Drop `--extra webapp` from the two `uv_sync` calls in the
      install script.
- [ ] **Step 6:** Run `.venv-full/bin/python -m pytest
      tests/test_base_dependencies.py tests/webapp/test_webapp_serve.py
      tests/core/test_webapp_build.py tests/test_wheel_contents.py -q`.
      Expected: PASS.
- [ ] **Step 7:** Commit `Move the webapp's dependencies into the base install
      (#1534)`.

### Task 2: `chitragupta install` stages as step lists

**Files:**

- Modify: `chitragupta/core/install.py`, `chitragupta/cli/install.py`,
  `chitragupta/core/doctor.py:49`
- Modify: `assets/schemas/install.params.json` (regenerate with the repo's
  schema script; adds `images`)
- Test: `tests/core/test_install.py`, `tests/cli/test_install.py`,
  `tests/core/test_doctor.py:203`,
  `tests/test_packaging_command_table.py:183-195`

**Interfaces:**

- Produces: `STAGES = ("os-deps", "enrich", "images", *REFUSED)`;
  `REFUSED["gpu-torch"] = "chitragupta install enrich"`.
- Produces: `plan_install(stage: str) -> list[list[str]]`: steps in order.
  Raises `InstallRefused` before any child starts.
- Produces: `InstallStarting = {kind: "install_starting", stage: str, command:
  list[str]}`, emitted once per step, before it starts. The GPU step's event has
  `stage="gpu-torch"`.
- Produces: `InstallPayload = {stage: str, commands: list[list[str]],
  returncode: int}`; `commands` lists the steps that ran.
- Produces: `remedy("images") == "`chitragupta install images`"`.

- [ ] **Step 1: Failing core tests** in `tests/core/test_install.py` (replace
      the gpu-torch ones):

```python
def test_enrich_then_matches_torch_to_the_driver(self, monkeypatch, every_program):
    monkeypatch.setattr(install.importlib.metadata, "version", lambda _d: "9.29.0")
    monkeypatch.setattr(install.sys, "executable", "/venv/bin/python")
    assert install.plan_install("enrich") == [
        ["/venv/bin/python", "-m", "pip", "install", "chitragupta-cli[enrich]==9.29.0"],
        ["/usr/bin/bash", str(install.SCRIPT), "gpu-torch"],
    ]
# same for "images" with chitragupta-cli[images]==9.29.0

def test_without_bash_the_gpu_step_is_skipped_with_a_note(...):
    # plan_install("images") == [pip step only]; a notice event names pytorch.org

def test_a_checkout_refuses_images(...):
    # PackageNotFoundError -> InstallRefused matching "uv sync --inexact --extra images"

def test_gpu_torch_is_refused_naming_enrich():
    with pytest.raises(install.InstallRefused, match="chitragupta install enrich"):
        install.plan_install("gpu-torch")

def test_a_failing_pip_stops_before_the_gpu_step(...):
    # RecordedRun(returncode=3): build_install("enrich") == {..., "returncode": 3}, one call

def test_only_the_gpu_step_gets_chitragupta_python(...):
    # first call kwargs == {"check": False}; second has env["CHITRAGUPTA_PYTHON"] == sys.executable
```

- [ ] **Step 2:** Run `.venv-full/bin/python -m pytest
      tests/core/test_install.py -q`. Expected: FAIL on the new tests.
- [ ] **Step 3:** Implement in `core/install.py`: `_extra_command(extra: str) ->
      list[str]` (generalises `_enrich_command`; the checkout refusal names
      `CHECKOUT_ENRICH` for enrich and `uv sync --inexact --extra images` for
      images), `_gpu_steps() -> list[list[str]]` (empty plus `events.note(...)`
      when bash is missing), `plan_install`, `build_install` running steps in
      order, stopping at the first non-zero. `gpu-torch`'s refusal reads
      `'gpu-torch' is now part of chitragupta install enrich (and images)`, not
      the repo-shaped stages' "not reachable from an installed package" wording.
      Update the module docstring's stage list.
- [ ] **Step 4:** Run the core tests. Expected: PASS.
- [ ] **Step 5: CLI tests** in `tests/cli/test_install.py`: replace
      `TestGpuTorch` with `TestImages` (pip at running version, then the script;
      "About to run" printed for the pip step); `gpu-torch` joins the
      refused-by-name parametrisation; `_about_to_run("images", …)` returns the
      line. Update `render_text` test payload to `commands`.
- [ ] **Step 6:** Update `cli/install.py`: `_about_to_run` covers `images`;
      nothing else should need to change.
- [ ] **Step 7:** `doctor.py`: `run: chitragupta install enrich`; update
      `test_doctor.py:203`. `test_packaging_command_table.py`: documented
      `("os-deps", "enrich", "images")`, choices `{"os-deps", "enrich",
      "images", *install.REFUSED}`.
- [ ] **Step 8:** Regenerate `assets/schemas/install.params.json` (find the
      generator: `grep -rn "params.json" scripts`).
- [ ] **Step 9:** Run `.venv-full/bin/python -m pytest
      tests/core/test_install.py tests/cli/test_install.py
      tests/core/test_doctor.py tests/test_packaging_command_table.py
      tests/cli/test_help_format.py -q`. Expected: PASS.
- [ ] **Step 10:** Commit `Install images as a stage, and fold gpu-torch into
      enrich and images (#1534)`.

### Task 3: ai-images skill uses `chitragupta install images`

**Files:** Modify `.claude/skills/ai-images/SKILL.md:40-50` and any copies the
 repo syncs from it (`grep -rln "chitragupta-cli\[images\]" .claude .agents
 .opencode assets`).

- [ ] **Step 1:** In an installed project, step 1 runs `chitragupta install
      images`; the checkout's `uv sync --inexact --locked --extra images` line
      stays, followed by `chitragupta install`'s GPU note only if the skill
      already says it. Drop the separate CPU-only-torch paragraph, which
      `install images` now handles.
- [ ] **Step 2:** Run the skill-size and skill-sync tests:
      `.venv-full/bin/python -m pytest tests -q -k "skill"`. Expected: PASS.
- [ ] **Step 3:** Commit `Have ai-images install through chitragupta install
      images (#1534)`.
- [ ] **Step 4:** Skill-bench before merge is the standing rule; ask the owner
      whether to run it or merge on the tests.

### Task 4: README, docs and the agent prompt

**Files:**

- Modify: `README.md:108-120`, `docs/web/QUICKSTART.md:10-12`,
  `docs/PACKAGING.md:84,171-196`, `docs/CLI.md` (install stage table near line
  812 and examples near 57-69), `DEVELOPER-AGENTS.md:303,330,350`, `DOCKER.md`
  if it names the webapp extra
- Create: `docs/install-prompt.txt`, `docs/INSTALL-WITH-AN-AGENT.md`; add the
  page to `mkdocs.yml` nav next to the Quickstart pages

- [ ] **Step 1:** README Quickstart pip block: venv, `pip install
      chitragupta-cli`, `chitragupta init`, `chitragupta --help`, then
      `chitragupta install os-deps`, `chitragupta install enrich`, `chitragupta
      install images`, each with today's comment. One line above the block: let
      an agent do it, linking `docs/INSTALL-WITH-AN-AGENT.md`.
- [ ] **Step 2:** Write `docs/install-prompt.txt` covering the spec's six agent
      steps, the three questions (os-deps: Debian/Ubuntu + sudo, TeX
      Live/Pandoc/poppler/ripgrep; enrich: several GB, wants an NVIDIA GPU,
      needed for topic discovery and passage support; images: GPU + ~15 GB
      model, only the ai-images skill), the silent default (base + webapp only),
      stop-and-report on any failed command, and starting `chitragupta webapp
      --agent <claude|codex|opencode>` matching the harness it runs in.
- [ ] **Step 3:** Write `docs/INSTALL-WITH-AN-AGENT.md` in the docs idiom
      (Status / Written for / Assumed / Not covered here): the one-line route
      with the raw URL, a download link to `install-prompt.txt`, and the prompt
      included verbatim (`--8<--` snippet if the site enables
      `pymdownx.snippets`, else a copied fence plus a test asserting the two
      match).
- [ ] **Step 4:** Sweep: `grep -rn "\[webapp\]\|\[images\]'\|gpu-torch"
      --exclude-dir=node_modules --exclude-dir=.git --exclude-dir=plans .` and
      fix every user-facing hit this change made false. Leave
      `docs/WRITE-A-*.md` alone.
- [ ] **Step 5:** Run markdownlint and `mkdocs build --strict`
      (DEVELOPER-AGENTS.md, "Before claiming a task complete", has the exact
      commands), plus `tests/test_docs*.py`. Expected: clean.
- [ ] **Step 6:** Commit `Add an agent install prompt and point the README at
      chitragupta install (#1534)`.

### Task 5: Ship

- [ ] **Step 1:** Bump `pyproject.toml` to 9.29.0; `uv lock`.
- [ ] **Step 2:** Run every local check in DEVELOPER-AGENTS.md "Before claiming
      a task complete", full suite included; expect zero failures.
- [ ] **Step 3:** OpenCodeReview delegate-review over the branch; act on
      findings.
- [ ] **Step 4:** Open one PR closing #1534 with "Schema changes:
      `assets/schemas/install.params.json` (choices gain `images`, `gpu-torch`
      refuses)"; wait for CI; merge with `scripts/merge_pr.py` once green. Tag
      and release only on the owner's say-so.
