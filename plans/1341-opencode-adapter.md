# WA-1.7: the OpenCode adapter for the webapp's agent session (#1341)

Status: **design; written 2026-12-01, not yet approved**

Written on branch `1335-harness-approval-facts` (`83c5ef725`, whose
code matches `origin/main` at `0a9139079`, 7.5.2). It is the seventh of
thirteen plans written in sequence. It builds on
[plans/1335-agent-session.md](1335-agent-session.md) (the adapter
interface, `ApprovalRequest`, the event shape, the approval flow, the
sessions and routes, the harness choice),
[plans/1339-draft-scope.md](1339-draft-scope.md) (the binding, the
gate after every edit, the `always` scan) and
[plans/1340-codex-adapter.md](1340-codex-adapter.md) (a webapp-owned
harness home, `decide_all`, `ApprovalRequest.actions`, the `session`
event's `resume`, the tripwire, the parity test). None is redefined;
where this plan adds to one of their types or rules, it names it.

**Written for** whoever implements #1341, one PR at a time, and for the
owner, whose answers (Q1 on 2026-12-01, Q2 to Q6 on 2026-12-02) are
recorded at the end.

**Assumed:** #1335, #1339 and #1340 are merged as their plans describe,
and #1336 is merged with its fake-agent smoke test. The questions of
those plans that matter here are decided (owner, 2026-12-01):

- **#1335 Q3 (b):** one read rule in `decide` for every harness; reads
  inside `content/`, the skill directories and `AGENTS.md` are allowed.
  OpenCode reads its skills from `.opencode/skills/`, and also
  `.claude/skills/` and `.agents/skills/` (HARNESS.md, "Harness facts
  learned"); #1335's read roots already include all three. OpenCode's
  `read`, `glob` and `grep` tools go through that rule.
- **#1340 Q1 (b):** a plain shell read inside the read roots is
  `ReadFile`, so *allow*. OpenCode has `read`, `glob` and `grep` tools,
  so it needs this less than Codex, but its `bash` reads benefit.
- **#1335 Q1 (b)** and **Q2 (a)**; **#1339 Q1 (c)** and **Q2 (a)**.
  None changes this plan except as noted.

**Not covered here:** the terminal's OpenCode plugin and deny patterns
(#1332); the project's gate plugin, which is unchanged
(`.opencode/plugins/chitragupta-gate.js`); a chitragupta-only tool
(APPROVAL-MODEL.md, "Later").

## Intent

`chitragupta webapp --agent opencode`, or a project set up only for
OpenCode, runs one `opencode serve` per browser tab behind #1335's
adapter interface. The page cannot tell it from Claude Code or Codex:
the same events, the same cards, the same draft binding. Every tool
call reaches the server as a `permission.asked` event, the server
answers it with `decide` (`once` or `reject`, never `always`), a
webapp-owned plugin refuses every call `decide` denies even if the
channel is skipped, and the agent's shell carries
`CHITRAGUPTA_WRITE_SCOPE_FILE`, so the core's guard holds inside every
chitragupta command.

## Decisions this plan builds on

Recorded in the issues and not reopened here.

1. **Measure first:** one real `opencode serve` session (sessions,
   prompts, the event stream, resume), recorded in `docs/HARNESS.md`
   before code relies on it (#1341; HARNESS.md's rule).
2. **The channel:** `"permission": "ask"`, so every tool call is a
   `permission.asked` event, answered at `POST /permission/{id}/reply`
   (#1341; #1261's harness table; HARNESS.md, "Each harness's approval
   channel").
3. **Answers:** `once` or `reject`, **never `always`**, because
   OpenCode's `always` grants `chitragupta *` and overrides a configured
   deny (#1341; #1339 decision 5; APPROVAL-MODEL.md, "In the webapp").
4. **A `tool.execute.before` plugin** also enforces the always-denied
   list, and fails closed (#1341).
5. **One adapter interface and one event shape** (#1335 F, H; #1261);
   refusals reach the conversation as events.
6. **`--agent opencode`** starts this adapter; whether
   `launcher_configs.py` also detects an OpenCode project is this plan's
   call (#1341; K).
7. **Every WA-1 PR is a PATCH**; the MINOR goes on the PR that closes
   \#1261 (#1261, owner 2026-12-01).

## What was seen while writing this plan

To ground the choices below, OpenCode 1.19.6's `opencode serve` was run
on 2026-12-01 in a scratch directory with no model, and its OpenAPI
document read at `GET /doc`. None of this is in HARNESS.md yet; S1
measures each point again, with transcripts (OC1 to OC10):

- **Basic auth.** With `OPENCODE_SERVER_PASSWORD` set, every route,
  `/doc` included, answers `401` without the password or with a wrong
  one. Without it the server prints "server is unsecured".
- **The password reaches the shell.** `POST /session/{id}/shell`
  printed `OPENCODE_SERVER_PASSWORD=<the password>` from `env`. A
  plugin's `shell.env` hook in the config directory set it to the empty
  string, and set another variable, for that shell.
- **XDG directories move everything.** `GET /path` named
  `$XDG_CONFIG_HOME/opencode` and `$XDG_STATE_HOME/opencode`; sessions
  went to `$XDG_DATA_HOME/opencode/opencode.db`.
- **`OPENCODE_CONFIG_CONTENT` merges; it does not replace.** With it
  holding `{"permission": {"*": "ask"}, "mcp": {}}`, the project's
  `bash: {"*": "allow"}` and its MCP server both survived in
  `GET /config`.
- **The first start installs twice.** OpenCode wrote a `package.json`
  for `@opencode-ai/plugin` into its config directory and into the
  project's `.opencode/`, and installed both. `/global/health` answered
  in about 4 s; the first call that loads the project (`GET /config`)
  waited about 76 s for the project's install.
- **`--port 0`** printed `opencode server listening on
  http://127.0.0.1:4096`.
- **The schema:** `permission.asked` carries `id`, `sessionID`,
  `permission`, `patterns`, `metadata`, `always` and an optional
  `tool: {messageID, callID}`; the reply takes `reply` (`once`,
  `always`, `reject`) and an optional `message`. A session's
  `permission` is a ruleset of `{permission, pattern, action}`, set by
  `POST /session` or `PATCH /session/{id}`. The tool ids were
  `invalid`, `question`, `bash`, `read`, `glob`, `grep`, `edit`,
  `write`, `task`, `webfetch`, `todowrite`, `websearch`, `skill` and
  `apply_patch`.

## A. Module layout

| Path | Holds |
| --- | --- |
| `chitragupta/webapp/agent/opencode.py` | the `opencode serve` process, the session, the `Adapter` methods |
| `webapp/agent/_opencode_messages.py` | events to `AgentEvent`s and `ApprovalRequest`s; pure |
| `webapp/agent/_opencode_actions.py` | a tool's arguments to `Action`s; pure; imports only `core/policy/` |
| `webapp/agent/_opencode_hook.py` | the script the plugin runs: actions, `decide_all`, a deny verdict |
| `webapp/agent/opencode_plugin.js` | the webapp's OpenCode plugin (G), copied into the home |
| `webapp/agent/opencode_home.py` | the webapp's OpenCode home: its path, its generated config, the auth link |
| `webapp/agent/_auth_link.py` | the auth link and its copy-back, moved out of #1340's `codex_home.py` |
| `webapp/agent/_local_http.py` | a standard-library client for `127.0.0.1`: JSON requests and an SSE reader |
| `webapp/agent/harness.py` | (changed) `opencode` becomes available; its version check |
| `core/policy/decide.py` | (changed) `Layout.opencode_home`, the password's name, the root's `opencode.json[c]` (Q1) |
| `core/launcher_configs.py` | (changed) `OPENCODE_PLUGIN`, and `harnesses()` lists `opencode` |
| `tests/webapp/agent/fake_opencode.py` | an HTTP stand-in for `opencode serve`, run with `sys.executable` |

`webapp/agent/` imports the core and never `cli/`, as #1335 A says.

**No new dependency.** `httpx` is only in the `dev` extra
(`pyproject.toml:61-62`); the `webapp` extra holds FastAPI and uvicorn
only (`pyproject.toml:51-54`). Options were adding `httpx` to the
`webapp` extra, a hand-written HTTP/1.1 client on `asyncio` streams, or
`http.client` in threads. **Chosen: `http.client`**, which already
decodes chunked bodies: each request runs in `asyncio.to_thread`, and
the event stream is one thread per server that reads lines and hands
each event to the loop with `call_soon_threadsafe`. Closing the
connection ends the thread. It talks to `127.0.0.1` only.

## B. The OpenCode home

**The problem.** `opencode serve` reads the person's global config
(`~/.config/opencode/opencode.json[c]`), which can hold `permission`
allow rules, MCP servers, plugins, `share: "auto"` (the conversation
uploaded to a share link) and instructions; and their data directory,
which holds `auth.json` and every session. A config file cannot be
switched off by `OPENCODE_CONFIG_CONTENT`, which merges (seen above).

**Options.**

- (a) **The person's directories**, with an inline config on top.
  Rejected: a merge cannot remove an MCP server or a plugin, and an
  allow rule's interaction with `"*": "ask"` depends on rule order.
- (b) **Temporary XDG directories** per server. Clean, but each start
  pays the plugin install, and the shown session id resumes nothing in
  the terminal (#1261).
- (c) **A persistent home owned by the webapp**, outside every
  project, built from an allowlist of the person's keys.

**Chosen: (c),** as #1340 B chose for Codex. The home is
`<data>/opencode/chitragupta-webapp/`, where `<data>` is the person's
`$XDG_DATA_HOME`, or `~/.local/share`, which OpenCode uses when it is
unset. It holds `config/`, `data/` and `state/`, made `0700` and kept
after the server stops. The opencode process gets
`XDG_CONFIG_HOME=<home>/config`, `XDG_DATA_HOME=<home>/data` and
`XDG_STATE_HOME=<home>/state`; the cache stays the person's, since it
holds downloaded model lists and packages, not policy.

**One home for every project,** unlike #1340's one per project. Codex
needs per-project trust tables; this config is the same for every
project, so one home pays the config directory's install once per
OpenCode release, and OpenCode's database already keys sessions by
project. Two servers starting at once rewrite the config only when its
bytes differ, through a temp sibling and `os.replace` (as
`webapp/_launch.py:37` writes).

`Layout.opencode_home` joins rule 1 of `decide`, as #1340 B added
`Layout.codex_home`: any read, write or line naming it is *deny*, since
it holds the auth link and the policy config.

**`config/opencode/opencode.json`**, rewritten at every server start
when it differs:

1. **Copied from the person's global config**, nothing else: `model`,
   `small_model`, `provider`, `enabled_providers`,
   `disabled_providers`. The person's file may be JSONC;
   `opencode_home.py` strips comments and trailing commas outside
   strings, and a file it cannot read gives no copied keys and a notice
   on stderr. `{env:...}` and `{file:...}` references are copied as
   they are, for OpenCode to resolve.
2. **Fixed keys:** `"permission": {"*": "ask", "webfetch": "deny",
   "websearch": "deny", "question": "deny"}`, `"share": "disabled"`,
   `"autoshare": false`, `"autoupdate": false`, `"snapshot": false`
   (no second git tree of the project, `papers/` included, in the
   home), `"formatter": false` (a formatter writes files outside any
   request), `"lsp": false`, `"mcp": {}`, `"instructions": []`.
3. **The plugin** `config/opencode/plugins/chitragupta-webapp.js`,
   copied from the package at each start when it differs. A plugin in
   the config directory loads with no `plugin` key (seen above).

The project's own config still loads: `.opencode/opencode.json` (its
skill deny list, `doctor.py:166-189`), its `plugins/` (the gate) and
its skills. The agent cannot write there (rule 4). What it adds is
handled by C's ruleset and G's plugin, and checked at start (D).

**`data/opencode/auth.json`** is a symbolic link to the person's, with
\#1340 B's copy-back fallback if OpenCode replaces the link (OC9). That
code moves from `codex_home.py` into `_auth_link.py`, used by both
homes; #1340's tests move with it. A provider key in the environment
(`ANTHROPIC_API_KEY`, `OPENAI_API_KEY`) needs no file.

## C. The server process and its password

**The process**, one per tab (#1335 decision 9), from
`asyncio.create_subprocess_exec` in the project root:

```text
opencode serve --port 0 --hostname 127.0.0.1
```

Its environment is the server's, plus the three XDG variables (B),
`OPENCODE_SERVER_PASSWORD=<32 bytes from secrets.token_urlsafe>`,
`OPENCODE_DISABLE_AUTOUPDATE=1` and
`CHITRAGUPTA_WRITE_SCOPE_FILE=<the session's scope file>`. Never
`--mdns`, which binds every address, and never `--cors`.

**The port** is read from the first stdout line matching `listening on
http://127.0.0.1:<port>`, within 30 s, else an `error` event
(`fatal: true`) with stderr's tail. OpenCode tries 4096 first; a second
server gets another port, and that line is the only one on stdout
(OC10). Later output goes to the server's log.

**The password.** Without it any local program could reply to a
permission request, `PATCH /config`, or run a command through
`POST /session/{id}/shell`, which asks nothing (seen above). With it,
only the adapter, which sends it as HTTP basic auth (user `opencode`),
can. It is new for each process and never written to disk; the
server's own config has no password key (the schema's `ServerConfig`).

**It must not reach the agent.** The plugin's `shell.env` hook sets
`OPENCODE_SERVER_PASSWORD` to the empty string in every shell (G);
OC4 found the `bash` tool's shell, and a child session's, with the
variable set and empty.
`decide`'s rule 1 also denies a line naming `OPENCODE_SERVER_PASSWORD`,
as it does the scope variable. The process environment itself stays
readable by the same user (`/proc/<pid>/environ`); Risks records it.

**The session's ruleset**, sent with `POST /session` and again with
`PATCH /session/{id}` on resume, in this order:

1. `{"permission": "*", "pattern": "*", "action": "ask"}`;
2. every `deny` rule of the merged config, copied from `GET /config`
   (the project's skill denies among them), so no configured deny is
   lost;
3. `deny` for `webfetch`, `websearch` and `question`, for every tool id
   from `GET /experimental/tool/ids` outside G's known set (a project's
   custom tool), and `{"permission": "<server>_*", "pattern": "*",
   "action": "deny"}` for every server `GET /mcp` names, so the model
   is not offered them (a deny removes the tool, HARNESS.md). OC3 found
   that an MCP tool, named `<server>_<tool>`, is not among the tool ids,
   so it needs the server's own rule;
4. `deny` for `task`, so no child session is started (Q3), and
   `{"permission": "skill", "pattern": "customize-opencode", "action":
   "deny"}`, so OpenCode's own skill, about changing its configuration,
   is not offered (Q5).

Rule 1 is there to turn every configured `allow` (the project's or the
person's) into *ask*. That holds only if a session rule placed later
wins over the config; OC3 measures it. **If it does not**, the adapter
refuses to start when the merged config holds any `allow`, naming the
file that holds it. **OC3 holds** (S1): OpenCode matches the agent's
defaults, then the config, then the session's rules, the last match
winning, so this fallback is not built. A `task` child does not get
rule 1, though (OC7), so rule 4 denies `task` always (Q3).

## D. The session's life

**Start** (`start(resume)`):

1. Write the home (B) and the plugin's settings (G), start the process,
   read the port (C).
2. Open `GET /event` before anything else, so no event is missed.
3. **Readiness:** `GET /config`, with a 300 s timeout. It loads the
   project, so it waits for the first start's installs (below). Its
   body shows `{env:...}` values resolved, a provider key included
   (every S1 run), so it is never logged.
4. **Checked, not trusted:** in `GET /config`, `share` is `disabled`,
   `autoupdate` and `snapshot` are false, and `permission["*"]` is
   `ask`; the plugin wrote its ready file (G); `GET
   /api/permission/saved` is empty, and any saved grant is deleted with
   `DELETE /api/permission/saved/{id}`, noted on stderr (the home is
   the webapp's; OC6 measures whether OpenCode ever saves one). A
   mismatch is an `error` event with `fatal: true`, and no prompt is
   sent.
5. With no `resume`: `POST /session {title: "chitragupta webapp",
   permission: <C's ruleset>}`. With `resume`: `GET /session/{id}`; if
   found, `PATCH /session/{id} {permission: <C's ruleset>}`, so a
   resumed session runs under today's rules; if not, a new session and
   a non-fatal `error`, "Could not resume `<id>`; this is a new
   conversation".
6. `session_id` is the session's `id`. The `permission` that
   `POST /session` echoes must equal what was sent; the one `PATCH`
   echoes must end with it, since `PATCH` appends the rules sent to the
   session's earlier ones (OC6). The later rules win, so a resumed
   session runs under today's; its list grows by one ruleset a resume.

**The first start.** Seen above and in HARNESS.md: OpenCode installs
`@opencode-ai/plugin` into the home's config directory and into the
project's `.opencode/` before it loads the project: about 150 s in OC8,
with the registry traffic over in seconds. Offline the install fails
with a warning and `GET /config` answers in about 1 s; G's plugin and
the gate plugin, which import only `node:` modules, still load (OC8).
Options: block `chitragupta webapp` before it binds (a silent two
minutes in a terminal, paid even when the person never prompts); start
lazily on the first prompt (the prompt waits with no word); or start at
attach and say so. **Chosen: at attach, and say so.** The `session`
event's `state` gains `starting` (additive), sent while steps 1 to 6
run, with a new optional field `note`: "Starting OpenCode. The first
start in a project installs its plugin's dependencies, which can take a
few minutes." The prompt route answers `409` while `starting`, and the
page disables Send (S5). After 300 s the start fails with the remedy:
"Run `opencode` once in this project in a terminal, with network
access, then try again." OpenCode writes only its own `package.json`,
`.gitignore` and `node_modules/` into `.opencode/`, as it does in the
terminal.

**A prompt** (`send(text)`) is `POST /session/{id}/prompt_async
{parts: [{type: "text", text}]}`. No `system`, `tools` or `agent` key:
the person's words go to the model as typed.

**Interrupt** (`interrupt()`), as #1340 D:

1. every pending request is answered `reject`, with a `refusal` event
   (`by: "interrupt"`);
2. then `POST /session/{id}/abort`;
3. the session's next `session.idle` becomes `turn_end`
   (`interrupted`), whether or not a `session.error` came.

OC5 found why step 1 must come first: an abort leaves a pending request
listed in `GET /permission`, and a late `once` to it is accepted
(nothing runs). Mid-stream the session sends `MessageAbortedError` and
then two `session.idle`; the second, with no turn running, is dropped.
**With a child running**, the child is aborted, but the parent's `task`
call fails "Task cancelled" and the parent makes one more model call,
ending `stop` with no `session.error`. A `task` is denied (Q3), but a
turn can still make a call after the abort, so **from the abort to the
turn's `session.idle`** every new request is answered `reject`, with a
`refusal` event (`by: "interrupt"`), and no card is shown (Q4).

**Stop** (`stop()`): close the event stream, then terminate the
process, wait 3 s, kill. There is no stdin to close; a request pending
when the server dies is not run (HARNESS.md).

**Recovery** is #1335 F's: an unexpected exit, or the event stream
ending while the process lives, ends the turn with an `error` event and
denies what was pending. The next prompt starts a new `opencode serve`
on the same home and scope file, and resumes the saved session id by
D's step 5. Context survives `kill -9` (OC6): the killed turn's prompt
is kept, and its unfinished call reaches the model as "[Tool execution
was interrupted]" and never runs.

**New conversation** (#1335 G) stops the process and drops the session
id; the old session stays in the home's database for the terminal.

## E. The scope variable reaches the shell

**Options.** (a) The process environment only; the `bash` tool's shell
inherits it (seen above, through the shell route). (b) The plugin's
`shell.env` hook only. (c) Both.

**Chosen: (c),** as #1340 E. One process serves one tab, so its
environment names the right file. The plugin captures the variable's
value when it loads and sets it again in every `shell.env`, which holds
if a later OpenCode release narrows what a shell inherits. OC4 found
each alone enough, for the `bash` tool and (OC7) a child session's
`bash`; with both set and different, `shell.env`'s value wins.

**The XDG variables** would also reach the shell, and make `git`, `uv`
or any program the agent runs read the webapp's home instead of the
person's. `shell.env` restores each to the value the server had, or to
the empty string where it was unset, which the XDG specification reads
as unset. OC4 found `git config --global` reading the person's
`~/.config/git/config`, and `platformdirs` naming the person's
directories, once `shell.env` set them empty; without it both read the
webapp's home.

The guard's one-shot entry (#1335 D) matches `sys.orig_argv[1:]`.
OpenCode passes the `bash` tool's `command` to a shell, so a *once*
answer admits exactly the line the card showed; OC4 found
`sys.orig_argv[1:]` equal to the line's `shlex` words with \#1335's
stub `chitragupta`, and an `export` not reaching the next call.

## F. Approval requests

### From `permission.asked` to actions

Every `permission.asked` whose `sessionID` is the session or one of its
children (J) becomes one `ApprovalRequest` (#1340's `actions` tuple).
The request's `tool.callID` names the tool part that
`message.part.updated` already announced; the adapter keeps the latest
input per call id. **Fails closed:** a request with no `tool`, or for a
call id not seen, is answered `reject` with an `error` event, unless its
`permission` is in the "Not from a tool" table below.

**OC1 found the part first but not its input.** Every request names a
call id that a `pending` part, with an empty `input`, announced first;
the `running` part that carries the input came before the request in
32 of 63 recorded requests and after it in the rest. The request's own
`patterns` and `metadata` do not replace it: `bash`'s `metadata` holds
the line but not `workdir`, and `read`'s is empty (OC2). **So the
adapter holds the request** until the call's `running` part, with its
input, arrives, and then builds the actions (Q2). Past a fixed limit
(a constant S4 sets from OC1's recorded gaps) it answers `reject`,
with an `error` event: it fails closed. Actions are never built from a
`pending` part's empty input, nor from the request's `patterns` and
`metadata` alone.

`_opencode_actions.actions(tool, input, root)` builds the actions from
the tool's input; the plugin's hook (G) calls the same function, so the
server and the plugin decide on the same actions:

| Tool | Actions |
| --- | --- |
| `bash` | `Command(command)`; with `workdir` other than the root, `Command("cd <quoted workdir> && <command>")`, which asks, as #1340 F does |
| `read` | `ReadFile(filePath)` |
| `glob`, `grep` | `ReadFile(path)`, the root when `path` is absent |
| `write`, `edit` | `WriteFile(filePath)`; both ask as `permission: "edit"` (OC2) |
| `apply_patch` | one `WriteFile` per path in `patchText`'s headers: `Add File`, `Update File`, `Move to` and `Delete File`, relative to the root (HARNESS.md); no header: `UnreadablePatch`, answered `reject` |
| `skill`, `todowrite` | `Tool("Skill")`, `Tool("TodoWrite")`, the names `decide` allows (#1335 E, rule 4) |
| `task` | never reached: C's rule 4 denies it, which removes the tool, and G's plugin refuses it as unknown (Q3). A request that arrives anyway takes the last row, `Tool("task")`, which asks; `Tool("Agent")` is never built for OpenCode |
| `webfetch`, `websearch` | `Network(tool)`: *deny* |
| any other | `Tool(name)`: asks, though C and G mean none should reach here |

For `edit`, `write` and `apply_patch`, every path in the request's
`patterns` that the input did not name is added as a `WriteFile`: a
union can only refuse or ask more. The `patterns` are relative to the
root (`../..` for a path outside it), and an `apply_patch` request's
leave out a move's target, which the header reader and
`metadata.files[].movePath` both carry (OC2). One `apply_patch` call is
one request, whatever the number of files. The `apply_patch` header reader
includes deletes, unlike the gate's `.claude/hooks/patch_paths.py:39`,
which wants only written files; a test runs both on the same envelopes
and checks they agree on the written paths.

**Not from a tool:**

| `permission` | Answer |
| --- | --- |
| `external_directory` | `once`, with no event, since the tool's own request, which always followed with the same call id in OC2, is decided |
| `doom_loop` | `Tool("doom_loop")`: asks, and the card shows the repeated call from `metadata` (`tool`, `input`); it carries no `tool` field (OC2) |

### Answers

`decide_all` (#1340 F) gives the verdict; #1335 G's flow answers it.

| Verdict | Reply |
| --- | --- |
| *allow*, a held grant, *once*, *for this conversation*, *for this draft* | `{"reply": "once"}` |
| *deny*, *deny* answered, a closed tab, a crash, an interrupt | `{"reply": "reject", "message": <decide's message, or "Refused by the person">}` |

A `reject` with a message reaches the model (HARNESS.md), as Claude
Code's `deny` does, so the model learns why. *For this conversation*
stores the grant in the session (#1335 G) and answers `once` each time;
OpenCode itself is never asked to remember anything.

**Never `always`.** The reply is built from one function whose
argument is `Literal["once", "reject"]`. The `always` field of the
request is never read; the conversion names only the keys it uses.
\#1339's `test_no_always.py` already fails on the string `"always"` in
`chitragupta/webapp/agent/`'s Python; S3 extends it to
`opencode_plugin.js` (a text search for the quoted word). The fake
server (S4) records every reply body, and a test asserts each is `once`
or `reject`. The adapter uses `POST /permission/{id}/reply` only, never
the older `POST /session/{id}/permissions/{id}`.

### Other requests

| Event | Answer |
| --- | --- |
| `question.asked` | `POST /question/{id}/reject`, and a `refusal` event (`by: "policy"`): "The webapp cannot answer the agent's questions; reply in the conversation" |
| a `permission.asked` for another session | ignored: one process serves one tab, so OC7 should never see one |

**Never called:** `PATCH /config`, `PATCH /global/config`,
`POST /session/{id}/shell`, `POST /session/{id}/command`, the `revert`
routes, `share`, `/tui/*` and `/mcp`. A test lists the paths the
adapter's code names and compares them with the ones it uses.

## G. The webapp's plugin

**What it enforces.** "The always-denied list" is every verdict
`decide` answers *deny*: no grant and no answer turns it into *allow*
(APPROVAL-MODEL.md, "The always-denied list"; #1335 E's rules 1 to 4).
The plugin refuses those calls even when the channel is skipped: a
grant OpenCode saved, a configured `allow` that beat `"*": "ask"`, or
a tool that never asks.

**How it learns the list. Options:**

- (a) **A generated JSON file** of programs, verbs, shims and paths,
  matched in JavaScript. Two matchers would have to agree on `shlex`
  splitting, "any spelling", path resolution and the scope's paths,
  which is the per-harness parser 1269 turned down ("A per-harness hook
  that parses each command").
- (b) **A Python call** per tool call, running `decide_all` itself.
- (c) **Asking the webapp server over HTTP.** The plugin would need the
  bearer token, which then sits in the opencode process.

**Chosen: (b).** One policy, in `core/`, as the existing gate plugin
already does: its logic is the Python hooks', and the plugin only
spawns them (`.opencode/chitragupta/gate.js:1-7`, `:58`). The cost
is a Python start and `core/policy/` per call: about 18 ms for Python
with `import chitragupta` (HARNESS.md, "A hook's cost per call"), and
`core/policy/` imports no layer (#1335's lightness test). OC9 measured
a prototype hook importing `chitragupta` at 19 to 23 ms a call, and
twenty `bash` calls at 2.7 s with the plugin against 2.1 s without.

**The plugin** (`opencode_plugin.js`, standard Node modules only):

- **At load,** it reads `CHITRAGUPTA_WRITE_SCOPE_FILE` from its own
  process and `opencode-plugin.json` beside that file in #1335's scope
  directory: the Python path (`sys.executable`), the hook's path, the
  known tools, and the XDG values to restore. It then writes
  `opencode-plugin.ready` there. A missing variable or settings file
  makes every call throw, so the home's plugin blocks everything when
  some other OpenCode run loads it.
- **`tool.execute.before`:** a tool outside the known set (`bash`,
  `read`, `glob`, `grep`, `edit`, `write`, `apply_patch`, `skill`,
  `todowrite`, and `invalid`, OpenCode's reply to a malformed call)
  throws. `task` is not in it (Q3). Otherwise it runs `<python> -P
  <hook>` with `{tool, args}` on stdin, a 10 s timeout and an
  environment without the password; any spawn error, non-zero exit,
  timeout or unreadable answer throws (fail closed); `{"deny": true,
  "message"}` throws the message. Throwing blocks the call and the model
  receives the message (HARNESS.md; `gate.js:85-87`). The hook runs
  before OpenCode sends the request, so a call it refuses never reaches
  the channel (OC9).
- **`shell.env`:** sets `CHITRAGUPTA_WRITE_SCOPE_FILE` (E), empties
  `OPENCODE_SERVER_PASSWORD` (C), restores the XDG variables (E).

**The hook** (`_opencode_hook.py`) imports `json`, `sys`, `threading`,
`chitragupta.core.policy` and `_opencode_actions`, and nothing that
imports a layer, `core/config.py` or FastAPI; `webapp/agent/__init__.py`
imports nothing, as #1335 A has it, and a lightness test checks the
hook's `sys.modules`. It builds the actions, reads the scope with
`scope.load()`, reads the `Layout` from `layout.json` in the scope
directory (written by the server from `core/config.py`, since
`core/policy/` may not import it), and prints `{"deny": <verdict is
deny>, "message"}`. *Ask* and *allow* pass: the channel asks. Any
exception, and a 5 s internal deadline (a timer calling `os._exit(2)`,
as `_ask_hook.py`), exit 2. `-P` keeps the project directory off
`sys.path`, so a planted `chitragupta/` there is never imported.

Both settings files are `0600`, written at session start; they hold
paths, not secrets, and rule 1 denies any call naming their directory.

**Ruled out for the plugin:** asking the person (a plugin can hold a
call 200 s, HARNESS.md, but the card is the channel's job); the
`permission.ask` hook (it never fired, HARNESS.md); refusing sign-offs,
which is the terminal plugin's rule (APPROVAL-MODEL.md, "In the
terminal"), not the webapp's, where a sign-off asks with its card.

## H. Events

`_opencode_messages.py` turns the `GET /event` stream into #1335 H's
events. Every event's `agent` is `null` for the session the adapter
created, and the child session's id for a subagent's (J).

| OpenCode | Event |
| --- | --- |
| `POST /session` or the resume (D) | `session` (`session_id`, `harness: "opencode"`, `resumed`, `resume`) |
| `session.status` `busy` | `session` (`state: "running"`) |
| `message.part.delta`, `field: "text"`, on a `text` part of an assistant message | `text` (`delta`) |
| `message.part.updated`, a `text` part with `time.end`, no delta seen for its id | `text` with the whole `text` |
| `message.part.updated`, a `tool` part, first seen `running` | `command` (`call`: `callID`, `tool`, `subject`: the line, or the paths relative to the root) |
| the same part, `completed` | `result` (`ok: true`, `output`, at most 16 KiB) |
| the same part, `error`, not a request the server rejected | `result` (`ok: false`, `output`: the error, which carries the gate plugin's refusal) |
| the same part, `error`, after the server's `reject` | nothing: the server's `refusal` already says it |
| a request the server answered | `approval`, `answered` and `refusal` as #1335 G sends them |
| `session.error`, `MessageAbortedError` | nothing; the turn ends `interrupted` |
| `session.error`, any other | `error` (`message`, `fatal: false`); the turn ends `error` |
| `session.idle` for the adapter's session, while a turn runs | `turn_end` (`done`, or `interrupted` or `error` as above), then `session` (`state: "idle"`); one with no turn running, as after an abort (OC5), is dropped |
| process exit while running, or the stream ending | `error` (`fatal: true`), as #1335 F |

**Kept to track state, not sent:** `message.updated` (which messages
are the user's, so the prompt's own text is not echoed as a reply),
`session.created` (children, J), `permission.replied` (the adapter's
own answers).

**Dropped:** `reasoning` parts and their deltas, `synthetic` text
parts, `session.status` `retry`, `session.diff`, `file.edited`,
`todo.updated`, `lsp.*`, `installation.*`, `server.*`, `pty.*`,
`session.next.*` (the experimental event system), and any type not
named here. Reasoning is not shown for Claude Code or Codex either.

**A tripwire,** as #1340 G: a tool part whose `tool` is outside G's
known set, or a `running` part with no `permission.asked` before its
completion for a tool that should ask, makes the adapter abort the turn
with an `error` event: "A tool ran without asking: `<tool>`. The turn
was stopped." The plugin should have blocked it; this catches a plugin
that did not load.

## I. The gate after an edit

\#1339 F gates the bound draft at boundaries and on a 2-second poll,
whatever the harness; this adapter adds no rule:

- a `write`, `edit` or `apply_patch` `result` is the boundary that
  names the call;
- the hash is of the file on disk, never of the input's text;
- a rejected request writes nothing, so gives no gate;
- a write through a once-approved shell line is caught by the poll.

**The model's side** is the project's gate plugin, which runs on
`tool.execute.after` for `write`, `edit` and `apply_patch` (HARNESS.md,
"What each harness enforces"; `.opencode/plugins/chitragupta-gate.js`)
beside the webapp's, and turns a failing draft into the tool's error.
OC9 checks that both plugins load. Unlike Codex's hook, it needs no
trust step.

**Binding from an edit.** An edit's card under `read`, for one draft,
offers *for this draft* through `decide_all`'s `bind` (#1340 F); an
`apply_patch` over two drafts offers none.

## J. Subagents

OpenCode's `task` tool runs a child session; its requests arrive on the
same event stream with the child's session id (HARNESS.md). The adapter
learns children from `session.created` with a `parentID` in its tree
and from that id. A child's tool calls run in the same process, so its
shell gets the same variable and the same `shell.env`; the plugin sees
its calls. Its requests reach `decide_all` under the session's one
scope; no decision keys on the session id (#1339 H). `turn_end` follows
only the adapter's own session's `session.idle`.

**OC7 settles** that every child call asks under the config's
`"*": "ask"` and whatever ruleset OpenCode gives a child. **If one does
not,** the plugin still refuses its denied calls, the tripwire stops
the turn, and the session ruleset gains `{"permission": "task",
"pattern": "*", "action": "deny"}`, so no child is started; the skills
then run inline, as they must on a harness without subagents.

**OC7 found it holds only under the home's config.** A child's ruleset
is the parent's denies plus `task: deny`, without rule 1, so the
home's `"*": "ask"` decides: every child call asked. With the project's
`bash: allow`, the child's `bash` ran with no request; the plugin saw
it, and the tripwire would have stopped the turn. The fallback above is
therefore needed whenever the merged config holds an `allow`.
**Decided (owner, 2026-12-02, Q3):** it applies always. C's ruleset
denies `task`, so the webapp starts no OpenCode subagent and the
skills run inline; the child handling above stays only as a second
line, for a child that starts anyway. A child's `task` call is
synchronous: the parent's `task` part completes after the child's
`session.idle`.

## K. Choosing OpenCode, and the page

**Detection.** `launcher_configs.harnesses(root)` (#1335 I) lists
`opencode` when `.opencode/plugins/chitragupta-gate.js` exists, which
`chitragupta init --agent opencode` writes (`core/init.py:47`). Options:
not detecting (the issue's other branch; a project set up only for
OpenCode would then need `--agent` every time), detecting `.opencode/`
(a person's own OpenCode directory is not a chitragupta setup), or the
plugin file. **Chosen: the plugin file,** which is what the gate
already treats as OpenCode's launcher (`gate_liveness.py:25`, `:61`)
and what `doctor` asks for (`doctor.py:149`, `:158`). The constant
moves into `launcher_configs.py` as `OPENCODE_PLUGIN`, and both import
it. It does not join `CONFIGS` (`launcher_configs.py:14`), which lists
`{"hooks": ...}` documents that `hook_launchers.faults` reads.

**The harness choice.** `harness.py` stops refusing `opencode`. Before
the server binds:

- `shutil.which("opencode")` finds it, else exit 2 naming
  `npm install -g opencode-ai`;
- `opencode --version` reports 1.19.6 or later, else exit 2: "the
  webapp needs OpenCode 1.19.6 or later (found `<v>`)". Later releases
  run, and unknown events or requests meet F's and H's fallbacks;
- `shutil.which("rg")` finds ripgrep, else exit 2: "OpenCode needs
  ripgrep (`rg`) on PATH for its glob, grep and skill tools. Install
  it, or add its directory to PATH" (Q6). Without it OpenCode tries to
  download `rg` from the network and each such call fails.

**The resume command** (#1340 J's `resume`):
`XDG_DATA_HOME=<home>/data opencode --session <id>`, run in the project
root (`$env:XDG_DATA_HOME=...;` on Windows). It reads the session from
the webapp's database and uses the person's own config: the terminal's
policy is #1332's.

**The page.** `agent/AgentPane.vue`'s loading state (#1336 F) shows
the `session` event's `note` while `state` is `starting`, and
`agent/PromptBox.vue` disables Send then. Nothing else changes; the
page never reads `harness`, except in the header's tooltip.

## Harness facts to measure first

Already measured, and not repeated (HARNESS.md, "Approval channels and
per-call checks", OpenCode 1.19.6): `permission.asked` and its three
replies; `"*": "ask"` asking for every tool measured; waiting 200 s;
the server killed while a request is pending; two prompts sharing
context; a `reject`'s message reaching the model; "Allow always"
granting `chitragupta *` and overriding a deny; a per-session ruleset,
a deny removing the tool; a throwing `tool.execute.before` blocking,
and `permission.ask` never firing; a child session's requests carrying
its id; the first start's install, about 130 s.

Measured in S1 against OpenCode 1.19.6 with the scripted stand-in model
(an OpenAI-compatible local server named as a `provider` in the home's
config, streaming fixed replies and tool calls), driven over HTTP:

| # | Fact | How |
| --- | --- | --- |
| OC1 | text deltas precede the part's end; the prompt's own parts are a user message; `session.status` and `session.idle` bound a turn; a tool part is `running`, with its input, before its `permission.asked`, which carries `tool.callID` | a slow-streamed reply, then `bash`, `read`, `edit` |
| OC2 | each tool's `permission`, `patterns` and `metadata`, `apply_patch` over add, update, move and delete included; `external_directory` and whether the tool's own request follows; `doom_loop`; `bash` with `workdir` | one call of each |
| OC3 | a session rule placed last beats a config `allow` (the project's `bash: allow`), and a copied deny keeps a skill hidden; a deny hides a custom tool and an MCP tool | a project config with each, then the stand-in's tool list and a call |
| OC4 | the variable reaches the `bash` tool's child from the process environment and from `shell.env`, each alone; the password is empty there; the XDG values are the person's, for `git` and `platformdirs`; `sys.orig_argv[1:]` equals the line's words | #1335's stub `chitragupta`, logging `sys.orig_argv` and its environment |
| OC5 | `POST /session/{id}/abort` mid-stream, mid-approval and with a child running: the events, what a pending request gets, that the next prompt works | abort in each place |
| OC6 | `kill -9`, a new process on the same home, a prompt to the saved id: the earlier turn is in the model's input, the patched ruleset holds; whether `once` or the TUI's "Allow always" leaves a saved permission | the stand-in checks its request; `GET /api/permission/saved` |
| OC7 | a `task` child: `session.created` with `parentID`; each of its calls asks; its shell has the variable | the stand-in calls `task`, whose child runs `bash` |
| OC8 | the first start with a new home and a new project: when `/global/health` and `GET /config` answer; a second start; a first start offline | timed starts; network off |
| OC9 | both plugins load; the webapp plugin's throw reaches the model; the hook's cost per call; `auth.json` written through its link | twenty `bash` calls with and without the plugin; `opencode auth login` under the home |
| OC10 | `--port 0` while 4096 is taken; the stdout line's form | two servers |

Results go into HARNESS.md's section as a subsection, "OpenCode serve
session"; the raw event streams go into
`tests/fixtures/harness_payloads/opencode_serve/`, with the project
path replaced by `/project` and the home by `/home/user`, dated and
versioned in that directory's `README.md`. **If OC4 fails** for the
process environment, `shell.env` carries the variable alone, and the
reverse. **If it fails for both, or `shell.env` cannot empty the
password,** the work stops and the owner is told, since the guard
would not act or the agent could answer its own requests.

**Measured on 2026-12-02 (S1), OpenCode 1.19.6**, the release this
plan names (HARNESS.md, "The webapp session's OpenCode serve";
transcripts in `tests/fixtures/harness_payloads/opencode_serve/`).
OC3, OC4, OC6, OC9 and OC10 hold; OC4 holds for both forms, so E's (c)
stands and the work goes on. Applied to the sections above:

- **OC1, in part:** a request always follows its call's `pending`
  part, but the input often comes after it, so F does not build
  actions from an empty input; it holds the request for the input
  (Q2).
- **OC2:** `write` asks as `edit`; one `apply_patch` call is one
  request whose `patterns` leave out a move's target; `bash`'s request
  has no `workdir`; `external_directory` is always followed by the
  tool's own request, so F answers it `once`; `doom_loop` has no
  `tool` field.
- **OC3:** the session's rules win over the config's, so C's fallback
  is not built; an MCP tool is not among the tool ids, so C's rule 3
  denies each MCP server's `<server>_*`.
- **OC5:** an abort leaves a pending request listed and sends a second
  `session.idle`; during a child, the parent makes one more model call
  (Q4). D's order (reject, then abort) stands, and a request in that
  call is rejected.
- **OC6:** `PATCH /session/{id}` appends, so D's step 6 checks that the
  echo ends with the ruleset sent. Neither `once` nor `always` saves a
  permission; D's check of the saved list stays as a guard.
- **OC7, in part:** a child's ruleset lacks rule 1, so a configured
  `allow` reaches a child's call, so `task` is always denied (Q3).
- **OC8:** the first start took about 150 s online and about 1 s
  offline, where both plugins still load; D and the risks say so.
- **OC9, OC10:** G's plugin refuses before the request is sent and
  costs about 20 ms a call; the port line and a second port are as C
  reads them.

The questions S1 raised are Q2 to Q6 below, decided by the owner on
2026-12-02 and applied to C, D, F, G, J and K.

## Slices

One PR each, test-first per DEVELOPER-AGENTS.md, with every local check
run and the docs each touches swept.

### S1. Measure the OpenCode session

- **Scope and files:** OC1 to OC10 in `docs/HARNESS.md`; the
  transcripts and their README; this plan, corrected where a
  measurement disagrees.
- **Tests first:** `tests/test_harness_fixtures.py` (#1335 S1) gains
  the OpenCode streams: each is a list of events whose types and fields
  are the ones S4's tests rely on.
- **Done:** "A measured OpenCode session is recorded in
  `docs/HARNESS.md` before the adapter lands".
- **Status: done in substance (2026-12-02),** against OpenCode 1.19.6;
  the results are above, under "Harness facts to measure first".

### S2. The core: the home and the password in rule 1, detection, Q1

- **Scope and files:** `core/policy/decide.py` (`Layout.opencode_home`,
  the password's name in rule 1, the root's `opencode.json` and
  `opencode.jsonc` among rule 4's denied writes, Q1);
  `core/launcher_configs.py` (`OPENCODE_PLUGIN`, `harnesses()`),
  `core/draft/gate_liveness.py` and `core/doctor.py` importing it;
  APPROVAL-MODEL.md, "The always-denied list" (Q1) and the OpenCode row
  of "In the webapp" (the plugin, the password).
- **Tests first** (`tests/core/policy/test_decide.py`, the
  `launcher_configs` tests): a read, write or line naming the home
  denies; `echo $OPENCODE_SERVER_PASSWORD` and `env -u
  OPENCODE_SERVER_PASSWORD ...` deny; a read under `.opencode/skills/`
  allows; a write to the root's `opencode.json` or `opencode.jsonc`
  denies under every scope and grant; `harnesses()` lists `opencode`
  with the plugin and not with a bare `.opencode/`; `doctor` and the
  liveness check behave as before.
- **Done:** the `decide` half of "A request `decide` denies is
  rejected".
- **Built on 2026-12-02 (no version bump; the issue's PR bumps it),**
  on #1340 S2 (`4ba0e49b0`). Where it differs from B, C and Q1, and
  what S3 to S5 rely on:
  - **The OpenCode rules are in `core/policy/opencode.py`,** not
    `decide.py`, which is at 249 of C2's 250 lines; the next rule there
    must move code out first. It holds `PASSWORD`
    (`OPENCODE_SERVER_PASSWORD`, which S3's plugin settings and S4's
    process environment import rather than spell), `ROOT_CONFIGS`,
    `names_password(line)` and `root_config(path, root)`. `decide.py`
    gains `Layout.opencode_home` and one call to each.
  - **`Layout.opencode_home`** is optional, as `codex_home` is; S4 sets
    it in `sessions.py`, and S3's hook reads it from `layout.json`. A
    file in it by any route (`..`, a link, another case) and a line
    naming its path in any form deny as `scope_file`. Its last part,
    `chitragupta-webapp`, is not unique like the Codex home's, but a
    line naming it denies too, so `cd <data>/opencode && cat
    chitragupta-webapp/...` is caught; no allowed line holds it. A glob
    that could match it (`chitragupta-web*`) asks once as `not_plain`,
    and a recursive search that could reach it asks once as
    `read_outside`, as #1340 S2 decided for every search.
  - **The password** denies as `scope_file` in any spelling the shell
    or `shlex` reads (`$X`, `${X}`, quoted, `\$X`, split by quotes or
    a backslash), in any case (`printenv x`, PowerShell's `$env:X`,
    cmd's `%X%`), as an assignment, under `env -u`, `unset`, `sh -c`
    and inside `python -c`, whether or not the layout has an OpenCode
    home. Unlike the scope variable, a leading assignment denies too.
    A line that prints the environment without naming it (`env`,
    `printenv`, `set`, `export -p`, `cat /proc/self/environ`) asks:
    plain ones as `other_program`, whose grant is the exact line.
  - **Q1:** `root_config` compares the resolved path, case-folded, with
    the resolved `<root>/opencode.json` and `<root>/opencode.jsonc`, so
    a write through a link to either, and a write to the file either
    links to, deny as `protected` too. A file of that name anywhere
    else asks as before. The `protected` and `scope_file` messages now
    name the config files and the password.
  - **Detection:** `launcher_configs.OPENCODE_PLUGIN` is a POSIX string,
    like `CONFIGS`; `harnesses()` appends `opencode` after the hook
    harnesses when the plugin is a file. An OpenCode-only project now
    resolves to OpenCode and is refused as "not available in the
    webapp yet" (S4 makes it available), and one with Claude Code too
    asks or refuses as several do.

### S3. The second line: actions, the hook and the plugin

- **Scope and files:** G: `_opencode_actions.py`, `_opencode_hook.py`,
  `opencode_plugin.js`; `tests/webapp/agent/test_no_always.py` extended
  to the plugin; CI's `node --test` step gains the plugin's test, with
  `--test-coverage-include` for it at 100% lines, as
  `assets/webapp/*.js` has (`.github/workflows/ci.yml:211-220`).
- **Tests first:**
  - `_opencode_actions`: F's table, row by row, `task` giving
    `Tool("task")`; `workdir`; every
    `apply_patch` header kind, an unreadable envelope, and agreement
    with `patch_paths.written_paths` on the written paths;
  - the hook, run in a subprocess on a copy of the sample project:
    every always-denied spelling denies under `read` and
    `draft:<path>`; a sign-off and an out-of-scope write pass (they
    ask); a write under `papers/` and to the home deny; a forced
    exception and the deadline exit 2; the lightness check;
  - `tests/opencode/webapp_plugin.test.mjs` with an injected spawn, as
    `gate.test.mjs` does: unknown tool, deny, pass, spawn error,
    non-zero exit, timeout, bad JSON, missing variable, missing
    settings; `shell.env`'s three changes;
  - `tests/test_opencode_webapp_plugin.py` (skipped without `node`, as
    `tests/test_opencode_plugin.py:12-13`): the real plugin and the
    real hook together refuse `chitragupta corpus sync` and pass
    `python -m chitragupta.draft gate <draft>`.
- **Done:** the plugin half of "A request `decide` denies is rejected";
  "the server never replies `always`" for the plugin's file.
- **Decided (owner, 2026-12-02), built in S3 in `core/policy/opencode.py`:**
  - **A line that could print the environment asks once only:** reason
    `environment`, no grant, so the card offers *once* and *deny*.
    `env` alone (or behind `sudo`, `nohup`), `printenv`, `set`,
    `export`, `declare`, `typeset`, `readonly`, `compgen`, `ps` with
    BSD's `e` or `-E`, and any line naming `/proc/`, `environ`,
    `process.env`, `%ENV`, `getenv` or PowerShell's `env:`. `env` before
    a command keeps its rule. The ask replaces only a verdict that is
    not *deny*, after every other rule (security review, below).
  - **A glob that could match the OpenCode home denies** (below for
    the rule as built).
- **Built on 2026-12-02 (no version bump; the issue's PR bumps it),**
  rebased onto #1340 S3 (`homes.py`; both sides' rules kept in
  `decide`, `cards.MESSAGES` and the docs). Where it differs from F and
  G, and what S4 and S5 rely on:
  - **`_opencode_actions.actions(tool, args, root, patterns=())`**
    returns the actions or a `Refused(message)`, which the hook denies
    and S4 must answer `reject` with that message, without `decide`:
    `task` (Q3; F's `Tool("task")` row is gone), the skill
    `customize-opencode` in any case (Q5), and a patch with no readable
    header (`UnreadablePatch`). A `glob` pattern that leaves its
    directory (`..`, an absolute path) adds a `ReadFile` of where it
    goes. `patterns` (S4 passes the request's) add a `WriteFile` to a
    write only. A field that is not text reads as empty.
  - **The settings files are per session**, not per scope directory,
    since two tabs share it: `<scope file>.opencode-plugin.json`,
    `<scope file>.layout.json` and the plugin's
    `<scope file>.opencode-plugin.ready`, all in
    `_opencode_plugin_files.py` (`write`, `ready`, `remove`). S4 calls
    `write` at each process start, checks `ready` (D's step 4) and
    `remove` when the session ends. The settings carry `python`,
    `hook`, `pythonpath` (the directory holding the `chitragupta`
    package) and `xdg`.
  - **The hook runs under `python -I`, not `-P`** (OCR review, below):
    the plugin runs `python -I -c <boot> <pythonpath> <hook>`, whose
    boot appends the package's directory to `sys.path` and runs the
    hook. `-I` ignores `PYTHONPATH` and every `PYTHON*` variable and
    keeps the hook's and the working directories off `sys.path`; the
    appended directory comes after the standard library, so a file
    there (the project root, in a development checkout) cannot shadow
    it. A test plants `json.py` on `PYTHONPATH` and in the project.
  - **The known tools are fixed in the plugin**, not read from the
    settings: no file can widen them.
  - **The plugin exports one function**, `ChitraguptaWebapp(context,
    deps)`; OpenCode loads every export of a plugin file as a plugin.
    Tests inject `deps` (`env`, `read`, `write`, `spawn`).
  - **Mirrored from #1340 S3's tripwire:** the plugin refuses a call
    whose `sessionID` or `callID` is missing or empty. The per-call
    verdict (keyed by session and call id, set only by a real request
    with a non-empty id and by the answer sent, forgotten at process
    and turn end, an empty id always tripping) is S4's, in the adapter;
    the plugin is stateless.
  - **`tests/conftest.py`** points `XDG_CONFIG_HOME`, `XDG_DATA_HOME`
    and `XDG_STATE_HOME` at a fresh temporary directory in every test
    and unsets `OPENCODE_CONFIG`, `OPENCODE_CONFIG_DIR` and
    `OPENCODE_CONFIG_CONTENT`, so no test reaches the person's
    `~/.config/opencode` or `~/.local/share/opencode`. The cache stays
    the person's; no test runs the real `opencode`.
  - **`decide.py` is at C2's 250 lines.** The next rule there must move
    code out first.
- **Security review findings, fixed in S3** (each test-first):
  - **An environment dump turned a deny into an ask:** the check ran
    before the shell-read rule, so `cat /proc/self/environ <a link into
    a home>` asked. It now runs last and never replaces a *deny*; a
    test prepends and appends `env`, `printenv` and `set` to every kind
    of denied line.
  - **The glob rule was lexical, and three routes got past it:** a
    variable in the middle of a word standing for any number of
    segments; a glob used as the working directory (`cd chitra*; cat
    */x`); a link or `..` inside what the glob expands to. It now fails
    closed while the layout has an OpenCode home: a line with a glob
    (`*`, `?`, `[`, `{`) denies as `scope_file` unless every glob word
    is relative with no `..`, `$`, `~`, backslash, brace or drive
    letter, and the line changes no directory (`cd`, `pushd`, `popd`,
    `-C`, `--directory`, a subshell, `exec`) and names no variable;
    then each glob is expanded from the root when the call is decided,
    hidden names included and each match resolved, and one reaching a
    webapp home, the scope directory, `content/.webapp/` or any `.codex`
    directory, or more than 10,000 matches, denies. A glob that passes
    keeps its usual rule (`ls content/*.md` still asks once).
- **OCR delegate review, fixed in S3:** with `-P` and the package's
  directory on `PYTHONPATH`, a module the agent was allowed to write
  into a development checkout's root (`json.py`) would have shadowed
  the standard library inside the hook, and the person's `PYTHONPATH`
  reached it too. The hook now runs under `-I` as above.

### S4. The adapter, its home, and the harness choice

- **Scope and files:** A to F, H, J and K's choice: `opencode.py`,
  `_opencode_messages.py`, `opencode_home.py`, `_auth_link.py` (moved
  from `codex_home.py`), `_local_http.py`, `harness.py`, `session.py`
  (the `starting` state and the prompt route's `409`), `events.py`
  (`state: "starting"`, `note`).
- **Tests first:**
  - every recorded stream converts to the expected events and requests
    (`test_opencode_messages.py`): user parts skipped, deltas and their
    absence, each tool state, a rejected call's error, each
    `session.error`, a child's events, unknown types;
  - `fake_opencode.py` speaks the recorded protocol with basic auth,
    its scenario chosen by the prompt's text: two prompts sharing a
    session, deltas in order, interrupt with a pending request, resume
    after the fake exits, an `apply_patch` over two files, a request
    with no `tool`, `question.asked`, an unknown tool part (the
    tripwire), a config with `share: "auto"` (refused), a saved
    permission (deleted), a slow readiness (`starting`, then idle), a
    wrong password (`401`), a request sent before its tool's `running`
    part (held, then decided) and one whose part never comes (rejected
    at the limit), a request between an abort and `session.idle`
    (rejected, no card), a second `session.idle` after an abort, and a
    `PATCH` that echoes the earlier rules first (OC1, OC5, OC6);
  - the ruleset sent ends with `task` and `customize-opencode` denied;
  - every reply the fake records is `once` or `reject`;
  - `opencode_home.py`: the allowlist keeps the model keys and drops
    `permission`, `mcp`, `plugin`, `share` and `instructions`; JSONC
    with comments and trailing commas; an unreadable file; the fixed
    keys; the home is `0700`; the bytes are rewritten only when they
    differ; `_auth_link.py`'s cases, moved with their tests;
  - `_local_http.py` against a local `ThreadingHTTPServer`: JSON,
    chunked SSE, basic auth, the thread ending on close;
  - the harness choice: `opencode` missing, too old, and current; `rg`
    missing; detection with and without the plugin.
- **Done:** "Two prompts in one tab share context through one
  long-running OpenCode server; replies stream; interrupt works; a
  crashed session resumes", against the fake.
- **Decided (owner, 2026-12-02), built in S4:** OpenCode's `glob` and
  `grep` map to a directory read, and a search rooted at, above or
  inside a private location is refused, the same as the shell glob
  rule; the glob rule's over-denial and the hook importing an installed
  chitragupta first are accepted as built.
- **Built on 2026-12-02 (no version bump; the issue's PR bumps it).**
  Where it differs from A to K, and what S5 relies on:
  - **Modules.** Beside A's: `_opencode_items.py` (the reader's
    directives `Reply`, `Held`, `RejectQuestion`, `Tripped`, and the
    event builders), `_opencode_checks.py` (C's ruleset, D's config
    check, the echo check), `_opencode_server.py` (the process, its
    password and port, D's start-up checks) and `_refused.py` (the
    session's refusals, re-exported by `session.py`, which the
    `starting` state pushed past 250 lines). The per-call verdicts reuse
    `_codex_calls.Calls`. `_auth_link.py` is moved out of
    `codex_home.py`; its tests stayed in `test_codex_home.py`, which
    still reaches it, and `test_opencode_home.py` covers the OpenCode
    use.
  - **`GET /event` waits for the project too.** A smoke run of the
    real 1.19.6 binary (throwaway `HOME` and XDG directories, a stand-in
    model, a dummy key) found it answers only once the project has
    loaded, so it opens with the 300 s readiness limit and fails with
    the same remedy. The run then streamed a reply and asked, ran and
    returned a `bash` call; the real plugin wrote its ready file.
  - **The start is in the background.** `start()` returns at once with
    the adapter's `note` set; the session reports `starting` with it
    and the prompt route answers `409` (`Starting`, a kind of `Busy`).
    When ready, or failed, the adapter yields a `{"kind": "session"}`
    item and the session sends a fresh, whole `session` event. A
    failed start is a fatal `error`, repeated by every later prompt,
    until New conversation (as Codex). The `note` field and the
    `starting` state are in the regenerated agent-event schema already;
    the page (S5) has to show them.
  - **H's shape follows Codex, not the table, for parity.** No
    `session` event on `session.status busy` or after `turn_end`; an
    unexpected exit or the stream ending is a non-fatal `error` ("The
    next prompt resumes the conversation"), after the `Withdrawn`
    items and before `turn_end` (`error`), not `fatal: true`. A refusal
    the adapter makes itself (`Refused`, Q4, a held request, a question)
    is a `refusal` event with reason `refused`, `interrupted` or
    `unsupported`; an `invalid` tool call is a failed `result`.
  - **Held requests:** 5 s (OC1's largest gap was 1 ms). An interrupt
    sends its `Withdrawn` items before its `reject` replies, since a
    reply can end the turn before it returns, and aborts when a turn was
    running at the interrupt.
  - **The tripwire** is #1340's per-(session, call id) verdict: a call
    that completes without the webapp's `once`, a tool outside the
    known set past `pending` (a pending part can still turn
    `invalid`), and any part with an empty call id trip, with an
    `error` and an interrupt. A call the webapp rejected says nothing
    more when it fails, even after the idle.
  - **The server's environment** drops every inherited `OPENCODE_*`
    variable, so the person's `OPENCODE_CONFIG` or inline config cannot
    reach it. The home is prepared once by `serve` and again at each
    process start.
  - **The searches (owner's decision above)** are refused before
    `decide`, in `_opencode_actions.actions(..., layout=)`, which the
    hook passes too: `opencode.search_reaches` refuses a root at,
    above or inside a private location, one inside a `.codex`
    directory, or one whose tree, walked with hidden names and links,
    reaches one or holds over 10,000 entries. Since `content/.webapp/`
    is private, a search of the project root or of `content/` is
    refused; `content/drafts` passes.
  - **S5:** the fake (`tests/webapp/agent/fake_opencode.py`) takes JSON
    steps as the prompt (`text`, `whole`, `recall`, `tool` with
    `order`, `external`, `as`, `patterns`, `no_tool` and
    `exit_while_asking`, `unasked`, `unknown`, `question`, `error`,
    `raw`, `end_stream`, `exit`, `wait`), `FAKE_OPENCODE_SETUP` for the
    server's (`config`, `saved`, `slow`, `slow_events`, `no_ready`,
    `silent`, `exit_at_start`, `tool_ids`, `mcp`, `patch_wrong`,
    `post_echo_extra`), records to `FAKE_OPENCODE_STATE`, and answers
    `--version` with 1.19.6 for the smoke test. `harness.resolve` also
    needs `rg` on `PATH`. The help text still names no `opencode`.
- **Security review findings, fixed in S4** (each test-first):
  - **The search gate read only a glob's literal prefix,** so `..`, an
    absolute path, `~` or `$` after a wildcard or inside braces passed
    (`*/../../.codex/**`). `opencode.pattern_reaches` applies the shell
    glob rule in every position to `glob`'s `pattern` and `grep`'s
    `include` (not `grep`'s `pattern`, a regular expression over
    contents), then expands what passes under the resolved root.
  - **The person's own OpenCode directories were reachable with a
    card.** `Layout.opencode_dirs` (`$XDG_DATA_HOME/opencode` and
    `$XDG_CONFIG_HOME/opencode`) is set for every harness and denied
    whole, as `codex_dirs` is, and `opencode.names_person_dirs` fails
    closed on any `opencode` path segment or glob of one, any spelling
    of the two XDG variables, and a line that changes directory or
    globs while naming a directory above them.
  - **A line that moved where the rule could not follow** (a bare `cd`,
    `cd -`, `cd $X`, `pushd ~`, `popd`, `exec`, a subshell, `-C`, any
    `..`) could then name the person's directories in parts. It now
    denies when such a line names any relative path with a separator,
    or the last part of a private or person directory; a recursive
    search from at or above the person's directories goes through
    `search_reaches` and denies.
  - **The glob expansion check ran only under OpenCode,** so under
    Claude Code or Codex a glob reaching the scope directory,
    `content/.webapp/`, `~/.codex` or the person's OpenCode directories
    only asked. `decide` now runs it under every harness; the owner's
    accepted over-denial of the glob rule widens with it (a quoted
    `grep` pattern holding `*` and a `$` or a parenthesis, `ls ~/*.txt`
    and `ls /*` now deny), recorded in APPROVAL-MODEL.md.
  - **A recursive search with no path after a move, and the search
    rule's private set.** A recursive search on a line that moved where
    the rule cannot follow now denies; one with no path starts at the
    project root. The search rule checked only the person's
    directories: every path rule now reads `core/policy/private.py`'s
    `owned` (the webapp's homes and scope directory, `content/.webapp/`,
    the person's Codex and OpenCode directories), and a test adds a
    directory to it and checks every rule refuses it. A consequence,
    applied as the safest reading of the owner's rules and open for the
    owner: `grep -r x content`, `rg x content`, `rg x` at the root and
    `find content` now deny under every harness, as `content/.webapp/`
    is beneath them; `content/drafts` and narrower still ask once.
  - **The search rule dropped an operand and followed the root, not
    the working directory.** It took the first operand as the pattern
    unless it saw `-e` or `-f` alone, so `grep -re secret ~` and
    `rg -esecret ~` dropped the real root; and it resolved starts from
    the root after a `cd`. Every word that is not an option is now a
    start (with the root added when a pattern-first search names one
    word or none, or `find` names none), and a recursive search on a
    line that changes directory in any way denies; the cwd is not
    tracked.
  - **A patterned search could still search the cwd unchecked.** The
    root was added only when a pattern-first search named one word or
    none, but `grep -r -e x -e y` and `rg -e x -- foo` search `.` with
    two words, and which word is the pattern depends on options the
    rule does not parse. Every patterned search and walker (and `git
    grep`, or `git` naming any search program, for an alias) now
    counts the cwd among its starts, so each one is refused, as
    `content/.webapp/` is beneath the root; `ls -R` naming a path is
    the one recursive search that can still ask. A consequence for the
    owner: `rg x content/drafts` and `grep -r x content/drafts`, which
    asked, now deny under every harness. The unreachable
    `lines.searches` ask in `decide` and the `rg` branch of
    `lines.searches` went with it.
  - **A fail-closed branch was dropped.** S4's last fix replaced "a
    recursive search on a line that `_moves` and `_moved_away`" with
    `_changes_directory`, which does not read a `..`; both apply again.
    A start that still holds a `$`, backtick, brace or `~` once a
    leading home is replaced (`homes.unexpanded`: `~nobody`, `{~,/}`,
    `content/$X`) now reaches everything; a `~` inside the resolved
    home (`RUNNER~1`) does not count.
  - **Directory changes the move test missed:** `--chdir`, sudo's
    `-D`, a clustered `env -iC`, `-C<dir>` and `--directory=` attached,
    `--chd` abbreviated, and a wrapper before `env -C`. On a line with
    a recursive search, any `-C`, `-D`, `--chdir` or `--directory`
    (attached or separate, any case, abbreviated) and any option to
    `env`, `sudo`, `doas`, `nice`, `timeout`, `nohup`, `stdbuf`,
    `xargs`, `busybox`, `command` or `builtin` is a move. This
    over-denies, by design: `ls -R -c content/drafts` and `sh -c '...'`
    with a search read as moves. `lines` now skips `busybox` as a
    prefix and reads `-D` and `--chdir` as valued, so `busybox grep -r
    x ~` and `sudo -D ~ grep -r x` show their program. A property test
    prefixes every denied search in the tables with each wrapper and
    move form and checks it still denies.
  - **A search behind a runner `lines._head` does not know asked.**
    `_head` stops at the first word it cannot read, so `xargs -P 4
    grep -r x ~`, `sudo -p p grep -r x ~`, `env -S 'grep -r x ~'`,
    `ionice`, `setsid`, `chroot /`, `watch`, `strace -f`, `flock`,
    `parallel`, `su -c`, `script -c` and `git -c alias.x='!rg ...'`
    were never seen as searches and asked with a card. **Decided
    (owner, 2026-12-03): fail closed.** `opencode.unplaced_search`
    reads every word of every spelling of the line, any case, its path
    and extension and a leading `!`, quote or backslash dropped
    (`/usr/bin/RG.exe` is `rg`); a word naming a search program (`rg`,
    `find`, `fd`, `ag`, `ack`, `tree`, `du`, `rgrep`, `git` before one,
    and `grep`, `egrep`, `fgrep` or `ls` with a recursive option after
    it) is a recursive search over the words after it and the cwd, and
    the search rule's private-reach checks run on it. `decide` refuses
    it with its own reason, `unplaced_search`, whose message says the
    line names a search program the policy cannot place and how to
    rephrase. The owner accepted the over-denial: `which rg`, `echo
    find` and a draft named `tree.md` are refused too. `grep` without a
    recursive option on named files is still a read, and `ls -R
    content/drafts` still asks. A property test wraps every
    always-recursive program in each of twelve unknown runners, bare
    and quoted, and checks it denies.

### S5. One event shape, the page, and the docs (closes #1341)

- **Scope and files:** #1340's parity test gains the fake OpenCode;
  \#1276's schema (`starting`, `note`);
  `frontend/src/panes/AgentPane.vue` and `agent/PromptBox.vue`; the
  smoke test's OpenCode scenario; `docs/SECURITY.md`, "Local webapp"
  (the home, the password, the plugin); HARNESS.md's status line;
  `cli/webapp.py` and `cli/command_help.py` help text naming
  `opencode`.
- **Tests first:**
  - **the parity test** (`tests/webapp/agent/test_one_shape.py`): the
    same five scenarios through the routes with `fake_claude.py`,
    `fake_codex.py` and `fake_opencode.py`; the three streams are equal
    once ids, `harness` and `resume` are masked, and the `starting`
    event the OpenCode stream opens with is dropped;
  - through `httpx.AsyncClient` with the fake OpenCode on a copy of the
    sample project: a rejected request writes nothing under `content/`
    or `papers/` (the tree compared byte for byte); an asking request
    waits with the clock run ahead and shows its card; both reach the
    stream as `approval` and `refusal`; a bound draft's edit gives one
    `gate` event; a closed tab rejects what is pending;
  - vitest: the loading state shows `note`; Send is disabled while
    `starting`;
  - the smoke test runs one scenario with `--agent opencode` and a
    `PATH` whose `opencode` runs the fake: a card answered *once*, then
    a result.
- **Done:** "A request `decide` denies is rejected, one it asks about
  shows the card and waits, the server never replies `always`, and both
  appear in the conversation; nothing under `content/` or `papers/` is
  written without an allow"; "The page behaves the same as with Claude
  Code and Codex (one event shape), shown by a test"; the rest of
  \#1341's checklist, item by item in the PR body.
- **Decided (owner, 2026-12-03), applied in S5:** "a bound draft's edit
  gives one `gate` event" needs #1339's draft scope, which is not on
  `main`; it moves to #1339's S3 beside #1340's two bind and gate
  scenarios ([plans/1339-draft-scope.md](1339-draft-scope.md)). The
  over-denials (every recursive search, `unplaced_search`, a draft
  named like a search program) are accepted and said plainly in
  SECURITY.md and APPROVAL-MODEL.md, with the return of recursive
  `content/` searches to the once-only card when #1339 moves the
  webapp's runtime files to `~/.local/state`.
- **Built on 2026-12-03 (no version bump; the issue's PR bumps it).**
  Where it differs from the scope above:
  - **The parity test found one real difference, fixed.** A call the
    webapp rejected (by policy, by the person, at the hold limit or at
    an interrupt) gave no `result`, so the page showed it "Running…"
    for good, the gap #1340 S4 closed for Codex. The reader now answers
    a rejected call's `error` part with a failed `result` carrying what
    the webapp told it (the refusal's message, "Refused by the person."
    or the interrupt's), as Claude Code's `tool_result` and Codex's
    declined completion do; a call never announced (held, then
    refused) still says nothing. On an interrupt the result goes out
    with the `Withdrawn` items, since OpenCode sends the aborted part
    only after `session.idle` (recorded in HARNESS.md's driver notes);
    that later part says nothing more.
  - **What the parity test masks for OpenCode:** the same as for
    Codex (ids, `harness`, `resume`, `tool`, the prompt's text, a
    successful call's output), plus the opening `starting` event,
    dropped, and `seq`, renumbered from the first `idle` session event.
    All five scenarios are equal across the three fakes.
  - **`agent_app.make_agent(..., harness="opencode")`** builds the
    adapter on the fake with the layout's `opencode_home` and
    `opencode_dirs`, as `serve` does; each harness is now one spawn
    helper.
  - **Through the routes** (`test_opencode_routes.py`), on a copy of
    the sample project: a write under `content/.webapp/`, a `cat
    ~/.codex/auth.json` and a write to the root's `opencode.json`
    (policy), and a write and a `touch` the person denies leave
    `content/` and `papers/` byte for byte; each is a `refusal` and a
    failed `result` with the same message, and every reply the fake
    records is `reject`. An ask waits with the clock run ahead and,
    answered *once*, gives a `result` and a `once` reply; a closed tab
    rejects its pending request and stops the server.
  - **The page.** The store's `view` is `loading` while the session
    event's `state` is `starting`, so Send is disabled through
    `canSend`; the pane's status line shows the event's `note`, else
    "Starting the agent…".
  - **The smoke test** is `frontend/e2e/opencode.test.ts` (Chrome and
    Firefox): `launch({agent: "opencode"})` puts an `opencode` running
    `fake_opencode.py` on `PATH`, and every server the harness starts
    gets the four XDG directories and `FAKE_OPENCODE_STATE` in its
    scratch directory. `harness.resolve` requires `rg`, which the fake
    never runs: the run needs the real one (owner, 2026-12-03, below).
  - **The help text** names OpenCode (`--agent opencode`, 1.19.6 or
    later, with ripgrep); `chitragupta webapp` stays hidden from
    `--help`.
  - **No real-binary run in S5**: the fakes cover every scenario, and
    S4's smoke run of 1.19.6 stands.
- **OCR delegate review after the rebase onto #1340's merge
  (2026-12-03), fixed test-first:**
  - **The move test missed `-D` and `--chdir`.** The glob rule and the
    person's directories rule share a move test that read `-C` and
    `--directory` but not sudo's `-D` or `--chdir`, which S4 added for
    searches only; so `sudo -D content cat *.md` and `env --chdir
    ~/.local/share tar czf x .` asked with a card. It now reads both,
    attached or abbreviated, and they deny.
  - **A stop during the start left the server running.** The process
    was not yet the adapter's while it launched, so a stop then ended
    nothing and the start went on to open a session. The start now
    checks for a stop after each stage and ends the server.
  - **An answer of an unexpected shape failed the start uncleanly.** A
    `GET /config`, saved-permissions or session answer that was not an
    object raised outside the caught failures: the process was left
    running and every later prompt was busy. Any failure in the start
    now ends the process and refuses; each answer is read as a mapping
    first, and a saved-permissions answer that is not one refuses,
    since a grant left in place would let a call run unasked.
  - **Two helpers were duplicated:** `mapping` and `event` are now one
    each, in `adapter.py`.
- **Decided (owner, 2026-12-03): install the real ripgrep.** The e2e
  harness's stand-in `rg` is gone. The install script installs ripgrep
  in `os-deps` and in a `ripgrep` stage of its own, which CI's e2e job
  runs; `chitragupta doctor` lists `rg` as optional, for `--agent
  opencode` only, and the harness's refusal names how to install it.
  The failed `result` a rejected call gets at an interrupt stays.
- **Security review after S5 (2026-12-03), fixed test-first:**
  - **"At or above a private directory" applied only to lines that
    moved or globbed.** A line that did neither but named a directory
    above one (`tar czf x ~/.local/share`, `cp -r ~/.config x`, `zip -r
    x ~`, `du -a ~`) asked with a card. `core/policy/reach.py`'s
    `names_above` now reads every word of every spelling of every line,
    under every harness and after `unplaced_search`: a word that
    resolves to a directory at or above any of `private.owned`, that
    cannot resolve, or that names another user's home (`~name`) denies
    as `scope_file`, unless it is the project root or one of its read
    roots, which keep their rules (`ls content` is still a read). Glob
    words stay the glob rule's. `names_person_dirs` lost its narrower
    move-or-glob check. A consequence, recorded in APPROVAL-MODEL.md:
    `echo $HOME`, `ls ~`, `ls /` and a listing of the directory holding
    the scope directory deny. The agent's file tools also deny a path
    with an `opencode` segment and an `auth.json` after it, wherever it
    is (`reach.private_path`, which `decide` reads for every
    `ReadFile` and `WriteFile`). A property test puts every wrapper and
    move prefix before each such line.
  - **A held request hung the turn when its call's `running` part
    had no input.** `_release` built the request from an input that was
    never recorded and raised `KeyError`, so the request was never
    answered until an interrupt. A `running` part with an empty or
    non-object input now refuses each request held for it as the hold
    limit does (`NO_INPUT`, a `reject` and a non-fatal `error`), and
    the call's later failure carries that message.
  - **`kill()` missed a server still launching.** The adapter took the
    process only once `launch` returned, so `sessions.kill_all` at
    server stop could leave a spawned `opencode serve` running.
    `_opencode_server.launch` now hands the `Server` to a callback as
    soon as the process exists, and the adapter tracks it there; a
    test kills during a slowed launch and sees the process end.
- **Security review findings on `reach.py` (2026-12-03), fixed
  test-first:**
  - **`names_above` failed open on unexpanded words.** A word still
    holding a `$`, backtick, `$(`, brace or inner `~` once a leading
    home is replaced (`$XDG_DATA_HOME`, `${HOME:-x}`, `$(echo ~)/.local`)
    resolved as a literal relative path and reached nothing. It now
    reaches, as a search start does (`homes.unexpanded`). The check runs
    after the network and always-denied rules, so those lines keep
    their own reasons. Over-denial, recorded in APPROVAL-MODEL.md: `echo
    $PATH`, `python -m chitragupta.draft gate $(ls)`, `cat
    $'content/a.md'` and `cat 'content/~/a.md'` deny, and the two
    expansion lines that asked once in the glob table now deny.
  - **A path attached to an option was skipped.** `tar -C~`, `zip -b~`
    and the like resolved as a literal word under the root. Every
    option word now also contributes its value with one and with two
    characters after the dash dropped (`--name=value` was already split
    at the `=`), and `_DIRECTORY_FLAG` reads `-C` with a value attached
    as a move. A property test puts every wrapper and move prefix
    before each new line; `cp` inside `content/drafts`, `grep -n x
    content/a.md` and `tar -czf` inside `content/drafts` keep their
    answers.
  - **A value or move later in a short-option cluster was missed.**
    Only the first two suffixes of an option word were read, so `tar
    -xzvC/abs/dir` passed. Every suffix from the second character on is
    now read. The move tests read a `C` or `D` anywhere in a cluster:
    `_DIRECTORY_FLAG` and `_MOVING` match `-[A-Za-z]*[CD]`, case
    sensitive, and the search rule's `_MOVE_SHORT` matches
    `-[a-z]*[cd]` in any case, as it did for the first letter. `grep
    -rn x` stays denied, and `ls -la content` and `grep -n x
    content/a.md` keep their answers.
  - **The cluster rule's work was quadratic (denial of service).**
    Reading every suffix of every option word made a single
    100,000-character word allocate about 5 GB inside the hook or the
    decide path. `decide` now refuses, before any other rule, a line
    longer than 16 KiB or a word (split at whitespace) longer than
    4 KiB, with a new reason, `too_long`; `names_above` refuses the same
    itself; the agent-event schema is regenerated. Both bounds are far
    above any command in the tests or skills (the longest is about 100
    characters) and the word bound is a Linux path's limit. A value is
    now read only after each letter of the leading
    `-[A-Za-z0-9]+` run, so a word gives as many candidates as its run
    has letters, and the candidates are read lazily, stopping at the
    first deny. A 100,000-character option word and a 1 MB line deny in
    well under half a second; the longest clusters within the bounds
    still deny on their last letter's value; the cluster lines and
    `ls -la content` and `grep -n x content/a.md` keep their answers.
- **Rebased onto #1339's merge (2026-12-03, `main` at 7.7.16).** Each
  commit was kept. `decide`'s types moved to `core/policy/actions.py`,
  with `opencode_home` and `opencode_dirs` added to `Layout`, and the
  hook's layout document carries `Layout`'s new paths. The runtime
  folder joined the one private list: `private.named` holds
  `runtime_dir`, `private.person` the folder holding every project's
  runtime folder, and `content/.webapp` left it, so `decide`'s own
  `_private`, `_homes` and `_webapp_owned` went and every resolved check
  (`reach.private_path`, `reach.names_above`, the glob, search and
  person-directory rules) reads `private.owned`. `state_home.py` stays
  the lexical rule for any project's runtime folder (the state
  variables and `state/chitragupta` in any spelling), as
  `homes.names_codex_segment` is for `.codex`. The session's refusals
  were already in `_session_kit.py` on `main`, so `_refused.py` went;
  `_codex_checks.py` reads mappings with `adapter.mapping`.
- **Decided (owner, 2026-12-03), applied after the rebase:** a recursive
  search whose starts are all in the project asks once only
  (`read_outside`, no grant), the implicit `.` and no path included; one
  that reaches a private directory, cannot be resolved, or runs on a
  line that moves still denies, and so does `unplaced_search`, now
  whenever a line names a recursive search more often than it runs one.
  OpenCode's `glob` and `grep` may search the root and `content/`.
- **Security review finding on #1339's merged code (2026-12-03), fixed
  test-first in its own commit:** *for this draft* could run a call
  that wrote beyond the draft it named, recorded in
  [plans/1339-draft-scope.md](1339-draft-scope.md), S3. The answer
  writes no one-shot entry now, and the bind is offered only when the
  call keeps to the candidate draft's paths. The two bind and gate
  parity scenarios run with the fake OpenCode too; the fake applies a
  `write` that carries `apply`.
- **Security review finding on the once-only search card (2026-12-03),
  fixed test-first:** **[MEDIUM] a search that runs or writes was
  carded as a read.** Every recursive search that passed the deny rules
  asked as `read_outside`, so `find content -delete`, `find -exec`,
  `fd -x`, `rg --pre` or `ack --pager` would have been approved as "a
  read". `core/policy/search_options.py` now holds a list of read-only
  options per program (`grep` and its kin, `rg`, `find`, `fd`, `ag`,
  `ack`, `tree`, `du`, `ls -R`, `git grep`); a long option counts only
  when named in full, and a short cluster only when every letter is
  listed, a valued letter ending it. A search with any other option
  asks as `other_program` with no grant, and denies with a new reason,
  `search_action`, when a word of that search or an option's value
  names a path outside the project root; the agent-event schema is
  regenerated.
- **Security review findings on `search_options.py` (2026-12-03),
  fixed test-first:**
  - **[MEDIUM] `git`'s global options were skipped.** Only the words
    after `grep` were read, so `git -c core.pager=x grep y`, `git
    --git-dir=/x grep y` or `git -P grep x` carded as a read. `git` is
    now never a read (`git grep` included, since a repository's
    `.git/config` can set its pager or options), and a value outside the
    project denies as `search_action`.
  - **[MEDIUM] Options from config or the environment.** An environment
    assignment on the line, or a variable a search program reads options
    or a pager from (`RIPGREP_CONFIG_PATH`, `ACK_OPTIONS`, `ACKRC`,
    `GREP_OPTIONS`, `GREP_COLORS`, `FD_*`, `GIT_*`, `PAGER`, `LESSOPEN`),
    now makes the search another program's line, and denies when a value
    names a path outside the project. `ack` is never a read either,
    since an `.ackrc` in the project or the home can set `--pager`.

## Versioning

Every slice is a PATCH, S5 included, bumped from `main` when its PR
opens. The single MINOR, the release and the unhiding of `chitragupta
webapp` go on the PR that closes #1261. The `session` event's
`starting` state and `note` field are additive.

## Risks, and what the plan rules out

**Boundaries.**

- `core/policy/` still imports the standard library and
  `core/refusals.py` only; the new rule 1 entries are data, and the
  lightness test (#1335 S2) still finds no layer, ledger or `config`.
- `core/launcher_configs.py` stays in the core and imports nothing new;
  `gate_liveness.py` and `doctor.py` import a constant from it, which
  is a core-to-core import (`tests/test_import_direction_scan.py`).
- `webapp/agent/` imports the core, never `cli/`; the hook imports
  `core/policy/` and `_opencode_actions` only.
- No OpenCode knowledge enters `core/`: tool names, patch headers,
  events and replies stay in the adapter (APPROVAL-MODEL.md, "Later",
  rule 2).
- C1 and C2 hold for every new module (`docs/CODE-STANDARDS.md`).
- No new gate. No citekey is read or written; fixtures use the sample
  project's keys, and `<citekey>` where a missing one is needed.

**Ruled out:** the person's own OpenCode directories; the reply
`always`, and the older permission route; the shell, command, config,
revert, share, TUI and MCP routes; `--mdns` and `--cors`; a server
without a password; a plugin that matches commands in JavaScript; the
`permission.ask` hook; text injected into the conversation (`system`,
or a prompt the person did not send); a new runtime dependency.

**Risks.**

- **The server's API is wide and not a stable contract.** The version
  floor, the start-up checks, the refusing answers and the tripwire
  each turn a change into a refusal or a stopped turn, never a silent
  allow.
- **The password is in the process environment.** A program running as
  the same user can read `/proc/<pid>/environ`. `decide` asks about any
  such read (outside `content/`), with the exact line on the card, and
  denies a line naming the variable; this is the same residual case as
  the bearer token a once-approved script could find (#1339 Q1).
- **The first start needs the network** to install the plugin
  dependencies, and takes about 150 s with it (OC8). Offline, the
  install fails with a warning and the server starts in about a second;
  G's plugin and the gate plugin load, since they import only `node:`
  modules, but anything that imports `@opencode-ai/plugin` (a project's
  custom tool) does not.
- **A slower call.** Each tool call pays the hook's Python start, about
  20 ms (OC9). A drafting turn of fifty calls pays it fifty times.
- **The plugin is a second line, not the first.** A plugin that fails
  to load is caught at start (the ready file) and by the tripwire, and
  `decide` still answers every request the channel carries.
- **Rule order** (OC3) decides whether a configured `allow` can skip
  the channel; a session rule placed after the config wins, but a
  child session does not get it (OC7), so `task` is always denied (Q3).
- **A held request** waits for its tool's input up to a fixed limit
  (Q2); a slow OpenCode release turns into rejected calls, never into
  a decision on an empty input.
- **Windows** is not measured: the XDG variables, the auth link and
  `shell.env` there are untested. A link that cannot be made falls back
  to the copy; the version check and the start-up checks still apply.
- **The webapp's home grows** with every session, like the person's own
  OpenCode data; SECURITY.md names the path.

## Coverage

Python stays at 100% line and branch: `tests/core/policy/` carries the
rule 1 entries and Q1; the `launcher_configs` tests the detection;
`tests/webapp/agent/` the actions, the hook, the conversion (from the
transcripts), the process and its fallbacks (with `fake_opencode.py`),
the home and its auth fallback, the local HTTP client, the harness
choice, the routes with OpenCode and the parity test, on every CI leg
(the mode checks skip on Windows). The plugin is held at 100% lines by
`node --test` coverage in CI. vitest stays at 100% line, branch,
function and statement per file; `AgentPane.vue`'s and `PromptBox.vue`'s
`starting` branches carry the change. The smoke test counts toward
neither bar.

## Questions for the owner

Q1 was answered by the owner on 2026-12-01; S2 applies the answer. Q2
to Q6 come from S1's measurement (2026-12-02) and were answered by the
owner the same day; C, D, F, G, J and K apply the answers.

### Q1. OpenCode's project config at the root is writable

APPROVAL-MODEL.md's always-denied list covers writes under `.claude/`,
`.codex/`, `.agents/` and `.opencode/`, "because an edit there would
make an attack persist". OpenCode also loads `opencode.json` and
`opencode.jsonc` from the project root. Under #1335's rule 4 a write
there would ask, so a card answered *once* could add an `allow` rule, a
plugin or an MCP server that the next start (after a crash, or the
next conversation) loads. D's checks catch a changed `permission`,
`share` or `snapshot`, but not a plugin or a custom tool.

- **(a)** Keep it: the write asks, and the card shows the path.
- **(b)** Add the root's `opencode.json` and `opencode.jsonc` to rule
  4's denied writes, and to the always-denied list in
  APPROVAL-MODEL.md, as agent configuration.

**Decided (owner, 2026-12-01): (b).** The root's `opencode.json` and
`opencode.jsonc` join the always-denied writes, in rule 4 and in
APPROVAL-MODEL.md's always-denied list. They are the same kind of file
as `.opencode/opencode.json`, and a person edits them in their own
editor, not through the agent. S2 builds it; both the hook and the
server deny the write.

### Q2. A request can arrive before its tool's input

OC1: the `running` part that carries a call's input came after the
`permission.asked` in 31 of 63 recorded requests; only the `pending`
part, with an empty `input`, always came first. F builds the actions
from the input, and the request's own `patterns` and `metadata` are not
enough (`bash`'s lack `workdir`, `read`'s `metadata` is empty).

- **(a)** Hold the request until the call's `running` part arrives,
  for at most a fixed time, then build the actions; past the time,
  `reject` with an `error` event.
- **(b)** Build the actions from the request alone, taking a `bash`
  call's `workdir` as the root.
- **(c)** (a), with the request's `patterns` added to the actions as F
  already adds them for writes.

**Decided (owner, 2026-12-02): (a).** The adapter holds a request until
its tool's `running` part brings the input, then builds the actions;
past a fixed limit it rejects the request with an `error` event, so it
fails closed (F).

### Q3. A child session does not get the session's ask rule

OC7: OpenCode gives a `task` child the parent's denies and `task:
deny`, but not rule 1, so a configured `allow` (the project's or the
person's) runs the child's call with no request. G's plugin still
refuses what `decide` denies, and the tripwire stops the turn; but an
*ask* call would run unasked until then. J's fallback denies `task`.

- **(a)** Always deny `task`: no child is started and skills run
  inline.
- **(b)** Deny `task` only when the merged config holds an `allow`.
- **(c)** Refuse to start when the merged config holds an `allow`,
  naming the file (C's old fallback), and keep `task`.
- **(d)** Keep `task` and `PATCH` each child's ruleset with rule 1 on
  its `session.created`; OC7 did not measure whether the patch lands
  before the child's first call.

**Decided (owner, 2026-12-02): (a).** `task` is always denied, so the
webapp runs no OpenCode subagent and skills run inline (C, J). The
`task` → `Tool("Agent")` mapping is therefore never reached, and F
drops it: the ruleset removes the tool, and G's plugin refuses it.

### Q4. A request after an interrupt

OC5: aborting while a `task` child runs aborts the child, but the
parent's turn goes on for one more model call before it goes idle,
with no `session.error`. In the run that call was text; it could be a
tool call that asks. D answers what is pending at the interrupt, not
what arrives after it.

- **(a)** Between the interrupt and the turn's `session.idle`, answer
  every new request `reject`, with a `refusal` event (`by:
  "interrupt"`).
- **(b)** Show such a request's card as usual.

**Decided (owner, 2026-12-02): (a).** Between an abort and the turn's
`session.idle`, every new request is answered `reject` with a
`refusal` event (`by: "interrupt"`) (D).

### Q5. OpenCode's own skill

OC3: OpenCode lists a skill of its own, `customize-opencode`, beside the
project's, and `skill` maps to `Tool("Skill")`, which `decide` allows.
Its text is about changing OpenCode's configuration, which the agent
may not write (rule 4). Should C's ruleset deny it, as it denies the
project's skill copies for other harnesses?

**Decided (owner, 2026-12-02): yes.** C's ruleset denies the skill
`customize-opencode`.

### Q6. `ripgrep` for `glob`, `grep` and `skill`

OpenCode's `glob`, `grep` and `skill` tools run `rg`. Without it on
`PATH`, OpenCode tried to download it from `github.com` into the
person's cache, and each call failed when it could not ("ripgrep
execution failed"). Should K's harness check also require `rg` on
`PATH`, exiting 2 with a remedy, or leave the download to OpenCode?

**Decided (owner, 2026-12-02): require it.** K's harness check refuses
with exit 2 and a clear remedy when `rg` is not on `PATH`.
