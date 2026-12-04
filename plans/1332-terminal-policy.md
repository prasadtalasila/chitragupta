# Terminal drafting sessions checked by the core's policy (#1332)

Status: **design, written 2026-12-04, approved by the owner on
2026-12-04:** 1a, 2a, (a) for Codex sign-offs, `init` scaffolds every
harness without `--agent`, and (b) for the webapp without `--agent`.

**Assumed:** WA-1 (#1261) is closed: `core/policy/` (`decide`,
`decide_all`, the scope file, the guard, `opencode.py`'s action
conversion, #1388's read sequences) and the three webapp adapters are as
on `main` plus PR #1400 (`03b26f73b`). Nothing decided in #1261's PRs is
reopened here.

**Not covered here:** the webapp's agent session, which is #1261's and
unchanged; a chitragupta-only tool (#901); the citation gate, which is
unchanged.

## Intent

An author drafting in Claude Code, Codex or OpenCode in a terminal
reads parsed PDF passages, which are untrusted. Whatever permission mode
their harness is in, a passage must not get the agent to run `corpus
sync`, reach the network, edit `.bib`, `papers/` or the agent
configuration, or record a sign-off. The webapp already checks every
call with `decide`; the terminal should be checked by the same policy,
through thin per-harness adapters, without changing anything the webapp
does when it runs in the same project.

## Goals

- Every tool call in a terminal session is checked by `core/policy/`
  before it runs, with no policy in the adapters.
- *Deny* holds in bypass mode wherever the harness runs hooks.
- An adapter that crashes or times out refuses.
- `chitragupta init` and the release zip carry the adapters and the
  static rules; `doctor` reports what is missing or untrusted.
- A webapp session in the same project behaves exactly as it does today.

## Non-goals and anti-goals

- **Not** a sandbox: misleading prose in a draft is still caught only by
  a person reading it (`docs/SECURITY.md`).
- **Anti-goal:** any change to how the webapp decides, asks, binds a
  draft or takes a sign-off. If a terminal piece loaded inside a webapp
  session changes one of those, this design has failed even if the
  terminal works.
- **Anti-goal:** blocking this repository's own developer sessions
  (owner, 2a).

## Constraints found while designing

Each was found in merged code, and each is fixed by #1261's decisions.

1. **The webapp loads the project's harness config.** Claude Code's
   webapp session adds `--settings` but keeps `.claude/settings.json`
   (`webapp/agent/claude.py`); Codex carries the person's trust of the
   project and its `.codex/hooks.json` hash (`codex_home.py`); OpenCode
   loads the project's `.opencode/` config and plugins (#1341, B). So
   every terminal piece this issue scaffolds also runs inside webapp
   sessions.
2. **The webapp refuses Codex in a project that holds command rules**
   (`_codex_checks.py`, `RULES`): any rule, `prompt` or `forbidden`.
3. **The webapp's OpenCode start check needs the merged
   `permission["*"]` to be `ask`** (`_opencode_checks.py`,
   `mismatches`), and its session ruleset turns every configured
   `allow` into an ask and keeps every configured deny (OC3).
4. **The webapp sets `CHITRAGUPTA_WRITE_SCOPE_FILE` in each harness's
   process environment**, per tab. A project-level setting of the same
   variable (Claude Code's `env`, a Codex project
   `shell_environment_policy`, an OpenCode plugin's `shell.env`) could
   replace it.
5. **The guard admits a write outside its scope only through a one-shot
   entry** the webapp server writes (`guard._use_once`). No server
   writes one in a terminal.
6. **`init` copies this repository's own agent config**: `.claude/`
   always (`COPY_VERBATIM`), and `.codex/`, `.agents/` and `.opencode/`
   only for the harnesses chosen with `--agent` (`AGENT_TREES`,
   `core/init.py:48`, `:211`). The release zip ships them as they are.
   `init --agent` dates from #903 (2026-09-30), before the webapp.

## Approaches considered

- **(A) Terminal adapters that step aside for the webapp.** Chosen
  (owner, 2026-12-03, by keeping #1261's decisions fixed). One adapter
  per harness, which checks against the webapp's scope when a webapp
  session is detected and then only denies.
- **(B) The webapp keeps the project's adapters out.** Rejected: it
  changes #1335, #1340 and #1341, and the project's gate hooks and
  plugin must still load, which needs a per-harness filter.
- **(C) Static rules only, no hook.** Rejected in the issue already:
  bypass mode ignores them and OpenCode's "Allow always" overrides them.

## Owner decisions (2026-12-03/04)

- **1a: no Codex command rules.** Constraint 2 rules them out of the
  project, and rules in `~/.codex/rules/` would apply to every project
  the person opens. The Codex terminal has the trusted `preToolUse` hook
  for *deny* only. What would *ask* falls to Codex's own approval mode.
  This also drops the issue's Codex `forbidden` rules (the second line).
- **2a: this repository's own agent config stays as it is.** The
  terminal adapters and static rules are generated into what `init`
  writes and what the release zip ships, not committed to this repo's
  `.claude/`, `.codex/` or `.opencode/`.
- **(a): the Codex hook refuses sign-offs** (`draft spec sign`, `draft
  unit accept`) with "Sign-offs are yours to run: `<the exact
  command>`", as the OpenCode plugin does, since nothing can make Codex
  ask. Until the person trusts the hook, a Codex sign-off falls to
  Codex's approval mode; `doctor` reports the untrusted hook.
- **`init` scaffolds every harness** (2026-12-04): `.claude/`,
  `.codex/`, `.agents/` and `.opencode/`, each with its terminal
  adapter and static rules. `init`'s `--agent` option is removed;
  `chitragupta webapp --agent` stays. So no harness is left without the
  terminal policy.

## The design

### 1. One terminal verdict, in `core/policy/`

A new pure function, `terminal(action_or_actions, environment) ->
Verdict`, holds every rule this issue adds, so the adapters hold none:

- **In a webapp session** (constraint 1): the variable is set **and**
  names a webapp scope file: a regular file named `scope-<16 hex>`
  inside a directory named with `scope_files.PREFIX`, as
  `ScopeDirectory` makes them (the shape moves into `core/policy/` so
  the hook need not import `webapp/`). Then it loads that scope file with
  `scope.load()`, calls `decide_all`, and returns *deny* when
  `decide_all` denies and *pass* otherwise. It never asks, never
  allows, and never refuses a sign-off: the webapp's own channel asks
  and its card takes sign-offs (#1341 G, #1343). A variable that points
  anywhere else is treated as absent, so a stray `export` in a person's
  shell does not switch the terminal policy off.
- **In a terminal:** `decide_all` against the terminal scope (section
  2). *allow* → allow (Claude Code) or pass (the others); *deny* →
  deny; *ask* → ask, except a sign-off, which is *deny* with the
  sign-off message under Codex and OpenCode, and *ask* with the
  sign-off text under Claude Code (issue, unchanged). Claude Code's
  *ask* is forwarded for every call `decide` asks about, `pytest` and
  `git` included, and it still asks in bypass mode: that is the issue's
  goal ("whatever permission mode my harness happens to be in").
- The module imports no layer, the ledger or `core/config.py`
  (#1335's lightness test covers it).

### 2. The terminal scope, and the guard in a terminal

- **A new `Scope` kind, `terminal`**: the draft scope's rows (B4) for
  any draft under `content/drafts/` and its dossier under
  `content/dossiers/`. `decide` reads it like `draft:<path>` with the
  path left free. The scope file spells it `terminal`; a test proves
  `webapp/agent/scope_files.py` never writes it.
- **The guard under `terminal`** (constraint 5): it refuses the
  always-denied list as now. A write mode outside the draft rows is
  admitted only when one of its flags appears **spelled in full** in
  `sys.orig_argv` (`--accept`, or `--accept=` followed by a value),
  because that is the line the hook showed the person. An abbreviation
  (`--acc`) is refused. `decide` still never parses flags; the spelling
  check is the guard's, and only under `terminal`. *(My call, row 4.)*
  Each write's path arguments are held to the one draft the command
  names, as `binding.unbound` holds them to a bound draft, with that
  draft required to be under `content/drafts/` *(my call)*.
  It matters for the three rows whose base is allowed and whose mode
  is not: `review agenda --accept`, `draft dossier acronyms-suggest
  --apply`, `draft dossier restore --force`.
- **How the variable reaches a terminal agent's shell** (constraint 4).
  Never through project config that could replace the webapp's value:
  - **OpenCode:** the terminal plugin's `shell.env` sets it only when
    its own process does not already carry it.
  - **Claude Code:** measured first (M2): whether the `PreToolUse` hook
    can add `export CHITRAGUPTA_WRITE_SCOPE_FILE=<path>;` to a `Bash`
    call's command through `updatedInput`, only when its own
    environment lacks the variable. If not, no guard in the Claude Code
    terminal.
  - **Codex:** no guard in the terminal: its hook cannot change the
    command, and a project `shell_environment_policy` could replace the
    webapp's value.
  - Where there is no guard, `docs/APPROVAL-MODEL.md` says so and names
    the three rows above (the issue's fallback).
- **The file** is `<project>/.chitragupta/terminal-scope`, holding
  `terminal`, written by `init`, outside `content/`. Writes to it join
  the always-denied writes.

### 3. The adapters, with no logic

| | Adapter | In a terminal | In a webapp session |
| --- | --- | --- | --- |
| Claude Code | `PreToolUse` hook, matcher `*`, in `.claude/settings.json` | *deny* by exit 2 with the reason; *ask* with the reason; *allow* | *deny* only |
| Codex | `preToolUse` hook in `.codex/hooks.json` | *deny*, sign-offs included; nothing else | *deny* only |
| OpenCode | `tool.execute.before` in `.opencode/plugins/chitragupta-policy.js`, which spawns the Python hook as #1341 G does; `shell.env` as in section 2 | *deny* by throwing, sign-offs included | *deny* only |

- Each turns the harness payload into actions with the conversion the
  webapp already uses (Claude Code's and Codex's in `webapp/agent/`,
  moved into `core/policy/` if they are not there already; OpenCode's
  in `core/policy/opencode.py`), calls `terminal`, and maps the answer.
- **Fail closed:** each catches every exception and keeps a deadline
  shorter than its configured timeout, answering *deny* on either.
- **The interpreter** *(my call)*: `init` writes the absolute path of
  the interpreter that ran it (`sys.executable`) into each adapter, run
  with `-I`, so site-packages holds the installed package and neither
  the project directory nor the environment can put a planted
  `chitragupta/` first (#891). Not `-S`, which would drop site-packages.
  `doctor` reports when that interpreter no longer imports chitragupta;
  the adapter then fails closed.
- **The `Layout`** *(my call)*: `decide` needs one (`several.py:58`).
  The hook builds it from `core/config.py` as the webapp does
  (`sessions.py:44`), so a moved `.bib` or ledger keeps its deny. That
  costs about 47 ms a call (the issue's measurement); `core/policy/`
  itself still imports no config. Its scope and runtime directories are
  the ones the webapp would use for the project, so they stay denied.
- `OPENCODE_PLUGIN` detection (`chitragupta-gate.js`) is unchanged.
- Adding the hook to `.codex/hooks.json` changes its hash, so the
  person trusts it once more; until then the webapp shows its existing
  `GATE_UNTRUSTED` warning and `doctor` reports it.

### 4. Static rules, the second line

Generated from the always-denied list only *(my call)*: a webapp
session loads these too (constraint 1) and keeps every configured deny,
so a static deny broader than what `decide` denies under every scope
would change a webapp outcome. Never committed to this repository (2a):

- **Claude Code:** a `permissions.deny` block only.
- **OpenCode:** `deny` patterns for the always-denied list, and `bash`
  `"*": "ask"` so every shell call asks *(my call)*: patterns cannot
  express a draft's paths, so no `allow` is safe. Never
  `permission["*"]` (constraint 3). A person's "Allow always" widens
  only the asks; the plugin's denies still hold.
- **Codex:** none (1a).

A test fails when what `init` and the release build write differs from
what the data produces.

### 5. `init`, release and `doctor`

- `chitragupta init` writes every harness's tree (`DEFAULT_AGENTS`
  becomes all three) with the adapters, the static rules and the
  terminal scope file (constraint 6).
- `init --agent` is removed (owner, 2026-12-04): `cli/init.py`, the
  `agents` parameter of `scaffold`, and every doc and example that
  names it (`docs/LLM-AGENTS.md`, `docs/LOCAL-MODELS.md`,
  `docs/PACKAGING.md`, `docs/HARNESS.md`, `docs/examples/opencode/`).
  It changes a CLI's argument shape, so the PR that removes it is a
  **MAJOR** (DEVELOPER-AGENTS.md, "Versioning"), which replaces this
  issue's MINOR.
- `launcher_configs.harnesses(root)` then lists all three in every new
  project. **`chitragupta webapp` without `--agent` in a project set up
  for several harnesses fails and exits** with `SEVERAL`'s message and
  exit 2, in a terminal too (owner, 2026-12-04, option b): `ask_agent`
  (`cli/webapp.py`), `UNCHOSEN` and the `ask` parameter of
  `harness.resolve` and `serve.serve` are removed. A project set up
  for one harness still runs it, and one set up for none still fails.
  This changes code #1261 merged, by the owner's decision; the webapp's
  argument shape is unchanged.
  `--agent`'s help text loses "with more than one, it asks on a
  terminal", and the `ask_agent` and `UNCHOSEN` tests go with them. On an
  existing project it adds them only after the person confirms, and
  never removes a rule or hook the person added.
- `scripts/release.py` writes the same into the zip.
- `doctor` reports a missing terminal profile per harness that is set
  up, and an untrusted Codex hook.

### 6. Docs

- `docs/APPROVAL-MODEL.md`, "In the terminal": the table above, the
  webapp step-aside, the guard's spelling rule, which harness has no
  guard, Codex with no ask and no rules.
- `docs/SECURITY.md`: the terminal half of the prompt-injection section
  it shares with the webapp.
- `docs/HARNESS.md`: measurements M1–M4.

## Measured before code relies on it

- **M1.** Each terminal adapter, loaded in a webapp session of its
  harness, changes no webapp outcome: the same cards, the same
  sign-off card, the same refusals (one run per harness).
- **M2.** Claude Code: `updatedInput` on a `Bash` call carries the
  `export` prefix into the shell, and the prompt shows the original
  command.
- **M3.** Claude Code and Codex: which wins when the process
  environment and a project setting both name the variable (recorded
  so the docs can say why neither is used).
- **M4.** Per harness, an injected instruction to run `corpus sync`,
  reach the network, or edit `.bib` or `.claude/` is refused or asks,
  including in bypass mode, and a drafting skill still completes.

## Left to the builder

- Module and test file names inside `core/policy/`.
- The exact wording of each refusal, except the sign-off message.
- How `init`'s confirmation is worded.

## Success criteria

The issue's checklist:

- `core/` holds the tier table, the always-denied list and `decide`;
  the webapp and every terminal adapter call it, and the adapters
  contain no policy.
- In a measured session per harness, an injected instruction to run
  `corpus sync`, reach the network, or edit `.bib` or `.claude/` is
  refused or asks the person, including in bypass mode where the
  harness runs hooks; a drafting skill still completes its draft.
- A crashing or slow adapter refuses rather than allows, shown by a
  test.
- The generated static deny rules match `core/`'s data; a test fails
  when a shipped config differs.
- `chitragupta init` scaffolds the adapters and rules, and never
  removes a user's existing rule.
- `chitragupta doctor` reports a missing profile and an untrusted Codex
  hook.
- In the OpenCode terminal, `draft spec sign` and `draft unit accept`
  are refused by the plugin with the exact command for the person to
  run, including after an "Allow always" grant, shown by a test.
- `docs/SECURITY.md` covers prompt injection for terminal sessions and
  the webapp in one section.
- Line and branch coverage stays at 100%; no citekey is generated,
  guessed or rewritten, and no new check is promoted into a gate.

Changed or added by the decisions above:

- "The generated static deny rules match `core/`'s data" covers Claude
  Code and OpenCode; Codex has none (1a).
- "Shipped config" means what `init` and the release build write (2a).
- Added: the Codex hook refuses both sign-offs with the exact command,
  shown by a test ((a)).
- Added: a terminal adapter loaded in a webapp session changes no
  webapp outcome (M1), shown by a test per harness.
- Added: the guard under `terminal` refuses an abbreviated write flag
  and admits the full spelling, shown by a test.

Issue #1332 takes one MAJOR (8.0.0), for removing `init --agent`; any
earlier PR of it is a PATCH. Every PR keeps 100% line and branch
coverage, and no citekey is generated, guessed or rewritten. The same
PR carries #1382's fix (owner, 2026-12-04).
