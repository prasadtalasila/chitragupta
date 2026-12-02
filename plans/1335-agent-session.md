# WA-1.1: the agent session and the approval model's core (#1335)

Status: **design; written 2026-12-01, not yet approved**

Written on branch `1335-harness-approval-facts` (`981852aeb`, whose
code matches `origin/main` at `0a9139079`, 7.5.2). It is the first of
thirteen plans written in sequence. The plans for issues #1336 to
\#1343 and #1270 to #1273 rely on the module paths, the scope-file
format, the event shape and the routes it names.

**Written for** whoever implements #1335, one PR at a time, and for the
owner, whose answers of 2026-12-01 to the three questions are recorded
at the end.

**Assumed:** [docs/APPROVAL-MODEL.md](../docs/APPROVAL-MODEL.md) (the
design); [plans/1269-tier-table.md](1269-tier-table.md), sections B, D,
F and G (its data); `docs/HARNESS.md`, section "Approval channels and
per-call checks" (the measured facts);
[plans/1262-webapp-foundation.md](1262-webapp-foundation.md) (the
server, its middleware, its streaming rule). #1275 is merged, and #1276
lands before this issue's routes.

**Not covered here:** the page, the Agent pane and the approval card
(#1336); the draft scope's path binding, the *for this draft* answer
and the draft selector (#1339); the Codex and OpenCode adapters
(#1340 and #1341); the terminal hooks and static rules (#1332); the
routes of issues #1269 to #1273. Nothing under `chitragupta/webapp/`
starts a process today.

## Intent

`chitragupta webapp` holds one long-running Claude Code process per
browser tab. Every tool call it makes reaches the server, which answers
with `decide` from `chitragupta/core/`. Inside every chitragupta
command, a scope guard refuses a write the current scope does not
cover. Two prompts in one tab share context, the reply streams as it is
produced, and no parsed passage can make the agent write without a
person's answer.

## Decisions this plan builds on

Recorded in the issues and not reopened here.

1. **Three layers, one policy**: a server-owned scope file, a guard in
   the core, and `decide(action, scope) → allow | deny | ask` in the
   core (APPROVAL-MODEL.md; 1269 Q1 and G1).
2. **The scope file** holds `read` or `draft:<path>`; the agent's
   environment holds only its path, `CHITRAGUPTA_WRITE_SCOPE_FILE`. A
   missing, unreadable or unparseable file means `read`; with the
   variable unset the CLI is unchanged (#1335).
3. **`decide` reads flags only to ask more**: a write flag on an
   allowed entry turns *allow* into *ask*; the guard handles every
   flag after argparse and stays the last line (APPROVAL-MODEL.md;
   owner, 2026-12-01, Q1).
4. **One entry per command and mode**, `python -m chitragupta.<layer>
   <verb> [<mode>]`, never a layer or group prefix: B3's 41 under
   `read`, B4 under `draft:<path>` (1269 decision 4, R1).
5. **The always-denied list**, and the human-only rows that ask every
   time with no grant (1269 G4).
6. **Sign-offs** ask every time with their own text; only *once* runs
   one (1269 G5; #1335).
7. **Answers**: *once*, *for this conversation*, *for this draft*
   (#1339); every grant ends with the conversation (#1335). A read
   outside the read roots and an unknown or MCP tool get *once* only
   (owner, 2026-12-02).
8. **The command**: `claude -p --input-format stream-json
   --output-format stream-json --verbose --include-partial-messages
   --permission-prompt-tool stdio`, plus a `PreToolUse` hook with no
   logic that answers *ask* for every call (#1335).
9. **One process per tab, no cap**; closing a tab stops it; every
   process stops with the server (owner, 2026-11-28).
10. **Streams** are a `StreamingResponse` in the SSE wire format, read
    with `fetch`, never `EventSource` or a WebSocket; a tab holds at
    most two open streams, the agent's and one job's (1262 plan).
11. **Every WA-1 PR is a PATCH**; the MINOR goes on the PR that closes
    #1261 (#1261).
12. **The read rule**: reads are allowed inside `content/`, the skill
    directories (`.claude/skills/`, `.agents/skills/`,
    `.opencode/skills/`) and `AGENTS.md`, for every harness; reads of
    `content/.webapp/`, the scope file and the harness homes are refused
    (APPROVAL-MODEL.md, "The read rule"; owner, 2026-12-01, Q3).

## A. Module layout

| Path | Holds |
| --- | --- |
| `chitragupta/core/policy/__init__.py` | nothing; it imports no submodule |
| `core/policy/rows.py` | the tier table as data (B), split by layer into `rows_*.py` if C2 needs it |
| `core/policy/scope.py` | the scope file's format, `Scope`, `load()`, `override()` |
| `core/policy/guard.py` | `admit`, `files`, `refuse_always` |
| `core/policy/lines.py` | the plain-line test and entry matching, with `shlex` |
| `core/policy/decide.py` | `Action`, `Layout`, `Decision`, `decide` |
| `core/policy/cards.py` | reason codes, card text, the sign-off subject |
| `chitragupta/webapp/agent/events.py` | the event `TypedDict`s and the SSE encoder |
| `webapp/agent/adapter.py` | the `Adapter` protocol and `ApprovalRequest` |
| `webapp/agent/claude.py` | the Claude Code process and its control protocol |
| `webapp/agent/_claude_messages.py` | stream-json to events, tool input to `Action`; pure |
| `webapp/agent/_ask_hook.py` | the no-logic `PreToolUse` hook script |
| `webapp/agent/harness.py` | choosing the harness; the installed check |
| `webapp/agent/scope_files.py` | the scope directory, scope files, one-shot entries |
| `webapp/agent/session.py` | one tab: approvals, grants, the turn buffer |
| `webapp/agent/sessions.py` | the registry: attach, detach, grace timer, stop all |
| `webapp/agent/routes.py` | the five `/api/agent/` routes |

`core/policy/` imports the standard library and `core/refusals.py`
only: no layer, not the ledger, not `core/config.py`, which costs a
hook about 47 ms a call (HARNESS.md, "A hook's cost per call"). What
depends on `config.toml` reaches `decide` as a `Layout` argument.

## B. The tier table as data

**Options.** (a) A Python module of frozen dataclasses. (b) A TOML or
JSON file parsed at import. (c) Generated from 1269's Markdown table.
**Chosen: (a).** It imports with no parse on each hook call, the
linters reach it, and a test checks it against the live builders.
`plans/` does not ship and may go stale (`plans/README.md`), which
rules out (c); (b) adds a parser and a second home for the predicates.

```python
@dataclass(frozen=True)
class Row:
    number: int                 # 1269's row number
    verb: str                   # results' verb key: "review agenda"
    tier: Literal[1, 2, 3, 4, "X"]
    when: Mapping[str, object]  # builder argument -> state
    when_any: tuple[str, ...]   # at least one of these set
    read: bool                  # in B3
    draft: bool                 # in B4
    entry: str | None           # "python -m chitragupta.review agenda"
    draft_arg: str | None       # B4's "{draft}" or "{figures}"
    unfiled_under_read: bool    # the three always-filing aids
    every_time: bool            # G4: asks, no grant
    sign_off: bool              # G5
    flags: tuple[str, ...]      # the options selecting this write mode
```

`when` names the **builder's** argument, not the flag: `{"write":
True}`, `{"baseline": True}` (set), `{"check": False}`,
`{"output_format": "pdf"}`. A `bool` means truthy or falsy; a string
means equal; row 52 uses `when_any=("glossary", "notation", "index")`.
Every row whose predicate holds applies to a call, and the verb's base
row (empty `when`) always does. `DISPLAY` lists, per verb, the
arguments that change only what is printed. `flags` holds the option
strings of a flag-selected write row (`("--accept",)` for row 83), for
E's write-flag rule; a test ties each to its parser option.

Rows 1 to 3, 86 to 88, 90 and 97 are always denied, and row 98 when
\#1272 S2 adds it. Rows 25, 27, 30, 32, 41, 47, 51 to 53, 80 and 83
carry `every_time`; rows 43 and 49 carry `sign_off`. R3's previews (rows
21, 31, 46) are ordinary rows outside B3: they ask, with a grant.

**Tests first** (`tests/core/policy/test_rows.py`,
`tests/cli/test_policy_leaves.py`):

- every verb in `results.REGISTRY`, and each of the five unregistered
  commands, has a base row, and every row's verb exists;
- every public argument of every registered builder is named by a
  predicate or in `DISPLAY`, so a new flag fails until it is
  classified (`tests/cli/test_invocation_matches_parser.py` already
  ties each parser option to a builder argument);
- every leaf of `tests/cli/_census.py`'s `leaves()` has a base row;
- every `entry` is the words of one whole leaf, never a layer or group
  prefix (`python -m chitragupta.draft dossier` fails);
- the counts of 1269 B1: 97 rows; 41, 27, 4, 21 and 4 by tier; 41
  `read`; 70 `draft`. #1272 S2 adds row 98 (`draft dossier skeleton`,
  tier 4, always denied) and moves them to 98 rows and 22 tier-4;
- every flag-selected write row has non-empty `flags`, each an option
  of its verb's parser.

## C. The scope file

**Where it lives.** At server start, `scope_files.py` makes one
directory with `tempfile.mkdtemp(prefix="chitragupta-webapp-")`: `0700`
on POSIX, under the user's profile on Windows. Each session's scope
file is `scope-<16 hex>` in it, mode `0600`, written whole through a
temp sibling and `os.replace`, as `webapp/_launch.py:37` writes
`open.html`. The Claude Code settings file (F) sits beside them, and
the directory is removed when the server stops. It is the private
per-user runtime directory of the owner's decision on #1339 Q1:
\#1339 S3 moves `open.html`, the one runtime file holding the token,
into it from `content/.webapp/`.

Options considered: `content/.webapp/` (under `content/`, which the
model forbids), the project root (inside the agent's working tree) and
the user's state directory (it outlives the server). The temp
directory is outside the project, private to the user and gone with
the server. Permissions cannot stop an agent that runs as the same
user; `decide` does, by denying any call that names the directory (E).

**The format**, UTF-8, one item per line:

```text
read
once 7f3c9a2e41d0b6e8 ["-m","chitragupta.draft","render","a.md"]
```

- **Line 1** is exactly `read`, or `draft:<path>`, with `<path>`
  POSIX, relative to the project root, under `content/drafts/`, and
  free of `..`.
- **Each later line** is a one-shot entry: `once`, a 16-hex nonce, and
  the approved command's words from `-m` on, as a JSON array.
- **Anything else** (an empty file, another kind of line, bad JSON, a
  draft path outside `content/drafts/`) makes the file unparseable:
  `read`, with no one-shot entry. A bad file can only refuse more.

**Reading it.** `scope.load()` returns `UNRESTRICTED` when the variable
is unset; otherwise it reads the file on every call and caches
nothing. Only a regular file is read: a FIFO, a directory, a device or
anything else is `read`, like an unreadable file, and the file is
opened non-blocking so that a FIFO never stalls the guard (owner,
2026-12-02). A scope set with `scope.override(scope)`, a `ContextVar` like
the event sink (`core/events.py:36`), wins over the variable.

**`draft:` in this issue.** The parser accepts it, so the format is
fixed now, and `decide` matches B4 for it (E). The guard's path binding
is #1339's; until then the guard treats every write row under `draft:`
as outside the scope. Nothing in this issue writes `draft:`.

## D. The scope guard

**Where it acts.** 1269 C3 estimated about 22 guard sites. Because one
wrapper already sees every builder's parsed arguments, the plan puts
the check there:

1. **One central check** in `results.command`'s wrapper
   (`core/results.py:95`), which binds the parsed arguments before the
   builder runs (`:113-119`): `guard.admit(verb, bound.arguments)`
   finds the rows whose predicates hold, and refuses unless each write
   row among them is admitted.
2. **Three filing sites**, where the always-filing aids skip filing
   when `guard.files()` is false.
3. **Five entry sites** outside `results.command`, each calling
   `guard.refuse_always(verb)`, which refuses whenever the variable is
   set, whatever the file holds: `core/corpus/sync.py:116`,
   `core/corpus/enrich/run.py:67`, `core/init.py:255`,
   `core/install.py:141`, `webapp/serve.py:27`.

Options considered: a call at each write selection (a flag added later
writes until someone adds the call), or a check at the write
primitives (161 calls in 62 core modules, none knowing its row). The
central check cannot be forgotten, and B's tests turn a new flag into a
failing test.

**The write selections** (1269's "guard" rows and the aids' filing):

| Rows | Builder | Selected by |
| --- | --- | --- |
| 7, 8, 9 | `core/corpus/discover/__init__.py:81` | `out`, `html`, `app` |
| 20 | `core/draft/dossier/_sections.py:257` | `write` |
| 22 | `core/draft/dossier/_prune.py:112` | `apply` |
| 27 | `core/draft/dossier/_acronyms.py:100` | `apply` |
| 34, 36 | `core/draft/retrieve.py:214`, `:261` | `log` |
| 64 | `core/review/verbatim_check/_scan_cmd.py:94` | `write` |
| 68 to 80, even | `citation_coverage.py:165`, `synthesis.py:168`, `figure_layout/__init__.py:197`, `uncited_prose.py:137`, `quotation.py:145`, `claim_support.py:185`, `citekey_union.py:149` (all `core/review/`) | `write` |
| 82, 83 | `core/review/agenda/__init__.py:175`, `:195` | `baseline`, `accept` |
| 85 | `core/review/verbatim_digest.py:140` | `baseline` |
| 91 | `core/figure/_commands.py:76` | `check` false |
| 61, 81, 84 filing | `citation_provenance.py:180-184`, `agenda/__init__.py:158`, `verbatim_digest.py:108` | always |

That is 23 selections. Every other write row has no read mode, so its
base row is the write (`draft render`, `draft references`, the dossier
writes, the book track, the sign-offs, `figure new` and the rest), and
the same central check refuses it under `read`.

**What admits a write row:**

- `UNRESTRICTED`: everything (no variable, or a route acting on a
  person's click);
- `read`: nothing, except an always-filing aid's base row, which runs
  with filing off;
- `draft:<path>`: as `read` in this issue; #1339 admits B4's rows bound
  to the draft;
- **a one-shot entry** whose words equal `sys.orig_argv[1:]` (Python
  3.12 keeps the interpreter's own arguments, so they are exactly what
  the shell ran). The guard uses it up by creating `<scope
  file>.used-<nonce>` with `O_CREAT | O_EXCL`; if that file exists or
  cannot be made, the write is refused. The server deletes the entry
  and the marker when the tool call ends;
- tier 3 and the excluded rows: never.

**Nested builders.** `review agenda --baseline` re-runs the aids with
`write=True` through `_aids.builder` (`agenda/_refresh.py:165`), which
reaches the same wrapper. Once the outer call is admitted, a
`ContextVar` marks the run, inner calls pass, and `files()` reads the
same mark.

**The in-process scope argument.** The wrapper takes a keyword-only
`write_scope=` that no builder declares, sets the override for the
call, and drops the keyword before binding. #1269's `GET` routes pass
`write_scope=scope.READ`. An argument, because #1269 runs builders on
one executor thread, and a `ContextVar` set by the route would not
follow the call there.

**The refusal.** `WriteScopeRefused(Refusal)` in
`core/refusals.py` (`Refusal` is at `:11`):
`REASON = "write_scope"`, `http_status = 403`, exit code 1, added to
`results.Reason` (`results.py:25`). The message names the row and the
remedy: "`review coverage --write` files a report, and this
conversation may only read. Ask the person to choose this draft in the
top bar, or run it without `--write`."

**The write-site census** (`tests/core/test_write_census.py`) walks
`chitragupta/core/` with `ast` for each write primitive (`write_text`,
`write_bytes`, `open` in a write mode, `os.replace`, `os.rename`,
`shutil` copies, moves and removals, `unlink`, `mkdir`, `touch`,
`tarfile.open` for writing, an SQL write through `execute`). It checks
the functions holding one against a register in the test, which maps
each to the rows whose builders reach it, or to `cache` (1269 Q2's
three caches), `gate-seen` (row 10's hook digest) or `temp`. A new
function with a write and no register line fails.

## E. `decide`

```python
def decide(action: Action, scope: Scope, layout: Layout) -> Decision
```

- **`Action`** is `Command(line)`, `ReadFile(path)`, `WriteFile(path)`,
  `Network(tool)` or `Tool(name)`. Building it from a harness's payload
  is the adapter's job (APPROVAL-MODEL.md, "Later", rule 2).
- **`Layout`** holds the project root, `content/`, `papers/`, the
  `.bib`, the ledger and the scope directory, built by the caller from
  `core/config.py`.
- **`Decision`** holds `verdict`, `reason` (a code), `message` (to the
  model, on *deny*), `card` (to the person, on *ask*), `grant` (the key
  a *for this conversation* answer stores, or `None` when only *once*
  is offered) and `row`.

**The rules, first match wins:**

1. **The scope file.** A line holding the scope directory's path, or
   the variable's name other than as a leading assignment, is *deny*;
   so is a file tool on a path in that directory. #1339 adds
   `content/.webapp/`, #1340 and #1341 the harness homes.
2. **Network.** `WebFetch`, `WebSearch`, and a line with `curl`,
   `wget`, `ssh`, `scp`, `rsync`, `nc` or a network `git` subcommand in
   command position are *deny*. Other programs reach rule 5's *ask*.
3. **The always-denied commands**, in any spelling and anywhere in the
   line: `chitragupta`, `cg`, `python -m chitragupta` or `python -m
   chitragupta.<layer>` followed in verb position by `sync`, `enrich`,
   `init`, `install` or `webapp`, and the shims `chitragupta.sync`,
   `.enrich`, `.init` and `.install`, are *deny*. "Anywhere" is meant:
   a line that only mentions `chitragupta sync`, in a commit message
   or an `echo`, is denied too. The over-deny is accepted (owner,
   2026-12-02).
4. **Files.** A write under `papers/`, to a `.bib` or the ledger, or
   under `.claude/`, `.codex/`, `.agents/` or `.opencode/` is *deny*
   (#1341 adds the root's `opencode.json` and `opencode.jsonc`); any
   other write asks (`outside_scope`, grant: tool and path). **The read
   rule:** a read whose resolved path is inside a read root
   (`content/`, `.claude/skills/`, `.agents/skills/`,
   `.opencode/skills/`, or the file `AGENTS.md` at the root) is
   *allow*; others ask (`read_outside`, no grant). Writes to the skill
   directories stay denied. `Agent` (the subagent tool), `TodoWrite`
   and `Skill` are *allow*; an unknown or MCP tool asks
   (`unknown_tool`, no grant), Claude Code's `Glob` and `Grep`
   included. Both are approved for one call only, with no *for this
   conversation* (owner, 2026-12-02). #1340 adds the plain shell read
   line, for Codex, which has no read tool.
5. **Lines.** A line that `shlex` cannot split, or that holds an
   operator, a substitution, a redirect, a newline or an environment
   assignment, asks (`not_plain`, no grant). A plain line that is not
   `python -m chitragupta.<layer> ...` asks (`other_program`, grant:
   the exact line).
6. **Entries.** A plain chitragupta line is matched to its row by whole
   words. A sign-off row asks (`sign_off`, no grant); an `every_time`
   row asks (`every_time`, no grant). A row whose entry is in the
   scope's list is *allow*: B3 under `read`; under `draft:<path>`, B3,
   and B4 with its first argument the bound draft or its `figures/`.
   Anything else asks (`unlisted` or `outside_scope`, grant: the
   entry's words).
7. **Write flags** (owner, Q1). An *allow* from rule 6 becomes *ask*
   when a word in the line, or its part before `=`, is a prefix of
   `--` and at least one letter of a `flags` option of the verb's write
   rows that the scope does not list. The row's own `every_time` or
   `sign_off` applies (no grant); otherwise the reason is `write_flag`,
   grant: the entry's words and the option. The rule never turns
   anything into *allow*, so a wrong match only asks more; the guard
   stays the authority, and *once*'s one-shot entry lets the write
   through. Under `read` every flag-selected write asks; under
   `draft:<path>`, `agenda --accept`, `acronyms-suggest --apply` and
   `union --write` do, as G4 requires.

An *ask* whose `grant` the conversation already holds is answered
*allow* with no card (G).

**The sign-off card.** `cards.sign_off_subject(line)` reads the
positionals and the one option (`--by`, its prefix `--b`, and the `=`
form). The server fills the digest from `core/draft/spec` and shows:
"This records that YOU approved outline `<slug>` at digest `<d>`,
signed as `<name>`. Approve only if you have read it." For `draft unit
accept`: "This records that YOU accepted unit `<unit>` of `<book>` at
digest `<d>`. Approve only if you have read it." Words it cannot read
give a card that says so, still with only *once* or *deny*. When the
person answers, the server reads the digest again, and raises a new
card if it moved.

**Tests first** (`tests/core/policy/test_decide.py`, `test_lines.py`,
`test_cards.py`): a table of lines and verdicts covering every rule and
reason code; every B3 entry allows under `read`; every always-denied
command, in every spelling, denies under every scope;
`CHITRAGUPTA_WRITE_SCOPE_FILE=<x> python -m ...` asks; sign-offs and
`every_time` rows ask with no grant under every scope; rule 7 asks for
`--accept`, `--acc`, `--accept=x`, `--apply`, `--write` and `--wri` on
their entries, and leaves `--baseline` allowed under a draft scope that
lists it; reads of `.claude/skills/x/references/y.md`,
`.agents/skills/`, `.opencode/skills/` and `AGENTS.md` allow, a read of
`CLAUDE.md` or `.claude/settings.json` asks with no grant and offers
`["once", "deny"]`, as does an unknown tool, `Glob` and `Grep`
included, and a write to a skill directory denies.
`test_lightness.py` imports `chitragupta.core.policy.decide` in a fresh
interpreter and asserts that no layer, no ledger module and not
`chitragupta.core.config` is in `sys.modules`.

## F. The Claude Code adapter

**The interface** (`webapp/agent/adapter.py`), which #1340 and #1341
implement too:

| Method | Does |
| --- | --- |
| `start(resume)` | starts the process, with `--resume <id>` when given |
| `send(text)` | writes one user message |
| `messages()` | an async iterator of `AgentEvent` and `ApprovalRequest` |
| `answer(request, allow, message)` | answers one approval request |
| `interrupt()` | stops the current turn |
| `stop()` | closes stdin, waits 3 s, terminates, kills |
| `session_id` | the harness's conversation id, once known |

`ApprovalRequest` carries the request id, the tool use id, the
subagent's `agent_id`, the tool name, the raw input, and its `Action`.

**The process**, from `asyncio.create_subprocess_exec` in the project
root, with the server's environment plus
`CHITRAGUPTA_WRITE_SCOPE_FILE=<the session's scope file>`:

```text
claude -p --input-format stream-json --output-format stream-json
  --verbose --include-partial-messages --permission-prompt-tool stdio
  --permission-mode default --settings <scope dir>/claude-settings.json
  [--resume <id>]
```

Never `--dangerously-skip-permissions` or `--allowedTools`. The first
message is the `initialize` control request, as in the measured runs. A
`can_use_tool` request becomes an `ApprovalRequest`. The answer is a
`control_response` with `allow` and `updatedInput` equal to the input
as received, or `deny` with `decide`'s message. An unknown control
request is answered `deny`.

**The hook.** `claude-settings.json` holds only a `PreToolUse` entry,
matcher `*`, timeout 10 s, command `<python> -I -S
<package>/webapp/agent/_ask_hook.py`. The script imports `json`, `os`,
`sys` and `threading`, prints the *ask* decision and exits 0. Any
exception, and a 5-second internal deadline (a timer calling
`os._exit(2)`, which works on Windows), exit 2, which blocks the call.
`-I -S` keeps a module planted in the working directory out of its
imports, and having no logic it pays no chitragupta import.

**Conversion** (`_claude_messages.py`, pure): a `stream_event` text
delta becomes `text`, an assistant `tool_use` block `command`, a
`tool_result` block `result`, `result` becomes `turn_end`, and
`system`/`init` gives the session id. `Bash` becomes
`Command(input["command"])`; `Read`, `Glob`, `Grep` and `NotebookRead`
become `ReadFile`; `Write`, `Edit`, `MultiEdit` and `NotebookEdit`
become `WriteFile`; `WebFetch` and `WebSearch` become `Network`; any
other tool becomes `Tool(name)`.

**Recovery.** A process that exits unexpectedly ends the turn with an
`error` event, and its pending approvals count as *deny*. The next
prompt starts `claude --resume <session id>`.

## G. Sessions, routes and the stream

**Routes**, each added with `add_api_route` as `/api/status` is
(`webapp/_app.py:23`), so the route census
(`tests/webapp/test_webapp_app.py:83`) proves each refuses a request
without the token; each has a pydantic body:

| Route | Body | Answer |
| --- | --- | --- |
| `POST /api/agent/session` | `{tab, resume?}` | the tab's SSE stream, open while the tab is |
| `POST /api/agent/prompt` | `{tab, text}` | `202 {"turn": n}`; `404` no session; `409` a turn is running |
| `POST /api/agent/approval` | `{tab, request, answer}` | `200 {"verdict"}`; `404` unknown request; `422` answer not offered |
| `POST /api/agent/interrupt` | `{tab}` | `202` |
| `POST /api/agent/new` | `{tab}` | `202`; the stream then carries `session` |

`tab` is the key the page keeps in `sessionStorage` as
`chitragupta.agent.tab` (1 to 64 of `[A-Za-z0-9-]`). `resume` is the
session id the page last saw, used only when the server holds no
session for the tab. `answer` is `once`, `conversation` or `deny`;
issue #1339 adds `draft`. The session route is a `POST` because it
starts work, and a `GET` must not change state.

**One stream per tab** carries every event, turn after turn; the prompt
route returns at once (decided, Q2). The 1262 plan allows a tab two
streams, the agent's and one job's, and a subagent's approval requests
arrive after the parent's `result` (measured), when a per-prompt stream
would have closed.

**How the server learns a tab closed, and tells a reload from a
close.**

- **The signal is the stream.** When it disconnects (Starlette ends a
  `StreamingResponse` on `http.disconnect`, and a keepalive comment
  every 15 s exposes a dead connection), a 30-second grace timer
  starts.
- **A reload re-attaches** with the same `tab`, since `sessionStorage`
  survives a reload and is per tab. The timer is cancelled, the process
  is untouched, and the stream replays the current turn's events, its
  `prompt` event first (H), and every pending approval.
- **A close never re-attaches.** The timer fires, pending approvals are
  answered *deny*, the process stops and its scope file is deleted.
- **A second attach while a stream is live** (a duplicated tab copies
  `sessionStorage`) wins: the older stream gets `closed`
  (`superseded`).

Options considered: `pagehide` with a `keepalive` fetch (a reload fires
it too, and a crash does not), and a heartbeat `POST` (browsers
throttle background tabs' timers to about once a minute, so a quiet tab
would read as closed). The stream is open anyway and is not throttled.
A phone that suspends a tab past 30 s loses the process, and its next
prompt resumes the conversation.

**An approval, end to end:**

1. The adapter yields an `ApprovalRequest`; the session calls `decide`.
2. *allow* is answered at once. *deny* is answered at once and sends a
   `refusal` event (`by: "policy"`).
3. *ask* with a held grant is treated as *allow*, and is handled as in
   step 4: for a plain chitragupta line the scope's list did not allow,
   the server adds a one-shot entry before answering, so the guard lets
   the granted write through. Otherwise the request is kept, an
   `approval` event is sent, and it waits with no timeout.
4. *once* or *for this conversation*: for a plain chitragupta line the
   scope's list did not allow, the server first adds a one-shot entry;
   it stores the grant for *conversation*; then it answers *allow*.
   *deny* answers *deny*, "Refused by the person", with a `refusal`
   event.
5. The tool result sends `result`, and the server removes the one-shot
   entry and its marker; turn end, interrupt, crash and close remove
   them too.

A non-plain line answered *once* gets no one-shot entry, so the guard
refuses any chitragupta write inside it: "exactly that command" is
defined only for a plain line.

**New conversation** stops the process, rewrites the scope file to
`read`, drops every grant and the session id, and sends `session`; the
next prompt starts afresh.

**Shutdown.** `_server.py:54` moves to `lifespan="on"`, so the app's
lifespan can hold state such as #1337's executor. But uvicorn 0.54 waits
for every open connection to finish before it runs the lifespan's
shutdown (1271 plan, E), and an agent stream stays open while its tab
is. So S5 adds the hook #1271's plan names: `_server.make_server`
returns a `uvicorn.Server` subclass whose `shutdown` first awaits the
registered `on_stopping` callbacks, then calls the parent's. The
sessions' callback sends `closed` (`server_stopping`) on every agent
stream and ends it, answers every pending approval *deny*, and stops
every process. #1271's job runner registers on the same hook.
`serve.py`'s `finally` kills any process still recorded and removes the
scope directory.

## H. The event shape

`webapp/agent/events.py` declares one `TypedDict` per kind and the
union `AgentEvent`. #1276's generator takes it as a root, so
`assets/schemas/webapp/agent-event.schema.json` and the TypeScript type
the page imports are generated. On the wire: `id: <seq>`, `event:
<kind>`, `data: <json>`. Every event has `kind`, `seq` (rising per tab)
and `agent` (`null`, or a subagent's id).

| `kind` | Fields | Sent |
| --- | --- | --- |
| `session` | `session_id`, `harness`, `scope`, `state` (`idle`, `running`, `stopped`), `resumed` | on attach and on any change |
| `prompt` | `text`, `turn` | when the prompt route accepts a prompt; first in a reload's replay |
| `text` | `delta` | each text delta |
| `command` | `call`, `tool`, `subject` (the line or path) | each tool call |
| `approval` | `request`, `call`, `tool`, `subject`, `reason`, `why`, `card`, `answers`, `draft`, `last_lines` | an *ask* with no held grant |
| `answered` | `request`, `verdict` | a pending approval answered |
| `result` | `call`, `ok`, `output` (at most 16 KiB), `truncated` | a tool result |
| `refusal` | `call`, `subject`, `reason`, `message`, `by` (`policy`, `person`, `closed`, `interrupt`) | any *deny* |
| `turn_end` | `stop` (`done`, `interrupted`, `error`), `session_id` | the end of a turn |
| `error` | `message`, `fatal` | a crash, a refused start, a protocol error |
| `closed` | `why` (`superseded`, `server_stopping`) | the server ends the stream |

The issue's seven kinds are `text`, `command`, `result`, `approval`,
`refusal`, `turn_end` and `error`; `session`, `prompt`, `answered` and
`closed` carry the state a reloaded page needs. `prompt` is additive,
added for #1336 (owner, 2026-12-01, #1336 Q2), so a reload shows the
question the replayed reply answers. `answers` is drawn from `once`,
`conversation` and `deny`, and is `["once", "deny"]` for every ask with
no grant (`Decision.answers`): a sign-off, an `every_time` row, a line
that is not plain, a read outside the read roots and an unknown tool;
`last_lines` is the agent's last five lines of text in the turn.

## I. Choosing the harness

`cli/webapp.py` gains `--agent claude|codex|opencode`. Without it,
`launcher_configs.harnesses(root)` (new, from `CONFIGS` at
`core/launcher_configs.py:14`) lists the
harnesses the project is set up for. One is used. Several ask on a
terminal, through a choice callback the CLI passes to `serve` (since
`webapp/` may not import the CLI), and refuse with exit 2 otherwise.
None refuses with exit 2, naming `--agent`. Then `harness.py` refuses
with exit 2 when `claude` is not on `PATH`, and says Codex and OpenCode
are not available in the webapp yet. Both checks run before the server
binds. `cli/command_help.py:100` gains the option, and the command
stays hidden (`cli/main.py:73`).

## Harness facts to measure first

Already measured, and not repeated (HARNESS.md, "Approval channels and
per-call checks"): the `can_use_tool` channel and its answers; waiting
200 s; stdin closed while a request is pending; two prompts sharing
context; a subagent's requests, with `agent_id`, after the parent's
`result`; the hook's *ask* beating allow rules and bypass mode; a
crashing hook failing open; the import cost per call.

Measured in S1 against Claude Code's current release, with the
scripted stand-in model HARNESS.md describes (`ANTHROPIC_BASE_URL` at a
local server that streams fixed replies and tool calls):

| # | Fact | How |
| --- | --- | --- |
| M1 | `--include-partial-messages` streams text deltas before the assistant message; the process idles between turns and exits on stdin EOF | two prompts, one slow-streamed reply |
| M2 | `system`/`init` carries the session id, when it arrives, and that it holds across turns | the same run |
| M3 | an `interrupt` control request ends the turn, how `result` reports it, what a pending `can_use_tool` gets, and that the next prompt works | interrupt mid-stream and mid-approval |
| M4 | `--resume <id>` in this mode keeps context after `kill -9` | the stand-in checks the earlier turn is in the request |
| M5 | a hook from `--settings <file>` runs beside the project's own (the gate still fires), still asks when a project `PreToolUse` hook answers *allow*, and matcher `*` covers every tool | a project with both hooks |
| M6 | a hook exiting 2 blocks the call, a read Claude Code would auto-allow included | `_ask_hook.py` forced to raise |
| M7 | `input.command` is the line verbatim, `CHITRAGUPTA_WRITE_SCOPE_FILE=<other> python -m ...` included, and nothing runs before the answer; an `export` does not reach the next Bash call | a stub `chitragupta` that logs `sys.orig_argv` and its environment |
| M8 | the variable reaches a Bash child and a subagent's; `sys.orig_argv[1:]` equals the line's words from `-m` on | the same stub |

Results go into HARNESS.md's section; the raw transcripts go into
`tests/fixtures/harness_payloads/claude_stream/` for S4's tests. **If
M5 fails**, the hook is registered through the `initialize` request's
`hooks` field and measured the same way. **If M6 fails**, the work
stops and the owner is told, since the hook could not fail closed.

**Measured on 2026-12-02 (S1), Claude Code 2.1.323: all eight hold**,
so the `initialize` request's `hooks` field is not needed
(HARNESS.md, "The webapp session's Claude Code process"; transcripts in
`tests/fixtures/harness_payloads/claude_stream/`). What S4 and S5 have
to handle that the sections above did not assume:

- **The session id is unknown until the first prompt.** `system`/`init`
  arrives only after a user message, so the `session` event sent on a
  fresh attach carries no `session_id` yet.
- **An interrupt withdraws a pending approval** with a
  `control_cancel_request` naming its `request_id`. The session drops
  the card (an `answered` or `refusal` event); a late answer is ignored
  by Claude Code.
- **A turn can start without a prompt**: a background subagent's
  completion starts one, ending in its own `result`. A `turn_end` is
  not always paired with a `prompt`.
- **A crash loses the turn in flight.** `--resume` restores every turn
  that ended, not the one killed.
- **The subagent tool is `Agent`** in the model's calls (`init` lists it as
  `Task`). The owner decided (2026-12-02) to unify on one name: `Agent` is the
  only subagent tool name in `decide`, in every adapter's mapping and in the
  docs; `Task` is not also allowed. The tools offered to the stand-in had no
  `Glob`, `Grep`, `NotebookRead` or `TodoWrite`: a call to `Glob` or `Grep`
  failed before any hook ran, and searches arrived as `Bash`. Which tools are
  offered may depend on the model, so F and E keep the other names.

## Slices

One PR each, test-first per DEVELOPER-AGENTS.md, with every local check
run and the docs each touches swept (the shipping cycle's step 4).

### S1. Land the design and measure the facts

- **Scope and files:** the branch's `docs/APPROVAL-MODEL.md`,
  `plans/1269-tier-table.md` and HARNESS.md section; this plan; M1 to
  M8 in `docs/HARNESS.md`; the transcripts and their `README.md`.
- **Tests first:** `tests/test_harness_fixtures.py`: each transcript
  parses as JSON Lines and holds the message kinds S4 relies on.
- **Done:** "The facts relied on are measured and recorded in
  `docs/HARNESS.md`".

### S2. The tier table as data, and `decide`

- **Scope and files:** sections B and E, with no behaviour change:
  `core/policy/__init__.py`, `rows.py`, `lines.py`, `decide.py`,
  `cards.py`; `docs/ARCHITECTURE.md`, "Where the code lives".
- **Tests first:** the lists in B and E, rule 7 and the read roots
  included.
- **Done:** "The tier table is data in `core/`; a test fails on an
  unclassified command or mode, or on a layer or group prefix"; the
  `decide` halves of the always-denied and sign-off items.
- **Built on 2026-12-02 (7.7.2)**, with 97 rows (row 98 lands with #1272
  S2). Where it differs from B and E, and what S3 to S5 rely on:
  - `Scope` (with `READ`) is in `core/policy/scope.py` already, as the
    type `decide` takes; S3 adds `UNRESTRICTED`, `load()`, `override()`
    and the one-shot entries. `Row.entry` is a property derived from
    the verb, `None` for an always-denied row.
  - **Rule 7 also narrows an ask.** When rule 6 asks with a grant (the
    entry's words), a write flag of an unlisted row replaces its reason
    and grant, so a grant held for `prune` or `restore` never covers
    `--apply` or `--force`.
  - **`draft spec seed`'s base row is the write** (row 47, every time),
    and row 46 is selected by `dry_run`, so no grant covers the book
    track. The guard therefore sees row 47 on a dry run too. `figure
    sync`'s base row is the read (row 92), with row 91 selected by
    `check` false, as D says.
  - Rule 1 denies `content/.webapp/` now (a file tool inside it, or a
    line naming a `.webapp` path component), as Q3 decided, rather than
    in #1339.
  - The reason codes: `listed`, `read_root`, `known_tool` (allow);
    `scope_file`, `network`, `always_denied`, `protected` (deny);
    `not_plain`, `other_program`, `unlisted`, `outside_scope`,
    `write_flag`, `every_time`, `sign_off`, `read_outside` and
    `unknown_tool` (ask). A grant is a tuple whose first item is its
    kind: `line`, `command` or `write`. **Decided (owner, 2026-12-02):**
    `read_outside` and `unknown_tool` carry no grant, as `not_plain`,
    `every_time` and `sign_off` do not, so their card offers *once* or
    *deny* only; `Decision.answers` and `cards.answers(grant)` give the
    list (7.7.8).
  - **Rule 3 over-denies.** A line that only mentions `chitragupta
    sync`, in a message or an `echo`, is denied as if it ran it.
    **Decided (owner, 2026-12-02):** accepted; the person runs such a
    line themselves.
  - **`draft spec seed --dry-run` needs a *once* under `read`,** since
    its base row is the write (below). **Decided (owner, 2026-12-02):**
    accepted.
  - A sign-off's `Decision.card` is the reason's text; the server builds
    the card from `cards.sign_off_subject(line)` and the digest with
    `cards.sign_off_card`.
  - B's classification covers each verb's options and flags, not its
    positionals. The unregistered leaves are three (`init`, `install`,
    `webapp`): `corpus sync` and `enrich` are registered.

### S3. The scope file and the guard

- **Scope and files:** sections C and D: `core/policy/scope.py`,
  `guard.py`; `core/results.py`, `core/refusals.py`; the three filing
  sites and five entry sites; APPROVAL-MODEL.md's status line.
- **Tests first:**
  - `tests/core/policy/test_scope.py`: missing, unreadable, empty and
    unparseable files each give `read`; unset gives `UNRESTRICTED`;
    each format rule;
  - `tests/core/policy/test_guard.py`: each write row, called through
    its builder with `write_scope=READ`, raises `WriteScopeRefused`
    before writing (a snapshot of a copy of the sample project shows no
    change); the three aids under `read` file nothing; a one-shot entry
    admits once and refuses its second use; nested aids pass under an
    admitted `--baseline`; tier 3 is refused despite a one-shot;
  - `tests/cli/test_scope_guard_cli.py`: in a subprocess with the
    variable set, `--basel`, `--wri`, `--ou` and `--baseline=FILE` are
    refused and change no file; unset, the output is unchanged;
  - `tests/core/test_write_census.py` and its register.
- **Done:** "The scope guard refuses every write mode under `read`,
  including an abbreviated flag (`--basel`, `--wri`) and the `=` form;
  a census test fails on an unguarded write site"; "A missing,
  unreadable or unparseable scope file is treated as `read`".
- **Built on 2026-12-02 (7.7.5).** Where it differs from C and D, and
  what S4 and S5 rely on:
  - **Two entry sites, not five, plus `webapp`'s.** `corpus sync` and
    `enrich` are registered builders, so the central check refuses them
    (tier 3 is never admitted, a one-shot entry included). Only
    `build_init`, `build_install` and `webapp/serve.py` call
    `guard.refuse_always`, which refuses unless `load()` is
    `UNRESTRICTED`: an override set by a route on a person's click
    passes, a set variable never does.
  - **`Scope`** gained `unrestricted`, `once` (`Once(nonce, words)`)
    and `file`; the last two are left out of equality, so a loaded
    `read` file equals `READ`. `scope.parse(text, file)` is public for
    S5's tests. The file is read with universal newlines, so a CRLF
    file parses; S5 should still write `\n`.
  - **A one-shot entry is used only when a write row needs it.** An
    always-filing aid's base row runs with filing off and leaves the
    entry alone. Two entries with the same words admit the command
    twice. A scope with no `file` (an override) uses no entry.
  - **The nested mark carries filing.** Inside a run admitted to write,
    nested builders pass; inside one that files nothing (an aid under
    `read`), they are checked again, so a nested write is refused.
  - **The refusal reaches every CLI path.** `cli/_run.run`,
    `run_lines`, `with_dispatched` and `dispatched` print
    `WriteScopeRefused` whatever a command's `catch`; `corpus
    discover`, `draft retrieve` and `draft dossier` catch it too. Text
    mode prints the sentence with the command's own prefix; `--json`
    prints a refusal document with `reason: write_scope`.
  - **The census** maps each function to row numbers or one of
    `cache`, `gate-seen`, `temp`, `lock` (the runlock holder file) and
    `guard` (the one-shot marker); the last two are additions. It names
    the rows a site's builders reach by reading the code, not by a call
    graph, so a wrong row number is a review matter, not a failure.
    **Decided (owner, 2026-12-02):** the row numbers stay assigned by
    hand. A sixth category, `read`, holds the scope file's read-only
    `os.open` (below), which the census cannot tell from a write.
  - **`load()` reads only a regular file.** **Decided (owner,
    2026-12-02):** a FIFO, a directory, a device or anything else is
    `read`, as an unreadable file is. The file is opened non-blocking
    and checked with `fstat` before any read, so a FIFO cannot stall a
    command (7.7.8; the FIFO test skips on Windows).
  - **`chitragupta webapp` refused under a write scope exits 1,**
    `WriteScopeRefused`'s code, not the usage refusals' 2. **Decided
    (owner, 2026-12-02):** it keeps exit 1.
  - **The refusal's wording** differs from D's: "`<mode>` writes, and
    this conversation may only read. Ask the person to run it, or to
    approve exactly this command." It names no draft selector, which
    does not exist until #1339. **Decided (owner, 2026-12-02):**
    accepted as written, and revisited when #1339's draft selector
    lands.
  - **Security fixes to S2's `lines.py`**, found by review: a
    backslash in a program's name is read both as an escape and as a
    Windows separator, and a shell's options (`\-c`, `\-u`) are read
    unescaped, so `..\tools\curl.exe`, `x\chitragupta sync` and
    `bash \-c 'curl x'` are denied.

### S4. The Claude Code adapter and the harness choice

- **Scope and files:** sections F and I and H's types:
  `webapp/agent/__init__.py`, `adapter.py`, `claude.py`,
  `_claude_messages.py`, `_ask_hook.py`, `events.py`, `harness.py`;
  `core/launcher_configs.py`; `cli/webapp.py`, `cli/command_help.py`;
  `webapp/serve.py`; #1276's schema roots.
- **Tests first:**
  - every recorded transcript converts to the expected events and
    actions;
  - `tests/webapp/agent/fake_claude.py`, a script run with
    `sys.executable` that speaks the recorded protocol, so no CI leg
    needs Claude Code: two prompts, deltas in order, interrupt,
    `--resume`, an unexpected exit, an unknown control request denied;
  - the hook prints *ask*, and exits 2 on a forced exception and on its
    deadline;
  - the harness choice: one, several (with and without a terminal),
    none, `codex`, and `claude` missing from `PATH`.
- **Done:** "`chitragupta webapp` refuses clearly when the chosen
  harness is not installed"; the hook half of "a crashing or slow hook
  refuses rather than allows".
- **Built on 2026-12-02 (7.7.7).** Where it differs from F, H and I,
  and what S5 relies on:
  - **`Glob` and `Grep` always ask** (`Tool(name)`, `unknown_tool`),
    found by security review. What they reach is set by a pattern,
    which glob syntax (`{..,x}`, `.w[e]bapp`, `.?ebapp`) spells past
    any root or denylist, and `Grep` reads hidden files' contents, so
    `content/.webapp/open.html` sits under a root `decide` allows. Only
    `Read` and `NotebookRead` are path-checked reads. APPROVAL-MODEL.md
    says so. A *for this conversation* grant on `("tool", "Grep")`
    would have covered every later `Grep`. **Decided (owner,
    2026-12-02):** every `unknown_tool` and `read_outside` ask, these
    two included, is approved for one call only: no grant, and the card
    offers `["once", "deny"]` (7.7.8).
  - **`messages()` spans restarts and yields three kinds of item**:
    `AgentEvent`, `ApprovalRequest`, and `Withdrawn(request)` for a
    request the harness cancelled (`control_cancel_request`) or lost
    with its process. S5 turns a `Withdrawn` into a `refusal` (`by:
    interrupt` or `closed`) and drops the card. It ends after `stop()`.
  - **Events carry `seq: 0`.** The session numbers each one as it sends
    it; the adapter has no per-tab counter.
  - **Text** comes from `stream_event` deltas for the parent, and from
    the `assistant` message for a subagent, whose text is never
    streamed. `command`'s `subject` is the line, the path, the URL or
    query, the skill's name or the subagent's description, else the
    tool's name.
  - **An unknown control request** gets a `control_response` with
    subtype `error` (the protocol's refusal; `deny` is a `can_use_tool`
    answer), plus a non-fatal `error` event.
  - **Recovery.** The adapter marks a turn running when it sends a
    prompt or reads `init`. An unexpected exit yields each pending
    request `Withdrawn`, an `error` naming the exit code and the last
    4 KiB of stderr, then `turn_end` (`error`) if a turn was running.
    `send` restarts with `--resume <session id>` when the process is
    gone or the write fails. A start that fails is a `fatal` `error`.
    `stop()` mid-turn yields `Withdrawn` and `turn_end`
    (`interrupted`), with no `error`.
  - **The settings file** is written by `claude.write_settings(dir)`
    into S5's scope directory; the adapter takes its path, the scope
    file's and the program as arguments. The hook command quotes with
    `shlex` on POSIX and double quotes on Windows; how Claude Code on
    Windows runs a hook command was not measured. **Decided (owner,
    2026-12-02):** a recorded risk (Risks; HARNESS.md, "Not
    measured"), as is launching `claude.cmd`.
  - **The hook** reads and discards stdin, prints the *ask* decision,
    and on any exception or its 5-second deadline writes a reason to
    stderr and calls `os._exit(2)`.
  - **The harness choice** is `harness.resolve(root, agent, ask)`,
    called last in `serve`, before the lock and the bind.
    `launcher_configs.harnesses(root)` lists `claude` and `codex` from
    the configs: `init` copies `.claude/` for every harness, so every
    scaffolded project lists Claude Code, and a Codex project lists
    both and asks. OpenCode is never detected, only named by
    `--agent`. The refusals reuse `UsageRefused` and `ToolMissing`
    (exit 2): a new `Refusal` subclass under `webapp/` would join the
    refusal censuses. The CLI asks through `input()` on a terminal
    (`sys.stdin.isatty()`), since `cli/`'s printing-path ratchet
    admits no new `print`. **Decided (owner, 2026-12-02):** detection
    stays "several detected: ask on a terminal, refuse otherwise".
  - **The start-up lines named the agent** ("Agent: Claude Code.").
    **Decided (owner, 2026-12-02):** the line is hidden until #1336's
    Agent pane lands, which adds it back (#1336's plan says so); the
    harness check itself stays (7.7.8).
  - **The e2e test and the SIGTERM test** pass `--agent claude` with a
    stand-in `claude` on `PATH`, since the server now refuses without
    one.
  - **The schema** is `assets/schemas/webapp/agent-event.schema.json`,
    an `anyOf` of one closed shape per kind; `approval.reason` is
    `decide`'s reason codes, `refusal.reason` any string.

### S5. Sessions and routes (closes #1335)

- **Scope and files:** section G: `webapp/agent/scope_files.py`,
  `session.py`, `sessions.py`, `routes.py`; `webapp/_app.py`,
  `_server.py`, `serve.py`; `docs/SECURITY.md`, "Local webapp";
  HARNESS.md's status line.
- **Tests first**, through `httpx.AsyncClient` with the fake Claude
  Code:
  - two prompts share context; deltas precede `turn_end`; interrupt
    ends a turn; the prompt route answers `202` before any delta;
  - re-attach within the grace keeps the process and replays the turn's
    `prompt`, its events and the pending card; past the grace (an
    injected clock) the process stops and the pending approval is
    denied; a second attach supersedes the first;
  - every call reaches `decide`, an auto-allowed read and a subagent's
    call included (from the transcripts);
  - an *ask* waits with the clock run far ahead; a crash, an error and
    a closed tab each refuse;
  - *once* outside the scope: the fake runs the approved line for real
    in a copy of the sample project, the guard admits it once, and an
    identical second run is refused;
  - an always-denied line stays refused, and its `refusal` event is in
    the stream;
  - a sign-off asks every time, offers `["once", "deny"]`, and a held
    conversation grant does not cover it; a read outside the read roots
    and a `Grep` offer `["once", "deny"]`, the route answers `422` to
    `conversation` for them, and the next identical call asks again;
  - new conversation gives a fresh session at `read` with no grant;
  - the scope directory is `0700` and each file `0600` (POSIX), and all
    of it is gone after shutdown;
  - with a stream open and a card pending, `SIGINT` ends the stream with
    `closed` (`server_stopping`), denies the card and exits within the
    hook's bound, through the `on_stopping` hook.
- **Done:** the rest of #1335's checklist.
- **Also:** `_server.py`'s `on_stopping` hook, which #1271 S1 reuses.
- **Built on 2026-12-02 (7.7.9).** Where it differs from G and H, and
  what #1336 and #1271 rely on:
  - **Two more modules.** `_approval.py` holds one approval's data and
    the `approval`, `answered` and `refusal` events it sends, and
    `_signoff.py` a sign-off's card, so `session.py` stays under the
    module limit. `replies.py` types the prompt and approval routes'
    bodies; `assets/schemas/api/agent-prompt.schema.json` and
    `agent-approval.schema.json` are generated from it (additive).
  - **The stream.** `POST /api/agent/session` answers `200` with
    `text/event-stream`, and every event of the tab on it. On each
    attach the stream opens with a fresh `session` event, then replays
    the buffer: the current turn from its `prompt` event (or, after a
    turn that started with no prompt, everything since the last
    `prompt`), then every pending `approval` not already in it.
    **Replayed events keep their first `seq`,** so they repeat numbers
    below the `session` event's; the page drops an event whose `seq` it
    has seen. A `: keepalive` comment is sent after 15 s of quiet.
  - **A settled card always gets `answered` (`deny`) before its
    `refusal`**, whether the person, an interrupt, a crash, a closed tab,
    a new conversation or the server stopping settled it, since #1336
    removes a card only on `answered`. A policy *deny* of a call that
    never asked sends `refusal` alone.
  - **`Withdrawn` carries `by`**: `interrupt` for Claude Code's
    `control_cancel_request`, `closed` for a request lost with its
    process; the `refusal` event uses it. The adapter gained `kill()`,
    a synchronous kill for `serve.py`'s `finally`.
  - **Route answers.** `prompt`: `202 {"turn": n}`; `404` with no
    session; `409` while a turn runs or the session is closing.
    `approval`: `200 {"verdict"}`; `404` for a request this tab's
    session is not waiting on (another tab's included); `422` for an
    answer not offered; **`409` when a sign-off's digest moved**, with
    a new `approval` event for the same request carrying the new card.
    `interrupt` and `new`: `202` with no body, `404` with no session.
    `session`: `503` while the server stops. A body is closed
    (`extra="forbid"`); `tab` is 1 to 64 of `[A-Za-z0-9-]`; `resume`
    must start with a letter or digit, since it becomes an argument of
    `claude --resume`. Every refusal body is `{"detail": "..."}`.
  - **Errors refuse.** An exception while judging a call answers it
    *deny* (`refusal`, reason `error`, `by: policy`); one while reading
    the adapter sends a fatal `error`, denies every pending card, stops
    the process, and refuses prompts (`409`) until New conversation.
    A call arriving while a session closes is refused (reason
    `closed`). A fatal `error` ends the turn for the prompt route.
  - **Closing a stream** is noticed by the response, not the event
    generator, so a stream cancelled before its first event still starts
    the grace timer. On close the `closed` event is sent and the stream
    ended before the process is stopped, so uvicorn is never left
    waiting on an agent stream.
  - **Stop signals** (fixed after S5): SIGINT and SIGTERM are recorded by a
    handler that never raises, so a signal arriving before uvicorn's
    handlers, or inside a finalizer, is not lost; uvicorn then gets
    `timeout_graceful_shutdown` of 5 s (`CONNECTIONS_BOUND`) for leftover
    connections, after the stopping callbacks.
  - **The shutdown bound** is `_server.STOPPING_BOUND`, 20 s for every
    `on_stopping` callback together (owner, 2026-12-02), so #1271's
    15 s job wait fits; a callback that raises is logged and the rest
    still run.
  - **Decided (owner, 2026-12-02):** `draft unit accept`'s card shows
    the draft file's digest; a sign-off whose digest moved answers `409`
    and raises a new `approval` for the same request; after a reader
    failure the session refuses prompts until New conversation;
    replayed events keep their `seq`, and the page drops a `seq` it has
    seen.
  - **`lifespan="on"`**, as G says; the app registers no lifespan
    handler yet.
  - **`chitragupta webapp`** still prints no agent line, and stays
    hidden from `--help`.

## Versioning

Every slice is a PATCH, bumped from `main` when its PR opens. None
carries the MINOR, which goes on the PR that closes #1261 and also
unhides `chitragupta webapp`. The new refusal `reason` value
(`write_scope`) is additive.

## Risks, and what the plan rules out

**Boundaries.**

- `core/policy/` imports the standard library and `core/refusals.py`
  only: never `argparse`, a web dependency, a layer, the ledger or
  `core/config.py` (`tests/test_import_direction_scan.py`, and S2's
  lightness test).
- `webapp/agent/` imports the core and never `cli/`; `cli/webapp.py`
  imports `chitragupta.webapp` only inside `main`.
- No core function prints or exits; the guard raises a `Refusal`.
- C1 and C2 hold for every new module (`docs/CODE-STANDARDS.md`).
- No new gate. Neither the guard nor `decide` reads or writes a
  citekey, and nothing joins `core/draft/citation_gate.py`.

**Ruled out:** flag parsing in `decide` beyond rule 7, which only asks;
a permission list fixed at start; `--dangerously-skip-permissions`; the
Claude Agent SDK; `EventSource` and WebSockets; an `always`-style answer
to any harness; any route that lets the agent change the scope file.

**Risks.**

- **The stream-json control protocol is not a stable public API.** The
  transcripts pin what was measured; an unknown control request is
  denied; an exit at start becomes an `error` event with the stderr.
- **A hook that cannot start** fails open for a call Claude Code would
  auto-allow, a read inside the project (measured). Exit 2 covers what
  the hook's own code can catch; a spawn failure is the residual case,
  recorded in `docs/SECURITY.md`.
- **Windows is not measured for Claude Code**: how it runs the hook's
  command (the double-quoted form S4 writes), and whether launching
  `claude.cmd`, npm's shim, passes the flags and stdin through. Both
  are recorded risks (owner, 2026-12-02), in HARNESS.md's "Not
  measured" too.
- **The network list is incomplete by nature.** A program it misses
  still asks, with the exact line on the card.
- **A one-shot entry binds words, not meaning.** The same command via
  `uv run` or `python3` has other words, and the guard refuses its
  write: the failure is a refusal, never an extra write.
- **Approval fatigue** is the model's residual risk; grants are narrow
  and a sign-off has none.

## Coverage

Python stays at 100% line and branch. `tests/core/policy/` carries the
data, `decide`, the scope and the guard;
`tests/core/test_write_census.py` and
`tests/cli/test_scope_guard_cli.py` the census and the abbreviated
flags; `tests/webapp/agent/` the adapter, the hook, the sessions and
the routes, with the fake Claude Code on every CI leg (the mode checks
skip on Windows). No front-end code changes, so vitest's 100% is
untouched.

## Questions for the owner

All three were answered by the owner on 2026-12-01, and the sections
above apply the answers.

### Q1. Three human-only modes share an entry the scope allows

G4 says `review agenda --accept`, `draft dossier acronyms-suggest
--apply` and `review union --write` ask through a card every time. Each
shared its entry with a mode in B3 and B4, and `decide` parsed no
flag, so `decide` answered *allow* and the guard refused: no card was
shown, and the mode was refused rather than asked. This conflicted with
G4 and APPROVAL-MODEL.md's "Each of these asks, every time".

- **(a)** Keep the model as written: the three are refused, with a
  message telling the person to run the command themselves.
- **(b)** Let `decide` turn *allow* into *ask* when a word in the line
  is a prefix, of three characters or more, of one of the entry's
  write-selecting options, or that option with `=`. It never turns
  anything into *allow*, so a wrong match only asks more; the guard
  stays the authority, and *once*'s one-shot entry lets the write
  through. Every flag-selected write would then get a card under
  `read` too.

**Decided (owner, 2026-12-01): (b).** `decide` turns *allow* into
*ask* when a write flag, or an abbreviation of one, is present on a
command whose entry is allowed (`agenda --accept`, `acronyms-suggest
--apply`, `union --write`). The guard stays the last line. E's rule 7
and S2 build it.

### Q2. The reply streams on the tab's stream, not the prompt route's

The issue says the prompt route's reply streams as SSE. This plan
streams every event on the session route's one stream, and the prompt
route returns `202` (G).

- **(a)** One stream per tab, as planned: within the 1262 plan's
  two-stream budget, open when a subagent's request arrives after
  `result`, and the signal that tells a close from a reload.
- **(b)** The prompt route streams its turn, and tab presence comes
  from a heartbeat, which background-tab throttling makes unreliable.

**Decided (owner, 2026-12-01): (a).** Replies stream on the tab's one
long-lived stream, and the prompt route returns at once. SSE over
`fetch` from a `StreamingResponse` is unchanged; only the route that
carries it moves.

### Q3. Reads of the project's skills

The model allowed reads inside `content/` only. The `Skill` tool is
allowed (E), but skills also `Read` their `references/*.md` under
`.claude/skills/`, so a skill run in the webapp raises a card per
reference file.

- **(a)** Keep reads to `content/`; each such read asks.
- **(b)** Also allow reads under the project's skill directories
  (`.claude/skills/`, `.agents/skills/`) and of `AGENTS.md` and
  `CLAUDE.md`. Writes there stay denied.

**Decided (owner, 2026-12-01): (b), narrowed to one read rule for
every harness.** Reads inside `content/`, `.claude/skills/`,
`.agents/skills/`, `.opencode/skills/` and of `AGENTS.md` are allowed
without a card; `CLAUDE.md` is not among them. Reads of
`content/.webapp/`, the scope file and the harness homes are refused,
and writes to the skill directories stay denied (E, rules 1 and 4;
APPROVAL-MODEL.md, "The read rule").
