# WA-1.5: the draft scope, one bound draft in the same session (#1339)

Status: **design; written 2026-12-01, not yet approved**

Written on branch `1335-harness-approval-facts` (`b6f880398`, whose
code matches `origin/main` at `0a9139079`, 7.5.2). It is the fifth of
thirteen plans written in sequence. It builds on
[plans/1335-agent-session.md](1335-agent-session.md) (the scope file,
the guard, `decide`, `Layout`, the routes, the events, the one-shot
entries), [plans/1336-shell-agent-pane.md](1336-shell-agent-pane.md)
(the stores, the approval card, the unwired draft selector),
[plans/1337-paper-pane.md](1337-paper-pane.md) (the core executor, the
`Refusal` handler) and [plans/1338-corpus-pane.md](1338-corpus-pane.md)
(route naming). None is redefined; where this plan changes one of
their rules, it names the rule.

**Written for** whoever implements #1339, one PR at a time, and for the
owner, whose answers of 2026-12-01 to the two questions are recorded at
the end.

**Assumed:** #1335 and #1336 are merged as their plans describe, and
\#1337's executor exists. The questions of those plans that matter here
are decided (owner, 2026-12-01):

- **#1335 Q1 (b):** `decide` turns *allow* into *ask* for a
  write-selecting option whose row the scope does not list (#1335 E,
  rule 7). Under `draft:<path>` that makes `review agenda --accept`,
  `acronyms-suggest --apply` and `review union --write` ask every time
  rather than be refused by the guard.
- **#1335 Q2 (a)** and **Q3 (b)**, the read rule; #1336's Q2 does not
  matter here.

**Not covered here:** the Codex and OpenCode adapters (#1340, #1341);
the terminal's fixed draft scope (#1332); the draft-steps rail (#1343);
\#1272's authored-content routes and sign-off clicks; #1342's genre
cards, which can reuse this plan's scope route.

## Intent

A person lets the agent write one draft, by choosing it in the top bar
or answering a card *for this draft*. The same agent session carries on
with its context. The drafting skills then run B4's rows on that draft
without a card; every other write still asks, and the always-denied
list still holds. The server snapshots the draft before the first
write, runs `draft gate` whenever the draft changes, shows a failure in
the conversation, and can put the draft back.

## Decisions this plan builds on

Recorded in the issues and not reopened here.

1. **The scope file becomes `draft:<path>`** only on a person's card
   answer *for this draft* or draft-selector choice; No draft or a new
   conversation returns it to `read` (#1339; APPROVAL-MODEL.md).
2. **The rows** are 1269's B4: B3's reads, #1339's ten write rows,
   Q4's 19 and F1's two, all bound to the draft
   (`plans/1269-tier-table.md:133`, `:375`, Q4, F1).
3. **Every time, with no grant:** sign-offs, G4's human-only rows and
   the book track. **Refused whatever is answered:** tier 3, the
   excluded rows, network access, and writes to `.bib`, `papers/`, the
   ledger, the `outline.md` generator, the scope file and the agent
   configuration directories (1269 G4, G5).
4. **The four controls:** only a person binds; one policy in `decide`
   and the guard; anything else asks through the blocking card; a
   `dossier snapshot` at the first bind and `draft gate` after every
   edit (#1339).
5. **Answers per harness:** Claude Code `allow`, Codex `accept`,
   OpenCode `once`, never `always` (#1339; HARNESS.md).
6. **Subagents** reach the same check, under the same scope (#1339's
   table).
7. **Every WA-1 PR is a PATCH**; the MINOR goes on the PR that closes
   #1261 (#1261, owner 2026-12-01).

## A. The bound draft's paths

`draft:<path>` names one draft file. #1335's parser accepts any path
under `content/drafts/` free of `..` (its C). This plan tightens it,
for the parser and the bind route alike, in one function,
`scope.draft_problem(path, layout) -> str | None`: the suffix is `.md`
or `.tex` (what `find_draft` tries, `dossier/__init__.py:135`), and no
part is `figures`. A file that fails is unparseable, so `read`.

`core/policy/draft_paths.py` (new) derives, by path arithmetic:

| Name | Path | Rule it mirrors |
| --- | --- | --- |
| `draft` | the file | |
| `dossier` | `<dossiers>/<path below drafts, minus suffix>/` | `dossier_dir`, `dossier/__init__.py:93` |
| `figures` | `<the draft's directory>/figures/` | `_resolve_sibling`, `render_output/_figures.py:97` |
| `rendered` | `<rendered>/<the draft's directory below drafts>/` | `_output_dir`, `render_output/_paths.py:17` |
| `review` | `<review>/<the draft's directory below drafts>/` | `_review_dir`, `draft_diff/_command.py:62` |

`core/policy/` may not import `core/config.py` (#1335 A), so `Layout`
gains `drafts`, `dossiers`, `rendered`, `review` and `runtime_dir`
(the webapp's per-user runtime folder, B), filled by the caller, and a test compares
`draft_paths` with those functions for a top-level draft, a topic
draft, a `.tex` draft and a book unit.

The issue's "draft, dossier, sections, references and `figures/`" are
the draft, the dossier directory, the dossier's `sections.md` (row 20),
the References section inside the draft (row 37) and the figures
directory; sections and references add no path of their own.

**Two write sets.** Commands may write more than file tools, because
the core computes their outputs and the guard checks their arguments
(C):

- **File tools** (`Write`, `Edit`, `MultiEdit`, `NotebookEdit` and the
  other harnesses' equivalents): the draft; any dossier file except
  `outline.md` and anything under `versions/`; `*.tex` and `*.txt`
  directly in `figures/`.
- **Commands:** also `outline.md` (`init --outline`), `versions/`
  (`snapshot`, `mark-revision`) and the two mirrors, through C's rows.

`outline.md` holds the person's picks (#1272, 2026-11-28), and "a skill
never rewrites `outline.md`" (`DOSSIER.md`). `versions/` is what
rollback trusts (G).

**The figures directory is shared** by every draft in one directory,
since a figure is its draft's sibling. The issue names `figures/` as
the draft's own, so the scope covers it whole; Risks records the cost.

## B. `decide` under `draft:<path>`

Three of #1335's rules (its E) change; the rest stand.

**Rule 1** also covers `Layout.runtime_dir`. Until #1339,
`content/.webapp/open.html` held the bearer token, and #1335's rule 4
allows reads inside `content/`. A non-browser client can send any
`Origin` (`_guards.py:55`), so the token is the only check
(`_guards.py:66`), and a program the person allowed once could post to
the scope route with it. A read, a write or a line naming the runtime
folder, or reaching any project's folder beside it, is *deny*: the
exception APPROVAL-MODEL.md's read rule names (Q1, decided (c)).

**Every runtime file leaves the project tree** (Q1's other half, as the
owner decided on 2026-12-02/03, replacing (b)'s move of `open.html`
alone into a temporary directory). `server.json`, its lock and
`open.html` live in a per-user folder, `core/webapp_runtime.py`'s
`folder(root)`: `$XDG_STATE_HOME/chitragupta/<hash>/` when
`XDG_STATE_HOME` is an absolute path, else
`~/.local/state/chitragupta/<hash>/`, and
`%LOCALAPPDATA%\chitragupta\<hash>\` on Windows. `<hash>` is the
first 16 hex digits of the SHA-256 of `os.path.normcase` of the
project's resolved root, so one project always finds its own server.
The folder is `0700`; `server.json` and `open.html` are written `0600`
from the first byte, and the lock and its holder file are created
`0600` before sqlite opens them. `open.html` and `server.json` are
removed when the server stops; a second start finds `server.json` and
the lock there. A start deletes what an older version left in
`content/.webapp/`: `open.html`, `server.json`, `server.lock` and
`server.lock.holder`, each only when it is a regular file, and then the
directory if that leaves it empty; a symlink is never followed and a
non-empty directory is kept (the owner, 2026-12-03). `chitragupta
webapp --json` prints the folder and each file's path
(`assets/schemas/webapp.schema.json`), and whether a server runs, with
its port and URL, never the token: `server.json` names a live process
and the lock is held (the owner, 2026-12-03). It exits without
serving. A once-approved script that searches the project
for the token finds nothing, which rule 1 alone could not promise.

**Rule 4, files.** Under `draft:<path>`, a write whose resolved path is
in A's file-tool set is *allow*. A write to a draft file asks, reason
`first_write` under `read` and `other_draft` under `draft:`, with
`bind` set (below). Every other write is as #1335 decided.

**Rule 6, entries.** A B4 row is *allow* when the first word after its
entry, normalised (`./` stripped, joined to the root,
`os.path.normpath`), is the bound draft, or, for rows 91 and 93 to 95,
the figures directory or a file in it. A B4 row naming another draft
asks with `first_write` or `other_draft` and `bind`, and with `grant`
`None`: a grant keyed on the entry's words would cover every draft.
That refines #1335's rule 6. `decide` still parses no flag, so `retrieve
search --log DRAFT` offers no `bind`; the skills run `dossier init`
first (I).

**`Decision` gains `bind: str | None`,** the draft *for this draft*
would bind, set only when `decide` under `Scope.draft(bind)` would
answer *allow*; a test checks that for every case that sets it.
`cards.answers()` returns `once`, `draft` if `bind`, `conversation` if
`grant`, and `deny`; sign-offs and `every_time` rows keep `["once",
"deny"]` under every scope. `cards.why()` gains, in `core/`'s words
(APPROVAL-MODEL.md, "Later", rule 3):

- `first_write`: "First write to `<bind>`. *For this draft* lets the
  agent write it, its dossier and its figures without asking, until you
  choose No draft or start a new conversation."
- `other_draft`: "Outside the bound draft, `<draft>`. *For this draft*
  moves the conversation to `<bind>`, and `<draft>` becomes read only."

**Tests first** (`tests/core/policy/test_decide_draft.py`,
`test_draft_paths.py`): every B4 entry allows for the bound draft and
asks with `bind` for another, in every spelling (relative, `./`,
absolute, a topic directory); file writes to the draft, `steering.md`
and a figure allow, and to `outline.md`, `versions/`, a mirror and a
sibling draft ask; the runtime folder's `open.html` denies for `Read`,
`Write` and `cat`; the always-denied list, sign-offs and G4's rows
answer the same under both scopes; `bind` implies *allow*.

## C. The guard's path binding

\#1335's guard admits nothing under `draft:` (its C, D). This plan
admits B4's write rows for the bound draft's paths only, in the same
central check (`core/results.py:95`), after argparse: an abbreviation
(`--lo`, `--output-d`, `--wri`) or the `=` form has already become its
argument's name (1269 C1).

`core/policy/binding.py` (new) maps each of B4's 31 write rows to the
arguments that say where it writes, each with a role:

| Role | The argument must |
| --- | --- |
| `DRAFT` | resolve to the bound draft, or its dossier directory |
| `FIGURES_DIR` | resolve to the figures directory |
| `FIGURE` | resolve to a file directly in the figures directory |
| `FIGURE_PATHS` | be non-empty, each inside the figures directory |
| `MIRROR` | be unset, or resolve to the rendered mirror |
| `READ` | nothing; it is read, not written |

| Rows | Arguments |
| --- | --- |
| 11, 12, 14 to 16, 18, 20, 22, 37, 59, 60 | `draft`: `DRAFT` |
| 34, 36 | `log`: `DRAFT` |
| 38, 39 | `draft` or `input_path`: `DRAFT`; `output_dir`: `MIRROR` (`evidence_appendix.py:182`, `render.py:151`) |
| 61, 64, 68 to 78 even, 81, 82, 84, 85 | `draft`: `DRAFT`; `baseline`, where present: `READ` |
| 91 | `paths`: `FIGURE_PATHS` (`figure/_commands.py:72`) |
| 93 | `figures_dir`: `FIGURES_DIR` (`figure/_commands.py:96`) |
| 94, 95 | `figure`: `FIGURE`; `draft`, if set: `DRAFT`; `output_dir`: `MIRROR` (`_look_command.py:141`) |

Paths resolve with `os.path.realpath` from the working directory, as
the command will open them. `figure sync` with no path walks every
draft's figures (`figure/_sync.py:37`), so under `draft:` it is
refused, with a message to name the figures directory.

**A table, not "every path argument",** because some path arguments
are read (`--baseline`, `draft diff --against`). A test reads each
row's `Invocation` (`core/invocation.py:15`) and fails on a
`kind="path"` argument with no role. The guard needs A's paths, so the
wrapper passes the `Layout` it builds from `config`.

**The refusal** is #1335's `WriteScopeRefused`, naming the argument:
"`draft render` would write output for `content/drafts/b.md`, and this
conversation may write only `content/drafts/a.md`. Ask the person to
choose `b.md` in the top bar." A one-shot entry still admits its exact
words (#1335 D).

**Tests first** (`tests/core/policy/test_guard_draft.py`, a copy of the
sample project, `write_scope=draft:content/drafts/a.md`): each of the
31 rows through its builder, admitted for `a`, refused for `b` with the
tree byte-for-byte unchanged; `--output-dir` outside the mirror;
`figure sync` with no path and with the drafts directory; `figure new`
into another draft's directory; a symlinked topic directory; nested
aids under `agenda --baseline`. `tests/cli/test_scope_guard_cli.py`
gains a subprocess case for `--lo`, `--output-d`, `--wri` and
`--log=...` under a `draft:` file.

## D. Binding and unbinding

**From a card.** The approval route (#1335 G) accepts `answer:
"draft"` when offered, else `422`. In order:

1. Another tab holds this draft: `409`, "This draft is open for
   writing in another tab"; the card stays.
2. First bind of this draft in this conversation, and the file exists:
   take the bind snapshot (E) on the core executor. A failure answers
   with its refusal; the card stays and the scope is unchanged.
3. Rewrite the scope file, record the binding, take the lock, send
   `session`.
4. Run `decide` again for the waiting call; by `bind`'s invariant it
   answers *allow*, and the call runs.
5. Start the gate watch (F), which gates the draft as it stands.

The snapshot precedes the scope change, so nothing writes the draft
between the two.

**From the draft selector,** `POST /api/agent/scope {tab, draft}`,
`draft` a path or `null`: `200 {"scope"}` with a `session` event on the
stream; `404` no session; `409` bound in another tab; `422` from
`draft_problem`; a failed snapshot's refusal status. A choice runs
steps 1 to 3 and 5. Pending cards stay pending: widening the scope
does not answer a card for the person. `null` writes `read`, stops the
watch and releases the lock.

The selector's list is `GET /api/draft/dossier/list`, the payload of
`dossier list --json` with one additive field, `draft`, the path
`find_draft` finds (`dossier/__init__.py:259`, `:272`). A draft with
no dossier is not listed; a card binds it.

**The rewrite.** `scope_files.py` (#1335 C) keeps each session's live
one-shot entries in memory; `write(scope, one_shots)` writes line 1 and
those entries, whole, through a temp sibling and `os.replace`. The
guard reads the file once per command, so a command already past its
check finishes under its old scope.

**A binding ends** on No draft, another draft (the old lock released
first), New conversation (#1335 G already writes `read`), a closed
tab after the grace, and shutdown. A crash and `--resume` keep it, as
the session object survives (#1335 F).

**Only a person binds.** Both routes need the token (the route census,
`tests/webapp/test_webapp_app.py:83`); `decide` denies any call naming
the scope directory or the runtime folder; nothing the adapter yields
reaches the scope writer except an answer posted by the page. A test
drives the fake Claude Code through a `Write` to the scope file, an
`echo draft:... >` into it and a `python -c` opening it, and finds each
denied and the file unchanged.

## E. The snapshot at the first bind

`dossier snapshot` (`_versions.py:165`) copies the draft and both forms
of the figures it names (`_versions.py:151`), not the dossier. A
session changes the dossier too (`prune --apply`, `--log`, `stamp`,
`steering.md`), and a rollback of the draft alone would leave a
dossier recording what the draft no longer has.

**Options.** (a) The plain snapshot; roll back draft and figures only.
(b) The server copies the dossier into its temporary directory: lost
when the server stops. (c) `take()` gains `with_dossier=False`; when
true, `_write` also copies the dossier's top-level files (no
`versions/`, no symlink) into `dossier/` inside the same staging
directory, so one rename makes it whole. **Chosen: (c).** The CLI's
`dossier snapshot` is unchanged; only the bind passes `True`.
`snapshot.json` is unchanged, so older code still reads it, and `draft
diff` never opens the extra directory (a test diffs against one).

**Label:** `webapp-bind-<YYYYMMDD-HHMMSS>-<4 hex>`, since
`_checked_slug` refuses a repeated label (`_versions.py:124`). One per
draft per conversation; binding it again reuses the first.

**A new draft** has no bytes to copy, and `build_dossier_snapshot`
refuses a missing draft (`_versions_commands.py:30`). The binding
records `new: true` and offers no rollback (Q2, decided (a)).

## F. The gate after every edit

**Options.**

- (a) **Harness tool events:** gate after each `result` that could have
  written the draft. A subagent's result reaches the parent's stream
  only after the parent's `result` (fact D1), and "could have written"
  repeats `decide`.
- (b) **File watching** with `watchfiles`: not in the `webapp` extra
  (`pyproject.toml:51-54`), events arrive mid-write, a thread per
  session.
- (c) **A digest at boundaries, plus a slow poll:** at each `result`,
  each approval request, each `turn_end`, and every 2 s while bound,
  `os.stat` the draft; if `mtime_ns` or size moved, hash it; if the
  SHA-256 differs from the last gated one, gate.

**Chosen: (c).** No new dependency; it catches a write by any route (a
file tool, a command, a once-approved shell line, a subagent, the
person's editor) and gates only changed bytes. A boundary names the
call before the change; the poll catches the rest, unattributed. A
subagent's tool result is a `result` boundary too: it arrives with
`agent_id`, and `parent_tool_use_id` naming the `Agent` call, after
the parent's turn has ended (D1), so its gate names the subagent's call.

`webapp/agent/draft_watch.py` (new) keeps one `DraftWatch` per
binding: the last gated digest, at most one gate in flight, and a
"check again" mark, so a burst of edits costs two gates. A missing file
is the state `absent`; when it appears it is gated.

**Running it.** `build_gate` (`citation_gate.py:267`) with
`write_scope=READ`, through a new `_executor.submit(fn, *args)` beside
\#1337's `call`, which needs a request the watch lacks. The verdict is
`gate_verdict` (`:326`); a refusal (exit 2, a vanished draft; exit 3,
an unreadable ledger) is a failure with its message. The server sets no
`CHITRAGUPTA_GATE_CALLER`, so `gate_liveness.observe`
(`gate_liveness.py:41`) notes a version no hook saw; the note travels in
the event.

**How a failure reaches the conversation.** A `gate` event (J). The
page shows a pass as one quiet line and a failure open, each unknown
citekey with its line, and the selector keeps a failing mark until a
later pass. **The model** learns of it as it does today: the project's
`PostToolUse` gate hook still runs for `Write` and `Edit` beside the
server's hook (#1335 M5; `.claude/settings.json:3-15`), and the skills
run `draft gate` before presenting. The page does not show the hook's
block beside the `gate` item: under #1335's start command the stream
carries only the write's successful tool result, and the block reaches
the model alone (D3). The session is **not** started with
`--include-hook-events`, which would carry the block in a
`hook_response` with no `tool_use_id` (owner, 2026-12-02): #1335's
start command stays as it is. The server injects nothing into the
conversation, which would put words before the model that the person
did not send. The failed item has **Send to the agent**, which fills
the prompt box with a fixed sentence and the report, as Ask agent does
(#1337), for the person to send. No new check becomes a gate.

## G. Rollback to the snapshot

`POST /api/agent/rollback {tab}` answers `404` with no session, and
`409` when nothing is bound, the binding is `new`, or the session is
busy: a turn runs, a card waits, or a background subagent runs. A
rollback under any of them would race the agent's next write. A
Claude Code subagent runs on after the parent's turn has ended (D1),
so "busy" includes it (owner, 2026-12-02): the adapter yields the
`tasks` of each `system` `background_tasks_changed` message as a
`Background(tasks)` item beside `Withdrawn` (#1335 S4), and the session
is busy while the last list is non-empty. #1340's equivalent is a
spawned agent's thread whose items have not completed; #1341 starts no
child (its Q3). On the core executor, `core/draft/dossier/_rollback.py` (new):

1. snapshots the current state with its dossier
   (`webapp-before-rollback-<...>`), so a rollback can be undone;
2. writes back the draft, each figure and each dossier file the bind
   snapshot holds, with `write_atomically` (`_atomic_write.py`), each
   target checked with `resolves_inside`;
3. returns what it restored, the new snapshot's name, and the files
   created since the bind, which it leaves. It deletes nothing.

It is not a CLI command and adds no tier-table row; like the bind
snapshot it runs only on a person's click. #1335's write-site census
register gains the category `person` for the two.

The watch then gates the restored draft, and a `rollback` event says
the agent has not been told, with **Tell the agent** filling the prompt
box. A stale whole-file `Write` cannot undo it: Claude Code refuses a
`Write` to a file changed since the model's last `Read`, and an `Edit`
applies to the restored bytes, its result telling the model the file
changed (D2).

## H. Subagents

- **The same check.** A Claude Code subagent's calls arrive on the same
  channel with an `agent_id` (HARNESS.md), and #1335 M8 measures the
  variable in a subagent's shell. One scope file per session gives the
  parent and its subagents one scope; no decision keys on `agent_id`.
- **The card** carries the subagent label (#1336 F) and the same
  answers, *for this draft* included: binding is a person's decision
  about the conversation, whichever call raised it.
- **The gate** sees a subagent's edits through the boundaries and the
  poll (F).
- **A skill's rule is not policy.** deep-research's "A subagent never
  writes it" (`deep-research/SKILL.md:59`) is not enforced; the scope
  confines every writer to the bound draft. Codex subagents were
  measured by #1340 S1 (CX7): their requests arrive on the same
  connection with their thread's id, and their shell carries the scope
  variable.

## I. A new draft: who picks its slug

**Options.** (a) The agent proposes it in its `dossier init` line, and
the person's *for this draft* on that card accepts it. (b) The person
types it into the selector. (c) The server makes one.

**Chosen: (a).** The skills already "Settle the slug with the user
before creating anything"
(`skills-common/references/genre-steps.md:97`), and the card shows the
exact path before anything is written. Under
`read`, `dossier init content/drafts/<slug>.md` asks with
`first_write`; *for this draft* binds a path that does not exist yet
(`new: true`), and `init` creates only missing files
(`_create.py:287`). (b) would put a free-text path in the top bar for
no gain; #1342's genre cards may still post a new path to the scope
route.

## J. Events, routes and the page

| Event change | Fields |
| --- | --- |
| `session` gains `binding` | `null`, or `draft`, `new`, `snapshot` (directory name or `null`), `gate` (`pass`, `fail`, `unchecked`) |
| `approval` gains `bind` | the path *for this draft* would bind, or `null` |
| new `gate` | `draft`, `trigger` (`call`, `poll`, `bind`, `rollback`), `call`, `verdict`, `ok`, `files` (#1275's `GateFile`), `problem`, `notes` |
| new `rollback` | `draft`, `restored_from`, `saved_as`, `restored`, `left` |

All are generated through #1276 (#1335 H). The four routes (the new
answer, scope, rollback, the list) are added with `add_api_route`, so
the census covers them.

**The page** (`frontend/src/`):

- `shell/DraftSelector.vue` drops `aria-disabled`; its menu is a
  shadcn-vue `DropdownMenu` radio group: "No draft: reading only", the
  listed drafts, and the bound draft if new. While bound it shows the
  gate mark and "Roll back…", which opens `RollbackDialog.vue`.
- `agent/ApprovalCard.vue` shows For this draft when offered, with
  `bind` in its accessible name. No answer is styled as primary, and
  focus stays on the card (#1336 G).
- `agent/reduce.ts` adds `gate` and `rollback` items, and a line when
  `session.scope` changes ("You let the agent write `<draft>`").
- `agent/GateItem.vue`; Send to the agent and Tell the agent fill
  `draftText` through #1337's prompt action. The `agent` store gains
  `bind()` and `rollBack()`, `api/agent.ts` the routes, `api/drafts.ts`
  the list.

## Harness facts to measure first

Already measured: a subagent's requests on the parent's channel with
`agent_id`; no channel answers by itself; OpenCode's `always` grants
`chitragupta *` (HARNESS.md, "Approval channels and per-call checks").
\#1335 measures the hook beside the project's gate hook (M5) and the
variable in a subagent's shell (M8).

Measured ahead of S3, on 2026-12-02, with the scripted stand-in model
against Claude Code 2.1.323, and recorded in that HARNESS.md section
("The draft scope's facts"); S3 does not measure them again:

| # | Fact | How |
| --- | --- | --- |
| D1 | Whether stream-json carries a subagent's `tool_result` (with `parent_tool_use_id`), and when | `Agent`, whose subagent `Edit`s the draft |
| D2 | Whether `Write` and `Edit` refuse a file changed on disk since the last `Read`, and what the model receives | the server rewrites the draft between a `Read` and a `Write` |
| D3 | What the stream shows when the project's gate hook blocks | an `Edit` adding a key absent from the sample ledger, `<citekey>` in the fixture |

D1 only decides attribution, since the poll gates either way. If D2
finds no refusal, Risks' stale-write case stands and the rollback item
says so. D3 decides whether the page shows the hook's block beside the
`gate` item.

**Measured on 2026-12-02**, in a copy of the sample project with its
real gate hook; the transcripts are in
`tests/fixtures/harness_payloads/claude_stream/`.

- **D1 holds.** A subagent's `tool_result` reaches the parent's stream
  with `agent_id` and `parent_tool_use_id` naming the `Agent` call, but
  only after the parent's `result`: `Agent` runs in the background, and
  its completion starts a turn of its own. F attributes a subagent's
  edit to its call.
- **D2: `Write` refuses, `Edit` does not.** A `Write` to a draft
  changed since the last `Read` gets an error result and writes
  nothing, whether the change came between turns (no card is shown) or
  while its card waited. An `Edit` applies to the bytes on disk and
  tells the model the file changed. Risks' stale-write case does not
  stand for the file tools, and G says so.
- **D3: the stream shows nothing.** Under #1335's start command the
  gate hook's block reaches only the model; the `Edit`'s tool result
  reads as a success. The page shows the server's `gate` item alone
  (F). With `--include-hook-events` a `hook_response` would carry the
  block, without a `tool_use_id`. **Decided (owner, 2026-12-02):** the
  session is not started with `--include-hook-events`, and the page
  does not show the hook's block.
- **D1's consequence for rollback.** A subagent's edits arrive after
  the parent's turn has ended, so "no turn runs" does not mean the
  draft is still. **Decided (owner, 2026-12-02):** rollback is also
  refused while a background subagent runs, read from
  `background_tasks_changed` (G).
- **D2 measured the file tools only.** A shell line that rewrites the
  whole draft from a stale copy after a rollback is not caught.
  **Decided (owner, 2026-12-02):** a known risk only, with no extra
  guard (Risks).

## Slices

One PR each, test-first per DEVELOPER-AGENTS.md, every local check run
and the docs each touches swept.

### S1. The policy: paths, `decide` and the guard

- **Scope and files:** A to C: `core/policy/draft_paths.py`,
  `binding.py` (new); `scope.py`, `decide.py`, `cards.py`, `guard.py`;
  `core/results.py`; APPROVAL-MODEL.md, "The scope guard" and "The
  draft scope's rows" (the paths; the read rule names the runtime
  folder).
- **Tests first:** B's and C's lists; `test_lightness.py` still finds
  no `config`.
- **Done:** "B4's rows for the bound draft run without a card and
  nothing else does …; the guard confines every write to the draft's
  paths, abbreviated flags included"; "An edit to another draft,
  `.bib`, `papers/`, the scope file or `.claude/` is refused or asks";
  "A sign-off asks with its card text every time, and no draft scope
  covers it"; `decide`'s half of "`corpus sync` and `enrich` are
  refused".

### S2. The core: bind snapshot, rollback, the list field

- **Scope and files:** `_versions.py` (`with_dossier`),
  `dossier/_rollback.py` (new), `dossier/__init__.py`
  (`DossierEntry.draft`); #1276's schema; the census register;
  `docs/DOSSIER.md:49` and `docs/DRAFT-ITERATION.md:250`.
- **Tests first:** the snapshot holds the dossier's top-level files,
  not `versions/` or a symlink, and a failure mid-copy leaves no
  version; `draft diff --against` it works; rollback restores draft,
  figures and dossier byte for byte, keeps the prior state, lists what
  it left, and refuses a target outside the draft's directory; `dossier
  list --json` carries `draft` for `.md` and `.tex`, `null` when
  missing.
- **Done:** the core half of "Binding takes a `dossier snapshot`; …
  rolling back restores the snapshot".

### S3. The server: binding, the watch, rollback

- **Scope and files:** D to H and J's events and routes:
  `webapp/agent/session.py`, `sessions.py` (the lock),
  `scope_files.py` (`write`), `draft_watch.py` (new), `routes.py`,
  `events.py`; `claude.py` and `_claude_messages.py` (`Background`,
  G); `tests/webapp/agent/fake_claude.py` (a background subagent);
  `webapp/_executor.py` (`submit`); `webapp/drafts.py`;
  `webapp/_launch.py` and `serve.py` (`open.html` moves to the private
  runtime directory, B); `docs/SECURITY.md`, "Local webapp";
  APPROVAL-MODEL.md's status line; the tier table's row 97, whose
  "Writes" cell names the new place.
- **Tests first**, with `httpx.AsyncClient` and the fake Claude Code on
  a copy of the sample project:
  - *for this draft* snapshots before the call runs, rewrites the
    scope, answers the call, and the next prompt reaches the same
    process and session id;
  - the selector binds, moves and unbinds; another tab gets `409`, a
    bad path `422`; pending cards stay;
  - New conversation, a closed tab and shutdown release the lock and
    return to `read`; D's three agent calls leave the scope unchanged;
  - an out-of-scope call asks, and *deny* leaves the tree unchanged;
  - an `Edit`, a `draft references`, a once-approved `sed -i` and a
    subagent's edit each give one `gate` event; five quick edits give
    at most two; a failing draft sets `binding.gate` to `fail`;
  - rollback restores, and refuses during a turn, with a card pending,
    while the fake's background subagent runs (a non-empty
    `background_tasks_changed`, then an empty one lets it through) and
    for a new binding;
  - every runtime file is written in the per-user runtime folder
    (`0700`, each file `0600` on POSIX), never under `content/`;
    `open.html` is gone after shutdown; a second start still finds a
    running server;
  - `tests/webapp/agent/test_no_always.py` walks
    `chitragupta/webapp/agent/` with `ast` and fails on the string
    `"always"`, so no adapter, #1341's included, can send it;
  - **the two parity scenarios moved from #1340** (owner, 2026-12-02,
    [plans/1340-codex-adapter.md](1340-codex-adapter.md), S4), each run
    through `tests/webapp/agent/test_one_shape.py` with `fake_claude.py`
    and then `fake_codex.py`, the two event streams equal under that
    test's masks: "a *for this draft* bind from a write", and "a bound
    draft's patch gives one `gate` event".
  - **Built on 2026-12-02, after #1340 merged** (no version bump):
    *for this draft* reaches Codex as `accept` through the same
    `answer(request, True)` as Claude Code's `allow`; `decide_all`
    joins `bind` only when every asking call shares it and every call
    in the request is allowed under it, so the binding a person grants
    covers the whole patch. `_codex_children.py` turns a spawned
    agent's thread, from its spawn or `turn/started` to its
    `turn/completed` or a status other than `active`, into the same
    `Background` item, and a lost process ends them. The parity
    scenarios compare the gate events apart from the rest, since a gate
    runs on the executor and can land either side of `turn_end`, and
    compare each gate's files relative to the root. `test_no_always.py`
    took the four Codex strings from `test_codex_messages.py`. The
    action, layout and decision types moved to `core/policy/actions.py`
    to keep `decide.py` under C2.
- **Done:** "Only a person's card answer or draft-selector choice binds
  a draft …"; "Binding a draft keeps the same agent session …"; "A
  command or path outside the scope produces an approval card; refusing
  it leaves nothing written"; the server half of the snapshot and gate
  item; "The server never sends OpenCode's `always` reply"; "Harness
  facts relied on are recorded in `docs/HARNESS.md`", met for D1 to D3
  before S3 began.
- **Security review finding after merge (2026-12-03), fixed test-first
  on #1341's branch, since this plan's session had ended:**
  - **[MEDIUM] *For this draft* could run a call that wrote beyond the
    draft it named.** `_named` offered the bind on the row's first word
    alone, and the answer also wrote a one-shot entry for the exact
    command, so a call naming draft A and also writing draft B, `papers/`,
    `--output-dir ../x` or through an abbreviated write option ran once
    under the new binding with the guard waived. Now a *for this draft*
    answer never writes a one-shot entry: it binds, and the guard judges
    the call under the new draft scope through `binding.unbound` and the
    write rows. And `decide` offers the bind only when the call, judged
    under the candidate draft, is listed with no write flag outside it,
    and every word after the draft keeps to its paths
    (`binding.words_kept`, failing closed: a word is held as a path
    unless it is an option's name, or a value without a path character
    after an option that names no write argument). Otherwise the card
    is the ordinary one, with no *for this draft*. The bind and gate
    parity scenarios run with all three fakes.

### S4. The page (closes #1339)

- **Scope and files:** J's page items, the `DropdownMenu` copy, the
  smoke test's fake-agent scenarios (a card bind, a selector bind, a
  gate failure, a rollback).
- **Tests first:** the selector's items for `read`, a bound draft and a
  new one; a choice posts once and shows the `409` and `422` text; For
  this draft only when offered, naming the path; the reducer for the
  new kinds and a scope change; Send to the agent and Tell the agent
  fill the box and send nothing; the dialog disabled during a turn;
  `axe` with the menu and the dialog open; the bundle measured.
- **Done:** "its failure shows in the conversation"; the page half of
  the rest, checked item by item in the PR body.

## Versioning

Every slice is a PATCH, S4 included. The single MINOR, the release and
the unhiding of `chitragupta webapp` go on the PR that closes #1261.
The payload changes are additive: `DossierEntry.draft`, the events'
new fields and kinds.

## Risks, and what the plan rules out

**Boundaries.**

- `core/policy/` imports the standard library and `core/refusals.py`
  only; `draft_paths.py` repeats the mirror rule as arithmetic, pinned
  by a test (`tests/test_import_direction_scan.py`; the lightness
  test).
- `_rollback.py` and the snapshot change stay in `core/draft/dossier/`,
  importing neither `webapp/` nor `cli/`; the server reaches them
  through the executor.
- The page computes nothing from the domain: it lists the payload's
  drafts, shows `core/`'s card text, and composes a prompt as Ask agent
  does.
- C1 and C2 hold for every new module (`docs/CODE-STANDARDS.md`).
- No new gate; no citekey is read or written except by `draft gate`
  and `apply-renames` as they are. Fixtures use the sample project's
  keys, and `<citekey>` where a missing one is needed.

**Ruled out:** a route, event or tool call by which the agent changes
the scope file; a grant past the conversation; a card answered because
the scope widened; text injected on the person's behalf; deletion in a
rollback; a CLI verb for rollback; `figure sync` with no path under
`draft:`; `watchfiles`; OpenCode's `always`.

**Risks.**

- **Misleading prose in the bound draft** (APPROVAL-MODEL.md, "What a
  malicious passage can still do"): the gate catches only a fabricated
  citekey; the snapshot makes damage undoable, not visible.
- **The shared figures directory.** Under `draft:a.md` the agent may
  edit a sibling draft's figure, and `a`'s rollback leaves it; the
  sibling's own snapshots still hold it. The narrower rule (a figure
  the bound draft names, or a new one) costs a draft read in the guard.
- **A changed working directory.** Claude Code's `Bash` keeps a `cd`,
  so `draft render x.md` from `content/drafts/` does not match in
  `decide` and asks. The guard resolves from the real directory, so the
  failure is a card, never a wider write.
- **A stale whole-file write after a rollback** by a shell line:
  `Write` refuses a stale file (D2), but no check covers a command
  that rewrites the draft. The `before-rollback` snapshot lets the
  person redo it. A known risk only, with no extra guard (owner,
  2026-12-02).
- **A terminal session on the same draft** is outside the lock; the
  gate and the snapshot are the remedy.
- **Approval fatigue on For this draft.** One click widens the scope
  for the conversation; the card says so, no button is the default,
  and No draft undoes it.

## Coverage

Python stays at 100% line and branch: `tests/core/policy/` carries the
paths, `decide`'s draft rules, the binding table and the guard;
`tests/core/draft/dossier/` the snapshot and rollback;
`tests/webapp/agent/` the binding, the lock, the watch (with an
injected clock and `stat`), the routes and the `always` scan, on the
fake Claude Code on every CI leg. vitest stays at 100% line, branch,
function and statement per file: the reducer and the store carry the
branches, component tests the selector, the card's button, the gate
item and the dialog. The smoke test counts toward neither bar.

## Questions for the owner

Both were answered by the owner on 2026-12-01, and B, E and S3 apply
the answers.

### Q1. The bearer token is readable as a read inside `content/`

`open.html`, with the token, lived in `content/.webapp/`
(`_launch.py:31`, `:51`; tier-table row 97). APPROVAL-MODEL.md allowed
reads inside `content/`, so the agent could read it without a card,
and a program the person allows once could then post to the scope or
the approval route. The read rule conflicted with "no route lets the
agent change the scope file".

- **(a)** `decide` treats `content/.webapp/` as the scope directory:
  any read, write or line naming it is *deny* (B, rule 1), and
  APPROVAL-MODEL.md's read rule names the exception.
- **(b)** Also move `open.html` into #1335's private temporary
  directory, so the token is never in the project tree. `server.json`
  and the lock, which hold no secret, stay.
- **(c)** Both.

**Decided (owner, 2026-12-01): (c), both.** `decide` refuses any read,
write or command line naming `content/.webapp/` (B, rule 1; S1). And
`open.html`, the webapp's one runtime file that holds the token, moves
out of the project tree into a private per-user runtime directory,
`0700` with its files `0600`: #1335's `tempfile.mkdtemp` directory in
the operating system's temporary directory (B; S3).

**Revised (owner, 2026-12-02/03):** every runtime file, not only
`open.html`, leaves `content/.webapp/` for the per-user folder
`~/.local/state/chitragupta/<hash>/` (`$XDG_STATE_HOME` when set), and
rule 1 denies that folder, and any project's beside it, in place of
`content/.webapp/` (B). Nothing private stays under `content/`.

### Q2. Rollback for a draft that did not exist at the bind

No snapshot can be taken of a missing file (E), so a new draft has
nothing to return to.

- **(a)** No rollback for it; the page says so, and the draft's own
  `mark-revision` snapshots are its history.
- **(b)** **Discard**: delete the draft, its dossier and the figures
  created since the bind, after a confirmation.

**Decided (owner, 2026-12-01): (a).** No rollback for a draft that did
not exist at the bind; the page says so, and the draft's own
`mark-revision` snapshots are its history. "Binding takes a `dossier
snapshot`" holds for every draft that exists when bound.
