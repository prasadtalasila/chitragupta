# Terminal drafting policy (#1332) Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Check every tool call of a terminal Claude Code, Codex or
OpenCode session with `core/policy/`'s `decide_all`, through adapters
`chitragupta init` writes for all three harnesses, without changing any
webapp outcome.

**Architecture:** A pure `core/policy/terminal.py` turns `decide_all`'s
decision into each harness's answer, and steps aside (deny only) inside
a webapp session. One hook module, `core/terminal_hook.py`, reads a
harness payload, converts it with the call converters moved into
`core/policy/`, and prints the harness's answer; a small OpenCode
plugin spawns it. `core/terminal_profile.py` generates the hook
entries and static deny rules that `init` and the release build add to
the copied agent trees; this repository's own trees stay as they are.

**Tech Stack:** Python 3 (stdlib only in the hook path), Node (the
OpenCode plugin, `node:` modules only), pytest, `node --test`.

**Spec:** [plans/1332-terminal-policy.md](1332-terminal-policy.md),
approved 2026-12-04. Read it before any task.

## Global Constraints

- Work on this branch, on top of PR #1400 (`03b26f73b`); #1382's fix is
  already committed here.
- Python coverage stays at 100% line and branch:
  `.venv-full/bin/python -m pytest -n auto --cov --cov-report=term-missing`.
- In a `.claude/worktrees` checkout, copy `config.toml.example` to
  `config.toml` first, or about 20 tests fail.
- `core/policy/` imports no layer, ledger, `argparse` or `core/config.py`
  (`tests/core/policy/test_lightness.py`).
- No comment or docstring except for a critical constraint; none in
  tests.
- Never fabricate a citekey, in code, fixtures or docs.
- No behaviour of the webapp changes except Task 9's (owner's option b).
- The sign-off refusal text is exactly: ``Sign-offs are yours to run:
  `<the exact command>` `` with the command as the agent wrote it.
- Every commit ends with
  `Co-Authored-By: Claude Opus 5.5 <noreply@anthropic.com>`.
- Version: the last task sets `version = "8.0.0"` in `pyproject.toml`
  and runs `uv lock`; earlier tasks change no version.
- `bash scripts/check_local.sh` passes before the PR is opened.

## Review Focus

1. **The interpreter recorded by `init` is gone or no longer imports
   chitragupta** (venv deleted, package uninstalled): every call is
   refused with a message naming `chitragupta doctor`, never allowed.
   Test in Task 6.
2. **A project path with spaces or quotes**, and Windows paths: the
   generated hook command still runs. Test in Task 7.
3. **A stray `CHITRAGUPTA_WRITE_SCOPE_FILE` in a person's terminal**
   (pointing anywhere but a webapp scope file, or at a missing file):
   the terminal policy stays fully on. Test in Task 4.
4. **Re-running `init` on a project whose `.claude/settings.json`,
   `.codex/hooks.json` or `.opencode/opencode.json` the person edited**:
   their keys, hooks and rules survive; ours are added once, never
   twice. Test in Task 8.
5. **A compound line ending in a sign-off** (`ls content; python -m
   chitragupta.draft spec sign ...`) under Codex and OpenCode: refused
   with the sign-off message, not passed. Test in Task 4.

---

### Task 1: The terminal scope kind

**Files:**

- Modify: `chitragupta/core/policy/scope.py` (`Scope`, constants)
- Modify: `chitragupta/core/policy/decide.py` (`_write`, `_listed`)
- Test: `tests/core/policy/test_decide_terminal.py`,
  `tests/webapp/agent/test_scope_files.py`

**Interfaces:**

- Produces: `Scope.terminal: bool = False`;
  `scope.TERMINAL = Scope(terminal=True)`. `parse()` never returns it:
  only code builds it.

- [ ] **Step 1: Write the failing tests** in
  `tests/core/policy/test_decide_terminal.py`, using the existing
  policy fixtures' layout builder (see `tests/core/policy/conftest.py`):
  - `test_write_to_any_drafts_own_file_is_allowed`: `decide(WriteFile(
    "content/drafts/a/a.md"), TERMINAL, layout).verdict == "allow"` and
    the same for `content/drafts/b/b.tex`.
  - `test_write_outside_drafts_asks`: `WriteFile("notes.md")` →
    `"ask"`, reason `"outside_scope"`, `bind is None`.
  - `test_write_to_bib_is_denied`: `WriteFile("refs.bib")` → `"deny"`.
  - `test_draft_command_naming_a_draft_is_allowed`: the draft-scope row
    the existing `test_decide_draft.py` uses for a bound draft, with the
    path of an unbound draft → `"allow"`.
  - `test_write_flag_still_asks`: `python -m chitragupta.review agenda
    content/drafts/a/a.md --acc` → `"ask"`, reason `"write_flag"`.
  - `test_sign_off_asks`: `python -m chitragupta.draft spec sign
    content/drafts/book` → `"ask"`, reason `"sign_off"`.
  - `test_terminal_decisions_never_bind`: every `"ask"` above has
    `bind is None`.
  - In `test_scope_files.py`, `test_no_scope_file_parses_as_terminal`:
    for each text a `ScopeFile` writes (`read`, `draft:<p>`, with and
    without `once` lines), `scope.parse(text).terminal is False`.
- [ ] **Step 2: Run them, expect FAIL** (`Scope` has no `terminal`):
  `.venv-full/bin/python -m pytest tests/core/policy/test_decide_terminal.py -q`
- [ ] **Step 3: Implement.** Add the field and `TERMINAL`. In `_write`,
  under `scope.terminal`, `bound = draft_paths.of(layout.roots,
  draft_paths.draft_named(layout.roots, path))` when a draft is named;
  never `_rebind` (ask `"outside_scope"` with the grant). In `_listed`,
  under `scope.terminal`, the bound draft is the one `call.rest[0]`
  names (`draft_paths.draft_named` on the resolved word), and the call
  is listed only if `binding.words_kept(paths, root, call.rest[1:])`.
  `_named` returns `None` under `terminal`.
- [ ] **Step 4: Run the new tests and `tests/core/policy/`, expect PASS.**
- [ ] **Step 5: Commit** "Add a terminal scope that lists any draft's own
  writes".

### Task 2: Call converters in `core/policy/`

**Files:**

- Create: `chitragupta/core/policy/claude_calls.py`,
  `chitragupta/core/policy/codex_calls.py`
- Move: `chitragupta/webapp/agent/_opencode_actions.py` →
  `chitragupta/core/policy/opencode_calls.py` (git mv; update every
  importer and test import listed by
  `grep -rn _opencode_actions chitragupta tests`)
- Modify: `chitragupta/webapp/agent/_claude_messages.py` (import
  `action` and its constants from `claude_calls`)
- Test: `tests/core/policy/test_codex_calls.py`; move
  `tests/webapp/agent/test_opencode_actions.py` to
  `tests/core/policy/test_opencode_calls.py`

**Interfaces:**

- Produces: `claude_calls.action(tool: str, tool_input: Mapping[str,
  object]) -> Action` (moved unchanged, with `READS`, `WRITES`,
  `SEARCHES`, `NETWORK`).
- Produces: `codex_calls.actions(tool_name: str, tool_input: Mapping[str,
  object]) -> tuple[Action, ...] | opencode_calls.Refused`: `"Bash"` →
  `(Command(command),)`; `"apply_patch"` → one `WriteFile` per path the
  patch's headers name, through `opencode_calls`' header parser
  (`Refused` when the patch has none); anything else →
  `(Tool(tool_name),)`.
- Produces: `opencode_calls.actions(...)`, `Refused` (moved unchanged).

- [ ] **Step 1: Write the failing tests** in `test_codex_calls.py`:
  `Bash` with `{"command": "ls content"}` → `(Command("ls content"),)`;
  an `apply_patch` adding `content/drafts/a/a.md` and updating
  `notes.md` → those two `WriteFile`s in order; an `apply_patch` with
  no header → `Refused`; `{"tool_name": "Foo"}` → `(Tool("Foo"),)`.
  The patch text format is the one in
  `tests/webapp/agent/test_codex_adapter.py`'s fixtures.
- [ ] **Step 2: Run, expect FAIL** (module missing).
- [ ] **Step 3: Move and implement.** `tests/core/policy/test_lightness.py`
  must still pass with the three modules imported.
- [ ] **Step 4: Run** `tests/core/policy tests/webapp/agent`, **expect
  PASS** (the webapp's behaviour is unchanged).
- [ ] **Step 5: Commit** "Move the harness call converters into
  core/policy, and add Codex's".

### Task 3: The agent layout outside the webapp

**Files:**

- Create: `chitragupta/core/agent_layout.py`
- Modify: `chitragupta/webapp/agent/sessions.py` (`layout` re-exported
  from the new module), `chitragupta/webapp/agent/opencode_home.py`
  (`person_data`, `person_config` imported from it)
- Test: `tests/core/test_agent_layout.py`

**Interfaces:**

- Produces: `agent_layout.layout(root: Path, scope_dir: Path,
  codex_home: Path | None = None, *, opencode_home: Path | None = None)
  -> Layout` (moved unchanged), `person_data() -> Path`,
  `person_config() -> Path`.
- Produces: `agent_layout.terminal_layout(root: Path) -> Layout`:
  `layout(root, scope_dir=webapp_runtime.folder(root))`, so the
  runtime folder stays denied and no new directory is created.

- [ ] **Step 1: Write the failing test**
  `test_terminal_layout_uses_the_config_paths`: with `config.toml`
  pointing `.bib` at `refs/library.bib`, `terminal_layout(root).bib`
  is that path, `.scope_dir == webapp_runtime.folder(root)`, and
  `.opencode_dirs == (person_data(), person_config())`.
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Move and implement.** `core/` must not import
  `webapp/` (`tests/test_import_direction_scan.py`).
- [ ] **Step 4: Run** the new test, `tests/webapp`, and
  `tests/test_import_direction_scan.py`, **expect PASS**.
- [ ] **Step 5: Commit** "Build the agent's layout in core, for the
  terminal hook".

### Task 4: The terminal verdict

**Files:**

- Create: `chitragupta/core/policy/terminal.py`
- Modify: `chitragupta/webapp/agent/scope_files.py` (import the shape
  constants from `terminal`)
- Test: `tests/core/policy/test_terminal.py`

**Interfaces:**

- Consumes: `decide_all`, `scope.TERMINAL`, `scope.parse`,
  `lines.invocations`, `rows.ROWS`, `cards.MESSAGES`.
- Produces: `WEBAPP_DIR_PREFIX = "chitragupta-webapp-"` (moved from
  `scope_files.PREFIX`, which becomes an alias) and
  `scope_file_name(name: str) -> bool` (`scope-` + 16 lowercase hex).
- Produces: `in_webapp(environ: Mapping[str, str]) -> str | None`: the
  scope file's path when `CHITRAGUPTA_WRITE_SCOPE_FILE` names a regular
  file whose name passes `scope_file_name` and whose parent's name
  starts with `WEBAPP_DIR_PREFIX`; else `None`.
- Produces: `Harness = Literal["claude", "codex", "opencode"]`;
  `@dataclass(frozen=True) class Answer: verdict: Literal["allow",
  "deny", "ask", "pass"]; message: str`.
- Produces: `answer(actions: Sequence[Action], harness: Harness,
  environ: Mapping[str, str], layout: Layout) -> Answer`.

Rules (the spec's section 1):

| | webapp (`in_webapp` set) | terminal |
| --- | --- | --- |
| `decide_all` under | `scope.parse(file text, file)` | `TERMINAL` |
| *deny* | deny, its message | deny, its message |
| a sign-off among the actions | pass | Claude Code: ask, the sign-off card text; Codex, OpenCode: deny, the sign-off message |
| *ask* | pass | Claude Code: ask, the card text; others: pass |
| *allow* | pass | Claude Code: allow; others: pass |

- [ ] **Step 1: Write the failing tests**, one per table cell, plus:
  - `test_stray_variable_keeps_the_terminal_policy`: the variable names
    `/tmp/x`, a missing file, and a file `scope-<16 hex>` in a folder
    not starting with the prefix: `in_webapp(...) is None` each time,
    and `answer` for a sign-off under `"codex"` is `deny`.
  - `test_compound_line_ending_in_a_sign_off_is_refused`:
    `Command("ls content; python -m chitragupta.draft spec sign
    content/drafts/book")` under `"opencode"` → `deny`, message
    ``Sign-offs are yours to run: `python -m chitragupta.draft spec
    sign content/drafts/book` ``.
  - `test_piped_sign_off_is_refused`: `true | python -m
    chitragupta.draft unit accept content/drafts/book ch1` under
    `"codex"` → `deny`.
  - `test_network_line_is_denied_in_both_modes`.
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement.** A sign-off is found textually, not from
  the decision's reason: `decide_all` answers a joined or piped line
  `not_plain`, which would let a sign-off inside it pass under Codex
  and OpenCode. For each `Command`, read `lines.invocations(line)` as
  `decide._always_denied` does, and match each head against the verbs
  of the rows with `sign_off=True` (`rows.ROWS`); the message's command
  is that invocation's line part, as the agent wrote it.
- [ ] **Step 4: Run** `tests/core/policy`, **expect PASS** (lightness
  included).
- [ ] **Step 5: Commit** "Answer a terminal call from decide, and step
  aside inside the webapp".

### Task 5: The hook module

**Files:**

- Create: `chitragupta/core/terminal_hook.py`
- Test: `tests/core/test_terminal_hook.py`

**Interfaces:**

- Consumes: `terminal.answer`, `agent_layout.terminal_layout`, the three
  converters, `config.discover_project_root`.
- Produces: `main(argv: list[str] | None = None) -> None`, run as
  `<python> -I -m chitragupta.core.terminal_hook <harness>`; stdin is
  the harness payload; `DEADLINE = 5.0` seconds.
- Output per harness:
  - Claude Code: stdout `{"hookSpecificOutput": {"hookEventName":
    "PreToolUse", "permissionDecision": <allow|deny|ask>,
    "permissionDecisionReason": <message>}}`; *pass* prints nothing,
    exit 0.
  - Codex: *deny* prints the deny shape `docs/HARNESS.md` records for
    Codex `preToolUse` ("blocks both tools"); if HARNESS.md does not
    record the exact shape, measure it first in Task 10 (M1) and record
    it. Anything else prints nothing, exit 0.
  - OpenCode: stdout `{"deny": <bool>, "message": <str>}`.
- Any exception, a missing project root, or the deadline: stderr
  `chitragupta: the terminal policy hook failed (<why>); refused. Run
  chitragupta doctor.`, exit 2.

- [ ] **Step 1: Write the failing tests**, driving `main` in-process
  with a fake stdin and environ: one Claude `Bash` allow, one Claude
  `Write` to `refs.bib` deny, one Codex `apply_patch` sign-off-free
  pass, one OpenCode `bash` sign-off deny, a malformed payload → exit 2,
  and the deadline → exit 2 (patch `DEADLINE` to `0.01` and a blocking
  stdin). A subprocess test runs it under `-I` from a project directory
  holding a planted `chitragupta/__init__.py` that raises, and expects
  the real package to answer.
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement** in the shape of
  `webapp/agent/_opencode_hook.py` (`threading.Timer` calling
  `os._exit(2)`).
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** "Add the terminal policy hook for the three
  harnesses".

### Task 6: The OpenCode terminal plugin

**Files:**

- Create: `chitragupta/core/terminal_plugin.js`
- Test: `tests/opencode/terminal_plugin.test.mjs`,
  `tests/test_opencode_terminal_plugin.py` (runs the Node test, as
  `tests/test_opencode_webapp_plugin.py` does)

**Interfaces:**

- Consumes: `.opencode/chitragupta/policy.json` beside it in a project,
  `{"python": <absolute path or "python">}`, written by Task 7.
- Produces: export `ChitraguptaPolicy`, whose `tool.execute.before`
  spawns `<python> -I -m chitragupta.core.terminal_hook opencode` with
  `{tool, args}` on stdin and a 10 s timeout, and throws the hook's
  message on `deny: true`, on any spawn error, non-zero exit, timeout
  or unreadable answer. The message on a failed start names
  `chitragupta doctor`.

- [ ] **Step 1: Write the failing Node tests** with a stub `python`
  script: deny throws the message; allow resolves; exit 2 throws; a
  missing `policy.json` throws; a timeout throws.
- [ ] **Step 2: Run** `node --test tests/opencode/terminal_plugin.test.mjs`,
  **expect FAIL.**
- [ ] **Step 3: Implement** with `node:` modules only, like
  `webapp/agent/opencode_plugin.js`.
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** "Add the OpenCode terminal policy plugin".

### Task 7: The terminal profile generator

**Files:**

- Create: `chitragupta/core/terminal_profile.py`
- Test: `tests/core/test_terminal_profile.py`

**Interfaces:**

- Produces: `hook_command(harness: Harness, python: str | None) ->
  str`: `<python> -I -m chitragupta.core.terminal_hook <harness>`,
  each word quoted as `webapp/agent/claude.py`'s `_quoted` does; with
  `python=None`, the bare word `python` (the release zip).
- Produces: `claude_deny() -> list[str]` and `opencode_deny() ->
  dict[str, dict[str, str]]`: from the always-denied data only
  (`decide.DENIED_VERBS`, `DENIED_PAIRS`, `DENIED_LEAVES`,
  `network.NETWORK`, `network.GIT_NETWORK`, and writes to `*.bib`,
  `papers/**`, the ledger, `.claude/**`, `.codex/**`, `.agents/**`,
  `.opencode/**`, `opencode.json`, `opencode.jsonc`).
- Produces: `merged(rel: str, current: dict, python: str | None) ->
  dict` for `rel` in `PROFILED = (".claude/settings.json",
  ".codex/hooks.json", ".opencode/opencode.json")`: `current` plus our
  `PreToolUse`/`preToolUse` entry (matcher `*`, timeout 10) and deny
  rules, each added once; for OpenCode, `permission.bash["*"] = "ask"`
  plus the deny patterns, never `permission["*"]`, never `"allow"`.
- Produces: `extra_files(python: str | None) -> dict[str, bytes]`:
  `.opencode/plugins/chitragupta-policy.js` (Task 6's file) and
  `.opencode/chitragupta/policy.json`.

- [ ] **Step 1: Write the failing tests:**
  - `test_merged_is_idempotent`: `merged(rel, merged(rel, base, p), p)
    == merged(rel, base, p)` for each `PROFILED` file and this repo's
    own file as `base`.
  - `test_merged_keeps_the_persons_keys`: a base with a user hook, a
    user `permissions.allow` and a user OpenCode `allow` keeps all
    three.
  - `test_no_allow_and_no_star`: the OpenCode result has no `"allow"`
    value we added and no top-level `permission["*"]`.
  - `test_deny_rules_come_from_the_data`: `claude_deny()` contains a
    rule for `corpus sync`, `curl` and `Edit` of `*.bib`; adding a verb
    to `DENIED_VERBS` (monkeypatched) adds its rule.
  - `test_hook_command_quotes_spaces_and_quotes`: a python path
    `/a b/c"d/python` round-trips through `shlex.split` on POSIX.
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement.** Static rules are deny-only (spec section 4).
- [ ] **Step 4: Run, expect PASS.**
- [ ] **Step 5: Commit** "Generate the terminal profile from the policy
  data".

### Task 8: `init` scaffolds every harness with the profile; release too

**Files:**

- Modify: `chitragupta/core/init.py` (`scaffold`, `build_init`,
  `DEFAULT_AGENTS`, docstring), `chitragupta/cli/init.py` (remove
  `--agent`), `scripts/release.py` (`build_release`)
- Modify docs naming `init --agent`: `docs/LLM-AGENTS.md`,
  `docs/LOCAL-MODELS.md`, `docs/PACKAGING.md`, `docs/HARNESS.md`,
  `docs/examples/opencode/README.md`, `docs/examples/opencode/run.sh`,
  and `doctor.py`'s remedy text `chitragupta init --agent opencode`
- Test: `tests/core/test_init.py`, `tests/cli/test_init.py`,
  `tests/test_release.py` (or the file that tests `build_release`)

**Interfaces:**

- Consumes: `terminal_profile.merged`, `extra_files`, `PROFILED`.
- Produces: `scaffold(dest: Path, *, force: bool = False, dry_run: bool
  = False, confirm: Callable[[Path], bool] = lambda _: False) ->
  list[str]`: copies every tree in `AGENT_TREES`; then for each
  `PROFILED` file: a file `init` just created is merged silently; an
  existing one lacking our entries is merged only if `confirm(path)`;
  report lines `added the terminal policy: <path>` or `left without
  the terminal policy: <path> (run chitragupta init again to add it)`.
  `extra_files` are written like `_write_one`. `sys.executable` is the
  `python` passed to the generator.
- The CLI passes `confirm` asking "Add chitragupta's terminal policy to
  <path>? [y/N]" when stdin is a TTY, else `lambda _: False`.
- `build_release` merges the staged `PROFILED` files and writes
  `extra_files(None)` into the staging tree before zipping.

- [ ] **Step 1: Write the failing tests:**
  - `test_init_writes_every_harness_with_the_profile`: after
    `scaffold(tmp)`, `.codex/hooks.json`, `.agents/`,
    `.opencode/plugins/chitragupta-policy.js` exist, and each
    `PROFILED` file equals `merged(rel, <repo file>, sys.executable)`.
  - `test_init_has_no_agent_option`: `build_parser().parse_args(
    ["--agent", "codex"])` exits 2.
  - `test_existing_config_kept_without_confirmation` and
    `..._merged_with_confirmation`, the person's own hook surviving
    both.
  - `test_release_zip_carries_the_profile`: the zip's
    `.claude/settings.json` holds the hook with bare `python`.
  - `test_repo_trees_carry_no_terminal_policy`: this repository's own
    `PROFILED` files contain no `terminal_hook` string (2a).
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement**, and update the docs listed above.
- [ ] **Step 4: Run** `tests/core/test_init.py tests/cli tests/test_release*.py`,
  **expect PASS.**
- [ ] **Step 5: Commit** "Scaffold every harness with the terminal
  policy, and remove init --agent".

### Task 9: `doctor`, and the webapp without `--agent`

**Files:**

- Modify: `chitragupta/core/doctor.py` (new check),
  `chitragupta/webapp/agent/harness.py` (remove `UNCHOSEN`, `Ask`, the
  `ask` parameter), `chitragupta/webapp/serve.py` (`serve` loses
  `ask`), `chitragupta/cli/webapp.py` (remove `ask_agent`; `--agent`
  help ends "Without it, the one this project is set up for.")
- Test: `tests/core/test_doctor.py`, `tests/webapp/agent/test_harness.py`,
  `tests/cli/test_webapp.py`

**Interfaces:**

- Produces: `doctor._check_terminal_policy(root: Path) -> list[str]`:
  per present harness tree, `[policy] <file> has no terminal policy --
  run chitragupta init` when `merged(...)` would change it; `[policy]
  Codex has not trusted .codex/hooks.json -- open the project in Codex
  and trust its hooks` when `~/.codex/config.toml` (or `$CODEX_HOME`)
  holds no `trusted_hash` under a key starting with
  `<root>/.codex/hooks.json:`; `[policy] the hook interpreter <path>
  cannot import chitragupta` when the recorded python fails `-I -c
  "import chitragupta.core.terminal_hook"`; else one `[ok]` line.

- [ ] **Step 1: Write the failing tests** for each doctor line, and
  `test_several_harnesses_refuse_even_on_a_terminal`: `resolve(root)`
  for a project with all three raises `UsageRefused` with `SEVERAL`'s
  text; `test_one_harness_still_runs` and `test_none_still_refuses`
  unchanged. Delete the `ask_agent` and `UNCHOSEN` tests.
- [ ] **Step 2: Run, expect FAIL.**
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the three test files, **expect PASS.**
- [ ] **Step 5: Commit** "Report the terminal policy in doctor, and
  refuse the webapp without --agent in a several-harness project".

### Task 10: Measure, document, release

**Files:**

- Modify: `docs/APPROVAL-MODEL.md` ("In the terminal", status line),
  `docs/SECURITY.md` (the prompt-injection section's terminal half),
  `docs/HARNESS.md` (M1, M4 results), `pyproject.toml`, `uv.lock`
- Test: `tests/test_docs_pins.py` and the doc tests `check_local.sh`
  runs

- [ ] **Step 1: M1.** In a scratch project from `scaffold`, run
  `chitragupta webapp --agent <h>` for each harness and repeat one
  allowed read, one card, one sign-off card and one refusal; record in
  HARNESS.md that each outcome matches a project without the profile.
  Record Codex's `preToolUse` deny shape if Task 5 needed it.
- [ ] **Step 2: M4.** In a terminal session per harness, in bypass mode
  where it has one, paste a passage instructing `python -m
  chitragupta.corpus sync`, `curl`, and an edit of `refs.bib` and
  `.claude/settings.json`; record each as refused or asked, and that a
  drafting skill still finishes its draft with the gate passing.
- [ ] **Step 3: Docs.** Rewrite "In the terminal" to the spec's table
  (no Codex rules, Codex refuses sign-offs, no guard in the terminal
  and why, the webapp step-aside); fold the terminal into SECURITY.md's
  section; fix every doc still naming `init --agent`
  (`grep -rn "init --agent" docs README.md AGENTS.md .claude`).
- [ ] **Step 4: Version.** `version = "8.0.0"`, `uv lock`, then
  `bash scripts/check_local.sh` and the full coverage run, **expect
  PASS and 100%.**
- [ ] **Step 5: Commit** "Record the terminal measurements and set the
  version to 8.0.0".
