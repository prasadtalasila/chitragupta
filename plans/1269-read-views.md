# WA-3: a webapp view for every CLI verb that only reads (#1269)

Status: **approved by the owner on 2026-12-04**, after a refresh of that
day against `main` at `fee913e6c` (7.9.1; WA-1 closed by #1389). One PR
and one MINOR release for the whole of #1269 (owner, 2026-12-04).

**Outcome: closed by the PR for #1269.** What changed on the way:
the refresh below (one PR, `write_scope=READ` on the five WA-1 routes
that lacked it, the flat `webapp/_paths.py`, WA-1's `422` sentence,
the `screens/` directory); the owner's decisions at S7 (items 10 to
12); and what the slices found. S1 registered 39 core calls in
`webapp/` that stay off the executor, each with its reason (42 once
S3 and S4 added the routes' own), and `DIFFERENCES` is empty: no
case needed a field left out, `dossier list`'s `draft` included. S2
kept the memos' upper-case names (`_READ_ONLY_MEMO`, `_MEMO`) though
each is now one rebound tuple, and the config stamp answers `409`.
S3 chose the bounds: strings 1 to 512 characters (`MAX_PATH`), lists
at most 64 items, counts 1 to 10,000, `chars` at most 20,000 and a
figure's `width` above 0 and at most 10,000. S4's T2
measurement found a long-running process missing embeddings another
process added, so `overlap_chroma.built_collection` now forgets
chromadb's cached index before it opens one. S4 also fixed `review
digest` printing an unverifiable run's citekeys as a tuple. T1 to T4
are recorded under "Facts to measure first".

## Refresh of 2026-12-04: what shipped differently

WA-1 landed after this plan was written. Where what shipped differs
from what the sections below assumed, this list holds, and the sections
are read through it.

1. **One PR for the whole issue.** The owner's rule of 2026-12-02
   ("one per issue") replaces "one PR each" in Slices and Versioning.
   S1 to S7 become commits on one branch, `wa-1269`. A fresh subagent
   builds one slice or two, and the full suite runs after each slice.
   At most two subagents run at once. The one PR carries 7.10.0, the
   issue's MINOR, and its release. The tag waits for the owner's
   say-so.
2. **Seven of the twelve WA-1 routes already pass
   `write_scope=READ`** (`drafts.py`, `book.py`, `review.py`). Four
   tier-1 routes do not: `corpus.py`'s ledger and search, and
   `paper.py`'s `tldr/show` and `figures`. S1 adds `READ` to those
   four, and to `GET /api/paper`, which is not a tier-1 row but makes a
   core call all the same.
3. **`webapp/_paths.py` already exists, flat, not under `_routes/`.**
   It holds `MAX_PATH`, `book_problem` and `refused(request, allowed,
   *, draft=, book=)`. `refused()` turns an undeclared query key, a bad
   draft or a bad book into `422 {"detail": "<sentence>"}`. S3
   extends this file and creates no `_routes/_paths.py`. 1270 B's
   `confined()` and its `PROJECT` area go here too, beside
   `refused()`, and #1270 adds `OUTPUTS` and `RENDERED` to the same
   file.
4. **The `422` shape follows what shipped.** WA-1 routes declare
   `Annotated[..., Query()]` parameters and call `refused()`. A query
   model with `extra="forbid"` would answer an unknown key with
   FastAPI's list-shaped `detail` instead. `ReadRoute` keeps its query
   model, since that is how 28 routes fit C2's 250 lines. Its one
   handler runs `refused(request, model.model_fields, …)` before
   validation, though, so every read route refuses `?write=true` with
   the same body. B's step 1 changes to match.
5. **The core state is unchanged.** On `main`, `_READ_ONLY_MEMO` is
   still a dict (`retrieval_cache.py:103`, `.update` at `:126`), and
   `_NOTED` is still per process (`acronyms.py:16`). There is no
   `results.once` and no config stamp in `_executor.py`. S2 stands as
   written.
6. **The executor exists as planned.** `chitragupta-core` provides
   `call()` and `submit()`. As the owner decided on 2026-12-02, it
   does not wait for a running read at shutdown
   (`shutdown(wait=False, cancel_futures=True)`). Point 5 (C) adds
   nothing.
7. **The front end has a `screens/` directory.** The landing,
   explorer, reader, steps and book screens live in
   `frontend/src/screens/`. The screen table is
   `frontend/src/shell/screens.ts`, and payload calls go through
   `frontend/src/api/client.ts`'s `getPayload(url, validator)`. So
   `CommandsScreen.vue` goes in `screens/`, the `commands/` directory
   keeps the view, form and report, and `api/commands.ts` calls
   `getPayload` (E).
8. **`tests/feature-parity/` does not exist yet**, but
   `test_import_direction_scan.py:34` already names it as a layer. The
   WA-1 parity assertions are still in `tests/webapp/test_webapp_corpus.py`,
   `test_webapp_explorer.py` and `test_webapp_steps.py`.
9. **`GET /api/draft/gate` takes `book` as well as `draft`** (#1400,
   7.9.1). Exactly one of the two must be given. For a book, the route
   gates the `book.tex` in the book's rendered mirror
   (`draft_relpath(book_tex(book))`). The CLI has no `--book`: its
   equivalent is `draft gate <that path>`. This affects two things:
   - **Agreement test (B).** `book` is a query field with no parameter
     in the leaf's spec. It goes in a short register of route-only
     fields, each with its reason. Every other such field still fails.
   - **Parity case (F).** Row 10 gets a second case. Its CLI side runs
     `draft gate` on the resolved `book.tex`, and its route side sends
     `?book=`.

   The page's form for row 10 offers `book` as a second, exclusive
   field. `CommandForm` shows it only because the register names it.

10. **Decided by the owner at S7 (2026-12-04).**
    - `scripts/api-codegen.ts` copies
      `assets/schemas/webapp/read-views.json` to
      `params/read-views.json`, so `READ_VIEWS` holds the 40 views and
      the test that renders every entry runs over them.
    - `content/chroma/` is the no-write test's fourth named exception
      (G, decision 8): chromadb rewrites it whenever a process opens
      the index, and the CLI does the same.
    - `draft gate`'s file argument has a help string, carried by its
      `Invocation`'s `Positional`, which the gate's usage and
      `param_spec._by_hand` both print.
    - `ReadView.single` names a query field the route takes once
      although the leaf's parameter repeats: the gate's `draft`, whose
      spec says `paths` is `many`. The generator writes it,
      the agreement test fails on a field that should be named and is
      not, or is named and should not be, and `fields.ts` draws one
      text box for it.
    - FastAPI's list-shaped `422` detail reaches the page as each
      entry's last `loc` part and `msg`, joined by a semicolon, and
      `CommandForm` shows each under the field it names.
11. **The owner's other answers of 2026-12-04, recorded with no code.**
    `corpus discover`'s `nargs=2` options stay `many: true`. A changed
    `config.toml` also refusing the agent's draft-watch gate runs with
    `409` is accepted. T1 is recorded below, and the process pool it
    calls for is #1403.
12. **What S7 found.** The screen's side pane is a new `commands` pane
    (default 260px, minimum 200px), saved under
    `chitragupta.layout.commands.commands`, since each side pane
    belongs to one screen. The report's scrolling table and JSON are
    focusable, since `axe` finds a scrolling region a keyboard cannot
    reach a serious finding at 1024 and 375px. A step's command opens
    its view with the draft in the view's `draft` field, or `drafts`
    for `draft style`, from the payload's `draft`, never composed.

The line numbers in sections B to D were checked on 2026-12-01. Of
them, only items 3, 5 and 6 above were checked again on 2026-12-04.
S1 checks the rest before it relies on them.

Written on branch `1335-harness-approval-facts` (`38e6853db`, whose
code matches `origin/main` at `0a9139079`, 7.5.2), after the other
thirteen plans. It is the second half of #1269; the first, the tier
table, is [plans/1269-tier-table.md](1269-tier-table.md), approved on
2026-12-01. It builds on [1335](1335-agent-session.md) (`rows.py`,
`write_scope=`), [1337](1337-paper-pane.md) (the core executor, the
`Refusal` handler, `tree_state`), [1338](1338-corpus-pane.md) (the
route convention), [1339](1339-draft-scope.md),
[1342](1342-landing-explorer.md) and [1343](1343-steps-rail-subway.md)
(the tier-1 routes they pull forward),
[1270](1270-regenerable-outputs.md) (the `_routes/` layout,
`confined()`) and
[1273](1273-parity-census.md) (the `tests/feature-parity/` layout and
`Case`). None is redefined; where this plan builds something a later
plan expected to build, it says so.

**Written for** whoever implements #1269, one PR at a time, and for the
owner, whose answer of 2026-12-01 to the one question is recorded at
the end.

**Assumed:**

- \#1261 is closed as its nine sub-plans describe. #1275 and #1276 are
  merged: each registered verb has
  `assets/schemas/<group>/<verb>.schema.json`, a generated TypeScript
  type and a standalone validator under `frontend/src/api/generated/`.
- The earlier plans' questions are decided (owner, 2026-12-01):
  **#1342 Q2 (a)** (#1342 built row 13's route); **#1342 Q1 (a)** and
  **#1343 Q1 (a)** (their new views are options of rows 4, 13 and 44,
  so no row is added and the generated specs carry the options);
  **#1336 Q1 (a)** and **#1338 Q1 (a)** (the new keys join the Safari
  check made by hand on a Mac; `Ctrl+K` alone reaches search).
  \#1335 Q1, #1339 Q1 and Q2, #1270 Q1, #1271 Q1, #1272 Q1 and Q2 and
  \#1273 Q1 change no route, row or test here; #1272 Q2 removed the
  upload routes, which were never read views. Row 98, `draft dossier
  skeleton` (#1272), is tier 4 and always denied, so it has no view
  here.

**Not covered here:** every write route (#1270 to #1272); the census
over every row and route, and `docs/CLI.md`'s "where each verb lives"
table (#1273); `corpus discover`'s views (#1277, R7); a process pool,
which this plan measures but does not build (C, point 6).

## Intent

A person inspects the corpus, a draft, a book and the review aids from
the page and gets the terminal's answers. Every tier-1 row that has a
view gets an authenticated `GET` that calls the CLI's builder
in-process under the `read` scope and returns its payload unchanged.
One generic `CommandView` shows them all: a form generated from the
command's parser and a report drawn from the payload's shape. Tests
prove each route equals the CLI's `--json`, under concurrent requests
and across a corpus change; that every core call runs on the one
executor with the root explicit; and that nothing under the project
changes but the three named caches and `content/chroma/`.

## Decisions this plan builds on

From #1269's body (owner, 2026-11-28 and 2026-12-01) and the tier
table; not reopened here.

1. **One authenticated `GET` per tier-1 row that has a view**, all but
   `corpus discover` (R7), plus the unfiled views of the three
   always-filing aids (rows 61, 81, 84); the CLI's core function,
   its payload typed by #1276, no logic copied into `webapp/`.
2. **Arguments are built by hand** from the validated request, never
   generated from the parsers; the form is never the security boundary.
3. **Every route passes the `read` scope to the builder** (tier table
   C3 and E; 1335 D's `write_scope=`).
4. **One generic `CommandView`** (`CommandForm.vue` plus a report),
   driven by the payload; no view per verb.
5. **`CommandForm.vue` comes from each `build_parser()`**: a generated
   spec per command beside #1276's schemas; a test pins the private
   `_actions` attributes it reads; the spec shapes the form only.
6. **Thread safety:** one core executor in arrival order; the root
   always explicit, no `chdir`; memos kept and staleness-tested,
   `_READ_ONLY_MEMO` stored as one value; reads take no lock; a
   disconnected client's call finishes and is dropped; a process pool,
   measured first, never a thread pool.
7. **Parity tests in `tests/feature-parity/`**, with concurrency and a
   corpus change; the one test directory that may import `cli/` and
   `webapp/` (`tests/test_import_direction_scan.py:30-35`).
8. **The no-write test snapshots `content/` and `papers/`**, excluding
   by name `retrieval_index.json`, `retrieval_passage_index.json` and
   `content/overlap/` (tier table Q2, R6), and, since 2026-12-04
   (owner), `content/chroma/`, which chromadb rewrites whenever a
   process opens the embedding index, as the CLI does.
9. **One MINOR, on the last PR**; earlier PRs are PATCH; not part of
   \#1261 (owner, 2026-12-01).

**One wording reconciled.** #1276's body says the webapp "validates a
submitted form against the generated parameter spec"; #1269's, later
and narrower, says the spec "shapes the form only" and the server
validates. This plan keeps #1269's, and B's agreement test fails when
a route's model and its spec disagree, so the two cannot drift.

## A. Which rows, and who routes them

The tier table has 41 tier-1 rows (B1). Twelve already have routes
from WA-1 plans, each built "in #1338's convention" for #1269 to adopt;
\#1273 expects the same split (1273 B, "What the census expects").

| Rows | Command | Route | Built by |
| --- | --- | --- | --- |
| 4, 33 | `corpus ledger`, `draft retrieve search` | `GET /api/corpus/ledger`, `/api/draft/retrieve/search` | #1338 B (#1342 C adds ledger options) |
| 29 | `draft dossier list` | `GET /api/draft/dossier/list` | #1339 D |
| 13, 57, 58 | `dossier status`, `tldr show`, `figures` | `GET /api/draft/dossier/status`, `/tldr/show`, `/figures` | #1342 C (#1343 D adds `steps`) |
| 10, 23, 69 | `draft gate`, `dossier outline`, `review synthesis` | `GET /api/draft/gate`, `/api/draft/dossier/outline`, `/api/review/synthesis` | #1343 D |
| 42, 44, 50 | `spec show`, `spec status`, `unit status` | `GET /api/draft/spec/show`, `/spec/status`, `/api/draft/unit/status` | #1343 D |
| 5, 17, 19, 24, 26, 28, 35, 40, 45, 48, 54, 55, 62, 63, 65, 66, 67, 71, 73, 75, 77, 79, 89, 92, 96 | the other 25 | B | **this plan** |
| 61, 81, 84 | the always-filing aids, unfiled | B | **this plan** |
| 6 | `corpus discover` | none before #1277 (R7) | -- |
| 21, 31, 46 | R3's dry runs | none: no page (tier table B and E; Q1, decided) | -- |

So this plan adds **28 routes** and gives all **40 views** a
`CommandView`, a parity case, the `read` scope and the no-write test.
Row 35 (`draft retrieve evidence`) names #1261 too, but no WA-1 plan
routes it (#1337 reads the passage ladder instead, 1337 B).

**In the twelve WA-1 routes this plan changes three things only:**
each passes `write_scope=scope.READ` (none does: #1338 B left "the
scope-guard wiring for routes" to #1269, and #1343 D relies on never
passing `write`); their parity tests move into `tests/feature-parity/`
as cases (F), asserting the same, while their `422`, token and
confinement tests stay in `tests/webapp/` (1273 B); and they join the
read-views table (E).

**Rows 21, 31 and 46.** #1269's body says "all but `corpus discover`";
the tier table's section E, canonical by the same body, excludes "the
previews of R3, which need no page of their own", and #1273 lists them
as `PREVIEW`. The owner decided they get no route, as E says, and the
tier table's main table now says "no page" for them (Q1).

## B. The routes

**Layout.** `chitragupta/webapp/_routes/`, the package #1260 names for
\#1269 and #1270 adopts (1270 A, decision 2). #1270 S1 was written to
create `_routes/__init__.py` and `_paths.py`; #1269 lands first, so S3
here creates them and #1270 S1 adds its modules beside them. The WA-1
routes stay in their flat modules (`webapp/corpus.py`, `drafts.py`,
`papers.py`, `review.py`, `book.py`), as #1270 also leaves them.

| Module | Holds |
| --- | --- |
| `_routes/_reads.py` | `ReadRoute`, the one handler, registration |
| `_routes/_paths.py` | `confined()`, with the `PROJECT` area only |
| `_routes/read_views.py` | `VIEWS`: each of the 40 views' path, leaf and fields (E) |
| `_routes/draft_reads.py` | rows 17 to 55 |
| `_routes/review_reads.py` | rows 62 to 79; 61, 81, 84 unfiled |
| `_routes/project_reads.py` | rows 5, 89, 92, 96 |

**Naming** is #1338's convention as 1270 A extends it: layer and verb
as the path; a flag-selected mode adds a segment (row 92 is
`/api/figure/sync/check`, beside #1272's `POST /api/figure/sync`); an
always-filing aid's path is shared, `GET` showing, #1270's `POST`
filing.

**One handler shape.** A route is data, so each module stays under
C2's 250 lines (`docs/CODE-STANDARDS.md`, "The binary rules"):

```python
@dataclass(frozen=True)
class ReadRoute:
    path: str                                # "/api/review/coverage"
    query: type[BaseModel]                   # extra="forbid", bounded
    builder: Callable[..., dict]             # the registered builder
    arguments: Callable[[BaseModel], dict]   # hand-written per route
    hidden: tuple[str, ...] = ()             # its NOT_YET_PRINTED
```

The one handler in `_reads.py`:

1. `refused(request, query.model_fields, draft=…, book=…)` from
   `webapp/_paths.py` refuses any unknown key, so `?write=true`,
   `?formats=` and `?log=` all get WA-1's `422 {"detail": …}` before
   the core runs (refresh, item 4). FastAPI then validates the rest
   against `query`, a query parameter model
   (`Annotated[Model, Query()]`, supported by the pinned FastAPI 0.165);
2. `arguments(model)` builds the keyword arguments by hand, confining
   each path;
3. `await _executor.call(request, builder, **arguments,
   write_scope=scope.READ)` (1337 C; 1335 D);
4. returns `printed(payload, hidden)` (`core/results.py` after #1342
   S1), so the body equals the CLI's stdout. A refusal reaches #1337's
   handler: `exc.http_status` and `refusal_document(exc)`.

**Arguments** use the builder's parameter names (as 1270 A), so a test
checks them against `inspect.signature`. Strings are 1 to 512
characters, lists at most 64 items, integers keep the CLI's floor with
a ceiling (`k` 10,000, `chars` 20,000). A value the CLI takes and a
bound refuses is a webapp-only `422`, listed in the route's test.

**Paths.** `confined(value, field, within)` is 1270 B's function, built
here with its first area, `PROJECT`, as specified there: joined to
`config.PROJECT_ROOT`, checked by `config.resolves_inside`
(`core/config_path.py:25`), returned relative to the working
directory. #1270 S1 adds `OUTPUTS` and `RENDERED`. A draft outside
`content/` reaches the core, whose `OutsideContentDir` (403) answers as
the CLI does. #1343's routes refuse a bad draft with `422` through
`draft_problem`; they stay as built.

**The 28 routes.** "Never" lists arguments the route rejects: each
selects a write row (tier table B) or only changes printing.

| Row | Route | Query | The route sets | Never |
| --- | --- | --- | --- | --- |
| 5 | `GET /api/corpus/topics` | `topic` | -- | -- |
| 17 | `GET /api/draft/dossier/versions` | `draft` | `as_json=True`; hides `NOT_YET_PRINTED` (`_versions_commands.py:55`) | -- |
| 19 | `GET /api/draft/dossier/sections` | `draft`, `citekeys` | -- | `write` |
| 24 | `GET /api/draft/dossier/brief` | `draft`, `citekeys` (list), `section`, `check` | -- | -- |
| 26 | `GET /api/draft/dossier/acronyms-suggest` | `draft` | -- | `apply` |
| 28 | `GET /api/draft/dossier/check-evidence` | `draft`, `score` | -- | -- |
| 35 | `GET /api/draft/retrieve/evidence` | `query`, `citekey`, `chars`, `windows` | -- | `log`, `origin` |
| 40 | `GET /api/draft/style` | `drafts` (1 to 64), `language` | -- | -- |
| 45, 54 | `GET /api/draft/spec/align`, `/api/draft/registry/check` | `book` | -- | -- |
| 48 | `GET /api/draft/unit/contract` | `book`, `unit`, `sources` (list) | -- | -- |
| 55 | `GET /api/draft/registry/excerpt` | `book`, `unit` | -- | -- |
| 62 | `GET /api/review/verbatim/overlap` | `draft`, `citekey`, `n` | -- | -- |
| 63 | `GET /api/review/verbatim/scan` | `draft`, `min_run`, `gap`, `limit` | hides `allowlist` (`_scan_cmd.py:36`) | `write`, `formats` |
| 65 | `GET /api/review/verbatim/recheck` | `draft`, `baseline` | -- | -- |
| 66 | `GET /api/review/verbatim/locate` | `citekey`, `phrases` (1 to 64) | -- | -- |
| 67 | `GET /api/review/coverage` | `draft`, `queries` (1 to 64), `k` | -- | `write`, `formats` |
| 71 | `GET /api/review/figure` | `draft` | hides `NOT_YET_PRINTED` (`figure_layout/__init__.py:185`) | `write`, `formats` |
| 73 | `GET /api/review/uncited` | `draft`, `genre` | -- | `write`, `formats` |
| 75, 77, 79 | `GET /api/review/quotation`, `/support`, `/union` | `draft` | -- | `write`, `formats` |
| 61 | `GET /api/review/provenance` | `draft` | -- | `formats` |
| 81 | `GET /api/review/agenda` | `draft` | -- | `accept`, `baseline`, `formats` |
| 84 | `GET /api/review/digest` | `draft` | -- | `baseline`, `formats` |
| 89 | `GET /api/doctor` | none | `root=config.PROJECT_ROOT` (C) | -- |
| 92 | `GET /api/figure/sync/check` | `paths` (0 to 64) | `check=True` | -- |
| 96 | `GET /api/figure/check` | `figure`, `page`, `width`, `layout` | -- | -- |

The builders are those `results.REGISTRY` holds (for example
`build_coverage`, `core/review/citation_coverage.py:164`;
`build_verbatim_scan`, `_scan_cmd.py:93`). `genre`, `page` and `layout`
are `Literal`s of choices read from the core (`GENRES`, `PAGES`,
`layout_names()`), never copied. Under `read` the guard runs rows 61,
81 and 84 with filing off (1335 D, "What admits a write row"), so each
payload is what the CLI prints with `CHITRAGUPTA_WRITE_SCOPE_FILE`
naming a file that holds `read`.

**Agreement.** `tests/webapp/test_read_views.py` reads `VIEWS` (E) and
the generated specs (D), and fails when a view's path is not a
registered `GET`, or a registered `GET` calling a builder has no view;
when a query field maps to no parameter of the leaf's spec, or its
`Literal` differs from the spec's `choices`; or when a field's builder
argument is in any write row's `when` for that verb in
`core/policy/rows.py` (1335 B): the static half of "no route selects a
write", beside the guard's dynamic half.

## C. Running core calls in-process: the six points

**Point 1, one core executor.** It exists: #1337 C's
`webapp/_executor.py`, `call(request, fn, /, *args, **kwargs)` on one
thread named `chitragupta-core`, and #1339's `submit(fn, *args)` on the
same thread. No second one is built. The claim "every in-process core
call runs on it" is proved twice:

- **dynamically**, by F's recorder, which wraps every builder in
  `results.REGISTRY` (monkeypatched) and notes the thread, the scope in
  effect (`scope.load()`) and the bound arguments. Every case must
  record a call, each on `chitragupta-core` and under `read`;
- **statically**, by `tests/webapp/test_core_calls_scan.py`: an `ast`
  walk of `chitragupta/webapp/` that fails when a function imported
  from `chitragupta.core` is called other than as an argument to
  `call` or `submit`, unless it is in a short register of pure helpers
  run on the loop (`printed`, `refusal_document`, `resolves_inside`,
  `draft_problem`, the `scope` constructors), each with its reason.

**Point 2, the root always explicit.** The core fixes the root at
import, from `CHITRAGUPTA_PROJECT` or the nearest `config.toml` above
the working directory (`core/config.py:52-85`), and resolves a
relative draft against the working directory (for example
`core/draft/style_check.py:59`). So the server never calls `chdir` (the
same scan fails on `os.chdir`, `Path.cwd` or `os.getcwd` in `webapp/`
but `confined()`'s one `getcwd`, 1270 B); every path is confined
against `config.PROJECT_ROOT`; and `doctor`, the one builder taking
the root (`core/doctor.py:252`), gets `config.PROJECT_ROOT` where the
CLI passes `Path.cwd()` (`cli/doctor.py:30`). F runs the CLI from the
root, where the two agree. **The test** (S1) builds the app with the
working directory moved to `content/drafts/`: `doctor`, `review
coverage` and `draft style` still answer as the CLI from the root, and
the recorder shows `build_doctor` got the root.

**Point 3, memos kept and staleness-tested.** A census of the core's
process-level state finds more than the four memos #1269 names. Each
is classified below, and `tests/core/test_process_state.py` keeps it
true: an `ast` walk of `chitragupta/core/` for module-level names a
function mutates (`global`, subscript stores, `update`, `add`,
`append`, `setdefault`, `pop`, `clear`), `functools.cache` and
`lru_cache`, and module-level `MemoisedJson(...)`, failing on any not
in its register. A memo added later fails until someone says why it is
safe in a long-running process.

| State | Where | Keyed on | Read route reaches it | Verdict |
| --- | --- | --- | --- | --- |
| `_READ_ONLY_MEMO` | `core/draft/retrieval_cache.py:103` | the rows' fingerprints | yes | kept; **one value** |
| `_MEMO` | `core/draft/retrieval_spelling.py:32` | the index object | yes | kept; one value |
| `_PAGES` | `core/review/overlap_source_text.py:26` | the parsed file's key | yes | kept |
| `MemoisedJson._memo`, two instances | `core/draft/_json_cache.py:24` | path, size, `st_mtime_ns` | yes | kept |
| `_NOTED` | `core/draft/acronyms.py:16` | a path | yes | **per call** |
| `_toml` | `core/config_load.py:16` | read at import | yes | **guarded** |
| `_FAILED` | `core/corpus/discover/_resolve.py:98` | the loader | no: `discover` only (R7) | kept; revisit with #1277 |
| `_handles`, `load_reranker` | `core/corpus/enrich/_index_reader.py:23`, `core/corpus/reranker.py:16` | path, model id | no: enrich and `discover` | kept |
| four `functools.cache` | `envelope.py:35`, `figure_layout/_tips.py:61`, `render_output/_unicode.py:35`, `bib_latex.py:29` | shipped files, the code's version | yes | constant |
| `REGISTRY`, `INVOCATIONS` | `core/results.py:51`, `:55` | filled at import | yes | registries |
| Docling converters, worker device | `pdf_text/_converter.py:20-21`, `_worker.py:9`, `enrich/_docling_pool.py:48-49` | -- | no: subprocess (#1271) | pipeline only |

- **One value.** `_READ_ONLY_MEMO.update(key=key, index=index)`
  (`retrieval_cache.py:126`) writes two entries, so another thread
  could read a new key with an old index. It becomes
  `_read_only_memo: tuple | None`, rebound in one assignment;
  `_MEMO.update(index=…, vocabulary=…)` (`retrieval_spelling.py:68`)
  has the same split and the same fix. One executor makes neither race
  reachable; one value keeps them right if point 6 ever adds a process.
- **Once per call.** `_NOTED` says "acronym file skipped" on the first
  call of the process only; the CLI says it on every run, so a second
  route call's `notes` would differ. Options: key it on the file's
  stamp (still hidden from later calls); drop it (repeats per file read
  within a call); a per-call scope. **Chosen: per call.** The wrapper of
  `results.command` already opens a per-call sink
  (`core/results.py:117`); it gains a per-call `ContextVar` set and
  `results.once(key) -> bool`, which `acronyms._load` uses. Nested
  builders share the outer call's set.
- **`config.toml`.** The CLI reads it on every run; the server read it
  at start. Options: `importlib.reload(config)`, which leaves every
  value another module derived at import stale; silence, which breaks
  the parity rule; a refusal. **Chosen: refuse.** `call` and `submit`
  compare `CONFIG_PATH`'s size, `st_mtime_ns` and SHA-256 with the
  stamp `build_app` took, and raise `Conflict` (409): "config.toml
  changed after the webapp started. Restart `chitragupta webapp` to use
  the new settings." The SHA-256 keeps a same-bytes rewrite quiet.

**Point 4, reads during a sync.** Read builders take no lock
(`ledger.read_connection`, 1337 B), and #1271's runner holds nothing
on the executor (1271 A). F holds the pipeline lock in a child with
`tests/lock_holder.py`'s `hold` and compares every read with the CLI's
under the same lock.

**Point 5, a disconnected client.** Built and tested in 1337 C.

**Point 6, a slow command.** Not built here. Fact T1 measures the delay
a read sees behind `review support`, which builds an `Entailer` and
loads its model on every call (`core/review/entailment.py:89`, `:126`),
and behind a cold `review verbatim scan`. If the 95th-percentile delay
of a queued `GET /api/doctor` exceeds 5 s on the owner's corpus, S4's
PR records it and a separate issue is filed for the process pool, as
1270 F does for a render.

## D. The parameter spec generator

**Where it lives.** argparse is `cli/`'s, and `webapp/` may not import
`cli/`, so:

- `chitragupta/cli/param_spec.py` (new) holds the leaf walk and the
  spec builder. The walk is `tests/cli/_census.py:20-51` (`_parser`,
  `_walk`, `leaves`), moved unchanged and re-imported there, so the
  census, `test_invocation_matches_parser.py` and the generator share
  it. Only that walk reaches every leaf: some have `build_parser()`,
  some only `add_parser(verbs)` (`cli/figure/check.py`), and `draft
  gate` parses by hand (`cli/draft/gate.py:42-46`).
- `scripts/gen_schemas.py` (#1276) gains a step writing
  `assets/schemas/<group>/<verb>.params.json` per leaf beside its
  schema, and `assets/schemas/webapp/read-views.json` from `VIEWS`, and
  copies both under `frontend/src/api/generated/params/`, inside the
  coverage exclusion (`frontend/vite.config.ts:75`). #1276's freshness
  check and `test_wheel_contents.py` cover them.

**The spec**, one per leaf: `leaf`, `help`, and per parameter `dest`,
`flag` (or `null` for a positional), `kind` (`str`, `path`, `int`,
`float`, `bool`), `many`, `required`, `choices`, `default`,
`default_from` and `help`.

**What it reads.** `parser._actions`; on each action `option_strings`,
`dest`, `nargs`, `default`, `type`, `choices`, `required`, `help`, and
its class: `_StoreAction` gives its `kind`, `_StoreTrueAction` and
`_StoreFalseAction` `bool`, `_AppendAction` `many`; `_HelpAction` and
`--json` are dropped. `nargs` of `*`, `+` or a number sets `many`; `?`
clears `required`. These are all the classes `chitragupta/cli/` uses
today (91 `store_true`, 6 `append`, 1 `store_false`, plus `help` and
`version`).

**Types.** A `type` callable maps by a table: `int` and the
bounded-integer parsers to `int`; `float` and `figure check`'s
`_points` to `float`; `Path` to `path`; `None` to `str`, or `path` when
the leaf's `Invocation` says `kind="path"` (`core/invocation.py:11`).
A callable not in the table raises, naming leaf and option.

**Defaults.** A literal default is recorded for display. An option the
`Invocation` declares with `config_default` is recorded as `"default":
null, "default_from": "config"`, since its value comes from
`config.toml` when it runs and would otherwise be the developer's.
`None` stays `null`. The form never sends a default: an empty field is
the CLI's omitted flag.

**`draft gate`**, the one leaf with no parser (`PARSED_BY_HAND`,
`tests/cli/test_invocation_matches_parser.py:16`), is built from
`results.INVOCATIONS["draft gate"]` and `command_help`. A second leaf
without a parser fails the generator.

**The pinning test**, `tests/cli/test_param_spec_argparse.py`: a probe
parser with one action of each class; every attribute read exists with
the expected type and value; the classes are the ones the table names;
the probe's spec equals a pinned dictionary; and every action class on
any leaf's parser is in the table. An argparse change fails CI on each
supported interpreter (3.12 up, `pyproject.toml:13`) instead of
drawing a wrong form.

## E. `CommandView` and `CommandForm`

**The read-views table.** `_routes/read_views.py`'s `VIEWS` holds one
`ReadView(path, leaf, fields)` per view, 40 in all, `fields` mapping
each query name to its spec `dest` (#1338 uses `q` for `query` and
`list` as an alias). It is data: WA-1's handlers stay in their modules,
B's agreement test proves each entry, and the generator writes it to
`read-views.json`, so the page lists no command by hand.

| Path (`frontend/src/`) | Holds |
| --- | --- |
| `commands/CommandsScreen.vue` | views by layer, the selected view, the Agent host |
| `commands/CommandView.vue` | one view: form, Run, the result's states |
| `commands/CommandForm.vue` | the form, from a spec filtered to the view's fields |
| `commands/PayloadReport.vue`, `report/*.vue` | the generic report |
| `commands/fields.ts`, `report.ts` | pure: spec to fields, values to a query and back; payload to a render tree |
| `commands/specs.ts`, `api/commands.ts` | lazy `import.meta.glob` of the specs; `getView(path, query)` through #1336's `request`, checked by the generated validator |

**`CommandForm.vue`.** One control per field by kind: text box (`str`,
`path`), number box, switch (`bool`), select (`choices`), repeatable
list (`many`). Each has a label from its flag or dest, its `help` wired
by `aria-describedby`, `required`, and "Default: 5" or "Default: from
config.toml" as a hint. A `draft` or `book` field suggests the paths
`GET /api/draft/dossier/list` returns, strings from a payload, never
composed. The page checks presence and number syntax only; a `422`'s
detail shows under the field it names.

**`PayloadReport.vue`.** Options: the CLI's text (in `cli/`, which
`webapp/` may not import); a component per verb (the issue rejects
it); a renderer driven by the payload's shape. **Chosen: the last.**
`report.ts` makes a list of objects with shared keys a table (columns
in first-seen order, virtualised past 200 rows with #1337's
`@tanstack/vue-virtual`), a list of scalars a list, an object a
description list to depth four and a `<pre>` of its JSON below, a
scalar its text; keys become labels by one rule (`retrieval_calls`,
"Retrieval calls"). The envelope's `verb` and `version` are hidden; its
`command`, the CLI line the core built, sits in a closed "Command"
disclosure with a copy button; `notes` follow the report. Text is text:
no `v-html`, no Markdown; the page ranks, counts and filters nothing.

**States:** idle, loading (`aria-busy`, single-flight as #1343 H), a
refusal (`refusal.message`), empty ("Nothing to report" when every list
is empty), offline (#1336's connection store). A result for values no
longer in the form is dropped. A vitest test renders `CommandView` for
every `read-views.json` entry, and one fails when a file under
`commands/` is named after a verb.

**The screen**, one row in #1342 A's `shell/screens.ts`:

| Route | Screen | ≥1200px | 900–1199px | <900px tabs | Storage |
| --- | --- | --- | --- | --- | --- |
| `/#/commands/:leaf(.*)?` | commands | list, view, Agent | view, Agent; list in a `Sheet` | Commands, Agent | `commands` |

The list has #1342 I's 200px minimum. The form's values ride on the
query in a fixed key order (`fields.ts`), so a view is linkable and
survives a reload; opening a link fills the form and runs nothing.
`Ctrl+Enter` runs it (#1261's "Act on the focused item").

**The ways in** stay inside the approved wireframes: "All commands"
under the landing's Continue list; "Check the toolchain" in #1342's
Health sheet, which left `doctor` out, to `/#/commands/doctor`; and in
\#1343's step bodies, each read command a task names opens its view
with the draft filled in. A top-bar button was considered and set
aside, since it changes the approved top bar (#1261 decision 9).

**Bundle.** The screen and the specs are a lazy route chunk, so the
150 KB initial budget (#1261 decision 11) does not move; T3 records
the chunk.

## F. The parity tests

**#1273's layout, adopted now.** #1269 creates `tests/feature-parity/`,
so it creates what #1273 B expects for tier 1, with its names and
shapes, and #1273 loses work rather than gaining any:

| Module | Holds | #1273 then |
| --- | --- | --- |
| `_parity_cases.py` | `Case` as 1273 B defines it, `DIFFERENCES` | adds `NoRoute`, `Only` |
| `_parity_run.py` | run a case on both sides, compare, record (C) | adds its D's `rows.matching` check on this recorder |
| `_parity_cases_read.py` | 40 cases: 28 here, 12 moved from WA-1's tests | its S1 rewrite and S2 move for tier 1 become no-ops |
| `test_parity_read.py` | the cases; concurrency, staleness, lock | unchanged |

1273 B's `Case` already has `scope="read"`, used by the three unfiled
views.

**The comparison**, on the sample project's synced copy
(`docs/examples/sample-project`, its drafts and the `twin-basics`
book): the route's status and JSON against the CLI's for the same
arguments, the payload whole less `DIFFERENCES[case.differs]` (#1339's
`draft` on `dossier list`, as 1273 B lists), a refusal as status
against exit code with both documents compared. The CLI side runs
in-process (`front.main([*argv, "--json"])`, stdout captured, as 1273 D
chose), except in the three cases below, which use a subprocess
(`run_python`, `tests/conftest.py:800`): an in-process CLI shares the
server's memos, the very thing under test.

- **Concurrency.** Forty requests, one per case, sent at once with
  `asyncio.gather` over `httpx.AsyncClient`, each equal to its CLI
  answer; the recorder shows one call active at a time. A second run
  holds the first call on a `threading.Event` and asserts the rest run
  in arrival order once it is set.
- **A corpus change between calls.** A session fixture copies the
  sample, writes the `pdftotext` parser config (as
  `tests/conftest.py:493`) and runs `corpus sync`. The test runs every
  case; edits the `.bib` (one title changed, which is in the retrieval
  fingerprint, `retrieval_cache.py:45`, and one entry removed); runs
  `python -m chitragupta.corpus sync --remove-stale` in a subprocess;
  then runs every case again on the same server and a fresh CLI. Both
  rounds must match, and some answer must differ between rounds, so
  the change is shown to reach the memos. A `config.toml` edit then
  answers `409` everywhere (C).
- **Reads while the lock is held** (C, point 4).

## G. The no-write snapshot

`tests/feature-parity/test_read_no_write.py`, with #1337's
`tree_state(root, *, exclude=())` (`tests/webapp/_tree.py`): kind,
size, `st_mtime_ns`, mode and SHA-256 of every file and directory.

- **Snapshot** `content/` and `papers/` of a fresh synced copy, every
  mtime first set to a fixed past time, so a same-bytes rewrite shows.
- **Run** all 40 views with every case input, cold, then warm.
- **Exclude** `content/retrieval_index.json`,
  `content/retrieval_passage_index.json`, `content/overlap/` and
  `content/chroma/` by name, nothing else. The fourth was added on
  2026-12-04 (owner): chromadb rewrites `chroma.sqlite3` and its
  segment files whenever a process opens the index, a read included,
  and the CLI does the same, so S4's strict `xfail` that recorded it
  is gone. A cache created in `content/` changes that
  directory's mtime, and on Windows its size, so `tree_state` gains
  `parent_of=exclude`: an excluded path's parent is compared without
  its size and mtime, every other field and directory in full.
- **Two projects:** the synced copy, and one without `content/chroma/`,
  since `embed_index.get_client_and_model()` creates it
  (`core/corpus/enrich/embed_index.py:77`), so that copy asserts it is
  still absent afterwards. Where the `enrich` extra is
  installed, a third copy with an embedding index runs the verbatim
  aids against it.
- **The CLI side is snapshot too**, so a write the CLI also makes is
  still reported: the claim is "nothing changes".

## Facts to measure first

**No harness fact.** Nothing here talks to an agent; the agent reaches
these commands through `decide` and the guard, whose facts are
measured (`docs/HARNESS.md`, "Approval channels and per-call checks")
or measured in #1335 and #1339. Each fact below is measured in the
slice that first relies on it and recorded in its PR.

| # | Fact | How |
| --- | --- | --- |
| T1 | the delay of a `GET /api/doctor` queued behind `review support` and a cold `review verbatim scan` | 20 runs each on the sample and the owner's largest draft; the 95th percentile against 5 s (C, point 6) |
| T2 | whether a long-running process sees embeddings an `enrich` subprocess added after its first Chroma read | locally, with the extra: `verbatim scan` by route, `enrich --stages embed` for a paper added to the `.bib`, the route again, against a fresh CLI. If not, S4 adds the reopen the measurement shows, with a case |
| T3 | the gzipped size of the Commands chunk and the specs | `vite build`'s report, beside the unchanged 150 KB initial budget |
| T4 | `tests/feature-parity/`'s run time on CI's Linux leg | over 120 s, the staleness round keeps the cases whose builders reach a register memo, the list in the PR |

**Recorded.**

- **T1:** on the owner's corpus, a cold `review verbatim scan`
  delays a queued `GET /api/doctor` by about 331 s at the 95th
  percentile, against 5 s. The remedy, a process pool, is #1403
  (filed 2026-12-04). Built as a fresh process per slow read
  ([1403-slow-reads.md](1403-slow-reads.md)): the same doctor now
  waits 2.68 s at the 95th percentile.
- **T2:** a long-running process did not see embeddings an `enrich`
  subprocess added; S4 added the reopen, with a test.
- **T3:** the Commands screen's chunk is 7,664 B gzipped; the chunk it
  shares with the steps screen (the store, the read-views table and
  the specs' loader map) 3,365 B; the 68 parameter specs, one chunk
  each and loaded only when their view opens, 28,174 B together. The
  initial JS is 115,440 B against the unchanged 150,000 B budget, up
  from 114,237 B: the routes and screen rows, and Vue's `v-model`
  directives for a checkbox and a select, which `CommandForm` is the
  first to use.
- **T4:** 148 tests in 142 s serially on the owner's host; CI's leg
  spreads them with `-n auto`, and its time goes in the PR.

## Slices

One commit or more each, on the one branch `wa-1269`, opened as one PR
once S7 is done (refresh, item 1). Each slice is test-first
(DEVELOPER-AGENTS.md, "Development process: agile, test-driven"), runs
every local check and sweeps the docs it touches. #1261 is closed
(#1389), so S1 can start.

### S1. The parity directory, the scope and the executor proof

- **Files:** `tests/feature-parity/_parity_cases.py`, `_parity_run.py`
  (the recorder), `_parity_cases_read.py` with the 12 WA-1 cases moved
  from `tests/webapp/test_webapp_corpus.py`, `test_webapp_explorer.py`,
  `test_webapp_steps.py` and #1339's tests, `test_parity_read.py`; the
  WA-1 routes that do not yet pass `write_scope=READ` start to, which
  is four rows and `GET /api/paper` (refresh, item 2);
  `tests/webapp/test_core_calls_scan.py`.
- **Tests first:** each moved case fails until its route passes `READ`;
  the scan fails on a planted builder call outside `call` and on a
  planted `os.chdir`; point 2's working-directory test.
- **Done:** "Every in-process core call runs on the single core
  executor, with the project root passed explicitly, shown by a test",
  for the routes that exist.

### S2. The core's process state

- **Files:** `core/draft/retrieval_cache.py`, `retrieval_spelling.py`
  (one value), `core/results.py` (`once`), `core/draft/acronyms.py`,
  `webapp/_executor.py` (the config stamp),
  `tests/core/test_process_state.py`; F's three cases over the WA-1
  views.
- **Tests first:** the census fails on a planted memo; two route calls
  on a project with an unreadable acronym file both carry the note, as
  two CLI runs do; the memo is never seen with a mixed key and index; a
  `config.toml` edit answers `409` from `call` and `submit`; then F's
  three cases. T4 measured.
- **Done:** "Each route's payload equals the CLI's `--json` output …
  under concurrent requests and after a corpus change between calls",
  for the WA-1 views.

### S3. `_routes/` and the drafting reads

- **Files:** `webapp/_routes/__init__.py`, `_reads.py`, `_paths.py`,
  `read_views.py` (WA-1's 12 and these 11), `draft_reads.py` (rows 17,
  19, 24, 26, 28, 35, 40, 45, 48, 54, 55); `_app.py` registers them
  with `add_api_route` (`webapp/_app.py:23`), so the route census
  (`tests/webapp/test_webapp_app.py:83-92`) proves each refuses a
  tokenless request; `tests/webapp/test_read_views.py`;
  `docs/SECURITY.md`, "Local webapp".
- **Tests first:** each route's cases with a refusal each (an unknown
  draft, a book with no spec, no ledger); `422` for `write`, `apply`,
  `log`, `origin`, an unknown key, 513 characters, 65 items; the
  `PROJECT` cases of 1270 S1's confinement list; the agreement test on
  stand-in specs until S5.
- **Done:** 11 rows of "Every tier-1 row that has a view … has one;
  and each view's route census test proves it refuses a tokenless
  request".

### S4. The review, figure, corpus and doctor reads

- **Files:** `review_reads.py` (rows 62, 63, 65, 66, 67, 71, 73, 75,
  77, 79; 61, 81, 84 unfiled), `project_reads.py` (5, 89, 92, 96);
  `VIEWS` complete; `test_read_no_write.py` (G), `_tree.py`'s
  `parent_of`.
- **Tests first:** the cases; the unfiled views against the CLI under
  a `read` scope file, with no report under `content/review/` after
  either; `review support` skipped where its model is absent, as its
  core tests are; `figure sync --check` on a current and a stale figure
  made by `figure new`; G over all 40 views; F's three cases over every
  view. T1 and T2 measured.
- **Done:** the route item complete, the unfiled payloads included;
  "No file under the project changes while any of these views is used,
  apart from the three named caches" (and `content/chroma/`, G).

### S5. The parameter spec generator

- **Files:** `cli/param_spec.py` (the walk moved from
  `tests/cli/_census.py`, the spec builder); `scripts/gen_schemas.py`'s
  step; the 68 `.params.json`, `read-views.json` and their front-end
  copies; `tests/cli/test_param_spec_argparse.py`;
  `test_wheel_contents.py`.
- **Tests first:** the pinning test; an unknown `type` and a second
  hand-parsed leaf each fail with leaf and option named; a
  `config_default` option gets `default_from`; the freshness check
  fails on a hand-edited spec; the agreement test moves to the
  generated specs.
- **Done:** "a test pins the argparse attributes the generator reads".

### S6. `CommandView` and `CommandForm`

- **Files:** E's `commands/` modules and `api/commands.ts`.
- **Tests first** (vitest): `fields.ts` for every kind, `many`,
  `required`, both defaults and the query round trip; `report.ts` for
  each shape, depth four, an empty payload, 200 rows; `CommandForm`'s
  controls, a `422` under its field, the `draft` suggestions;
  `CommandView`'s states and single-flight; all 40 views rendered.
- **Done:** "`CommandForm.vue` renders from the parameter spec
  generated from `build_parser()`".

### S7. The screen, the ways in, the release (closes #1269)

- **Files:** `CommandsScreen.vue`, `stores/commands.ts`, the
  `screens.ts` row and lazy route, E's three ways in,
  `frontend/e2e/app.test.ts`, `docs/ARCHITECTURE.md`'s module table
  (`webapp/_routes/`), CHANGELOG, the MINOR bump and release.
- **Tests first:** vitest for the screen at each tier and the links;
  the smoke test at 1440, 1024, 768 and 375px running `doctor` and
  `review coverage` on the sample's `dt-overview/survey.md`, the list
  `Sheet`, the tabs, no horizontal scroll, `axe` with no serious or
  critical finding. T3 recorded.
- **Done:** the coverage item and "No citekey is generated, guessed or
  rewritten … and no new check is promoted into a gate", each checked
  in the PR body. Closes #1269.

## Versioning

One PR, one MINOR: 7.10.0 if `main` is still at 7.9.x when the PR
opens, and the release goes with it. The tag waits for the owner's
say-so (refresh, item 1). This replaces the 2026-12-01 scheme of a
PATCH for each of S1 to S6. The
routes, the generated files and the screen are additive. S2 changes
what a long-running process says, not what a command prints: the
acronym note already appears once per CLI run, and the `409` exists
only in the webapp. No output format, flag or config key changes.

## Risks, and what the plan rules out

**Boundaries.**

- `webapp/_routes/` imports the core and the executor, never `cli/` or
  `argparse` (`tests/test_import_direction_scan.py`); it holds bounds
  and confinement, no builder logic.
- The spec is built in `cli/`, which may read argparse, and reaches
  `webapp/` and the page only as generated JSON.
- The core imports nothing from `webapp/` (`TEST_LAYERS`); S2's core
  changes are standard library only.
- The page computes no domain state: it draws a payload's shape and
  sends back strings a payload gave it.
- C1 and C2 hold for every new module (`docs/CODE-STANDARDS.md`).
- No new gate; nothing reads or writes a citekey of its own. Fixtures
  use the sample's keys
  (`docs/examples/sample-project/papers/bibliography.bib`).

**Ruled out:** a second executor or a thread pool; a lock in the core;
`chdir` in the server; a route that accepts `write`, `apply`, `log`,
`formats`, `accept`, `baseline` or any write selector; a view per verb;
`v-html` or Markdown in a report; route arguments generated from the
parsers; a hand-written spec; `corpus discover` views before #1277;
reloading `config.toml` in a running server.

**Risks.**

- **One slow read delays the rest** (T1). The remedy is measured, then
  its own issue.
- **State the census cannot see**: a class attribute or a library's
  (Chroma's client, T2). The staleness round compares results, not
  code, so it is the backstop.
- **An argparse release** breaks the generator: the pinning test fails
  first, by design.
- **The generic report is plain** for the richest payloads (the agenda,
  the steps); #1342's and #1343's screens stay the place for those.

## Coverage

Python stays at 100% line and branch: `tests/feature-parity/` carries
the routes, the handler and the recorder; `tests/webapp/` confinement,
the `422`s, the agreement test and the scans; `tests/core/` the
one-value memos, `results.once`, the acronym note and the
process-state census; `tests/cli/test_param_spec_argparse.py` the
generator. No read renders, so no case is `slow`
(`pyproject.toml:152-155`). vitest stays at 100% line, branch, function
and statement per file (`frontend/vite.config.ts:78`): `fields.ts` and
`report.ts` carry most branches, component tests the form, report, view
and screen; the generated specs sit under `src/api/generated/`,
excluded (`vite.config.ts:75`). The smoke test counts toward neither.

## Questions for the owner

Answered by the owner on 2026-12-01; A applies the answer.

### Q1. The three dry runs: a view, or none

Rows 21, 31 and 46 (`draft dossier prune` without `--apply`, `draft
dossier restore` without `--force`, `draft spec seed --dry-run`) are
tier 1. #1269's body asks for a view for every tier-1 row "all but
`corpus discover`"; the tier table's section E, which the same body
calls canonical, builds routes for "all but `corpus discover` (R7) and
the previews of R3, which need no page of their own"; #1273 lists the
three as `PREVIEW`.

- **(a)** No route. #1272's confirmation shows what each write will
  change (1272 A, which watches what the row-31 dry run lists), and the
  checklist line reads "all but `corpus discover` and R3's previews".
- **(b)** Three more `GET` routes and generic views
  (`/api/draft/dossier/prune`, `/api/draft/dossier/restore`,
  `/api/draft/spec/seed/dry-run`), with `restore`'s archive confined
  by #1272's `ROOT_ARCHIVE` area, which would move here; #1273's
  `PREVIEW` entries removed.

**Decided (owner, 2026-12-01): (a).** The three dry-run previews (tier
table rows 21, 31 and 46) get no route, as the tier table's section E
says, and the tier table's main table now says "no page" for them,
which fixes its internal mismatch. #1273's census keeps them as
`PREVIEW`. #1269's checklist line needs to read "all but `corpus
discover` and R3's previews" in the issue body.

Nothing else here conflicts with `docs/APPROVAL-MODEL.md` or the tier
table: every route is a tier-1 read or an unfiled view, called under
`read`, and the agent's way to the same commands is `decide`'s,
unchanged.

The #1276 wording this plan reconciles ("One wording reconciled") is
for the issue-body update, not a plan change: #1276's body needs that
line corrected.
