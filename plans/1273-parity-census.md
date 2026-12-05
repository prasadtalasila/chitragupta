# WA-7: the parity census that keeps the CLI and the webapp in step (#1273)

Status: **approved by the owner on 2026-12-05, after a refresh against
`main` at `1c5e72160` (8.5.0); written 2026-12-01**

## Refresh of 2026-12-05: both directions, two new verbs, what shipped

<!-- markdownlint-disable MD029 -->
<!-- Numbered across the subsections, so an item is cited by number. -->

\#1269 to #1272 have all landed. The owner asked on 2026-12-05 for the
census to run **both ways**, CLI to webapp and webapp to CLI, and for
the CLI to gain the two webapp features a terminal user would want.
Where this section differs from the sections below, it holds, and they
are read through it. Items 1 to 4 are the owner's; the rest were
measured or decided while refreshing, each with its reason.

### Owner's decisions (2026-12-05)

1. **The census runs both ways (option A).** CLI to webapp is the
   plan as written: every row of `rows.py` is routed by a case or sits
   in `NO_ROUTE` with a reason. Webapp to CLI is check 5, tightened:
   every `/api/` route serves a row, or is in `WEBAPP_ONLY` under one
   of three closed kinds, and **no other kind exists**:
   - `SESSION`: the agent's conversation, scope and rollback;
   - `SUPPORT`: plumbing a terminal has no use for (status, output
     download, jobs' bookkeeping, `/api/confirm`);
   - `EDITOR`: what a terminal does in a text editor (reading and
     saving a draft's text).

   The plan's `HAND_EDIT` kind is dropped: its one remaining member,
   the pick, now has a CLI verb. A new webapp feature that a terminal
   user could want therefore cannot pass the census with a reason; it
   needs a CLI verb and a row. Rejected: (B) also censusing the page's
   actions and command forms, which would give #1343's actions table a
   second owner; (C) running each case in reverse order, which doubles
   the suite and proves nothing the file comparison does not.
2. **Two new CLI verbs land in this issue's PR**, so the two webapp
   features that had no CLI counterpart get one (C below, revised):
   - `chitragupta draft paper <citekey>`: a parsed paper's passages,
     the core's `paper_passages`, the document `GET /api/paper`
     already returns;
   - `chitragupta draft dossier pick <draft>`: where a pick can go,
     and, with `--apply`, the pick itself, through the core's
     `pick_targets`, `chosen` and `add_pick`, which
     `GET /api/draft/dossier/pick-targets` and
     `POST /api/draft/dossier/pick` already call.
3. **No terminal UI** (Textual or any other). The two verbs are plain
   commands; a person who wants to choose interactively pipes
   `draft paper` into a tool of their own. A third interface would need
   its own parity, and the base install keeps its one dependency.
4. **Draft text save and the bind rollback stay webapp-only**
   (`EDITOR` and `SESSION`). A terminal saves a draft in an editor and
   runs `draft gate` itself; the rollback undoes the webapp's own bind.

### What shipped differently from the sections below

5. **One PR for the whole issue** (owner, 2026-12-02). S1 to S4 below
   become commits on one branch, `1273-parity-census`, with the full
   suite passing after each. The PR carries the issue's one MINOR, the
   next above `main` when it opens (8.6.0 while `main` is 8.5.0). The
   tag follows the merge (owner, 2026-12-04).
6. **The tier table has 103 rows today, 106 after this issue.**
   Measured with `rows.ROWS` at `1c5e72160`: tier 1 43, tier 2 27,
   tier 3 4, tier 4 25, tier X 4. #1411 added rows 99 to 103. The new
   verbs add:

   | Row | Verb | Tier | Served by |
   | --- | --- | --- | --- |
   | 104 | `draft paper` | 1, `read` | `GET /api/paper` |
   | 105 | `draft dossier pick` | 1, `read` | `GET /api/draft/dossier/pick-targets` |
   | 106 | `draft dossier pick`, `when={"apply": True}`, flag `--apply` | 4, `draft` | `POST /api/draft/dossier/pick` |

   Row 105 is a read, not a `PREVIEW`: without `--apply` the verb
   prints what `GET /api/draft/dossier/pick-targets` returns, so it has
   a route and a case. Row 106's `refused` flag is Q3's.

   Rows 99 (`draft dossier style`, the read) and 102 (`draft
   style-notes show`) are tier 1 with **no route and no register**:
   #1411 added them after #1269's census, and no tier-1 `DEFERRED`
   exists to have caught it, which is the gap this census closes. Q2
   decides them with rows 100, 101 and 103.
7. **The app registers 107 `/api/` routes today** (measured with
   `build_app` and the `APIRoute`s it lists). 65 are named by a case in
   `_parity_cases_read.py` or `_parity_cases_write.py`. The other 42:
   - **22 tier-4 routes** (`webapp/_routes/*_authored.py`'s `ROUTES`,
     rows 11, 12, 14, 15, 16, 18, 22, 25, 27, 32, 34, 36, 37, 41, 43,
     47, 49, 56, 83, 91, 93, 98). #1272 proved them against the core's
     payload in `tests/webapp/test_webapp_tier4_rest.py`,
     `test_webapp_signoff.py` and `test_webapp_confirm.py`, never
     against the CLI, because `tests/webapp/` may not import `cli/`.
     S3 writes one case each, through `/api/confirm` as the plan says;
     this is the largest piece of work left.
   - **2 job routes**, `POST /api/corpus/sync` (rows 1 to 3 by body)
     and `POST /api/enrich` (row 86). `tests/feature-parity/
     test_parity_jobs.py` already checks statically that each body's
     `_jobs.command_for` argument list parses with the CLI's own parser.
     The census accepts a `JobCase(row, path, body)` that runs that
     same static check; the job itself stays out of the census (D's
     job paragraph, as planned).
   - **18 routes with no row**, which become `WEBAPP_ONLY`, minus the
     two the new verbs route (`/api/paper`, `/api/draft/dossier/pick`)
     and the one row 105 routes (`pick-targets`): **15 entries**.

     | Route | Kind |
     | --- | --- |
     | `GET /api/status`, `GET /api/output` | `SUPPORT` |
     | `GET /api/jobs/current`, `GET /api/jobs/{job_id}/events`, `POST /api/jobs/{job_id}/cancel` | `SUPPORT` |
     | `POST /api/confirm` | `SUPPORT` |
     | `POST /api/agent/session`, `prompt`, `approval`, `interrupt`, `new` | `SESSION` |
     | `POST /api/agent/scope`, `POST /api/agent/rollback` | `SESSION`, each with its `proof` |
     | `GET /api/draft/text` | `EDITOR` |
     | `POST /api/draft/text` | `EDITOR`, with its `proof` (#1272's save tests) |

8. **Registers the census replaces, as they stand.**
   `tests/webapp/test_tier2_routes.py` holds `DEFERRED = {8: "#1277",
   9: "#1277"}`; `tests/webapp/test_tier4_routes.py` holds
   `DEFERRED = {100: "#1181", 101: "#1181", 103: "#1181"}`. Both
   `NOT_YET` sets are empty. The tier-2 entries become `POSTPONED`
   naming #1277, as planned. The tier-4 entries name **#1181, which is
   closed**, so a `POSTPONED` entry naming it would point at a decision
   nobody holds; see Q2. Both files' census tests are deleted in S4,
   once the census holds the same claims; their per-route tests stay.
9. **"Parity done", restated with today's numbers:** 106 rows; `NO_ROUTE`
   holds exactly 4 `CLI_ONLY` (87, 88, 90, 97), 3 `POSTPONED` (6, 8, 9
   naming #1277) and 3 `PREVIEW` (21, 31, 46); rows 99 to 103 are
   routed (Q2 (a)); every other row routed by a case or a job case;
   `WEBAPP_ONLY` holds the 15 entries of item 7 and nothing else. B's
   table (98 rows, 88 routed) is superseded by these numbers, and S4
   pins what the real data gives.

### The two verbs

10. **`draft paper <citekey> [--page N] [--grep WORD] [--json]`.**
    - Builder: a `@results.command` over `paper_passages`, read-only,
      registered in `results.REGISTRY`; its `--json` document is
      `PaperPayload`, the type `/api/paper` already returns, so the
      case compares whole payloads with no `DIFFERENCES` entry.
    - The table prints one line per passage: its index, page, label,
      the first 8 hex digits of the SHA-256 of its text (the digest
      `chosen` checks), and the text's opening, with "not quotable"
      for a whole page. `--page` and `--grep` narrow the printed lines
      only; they are display options, added to `DISPLAY`, outside the
      census (A).
    - Refusals are the core's: a bad citekey, one not in the ledger.
11. **`draft dossier pick [<draft>] [--heading H --citekey K --passage N
    --digest D] [--apply] [--json]`.**
    - Without `--apply` it prints what the targets route answers,
      `{targets, undossiered}` (row 105), less `expect`; the draft
      argument is optional, as the route's is, and without it
      `targets` is null and `undossiered` lists the draft files with
      no dossier. When the four pick options are also given, it adds
      the line the pick would insert (`pick_line(chosen(...))`) and
      writes nothing.
      My call: one leaf, following the dossier's dry-run-then-`--apply`
      verbs (`prune`, `acronyms-suggest`), rather than a separate
      `pick-targets` leaf.
    - With `--apply` the draft and the four options are required, and
      it calls `add_pick` and prints `PickAdded` (row 106); the route
      answers the same plus `expect`.
    - `expect` is the webapp's fingerprint of the page the person saw;
      the CLI's stale check is `--digest`, so both pick cases carry
      `differs="pick-expect"`, a `DIFFERENCES` entry dropping `expect`.
      My call: the CLI document mirrors the route's rather than the
      bare core type, so the only difference is that one key.
    - `--digest` takes the full digest or a prefix of at least 8 hex
      digits, as `draft paper` prints. My call: a new core function,
      `chosen_by_prefix`, resolves a prefix to the full digest of the
      passage it names and then calls `chosen`, so the refusal for a
      changed paper is the same `Conflict` the webapp gets. A prefix
      that matches the passage's digest is the only one accepted;
      an index whose text changed fails exactly as in the webapp.
    - Row 106 is an ordinary tier-4 write, `draft=True` (Q3, owner):
      a terminal agent may run it after the person approves the call,
      and `binding.ROLES` gains row 106 so the guard places the bound
      draft's `outline.md`. **But never on a draft with no outline:**
      when `outline_of(draft)` does not exist, the builder calls
      `guard.refuse_always("draft dossier skeleton")` before
      `add_pick` writes anything, so under any scope but
      `UNRESTRICTED` the agent gets row 98's refusal, with a message
      that names the person's two ways to start an outline (`draft
      dossier skeleton` in their own terminal, or a pick in the
      webapp). A person at their own terminal, and the webapp's click,
      run unrestricted and keep today's behaviour: the first pick
      writes the skeleton. The tier-4 card's text says the call is
      refused when the draft has no outline yet, so the person is not
      asked to approve a call that will be refused without being told.
12. **What each verb also touches**, as every new leaf does:
    `cli/command_help.py`'s `HELP` (two lines), the leaf's parser,
    `assets/schemas/` (the `params.json` and the payload schema the
    generated types read, #1276), `docs/CLI.md`'s command sections,
    `tests/cli/_census.py`'s pinned leaf count, the `--json` census,
    and `CHANGELOG.md`. No skill text changes, so no skill bench
    (CLAUDE.md routing: skills are drafting guidance; a later issue
    may teach a skill to use `draft paper`).

### Two corrections to the sections below

13. **Two webapp routes change to call the new builders.** D's recorder
    sees only builders registered in `results.REGISTRY`. `/api/paper`
    calls `scope.run(READ, paper_passages, ...)`, and the pick routes
    call `webapp/_routes/picks.py`'s private `_targets` and `_pick`. S0
    makes them call the registered builders of rows 104 to 106, with
    the fingerprint and `undossiered` added around them in the route.
    The risks section's "nothing under `chitragupta/` changes for the
    census itself" still holds for the census; these are the verbs'.
14. **How a tier-4 case compares** (D, made concrete). An authored
    route answers `{payload, snapshot, gate}`, takes a webapp snapshot
    before its write, and calls `build_gate` after it. So a tier-4
    case: compares the route's `payload` with the CLI's document;
    leaves the webapp's own snapshot folder (`take_webapp_snapshot`'s,
    under `content/.chitragupta/`) out of the `tree_state` comparison,
    since the rollback point is the webapp's and no CLI command takes
    it; and lets `proven` see the snapshot and the gate's
    `build_gate` as calls of other verbs, requiring exactly one call
    of the case's verb, as D says. My call; the alternative, the CLI
    side snapshotting too, would test a write the CLI never makes.

### As shipped (2026-12-05), where items 10 to 12 read otherwise

16. **`draft paper` has no `--page` or `--grep`.** A leaf's text is
    rendered from its `--json` document alone, which a display filter
    would break; a terminal filters with its own tools.
17. **Row 106 is `every_time`, not `draft=True`**, and `binding.ROLES`
    does not list it: under the approval model a draft row on the bound
    draft would run with no card, and the owner chose that every pick
    asks. An approved pick reaches the guard through its one-shot entry.
    A heading must be one line of printable text with no space at
    either end and no leading `#`.
18. **There is no `CHANGELOG.md`.** The release notes in the GitHub
    Release cover the change.
19. **Each case proves its row** (section D): `proven` fails when the
    route's recorded call selects another mode row than the case names.

### Slices, revised

20. All on one branch, test-first, full suite after each.
    - **S0. The two verbs.** Rows 104 to 106, the builders, the CLI
      leaves, `chosen_by_prefix`, their CLI tests, and three cases in
      `_parity_cases_read.py` and `_parity_cases_write.py`.
    - **S1. The census**, as planned, with `WEBAPP_ONLY`'s three kinds
      and the job case. `UNCONVERTED` starts as the 22 tier-4 rows.
    - **S2. Tiers 1 and 2** are already cases (#1269, #1270); S2
      shrinks to checking the recorder (D) against them and moving
      `DEFERRED`'s rows 8 and 9 into `NO_ROUTE`.
    - **S3. The 22 tier-4 cases**, through `/api/confirm`;
      `UNCONVERTED` empties.
    - **S4. The doc table, the pins, the registers deleted**, the
      MINOR and the CHANGELOG, as planned.

Written on branch `1335-harness-approval-facts` (`d12191811`, whose
code matches `origin/main` at `0a9139079`, 7.5.2). It is the last of
thirteen plans written in sequence, and the closing step of #1260's
parity sequence (#1260, "Order", step 8). It builds on
[plans/1269-tier-table.md](1269-tier-table.md) (the rows, the excluded
tier, and section E's line on #1273),
[plans/1335-agent-session.md](1335-agent-session.md)
(`core/policy/rows.py`, the tier table as data),
[plans/1270-regenerable-outputs.md](1270-regenerable-outputs.md),
[plans/1271-pipeline-writers.md](1271-pipeline-writers.md) and
[plans/1272-authored-content.md](1272-authored-content.md) (their route
tables, their per-tier route registers and row 98), and the WA-1 plans
that build read routes early:
[1337](1337-paper-pane.md), [1338](1338-corpus-pane.md),
[1339](1339-draft-scope.md), [1342](1342-landing-explorer.md) and
[1343](1343-steps-rail-subway.md). None is redefined.

**Written for** whoever implements #1273, one PR at a time, and for
the owner, whose answer to the one question is recorded at the end.

**Assumed:**

- \#1261 and #1269 to #1272 are closed as their plans describe.
  `core/policy/rows.py` holds 98 rows (#1335 B; #1272 B adds row 98),
  and `rows.matching(verb, arguments)` exists (#1270 A adds it if
  #1335 did not). #1337's executor is `webapp/_executor.py`'s
  `call(request, fn, /, *args, **kwargs)` (1337 C), and its
  `tests/webapp/_tree.py` has `tree_state`.
- \#1269 has no plan of its own. This plan assumes what #1270 assumed of
  it: a `GET` route per tier-1 row it builds, named by #1338's
  convention (the CLI's layer and verb as the path, 1338 B), and its
  parity tests in `tests/feature-parity/`. If #1269 named them
  differently, the census reads whatever it registered; only the
  expected list in B changes.
- The questions of earlier plans are decided (owner, 2026-12-01):
  - **#1272 Q2:** no uploads at all, so there are no upload routes,
    and C lists none.
  - **#1342 Q2 (a):** #1342 built row 13's route.
  - **#1269 read-views Q1 (a):** rows 21, 31 and 46 get no route, as
    B has them (`PREVIEW`).
  - **#1270 Q1, #1271 Q1, #1272 Q1:** none changes a route or a row;
    #1271's status bar and #1272's editor are page changes only.

**Not covered here:** parity of every option a row accepts (A explains
why the unit is the row); the agent's side, which `decide`'s per-tier
tests already hold (1270 G, 1271 F, 1272 G); the page's controls,
whose mapping to routes is #1343's actions table and its vitest; the
topic view (#1277).

<!-- markdownlint-enable MD029 -->

## Intent

Make "the webapp can do what the CLI does" a claim a test checks. The
census walks every leaf of `chitragupta --help` and every mode the tier
table records, and fails unless each has a webapp route whose parity
with the CLI is proved by a test, or sits in one exclusion list with a
reason. It also fails when a route has no row and no reason. A new
verb or mode, a renamed route, or a route that starts selecting a
different mode each turn CI red, with a message that says which issue
should build what. `docs/CLI.md` says where every command lives in
the webapp, and a test keeps that table equal to the data.

## Decisions this plan builds on

Recorded in the issues and not reopened here.

1. **The census is a test in `tests/feature-parity/`**, the one test
   directory that may import both `cli/` and `webapp/` (#1273, #1282;
   `tests/test_import_direction_scan.py:30-35`, where
   `"feature-parity": ()` forbids nothing).
2. **It walks the help tree**, `command_help.HELP`
   (`cli/command_help.py:11`), the source `tree_rows` reads
   (`cli/main.py:83-93`), and asserts that every verb and mode maps to
   a route or to one exclusion list with a reason beside each entry
   (#1273).
3. **The exclusions start with `init`, `install` and `webapp`**, which
   cannot apply inside a running webapp (#1273; 1269 decision 7, rows
   87, 88, 90 and 97, tier X).
4. **`docs/CLI.md` says where each verb lives in the webapp, with one
   owner for each claim** (#1273).
5. **A test, not a gate**: it fails CI for a missing mapping and judges
   nothing about a draft (#1273; SOUL.md).
6. **A hand-kept checklist was rejected**: guidance that relies on
   memory does not stick (#1273, citing DEVELOPER-AGENTS.md's ratchet).
7. **The tier table is data in the core**: `core/policy/rows.py`,
   frozen `Row`s with `number`, `verb`, `tier` and the `when`
   predicates over builder arguments (1335 B). It is the census's
   expected map, not the Markdown table in `plans/`, which may go stale
   (`plans/README.md`).
8. **One MINOR for this issue, on its last PR**; every earlier PR is a
   PATCH (owner, 2026-12-01). #1273 is not part of #1261.

## How the census reads the code today

- **The leaves.** `tests/cli/_census.py:45-51`'s `leaves()` walks
  `HELP` and each caught parser's subparsers;
  `tests/cli/test_census.py:25` pins 68 leaves. A name in `HELP` with
  no parser behind it is still returned as a leaf
  (`_census.py:49-50`), which is what lets a planted verb reach the
  census (S1).
- **Leaf to row.** #1335's `tests/cli/test_policy_leaves.py` fails when
  a leaf has no base row, and its `test_rows.py` fails when a builder
  argument is in no predicate and not in `DISPLAY` (1335 B). So a new
  verb or flag is already forced into the tier table; the census
  takes it from there.
- **The routes.** `build_app` registers every route with
  `add_api_route`, never `include_router` (`webapp/_app.py:22-23`), so
  `app.app.routes` lists each `APIRoute` with its path and methods, as
  `tests/webapp/test_webapp_app.py:83-92`'s route census already reads
  them.
- **Registers it replaces.** #1270 keeps
  `tests/webapp/test_tier2_routes.py` (`NOT_YET`, `DEFERRED`), #1272
  `test_tier4_routes.py` (`NOT_YET`), and #1270 a static
  row-selection test (1270 A). Each is one tier's census; this issue
  folds them into one.
- **Lists it leaves alone.** `tests/cli/test_json_census.py:14`'s
  `EXCLUDED` and `test_census.py:16`'s `SERVES` name the same three
  commands for a different claim (no `--json`, no builder split). They
  stay.

## A. What the census proves, and from where

### The unit is the row

The census's unit is a row of `rows.py`: a leaf's base row, or a mode
a flag selects. That is the issue's "every verb and mode", and the
tier table's definition of a mode (1269 Intent).

Options considered: (a) the leaf only, which lets `review coverage
--write` go unrouted while `review coverage` has a view; (b) every
option of every row, which fails on deliberate omissions already
decided (#1338 keeps `unit`, `y_prev` and `origin` off the search
route; #1270 keeps `output_dir` off every route) and on route parameter
names that do not all match the builder's (`q` for `query`, 1338 B).
**Chosen: the row.** Each display-only option (`DISPLAY`, 1335 B) is
outside the census, and so is any option a route deliberately omits.

### Who owns the claim "route R serves row N"

| Option | Where the claim lives | Cost |
| --- | --- | --- |
| (a) a `route` field on `Row` | the core | the core names webapp paths it cannot check, against the import direction in spirit; a row has several routes (`GET` and `POST` for row 81); webapp-only routes have no row |
| (b) a `rows=` argument at each route's registration | the webapp | test-only data in the shipped package; every WA-1 module's `add_api_route` call changes; still unproved until something runs the route |
| (c) derived from the path (1270 A's naming rule) | nowhere | fails for #1271's one sync route, which maps to rows 1 to 3 by its body (1271 B), and for paths shared by `GET` and `POST` |
| (d) a parity case in `tests/feature-parity/` | the test that proves it | the claim is a line of data beside the test that runs it |

**Chosen: (d).** A `Case` is the only place where the claim and its
proof are the same object. Each case names one row, one route, the
request, and the CLI line; running it compares the two sides and
checks that the route really selected that row (D). The census reads
the cases statically, so it is fast and does not depend on which tests
were selected.

### The three lists

All three live in `tests/feature-parity/`:

- **`CASES`**, the union of the per-tier case modules (B). A row is
  *routed* when at least one case names it.
- **`NO_ROUTE`**, `{row number: NoRoute(kind, reason, issue)}`: the
  rows with no route, the issue's exclusion list. Kinds are closed:
  - `CLI_ONLY`: the command cannot apply inside a running webapp;
    allowed only for a tier-X row, and every tier-X row must be one;
  - `POSTPONED`: the owner postponed the view; `issue` names the issue
    that will decide it;
  - `PREVIEW`: a dry run of a tier-4 row; `reason` names the tier-4
    row whose confirmation shows what it will change.
- **`WEBAPP_ONLY`**, `{(method, path): Only(kind, reason, proof)}`: the
  routes that serve no row (C).

**One owner each.** `rows.py` owns which rows exist and their tiers;
a case owns "this route serves this row"; `NO_ROUTE` owns the reason a
row has no route; `WEBAPP_ONLY` owns the reason a route has no row.
The `CLI_ONLY` kind is checked against the tier, so the tier and the
exclusion cannot disagree; the reason text exists only in `NO_ROUTE`.
`docs/CLI.md`'s table (E) is rendered from these and owns nothing.

### The checks

`_parity_census.py` holds pure functions over (leaves, rows, cases,
`NO_ROUTE`, `WEBAPP_ONLY`, the app's routes), each returning a list of
problems; `test_parity_census.py` asserts each list is empty.

1. **Every leaf has a base row.** Restated here, with its own message,
   so the census stands alone when read: "`draft frobnicate` is a leaf
   of `chitragupta --help` with no row in `core/policy/rows.py`".
2. **Every row is routed or in `NO_ROUTE`, never both.** A row in both
   is a stale exclusion: "row 8 has a route now; remove it from
   `NO_ROUTE`".
3. **`NO_ROUTE`'s kinds hold.** `CLI_ONLY` rows are exactly the tier-X
   rows; a `PREVIEW` row is tier 1 and its named row is tier 4 and
   routed; a `POSTPONED` entry names an issue (`#\d+`); every reason is
   a non-empty sentence.
4. **Every case's route exists** in `build_app`'s routes, with the
   case's method, and every case's row exists in `rows.py`.
5. **Every `/api/` route is named by a case or by `WEBAPP_ONLY`, never
   both**, and no `WEBAPP_ONLY` key names a route that is gone.
6. **The sizes are pinned**, as CODE-STANDARDS pins its registers'
   sizes (its item 5): routed rows, `NO_ROUTE` by kind, `WEBAPP_ONLY`
   by kind, and the cases that are `slow` only (D). Changing one is a
   visible line in the diff.
7. **`docs/CLI.md`'s table equals its rendering** (E).

**The app the census reads** is built by the fixture
`test_route_census` uses (`tests/webapp/test_webapp_app.py:83`), and
the test first asserts that the agent and job routes are
present, so a route registered only under some condition cannot make
the census pass by being absent.

### What a failure says

Each message names the row, its command and mode, its tier, the issue
the tier table assigns (tier 1 #1269, tier 2 #1270, tier 3 #1271,
tier 4 #1272), and both ways out:

```text
row 99 `draft frobnicate` (tier 1, #1269's tier) has no webapp route
and no exclusion. Either add a route and a Case in
tests/feature-parity/_parity_cases_read.py, or add the row to NO_ROUTE
in tests/feature-parity/_parity_exclusions.py with its reason.
```

The label "`draft frobnicate`" is built from the row: its verb, then
each `when` item that is set, as the parser spells the option for that
builder argument (`tests/cli/test_invocation_matches_parser.py` already
ties each option to its argument). So the label is derived, never
typed, and the same function labels E's table.

## B. The parity-test inventory

**Layout.** The directory name is not a Python identifier, so its
modules import each other by basename, as pytest's default `prepend`
mode allows for a directory without `__init__.py`. Helpers are named
`_parity_*.py` so no basename collides. If #1269 laid the directory
out otherwise, S1 follows it and only the names change. S1 confirms
the layout with `pytest --collect-only tests/feature-parity`.

| Module | Holds | Built from |
| --- | --- | --- |
| `_parity_cases.py` | `Case`, `NoRoute`, `Only`, `DIFFERENCES` | this plan |
| `_parity_run.py` | run one case on both sides, compare, record (D) | #1270 S1's parity helper, generalised |
| `_parity_exclusions.py` | `NO_ROUTE`, `WEBAPP_ONLY` | this plan (C) |
| `_parity_census.py` | the pure checks of A, and the label function | this plan |
| `_parity_doc.py` | E's table, rendered | this plan |
| `_parity_cases_read.py`, `test_parity_read.py` | tier 1, and the unfiled views of rows 61, 81, 84 | #1269's cases; #1338, #1339, #1342 and #1343's parity tests, moved |
| `_parity_cases_outputs.py`, `test_parity_outputs.py` | tier 2 | #1270 S1 to S4 |
| `_parity_cases_jobs.py`, `test_parity_jobs.py` | tier 3 | #1271 |
| `_parity_cases_authored.py`, `test_parity_authored.py` | tier 4 | #1272 |
| `test_parity_census.py` | A's checks | this plan |
| `test_parity_census_proof.py` | the planted failures (S1) | this plan |

**The case.**

```python
@dataclass(frozen=True)
class Case:
    row: int
    method: Literal["GET", "POST"]
    path: str                        # the route's template path
    request: Mapping[str, object]    # query or body; never `expect`
    argv: tuple[str, ...]            # the CLI line, without `--json`
    scope: Literal["unrestricted", "read"] = "unrestricted"
    setup: str | None = None         # "snapshot", "export", "figure"
    differs: str | None = None       # a key of DIFFERENCES
    slow: bool = False
```

- `scope="read"` is the unfiled view of an always-filing aid: the route
  is `GET`, and the CLI side runs under a scope file holding `read`
  (1335 C's format), so both print and file nothing (1269 Q1).
- `differs` names a recorded difference between the route's payload and
  the CLI's document, each with its source: #1339's additive `draft`
  field on `dossier list`, #1342's `printed` projection. `DIFFERENCES`
  is pinned by size, so a new difference is a reviewed line.
- `setup` names one step from a closed set, run on both copies: a
  snapshot before `draft diff`, an export before `restore`, a figure
  made by `figure new` before `figure look` (1269 "How this was
  measured"; 1270 S4).
- Tier-4 cases leave out `expect`: the runner gets it from
  `/api/confirm` first, as the page does (1272 A).

**What moves here.** Every test that compares a route with the CLI's
`--json` moves into a case module, unchanged in what it asserts:
`tests/webapp/test_webapp_corpus.py`'s parity block (1338 I, which
already says "#1269 may move them"), #1342's and #1343's route parity,
\#1339's `dossier list`, #1270's per-route parity, #1271's sync and
enrich, #1272's per-route parity. Their webapp-only behaviour stays in
`tests/webapp/`: `422` bodies, path confinement, `409`, the token. A
test of refusal parity (a status against an exit code) stays where it
is, since the census needs one success case per row and route, not
every input.

**What the census expects**, from the earlier plans:

| Tier | Rows | Routed | Not routed, and why |
| --- | --- | --- | --- |
| 1 | 41 | 37 rows; 12 by WA-1 (4, 10, 13, 23, 29, 33, 42, 44, 50, 57, 58, 69), 25 by #1269 | 6 `POSTPONED` (#1277, R7); 21, 31, 46 `PREVIEW` (1269 R3, E) |
| 2 | 27 | 25 rows, one `POST` each (1270 A); rows 61, 81 and 84 also by #1269's unfiled `GET` | 8, 9 `POSTPONED` (#1277, R7) |
| 3 | 4 | 4 rows on two routes: `POST /api/corpus/sync` for 1 to 3 by body, `POST /api/enrich` for 86 (1271 B) | none |
| 4 | 22 | 22 rows, one `POST` each (1272 A, row 98 included) | none |
| X | 4 | none | 87, 88, 90, 97 `CLI_ONLY` |

That is 98 rows: 88 routed, 10 in `NO_ROUTE` (4 `CLI_ONLY`, 3
`POSTPONED`, 3 `PREVIEW`), and 91 row and route pairs. S4 pins the
numbers the real app gives; a difference from this table is reported
in the PR, not forced.

**Rows 21, 31 and 46.** The tier table's B column names #1269 for the
three previews, while its section E says #1269 builds a route for
"all but `corpus discover` (R7) and the previews of R3, which need no
page of their own". E is the later, per-issue reading, and #1272's
confirmation already shows what the write will change (for row 32 it
watches every draft the row-31 dry run lists, 1272 A). **Chosen:
`PREVIEW`**, naming rows 22, 32 and 47. If #1269 did build a route for
any of them, check 2 reports the entry as stale and it is removed.

## C. Routes with no row

Each `WEBAPP_ONLY` entry has a kind, a reason, and for a write, the
test that proves the write stays inside the project. The kinds:

- **`SESSION`**: the agent's conversation and its scope. They run no
  CLI command themselves; what the agent runs meets `decide`.
- **`SUPPORT`**: reads and plumbing that no CLI verb has because a
  terminal does not need them.
- **`HAND_EDIT`**: a write a person makes by hand in a terminal, with
  an editor or a file copy, for which no CLI verb exists.

| Route | Kind | Reason, and the proof for a write |
| --- | --- | --- |
| `GET /api/status` | `SUPPORT` | the top bar's project name and version (`_app.py:16-17`) |
| `GET /api/paper` | `SUPPORT` | the paper pane's passages from `paper_passages`, a core read with no CLI leaf (1337 C) |
| `POST /api/agent/session`, `prompt`, `approval`, `interrupt`, `new` | `SESSION` | the conversation (1335 A, 1336) |
| `POST /api/agent/scope` | `SESSION` | a person binds a draft; writes the scope file outside the project (1339; proof: #1339's scope tests) |
| `POST /api/agent/rollback` | `SESSION` | restores the bind snapshot (1339 E; proof: its rollback tests) |
| `GET /api/jobs/current`, `GET /api/jobs/{id}/events`, `POST /api/jobs/{id}/cancel` | `SUPPORT` | a job's bookkeeping and stream (1271 B) |
| `POST /api/confirm` | `SUPPORT` | the confirmation text and fingerprint; writes nothing (1272 A) |
| `GET /api/output` | `SUPPORT` | downloads an output a tier-2 route wrote (1270 D) |
| `GET /api/draft/dossier/pick-targets`, `GET /api/draft/text` | `SUPPORT` | what a pick or the editor needs (1272 B, D) |
| `POST /api/draft/dossier/pick` | `HAND_EDIT` | an `outline.md` edit (1272 B; proof: its confinement tests) |
| `POST /api/draft/text` | `HAND_EDIT` | saving a draft, gated (1272 D; proof: its save tests) |

**The proof is a name the census checks**: for a `HAND_EDIT` entry or
a `SESSION` write, `proof` is a test node id, and the census asserts
that the file and the function exist. It does not run them; their own
modules do. This is what makes #1260's second criterion ("writes
nothing a CLI command would refuse to write, and never outside the
project") a list a reviewer can read at close (F).

**Options considered** for these routes: no list, with a prefix rule
(`/api/agent/`, `/api/jobs/`) exempting them. A prefix silently admits
the next route under it. **Chosen: every route named**, with no
pattern.

## D. Each case proves its row

A case could name a row its route does not select: a route that passes
`write=True` would still compare equal to a CLI line with `--write`,
and the census would credit the wrong row. Two checks close that.

- **In-process routes.** `_parity_run.py` runs the route with
  `webapp._executor.call` wrapped by a recorder (monkeypatched, so no
  production code changes). Each recorded call is bound with
  `inspect.signature(fn).bind(*args, **kwargs)` and its defaults; the
  verb comes from `results.REGISTRY`'s builder. The case passes only
  if some recorded call's `rows.matching(verb, arguments)` names the
  case's row and no other mode row of that verb. A tier-4 route also
  records its snapshot and its after-write `build_gate` (1272 A); those
  are other verbs and do not count against it.
- **Job routes.** They call no builder in-process (1271 A). The case
  instead takes `_jobs.command_for(body)`'s argument list, drops the
  interpreter prefix, checks it equals the case's `argv`, and parses it
  with the leaf's parser into builder arguments, by the mapping
  `test_invocation_matches_parser.py` uses, before `rows.matching`.
  This check is static, so it runs on every CI leg even when the job
  itself is `slow`.

**Then the comparison**, on two fresh copies of the sample project
(1337's seeded project): the route's status and JSON against
`front.main([*argv, "--json"])` run in-process with stdout captured, as
`test_json_census.py:40-44` already does; the payload compared whole,
less `DIFFERENCES[case.differs]`; the two copies' `tree_state` changes
compared file for file, PDFs by text (1270 S1). In-process is chosen
over a subprocess because this directory may import `cli/` and the
suite already runs 88 or more cases; the job cases are the exception,
since the job is itself a subprocess.

**`slow` cases.** A case that needs LuaLaTeX is `slow`, which CI's
Linux leg deselects (`pyproject.toml`, markers). A row whose only case
is `slow` loses its CI proof, so the census requires a non-`slow` case
for every row except those pinned in `SLOW_ONLY`, expected to be 60
(the redline) and 95 (`figure look --draft`), with 94 if fact T3 shows
`figure look` needs LuaLaTeX. Those rows are proved by the local run
DEVELOPER-AGENTS.md requires before a PR.

## E. `docs/CLI.md`: where each command lives in the webapp

**Options considered:** (a) a column in an existing table, but none
lists every command (`docs/CLI.md:87-91` lists interpreters); (b) a
note under each command's section, which is 68 notes, many sections
covering several leaves (`draft dossier` has 17), and a test that must
find each; (c) one new section with one table. **Chosen: (c)**, a
section "🌐 Where each command lives in the webapp" after "Every
command and flag"'s introduction, one line per row of `rows.py`:

```markdown
| Command | What it writes | In the webapp |
| --- | --- | --- |
| `draft render` | a regenerable output | `POST /api/draft/render` |
| `draft dossier prune` | nothing | shown as the confirmation of `draft dossier prune --apply` |
| `corpus discover` | nothing | not yet: the topic view is postponed (#1277) |
| `init` | -- | CLI only: there is no project to serve until it has run |
```

- "What it writes" is the tier in words (nothing, a regenerable
  output, the corpus as a job, authored content after a confirmation),
  not its number: `docs/CLI.md` already uses "Tier" for interpreters.
- Every cell comes from the data: the label (A), the tier, the cases'
  routes, `NO_ROUTE`'s reason. `_parity_doc.py` renders the section;
  the test compares it with the text between the section's heading
  and the next `##`, and on a mismatch prints the rendered section to
  paste. No generator script, so nothing under `scripts/` needs its
  own tests.
- The page's controls (Render, Redline, Pick) are not named: their
  mapping to routes is owned by #1343's actions table and its vitest,
  and copying it here would give the claim a second owner. One
  sentence says so and links the webapp's own section.
- The section opens with the counts the census pins, as numbers the
  test checks: "88 of the 98 commands and modes have a route; 10 do
  not, and each line says why."

## F. What "parity done" means, and closing the epic

**Parity is done** when all of these hold on `main`:

1. The census passes on the Linux and Windows legs with `NO_ROUTE`
   exactly 4 `CLI_ONLY`, 3 `POSTPONED` (#1277) and 3 `PREVIEW`, and no
   other register: `UNCONVERTED` (S1) is deleted, and #1270's and
   #1272's `NOT_YET` and `DEFERRED` with it.
2. Every case passes on CI, and a local run with `slow` included
   passes, recorded in the closing PR.
3. Every `WEBAPP_ONLY` write names its proof (C).
4. `docs/CLI.md`'s table equals its rendering.

**For #1260**, the closing PR of this issue maps each epic criterion to
evidence in its body, and does not close the epic itself:

| #1260 criterion | Evidence |
| --- | --- |
| All sub-issues closed | the list, with #1277's state (Q1) |
| The webapp writes nothing a CLI command would refuse, never outside the project | every routed write compares its `tree_state` with the CLI's (D); every other write is a `WEBAPP_ONLY` entry with a proof (C) |
| Coverage stays at 100% | the CI runs |
| No new gate; no citekey generated, guessed or rewritten | the census is a test; cases use the sample project's drafts and keys |

The postponed rows are the one gap, and Q1 asks how the epic treats
them. Whatever the answer, the census keeps them visible: a
`POSTPONED` entry cannot be dropped without a route or a `CLI_ONLY`
reason, and the pinned count shows any change.

## Harness facts and other facts to measure

**No harness fact.** The census runs no agent and changes no policy;
the channels and `decide` are measured in `docs/HARNESS.md`, section
"🛂 Approval channels and per-call checks", and in #1335's and
\#1339's plans.

Facts the slices measure before relying on them, recorded in the PR:

| # | Fact | How |
| --- | --- | --- |
| T1 | the static census's time, with `leaves()` and `build_app` | timed in S1; above 5 s, the leaves and the app become one module-scoped fixture shared with `tests/cli/test_census.py`'s |
| T2 | the parity suite's time on the Linux leg under `-n auto` | the CI run of S2 and S3; if it adds more than 3 minutes, the copy fixture becomes a cached template copied per case, measured again |
| T3 | which of rows 94 and 95 need LuaLaTeX | run each with LuaLaTeX hidden from `PATH`; decides `SLOW_ONLY` |
| T4 | whether `enrich --stages seed-topics` runs on the sample in under 10 s without the `enrich` extra | timed on the Linux leg; if not, row 86's run is `slow` and only its static check (D) runs on CI |
| T5 | that the Windows leg's envelope `command` and `tree_state` paths agree between the two sides | S1's first cases on the Windows leg |

## Slices

One PR each, test-first per DEVELOPER-AGENTS.md, every local check
run, and the docs each touches swept. All need #1272 closed.

### S1. The census, its lists and its proof

- **Scope and files:** `tests/feature-parity/_parity_cases.py`,
  `_parity_run.py` (the recorder and the comparison),
  `_parity_exclusions.py`, `_parity_census.py`,
  `test_parity_census.py`, `test_parity_census_proof.py`. #1269's
  existing parity tests rewritten as cases in `_parity_cases_read.py`.
  A temporary register, `UNCONVERTED = {row: (method, path,
  test file)}`, for every row whose parity still lives in
  `tests/webapp/`; the census treats it as routed, checks its route
  exists, and pins its size, which may only fall.
- **Tests first** (`test_parity_census_proof.py`; each plants one fault
  in a copy of the data and asserts the check's message):
  - `monkeypatch.setitem(command_help.HELP, "frobnicate", ("x", {}))`:
    `leaves()` returns `frobnicate` (`_census.py:49-50`), and check 1
    names it. This is the issue's "adding a verb to `HELP` with no
    route and no exclusion fails the test";
  - a planted `Row(number=99, verb="draft frobnicate", tier=1, ...)`
    with no case: check 2 names it with #1269, and with a case whose
    route is not registered, check 4 does;
  - a planted mode row (`when={"frobnicate": True}`) on a routed verb:
    check 2 names it, labelled with its option;
  - a `NO_ROUTE` entry for a routed row (stale); a `CLI_ONLY` entry
    on a tier-1 row; a tier-X row missing from `NO_ROUTE`; a
    `POSTPONED` entry without an issue; an empty reason;
  - an `APIRoute` added to a built app with no case and no
    `WEBAPP_ONLY` entry; a `WEBAPP_ONLY` key for a removed route; a
    `proof` naming a missing test;
  - D's recorder: a fake route that passes `write=True` to a builder
    while its case names the base row fails; the honest one passes;
  - the census itself on today's data, with `UNCONVERTED`.
- **Done:** "Adding a verb to `HELP` with no route and no exclusion
  fails the test (a test proves it)"; the census passes on `main` with
  every exclusion carrying a reason (first half of that item, with
  `UNCONVERTED` still open).

### S2. Tiers 1 and 2 move in

- **Scope and files:** `_parity_cases_read.py` gains the WA-1 parity
  (#1338's block of `test_webapp_corpus.py`, #1342, #1343, #1339);
  `_parity_cases_outputs.py` and `test_parity_outputs.py` take #1270's
  per-route parity; `test_tier2_routes.py` and #1270's static
  row-selection test are deleted, since checks 2 and D replace them;
  rows 8 and 9 move from its `DEFERRED` to `NO_ROUTE`. `UNCONVERTED`
  loses each moved row.
- **Tests first:** each moved case passes under the recorder (D),
  which the old tests did not check; the census's pinned
  `UNCONVERTED` size falls to the tier-3 and tier-4 rows; T2 measured.
- **Done:** tiers 1 and 2 proved by cases; the census's second check
  holds for them with no register.

### S3. Tiers 3 and 4 move in

- **Scope and files:** `_parity_cases_jobs.py`, `test_parity_jobs.py`
  (rows 1, 2, 3, 86, with D's static check and T4);
  `_parity_cases_authored.py`, `test_parity_authored.py` (the 22
  tier-4 routes through `/api/confirm`); `test_tier4_routes.py`
  deleted. `UNCONVERTED` empties.
- **Tests first:** the four job cases' static check on every leg; a
  tier-4 case whose `expect` is stale fails as `409`, proving the
  runner takes it from `/api/confirm`; `SLOW_ONLY` pinned after T3.
- **Done:** every row proved by a case or excluded; "the census passes
  on `main`, with every exclusion carrying a reason".

### S4. The doc table, the pins, and the release (closes #1273)

- **Scope and files:** `UNCONVERTED` and its check deleted;
  `_parity_doc.py`; `docs/CLI.md`'s new section (E);
  `docs/CODE-STANDARDS.md` item 6 ("once they exist" becomes present
  tense, and the census is named); DEVELOPER-AGENTS.md's "Module
  boundaries" gains two sentences: a new verb or mode needs a row in
  `core/policy/rows.py`, then a route with a case or a `NO_ROUTE`
  entry, and the census says which; `docs/ARCHITECTURE.md`'s test
  layout line; CHANGELOG; the MINOR bump and the release.
- **Tests first:** check 7 against a section with one cell changed
  (fails, printing the rendering) and the real one (passes); every
  pinned size of check 6 at its final value.
- **Done:** "`docs/CLI.md` says where each verb lives in the webapp";
  "Line and branch coverage stays at 100%" and the citekey and gate
  item, checked one by one in the PR body, with F's table for #1260.
  Closes #1273.

## Versioning

S1 to S3 are PATCH bumps, each from `main` when its PR opens: they add
and move tests, which DEVELOPER-AGENTS.md counts as PATCH. S4 carries
the issue's one MINOR and its release, as the owner decided for
\#1270 to #1273 (2026-12-01). If the census finds a route that selects
the wrong row, its fix is a PATCH in the slice that found it, with a
CHANGELOG line, and the case is its test.

## Risks, and what the plan rules out

**Boundaries.**

- Nothing under `chitragupta/` changes for the census itself. The core
  never names a route (A, option (a)); the webapp carries no test
  metadata (option (b)); the recorder is a monkeypatch in the test.
- `tests/feature-parity/` imports `cli/`, `webapp/` and the core;
  `tests/webapp/` keeps importing no `cli/` module
  (`test_import_direction_scan.py:30-35`), which is why every test
  that runs `front.main` beside a route moves here and the rest stays.
- C1 and C2 hold for the new modules if the scan reaches `tests/`; the
  per-tier case modules exist so that none passes 250 lines.
- No new gate, no change to `decide`, the guard or a skill. Cases use
  the sample project's drafts and keys
  (`docs/examples/sample-project/papers/bibliography.bib`); no case
  invents a citekey.

**Ruled out:** a `route` field in `core/policy/rows.py`; a prefix rule
exempting a group of routes; a hand-kept list in `plans/` as the
expected map; reading the Markdown tier table at test time; argument
parity as a census check (A); a generator script for the doc table.

**Risks.**

- **A case that compares equal for the wrong reason**, such as both
  sides refusing. The runner requires a 2xx and exit 0 for a case;
  refusal parity stays in the per-tier tests.
- **A route registered conditionally** would let the census pass by
  its absence; the presence assertion in A covers the agent and job
  routes.
- **Suite time** (T2) and **the `slow` gap** (D, T3): bounded by the
  shared fixture and `SLOW_ONLY`'s pin.
- **The hyphenated directory**: a basename collision breaks
  collection. The `_parity_` prefix and S1's `--collect-only` guard it.
- **Drift between `rows.py` and the plans**: deliberate. The census
  reads only `rows.py`; this plan's B table is what was expected on
  2026-12-01, and S4 pins what is true.

## Coverage

Line and branch coverage stays at 100% for Python and for the
frontend. #1273 adds no module under `chitragupta/`, `scripts/` or
the other measured roots (`pyproject.toml:159`), so the census adds
nothing to cover; a route fix found by a case is covered by that case.
`tests/feature-parity/` is test code, outside the measured roots.
Nothing in `frontend/` changes, so vitest's per-file bars are
untouched. The moved parity tests keep covering the route branches
they covered from `tests/webapp/`, which S2 and S3 confirm by the
coverage report showing no line lost.

## Questions for the owner

### Q1. Can #1260 close while the topic view is postponed?

Rows 6, 8 and 9 (`corpus discover`'s views, `--html` and `--app`) have
no route because the owner postponed the topic view (#1260; tier table
R7), and #1277 decides the standalone app's future. #1277 is one of
\#1260's sub-issues, and "All sub-issues closed" is its first
criterion.

- **(a)** #1260 stays open until #1277 is decided and its rows are
  routed or made `CLI_ONLY`.
- **(b)** When #1273 closes, #1277 is taken out of #1260 and the epic
  closes. The census keeps the three rows as `POSTPONED` naming #1277,
  so the gap stays in `docs/CLI.md` and in a pinned count.
- **(c)** Decide #1277 now: the standalone app stays and the topic view
  is not built. The three rows become `CLI_ONLY`, with that reason.

**Decided (owner, 2026-12-01): (b).** When #1273 closes, #1277 is
taken out of #1260 and the epic closes. The census keeps rows 6, 8 and
9 as `POSTPONED` naming #1277, so the gap stays a checked fact in
`docs/CLI.md` and in a pinned count, and the decision the owner
postponed stays postponed.

Nothing else here conflicts with `docs/APPROVAL-MODEL.md` or the tier
table. The one inconsistency inside the tier table, its main table
naming #1269 for rows 21, 31 and 46 while its section E says they need
no page, is fixed there: the main table now says "no page" (owner,
2026-12-01, #1269 read-views Q1).

### Q2. What happens to rows 99 to 103, #1411's rows with no route?

Rows 99 (`draft dossier style`, the read) and 102 (`draft style-notes
show`) are tier 1 with no route and no register. Rows 100 (`draft
dossier style --from`), 101 (`draft style-notes write`) and 103 (`draft
dossier init --style-from`) are tier 4 with no route. #1272 deferred
them to #1181, whose plan had no webapp view; \#1181 is now closed
(v8.3.0), so nobody holds the decision. The census needs each to be
routed or in `NO_ROUTE` with a live reason.

- **(a) Build the five routes in this PR.** Rows 99 and 102 are each
  one `ReadRoute` and `ReadView`, as #1269's are; rows 100, 101 and 103
  are each one `AuthoredRoute` in `webapp/_routes/draft_authored.py`
  with its `Confirmation`, as #1272's 22 are; each gets a case. Parity is
  then complete except for the topic view. Cost: about a day, and the
  PR grows.
- **(b) Open a new issue for them** and list them as `POSTPONED`
  naming it, as rows 6, 8 and 9 name #1277. #1273 stays the census
  only. Cost: a known gap, checked and pinned like #1277's.

**Recommended: (a).** The five are the same shape as the 22 routes
already built, and the owner's ask for this PR is that parity holds
both ways; (b) leaves a hole in it for a reason that has expired.

**Decided (owner, 2026-12-05): (a).** The five routes are built in this
PR, each with its case; `NO_ROUTE` holds no row from #1411.

### Q3. May a terminal agent run `draft dossier pick --apply`?

A pick is "a passage a person chose" (`_picks.py`'s docstring), and
when no outline exists `add_pick` first writes the draft's skeleton,
which is row 98's write, refused to the agent because the outline holds
the person's picks (#1272, refresh item 5). Today an agent cannot pick
at all: no CLI verb exists.

- **(a) Row 106 is `refused=True`.** A person runs it in a terminal;
  `decide` denies it to every agent, as row 98, whatever the scope.
  The webapp's pick is unchanged (a person's click).
- **(b) Row 106 is an ordinary tier-4 write.** An agent may run it
  after the person approves the call, and may then fill the outline
  with picks it chose.

**Recommended: (a).** It keeps what a pick means, and matches row 98's
reason; an agent that wants a passage cited already has the dossier's
evidence and the draft itself.

**Decided (owner, 2026-12-05): (b), for drafts that already have an
outline.** The convention that an agent never creates `outline.md`
still holds: an agent's pick on a draft with no outline is refused,
as row 98 is (item 11). Row 106 is not `refused`.
