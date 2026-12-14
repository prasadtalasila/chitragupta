# #1468 Token-log loose ends: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** report a hook interpreter that imports a different or too-old
`chitragupta`, give `gate; mark` and `stamp; mark` the same (allow)
answer, and record #1460's outcome in its plan.

**Architecture:** the version check joins the existing launcher probe
(`core/import_probe.py`, called from `core/hook_launchers.faults`), so
`draft gate`, `doctor` and the preflight all report it. The capability
check lives in the project-side hook script, since it must run under a
package too old to hold new code. The policy change is one extra
condition in `several._judged`, with the fact it needs read from the
tier rows in `rejudged.py`.

**Tech Stack:** Python 3.12+, pytest, uv.

**Spec:** [1468-token-log-loose-ends.md](1468-token-log-loose-ends.md)

## Global Constraints

- One branch, `1468-token-log-loose-ends`, one PR; it carries the MINOR
  bump to **9.17.0** (`pyproject.toml` + `uv lock`).
- Line and branch coverage stays at 100%; `# pragma: no cover-windows`
  only where the repo already uses it for POSIX-only paths.
- No new check becomes a gate; every new fault is a warning/`BROKEN:`
  note, and `draft gate`'s exit code does not change.
- `hook_launchers`/`import_probe` import nothing beyond `programs`,
  `import_probe` and stdlib (`core/version.py` is stdlib-only and may be
  imported).
- No comments or docstrings except for a critical constraint; none in
  tests (house style).
- No citekey is generated, guessed or rewritten anywhere, tests included.
- Never a version fault from a comparison that could not be made
  (either side `"unknown"`, timeout, spawn failure, no `$SHELL`).
- Commits carry no AI co-author trailer.

## Review Focus

1. **A non-chitragupta part after a chitragupta writer** (`review digest
   <d> && cat <d>`): must stay *not allowed*; pinned in
   `test_chains.py`'s existing list, which must still pass (Task 1).
2. **A writer that is not draft-bound before `mark`** (`retrieve search
   x --log <d>; tokens mark <d>`): row 34/36 is `_D` with no
   `draft_arg`, so it must stay *not allowed* (Task 1 test).
3. **A login shell that prints noise** (a profile that echoes a banner):
   the probe must read only its own two marked lines, else it reports a
   false mismatch (Task 2 test).
4. **A login shell that hangs or errors** (`$SHELL` set to a missing
   path, or a profile that sleeps): no fault, no crash, bounded by
   `IMPORT_PROBE_TIMEOUT` (Task 2 test).
5. **An old package that lacks `__getattr__` entirely** (pre-shim
   package, `from chitragupta import tokens` raises `ImportError`): the
   preflight must report the missing name, not crash (Task 3 test).

---

### Task 1: Judge a chain of draft-bound chitragupta writers per command

**Files:**

- Modify: `chitragupta/core/policy/rejudged.py` (add `draft_bound`)
- Modify: `chitragupta/core/policy/several.py:76-94` (`_judged`)
- Modify: `docs/APPROVAL-MODEL.md:289-300` (the "A chain." paragraph)
- Test: `tests/core/policy/test_chains.py`,
  `tests/core/policy/test_skill_token_mark.py`

**Interfaces:**

- Produces: `rejudged.draft_bound(words: tuple[str, ...], scope: Scope) -> bool`:
  True iff `lines.entry(words)` names a chitragupta command and every
  non-tier-1 row of it that `_may_hold` (filtered as `writes` filters
  them) has `draft_arg is not None` and neither `every_time` nor
  `sign_off`.

- [ ] **Step 1: Write the failing tests** in `test_chains.py` (uses the
  file's `tree`, `DIGEST`, `PY`, `_shape`):

```python
STAMP = f"{PY}.draft dossier stamp {DIGEST}"
MARK = f"{PY}.draft tokens mark {DIGEST} --skill draft-reviser"
GATE = f"{PY}.draft gate {DIGEST}"

@pytest.mark.parametrize("line", [f"{GATE}; {MARK}", f"{STAMP}; {MARK}", f"{STAMP} && {MARK}",
                                  f"{STAMP} 2>&1; {MARK}"])
def test_a_draft_bound_writer_before_a_chitragupta_command_allows(tree, line):
    assert _shape(line, tree) == ("allow", "listed")

@pytest.mark.parametrize("line", [
    f"{PY}.draft retrieve search x --log {DIGEST}; {MARK}",
    f"{STAMP}; cat {DIGEST}",
    f"{STAMP}; {PY}.draft dossier set-language {DIGEST} en-GB",
])
def test_a_chain_past_a_writer_stays_unallowed_unless_every_part_is_draft_bound(tree, line):
    assert _decided(line, tree).verdict != "allow"
```

  In `test_skill_token_mark.py`, add
  `test_the_stamp_and_mark_joined_get_the_answer_each_gets_alone`,
  parametrized over `HARNESSES`: for `draft-reviser`'s closing lines
  (via `_closing`/`_concrete`), joined with `"; "` and with `" && "`,
  `answer([Command(joined)], harness, {}, layout)` has the same
  `verdict` and `reason` as the last line alone.

- [ ] **Step 2: Run to see them fail**
  `uv run pytest tests/core/policy/test_chains.py`
  `tests/core/policy/test_skill_token_mark.py -q`
  Expected: the new allow cases FAIL with `('ask', 'not_plain')`.

- [ ] **Step 3: Implement.** `rejudged.draft_bound` as in Interfaces.
  In `several._judged`, the per-command allow becomes: every part
  allowed, and every part before the last either writes nothing (as
  today) or — when **every** part has a `lines.entry` — is
  `draft_bound`. Nothing else in `_judged` changes.

- [ ] **Step 4: Run** the two files plus `tests/core/policy/` whole.
  Expected: PASS, including every existing case in
  `test_a_chain_with_anything_else_is_not_allowed`.

- [ ] **Step 5: Docs.** In `docs/APPROVAL-MODEL.md`'s "A chain."
  paragraph, after "every part but the last writing and filing
  nothing": add that a chain whose every part is a chitragupta command
  may also have parts before the last that write only into the draft
  they name, with `dossier stamp <draft>; tokens mark <draft>` as the
  example, and why: such a write moves no link, scope or path a later
  part's answer reads.

- [ ] **Step 6: Commit** `Judge stamp; mark per command, as gate; mark is`.

### Task 2: Compare the hook interpreter's chitragupta version

**Files:**

- Modify: `chitragupta/core/import_probe.py`
- Modify: `chitragupta/core/hook_launchers.py:63-68` (the probe loop)
- Modify: `docs/HOOKS.md:166` (the first check's row) and
  `docs/HOOKS.md`'s file tree line for `import_probe.py`
- Test: `tests/core/test_hook_launchers.py`

**Interfaces:**

- Consumes: `chitragupta.core.version.installed_version() -> str`.
- Produces:
  `import_probe.version_faults(program: str, root: Path, expected: str)`
  `-> list[str]` (built with `env`; `root` added in the review fixes),
  zero to two faults: one for the direct spawn, one for
  `[$SHELL, "-lc", f"{shlex.quote(program)} -c {shlex.quote(VERSION_PROBE)}"]`
  (POSIX with `$SHELL` set only). `VERSION_PROBE` prints a marker line
  `chitragupta-probe <sys.executable> <version>` with the version from
  `importlib.metadata.version("chitragupta-cli")`, or `unknown`.

- [ ] **Step 1: Write the failing tests** (class `TestVersionProbe`):
  - `test_a_launcher_importing_another_version_is_a_fault`: monkeypatch
    `import_probe.subprocess.run` to return stdout
    `"banner\nchitragupta-probe /opt/venv/bin/python 6.172.0\n"`;
    `version_faults("python", None, "9.17.0")` contains a fault holding
    `6.172.0`, `9.17.0` and `/opt/venv/bin/python`; the login-shell
    fault also holds the shell's basename and `-lc`.
  - `test_the_same_version_is_no_fault` (stdout reports `9.17.0`) → `[]`.
  - `test_an_unknown_side_is_no_fault`: expected `"unknown"`, and
    separately probe reporting `unknown` → `[]`.
  - `test_a_probe_that_fails_or_hangs_is_no_version_fault`:
    `subprocess.run` raising `TimeoutExpired`, then `OSError`, then
    returncode 1 → `[]`.
  - `test_no_login_shell_probe_without_shell`: `SHELL` unset → only one
    `subprocess.run` call.
  - `test_faults_reports_the_version_mismatch`: through
    `hook_launchers.faults(settings)` with `version_faults` monkeypatched
    to return one fault and `installed_version` to `"9.17.0"`; the
    fault appears once even with two launchers of the same name.

- [ ] **Step 2: Run** `uv run pytest tests/core/test_hook_launchers.py -q`
  Expected: FAIL, `version_faults` not defined.

- [ ] **Step 3: Implement** `version_faults` with
  `IMPORT_PROBE_TIMEOUT`, `programs.resolve_program` for the direct
  spawn, and the marker-line parse; in `hook_launchers.faults`, after
  `import_fault` returns None for a launcher, extend `found` with
  `import_probe.version_faults(program, env, installed_version())`.
  Fault wording: "`{program}`{via} imports chitragupta {got}
  ({interpreter}); this project runs {expected}. Hooks it launches run
  the old package and may do nothing." where `via` is
  `" run through`{shell} -lc`"` for the login probe.

- [ ] **Step 4: Run** the file, then `tests/test_session_start_hook.py`
  and `tests/core/test_launcher_configs.py`. Expected: PASS.

- [ ] **Step 5: Docs.** `docs/HOOKS.md:166`: the first check also asks
  each probed launcher its `chitragupta-cli` version, directly and
  through `$SHELL -lc` (how Codex runs hooks), and a different version
  is a fault.

- [ ] **Step 6: Commit** `Report a hook interpreter that imports another
  chitragupta version`.

### Task 3: Preflight checks the package has what the hooks import

**Files:**

- Modify: `.claude/hooks/session_start_hook.py` (new
  `missing_parts() -> list[str]`, called from `main`)
- Modify: `docs/HOOKS.md` (preflight table: a row for the new fault)
- Test: `tests/test_session_start_hook.py`

**Interfaces:**

- Produces: `HOOK_IMPORTS = ("launcher_configs", "tokens")` and
  `missing_parts() -> list[str]` in the hook file: one fault naming
  `sys.executable`, its `chitragupta-cli` version (or `unknown`) and the
  missing names; `[]` when all resolve or when `launcher_configs` is
  `None` (already reported by `launcher_faults`).

- [ ] **Step 1: Write the failing tests:**
  - `test_hook_imports_matches_what_the_hooks_import`: regex
    `from chitragupta import (\w+)` over `.claude/hooks/*.py` gives
    exactly `set(HOOK_IMPORTS)` (read the constant by `runpy` or AST
    from the hook file).
  - `test_a_package_without_tokens_is_reported` (uses `PreflightRepo.stub`
    to plant a `chitragupta` with `launcher_configs.py` but no
    `tokens`, and no `__getattr__`): stdout's `additionalContext`
    contains `BROKEN:`, `tokens` and `sys.executable`'s path.
  - `test_a_complete_package_reports_no_missing_part` (the real
    package): `synced` run says nothing.

- [ ] **Step 2: Run** `uv run pytest tests/test_session_start_hook.py -q`
  Expected: FAIL.

- [ ] **Step 3: Implement.** Resolve each name with
  `importlib.import_module("chitragupta")` then `getattr` inside
  `try/except (ImportError, AttributeError)`; version via
  `importlib.metadata`, `unknown` on failure. In `main`, append
  `f"BROKEN: {fault}"` after `launcher_faults()`'s notes. Fault
  wording: "`{sys.executable}` imports chitragupta {version}, which has
  no {names}: the hooks that need them do nothing. Put the virtualenv
  this project's chitragupta is installed into first on PATH."

- [ ] **Step 4: Run** the file and `tests/test_hook_modules.py`.
  Expected: PASS.

- [ ] **Step 5: Commit** `Report a hook package that lacks what the hooks import`.

### Task 4: Plan outcomes and the version bump

**Files:**

- Modify: `plans/1460-token-log.md:3-4` (Status line)
- Modify: `plans/1468-token-log-loose-ends.md:3` (Status, at merge time)
- Modify: `pyproject.toml:6`, `uv.lock`

- [ ] **Step 1:** `plans/1460-token-log.md` Status becomes: "**merged
  in #1466, released in 9.14.0** (2026-12-12). On the way: the owner
  added the Cost › Tokens screens to this issue; two review rounds
  fused the mark with the dossier stamp and then split every closing
  line into its own command, since the terminal policy refused chained
  commands (made consistent in #1468); Windows CI found that `O_APPEND`
  is emulated there, so `_log.append` takes an `msvcrt` lock on a byte
  past EOF."
- [ ] **Step 2:** `pyproject.toml` version `9.16.0` → `9.17.0`
  (`9.16.x` → `9.17.0` if a PATCH merged first), then `uv lock`.
  Run `uv run python scripts/check_version_bump.py --offline`.
  Expected: OK.
- [ ] **Step 3: Full verification.** `bash scripts/check_local.sh`
  (copy `config.toml.example` to `config.toml` first in a worktree).
  Expected: all green, coverage 100% line and branch.
- [ ] **Step 4: Commit** `Record #1460's outcome and bump to 9.17.0`.
  At merge, stamp `plans/1468-token-log-loose-ends.md`'s Status with
  the PR number.
