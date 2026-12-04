# WA-5: pipeline writers from the webapp, through a job runner (#1271)

Status: **approved by the owner on 2026-12-04, after a refresh against
`main` at `649bcac54` (8.1.0). One PR and one MINOR release for the
whole of #1271: 8.4.0, once `main` reached 8.2.0 (#1410) and then
8.3.0 (#1411) while the branch was built (item 32).**

**Outcome: built by the PR for #1271.** Sync and enrich run from the
status bar as a child the server owns, stream their JSON Lines, stop on
Stop and with the server, and refuse a terminal writer and each other
through the CLI's own lock. What changed on the way is items 18 to 36;
the facts measured are under "Facts measured, 2026-12-04".

## Refresh of 2026-12-04: what shipped differently

WA-1 (#1261), WA-3 (#1269) and WA-4 (#1270) landed after this plan was
written, and #1406 moved the terminal policy into the core. Where what
shipped differs from what the sections below assumed, this list holds,
and the sections are read through it.

1. **One PR for the whole issue.** The owner's rule of 2026-12-02 ("one
   per issue") replaces "one PR each" in Slices and Versioning, as it
   did for #1270 (its refresh, item 1). S1 to S4 become commits on one
   branch, `wa-1271`, and the full suite and vitest pass after each
   slice. The PR carries the issue's one MINOR, the next above `main`
   when it opens (8.2.0 while `main` is 8.1.0); no slice takes a PATCH
   of its own. The tag waits for the owner's say-so.
2. **The JSON Lines and their types exist.** `corpus sync --json` and
   `enrich --json` print through `cli/_run.run_lines`: a `start` line,
   each event, then one terminal line (`result`, `refusal`,
   `interrupted` or `error`). `scripts/gen_schemas.py` writes
   `assets/schemas/corpus/sync.schema.json` (`SyncLine`) and
   `assets/schemas/enrich.schema.json` (`EnrichLine`), and the page's
   codegen makes `@/api/generated/corpus/sync` and
   `@/api/generated/enrich`, each a type and an Ajv validator. The two
   unions share the kind `progress` with two shapes (a sync document's
   `done`/`total`/`citekey`, an enrich stage's `stage`/`item`), so the
   page validates each line with its own job's verb's validator, never
   one merged union.
3. **The runner's own events are a third union.** `_jobs_events.py`
   holds `JobState` and the four runner kinds (`job`, `gap`, `output`,
   `closed`) as `TypedDict`s; `gen_schemas` writes them as
   `assets/schemas/webapp/job-event.schema.json`, and `GET
   /api/jobs/current`'s `{"job": ...}` as `api/job.schema.json`. A test
   keeps the runner's kinds out of both command unions.
4. **The status bar is #1342's, with a slot for the job.**
   `frontend/src/shell/StatusBar.vue` draws Sync as an
   `UnavailableButton` and already holds an empty `<span
   data-job-slot />` at its end; `stores/status.ts` reads the ledger
   summary and the drift, and `refresh()` reads both again. S3 adds a
   `sync` entry to `actions/actions.ts` (`where: ["status-bar"]`,
   `ready: true`) and draws it with `ActionButton`, so the element is
   the one every other ready write uses. The actions table has no `run`
   field (#1270 refresh, item 12): the status bar opens the sheet on the
   button's `run` event, and `jobs/JobStatus.vue` fills the slot.
5. **The stores that refresh.** `ledgerEpoch` is watched by the
   `status` store (`refresh()`), the `landing` store (`load()`) and the
   `corpus` store (`load()`), each only once it has loaded; the
   `paper` store drops its cached papers so the next open reads again.
   A store that never loaded stays idle.
6. **The core executor is not touched.** `_executor.py` is the one
   `chitragupta-core` thread #1270 split into `begin` and `submit`. The
   runner starts the child with `asyncio.create_subprocess_exec` on the
   event loop and calls no core function, as A says, so no read queues
   behind a job.
7. **The SSE pieces are #1335's.** `agent/routes.py` holds
   `KEEPALIVE` (15 s), `KEEPALIVE_COMMENT` and `EventStream`, whose
   `closed` callback runs however the response ends; the job stream
   uses all three. Its encoder is its own (`_jobs_buffer.py`), since a
   relayed line is sent as the child wrote it, in UTF-8, where
   `agent/events.encode` re-serialises to ASCII. A relayed line holding
   a bare carriage return, which would split an SSE field, is sent as
   an `output` event instead.
8. **The server's stop hook exists.** `_server.make_server` returns the
   `uvicorn.Server` subclass whose `shutdown` awaits every
   `on_stopping` callback together, bounded by `STOPPING_BOUND` (20 s),
   before uvicorn's own shutdown, which then gives open connections
   `CONNECTIONS_BOUND` (5 s). `serve._serve_agent` passes
   `[sessions.stop_all]` and calls `sessions.kill_all()` in its
   `finally`. S1 adds the runner's `stop_all` to that list and its
   `kill_all` to that `finally`, beside the sessions'. E's escalation
   (10 s then 5 s) fits inside the 20 s bound. J2, uvicorn holding
   shutdown while a stream is open, is already measured and tested
   there (`test_the_server_stops_within_its_bounds_when_nothing_ends_an_open_stream`),
   so S1 measures only that a job stream ends at the hook.
9. **The lock is unchanged.** `runlock.pipeline_lock` (`runlock.py:124`)
   raises `AlreadyRunning`, a `WriterBusy` (`reason: writer_busy`, exit
   2); `build_sync` takes it at `core/corpus/sync.py:142` and
   `build_enrich` inside `core/corpus/enrich/run.py`'s `build_enrich`.
   C's choice (c) stands.
10. **The always-denied list is in the core, and #1406 kept it there.**
    `decide.py`'s `DENIED_VERBS` and `DENIED_PAIRS`, and
    `Row.always_denied` (tier 3 and X, `rows.py`), are checked in
    `_refused`, before any scope is read, so they hold under `read`, a
    draft scope and #1406's terminal scope alike. `tests/core/policy/test_decide.py`
    already denies the spellings F lists; `test_decide_tier3.py` adds
    F's per-row table, the held grant (a grant is consulted only on an
    *ask*, and these never ask) and the terminal scope.
    `test_guard.py` already refuses tier 3 despite a one-shot entry; the
    new test adds F's real run on a sample copy.
11. **`confined` is `_paths.confined(value, field, PROJECT)`**, with
    `PROJECT` a module-level `Area` (#1270 refresh, item 3), not
    `Area.PROJECT`. Its `OutsideProject` is `403`; `Conflict` is `409`;
    both through `_app.refused`'s `RouteRefusal` body.
12. **An unconfirmed flag is FastAPI's `422` list.** `SyncBody`'s model
    validator raises a `ValueError`, which FastAPI answers with its
    list-shaped `detail` naming `body` (#1270 refresh, item 8); the
    page's `detailOf` already shows it.
13. **The job routes' place in the registers.** The two `GET` routes go
    in `test_read_views.py`'s `NO_VIEW` with their reasons (the server's
    own job state and its stream, which no CLI leaf prints). The two
    `POST` starts are not `WriteRoute`s, so `test_write_views.py` and
    `test_tier2_routes.py` do not count them; a tier-3 test reads rows 1
    to 3 from `SyncBody`'s fields through `rows.matching`, the census
    #1273 will use.
14. **The argv-against-parser test lives in `tests/feature-parity/`.**
    `tests/test_import_direction_scan.py` forbids `tests/webapp/` from
    importing `cli/`, so the test that parses `command_for(body)` with
    the CLI's own parsers sits beside the other parity tests, which may
    import both.
15. **Windows coverage.** `pragma: no cover-windows` excludes a line on
    the Windows leg only, and the Linux leg measures every line. So
    `WindowsGroup` and the `SIGBREAK` branches are covered on every leg
    by fakes, as B says, and the real-platform tests are proofs on top.
    The real tests are written to run on both legs where they can: the
    fake pipeline child uses the real `run_lines` and the real
    `interrupt_guard` around a real process pool, so on Windows the
    in-process `stop_all` test sends a real `CTRL_BREAK_EVENT` and runs
    a real `taskkill /T /F` (W1 to W3).
16. **No CHANGELOG file.** As #1270 found (its item 27), release notes
    go in the GitHub Release body; S4's CHANGELOG entry is the PR body's
    change list and the `## Commit message` fence.
17. **Browser facts are measured with Puppeteer.** Playwright is not
    installed on this host; the e2e harness drives Chrome for Testing
    and Firefox through `puppeteer-core`, as #1270 did (its item 25).

18. **S1 and S2 are one commit.** The enrich route shares every piece
    of the runner and of `_routes/jobs.py`, so the two slices landed
    together, each with its tests; S3 and S4 are commits of their own.
19. **The runner waits on the child's return code, not `Process.wait()`.**
    On Python 3.13 `wait()` also waits for the pipes, which a process
    the child left behind holds (measured: 5 s for a 5 s grandchild).
    The runner polls the return code, gives the relay `DRAIN` (5 s) to
    finish reading, then lets the pipes go.
20. **Cancel says `cancelling` at once.** The state changes, and is
    announced, when the escalation starts, so the `202` already says
    it. The kill step waits no grace; `stop_all` awaits the job's end,
    bounded by `STOPPING_BOUND`.
21. **Every stdout line is numbered, `output` included, and a child
    cannot forge a runner event.** A JSON line whose kind is the
    runner's own (`job`, `gap`, `output`, `closed`) is relayed as
    `output`, as is one holding a bare carriage return; a blank line
    is dropped.
22. **`gap` counts the general lines dropped.** A dropped per-document
    line is not missed, since a later one replaces it.
23. **The scripted child is `tests/fake_pipeline.py`.** It imports
    `cli/_run.run_lines`, which `tests/webapp/` may not, so it sits at
    the top of `tests/`. It runs the real `run_lines` and the real
    `interrupt_guard` around a real process pool, so the `SIGBREAK`
    paths and the pool's stop run for real on both CI legs.
24. **The page's stage list is a constant pinned by a test.** No schema
    carries the stage names as values the page can read, so
    `jobs/options.ts` holds them and
    `tests/webapp/jobs/test_jobs_page_pins.py` fails when they part from
    `STAGE_ORDER`.
25. **A serial sync prints no progress line.** With one parse worker,
    the default, sync prints no `parsing` or `progress` line, only one
    `parsed` line a document; the status bar then counts those lines
    ("Syncing: 3 parsed"). The progress bar is the pool's.
26. **The jobs store refreshes the reads.** When a job ends it asks the
    `status`, `landing` and `corpus` stores again, each only if it had
    loaded, and the `paper` store reads the shown paper again and drops
    the rest; `ledgerEpoch` counts the ends. Calls, not watches: one
    place, and each store keeps its own guard.
27. **The page reads `/api/jobs/current` once.** The status bar mounts
    again at each width and on some screens; a second read would cut
    the stream it holds.
28. **`Esc` in a dialog's form field is the dialog's.** The shell's
    `Esc` chain took a key pressed in any `INPUT`, a sheet's checkbox
    included, to leave the text box, so the sheet never closed.
    `useSearchKeys` now leaves `Esc` to any dialog that holds the focus.
29. **A refused start finds the running job.** The `409` body is the
    core's `conflict` refusal, so the page reads the reason, not the
    status, and attaches to the job it names.
30. **The end-to-end test needs a running job to look at.** It runs
    with two parse workers and a slow stand-in `pdftotext` (the
    harness's new `slow` option), and reads the started command back
    from `/api/jobs/current`, since Firefox's WebDriver BiDi gives
    Puppeteer no request body.
31. **`--target` is always sent.** The start line's `command` prints
    only options away from their defaults, so it reads as the CLI's.
32. **The MINOR is 8.4.0.** `main` reached 8.2.0 (#1410) and then
    8.3.0 (#1411) while this was built, so the branch merged each and
    takes the next MINOR.
33. **`scripts/gen_schemas.py` was at the 250-line ceiling.** Importing
    `replies` as a module, not four names, makes room for the two new
    roots; a split the change forced, of an import only.
34. **The start line names the command at once.** The job's state
    carries it only from its next `job` event, so the page takes it
    from the start line.

35. **`write_line` holds SIGINT off while it writes.** CI's Linux leg
    (Python 3.14) once ended a stopped pool job `stopped` with exit 130
    and no `interrupted` line. A SIGINT landing inside a JSON line's
    write ran the pools' guard with stdout's buffer locked; its own
    line then failed as a reentrant write, and `os._exit(130)` followed.
    A child writing lines in a loop lost its last line on 100 of 100
    stops before the fix and on none after. `cli/_run.write_line` now
    blocks SIGINT for the write where `pthread_sigmask` exists; on
    Windows no write is interrupted, so Ctrl-Break meets no such window.

36. **On Windows, Ctrl-Break waits for the call under way.** CI's
    Windows leg showed it: Python runs the `SIGBREAK` handler only when
    the main thread next runs bytecode, and unlike Ctrl-C the break
    does not wake a `time.sleep` or a wait on a child. A job in the
    parse pool stops at once (its workers end, which wakes the main
    thread); a serial run stops when its current call returns, so a
    call longer than the 10 s grace meets `taskkill` and ends `stopped`.
    The scripted child's waits became short sleeps in a loop (`spin`),
    as the CLI's are between documents.

The line numbers in sections A to G were checked on 2026-12-01. Of
them, only the ones the items above name were checked again on
2026-12-04.

## Facts measured, 2026-12-04

On this host (Linux, Python 3.13.5), with the sample project's five
papers and a stand-in `pdftotext`; the Windows facts on CI's Windows
leg, whose tests are named.

| # | Fact | Measured |
| --- | --- | --- |
| J1 | group interrupt to exit, `interrupted` and 130 | sync in the pool 0.004 s; sync serial, inside a document 0.016 s; sync before any parse 0.011 s; enrich 3 s into `docling`, `embed` and `bertopic` 0.70, 0.63 and 0.60 s. All far inside the 10 s grace, which stays |
| J2 | the server's stop with a job stream open | `SIGINT` to `chitragupta webapp` with a sync streaming: exit in 0.36 s, child gone; `test_sigint_to_the_webapp_stops_a_real_sync_and_leaves_no_process` and, in process, `test_stopping_the_real_server_stops_the_job_and_every_worker` |
| W1 | Ctrl-Break to a new process group on Windows | holds in the pool: `test_cancel_interrupts_the_whole_group_which_ends_interrupted_with_130` passes on CI's Windows leg, `interrupted`, 130 and no worker left. Outside it, the break waits for the call under way (item 36): with a 60 s `time.sleep` the 0.5 s test grace ran out; with short sleeps it stops at once |
| W2 | `taskkill /T /F` ends the tree, the lock free at once | holds: `test_kill_all_kills_the_whole_group_at_once` and `test_a_child_that_outlasts_a_step_meets_the_next` pass on the Windows leg |
| W3 | `create_subprocess_exec` on the loop the real server runs | holds: `test_stopping_the_real_server_stops_the_job_and_every_worker` passes on the Windows leg, through real uvicorn |
| K1 | child's exit after the server is killed | 5.0 s serially with 5 s documents (its next line); 15.0 s in a two-worker pool (its next line, then the documents in flight). Recorded, as E says |
| L1 | the longest result line | not measured: the owner's corpus is not on this host. The sample's is under 2 KiB; a result line grows by one citekey per timed-out or low-quality paper, so 16 MiB holds several hundred thousand |

Written on branch `1335-harness-approval-facts` (`6c249e551`, whose
code matches `origin/main` at `0a9139079`, 7.5.2). It is the eleventh
of thirteen plans written in sequence. It builds on
[plans/1269-tier-table.md](1269-tier-table.md) (its four tier-3 rows
are this issue's scope),
[plans/1270-regenerable-outputs.md](1270-regenerable-outputs.md) (the
`webapp/_routes/` layout, body conventions, path confinement and `409`),
[plans/1275-structured-results.md](1275-structured-results.md), section
E (the JSON Lines this runner relays),
[plans/1335-agent-session.md](1335-agent-session.md) (`decide`, the
guard, sessions, the stream encoding and shutdown),
[plans/1336-shell-agent-pane.md](1336-shell-agent-pane.md) (the stores,
`lib/sse.ts`, `request()`, the reconnect schedule, `Sheet` and
`Dialog`), [plans/1342-landing-explorer.md](1342-landing-explorer.md)
(the status bar on every screen and its disabled Sync) and
[plans/1343-steps-rail-subway.md](1343-steps-rail-subway.md) (the
actions table and its `ready` flag). None is redefined.

**Written for** whoever implements #1271, one PR at a time, and for
the owner, whose answer of 2026-12-01 to the one question is recorded
at the end.

**Assumed:**

- \#1261 and #1270 are closed as their plans describe; #1269's routes
  exist. #1275 is merged through P9, so `corpus sync --json` and
  `enrich --json` print JSON Lines (1275 E), and #1276 generates a
  schema, a TypeScript type and a validator for every event kind.
- The questions of earlier plans that matter here are decided (owner,
  2026-12-01):
  - **#1339 Q1 (c):** the webapp's runtime files, the bearer token
    among them, leave the project tree for a per-user folder that
    `decide` denies, so the agent cannot read the token the job routes
    need.
  - **#1335 Q2 (a):** the agent's reply streams on the tab's one
    session stream; the job stream is the tab's second and last (1262
    plan, "Streaming").
  - **#1271 Q1, this plan's:** a job's progress shows in #1342's status
    bar, on every screen; there is no top-bar job chip (G).

**Not covered here:** the in-process routes (#1269, #1270, #1272);
`init`, `install` and `webapp` (tier X, #1273); scheduling a sync
(cron stays the documented way); detecting a sync run from a terminal
before the page starts one (C explains why not); the census of routes
against rows (#1273).

## Intent

A person who has added papers to the `.bib` brings the corpus up to
date from the page: they start `corpus sync` or `enrich`, watch typed
progress, may stop it, and see the CLI's own result or refusal. The
work runs in a child process the server starts and owns; the server
keeps only bookkeeping. One job runs at a time, a terminal writer and a
webapp writer refuse each other through the existing lock, a closed tab
loses nothing, and a stopped server leaves no process behind. The agent
can never start either command.

## Decisions this plan builds on

Recorded in the issues and not reopened here.

1. **Tier 3 is `corpus sync`, `--reparse`, `--remove-stale` and
   `enrich`**: rows 1, 2, 3 and 86, run as a subprocess; every other
   route calls the core in-process (tier table A, B, decision 2).
2. **The runner is `chitragupta/webapp/_jobs.py`**: a `POST` starts
   `python -m chitragupta.corpus sync --json` or `enrich --json` with
   arguments built from a validated form, never free text; a `GET`
   streams in the SSE wire format, read with `fetch`; a second `POST`
   cancels with `SIGINT` (#1271; 1262 plan, "Streaming").
3. **Progress is the commands' JSON Lines**, one SSE event per line,
   never parsed log text; the page validates with #1276's validators
   (#1271; 1275 E1 to E5).
4. **The server holds bookkeeping only**: process ID, state, exit code,
   a bounded buffer of recent events. The work, the writer lock and the
   model memory live in the child (#1271).
5. **The job stops when the server stops**: `SIGINT`, a bounded grace,
   `SIGTERM`; the child has its own process group; Windows gets its own
   path, set out here (#1271; owner in #1274's comment, 2026-11-28).
6. **At most one job per server**; a held writer lock shows the CLI's
   own exit-2 refusal, and the read views keep working (#1271).
7. **Destructive options are confirmed on the page**, and a test proves
   the option is never sent without it (#1271; tier table A).
8. **The agent can never run them**: always-denied, whatever is
   answered (APPROVAL-MODEL.md, "The always-denied list"; tier table
   G4).
9. **When a job ends, the read views refresh** (#1271).
10. **One MINOR for this issue, on its last PR**; every earlier PR is a
    PATCH (owner, 2026-12-01).

## A. Modules

| Path | Holds |
| --- | --- |
| `chitragupta/webapp/_jobs.py` | `Job`, the one-slot `JobRunner`: start, relay, cancel, stop all; the state the routes return |
| `webapp/_jobs_process.py` | `PosixGroup` and `WindowsGroup`: spawn arguments, interrupt, terminate, kill (E) |
| `webapp/_jobs_buffer.py` | the bounded replay buffer and the SSE encoder for job events (D) |
| `webapp/_jobs_events.py` | the runner's own event `TypedDict`s, a #1276 root |
| `webapp/_routes/jobs.py` | the four routes and their bodies (B) |
| `frontend/src/api/jobs.ts` | the routes, typed with the generated types |
| `frontend/src/jobs/reduce.ts`, `jobs/options.ts` | pure: events to a view; a form to a body |
| `frontend/src/stores/jobs.ts` | the current job, its stream, `ledgerEpoch` |
| `frontend/src/jobs/*.vue` | the sheet, the two forms, the confirmation, progress, result (G) |

The three siblings keep `_jobs.py`, the issue's name, under C2's 250
lines (`docs/CODE-STANDARDS.md`).

**The runner runs on the event loop, not the core executor.** It calls
no core function in-process: it starts a process with
`asyncio.create_subprocess_exec` and reads two pipes. #1269's single
executor thread is never held by a job, so the read routes queue
behind nothing a job does.

## B. Routes and bodies

Each is added with `add_api_route`, as `/api/status` is
(`webapp/_app.py:23`), so the route census proves each refuses a
request without the token. Paths follow #1270's rule: the CLI's layer
and verb.

| Route | Body or query | Answer |
| --- | --- | --- |
| `POST /api/corpus/sync` | `SyncBody` | `202` and the job's state; `409` a job runs; `422` a bad or unconfirmed body |
| `POST /api/enrich` | `EnrichBody` | as above; `403` `for_draft` outside the project |
| `GET /api/jobs/current` | none | `{"job": <state> or null}`: the running job, else the last one that ended in this server |
| `GET /api/jobs/{id}/events` | `after` (integer, default 0) | the SSE stream (D); `404` unknown id |
| `POST /api/jobs/{id}/cancel` | none | `202` and the state; `200` when already ended; `404` unknown id |

**One route for the three sync rows.** #1270 gave each row its own
path so that no write selector reached the browser without a decision.
Here the selector is the decision: tier 3's rule is "destructive
options confirmed", and `--reparse` and `--remove-stale` combine in the
CLI (`cli/corpus/sync.py:137-148`), which three paths could not
express. The route maps to rows 1 to 3 by its body; #1273's census
reads that from `SyncBody`'s field names.

**Bodies** use the builder's parameter names, `extra="forbid"`, as
\#1270 does:

- `SyncBody`: `reparse: bool = False`, `remove_stale: bool = False`,
  `confirmed: list[Literal["reparse", "remove_stale"]] = []` (unique).
  A model validator refuses a true flag whose name is not in
  `confirmed` (`422`, before anything starts).
- `EnrichBody`: `stages: list[Literal[*STAGE_ORDER]] | None` (one to
  seven, unique, from `core/corpus/enrich/run.py:26-34`, never copied),
  `for_draft: str | None` (1 to 512 characters), `target:
  Literal["host", "docker"] = "host"` (`cli/enrich.py:64-69`).
  Importing `run.py` for `STAGE_ORDER` costs 0.11 s and loads none of
  torch, chromadb, docling or numpy (measured in this checkout), so the
  route imports it directly.

**The command line**, built by `_jobs.command_for(body)`:

```text
<sys.executable> -P -m chitragupta.corpus sync --json [--reparse] [--remove-stale]
<sys.executable> -P -m chitragupta.enrich --json [--stages=a,b] [--for-draft=<path>] [--target=host]
```

- A list passed to `exec`, never a shell. A value is joined to its
  flag with `=`, so a path that starts with `-` cannot be read as an
  option.
- `for_draft` goes through #1270's `confined(value, "for_draft",
  Area.PROJECT)` (1270 B); outside the project is `OutsideProject`,
  `403`. A draft inside the project but not under `content/` reaches
  the core, which refuses it as the CLI does.
- **The same package the server runs.** `-P` (Python 3.11 and later;
  the floor is 3.12, `pyproject.toml:13`) keeps the working directory
  off `sys.path`, and `PYTHONPATH` gains the directory holding the
  server's own `chitragupta` package first. A checkout in the working
  directory cannot shadow an installed server, or the reverse.
- **Working directory and environment.** The child runs in the
  server's working directory, so a path #1270's `confined` expressed
  relative to it means the same in the child. Its environment is the
  server's, plus `CHITRAGUPTA_PROJECT=<config.PROJECT_ROOT>`, so the
  child's root is the server's whatever discovery would find
  (`core/config.py:52-86`).
- **Nothing is removed from the environment.** `webapp/serve.py:27`
  refuses to start under `CHITRAGUPTA_WRITE_SCOPE_FILE` (#1335 D, entry
  sites), so the server never holds it; were it ever planted, the
  child's guard refuses (`refuse_always`), and S1 tests that refusal.

**Tests that the form is the CLI's.** For every body in a generated
set, a test parses `command_for(body)[3:]` with the CLI's own parser
(the test may import `cli/`; the route may not, per #1270's scan) and
compares the namespace with the body. A flag added to the CLI and not
to the body fails a second test that walks the parser's options.

## C. One job, and the lock

**In the server.** `JobRunner` has one slot. `start` while the slot
holds a job not yet ended raises `Conflict` ("A sync or enrich is
already running in this webapp."), which #1337's handler returns as
`409`; the page then attaches to `GET /api/jobs/current`. Only the
event loop touches the slot, so it needs no lock, as #1270's in-flight
set does not. A second webapp in the same project is already refused
by `serve.py`'s own lock (`serve.py:49-56`).

**Across processes, the CLI's lock.** The child takes
`runlock.pipeline_lock()` itself, inside `build_sync` or `build_enrich`
(`core/corpus/sync.py:124`; `enrich/run.py:67-76`). The server never
takes or probes it:

- When a terminal run holds it, the child prints `start`, then the
  `refusal` line with `reason: writer_busy`, and exits 2 (1275 E1;
  `runlock.py:41`, `refusals.py:58-61`). The page shows that refusal's
  message, which names the holder's pid, host and start time
  (`runlock.py:64-87`). Nothing else changes: read routes keep working,
  since a reader waits at most 5 s on a commit (`ledger.py:154`).
- When the webapp's child holds it, a terminal `corpus sync` gets the
  same exit 2, because it is the same lock. Two writers can never both
  hold it (`runlock.py:125-147`).

Options considered for knowing in advance: (a) the server takes the
lock for a moment to see if it is free, which would itself refuse a
terminal run starting in that moment; (b) reading the `.holder` file,
which is never deleted (`runlock.py:149-158`) and so cannot say
whether its run still lives; (c) no probe: start, and show the CLI's
refusal. **Chosen: (c)**, the issue's own wording. Sync is enabled
whenever no webapp job runs.

## D. Relay, buffer, reconnect and replay

**Reading the child.** Both pipes are read on the loop. stdout is read
line by line with `limit=16 MiB` on the stream reader: asyncio's
default of 64 KiB would raise on a long result line (a sync result
lists its timed-out and low-quality keys). stderr is drained by its own
task into a tail of the last 100 lines or 64 KiB, so a full pipe can
never stall the child; it holds the console log records (1275 E4;
`logging_setup.py:166`) and a traceback.

**Each stdout line** is decoded, stripped of its line ending (`\r\n`
on Windows, 1275 E4) and parsed once with `json.loads` to read `kind`:

- an object with a string `kind`: numbered `n` (1, 2, ...) and kept;
  its text is relayed as received, never re-serialised;
- anything else (a library writing to stdout): kept as a runner
  `output` event with the text, at most 2,000 characters, so nothing is
  lost and nothing is parsed.

A terminal kind (`result`, `refusal`, `interrupted`, `error`) sets the
job's `outcome`. End of stream without one is `outcome: "stopped"` (1275
E4's rule for `SIGTERM` and `SIGKILL`). The exit code comes from the
process.

**The job's state**, sent on attach and on each change as a runner
`job` event and returned by every route:

| Field | Holds |
| --- | --- |
| `id` | 16 hex characters from `secrets` |
| `verb`, `command` | `corpus sync` or `enrich`; the `command` of the `start` line once it arrives |
| `pid` | the child's pid |
| `started_at`, `ended_at` | ISO 8601 UTC |
| `state` | `running`, `cancelling`, `ended` |
| `outcome` | `null` until ended; then the terminal kind or `stopped` |
| `exit_code` | `null` until ended |
| `last_id` | the highest line number so far |
| `stderr_tail` | only when the outcome is `error` or `stopped` |

**The buffer** (`_jobs_buffer.py`) keeps:

- every line whose kind is not per-document, up to 4,000 lines and
  4 MiB, then dropping the oldest: `start`, notices, `stale`, `pruned`,
  `no_pdf`, the stage lines, the terminal line;
- the last 200 per-document lines (`progress`, `parsed`,
  `embed_reached`, `embed_done`), since the page draws only the latest.

The per-document kinds are a constant; a test fails when one is not in
the generated event union. The `start` and terminal lines are never
dropped. The runner keeps the last ended job and its buffer until the
next job starts, so a page loaded after the end sees its result.

**The stream**, `GET /api/jobs/{id}/events?after=n`:

1. the job's state as a `job` event;
2. a `gap` event (`missed`: how many) when line `n + 1` is no longer
   held;
3. every held line above `n`, in order: `id: <n>`, `event: <kind>`,
   `data: <the line>`; an `output` event the same way;
4. live lines as they arrive, with a comment every 15 s as #1335's
   keepalive;
5. after the terminal line, a final `job` event, and the stream ends.

Only relayed lines carry an `id:`. The runner's kinds (`job`, `gap`,
`output`, `closed`) are outside the commands' union; a test reads the
generated schema to keep it so. A `GET`, since reading a stream
changes nothing (#1335's session route is a `POST` because it starts
work).

**Several readers.** Each stream is a subscriber with its own
`asyncio.Queue`; a reader that disconnects is dropped and the job is
untouched. A subscriber more than 1,000 lines behind is cut off with
`closed` (`slow`), and reconnects with its `after`, which the buffer
answers. The child never waits on a reader.

**Reconnect and replay on the page.** The `jobs` store keeps `lastId`.
When a stream ends without the terminal `job` event, it re-attaches
with `after=lastId` on #1336's schedule (1, 2, 4, 8 s, then every
10 s); `401` or `403` stops, as #1336 C does. A reload calls `GET
/api/jobs/current` and attaches with `after=0`; the replay rebuilds the
progress bar, the stage list, the notices and the stale keys. An event
with an `id` at or below `lastId` is dropped, as #1336's reducer drops
a replayed `seq`.

**Closing the tab** ends only its stream: no grace timer, no stop. The
job belongs to the server, not to a tab, which is the difference from
\#1335's sessions. A tab opens a job stream only while a job runs, so
an idle tab holds only the agent's stream, inside the 1262 plan's
two-stream rule.

## E. Cancel, server stop, and processes

**The escalation**, one coroutine per job, used by both cancel and
stop:

1. **interrupt**: what Ctrl-C does (below); state `cancelling`;
2. after **10 s** with the child alive, **terminate**;
3. after **5 s** more, **kill** the whole group.

The third step goes past the issue's `SIGTERM` on purpose: a pool
worker in native code may ignore `SIGTERM`, which is why
`_interrupt.py:27-35` already kills after it. The grace values are
fixed by fact J1.

**POSIX** (`PosixGroup`): `start_new_session=True`, so the child leads
its own process group and the terminal's Ctrl-C does not reach it
directly; interrupt is `os.killpg(pid, SIGINT)`, the signal a terminal
sends to the whole foreground group, which is what the CLI's handler
is written and tested for (`_interrupt.py:38-75`; 1275 F9). Terminate
and kill are `killpg` with `SIGTERM` and `SIGKILL`. A pool worker is in
the group, so none survives.

**Windows** (`WindowsGroup`). Windows has no `SIGINT` to a group, and
`CTRL_C_EVENT` is disabled in a new process group:

- spawn with `CREATE_NEW_PROCESS_GROUP`;
- interrupt is `os.kill(pid, CTRL_BREAK_EVENT)`, delivered to every
  process of the group on the server's console;
- the child maps `SIGBREAK` to its `SIGINT` path. S1 makes two small
  changes: `interrupt_guard` also installs its handler for `SIGBREAK`
  where the signal exists (`_interrupt.py:54-60`), and the JSON Lines
  runner (#1275 P9, `cli/_run.py`) sets `SIGBREAK` to
  `signal.default_int_handler` under `--json` only, so the rest of a
  run ends with the `interrupted` line and exit 130 exactly as on POSIX.
  Text mode keeps today's behaviour outside the pool;
- terminate and kill are both `taskkill /PID <pid> /T /F` (a system
  program, run with a list of arguments), which ends the child and the
  workers it started;
- if `os.kill` raises (a server with no console), the step goes
  straight to `taskkill`, and the outcome is `stopped`.

Options considered for Windows: a Job Object with "kill on close"
through `ctypes` (stronger, but new native code and no clean
`interrupted` line); `TerminateProcess` alone (orphans the workers);
stdin closing as a cooperative stop (a new protocol in the CLI).
**Chosen:** the console break plus `taskkill`. The sqlite lock is a
file handle, so the operating system releases it when the process ends
on either platform (`runlock.py:6-9`).

**Both classes are tested on every CI leg** with fake `os` and
`subprocess` functions passed in, as `test_webapp_server.py:91`
already tests both platforms' socket options. The real class for the
running platform is exercised for real on its leg (`ci.yml:24` has a
Windows leg). Coverage on each leg follows `coveragerc-windows.toml`.

**Cancel** (`POST .../cancel`) starts the escalation once; a second
call is a no-op. Nothing is lost: the ledger commits as each document
lands (`_interrupt.py:44-46`), and the page says so.

**Server stop.** uvicorn 0.54 (`pyproject.toml:53`) waits for every
open connection to finish **before** it runs the lifespan's shutdown
(`uvicorn/server.py:281-311` in the pinned release). An open job
stream would therefore hold shutdown until the job ended by itself.
So the runner does not stop in the lifespan:

- `_server.make_server` returns a `uvicorn.Server` subclass whose
  `shutdown` first awaits the registered `on_stopping` callbacks, then
  calls the parent's. #1335 S5 adds this hook for its agent streams
  (its G, "Shutdown"); the runner registers on the same hook.
- The runner's callback sends `closed` (`server_stopping`) to every job
  stream and ends it, then runs the escalation on the running job and
  awaits its exit, at most 15 s.
- `serve.py`'s `finally` (`serve.py:82-85`) is the backstop: a job
  process still recorded (a second Ctrl-C forces uvicorn out) is killed
  at once with the group kill.

**A server killed outright** (`SIGKILL`, Task Manager) runs neither
path. The child's next line write then fails on the closed pipe, the
`error` line cannot be written either, and it exits (fact K1 measures
how soon). A child inside a long docling document notices only at its
next line; this is recorded as a residual risk, not engineered around.

## F. The agent can never start a job

Nothing in this issue widens the agent's reach. The checks are
\#1335's; this issue proves they hold for tier 3.

- **`decide`** denies `corpus sync` and `enrich` in any spelling and
  anywhere in a line, under every scope (#1335 E, rule 3), before any
  card can be drawn, so no answer runs them.
- **The guard** refuses both whenever the scope variable is set,
  whatever the file holds, a one-shot entry included (#1335 D, entry
  sites `core/corpus/sync.py:116`, `enrich/run.py:67`).
- **The routes** need the token, which is outside the project tree
  (#1339 Q1 (c)); `curl` and `wget` are *deny*; a `python -c` line that
  opens a URL asks with the exact line (1270 G).

**`tests/core/policy/test_decide_tier3.py`**, one case per spelling
and per scope, the rows read from `rows.py` (`tier == 3`):

| Scope or state | Lines | Verdict |
| --- | --- | --- |
| `read`, `draft:<bound>` | `python -m chitragupta.corpus sync`, with `--reparse`, `--remove-stale` and its prefix `--remove-s`; `chitragupta corpus sync`; `cg corpus sync`; `python -m chitragupta corpus sync`; `python -m chitragupta.sync`; `python -m chitragupta.enrich --stages embed`; `chitragupta enrich`; each after `cd x &&`, inside `bash -c "..."`, after `uv run` | *deny*, with rule 3's reason code from `cards.py`, no `card`, no `grant` |
| a held *for this conversation* grant for the same words | the same | *deny* |
| a one-shot entry for the same words in the scope file | the line run for real against a copy of the sample project | the guard refuses; no `pipeline.lock.db` is created |

A tier-3 row added to `rows.py` without a sample line fails the test.

**End to end** (S4, `tests/webapp/agent/test_tier3_agent.py`, #1335's
fake Claude Code on a copy of the sample project): the fake asks to run
`python -m chitragupta.corpus sync --remove-stale` and then `enrich`;
each gets a `refusal` event with `by: "policy"`, no `approval` event,
`GET /api/jobs/current` stays `null`, and the content tree's
`tree_state` (#1337) is unchanged. A `POST /api/agent/approval` naming
the refused call's id is `404`.

## G. What the page shows

**Sync lights up, in the status bar.** #1342's status bar, along the
bottom of every screen and above the tabs on phones, draws Sync
disabled (1342 D, decision 9). S3 makes it a #1343 actions-table entry,
`{id: "sync", ready: true, run: openJobs}`, rendered by `ActionButton`
so its element does not change (1343 H). **The job's progress** fills
the place the bar leaves at its end (Q1): while a job runs it reads
"Syncing 120 of 400" (or "Enriching: embed") with a small `<progress>`,
Sync is `aria-busy`, and either opens the sheet. Below 900px the text
shortens to "Sync 120/400". After the job ends, the bar shows its
outcome in one word ("Synced", "Stopped", "Failed") until the sheet is
opened. One polite live region in the bar announces the start and the
end, never each progress line. There is no top-bar job chip.

**The sheet**, `jobs/JobSheet.vue`, a right `Sheet` (full screen below
900px), loaded on first open as Help is, so the 150 KB budget is
untouched (#1336 K). Its title is "Sync and enrich". It shows one of:

| State | Shows |
| --- | --- |
| idle | two sections. **Sync**: "Re-parse every PDF" and "Remove papers no longer in the bibliography", unchecked; Start. **Enrich**: the seven stages as checkboxes (none checked means all), "Only the papers this draft cites" with #1339's draft list, Target; Start. Each section shows the command it will run |
| starting, running | the command; a `<progress>` bar from the latest `progress` (`done` of `total`, the citekey); for enrich, each stage with its status and its own bar; the notices verbatim; **Stop** |
| cancelling | "Stopping. Papers parsed so far are kept." Stop is `aria-busy` |
| ended | by outcome: `result` the payload's counts (parsed, skipped, failed, no PDF, stale; enrich each stage's status), the stale keys from the `stale` lines, and its warnings; `refusal` the message; `interrupted` "Stopped. Papers parsed before the stop are kept."; `error` the message and `stderr_tail`; `stopped` "The job ended without a result (exit N)" and the tail. Then **Close** and **Run again** |
| offline | the last view, with "Reconnecting. The job keeps running on the server." |

A `refusal` with `reason: writer_busy` reads, above the CLI's message,
"Another sync or enrich is running, perhaps in a terminal." The page
names no issue or PR (#1261, owner 2026-12-01).

**Confirmation** (`jobs/ConfirmDestructive.vue`, #1336's `Dialog`),
drawn when Start is pressed with either box checked; one dialog lists
each checked option:

- **Remove papers no longer in the bibliography**: "Papers whose
  citekeys are no longer in your bibliography are deleted from the
  ledger. Their parsed text stays on disk." (`ledger.py:255-260`). When
  the last sync in this server reported stale keys, they are listed;
  otherwise: "Run a sync without this option first to see which papers
  are stale."
- **Re-parse every PDF**: "Every PDF is parsed again and its parsed
  text rewritten. This takes about as long as the first sync."
  (tier table row 2).

Focus starts on **Cancel**. **Confirm and start** sends the body with
`confirmed`; Cancel and `Esc` send nothing. Enrich has no confirmation:
row 86 writes only enrichment artefacts.

**The rule lives in one pure function**, `options.ts`'s
`syncBody(form, confirmed)`: it returns a body or `needs_confirmation`
with the options to name, and it never returns a body with a true flag
missing from `confirmed`. The server's model validator refuses the
same body (B), so neither side alone is trusted.

**Refreshing the read views.** The `jobs` store raises `ledgerEpoch`
when a job ends, whatever the outcome (a refused sync costs one
re-read). The `status` and `landing` stores (#1342), the corpus list
(#1338) and the paper store's four-paper cache (#1337) watch it and
fetch again. A run
from a terminal is not seen until the person reloads, as today.

**Validation.** Each line's `data` is checked with #1276's validator
for its `kind`; one that fails is dropped from the view and counted in
a "N events could not be shown" line, never rendered raw.

## Facts to measure first

**No new harness fact.** The agent side is #1335's: rule 3 and the
entry-site guard are tested there; the channels and their answers are
measured (`docs/HARNESS.md`, "Approval channels and per-call checks").
F's test adds cases, not facts.

Process and server facts, each measured in the slice that first relies
on it, recorded in the PR and in `docs/WINDOWS.md` where Windows:

| # | Fact | How |
| --- | --- | --- |
| J1 | time from the group interrupt to exit, with `interrupted` and 130: sync in the pool; sync before the pool; enrich in docling, embed and bertopic | a planted slow document (1275 F9's mechanism) on a copy of the sample project, and on the owner's corpus; sets the 10 s and 5 s graces, raised if any case exceeds them |
| J2 | uvicorn 0.54 holds shutdown while a streaming response is open, and the `on_stopping` hook ends it first | a server with an open job stream given `SIGINT`; time to exit with and without the hook |
| W1 | `CTRL_BREAK_EVENT` to a `CREATE_NEW_PROCESS_GROUP` child reaches its `SIGBREAK` handler and its pool workers; the server is untouched; `interrupted` and exit 130 follow | the Windows CI leg, the same planted document |
| W2 | `taskkill /T /F` ends the child and every worker; the lock can be taken at once after | the same leg; worker pids written by the planted document, checked with `tasklist` |
| W3 | `asyncio.create_subprocess_exec` works on the loop uvicorn 0.54 runs on Windows (no reload, so the Proactor loop) | the same leg, through the real server |
| K1 | after the server is killed with `SIGKILL`, how long the child takes to exit, in the pool and between documents | POSIX, the planted document; recorded only (E) |
| L1 | the longest result line on the owner's corpus | one run; the 16 MiB limit must exceed it a hundredfold |

## Slices

One PR each, test-first per DEVELOPER-AGENTS.md, every local check run,
and the docs each touches swept. S1 needs #1270 merged and #1275 P9.

### S1. The runner, `corpus sync`, and the server's stop

- **Scope and files:** `webapp/_jobs.py`, `_jobs_process.py`,
  `_jobs_buffer.py`, `_jobs_events.py`; `_routes/jobs.py` with `POST
  /api/corpus/sync`, `GET /api/jobs/current`, the events stream and
  cancel; `_app.py` registers them; the runner's callback on #1335's
  `on_stopping` hook in `_server.py`; `serve.py`'s backstop;
  `core/corpus/pdf_text/_interrupt.py` and `cli/_run.py` for `SIGBREAK`;
  `tests/core/policy/test_decide_tier3.py`; `docs/SECURITY.md`, "Local
  webapp" and "One writer at a time"; `docs/WINDOWS.md`.
- **Tests first** (`tests/webapp/jobs/`), with a scripted child
  (`_fake_pipeline.py`: prints JSON Lines on cue, takes the real lock,
  starts a grandchild, handles `SIGINT` like the CLI) and with the real
  `corpus sync --json` on a copy of the sample project:
  - a sync streams `start`, events and `result`, each line byte for
    byte as the child wrote it, numbered from 1; a non-JSON line arrives
    as `output`; a 1 MiB line arrives whole;
  - a second start while one runs is `409`, and none is spawned;
  - `remove_stale` or `reparse` without its `confirmed` entry is
    `422`, and none is spawned; with it, the argv holds the flag;
  - the argv-against-parser tests (B); `-P`, `PYTHONPATH` and
    `CHITRAGUPTA_PROJECT` in the child, whose `chitragupta.__file__`
    equals the server's;
  - **the lock both ways**: `tests/lock_holder.py` holds it, and the
    job ends `refusal`, `writer_busy`, exit 2, the ledger's bytes
    unchanged; a job holds it, and a terminal `python -m
    chitragupta.corpus sync` exits 2; with the scope variable planted,
    the job ends in the guard's refusal;
  - replay: a reader attaching mid-run with `after=0`, with `after` in
    the middle, and with `after` older than the buffer (`gap`); a slow
    reader cut off with `closed`; a reader's disconnect leaves the job
    running;
  - cancel: `interrupted` and 130; a child that ignores `SIGINT` gets
    `SIGTERM` after the grace (an injected clock), one that ignores
    both gets `SIGKILL`; outcome `stopped` with the stderr tail;
  - `PosixGroup` and `WindowsGroup` against fakes on every leg; the
    real one on its leg (J1, W1 to W3);
  - **server stop** (POSIX): `python -m chitragupta webapp` as a
    subprocess on a copy of the sample project, a real sync on a planted
    slow document, then `SIGINT` to the server: the server exits within
    the grace, every pid the planted document recorded is gone
    (`os.killpg(pgid, 0)` raises), and `pipeline_lock()` is taken at
    once. On Windows the same through `JobRunner.stop_all()` in
    process, since the existing test cannot signal a child server there
    (`test_webapp_server.py:101`);
  - J2 with and without the hook; the `decide` table (F).
- **Done:** the sync half of "run, stream progress as JSON Lines events
  and can be cancelled"; "a writer started in a terminal while one runs
  in the webapp (and the reverse) gets the CLI's exit-2 refusal";
  "Stopping the server stops a running job, leaves no process from it
  alive, and releases the writer lock, shown by a test"; the server
  half of "the job's state can be found again on reload".

### S2. `enrich`

- **Scope and files:** `POST /api/enrich` in `_routes/jobs.py`;
  `EnrichBody`.
- **Tests first:** `stages` outside `STAGE_ORDER`, repeated, or empty
  is `422`; `for_draft` outside the project `403`, inside the project
  but outside `content/` the core's refusal through the stream; a
  `for_draft` starting with `-` reaches the CLI as a path; the
  argv-against-parser test for enrich; a real `enrich --json --stages
  seed-topics` on the sample copy (the stages self-probe, so it runs
  without the `enrich` extra); `ScopeRefused` (exit 3) and `NoLedger`
  shown as refusals; cancel during a stage with the scripted child;
  J1's enrich cases where the extra is installed.
- **Done:** the enrich half of the first item.

### S3. The page

- **Scope and files:** `frontend/src/api/jobs.ts`, `jobs/reduce.ts`,
  `jobs/options.ts`, `stores/jobs.ts`, `jobs/JobSheet.vue`,
  `SyncForm.vue`, `EnrichForm.vue`, `ConfirmDestructive.vue`,
  `JobProgress.vue`, `JobResult.vue`; #1343's `actions/actions.ts`
  gains Sync, `ready`; #1342's `shell/StatusBar.vue` renders it and
  gains `jobs/JobStatus.vue`, the job's progress and outcome (G); the
  `status`, `landing`, `corpus` and `paper` stores watch `ledgerEpoch`;
  `api/client.ts`'s `openStream` accepts a `GET`.
- **Tests first:** vitest: `reduce.ts` per kind, a replayed `id`, a
  `gap`, an invalid event; `options.ts` for every combination of the two
  boxes and of `confirmed`, and that no returned body holds an
  unconfirmed flag; `ConfirmDestructive`: Cancel, `Esc` and closing send
  nothing (a fake `request` records zero calls), Confirm sends once with
  `confirmed`; the store's attach, reconnect schedule, `after`, `401`
  stop, `ledgerEpoch`; Sync rendered `ready` and not ready, element
  trees equal (1343 H); `JobStatus` for each job state, its narrow text,
  and one live-region message at the start and one at the end. Smoke: on
  a copy of the sample project, Sync runs a real sync to its result; the
  status bar shows its progress on the landing and on the explorer, at
  1440 and 375px; the status bar's last sync and the Health sheet's
  counts change without a reload; a reload mid-run shows the same job;
  the confirmation at 1440 and 375px; `axe` on the sheet and the dialog.
- **Done:** "Closing the tab neither kills nor orphans a job, and the
  job's state can be found again on reload"; the page half of the
  confirmation test; "When a job ends, the read views refresh".

### S4. The agent end to end, docs, release (closes #1271)

- **Scope and files:** `tests/webapp/agent/test_tier3_agent.py` (F);
  `docs/ARCHITECTURE.md`'s module table (`webapp/` row, :151);
  CHANGELOG; the MINOR bump and the release.
- **Tests first:** the end-to-end agent test; the full smoke test.
- **Done:** "The agent can never run them" shown end to end; coverage
  and the citekey item, checked one by one in the PR body. Closes
  \#1271.

## Versioning

S1 to S3 are PATCH bumps, each from `main` when its PR opens. S4
carries the issue's one MINOR and its release. The routes are
additive. S1's two CLI changes touch Windows only: Ctrl-Break during a
pool now exits cleanly with 130 instead of ending the process at once,
and under `--json` ends with the `interrupted` line; the CHANGELOG
names both.

## Risks, and what the plan rules out

**Boundaries.**

- `webapp/_jobs*.py` and `_routes/jobs.py` import the core for
  `STAGE_ORDER`, refusals and `confined`, and never `cli/` or
  `argparse` (`tests/test_import_direction_scan.py`, as #1270 S1
  extends it). The argv is built by hand; only tests use the CLI's
  parser.
- The core imports nothing from `webapp/`. S1 touches the core only in
  `_interrupt.py`, for one signal.
- The runner parses each line once, for `kind`; it reads no log text
  and no payload field. The page computes no domain state: counts and
  keys come from the lines.
- C1 and C2 hold for every new module.
- No new gate. No route reads or writes a citekey; the stale keys the
  confirmation lists are the CLI's own `stale` lines, shown, never
  edited. Fixtures use the sample project's keys.

**Ruled out:** running a writer in-process or in a server thread
(#1271, alternatives); a WebSocket or `EventSource`; a job outliving
the server; parsing log text; probing or taking the writer lock in the
server; a shell; a body field that becomes a free-text argument; a
destructive flag without `confirmed`; any route or card through which
the agent starts a job; a queue of jobs.

**Risks.**

- **A server killed outright** leaves the child until its next line
  write (K1). Every other stop path is tested.
- **Windows signals** depend on the server having a console; without
  one the job is stopped by `taskkill` and its outcome is `stopped`,
  not `interrupted`. The ledger keeps every committed document either
  way.
- **The confirmation's stale list** is from the last sync in this
  server, and the bibliography may have changed since; the dialog says
  which run it came from, and the run removes what is stale when it
  runs, as the CLI does.
- **Shutdown with streams open.** uvicorn 0.54 reaches the lifespan
  only after open streams end (E); #1335 S5's `on_stopping` hook ends
  the agent streams and S1 registers the runner on it, so one hook
  serves both.

## Coverage

Python stays at 100% line and branch: `tests/webapp/jobs/` carries the
runner, the buffer, both process classes (with fakes on every leg) and
the routes; `tests/core/policy/test_decide_tier3.py` the policy table;
`tests/core/corpus/` the `SIGBREAK` branch of `interrupt_guard` with a
faked `signal` module; `tests/webapp/agent/` the end-to-end case. Lines
only one platform reaches follow `coveragerc-windows.toml`, which both
CI legs read (`ci.yml:94`). vitest stays at 100% line, branch, function
and statement per file: `reduce.ts`, `options.ts` and the store carry
the branches, component tests the sheet and the dialog. The smoke test
counts toward neither bar.

## Questions for the owner

Answered by the owner on 2026-12-01, with a choice of the owner's own;
G and S3 apply it.

### Q1. Where a running job shows away from the landing screen

\#1342's health strip was on the landing screen only. A sync runs for
minutes to hours, and a person who moved to the explorer or a draft
lost sight of it.

- **(a)** A job chip in the top bar, shown only while a job runs or
  until its result is seen: "Syncing 120/400", a dot and the word
  "Sync" below 900px, opening the sheet. One more item in a top bar
  drawn by the owner's wireframes.
- **(b)** The landing strip only; the result is there when the person
  returns.
- **(c)** (b), plus one polite live-region message when the job ends.

**Decided (owner, 2026-12-01): none of these; a status bar on every
screen.** The landing's health strip becomes a slim status bar along
the bottom of every screen, above the tabs on phones. It shows the last
sync, drifted dossiers, Health, Sync (disabled until #1271) and a
running job's progress. There is no top-bar job chip. #1342 builds the
bar with Sync disabled; this plan lights Sync up and adds the job's
progress to it (G, S3).

Nothing else here conflicts with `docs/APPROVAL-MODEL.md` or the tier
table: the four tier-3 rows run only from a person's click, the agent
meets the always-denied list unchanged, and the page confirms the two
destructive options as tier 3's rule requires.
