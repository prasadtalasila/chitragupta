# WA-1.6: the Codex adapter for the webapp's agent session (#1340)

Status: **built (S1 to S4, 2026-12-02); written 2026-12-01**

Written on branch `1335-harness-approval-facts` (`e8029791c`, whose
code matches `origin/main` at `0a9139079`, 7.5.2). It is the sixth of
thirteen plans written in sequence. It builds on
[plans/1335-agent-session.md](1335-agent-session.md) (the adapter
interface, `ApprovalRequest`, the event shape, the approval flow, the
sessions and routes, the harness choice) and
[plans/1339-draft-scope.md](1339-draft-scope.md) (the binding, the
gate after every edit, the path confinement, the `always` scan). None
is redefined; where this plan adds to one of their types or rules, it
names it.

**Written for** whoever implements #1340, one PR at a time, and for the
owner, whose answers (Q1 on 2026-12-01, Q2 to Q6 on 2026-12-02) are
recorded at the end.

**Assumed:** #1335 and #1339 are merged as their plans describe, and
\#1336 is merged with its fake-agent smoke test. The questions of those
plans that matter here are decided (owner, 2026-12-01):

- **#1335 Q3 (b):** one read rule in `decide` for every harness; reads
  inside `content/`, the skill directories and `AGENTS.md` are allowed
  (#1335 E, rule 4). Codex reads its skills from `.agents/skills/`
  (HARNESS.md, "Harness facts learned"), so this plan's shell reads
  cover those directories too.
- **#1335 Q1 (b)** and **Q2 (a)**; **#1339 Q1 (c)** (the runtime
  directory is denied, and `open.html` leaves the project) and **Q2
  (a)**. None changes this plan except as noted.

**Not covered here:** the OpenCode adapter (#1341); the terminal's
Codex hooks and command rules (#1332); Codex's own sandbox as a second
line (C explains why it is off); a chitragupta-only tool
(APPROVAL-MODEL.md, "Later").

## Intent

`chitragupta webapp --agent codex`, or a project set up only for
Codex, runs one long-running `codex app-server` per browser tab behind
\#1335's adapter interface. The page cannot tell it from Claude Code:
the same events, the same cards, the same draft binding. Every command
and patch reaches the server as an approval request, the server
answers it with `decide`, and the agent's shell carries
`CHITRAGUPTA_WRITE_SCOPE_FILE`, so the core's scope guard holds inside
every chitragupta command the agent runs.

## Decisions this plan builds on

Recorded in the issues and not reopened here.

1. **Measure first:** one real `codex app-server` session, recorded in
   `docs/HARNESS.md` before code relies on it (#1340; HARNESS.md's
   rule).
2. **The channel:** the thread runs with `approvalPolicy: "untrusted"`,
   so every command and patch asks; the server answers `accept`,
   `decline`, or shows a card that waits (#1340; #1261's harness
   table; HARNESS.md, "Each harness's approval channel").
3. **No hook carries policy:** a Codex hook's *ask* and *allow* are
   ignored (HARNESS.md, "The per-call hook or plugin"), so the server's
   answers carry it (#1340).
4. **One adapter interface and one event shape** (#1335 F, H; #1261).
5. **Answers:** Codex `accept`, never an `always`-style answer (#1339
   decision 5).
6. **`--agent codex` and detection of `.codex/`** start this adapter
   (#1340; `core/launcher_configs.py:14`).
7. **Every WA-1 PR is a PATCH**; the MINOR goes on the PR that closes
   \#1261 (#1261, owner 2026-12-01).

## A. Module layout

| Path | Holds |
| --- | --- |
| `chitragupta/webapp/agent/codex.py` | the `codex app-server` process, JSON-RPC framing, the `Adapter` methods |
| `webapp/agent/_codex_messages.py` | notifications to events, requests to `Action`s; pure |
| `webapp/agent/codex_home.py` | the webapp's Codex home: its path, its generated `config.toml`, the auth link |
| `webapp/agent/harness.py` | (changed) `codex` becomes available; its version check |
| `core/policy/decide.py` | (changed) `decide_all`, and `Layout.codex_home` in rule 1 |
| `tests/webapp/agent/fake_codex.py` | a JSON-RPC stand-in for `codex app-server`, run with `sys.executable` |

`webapp/agent/` imports the core and never `cli/`, as #1335 A says.
`codex_home.py` reads the person's Codex `config.toml` with `tomllib`
(standard library since 3.11; the package needs 3.12,
`pyproject.toml:13`).

## B. The Codex home

**The problem.** `codex app-server` reads `$CODEX_HOME` (default
`~/.codex`): `config.toml`, `auth.json`, `rules/*.rules`, user
`hooks.json`, MCP servers, and `sessions/`, where a thread's rollout
lives for `thread/resume`. A person's own home can carry command
rules saved by "always allow" answers in the TUI, MCP servers (whose
tools skip the command and patch approvals), `approvals_reviewer =
"auto_review"` (approvals answered by a model), web search, and a
profile with other policy keys.

**Options.**

- (a) **The person's home**, with every policy key overridden per
  thread. Auth, the model and terminal resume work unchanged, but rules
  and MCP servers cannot be switched off by an override, so a rule
  saved in the TUI could run a command the server never sees.
- (b) **A temporary home** in #1335's private scope directory. Clean,
  but gone when the server stops, so the shown session id resumes
  nothing in the terminal (#1261: "The session id is shown, so the same
  conversation can be resumed in the terminal").
- (c) **A persistent home owned by the webapp**, one per project,
  outside the project tree, built from an allowlist of the person's
  keys.

**Chosen: (c).** It removes what (a) cannot override, and keeps (b)'s
lost resume. The path is `<person's home>/chitragupta-webapp/<16 hex>`,
where the person's home is `$CODEX_HOME` or `~/.codex`, and the hex is
the start of the SHA-256 of the resolved project root. It is made
`0700` and kept after the server stops. Being under a `.codex/`
directory, a write to it is already denied by #1335's rule 4; this plan
also adds `Layout.codex_home` to rule 1, so any read, write or line
naming it is *deny*, as for the scope directory: it holds the auth link
and the policy config.

**`config.toml`**, rewritten whole at every server start (temp sibling
and `os.replace`, as `webapp/_launch.py:37` does):

1. **Copied from the person's config**, top level and the active
   profile flattened: `model`, `model_provider`, `model_providers`,
   `model_reasoning_effort`, `model_reasoning_summary`,
   `model_verbosity`, `model_context_window`, `service_tier`,
   `forced_login_method` and `cli_auth_credentials_store`. Nothing else.
2. **The person's trust decisions for this project only:** the
   `[projects."<root>"]` table (without its `trust_level =
   "trusted"`, `hooks/list` lists no project hook at all: CX6), and
   each `[hooks.state."<key>"]` table whose key starts with
   `<root>/.codex/hooks.json:`. Each carries its `trusted_hash`, so a
   changed hook stays untrusted (HARNESS.md, "Harness facts learned").
   The server never trusts a hook itself.
3. **Fixed keys:** `approvals_reviewer = "user"`, `sandbox_mode =
   "danger-full-access"` (C), `web_search = "disabled"`,
   `features.view_image = false`,
   `shell_environment_policy.inherit = "all"`,
   `check_for_update_on_startup = false`,
   `features.multi_agent_v2 = false` (Q2), `features.remote_plugin =
   false` (Q6), and the keys that turn off the goal tools (`get_goal`,
   `create_goal`, `update_goal`) (Q3). S3 finds those keys on 0.173.0
   and checks them through `config/read` and the stand-in's tool list;
   `config/read` lists a `goals` table. `tool_search` stays on, since
   it is the only way to `spawn_agent` and the deep-research skill
   dispatches subagents (Q3). **No
   `approval_policy`:** Codex 0.173.0 refuses to start with
   `approval_policy = "untrusted"` in `config.toml` ("no longer
   supported"), and accepts it on `thread/start` and `thread/resume`,
   where D sets it (CX6). `tools.view_image`, which 0.173.0 does not
   know, became `features.view_image` (CX6).

No `rules/`, `hooks.json`, `AGENTS.md`, skills or MCP servers are
written to the home. The project's own `AGENTS.md` and `.agents/skills/`
still load from the project (HARNESS.md, "Harness facts learned").

**`auth.json`** is a symbolic link to the person's, so a login or a
token refresh by either side is seen by both. CX6 measures whether
Codex writes through the link. **If it replaces the link,** the server
copies the file in at start, and at stop copies it back only when the
webapp's copy changed and the person's did not change since the copy
in (compared by SHA-256); otherwise it keeps the person's and warns on
stderr. **Measured (CX6):** 0.173.0's `codex login --with-api-key`
under the webapp's home wrote through the link and left it a link, so
the copy-back covers a later release, and a link that cannot be made
(Risks). An API key in the environment (`OPENAI_API_KEY`, or a
provider's `env_key`) needs no file, and reaches the process unchanged.

**Checked, not trusted.** After `initialize`, the adapter sends
`config/read {cwd: <root>}` and compares `approvals_reviewer`,
`sandbox_mode`, `web_search`, `features.view_image`,
`features.multi_agent_v2`, `features.remote_plugin` and S3's goal
keys with the fixed keys, and `approval_policy`, which
must be null (CX6); the `thread/start` response's `approvalPolicy`,
`sandbox` and `approvalsReviewer` are compared too, and carry the
`untrusted` check.
A wrong value, or a missing key outside `[features]`, is an `error`
event with `fatal: true`, and no prompt is sent. A project-level
`.codex/config.toml`, which the agent cannot write (rule 4), is the
case this catches. **Decided (owner, 2026-12-02):** a `[features]` key
`config/read` does not report at all, one a later Codex dropped or
renamed, is one non-fatal `error` event naming every such key, and a
warning in the server log; the session runs on (S4).

**Gate-hook trust is reported.** The adapter sends `hooks/list` once
and, when the project's `postToolUse` gate hook is listed but not
trusted, sends a non-fatal `error` event: "Codex will not run this
project's gate hook until you trust it in Codex; the webapp still gates
the bound draft." #1339 F's server-side gate runs either way.

## C. Sandbox mode

**Options.** `read-only` (an approved chitragupta write fails, so the
draft scope cannot work); `workspace-write` with network off;
`danger-full-access`.

**Chosen: `danger-full-access`.**

- **Measured:** under `workspace-write`, bubblewrap could not create a
  namespace in a container, and every accepted command failed
  (HARNESS.md, "Not measured"; in that day's raw transcripts each
  such command ended `status: "failed"` with bwrap's message). The
  same happens on hosts that restrict user namespaces, so the webapp
  would be unusable there.
- **Parity:** the Claude Code adapter has no sandbox (#1335 F). The
  policy is `decide` and the guard on every harness; a second line on
  one harness only would make SECURITY.md's promise differ by harness
  and by host.
- **Fewer cards:** a sandboxed command that fails asks again to run
  outside the sandbox, a second approval for one command.
- **The scope directory is writable either way:** `workspace-write`
  includes `/tmp`, where #1335 C makes the scope directory.

What the sandbox would add, kernel-level network denial, is recorded
under Risks. Turning it on later is one fixed key and a start-up probe.

## D. The thread's life

**The process**, from `asyncio.create_subprocess_exec` in the project
root, with `limit=16 MiB` on its stdout reader (a JSON-RPC line carries
a whole command output, beyond asyncio's 64 KiB default):

```text
codex app-server
```

Its environment is the server's, plus `CODEX_HOME=<the webapp's home>`
and `CHITRAGUPTA_WRITE_SCOPE_FILE=<the session's scope file>`. Messages
are newline-delimited JSON-RPC (measured). The server's requests carry
their own ids, from 0; the adapter's carry a separate counter, and a
message with `method` and `id` is always a request to answer.

**Start** (`start(resume)`):

1. `initialize {clientInfo: {name: "chitragupta-webapp", version}}`,
   then the `initialized` notification. No experimental capability is
   declared, so `humanCommand` approvals and attestation requests are
   not offered.
2. `config/read` and `hooks/list` (B).
3. With no `resume`: `thread/start {cwd: <root>, approvalPolicy:
   "untrusted", approvalsReviewer: "user", sandbox:
   "danger-full-access", ephemeral: false, config: <E's key>}`. With
   `resume`: `thread/resume {threadId: <id>, excludeTurns: true, ...the
   same keys}`, so a resumed thread runs under the same policy whatever
   it was saved with. `excludeTurns` (Q5) skips the full-history
   hydration 0.173.0 marks deprecated (CX5); the adapter never reads
   the returned turns.
4. `session_id` is the thread's `id` (`thread/started` gives
   `sessionId` equal to it, in every CX transcript).

**A prompt** (`send(text)`) is `turn/start {threadId, input: [{type:
"text", text, text_elements: []}]}`. The response's `turn.id` is kept
as the current turn.

**Interrupt** (`interrupt()`):

1. Every pending approval of the turn is answered `decline` first, with
   a `refusal` event (`by: "interrupt"`), so no call waits on an answer
   that a stopped turn would never use.
2. Then `turn/interrupt {threadId, turnId}`.
3. The `turn/completed` that follows, with `status: "interrupted"`,
   becomes `turn_end` (`interrupted`).

Declining first makes the outcome the same whatever Codex does to a
pending request on interrupt. **Measured (CX4):** Codex sends the
client nothing for it; `serverRequest/resolved` names it just after
`turn/completed`, a later answer is ignored, and nothing runs. An item
started in the interrupted turn gets no `item/completed`, so the
adapter closes nothing on it. Never `cancel`, which
also interrupts and would end the turn on the model's side before the
page asked.

**Stop** (`stop()`) is #1335's: close stdin (measured: the process
exits, and a pending call does not run), wait 3 s, terminate, kill.

**Recovery** is #1335 F's: an unexpected exit ends the turn with an
`error` event and denies what was pending; the next prompt starts a
new `codex app-server` with the same home and scope file, and
`thread/resume` with the saved id. **Measured (CX5):** context
survives `kill -9`, and the policy keys hold. Unlike Claude Code
(#1335, M4), a turn killed mid-way is kept: its prompt reaches the
model again on resume, and its pending call as the output `aborted`,
never run.

**New conversation** (#1335 G) stops the process and drops the thread
id; the old thread stays in the home's `sessions/` for the terminal.

## E. The scope file reaches the shell

**Options.** (a) The process environment only, which Codex's default
`shell_environment_policy` inherits (it drops names matching `KEY`,
`SECRET` or `TOKEN`). (b) The thread's `config` only:
`shell_environment_policy.set.CHITRAGUPTA_WRITE_SCOPE_FILE`. (c) Both.

**Chosen: (c).** One process serves one tab, so the process
environment already names the right file, and the fixed `inherit =
"all"` (B) keeps it. The thread's `set` is the second line: it holds
even if a later Codex release narrows what is inherited. The key goes
into `config` as a dotted path, as `-c` takes it, so it does not
replace the whole table; CX3 measures that form, and that the variable
reaches a command run through Codex's login shell (`/bin/zsh -lc`
in the 2026-12-01 transcripts) and a subagent's shell (CX7).
**Measured (CX3, CX7):** each form alone reaches the shell's child and
a subagent's; when both are set and differ, `config`'s value wins, so
the two must name the same file, as they do here.

The guard's one-shot entry (#1335 D) matches `sys.orig_argv[1:]`, the
words the shell ran. For Codex those are the words of the unwrapped
line (F), so a *once* answer admits exactly what the card showed. CX3
checks it with #1335's stub `chitragupta`.

## F. Approval requests

### Commands

`item/commandExecution/requestApproval` carries `command` as one
string, wrapped in the login shell of the person's account (CX2):
`/bin/zsh -lc 'cat content/drafts/x.md'`, or `/bin/zsh -lc ls` when the
line needs no quoting. The adapter unwraps it:

- `shlex.split(command)` gives exactly three words, the first a path
  whose basename is `bash`, `zsh` or `sh`, the second `-lc` or `-c`:
  the line is the third word.
- On Windows, `powershell.exe` or `pwsh` with `-Command` and one
  argument is unwrapped the same way. Codex on Windows is not measured
  (Risks).
- Anything else is passed whole, which `decide` then asks about as
  `not_plain` or `other_program`: an unknown wrapper can only ask more.

**The working directory.** When the request's `cwd` is not the project
root, the action is `Command("cd <quoted cwd> && <line>")`, which is
not plain, so it asks and the card shows the directory. `decide`
resolves paths from the root (#1335 E), and this keeps a line run
elsewhere from matching a rule it would not match where it runs.

**Other request fields:**

| Field | Action |
| --- | --- |
| `kind: "command"` | `Command(line)` |
| `kind: "writeStdin"` | `Tool("write_stdin")`, which asks; the card shows the input |
| `kind: "humanCommand"` | not offered (D); if it comes, `Command(line)` |
| `networkApprovalContext` set | `Network("shell")`, which denies |
| `commandActions` | ignored for policy: Codex calls it "best-effort parsed ... for friendly display" |

### Patches

`item/fileChange/requestApproval` carries only `itemId`, `reason` and
`grantRoot`. The paths are in the `fileChange` item that
`item/started` announced just before it (CX2), each change an
absolute `path`, a `kind` (`add`, `delete`, `update` with an absolute
`move_path`) and its `diff`. The adapter keeps the `changes` of each
item id from `item/started`, and builds one `WriteFile` per path
(`update` with `move_path`: both paths; `delete`: the path).
`item/fileChange/patchUpdated` is not a source of paths: 0.173.0 sends
it only under the under-development `apply_patch_streaming_events`
feature, before `item/started`, with the paths as the model wrote them,
relative (CX2).

Fails closed:

- an approval for an item it has not seen, or with no changes, is
  declined, with an `error` event;
- a `patchUpdated` naming an item already started, which 0.173.0 never
  sent, declines that item's pending request; the model can try again,
  and a new request is decided anew;
- `grantRoot` set (a request to widen the sandbox for the session) is
  declined: the server grants calls, never roots. Under
  `danger-full-access` it was null in every request (CX2).

The gate hook reads a patch's paths from the envelope's headers
(`.claude/hooks/patch_paths.py:39`). The adapter uses Codex's item
instead, which is what Codex will apply, with absolute paths.

### Reads through the shell

Codex has no file-read tool: it reads with `cat`, `sed -n`, `rg` and
`ls` in the shell, which reaches `decide` as `Command(line)` (Q1). So
`decide` gains one rule, in `core/policy/lines.py` and `decide.py`,
before #1335's rule 5: **a plain read line is `ReadFile` for each of
its paths**, so the read rule (#1335 E, rule 4) answers it, and it is
*allow* when every path falls inside the read roots.

- **The programs:** `cat`, `sed -n`, `head`, `tail`, `rg`, `grep` and
  `ls`, and no other.
- **Their options**, an allowlist: `head` and `tail` with `-n`; `ls`
  with `-l`, `-a`, `-1`; `sed` with `-n` and one script matching
  `^\d+(,\d+)?p$`; `grep` and `rg` with `-n`, `-i`, `-l`, `-c`, `-w`,
  `-F`, `-e`, `-C`, `-A`, `-B`, `-m` and `--glob`.
- **No pipe, redirect** or other operator: rule 5's plain-line test
  comes first.
- **Falls through to rule 5 and asks:** any other program or option
  (`rg --pre`, `sed -i`, `find -exec`), a missing path argument (a
  search of the whole root), or a path outside the roots. A path in
  `content/.webapp/`, the scope directory or a harness home is *deny*,
  by rule 1.

The rule is in the core, so the same line through Claude Code's `Bash`
or OpenCode's `bash` is a read too (APPROVAL-MODEL.md, "The read
rule"). It can only turn an *ask* into an *allow* for a read the model
already allows.

### One request, several actions

A patch can touch several files, and #1335's `ApprovalRequest` carries
one `Action`. It gains `actions: tuple[Action, ...]`, with `action`
kept as `actions[0]`, so the Claude Code adapter is unchanged.
`decide_all(actions, scope, layout)` joins in the core, since grants
and card text belong there (APPROVAL-MODEL.md, "Later", rule 3):

- any *deny*: that decision, the first in order;
- every *allow*: *allow*;
- otherwise *ask*, with the first asking action's reason, and a card
  listing every path and its verdict;
- `grant`: the tuple of the asking actions' grants when each has one,
  else `None`; a *for this conversation* answer stores them all;
- `bind`: the shared `bind` when every asking action has the same one,
  else `None`. #1339's invariant (`bind` set only where `decide` under
  `Scope.draft(bind)` answers *allow*) holds for the whole set, and a
  test checks it.

A single action gives exactly `decide`'s answer, also tested.

### Answers

| Verdict | Codex response |
| --- | --- |
| *allow*, or a held grant | `{"decision": "accept"}` |
| *deny*, *deny* answered, a closed tab, a crash | `{"decision": "decline"}` |

Codex's decline carries no message to the model, unlike Claude Code's
`deny` (#1335 F). The model sees the call declined: `exec_command
failed: CreateProcess { message: "Rejected(\"rejected by user\")" }`
for a command and `patch rejected by user` for a patch (CX8). The
`refusal` event carries `decide`'s message to the page. A command
request's `availableDecisions` does not list `decline`, which is still
accepted (CX2, CX8).
The server does not use `turn/steer` to tell the model why: that would
put words before the model that the person did not send (#1339 F's
rule). A chitragupta command that runs and is refused by the guard
still prints its `WriteScopeRefused` message into the output the model
reads.

**Never sent:** `acceptForSession`, `acceptWithExecpolicyAmendment`,
`applyNetworkPolicyAmendment` and `cancel`. #1339's
`test_no_always.py` gains these four strings: its `ast` walk of
`chitragupta/webapp/agent/` fails on any of them.

### Other server requests

Each is answered at once with its refusing form, and sends a `refusal`
event (`by: "policy"`) naming it:

| Request | Answer |
| --- | --- |
| `item/permissions/requestApproval` | `{"permissions": {}, "scope": "turn"}`: nothing granted |
| `mcpServer/elicitation/request` | `{"action": "decline"}` |
| `item/tool/requestUserInput` | `{"answers": {}}` |
| `applyPatchApproval`, `execCommandApproval` (the v1 forms) | `{"decision": "denied"}` |
| `item/tool/call`, `account/chatgptAuthTokens/refresh`, `attestation/generate`, any other | JSON-RPC error `-32601`, "not supported by the chitragupta webapp" |

## G. Events

`_codex_messages.py` turns Codex's notifications into #1335 H's
events. Every event's `agent` is `null` for the thread the session
started, and the other thread's id for a subagent's (I).

| Codex | Event |
| --- | --- |
| `thread/start` or `thread/resume` response | `session` (`session_id`: the thread id, `harness: "codex"`, `resumed`) |
| `turn/started` | `session` (`state: "running"`) |
| `item/agentMessage/delta` | `text` (`delta`) |
| `item/completed`, `agentMessage`, no delta seen for its id | `text` with the whole `text` |
| `item/started`, `commandExecution` | `command` (`call`: item id, `tool: "shell"`, `subject`: the unwrapped line) |
| `item/started`, `fileChange` | `command` (`tool: "apply_patch"`, `subject`: the paths, relative to the root where inside it) |
| `item/started`, `collabAgentToolCall` | `command` (`tool`: `Agent` for `spawnAgent`, the owner's one subagent name (#1335, "Harness facts to measure first"), else its `tool`; `subject`: the prompt's first line) |
| `item/completed`, those three, not `declined` | `result` (`ok`: `completed`, and exit code 0 for a command; `output`: `aggregatedOutput` or the changed paths, at most 16 KiB) |
| `item/completed`, `declined` | `result` (`ok: false`, `output`: what the server told the call), as Claude Code's `tool_result` (S4) |
| a request the server answered | `approval`, `answered` and `refusal` as #1335 G sends them |
| `turn/completed` | `turn_end` (`stop`: `completed` → `done`, `interrupted` → `interrupted`, `failed` → `error`), then `session` (`state: "idle"`) |
| `error`, `willRetry: false` | `error` (`message`, `fatal: false`) |
| process exit while running | `error` (`fatal: true`), as #1335 F |

**Dropped:** reasoning, plan and output deltas, `turn/diff/updated`,
token and rate-limit updates, `thread/status/changed`, hook
notifications, warnings (written to the server's log), and every
`error` with `willRetry: true`. The transcripts add, also dropped:
`serverRequest/resolved`, `configWarning`, `deprecationNotice`,
`remoteControl/status/changed`, `thread/goal/cleared` and
`mcpServer/startupStatus/updated`. Reasoning is not shown for Claude
Code either, so the page sees one shape.

**A tripwire.** `webSearch`, `imageView`, `mcpToolCall` and
`dynamicToolCall` items run without an approval request. B's config
turns each off: under it the stand-in model was offered no web search,
image viewing or MCP tool, and `tool_search` found none (CX6). The goal
tools, which also ask nothing, are off too (Q3), so an item from them,
like any item type G does not name, trips it. `tool_search` stays on
and reveals only the subagent tools; the tripwire test fails if it
offers anything else. If
one still starts, the adapter sends `turn/interrupt`, and the stream
gets an `error` event: "A tool ran without asking: `<type>`. The turn
was stopped." Every call reaching `decide` is the issue's promise, and
this keeps a later Codex release from breaking it quietly.

**A tripwire test** (S3, Q3) reads the tool list the stand-in model
was offered under B's config, from a transcript recorded with the
version floor, and fails when a tool outside the known set is offered:
`exec_command` and `apply_patch` (each asks), `write_stdin` (writes to
a command already approved) and `request_user_input` (F refuses it).
A later release that adds a tool which never asks fails the test when
the transcript is recorded again.

## H. `apply_patch` and the gate after an edit

\#1339 F gates the bound draft at boundaries (each `result`, each
approval request, each `turn_end`) and on a 2-second poll, when the
draft's SHA-256 differs from the last gated one. Nothing about it is
per harness, and this adapter adds no rule:

- a patch's `result` event, from the `fileChange` item's
  `item/completed`, is the boundary that names the call; one patch
  touching the draft and a figure gives one boundary, and the watch
  hashes once;
- the hash is of the bytes on disk after the patch, never of the
  `diff` the item carries, as the hook gates the file and not the
  patch (`.claude/hooks/patch_paths.py:15-17`);
- a patch the server declined writes nothing (CX8), so it gives no
  gate;
- a write through a once-approved shell line is caught by the poll, as
  on Claude Code.

**The model's side** is the project's `postToolUse` gate hook on
`apply_patch` (`.codex/hooks.json`), which runs only when the person
trusted it (B carries that trust) and only when the model offers
`apply_patch` (HARNESS.md, "Which calls never reach the channel").
When it does not run, B's notice says so and the `gate` event still
shows the failure on the page.

**Binding from a patch.** A patch's card under `read`, for the one
draft it writes, offers *for this draft* through `decide_all`'s `bind`
(F). A patch that writes two drafts offers no `bind`, since no single
binding would admit it.

## I. Subagents

Codex 0.172.0 lists `spawnAgent` and its kin among `collabAgentToolCall`
tools, and a spawned agent runs on its own thread. B pins
`features.multi_agent_v2 = false` (Q2), so a later default cannot bring
the `subAgentActivity` item G does not map. #1339 H leaves them
to this plan.

**Measured (CX7, 0.173.0): the first case holds.** The subagent's items
and requests arrive on the same connection with its thread's id (the
`collabAgentToolCall`'s `receiverThreadIds`; no `thread/started` is
sent for it), and its shell carries the scope variable. `spawn_agent`
itself asks nothing: it is offered behind `tool_search`, in the
`multi_agent_v1` namespace, and runs as an item, as `Tool("Agent")`
would be allowed by `decide` (#1335 E, rule 4). The parent's turn can
end before the subagent's calls. With `features.multi_agent_v2`, off by
default, the parent's item is `subAgentActivity` instead, which B's
pin keeps away (Q2). `spawn_agent` is reached only through
`tool_search`, which stays on (Q3), so Codex subagents stay on in the
webapp.

**Settled by CX7:**

- **If** a subagent's approval requests arrive on the same connection,
  each with the subagent thread's id, and its shell carries the scope
  variable, `features.multi_agent` stays on. Its requests reach
  `decide` under the session's one scope, its events carry its thread
  id in `agent`, and #1336's card shows the subagent label.
- **Otherwise** B writes `features.multi_agent = false`, and the
  tripwire (G) stops a turn whose `collabAgentToolCall` starts anyway.
  The skills that use subagents fall back to running inline, as they
  already must on harnesses without subagents.

Either way no decision keys on the agent id (#1339 H).

## J. Choosing Codex, and the page

**The harness choice** (#1335 I). `harness.py` stops refusing `codex`.
Before the server binds:

- `shutil.which("codex")` finds it, else exit 2 naming the install
  command `npm install -g @openai/codex`;
- `codex --version` reports 0.173.0 or later, else exit 2: "the webapp
  needs Codex 0.173.0 or later (found `<v>`)". 0.173.0 is the release
  S1 measured B's keys on (Q4). Older releases are not measured; later
  ones run, and their unknown messages meet the fallbacks in F and G.

`launcher_configs.harnesses(root)` (#1335 I) already lists `codex` when
`.codex/hooks.json` exists (`core/launcher_configs.py:14`), which
`chitragupta init --agent codex` writes (`core/init.py:47`).

**The resume command.** A Codex thread resumes only from the webapp's
home, so the id alone no longer resumes it in the terminal. The
`session` event gains `resume`, the command line that does, built by
the adapter: `claude --resume <id>` for Claude Code, `CODEX_HOME=<home>
codex resume <id>` for Codex (`$env:CODEX_HOME=...;` on Windows).
`agent/AgentHeader.vue` (#1336 F) keeps the eight-character id and its
tooltip, and its copy button becomes "Copy resume command", copying
`resume`. The field is additive and generated through #1276.

Nothing else on the page changes: it never reads `harness`, except to
show it in the header's tooltip.

## Harness facts to measure first

Already measured, and not repeated (HARNESS.md, "Approval channels and
per-call checks", Codex 0.172.0): the two approval requests and their
four answers; `untrusted` asking for every command, `ls` and `cat`
included, and for every `apply_patch`; waiting 200 s; stdin closed
while pending; two prompts sharing context; a hook's *ask* and *allow*
ignored; hook trust through `[hooks.state] trusted_hash`; bubblewrap
failing in a container.

Measured in S1 (against Codex 0.173.0, as recorded below) with the
scripted stand-in model (a local Responses-API server, named in the
home's `model_providers`, that streams fixed replies and tool calls),
driven over stdio:

| # | Fact | How |
| --- | --- | --- |
| CX1 | `item/agentMessage/delta` streams before `item/completed`; the process idles between turns | a slow-streamed reply, then a second prompt |
| CX2 | `command`'s wrapper form; `item/started` precedes each request; a `fileChange` item's paths are absolute; when `patchUpdated` comes; `grantRoot` is null under `danger-full-access` | `exec_command` and `apply_patch` calls (add, update, move, delete), with and without a `workdir` |
| CX3 | the variable reaches the shell's child through the login shell, from the process environment and from the dotted `config` key each alone; `sys.orig_argv[1:]` equals the unwrapped line's words | #1335's stub `chitragupta` logging `sys.orig_argv` and its environment |
| CX4 | `turn/interrupt` mid-stream and mid-approval: the `turn/completed` status, what a pending request gets, and that the next prompt works | interrupt in both places |
| CX5 | `kill -9`, a new process on the same home, `thread/resume`: the earlier turn is in the model's input, and the policy keys hold | the stand-in checks its request; a command still asks |
| CX6 | B's config takes effect (`config/read`); web search, image viewing and MCP tools are not offered; a carried `hooks.state` runs the project's gate hook; `auth.json` is written through its link | the stand-in logs the tool list; a rule and an MCP server in the person's home have no effect; `codex login --with-api-key` under the webapp's home |
| CX7 | with `multi_agent` on, a spawned agent's requests: which connection, which `threadId`, the variable in its shell | the stand-in calls `spawn_agent`, whose child runs a command |
| CX8 | what the model receives for a declined command and patch; a declined patch writes nothing | the stand-in logs its `function_call_output` |

Results go into HARNESS.md's section as a subsection, "Codex
app-server session"; the raw transcripts go into
`tests/fixtures/harness_payloads/codex_app_server/`, with the project
path replaced by `/project` and the home by `/home/user`, dated and
versioned in that directory's `README.md` as its existing Codex
fixtures are. **If CX3 fails** for the process environment, the
variable is set only through `config`, and the reverse. **If it fails
for both**, the work stops and the owner is told, since the guard would
not act.

**Measured on 2026-12-02 (S1), Codex 0.173.0**, the release installed
that day rather than the 0.172.0 named above (HARNESS.md, "The webapp
session's Codex app-server"; transcripts in
`tests/fixtures/harness_payloads/codex_app_server/`). CX1, CX3, CX4,
CX5, CX7 and CX8 hold; CX3 holds for both forms, so E's (c) stands and
the work goes on. Applied to the sections above:

- **CX6, two of B's keys:** `approval_policy = "untrusted"` in
  `config.toml` stops 0.173.0 from starting, so B writes no
  `approval_policy` and the thread's parameters carry it (D already
  sends them); `tools.view_image` is unknown, and B writes
  `features.view_image = false`. B's `config/read` check follows. The
  rest of CX6 holds, the auth link included.
- **CX2:** `patchUpdated` comes only under an under-development
  feature, before `item/started` and with relative paths, so F takes a
  patch's paths from `item/started` alone. The wrapper, the order, the
  absolute paths and the null `grantRoot` hold.
- **CX7:** the first case of I holds, so subagents stay on.
  `spawn_agent` runs without a request, behind `tool_search`; G shows
  it as `Agent`, the owner's one subagent name. `tool_search` stays
  on for it (Q3).
- **CX4, CX5, CX8:** D and F record what Codex does; nothing changes,
  except that a turn killed mid-way survives a resume, unlike on
  Claude Code.

The questions S1 raised are Q2 to Q6 below, decided by the owner on
2026-12-02 and applied to B, D, G, I and J.

## Slices

One PR each, test-first per DEVELOPER-AGENTS.md, with every local check
run and the docs each touches swept.

### S1. Measure the Codex session

- **Scope and files:** CX1 to CX8 in `docs/HARNESS.md`; the transcripts
  and the README; this plan.
- **Tests first:** `tests/test_harness_fixtures.py` (#1335 S1) gains the
  Codex transcripts: each line is one JSON-RPC message, and each holds
  the methods and item types S3's tests rely on.
- **Done:** "A measured Codex session is recorded in `docs/HARNESS.md`
  before the adapter lands".
- **Status: done in substance (2026-12-02),** against Codex 0.173.0;
  the results are above, under "Harness facts to measure first".

### S2. The core: `decide_all`, the Codex home in rule 1, shell reads

- **Scope and files:** `core/policy/decide.py` (`decide_all`,
  `Layout.codex_home`), `cards.py` (the several-path card);
  `core/policy/lines.py` and `decide.py` for F's shell reads;
  APPROVAL-MODEL.md, "The read rule" (its Codex row) and the Codex row
  of "In the webapp" (web search, image viewing and MCP off).
- **Tests first** (`tests/core/policy/test_decide_all.py`): one action
  equals `decide`; any deny wins, first in order; all allow; the grant
  tuple and its `None`; `bind` shared, differing and absent, with the
  invariant checked for every case; a line or file naming the Codex
  home denies; F's shell reads, as a table of lines and verdicts: each
  program and option allowed inside the roots, and asked for with a
  pipe, a redirect, an unknown option, no path or a path outside.
- **Done:** the `decide` half of "A request `decide` denies is
  declined, one it asks about shows the card".
- **Built on 2026-12-02 (no version bump; the issue's PR bumps it).**
  Where it differs from B and F, and what S3 and S4 rely on:
  - **`decide_all` is in `core/policy/several.py`,** not `decide.py`,
    which would pass C2's 250 lines. `decide_all(actions, scope,
    layout)` raises `ValueError` for no action (the session's "an
    exception answers *deny*"), and returns `decide`'s own `Decision`
    for one.
  - **The grant set is `Decision.grants`.** `grant` keeps one key, so
    `decide`'s answers are unchanged; a joined ask has `grant` `None`
    and `grants` the tuple of every asking action's grant (repeats
    dropped), or `()` when one has none. `Decision.answers` and
    `cards.answers(grants)` read it. **S3:** the session must test a
    held grant as "every key of `grants` held, and `grants` not empty",
    and store every key on *for this conversation*, instead of
    `decision.grant`.
  - **No `bind` yet.** `Decision` has no `bind` field until #1339
    adds it, so `decide_all` joins none and the invariant test waits
    for it. #1339 adds the join F describes (shared `bind`, else
    `None`) in `several.py`.
  - **The card** is `cards.several(why, [(subject, verdict), ...])`:
    the first asking reason's text, a blank line, and one
    `` - `<subject>`: allowed|asks `` line per action. A file's subject
    is its path relative to the root where inside it, else the
    resolved path; a line's is the line.
  - **`Layout.codex_home`** is optional (`None` keeps the Claude Code
    session unchanged); S3 sets it in `sessions.py`. A file in it, by
    any route (`..`, a link, another case), and a line naming its path
    or its 16-hex name, deny as `scope_file`. B's "a write to it is
    already denied by rule 4" did not hold: rule 4's `.codex/` is the
    project's, and the home is under the person's.
  - **Shell reads** (`lines.read_line`, then `decide._shell_read`,
    after the plain test and before rule 5): the allowlist is F's,
    with each option its own word and every option before the first
    operand (a BSD `getopt` or `POSIXLY_CORRECT` stops there, GNU
    permutes), and `-n`, `-C`, `-A`, `-B` and `-m` taking a number.
    Two differentials found while building it close more than F said:
    - **Spelling.** Every word is bare (`[A-Za-z0-9._/-]`) or wholly
      quoted with printable ASCII and no quote, backslash, backtick or
      `$`; a path also holds no glob, comma or tilde. PowerShell would
      read a bare comma as an array (`foo,../../x` becomes a second
      path), and expands globs and `~` even in quotes for `cat`; shlex
      and the shell disagree on backslashes. So `sed -n 1,200p` asks
      (`sed -n '1,200p'` allows), and a Windows absolute path never
      reads.
    - **Searches never read** (security review, 2026-12-02). `rg -g
      '**' x content` searched `content/.webapp/` (measured, ripgrep
      14.1.1), as did any `rg` after a `!.webapp` line in an ignore
      file; a recursive search also follows links planted under
      `content/` (`rg -L`, `grep -R`, or the person's
      `RIPGREP_CONFIG_PATH`). So every `rg` and `rgrep`, a `grep` with
      a recursive option, and a `grep` naming a directory ask as
      `read_outside`, once or deny, whatever their paths; `rg` left
      F's table. `read_outside`'s card text now names a search.
    A path that resolves into the webapp's files denies; one outside
    the roots falls through to rule 5 (`other_program`, grant: the
    line), as before.

### S3. The adapter, its home, and the harness choice

- **Scope and files:** A to G and J's choice: `webapp/agent/codex.py`,
  `_codex_messages.py`, `codex_home.py`, `adapter.py`
  (`ApprovalRequest.actions`), `harness.py`, `session.py` (calls
  `decide_all`); `test_no_always.py`'s strings.
- **Tests first:**
  - every recorded transcript converts to the expected events and
    actions (`tests/webapp/agent/test_codex_messages.py`): the wrapper
    forms, `cwd` elsewhere, each request kind and field in F, each item
    and notification in G, deltas and their absence;
  - `fake_codex.py` speaks the recorded protocol, its scenario chosen
    by the prompt's text, so no CI leg needs Codex: two prompts sharing
    a thread, deltas in order, interrupt with a pending request,
    `thread/resume` with `excludeTurns: true` after the fake exits, a
    patch over two files, a `patchUpdated` while pending, an unknown
    request, a web-search item (the tripwire), a mismatched
    `config/read`;
  - the tripwire test (G): the offered tools in a transcript recorded
    under B's config on 0.173.0 are within the known set;
  - `codex_home.py`: the allowlist keeps the model keys and drops
    `rules`, MCP servers, `approvals_reviewer` and a profile's policy
    keys; the fixed keys include `multi_agent_v2`, `remote_plugin`,
    and the goal keys; the carried `hooks.state` and
    `projects` tables are only this root's; the home is `0700`; the
    link, and the copy-back fallback's three cases;
  - the harness choice: `codex` missing, too old, and current.
- **Done:** "Two prompts in one tab share context through one
  long-running `codex app-server`; replies stream; interrupt works; a
  crashed session resumes", against the fake.
- **Decided (owner, 2026-12-02), built in S3 in
  `core/policy/homes.py`** (`decide.py` is near C2's limit), each on
  every harness and recorded in APPROVAL-MODEL.md's always-denied list:
  - **Decided (owner, 2026-12-02): a line naming `CODEX_HOME` denies**
    as `scope_file`, in every spelling the scope variable's rule reads
    (`$CODEX_HOME`, `${CODEX_HOME}`, quoted, backslash-escaped,
    `printenv`, `env -u`, `unset`, `export`, PowerShell's `$env:`,
    cmd's `%...%`, `sh -c`), and, unlike the scope variable, in a
    leading assignment too.
  - **Decided (owner, 2026-12-02): all of `~/.codex` denies**, not
    only this project's webapp home: other projects' homes under
    `chitragupta-webapp/`, the person's `auth.json` and every other
    file. `Layout` gains `home` and `codex_dirs` (`~/.codex`, and
    `$CODEX_HOME` when the server's environment sets it), which
    `sessions.layout` fills for every harness. A file is matched by
    resolved, case-folded path, with a leading `~`, `$HOME` or
    `${HOME}` expanded first, so `..`, a link and another case reach
    it; a line is denied when a word resolves inside one, when it
    names `~/.codex` or `$HOME/.codex`, or when a word holding a glob
    (`*`, `?`, `[`, `{`) could match the directory or a path in it
    (`~/.c*x`, `~/.*`, `~/**`).
  - **Decided (owner, 2026-12-02): writes to the root's `AGENTS.md`
    and `CLAUDE.md` deny as `protected`** under every scope and grant,
    matched by resolved, case-folded path, so a write through a link to
    either, or by either to its target, is refused. Reads of
    `AGENTS.md` stay allowed; files of those names elsewhere keep
    their rule.
  - **Decided (owner, 2026-12-02): every `rg` keeps its once-only
    card;** the owner accepted the cost.
- **Built on 2026-12-02 (no version bump; the issue's PR bumps it).**
  Where it differs from A to J, and what S4 and #1341 rely on:
  - **Modules.** `codex.py` (the process and its JSON-RPC),
    `_codex_messages.py` (pure: notifications, requests, the
    tripwire), `_codex_calls.py` (each call's verdict, for the
    tripwire), `_codex_shell.py` (a command request's `Action`),
    `_codex_checks.py` (pure: the `config/read`, thread and
    `hooks/list` checks), the last three split out for C2,
    `codex_home.py`, and
    `_pipes.py`, the stderr tail, the line write and the escalating
    stop, now shared by both adapters.
  - **The goal key is `[features] goals = false`** (0.173.0's
    `codex features list`); `config/read` reports it, and the
    stand-in was then offered no goal tool. The adapter checks every
    fixed key, `check_for_update_on_startup` and
    `shell_environment_policy.inherit` included, and `approval_policy`
    unset; then the thread response's `approvalPolicy`,
    `approvalsReviewer` and `sandbox.type` (`dangerFullAccess`).
  - **The home** is prepared once in `serve`, before the lock and the
    bind, so a person's `config.toml` that does not parse refuses
    there (the model provider must never change silently); each
    process start reuses it. Only `trust_level` of the project table and
    `trusted_hash` of each hook state are carried. `auth.json` is linked
    under a random temporary name; the copy fallback records the
    person's hash beside it (`.auth.json.sha256`), so a copy Codex
    refreshed is settled at the next start too, and `Sessions`' new
    `on_stop` settles it when the server stops. Secrets are written
    through `mkstemp`, `0600` from creation.
  - **No `session` events from the adapter.** G's `session` rows are
    the session's own (#1335 S5): it sends one on every attach and
    renew, and Claude Code's adapter sends none, so S4's parity test
    can hold. A process exit is a non-fatal `error` then `turn_end`
    (`error`), as on Claude Code, rather than G's fatal error.
  - **Request keys** are `<process generation>.<JSON-RPC id>`, since
    Codex numbers its requests from 0 in every process.
  - **The gate-hook notice** is sent when no trusted (or managed),
    enabled project `postToolUse` hook is listed, which also covers an
    untrusted project, whose hooks are not listed at all.
  - **A `patchUpdated` after `item/started`** declines the pending
    request and yields `Withdrawn(by="policy")`; the session refuses
    the card with "the call changed while it waited".
  - **The tripwire** sends an `error` event, declines every pending
    request, interrupts the turn, and a subagent's turn too when the
    item was the subagent's. Besides unmapped item types it trips on
    a command or patch that outputs or completes without a request
    (security review, below), and on `item/autoApprovalReview/started`.
  - **The always-style answers** are checked by an `ast` walk of
    `webapp/agent/` in `test_codex_messages.py`, until #1339's
    `test_no_always.py` exists to take the four strings.
  - **The program** is found by `programs.resolve_program`, PATH's
    absolute entries only and an `.exe` on Windows, so npm's
    `codex.cmd` shim on Windows is not run (Risks: Windows is not
    measured).
  - **Measured against the real 0.173.0** with the stand-in model, a
    throwaway home and a `/tmp` project, driving `CodexAdapter`
    itself: two prompts on one thread, a command asked and run, a
    patch over two files asked with both absolute paths, and a resume
    after `kill` with the same thread id.
- **Security review findings, fixed in S3** (each test-first):
  - **The `~/.codex` deny missed spellings** (`~user`, `"$HOME"`,
    `$(echo ~)`, `${HOME:-x}`) **and lines that change directory
    first** (`cd ~ &&`, `env -C`, `git -C`, `pushd`, a subshell). Now
    any line with a path segment that is `.codex` in any case, or a
    glob more than wildcards that could match it, denies, whatever
    spells the directory before it. The project's own `.codex/` is
    still reached by a file tool, by path (it asks as `read_outside`).
    The tests whose names held `codex_home` were renamed: their
    temporary paths named the variable, so every line in them was
    denied for that alone.
  - **`decide_all` took the first asking reason**, so a patch joining
    a write with a sign-off lost the sign-off's card, recheck and
    once-only answers. Now a request of several calls holding a
    sign-off is denied (reason `sign_off`, telling the model to make
    that call alone), and the strongest asking reason names the card
    whatever the order: `every_time`, then `unknown_tool`,
    `read_outside`, `not_plain`, then the rest by name.
  - **`codex_home.py` wrote secrets to a fixed `.tmp` under the umask**
    and chmodded after, following a link planted there. Now every
    write goes through `mkstemp` beside its target, `fsync`, rename,
    and removal on error.
  - **A call Codex runs without a request never reached `decide`.**
    Measured (CX9, HARNESS.md; `known_safe.jsonl`,
    `known_safe_code_mode.jsonl`): under the webapp's home and thread
    parameters every command asked, fifteen "safe" ones, four
    `exec_command` variants and five calls from the code-mode `exec`
    tool, so no setting was needed and Codex stays usable. The
    adapter still trips on a command or patch that outputs or
    completes without one, with a refusal (`unasked`) and no result.
  - **That tripwire failed open four ways** (an id counted as asked
    when any request named it, empty ids included; a declined call
    that later ran was not noticed; automatic reviews after the first
    were deduplicated away; an asked id outlived its process and turn).
    Now each call's verdict (waiting, accepted, declined) is kept by
    thread and item id, set only by a command or patch request with a
    non-empty id and by the answer sent, and forgotten with the
    process and at its thread's turn end. Output from a call not
    accepted, or a completion neither accepted nor declined as
    declined, trips; an empty id always trips; a review trips by its
    turn and id. Rechecked against the real 0.173.0: no false trip.
- **Tests never reach the person's Codex home:** `tests/conftest.py`
  points `CODEX_HOME` at a fresh temporary directory in every test.
  Before it, a CLI test of `--agent codex` served the webapp with the
  host's `codex` and built a home under the real `~/.codex`; those
  directories, made by these test runs only, were removed.
- **Found while building, for the owner** (not decided here):
  - **The tools depend on the model's slug** (HARNESS.md). The
    tripwire test reads `tools_offered.jsonl`, recorded with a slug of
    the family the CX transcripts imply. A newer slug is driven through
    a code-mode `exec` tool (its commands still ask, CX9) with a
    `collaboration` namespace, `clock.sleep` and asynchronous
    user-message tools; under it the tripwire would stop a turn that
    spawns a subagent (`subAgentActivity`, Q2) or sleeps.
  - **Codex's own skills** live in the webapp home's `skills/`, under
    `~/.codex`, which the agent may no longer read by any route.

### S4. One event shape, the page, and the docs (closes #1340)

- **Scope and files:** the `session` event's `resume`
  (`webapp/agent/events.py`, both adapters), #1276's schema;
  `frontend/src/agent/AgentHeader.vue`; the smoke test's Codex
  scenario; `docs/SECURITY.md`, "Local webapp" (the Codex home, its
  auth link, the sandbox off); HARNESS.md's status line; `cli/webapp.py`
  and `cli/command_help.py` help text naming `codex`.
- **Tests first:**
  - **the parity test** (`tests/webapp/agent/test_one_shape.py`): the
    same five scenarios (a streamed reply, a call that asks and is
    answered *once*, an always-denied line, a sign-off card, a
    *for this draft* bind from a write) run through the routes with
    `fake_claude.py` and then `fake_codex.py`; the two event streams
    are equal once ids, `harness` and `resume` are masked;
  - through `httpx.AsyncClient` with the fake Codex on a copy of the
    sample project: a declined request writes nothing under `content/`
    or `papers/` (the tree compared byte for byte); an asking request
    waits with the clock run ahead and shows its card; both reach the
    stream as `approval` and `refusal`; a bound draft's patch gives one
    `gate` event; a closed tab declines what is pending;
  - vitest: the header copies `resume`, and falls back to the id when
    it is absent;
  - the smoke test runs one scenario with `--agent codex` and a `PATH`
    whose `codex` runs the fake: a card answered *once*, then a result.
- **Done:** "A request `decide` denies is declined, one it asks about
  shows the card and waits, and both appear in the conversation;
  nothing under `content/` or `papers/` is written without an allow";
  "The page behaves the same as with Claude Code (one event shape),
  shown by a test"; the rest of #1340's checklist.
- **Decided (owner, 2026-12-02), built in S4:**
  - **Newer-model tools: the tripwire stays as it is.** The code-mode
    `exec` tool's `collaboration` namespace, `clock.sleep` and the
    asynchronous message tools are not mapped; a turn that uses one
    stops. Recorded in HARNESS.md's maintainer decisions.
  - **Codex's default-on extras are off in the fixed keys,** each
    checked through `config/read` at start, a mismatch fatal. Measured
    with `codex features list` on 0.173.0 under a throwaway home.
    Narrowed below (a dropped or renamed feature key warns).
  - **Codex's own skills under the webapp's home stay unreadable**, as
    the `~/.codex` deny makes them. Intended.
  - **Windows: `codex.cmd` stays refused**, now with a message that
    names it and the remedy; Codex on Windows is a known gap.
- **Built on 2026-12-02 (no version bump; the issue's PR bumps it).**
  Where it differs from the scope above, and what #1341 relies on:
  - **The extras.** `codex_home.FIXED["features"]` gains `apps`,
    `image_generation`, `browser_use`, `browser_use_external`,
    `browser_use_full_cdp_access`, `browser_annotation_api`,
    `computer_use`, `in_app_browser`, `in_app_local_automation`,
    `plugins`, `plugin_sharing`, `skill_mcp_dependency_install`,
    `tool_suggest`, `guardian_approval`, `auth_elicitation`,
    `daemon_auto_start`, `daemon_updates` and `sleep_tool`, every one
    `false`: the stable, default-on features that add a tool, a
    browser, plugins, a model's review of approvals, MCP sign-ins, a
    background daemon or `sleep`. Left on: what the session needs
    (`shell_tool`, `unified_exec`, `write_stdin_approval`, `hooks`,
    `multi_agent`, `skill_search`, `code_mode_host`, which a newer
    model's commands run through) and internals with no tool (model
    discovery, MCP connection plumbing with no MCP server, transport).
    `extras_off.jsonl` is the real 0.173.0's `config/read` under the
    home `prepare` builds; `test_codex_tools.py` checks it reports
    every fixed key. `tools_offered.jsonl` was not re-recorded: under
    the old keys it already offered only the known tools for that slug.
    A release that drops a key stopped the session at start, under the
    owner's "mismatch fatal"; narrowed below.
  - **`resume` is on `turn_end` too, not only `session`.** The page
    learns the session id from `turn_end` (#1336 S3), so a `resume` on
    `session` alone would be stale for the whole first conversation.
    The adapters put `resume: null` on every `turn_end`; the session,
    which knows the adapter, fills it from `Adapter.resume`, as it does
    on `session`. `_resume.py` builds `claude --resume <id>` and
    `CODEX_HOME=<home> codex resume <id>` (`$env:CODEX_HOME='<home>';`
    on Windows), quoting the home and an odd id for the shell.
  - **The parity test found two real differences,** both fixed:
    - a call Codex completed as `declined` gave no `result`, so the
      page showed it "Running…" for good. `Calls` now keeps what each
      declined call was told (the session's refusal message, a patch's
      decline reason, or "Refused: the webapp declined this call." for
      an interrupt), and its completion gives a failed `result` with
      it, as Claude Code's `tool_result` does. G's "declined: nothing"
      row no longer holds;
    - a file was named absolutely on one harness and from the root on
      the other. Claude Code's file tools' `command` subject, and every
      card's and refusal's subject on both, now name a file inside the
      root from it, as G names a patch's paths.
  - **What the parity test masks:** ids (`call`, `request`,
    `session_id`), `harness`, `resume`, `tool` (the page never reads
    it: `Bash` against `shell`, `Write` against `apply_patch`), the
    prompt's text (each fake reads its own script) and a successful
    call's `output` (each fake's own tool output). Everything else,
    `seq` included, is equal across the five scenarios.
  - **Not built here: the bind scenario and the gate event.** #1339's
    draft scope (`bind`, *for this draft*, the `gate` event) is not on
    `main`, so the parity test's fifth scenario is a write the person
    denies, and "a bound draft's patch gives one `gate` event" waits
    for #1339, whose plan names the Codex boundary (H).
  - **Through the routes** (`test_codex_routes.py`), on a copy of the
    sample project: two patches and a line the policy denies and a
    patch and a line the person denies leave `content/` and `papers/`
    byte for byte; each is a `refusal` and a failed `result`; an ask
    waits with the clock run ahead; a closed tab declines.
  - **The e2e test** gains `codex.test.ts` (Chrome and Firefox): the
    harness's `launch("codex")` puts a `codex` running `fake_codex.py`
    on `PATH` (the fake now answers `--version`), and every server it
    starts gets `CODEX_HOME` in its scratch directory.
  - **Windows:** `harness._shim_only` names a `codex.cmd` on an
    absolute `PATH` entry when no `codex.exe` is found.
  - **A manual run of the real `codex` needs `HOME` set too.** 0.173.0
    will not make its helper links under a temporary `CODEX_HOME` and,
    with the person's `HOME`, made them in `~/.codex/tmp/arg0-linux/`
    instead (S4's first `codex features list`). Recorded in HARNESS.md.

- **Decided (owner, 2026-12-02), after S4's build:**
  - **A dropped or renamed feature key warns; it does not stop the
    session.** `_codex_checks.unreported` lists each fixed
    `[features]` key absent from `config/read`; the adapter sends one
    non-fatal `error` event naming them all (as the gate-hook notice)
    and logs it as a warning on `chitragupta.webapp.agent.codex`, and
    `mismatches` skips those keys. A feature reported with the wrong
    value (`true`, or `null`), a `features` that is not a table, a
    wrong `approval_policy`, sandbox or reviewer, and any non-feature
    fixed key missing stay fatal: fail closed, so an unknown state is
    reported and a known-wrong state never runs. Tests first: a missing
    feature key warns and the session starts; a wrong value stops it;
    a missing non-feature key stops it.
  - **`resume` on `turn_end` as well as `session` is accepted as
    built.**
  - **The parity test's masks are accepted as built:** the tool name
    and a successful call's raw output, with ids, `harness`, `resume`
    and the prompt's text.
  - **#1340 closes without the bind and gate parity scenarios.** "A
    *for this draft* bind from a write" and "a bound draft's patch
    gives one `gate` event" move to #1339, as a test requirement of
    the slice that builds bind and gate there
    ([plans/1339-draft-scope.md](1339-draft-scope.md)), both run
    through `tests/webapp/agent/test_one_shape.py` for both harnesses.

### Follow-up (2026-12-03): security review of the merged adapter

A PATCH after #1340 closed, each finding fixed test-first and fail
closed, measured on 0.173.0 with `HOME` and `CODEX_HOME` in scratch
folders, a local stand-in model and a dummy key (HARNESS.md, CX10 and
CX11; transcripts `probe_*.jsonl` and `project_layer_*.jsonl`).

- **Nothing pinned "every command asks" (high).** No setting turns off
  Codex's list of safe commands (CX10). Each start now probes before
  any prompt: an ephemeral thread under D's policy whose model is a
  stand-in on 127.0.0.1, named in `thread/start`'s `config`, that calls
  `ls` once. Codex must ask; a run, no request, or no end within 30
  seconds refuses the start. The probe's messages never reach the page,
  and every request on its thread is declined. `fake_codex.py` gains
  modes where it runs `ls` unasked, never calls it, hangs or exits.
- **`unwrap` trusted any program named like a shell (medium).** Now
  only a literal path is trusted: the account's login shell, or an
  `sh`, `bash` or `zsh` on `PATH`, in `/bin` or in `/usr/bin`, already
  normalised and owned by root along it and its real path. Nothing an
  agent can make (`./evil/bash`, a link to `/bin/bash`,
  `/bin/../bin/bash`) is resolved into trust, and nothing is unwrapped
  on Windows, where PowerShell's wrapper is no longer unwrapped either.
  Root-owned links such as `/bin` to `usr/bin` or `/bin/sh` to `dash`
  still pass, so the measured `/bin/zsh` wrapper keeps working on a
  merged-`/usr` host; a test runs that case where the host has one.
- **B's carried trust (medium), and what CX11 found.** Option (a),
  carrying no trust, does not keep the project layer off: a
  full-access thread trusts an undecided project itself and loads its
  MCP servers, rules, hooks, `sandbox_mode` and
  `shell_environment_policy.set`. So B's step 2 now writes a decision
  for the root and its repository's root, each the person's own from
  an exact match of real paths, else `untrusted`; and, as option (b),
  every key `config/read` reports must come from the home's own
  `config.toml` by its `origins`, checked at start and again after the
  thread starts, with `mcp_servers` and `profiles` empty and `profile`
  null. A key allowlist was measured and rejected: `config/read`
  reports about 110 default keys whatever is set. `config/read` does
  not report rules, so a `.codex/rules/` holding anything in the root or
  up to its repository's root refuses the start, trusted or not. A
  trusted project's gate hook still runs.
- **Two later review rounds, the same day.** A wrapper's program is
  matched literally, never resolved, so a link the agent made to
  `/bin/bash` is not trusted; every trust key gets a value, and a
  folder is trusted only when each of the person's keys whose real path
  is exactly it says so; and the project-layer denylist became the
  allowlist of origins above.
- **A split the fix forced:** the start sequence (handshake, checks,
  probe, the session's thread) moved from `codex.py`, which had reached
  272 code lines, to `_codex_start.py`, and the probe's run to
  `_codex_probe.py`.
- **Found, for the owner:** a project the person keeps untrusted but
  whose `.codex/rules/` holds files is refused too, since the check
  does not ask Codex about trust; and the probe adds about a tenth of a
  second to each start.

## Versioning

Every slice is a PATCH, S4 included, bumped from `main` when its PR
opens. The single MINOR, the release and the unhiding of `chitragupta
webapp` go on the PR that closes #1261. The `session` event's `resume`
and `ApprovalRequest.actions` are additive.

## Risks, and what the plan rules out

**Boundaries.**

- `core/policy/` still imports the standard library and
  `core/refusals.py` only; `decide_all` is pure, and the lightness test
  (#1335 S2) still finds no layer, ledger or `config`.
- `webapp/agent/` imports the core, never `cli/`; `cli/webapp.py` still
  imports `chitragupta.webapp` only inside `main`.
- No Codex knowledge enters `core/`: unwrapping a shell, reading a
  `fileChange` item and the answers stay in the adapter
  (APPROVAL-MODEL.md, "Later", rule 2).
- C1 and C2 hold for every new module (`docs/CODE-STANDARDS.md`).
- No new gate. No citekey is read or written; fixtures use the sample
  project's keys, and `<citekey>` where a missing one is needed.

**Ruled out:** the person's own Codex home; any `accept`-for-the-session
or rule-amending answer; `cancel`; trusting a hook on the person's
behalf; `turn/steer` or injected text; `approvals_reviewer` other than
`user`; reading `commandActions` as policy; Codex's sandbox in this
issue.

**Risks.**

- **The app-server protocol is not a stable public API.** The version
  floor, the `config/read` check, the refusing answers to unknown
  requests and the tripwire each turn a change into a refusal or a
  stopped turn, never a silent allow.
- **No kernel-level network denial.** A program `decide`'s network
  list misses still asks, with the exact line on the card (#1335's
  risk), as on Claude Code.
- **A login shell's profile** runs before every command (`-lc`). It is
  the person's own file; a profile that clears the variable fails the
  guard toward `read`, never wider, and the thread's `set` (E) is the
  second line.
- **The auth link.** A Codex release that replaces the file instead of
  writing through it is covered by B's copy-back, which never
  overwrites a file the person changed meanwhile.
- **The webapp's home grows** with every conversation's rollout. It is
  the person's, like `~/.codex/sessions/`; SECURITY.md names the path.
- **Windows** is not measured: PowerShell's wrapper and the auth link
  (a symbolic link may need developer mode) are untested. A wrapper the
  adapter does not know asks; a link that cannot be made falls back to
  B's copy.
- **A decline tells the model less** than Claude Code's deny. A model
  that retries a declined call raises another card or another refusal,
  each shown; approval fatigue is the model's residual risk.

## Coverage

Python stays at 100% line and branch: `tests/core/policy/` carries
`decide_all` and the Codex home rule; `tests/webapp/agent/` the
conversion (from the transcripts), the process and its fallbacks (with
`fake_codex.py`), the home and its auth fallback, the harness choice,
the routes with Codex, and the parity test, on every CI leg (the mode
checks skip on Windows). vitest stays at 100% line, branch, function
and statement per file; `AgentHeader.vue`'s two copy branches carry the
change. The smoke test counts toward neither bar.

## Questions for the owner

Q1 was answered by the owner on 2026-12-01; F, "Reads through the
shell", applies the answer. Q2 to Q6 come from S1's measurement
(2026-12-02) and were answered by the owner the same day; B, D, G, I
and J apply the answers.

### Q1. Codex reads through the shell, and every such read asks

Claude Code reads with `Read`, `Glob` and `Grep`, which `decide` allows
inside `content/` (#1335 E, rule 4). Codex has no file-read tool: it
runs `cat`, `sed -n`, `rg` and `ls` in the shell, which is
`Command(line)`, not `ReadFile`, so rule 5 would ask about each one with
a grant on the exact line, which never repeats. A drafting skill reads
dozens of files a turn, so a Codex session would raise a card for nearly
every step, and the page would not behave "the same as with Claude
Code".

- **(a)** Keep it: every shell read asks.
- **(b)** Add one rule to `decide`, before rule 5: a plain line whose
  program and options are in a fixed table, with every path argument
  resolving inside the read roots (`content/`, and the skill
  directories under #1335 Q3 (b)), is `ReadFile` for each path, so
  *allow*. The table is an allowlist: `cat`; `head` and `tail` with
  `-n`; `wc`; `ls` with `-l`, `-a`, `-1`; `nl`; `sed` with `-n` and one
  script matching `^\d+(,\d+)?p$`; `grep` and `rg` with `-n`, `-i`,
  `-l`, `-c`, `-w`, `-F`, `-e`, `-C`, `-A`, `-B`, `-m` and `--glob`. Any
  other option (`rg --pre`, `sed -i`, `find -exec`), a missing path
  argument (a search of the whole root) or a path outside the roots
  falls through to rule 5 and asks.
- **(c)** Trust Codex's `commandActions`, which marks reads: rejected
  in F, being "best-effort ... for friendly display".

**Decided (owner, 2026-12-01): (b), as one read rule in `decide` for
all three harnesses.** Reads are allowed inside `content/`, the skill
directories (`.claude/skills/`, `.agents/skills/`, `.opencode/skills/`)
and `AGENTS.md`; reads of `content/.webapp/`, the scope file and the
harness homes are refused. For Codex, a plain read command line
(`cat`, `sed -n`, `head`, `tail`, `rg`, `grep`, `ls`, with no pipes or
redirects) whose paths all fall inside those roots counts as a read;
`wc` and `nl` are not among them. Claude Code's `Read` and OpenCode's
`read`, `glob` and `grep` go through the same rule. APPROVAL-MODEL.md
documents the per-harness table. S2 builds it.

### Q2. Which subagent tools to pin

0.173.0 offers subagents two ways (CX7): by default through
`tool_search` (`multi_agent_v1`), giving a `collabAgentToolCall` item
that G maps; with `features.multi_agent_v2`, off today, through a
`collaboration` namespace, giving a `subAgentActivity` item that G does
not map. `features.multi_agent` is deprecated. Should B pin
`multi_agent_v2 = false`, so a later default does not bring an unmapped
item (which the tripwire would then stop), or should G map
`subAgentActivity` too?

**Decided (owner, 2026-12-02): pin it.** B writes
`features.multi_agent_v2 = false`, and `config/read` checks it. G maps
no `subAgentActivity`; one that starts anyway trips the tripwire.

### Q3. The goal tools and `tool_search`

Under B's config the model is still offered `get_goal`, `create_goal`,
`update_goal` and `tool_search` (CX6). None asks. `tool_search` only
reveals deferred tools, which under B are the subagent tools; the goal
tools keep goal state in the home and were not called while measuring,
so the items they give are unknown. Should B turn the goal tools off,
and should the tripwire treat an unknown item type from them as it
treats `webSearch`?

**Decided (owner, 2026-12-02): turn off the goal tools, keep
`tool_search` on, and add a tripwire test.** B writes the keys that
remove `get_goal`, `create_goal` and `update_goal`; S3 finds them on
0.173.0 and `config/read` checks them. `spawn_agent` is reached only
through `tool_search`, and the one measured switch for it
(`features.multi_agent = false`) also removes the subagent tools, so
`tool_search` stays on: the deep-research skill dispatches subagents.
S3's tripwire test (G) fails if a tool outside the known set, one that
never asks, is offered, or if `tool_search` reveals anything beyond the
subagent tools.

### Q4. The version floor

J requires 0.172.0 or later, but B's keys were measured only on 0.173.0,
which refuses `approval_policy = "untrusted"` in `config.toml` and
knows `features.view_image`. Should the floor become 0.173.0, the
release measured?

**Decided (owner, 2026-12-02): require 0.173.0 or later** (J).

### Q5. `thread/resume` and the deprecated history

`thread/resume` answered with a `deprecationNotice`: "Full-history
hydration is deprecated for paginated threads; use `excludeTurns:
true`" (CX5). The adapter does not read the returned turns. Should D
send `excludeTurns: true`?

**Decided (owner, 2026-12-02): yes.** D sends `excludeTurns: true` on
`thread/resume`.

### Q6. Remote plugins in the webapp's home

At start, 0.173.0 tried to sync remote plugins into the home and gave
up because an API key was in use ("chatgpt authentication required for
remote plugin catalog"); `features.remote_plugin` is on by default.
With a ChatGPT login it may install plugins, whose tools were not
measured. Should B write `features.remote_plugin = false`?

**Decided (owner, 2026-12-02): yes.** B writes `features.remote_plugin
= false`, and `config/read` checks it.
