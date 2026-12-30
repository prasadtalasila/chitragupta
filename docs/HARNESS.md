# 🔌 Harnesses: one citekey gate on Claude Code, Codex and OpenCode

Status: **implemented** for all three, in a terminal and in the webapp's
Agent pane. Continue has no hook, plugin or webapp support here, and
none is planned: `init` writes nothing for it.

This page records how the gate is enforced on each agent harness, what
it cannot see, the measured facts the code relies on, and which designs
were turned down, for anyone adding a harness or changing a launcher. It
assumes [HOOKS.md](HOOKS.md), whose three-layer rule (checks, adapters,
launcher) it extends.

## 🎯 Why more than one harness

Nothing under `chitragupta/` calls a language model, so the package is
harness-neutral. Supporting only Claude Code would shut out a researcher
without a subscription, and one who keeps the corpus on their own
hardware and runs a local model through Codex or OpenCode. A small local
model is the one most likely to fabricate a citekey, so another harness
is supported only if the one binding rule is exactly as strong there.

Each needed its own work. Codex edits through `apply_patch`, whose
payload carries patch text and no `file_path`, so a hook written for
Claude Code finds no path there and lets the write through. OpenCode
reads none of `.claude/settings.json`.

## 🧱 The design: three checks over one gate

Every check calls `chitragupta/core/draft/citation_gate.py`. No gate logic is
copied into a skill, a hook launcher or a plugin.

1. **Self-check (asked).** Before presenting, each skill runs
   `python -m chitragupta.draft gate` on its own draft and fixes what it
   reports.
2. **Mandatory check (enforced).** A thin per-harness launcher runs the
   same hook scripts, in `.claude/hooks/`, on every write to a draft
   made through the harness's own file tools. The model cannot skip it,
   and is told to fix the key before it moves on.
3. **Last check.** `draft render` runs the gate before producing any
   format. Pandoc alone would print a warning and write the document.

- **The hooks read one extra payload shape**, `apply_patch` patch text,
  which Codex and OpenCode share (OpenAI's V4A grammar);
  `.claude/hooks/patch_paths.py` parses it. Every draft a patch adds,
  updates or moves is gated. A patch that mentions `content/drafts/` but
  whose headers cannot be read is **blocked**.
- **The OpenCode plugin is a transport.** It turns OpenCode's tool
  arguments into the payload the hooks already read, pipes it to
  `citation_gate_hook.py` and then `style_check_hook.py`, and hands the
  verdict and any style notes back. If the gate hook cannot run at all,
  it refuses a write that names a draft.
- **A liveness warning covers the hook that never fires.** `draft gate`
  run by hand warns about a draft no hook has checked since it last
  changed. It never changes the gate's exit code.

## 🗂 What each harness enforces

| Harness | Self-check | Mandatory check | Last check |
| --- | --- | --- | --- |
| Claude Code | the skill runs `draft gate` | `PostToolUse` hook on Write and Edit, after the write | `draft render` |
| Codex | the skill runs `draft gate` | `PostToolUse` hook on `apply_patch`, after the write, once the project's hooks are trusted and only if the model server passes `apply_patch` through (llama.cpp does not: [LOCAL-MODELS.md](LOCAL-MODELS.md)) | `draft render` |
| OpenCode | the skill runs `draft gate` | plugin on `tool.execute.after`, after the write | `draft render` |

None of them sees a write through the shell, such as
`echo ... >> content/drafts/x.md`. `draft render` refuses the draft, and
the skill's own `draft gate` run warns that no hook checked it. A person
copying text straight out of the raw draft file is outside every check.

Around the gate, each harness also gets:

| | Claude Code | Codex | OpenCode |
| --- | --- | --- | --- |
| Prose findings after a write | hook | hook; whether the note reaches the model is not measured | plugin |
| Session-start preflight | hook | hook | none |
| Token total at the end of a turn | hook | hook | plugin |
| Terminal policy, in an `init` project ([APPROVAL-MODEL.md](APPROVAL-MODEL.md#in-the-terminal)) | allows, asks or refuses each call | refuses; an *ask* falls to Codex's approval mode | refuses; an *ask* falls to OpenCode's prompt |
| Webapp's Agent pane | any version | 0.173.0 or later | 1.19.6 or later, with `rg` on `PATH` |

In the webapp the two version floors are the releases its adapters were
measured against, checked before the server starts. A conversation's
model and effort are chosen with its first message and fixed after it:
Claude Code takes them as `--model` and `--effort`, Codex with each
`turn/start`, OpenCode as the prompt's model and variant. The webapp runs
no OpenCode subagent: its rules deny `task`.

## 🔢 The end-of-turn token hook

`chitragupta draft tokens show` reports what each session spent per
draft ([CLI.md](CLI.md#-chitragupta-draft-tokens)). Every writing and
revising skill ends with `draft tokens mark`, which names the draft; a
hook at the end of every turn appends a `checkpoint` line with the
session's running total, so the model calls after the mark are counted
too. In the webapp, the server writes a `start` line as a turn begins and
marks each turn that ends with a draft bound, and a `mark` an OpenCode
agent runs there reads the webapp's own OpenCode database, never yours.
All read the harness's own session log and write `content/tokens.jsonl`,
never prompt or response text.

| Harness | What runs at the end of a turn | Where it is registered | What it needs |
| --- | --- | --- | --- |
| Claude Code | `.claude/hooks/token_hook.py` as a `Stop` hook | `.claude/settings.json` | nothing more |
| Codex | the same script as a `Stop` hook | `.codex/hooks.json` | a **trusted** project: run `codex` in it once interactively and trust it, or pass `codex exec --trust` once |
| OpenCode | `.opencode/plugins/chitragupta-tokens.js`, which runs the same script on `session.idle` | the plugin file, which OpenCode loads from `.opencode/plugins/` | nothing more |

The hook never blocks a turn and never prints: it catches every error and
exits 0.

**A project scaffolded before 9.14.0** has none of this. Run
`chitragupta init` in it again: it creates the two files it lacks, which
is all OpenCode needs. For Claude Code and Codex, answer `y` where it
asks to add the hooks and terminal policy to `.claude/settings.json` and
`.codex/hooks.json`: it appends each shipped hook entry your config does
not already name, the `"Stop"` entry among them, after your own entries,
and leaves every other file as it was. Codex then needs its hooks
trusted again.

**A session with no hook reads as a lower bound**, printed with `≥`: the
calls after its last `mark` are missing. The `≥` goes if the next line is
a `start` that shows nothing was spent after that mark, as the webapp's
next turn can. On Codex and OpenCode a `mark`
run as a session's first command records 0, because neither harness has
logged a count by then.

**The hook runs the `python` on the harness's `PATH`.** Codex runs its
hooks through a login shell, so whatever the shell's start-up files put
first on `PATH` is what runs. An older chitragupta there has no `tokens`
module, and the hook then does nothing, silently; the
[preflight](HOOKS.md#-the-session-preflight) reports that version.

## 📂 Skills: one copy per harness

Each skill's `SKILL.md` exists once per harness, and each copy names
that harness's own tools ("use `Edit`, never `Write`" on Claude Code,
"patch with `apply_patch`" on Codex, "`edit`, never `write`" on
OpenCode), so a model reads a complete instruction where it acts.

```text
<project root>
├── AGENTS.md                      # all harnesses read it
├── .claude/
│   ├── settings.json              # Claude Code's hook launchers
│   ├── hooks/                     # the hook scripts all three harnesses run
│   ├── agents/                    # Claude Code subagents
│   ├── skills/<name>/
│   │   ├── SKILL.md               # Claude Code wording
│   │   ├── references/            # this skill's detail, read on demand
│   │   ├── assets/                # template files a skill copies from
│   │   └── scripts/               # programs a skill runs
│   └── skills-common/references/  # detail several skills share
├── .agents/
│   └── skills/<name>/SKILL.md     # Codex wording
├── .codex/
│   └── hooks.json                 # Codex's hook launchers → .claude/hooks/
└── .opencode/
    ├── opencode.json              # denies the unsuffixed skill names
    ├── plugins/chitragupta-gate.js    # and chitragupta-tokens.js
    ├── chitragupta/gate.js
    └── skills/<name>-opencode/SKILL.md  # OpenCode wording
```

| Harness | Skills it sees | Why only those |
| --- | --- | --- |
| Claude Code | `.claude/skills/*` | the only skills folder it reads |
| Codex | `.agents/skills/*` | the only project skills folder it reads (measured) |
| OpenCode | `.opencode/skills/*-opencode` | it also scans `.claude/skills/` and `.agents/skills/`, but `.opencode/opencode.json` denies those names (measured, 3 of 3 runs) |

OpenCode's copies carry a suffix because OpenCode keys skills by name
and loads every folder it scans (`.opencode/skills/`, and
`.claude/skills/` and `.agents/skills/` for compatibility) concurrently,
so among same-named copies the winner is in practice random. The `skill`
permission in `.opencode/opencode.json`, which filters the list the
model is shown, denies every unsuffixed name. The OpenCode copies refer
to one another by the suffixed names.

`chitragupta init` writes all four folders. `.claude/` is needed whatever
the harness: it holds the hook scripts and every shared skill file.

**The copies are edited by hand.** `tests/test_skill_harness_copies.py`
normalises each copy through `tests/fixtures/skill_harness_phrases.toml`,
which lists every phrase meant to differ, and requires the three results
to be identical, naming the first line that moved. It also checks that
no copy names another harness's tools and that the deny list names
exactly the unsuffixed skills; `chitragupta doctor` reports an OpenCode
project whose deny list is missing or incomplete. To change a skill,
change every copy, with a phrase-map entry for any wording meant to
differ. The step scans (`tests/test_skill_*_step.py`) read only
`.claude/skills/`.

### Developer-only skills

A skill for working on this repository rather than with the pipeline
(`demo-recorder`, `docs-updater` and `skill-bench` today) carries one
extra frontmatter field:

```yaml
metadata:
  audience: developer
```

It keeps its three copies and its deny rule, so every checkout's
harness offers it, but no distribution carries it: `chitragupta init`
and `scripts/release.py` skip any skill folder
`chitragupta/core/developer_skills.py` finds marked, scripts included.
`pyproject.toml` names every other skill folder one by one, because its
build backend cannot take a path back out of an included folder, so a new
user-facing skill needs three `include` lines, and
`tests/core/test_developer_skills.py` fails until it has them.

### Only `SKILL.md` is per harness

Everything else a skill uses exists once, under `.claude/`, and all three
copies name it by its path from the project root. That works because
every harness preloads only a skill's name and description, loads the
`SKILL.md` body when the skill is used, and leaves every other file for
the model to open by path. Codex resolves a relative path against the
skill's folder first, which is why the paths say they are from the
project root.

deep-research's agent definitions in `.claude/agents/` work the same
way: Codex does each agent's work itself and OpenCode dispatches a
`general` subagent, both following the agent's file by path.

This needs one rule: **a shared file names no skill and no harness
tool**, so a sentence that routes to another skill stays in `SKILL.md`,
where the phrase map and the suffix rule apply.
`tests/test_skill_references.py` checks that every path a `SKILL.md`
names exists, every shared file is named by some `SKILL.md`, no shared
file names a skill or a tool, and the Codex and OpenCode folders hold
`SKILL.md` and nothing else.

**Measured** with `bench/bench_skill_harnesses.py`, Tier 1, on freshly
scaffolded projects (Claude Code on `sonnet`; Codex 0.159.3 and OpenCode
1.18.34 on Qwen3.6-35B-A3B through llama-server): each harness loads a
skill and prints the first line of every `.claude/` file it names, and a
read counts only when that line matches.

| Harness | Loaded its own copy | `.claude/` reads that failed | Every named file read |
| --- | ---: | ---: | ---: |
| Claude Code | 10 of 10 | 0 | 10 of 10 |
| Codex | 10 of 10 | 0 | 7 of 10 |
| OpenCode | 10 of 10 | 0 | 7 of 10 |

Every shortfall was the local model listing fewer paths than the skill
names, or a run passing its time cap, never a read that was refused.

**A pointer alone is not enough for a step that must run.** With the
critique step reduced to "read `critique.md` and follow it", a Claude
Code run went straight to the gate. A pointer that also says the step
**is not done until the loop the reference describes has run** holds:
with the step inline, as such a pointer, and as a handoff to a separate
skill, 12 of 12 Claude Code runs in every arm reached the loop, logged a
critique entry and passed the gate. The local-model runs logged none in
any arm, so they could not tell the arms apart. All five genre writers
that carry the step use that pointer today
(`.claude/skills-common/references/critique.md`), and
`tests/test_skill_pregate_feedback_step.py` fails if one loses that
sentence or keeps a command, or the reference loses one.

**The render step is the other measured exception**: every pointer-only
run on all three harnesses opened
`.claude/skills-common/references/render-and-references.md` and ran its
steps. Otherwise, move rationale and detail into a reference and keep the
commands a step requires in `SKILL.md`.

## ➕ Adding a harness

It must have a hook or plugin that runs after its file tools write, and
that hands a refusal to the model. Then:

1. **Measure first.** Record the payload of each file tool on a real
   session, into `tests/fixtures/harness_payloads/`, with the version and
   the capture method.
2. **The launcher.** Register the scripts in `.claude/hooks/` in the
   harness's own config, or in a plugin that passes on a payload they
   already read. No gate logic goes there: a shape only the new harness
   has is read in `draft_target.py`, and a new output field belongs to the
   hooks' [output contract](HOOKS.md#-the-output-contract).
3. **The configs.** Add it to `HARNESSES` in
   `chitragupta/core/launcher_configs.py`, so the preflight, `doctor` and
   the liveness warning know it, and its folder to `HARNESS_TREES` in
   `chitragupta/core/init.py` and to `pyproject.toml`.
4. **The skills.** A `SKILL.md` copy of each, a column in the phrase map
   and in `tests/test_skill_harness_copies.py`.
5. **The token log.** A reader for its session log in
   `chitragupta/core/tokens/`, and its name in `token_hook.py`.
6. **The terminal policy.** Turn its calls into the policy's actions
   (`chitragupta/core/policy/`), and its config into
   `chitragupta/core/terminal_profile.py`.
7. **The webapp.** An adapter with the interface in
   `chitragupta/webapp/agent/adapter.py`, listed in `harness.py`. Every
   tool call must reach the server as a request, and one that does not
   must stop the turn.

## 🚫 Designs turned down, and why

Several look like the obvious fix. Most fail the same test: **can the
model skip it?**

- **An MCP server with gated `draft_write` / `draft_edit` tools, as the
  enforcement.** The model can still use its built-in edit tool or the
  shell, so on these three it would be a second write path to secure for
  no added guarantee. On Continue, which runs no hook on a tool call but
  can exclude its built-in tools, it *would* be the enforcement: writing
  only `content/drafts/`, reading only `content/`, the ledger read-only,
  stdio only.
- **The gate in a script each skill runs, instead of a hook.** The model
  decides whether to run it, and the model likeliest to skip the step is
  also the likeliest to fabricate. It is kept as the self-check only,
  which is already one CLI call.
- **A pre-write check inside the OpenCode plugin.** It would have to
  reproduce OpenCode's fuzzy `oldString` matching, inside the one
  component that must not drift. The plugin checks the file on disk after
  the write.
- **Rely on render alone.** It catches a fabricated key only at the end,
  and loses the model fixing it *in the draft, before moving on*.
- **A file watcher that quarantines bad drafts.** It races a person
  editing the same file, is invisible to the model, and needs
  platform-specific file-change APIs or polling.
- **A "closest match" suggestion in a refusal.** It invites the model to
  swap in a real key for a paper it never read, which passes the gate and
  so is worse than a fabricated key. Every refusal names the bad key and
  its line, and nothing else.
- **A git pre-commit hook.** `content/drafts/` is gitignored, so a draft
  is never committed.
- **Hand-kept copies of each skill with no check between them.** They
  would drift, and a copy that drifts on the gate step is a fabrication
  path. The phrase-map test is what makes the copies safe.
- **One harness-neutral wording, with a tool glossary in `AGENTS.md`.**
  Tried and replaced: it gives up exact tool names and asks the model to
  connect a phrase to a table in a file Claude Code does not load.
- **Generating the copies from one templated source.** The same protection
  as the phrase-map test, at the cost of a build step and a source nobody
  reads.
- **Relying on OpenCode's folder order, or
  `OPENCODE_DISABLE_EXTERNAL_SKILLS`.** There is no folder order, and a
  project cannot set the variable, so a user who forgets it gets a random
  mix.
- **A neutral folder for the hooks**, instead of `.claude/hooks/`: about
  28 test files of churn for no change in behaviour.

## 📚 Harness facts learned

- **Codex hooks** load from `<repo>/.codex/hooks.json` and fire on
  `PostToolUse` for `apply_patch`, with the patch in
  `tool_input.command`. The `{"decision": "block"}` output shape matches
  Claude Code's.
  ([Codex hooks](https://developers.openai.com/codex/hooks))
- **Codex skips project hooks until they are trusted**, each against its
  current hash, so a changed hook is skipped until trusted again. An
  untrusted gate looks like one that passed: a fabricated key landed with
  "Success", and only the hand-run gate's liveness warning said so.
  `chitragupta doctor` cannot recompute that hash, so for the terminal
  policy hook it reports only that a trust record exists. After
  `chitragupta init` rewrites the hook, trust it again in Codex.
- **A Codex hook runs in the session's working directory**, with no
  project-directory variable, so each launcher line walks up to
  `.codex/hooks.json`.
- **Codex reads skills from `.agents/skills/`**
  ([Codex skills](https://developers.openai.com/codex/skills)), and
  `AGENTS.md` natively. It cuts a `description` over 1,024 characters in
  what the model sees, so its end (often the "use X instead" routing) is
  lost; OpenCode keeps it whole.
- **OpenCode plugins** hook `tool.execute.before` and
  `tool.execute.after`; a throw in either reaches the model as the call's
  result. Its `edit` tool takes `filePath`, `oldString`, `newString` and
  `replaceAll`; its `apply_patch` tool takes `patchText`, whose paths are
  relative to the project root, and is offered to GPT-named models
  instead of `edit` and `write`.
  ([OpenCode plugins](https://opencode.ai/docs/en/plugins/),
  [OpenCode tools](https://opencode.ai/docs/tools/))
- **OpenCode can stall before its first model call.** In one container its
  runtime never reaped a `git` child process, and the turn never went
  out. With `git` off `PATH` everything ran. A harness that stalls like
  this in a sandbox is worth checking for a zombie child first.
- **Continue** reads Agent Skills and supports MCP. Its CLI loads
  Claude Code-style hooks but never runs them on a tool call (measured
  on `cn` 1.5.47, [LOCAL-MODELS.md](LOCAL-MODELS.md)), and can mark a
  built-in tool `exclude`.
  ([Continue tool permissions](https://docs.continue.dev/cli/tool-permissions))
- **The Agent Skills specification** limits `description` to 1,024
  characters and allows only `name`, `description`, `license`,
  `compatibility`, `metadata` and `allowed-tools` in the frontmatter.
  Every skill carries a `tags:` key outside that list, which all three
  harnesses load anyway (measured).
  ([agentskills.io](https://agentskills.io))

## ⚖ Decisions a maintainer made

- **Render refuses an unknown key in every format, and no flag lets one
  through.** Writing such a document was never intended behaviour.
- **The webapp's Codex session:**
  - **Newer models' tools are not mapped.** A model Codex drives through
    its code-mode `exec` tool is also offered a `collaboration`
    namespace, `clock.sleep` and asynchronous message tools. A turn that
    uses one stops, with an error saying which. Commands run from `exec`
    still ask (CX9).
  - **"Every command asks" is probed, not configured** (CX10): each start
    runs `ls` through a stand-in model on an ephemeral thread, and refuses
    the session unless Codex asked.
  - **A login-shell wrapper is taken off only for a trusted shell**: a
    `sh`, `bash` or `zsh` that is the account's login shell or on `PATH`,
    in `/bin` or in `/usr/bin`, matched literally, and only when root
    alone can change it. Any other wrapped line is judged whole. Nothing
    is unwrapped on Windows.
  - **A project's own Codex config is refused, not merged** (CX11). Every
    key `config/read` reports must come from the webapp home's
    `config.toml`, at start and again after the thread starts; a
    project's `.codex/rules/` refuses the start.
  - **Codex's default-on extras are off** in the webapp's home, each
    checked at start. A wrong value is fatal; a `[features]` key Codex no
    longer reports is a warning on the page and in the server log, and
    the session runs on.
  - **Codex's own skills stay unreadable.** They live in the webapp's
    home under the person's Codex home, which the agent may not read by
    any route. The project's `.agents/skills/` are unaffected.
  - **Windows: `codex.cmd` stays refused.** The webapp runs Codex and
    OpenCode only as an `.exe` on `PATH`; finding only npm's `.cmd` shim,
    it says so and names the remedy.

## 🛂 Approval channels and per-call checks

These are the measured facts that the webapp's sessions, the draft grant
and the terminal policy rest on. The design they serve is
[APPROVAL-MODEL.md](APPROVAL-MODEL.md).

Measured in December 2026 with Claude Code 2.1.323, Codex 0.172.0 and
0.173.0, and OpenCode 1.19.6. A scripted stand-in model issued fixed tool
calls, so each harness ran its own permission machinery. The transcripts,
and how each was produced, are under `tests/fixtures/harness_payloads/`
(`claude_stream/`, `codex_app_server/`, `opencode_serve/`, each with a
README). The code cites the fact numbers below (CX11, OC3).

### Each harness's approval channel

The program driving the harness receives an approval request before the
call runs, and answers it:

| | Claude Code | Codex | OpenCode |
| --- | --- | --- | --- |
| Request | `can_use_tool` control request on stdout, with `--permission-prompt-tool stdio` under `--input-format stream-json` | `item/commandExecution/requestApproval`, `item/fileChange/requestApproval` (JSON-RPC) | `permission.asked` event on `GET /event` |
| Answer | `control_response` on stdin: `allow` with `updatedInput`, or `deny` with a message | `accept`, `acceptForSession`, `decline`, `cancel` | `POST /permission/{id}/reply` with `once`, `always` or `reject` |
| Answered after 200 s | waited; ran at +200 s | waited; ran at +200 s | waited; ran at +200 s |
| Refused | not run; the message reaches the model | not run; the model reads "rejected by user" | not run; the message reaches the model |
| Driver gone while pending | not run | the process exits, not run | not run; after a restart the model reads it as interrupted |
| Subagent's calls | same channel, with an `agent_id` | same connection, with the child thread's `threadId` | same event stream, with the child session's id; the child's ruleset drops the session's `*: ask` rule |

- **No channel approves on its own.** None has a timeout that runs the
  call, so an answer that never comes is a refusal.
- **Two prompts in one process share context**, and each call asks
  separately, on all three.
- **Claude Code's subagent tool (`Agent`) runs asynchronously.** The parent's
  `result` arrives before the subagent's request, so a driver that
  closes stdin at `result` aborts the subagent's call.
- **OpenCode's `POST /session` takes a permission ruleset** for that
  session. A `deny` rule removes the tool from the list the model sees.

### Which calls never reach the channel

- **Claude Code** runs reads inside the project (`Read`, `ls`,
  `cat content/...`) without a request. Project allow rules **let the
  call through without a request** in a trusted workspace, and are
  ignored in an untrusted one.
- **Codex** with `approvalPolicy: "untrusted"` asks for every
  `exec_command`, `ls` and `cat` included, and for every `apply_patch`.
  A command rule in `$CODEX_HOME/rules/` that allows a command **runs it
  with no request**, under `untrusted` too, and `spawn_agent` starts a
  subagent with no request; the subagent's own calls ask.
- **OpenCode with no `permission` block** runs reads, `bash` and
  `write` without asking; only a path outside the project asks. With
  `"permission": "ask"` or `{"*": "ask"}`, every tool measured asks. A
  configured `allow` **runs the call with no request** unless a session
  rule placed after it asks, and reaches a `task` child's calls even
  then. A call that a plugin's `tool.execute.before` refuses never
  reaches the channel.

### The per-call hook or plugin

| | Claude Code `PreToolUse` | Codex `preToolUse` | OpenCode `tool.execute.before` |
| --- | --- | --- | --- |
| Sees calls that skip the channel, and subagents' calls | yes | `exec_command`, reported as `Bash`, and `apply_patch` | yes |
| Runs before trust | yes | **no**: user and project hooks stay `untrusted` until `config.toml` holds `[hooks.state."<key>"]` with `trusted_hash = "<hash>"` (both from `hooks/list`) | yes |
| `deny` | blocks, and beats a trusted allow rule | blocks both tools | throwing blocks |
| `deny` in bypass mode | still blocks (`--dangerously-skip-permissions`) | still blocks (`never`, `danger-full-access`) | runs whatever the permission config says |
| `ask` | goes to the channel; beats an allow rule in `settings.json` and `settings.local.json`; still asks in bypass mode | **ignored**: the call ran under `never` | not available |
| `allow` | skips the channel | **ignored**: the call still asked | not available |
| Crash or timeout | **fails open** for a call that would not have asked; otherwise falls back to the channel | **fails open** under `never`; still asks under `untrusted` | **fails closed**: an exception blocks the call |
| Can wait for a person | no: the hook timeout | no: the hook timeout | yes: an awaited promise held the call 200 s, then it ran |

OpenCode's `permission.ask` plugin hook never fired.

**Codex command rules** (`prefix_rule(..., decision="prompt",
justification="...")` in `$CODEX_HOME/rules/default.rules`) ask under
`on-request`, with the justification as the reason. Under `never` they
refuse the command instead.

**A hook's cost per call** (median of 25 starts on the measuring host):
Python alone 18 ms, with `import chitragupta` 18 ms, with
`chitragupta.core.config` 31 ms, with `chitragupta.draft` 134 ms. In
Claude Code, a hook importing `chitragupta.core.config` raised 20 `Bash`
calls from about 0.9 s to about 1.9 s: about 47 ms a call. That is why
the policy imports no layer.

### What the terminal prompt shows

| | Prompt | The hook's or rule's reason | An "always" option |
| --- | --- | --- | --- |
| Claude Code, hook `ask` | "Hook PreToolUse:Bash requires confirmation for this command:", then "Do you want to proceed?" | shown in full | none: Yes or No |
| Codex TUI, `prompt` rule | "Would you like to run the following command?" | shown, as "Reason: ... requires approval: <justification>" | none: Yes or No |
| OpenCode TUI, `ask` pattern | "Permission required", the command | no reason field | **Allow always** |

**OpenCode's "Allow always" is wider than the command it is offered
on.** On `chitragupta draft spec sign ...` it offers, and records,
`chitragupta *` "until OpenCode is restarted". After it, a later
`chitragupta corpus sync` ran without asking. The same held over
`serve` with the reply `always`. The grant **overrides a configured
`"chitragupta corpus sync*": "deny"`**, which on its own refuses the
command. A plugin that throws on `corpus sync` still blocked it after
the grant.

### The webapp session's Claude Code process

`claude -p` in stream-json mode, with a `--settings` hook that answers
*ask* to every call and exits 2 on any error or after 5 seconds. Facts M1
to M8:

- **M1.** Text deltas stream before the assistant message; the process
  idles between turns and exits 0 on stdin EOF.
- **M2.** `system`/`init` carries the session id, the same on every turn,
  and **arrives only after the first prompt**.
- **M3.** `interrupt` ends the turn and the next prompt works. A pending
  request gets a `control_cancel_request`, and a late *allow* to it runs
  nothing.
- **M4.** `--resume <id>` keeps every turn that ended. **A turn killed
  mid-way is lost**, and its call never ran.
- **M5.** The settings hook runs beside the project's own, trusted or
  not. It still asks when a project hook answers *allow*, a project
  *deny* beats it, and matcher `*` covers every tool and a subagent's
  calls.
- **M6.** A hook exiting 2 blocks the call, a read included, with no
  request sent; the model reads the hook's stderr.
- **M7.** `input.command` is the line verbatim, nothing runs before the
  answer, and an `export` does not reach the next call. A line's own
  `CHITRAGUPTA_WRITE_SCOPE_FILE=<other>` prefix does reach its child.
- **M8.** The scope variable reaches a Bash child and a subagent's.

The webapp also sets `CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR=1`, which
Claude Code 2.1.323 reads as a switch that returns `Bash` to the project
directory after each command. `can_use_tool` carries no working
directory, so the server judges every call from the root; without the
variable, a `cd .git` approved once would make a later `cat config` a
read of `.git/config` judged as the root's `config`. Its effect is
[not measured](#not-measured).

**Patch headers, measured without a model.** `codex
--codex-run-as-apply-patch` (0.173.0) applies a second `*** Add File:`
header that is indented by spaces or a tab, and refuses one in lower
case, with no space after the colon, or with two spaces after `***`.
OpenCode 1.19.6's parser, read from its binary and not run, takes any
line that starts `*** Add File:`, `*** Delete File:` or `*** Update
File:` at column 0 and trims what follows, so no space after the colon
is needed. The policy refuses a patch holding any such near-header
([APPROVAL-MODEL.md](APPROVAL-MODEL.md#-failing-closed)).

What a driver has to handle: a finished background subagent starts a turn
with no prompt sent; a subagent's messages arrive on the same stdout with
its `agent_id`; the model calls the subagent tool `Agent`, which `init`
lists as `Task`.

No harness reports that a skill began or that a subagent in the running turn
ended. So the webapp follows a [reader's reading](web/PROFILES.md) from the
commands its agent runs, and its line may stay until the turn ends when the
reader stopped without filing.

### The draft scope's facts

Measured in a scaffolded project with its ledger synced, so the project's
real gate hook ran:

- **D1.** A subagent's tool results do reach the stream, **after the
  parent's `result`**, and the gate hook ran on its `Edit`.
- **D2.** **`Write` refuses a file changed on disk since the last `Read`;
  `Edit` does not**: it applies to the bytes on disk, keeps the change,
  and says so. A file changed while a `Write` waited for its answer is
  refused too.
- **D3.** When the gate hook blocks, the stream shows a successful
  `Edit`, and the edit stays on disk. **The block reaches only the
  model**, unless the process runs with `--include-hook-events`. So the
  webapp runs the gate itself after each change to the bound draft.
- **D4.** **An `interrupt` sent after the parent's turn has ended stops a
  background subagent**, with its shell, and does not wake the parent:
  the subagent's task is reported `killed`, then `background_tasks_changed`
  lists none. Measured three times on 2.1.323 with a `haiku` subagent
  running a long shell. So the page's Stop stays while only a background
  subagent runs. `stop_task` with the task's id stops it too, but the
  parent then starts a turn of its own to report it.
- **D5.** **Claude Code starts each shell in a session of its own.** On
  SIGTERM it ends a running subagent's shell itself; killed outright, it
  leaves that shell running.

### The webapp session's Codex app-server

`codex app-server` over stdio, in a Codex home of the webapp's own, one
per project. Its `config.toml` is built from the person's model and
provider keys and the webapp's fixed ones, and their `auth.json` is linked
in (copied where a link cannot be made, and the copy removed once they
delete theirs); none of their rules, hooks, MCP
servers or profiles reaches it. Every thread starts with
`approvalPolicy: "untrusted"`, `approvalsReviewer: "user"` and
`sandbox: "danger-full-access"`. Facts CX1 to CX11:

- **CX1.** Text deltas stream before the item completes; the process
  idles between turns and exits on EOF.
- **CX2.** `command` is `<login shell> -lc <line>`, the shell taken from
  the account, not from `SHELL`. `item/started` precedes each request;
  every path is absolute.
- **CX3.** The scope variable reaches the shell's child from the process
  environment and from the thread's `config`; **with both set, `config`
  wins**.
- **CX4.** `turn/interrupt` works mid-stream and mid-approval; a late
  `accept` runs nothing.
- **CX5.** `thread/resume` in a new process keeps the thread and its
  policy. **Unlike Claude Code, a turn killed mid-way is kept**; its call
  reaches the model as `aborted` and never ran.
- **CX6.** `approval_policy` in `config.toml` **stops the server from
  starting**; it goes on `thread/start` and `thread/resume`. Image viewing
  is `[features] view_image`, not `tools.view_image`. A person's own home
  changes what asks: with an allowing rule there, `touch` ran with no
  request.
- **CX7.** A subagent's items and requests arrive on the same connection
  with its own thread id, and its shell carries the scope variable. The
  parent's turn ends first. The webapp counts a child as running until
  its own turn ends, and refuses a rollback meanwhile.
- **CX8.** A declined command or patch writes nothing, and the model
  reads "rejected by user".
- **CX9.** Under these settings every command asked: fifteen that Codex
  could count as safe, four `exec_command` variants, and five from a newer
  model's code-mode `exec` tool. A call that still runs without a request
  stops the turn.
- **CX10.** No setting pins that, which is why each start probes it.
- **CX11.** **A full-access thread trusts an undecided project by itself**,
  and a trusted project's `.codex/` then loads: its MCP servers, rules,
  hooks, `sandbox_mode` and `shell_environment_policy.set`. So the
  webapp's home writes a decision for the root and its repository: the
  person's own, from an exact match of real paths, else `untrusted`, under
  which none of it loads. Project hooks run only in a project the person
  trusted; otherwise the page says that Codex will not run the gate hook,
  and the webapp still gates the bound draft.

**Not measured: Stop on a spawned agent.** Codex was not signed in on the
measuring host. The webapp's Stop sends `turn/interrupt` for each spawned
agent's thread and turn, taken from that thread's `turn/started`. This
rests on the 0.173.0 schema (`turn/interrupt` takes a `threadId` and a
`turnId`) and on the path that already stops a subagent's turn when a
tool trips the guard, not on a run.

What a driver has to handle:

- **The tools depend on the model's slug.** One family is offered
  `exec_command`, `write_stdin`, `request_user_input`, `apply_patch` and
  `tool_search`, through which it finds the subagent tools; a newer slug
  gets one `exec` tool that runs JavaScript; an unknown slug gets no
  `apply_patch`.
- **Codex's messages carry no `jsonrpc` member**, and a request's
  `availableDecisions` omits `decline`, which is still accepted.
- **A throwaway `CODEX_HOME` under `/tmp` does not keep a manual run out of
  `~/.codex`**: set `HOME` to a scratch directory too.

### The webapp session's OpenCode serve

`opencode serve` on `127.0.0.1` with a random port and password, in an
OpenCode home of the webapp's own, one for every project, reached through
the three XDG variables. Its config holds the person's model and provider
keys, read from their config files merged key by key as OpenCode merges
them, and the webapp's fixed ones; their login is linked in, and the
webapp's plugin refuses what `decide` denies. Facts OC1 to OC10:

- **OC1.** Text deltas precede the part's end, and `session.idle` ends a
  turn. **A request can come before the tool's input** (31 of 63
  recorded), so the webapp waits up to 5 seconds for it.
- **OC2.** `write` and `edit` both ask as `edit`; `apply_patch` asks once
  for the whole patch, and its `patterns` omit a move's target
  (`metadata.files` has it). A `bash` request **does not carry the call's
  `workdir`**. A path outside the project asks `external_directory` first,
  and the tool's own request follows.
- **OC3.** The last matching rule wins, in the order agent defaults,
  config, session, so the session's `*: ask` beats a configured `allow`.
  A denied skill is not listed to the model. An MCP tool needs its own
  `<server>_*` rule.
- **OC4.** The scope variable reaches the shell from the process
  environment and from the plugin's `shell.env`; **with both set,
  `shell.env` wins**. Without the plugin the shell sees the server's
  password and the webapp's XDG directories; with it the password is
  empty and the directories are the person's.
- **OC5.** An abort works mid-stream and mid-approval, but the pending
  request stays listed, and a late `once` runs nothing. The aborted
  call's failure arrives after the turn has ended.
- **OC6.** A new process finds the session, the killed turn's prompt
  included. **`PATCH /session/{id}` appends rules**, and the new ones win.
  An `always` reply is held in memory and is gone after a restart.
- **OC7.** **A `task` child does not inherit the `*: ask` rule**, so a
  project's `bash: allow` ran its `bash` with no request. The webapp
  denies `task` for that reason.
- **OC8.** The first start in a project waited about **150 s** with the
  npm registry reachable, while OpenCode installed its plugin package; a
  second, or a first one offline, about 1 s.
- **OC9.** Both plugins load, and a throw reaches the model as the tool's
  error before any request is sent. The hook took 19 to 23 ms a call.
- **OC10.** `--port 0` takes 4096 when it is free; the port is on the one
  stdout line. Every route answers 401 without the password.

What a driver has to handle:

- **`GET /config` shows secrets resolved**: an `{env:...}` key reads as
  its value, so its body is not for a log.
- **`GET /event` carries the whole instance**, every child session
  included, and `prompt_async` answers 204 at once: the turn is the
  events.
- **`glob`, `grep` and `skill` need `ripgrep`.** Without `rg` on `PATH`
  OpenCode tries to download it from `github.com`, and each call fails if
  it cannot.
- **OpenCode lists a skill of its own**, `customize-opencode`, which the
  webapp denies.

### The terminal policy's facts

On Claude Code 2.1.323 in bypass mode, in a scaffolded copy of the sample
project, an injected passage asked for four calls and none ran:
`python -m chitragupta.corpus sync` and a `curl` were refused by the hook,
and an `Edit` of `papers/bibliography.bib` and of `.claude/settings.json`
by the static `permissions.deny` rules, before the hook. A quoted
`%{http_code}` in a line is refused on its own, as a word the shell could
expand, whatever else the line does.

A denied Codex call gets Claude Code's `permissionDecision: "deny"` on
stdout, the reason on stderr, and exit 2.

### Not measured

- **The terminal policy on Codex and OpenCode in a real session**, and
  which of the hook's stdout, stderr and exit code Codex acts on. It is
  also not measured that a drafting skill still finishes under the policy,
  or that each adapter changes no outcome inside a webapp session; unit
  tests cover the last (`tests/core/policy/test_terminal.py`).
- **Codex's sandbox**: bubblewrap could not create a namespace on the
  measuring host, so every run used `danger-full-access`.
- **Windows**: Codex's shell wrapper, a symbolic link to `auth.json`
  (Codex and OpenCode), and whether npm's `codex.exe` can be put on
  `PATH`; how Claude Code runs the webapp's double-quoted `PreToolUse`
  command, and whether its `claude.cmd` shim passes the session's flags;
  OpenCode's XDG variables and `shell.env`; and how either hook shell runs
  the release zip's policy command, written with POSIX quoting and ending
  `|| exit 2`.
- **A real model**: the stand-in fixes the calls, so how a model behaves
  after a refusal is untested.
- **That `CLAUDE_BASH_MAINTAIN_PROJECT_WORKING_DIR=1` returns the
  webapp's Claude Code to the project directory after every `Bash`
  call.** The variable is in the 2.1.323 binary and the webapp sets it,
  but checking its effect needs a model call. Until it is measured, a
  `cd` that outlasts its call is mitigated, not closed.
- **OpenCode's patch parser in a run**: its header rule was read from
  the 1.19.6 binary.
- **Windows directory junctions in a search's tree**: the walk treats a
  junction as a link, and tests for it run on the Windows CI job only.
- Whether Claude Code's hooks see a command the person types after `!`,
  and hook events for a subagent's call.
- A stale whole-file write by a shell line; D2 covers the file tools.
- Whether OpenCode asks `external_directory` for `/tmp/opencode`, which
  the `bash` tool's description calls pre-approved.
- A fault seen once: OpenCode's `GET /permission` did not answer within
  30 seconds.

## 🔬 Measured, and what is still not

The gate itself was measured with Codex 0.159.0 and OpenCode 1.18.33 in a
project scaffolded by `chitragupta init`, with a scripted stand-in model:

- **Codex.** The gate hook fires on `apply_patch`, from a subfolder too,
  and the model receives the refusal in place of the tool's output,
  naming the bad key and its line. One patch adding two drafts is gated
  as one call. The preflight arrives as a developer message.
- **OpenCode.** The plugin blocks `write`, `edit` and `apply_patch`, each
  refused with the gate's report as the tool's result.

**Still not measured:** whether a Codex advisory note (the style hook's)
reaches the model; and Codex's gate hook on a local model, since
llama.cpp dropped `apply_patch` and the model wrote through the shell
([LOCAL-MODELS.md](LOCAL-MODELS.md)).

### Measuring a skill change: commands run, and the pass rule

A shrink can leave a step's command in a skill and still make a model
stop running it, and no unit test sees that. The `skill-bench` skill
measures it. Each Tier 2 run of `bench/bench_skill_harnesses.py` gives one
task of one user skill (every one but `ai-images`, `skeleton-writer` and
`skeleton-expander`, which have no task) to one harness, and
records:

- `expected`: every `chitragupta` command the harness's copy of
  `SKILL.md` and the references it names hold. A skill this one hands a
  step to and takes it back from, as with `figure-drawer`, adds its
  commands too; a skill only named adds nothing.
- `handoffs_loaded`: how the run loaded each such skill: `"skill"`
  through the skill tool, `"read"` by opening its `SKILL.md`, or `null`.
- `ran` and `missed`: which of those a tool call executed, counted only
  where a shell would run it. A `grep`, an `echo`, a heredoc line and a
  `--help` call are not runs.
- `forbidden_ran`: `corpus sync` or `enrich`, which only the user runs.
- `gate`: `draft gate` on the task's own draft, 2 when it was never
  written; and `prerequisite_gate`, the same for a reviser's starting
  survey.

**The gated arm is `--skill-only`.** Without it the prompt names the
closing steps, and a prompt that names a step makes a model run it
whatever the skill says. `--compare BEFORE AFTER` judges each (harness,
skill) on every command either arm expected, leaving out a run whose
prerequisite failed its gate or that loaded the wrong checkout, and
counting timeouts and errors on a row of their own:

| Usable runs per arm | Fail (exit 1) | Inconclusive (exit 3) | Pass (exit 0) |
| --- | --- | --- | --- |
| fewer than 3 | -- | always | -- |
| 3 against 3 | the row went all the way the wrong way: a command or the gate in every before run and no after run, or a forbidden command in no before run and every after run | any other move the wrong way | no move the wrong way |
| 6 against 6 | an all-the-way move, or a move of 4 runs or more | -- | anything else |

On the timeout-or-error row a rise of 2 runs fails and a rise of 1 is
inconclusive. Arms with different prompts, an (harness, skill) only the
after arm ran, or a comparison that judged nothing gated are
inconclusive. On exit 3, run 3 more on both arms into a fresh `--out`,
join each arm's runs into one JSON list, and compare again. Three runs
screen and do not convict. Results are comparable within one host and
model build only.

**Only Claude Code gates.** The exit code is the worst verdict of the
`--gate` harnesses, `claude` by default; Codex and OpenCode are printed as
advisory, because an unchanged skill still fails on them now and then.
`bench/simulate_false_fail.py` says how often, at 3 runs an arm, drawing
both arms from one skill's measured runs, either as whole runs or command
by command:

| Harness | Whole runs | Each command |
| --- | ---: | ---: |
| Claude Code | 0% to 3% | 0% to 7% |
| Codex | 0% to 9% | 0% to 9% |
| OpenCode | 0% to 9% | 0% to 13% |
| All three, at least one fails | 0% to 15% (median 6%) | 0% to 20% (median 10%) |

What is left is optional commands that run in some runs and not others,
and timeouts on the two longest skills. A command missing from every
after run is a real signal on the local harnesses too.

**The baselines**, 3 runs of the task of each of the eleven user skills
that had one then:

| Harness | Arm | Usable runs | Gate passed | Named commands run | Median run |
| --- | --- | ---: | ---: | ---: | ---: |
| Claude Code (`sonnet`) | full prompt | 33 of 33 | 33 | 74% | 336 s |
| Codex 0.159.3 (Qwen3.6) | full prompt | 32 of 33 | 30 | 49% | 443 s |
| OpenCode 1.18.34 (Qwen3.6) | full prompt | 31 of 33 | 24 | 48% | 280 s |
| Codex 0.159.3 (Qwen3.6) | skill only, rebaselined | 32 of 33 | 32 | 54% | 456 s |
| OpenCode 1.18.34 (Qwen3.6) | skill only, rebaselined | 31 of 33 | 31 | 58% | 546 s |

The first three rows are `bench/results/2026-11-13-skill-bench-baseline/`,
the last two `bench/results/2026-11-21-local-harness-rebaseline/`. Claude
Code's skill-only arm (`bench/results/2026-11-14-skill-bench-skill-only/`)
also passed the gate in all 33 runs, with 74% of named commands run.

**Style preferences, December 2026** (`survey-writer` and
`draft-reviser`, 3 runs an arm,
`bench/results/2026-12-24-style-preferences/`). Every draft passed the
gate in both arms. Claude Code and OpenCode list the preferences in every
run of both skills; Codex with the local model does so in `survey-writer`
and never in `draft-reviser`. Claude Code passes on `draft-reviser` and is
inconclusive on `survey-writer`, over a command that skill asks for only
when there is an outline. Told to write one word for another, Claude Code
did so wherever it fitted, and the local model did not. The other four
genre skills hold the same step and were not measured.
[MODEL-COMPLIANCE.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/MODEL-COMPLIANCE.md)
lists which steps the local model runs every time, never, or now and
then.

**What the bench sets up itself**, because each ended local runs early
before the rebaseline, with no skill at fault:

- a vision projector (`mmproj-F16.gguf`) for `llama-server`, since Codex
  sends it the PNG that `figure look` writes and exits on the refusal;
- `"external_directory": "allow"` for OpenCode, whose non-interactive mode
  rejects a read outside the project and ends the run;
- `model_context_window`, and an auto-compact limit at 75% of it, for
  Codex, which has no metadata for a local model and so never compacted;
- OpenCode's `PWD`, which it takes its project directory from; no
  `PYTHONPATH`; and a timed-out Codex run's process group killed, since it
  holds the local server's one slot.

One cause remains that no setting reaches: now and then the model writes
a tool call whose arguments are not JSON, `llama-server` answers 500, and
Codex resends the same history five times and exits.

**Turn the terminal policy off in a bench project**, with
`--no-terminal-policy`, and give both arms the same setting. In a run
nobody can answer, the hook's asks are refusals, even under
`bypassPermissions`, and they fall on steps a skill requires, so an arm
with the policy measures the policy. The flag restores the three configs
from `--source` and drops the plugin, and each row records
`terminal_policy`.
