# WA-4: regenerable outputs from the webapp (#1270)

Status: **approved by the owner on 2026-12-04**, after a refresh of that
day against `main` at `e0c9e2b98` (7.10.0). One PR and one MINOR
release for the whole of #1270: 7.11.0 as planned, 8.1.0 once `main`
reached 8.0.0 (#1406) while the PR was open (item 29).

**Outcome: closed by the PR for #1270.** Every tier-2 row has a `POST`
route but `corpus discover --html` and `--app`, which wait for #1277;
each is proven against the CLI's `--json` and the files it writes. The
draft's Output step lights Render, Redline and Evidence, its Check step
Rerun agenda and Recheck agenda, and the Commands screen files each
aid's report beside its view and lists the other writes. What changed on
the way is items 19 to 28 below. V1 to V4 hold in Chrome and Firefox,
so Open ships; R1 is above 5 s and went to the owner.

## Refresh of 2026-12-04: what shipped differently

WA-1 (#1261) and WA-3 (#1269) landed after this plan was written. Where
what shipped differs from what the sections below assumed, this list
holds, and the sections are read through it.

1. **One PR for the whole issue.** The owner's rule of 2026-12-02
   ("one per issue") replaces "one PR each" in Slices and Versioning.
   S1 to S6 become commits on one branch, `wa-1270`, and the full
   suite and vitest pass after each slice. The one PR carries 8.1.0,
   the issue's MINOR, and its CHANGELOG entry; no slice takes a PATCH
   of its own. The tag waits for the owner's say-so.
2. **The assumptions about #1261 and #1269 hold, under #1269's names.**
   #1269 shipped as `plans/1269-read-views.md` describes:
   `_routes/_reads.py` holds `ReadRoute` and the one `GET` handler,
   `draft_reads.py`, `review_reads.py` and `project_reads.py` hold the
   routes as data, `_routes/read_views.py` lists the views, which
   `scripts/gen_schemas.py` writes to
   `assets/schemas/webapp/read-views.json`, and the page's
   `CommandView.vue` and `CommandForm.vue` draw them. The parity tests
   live in `tests/feature-parity/`, whose `Case` already has a
   `method`. S6 follows these names.
3. **`confined()` is in the flat `webapp/_paths.py`**, with `Area` and
   its `PROJECT` area, not in `_routes/_paths.py` (#1269 refresh, item
   3). S1 adds `OUTPUTS` and `RENDERED` to the same file. `OUTPUTS` has
   two roots (`content/rendered/` and `content/review/`), so an `Area`
   holds a tuple of roots and a path is inside when it is inside any.
4. **The write routes follow the read routes' layout.** A's helper and
   C's in-flight set are one module, `_routes/_writes.py`: `WriteRoute`
   (a path, a body model, a builder, the arguments it builds), the one
   `POST` handler, and the in-flight keys. The routes are data in
   `draft_writes.py` (rows 20, 30, 38, 39, 51 to 53, 59 and 60: the
   book track sits with the drafting layer, as its reads do in
   `draft_reads.py`), `review_writes.py` (the thirteen review rows) and
   `project_writes.py` (rows 7, 94 and 95), in place of A and the
   slices' `draft_outputs.py`, `review_outputs.py`,
   `figure_outputs.py`, `book_outputs.py` and `corpus_outputs.py`.
   `_routes/__init__.add` registers them with `add_api_route`, so the
   route census covers each. D's route is `_routes/output_files.py`,
   as planned. The decision, not the file names, is what A and C
   recorded, and it is unchanged.
5. **The two CLI refusals of A are already fixed.** `build_render` and
   `build_evidence` call `require_files` (`config_path.py:106`), which
   raises `NotFound` with exit code 2 for a path that names no file
   (#1302). S1 changes no core module for them; its parity cases show
   the route's `404` beside the CLI's exit 2.
6. **The key is released when the core's call ends, not when the
   route's coroutine does.** `_executor.submit` shields the core's
   future, so a client that leaves cancels the route's `await` while
   the call runs on. A `finally` in the route would then release the
   key early, and a reload's click would queue a second run behind the
   first, which C rules out. S1 splits `submit`: `_executor.begin`
   checks the config stamp and returns the core's future, `submit`
   awaits it shielded as before, and `_writes` releases its key from
   that future's done-callback. `submit`'s behaviour is unchanged.
7. **`rows.matching` is added.** The guard's predicate (`_holds`) is
   private to `guard.py`, so S1 moves it to `rows.holds(row,
   arguments)`, adds `rows.matching(verb, arguments)`, and the guard
   calls `rows.holds`. The guard's behaviour is unchanged; A's
   row-selection test uses `rows.matching`.
8. **A body's `422` is FastAPI's list.** A body model with
   `extra="forbid"` answers an unknown field (`write`, `accept`,
   `output_dir`) with FastAPI's list-shaped `detail`, each entry's
   `loc` naming `body` and the field. WA-1's one-sentence `422` is for
   a query key, which a `POST` route does not read, so no write route
   calls `refused()`. The page's `detailOf` and `placed` (#1269
   refresh, item 10) already show each entry under its field.
9. **A write route returns the builder's whole payload** (A, step 5),
   where a read route returns `printed()`, `--json`'s document. The two
   differ only in the keys a verb has not yet printed
   (`NOT_YET_PRINTED`); among the tier-2 verbs they are `draft diff`'s
   `redline`, `review verbatim scan`'s `allowlist`, `review figure`'s
   `geometry_skipped` and `finding_figure`, and `corpus discover`'s
   `out_error`. `draft diff --json` prints the report as filed, before
   the redline exists, and names the redline on stderr; without the key
   the Redline button could not offer the PDF it made, and the page
   would have to compose its path, which the page never does. The
   parity cases leave those keys out on the route's side, and the page
   validates the document without them before it reads them.
10. **POST parity needs an `Origin`.** The middleware refuses a `POST`
    with no `Origin` (`_guards.py:51`), and `_parity_run.request` sends
    none, since no `POST` case existed. S1 adds the header for `POST`
    cases, and a write's `proven()` expects `UNRESTRICTED`, not `READ`.
    Write cases live in `_parity_cases_write.py` and
    `test_parity_write.py`, beside the read ones.
11. **`/api/output` is a `GET` with no read view.** `test_read_views`
    fails on a `GET` route that the views do not list, so S5 adds the
    download route to its `NO_VIEW` register with the reason: it serves
    a file a write produced, and no CLI leaf prints it.
12. **The actions table has no `run` field.** `actions.ts` holds
    `ready`; the draft-steps screen's `run(id)` dispatches each action
    by its id. S5 and S6 set `ready` and add their branch there. The
    result sheet is `actions/ResultSheet.vue`, whose `Result` holds a
    title, lines and a problem; S5 adds the payload's files to
    `Result` and lists them in the sheet with
    `outputs/OutputFiles.vue`, in place of D's `OutputResult.vue`.
13. **The page's write views are data, as its read views are.** S6
    adds `_routes/write_views.py`, `WRITE_VIEWS`, which
    `scripts/gen_schemas.py` writes to
    `assets/schemas/webapp/write-views.json` and the page's codegen
    copies beside `read-views.json`. An entry holds the route, its
    leaf, each body field's parameter in the leaf's spec, the button's
    words, the payload keys that name a file the download route serves,
    and the keys from item 9. A write view whose fields are all among a
    read view's of the same leaf is drawn as a second button on that
    view (File the report, Write sections.md), sending the same values;
    every other one is its own entry in the Commands list, keyed by its
    route's path, so no key meets a read view's.
14. **CI's end-to-end job has no pandoc or LuaLaTeX.** Its Render step
    can only meet the core's `tool_missing` refusal there, so the smoke
    test accepts either answer for Render and proves the download on a
    file every host can write (the filed agenda). V1 to V4 need a PDF
    and full Chrome, so a local script beside `paper-measure.ts`
    measures them, and `frontend/e2e/README.md` records what it found.
15. **The agent test binds `bound_app.py`'s draft.** G's end-to-end
    case on the fake Claude Code runs on `bound_app.py`'s copy of the
    sample, as #1339's scope tests do, and binds the draft they bind
    (`twin-basics/ch-staleness.md`), whose gate passes. The other draft,
    for `bind`, is that copy's `staleness-tutorial.md`.
16. **The process pool is #1403**, open. R1 reports a queued read's
    delay and changes nothing (F).
17. **G's table, as `decide` answers it.** `decide` is unchanged, and
    S1's census records what it answers. Two cells read differently
    from G's table: the three always-filing aids (61, 81 and 84) allow
    under a draft scope on any draft, as under `read`, since the guard
    files nothing outside the bound draft; and a `figure look` at
    another draft's figure asks without `bind`, since `binding.py`
    places a figure row by its figures folder, not by a draft. The
    other sixteen of the nineteen draft-scope rows ask with `bind` on
    another draft, as G says.
18. **Two quirks the parity test meets, left alone.** A render to `md`
    or `docx` records the temporary copy of the CSL file pandoc read
    (`/tmp/tmpXXXXXXXX/ieee.csl`) in its metadata, so two runs differ
    there; and a refused gate is `RenderRefused`'s `422`, the base
    refusal's status. The parity test normalises the first and checks
    the second against the CLI's exit code. Neither is this issue's to
    change.
19. **`draft diff --against` names a file or a snapshot.** The core
    reads it as a file whenever one is there (`_baseline`), so from the
    browser it could read any file the server can. The route confines
    it like a path when it names a file, from the working directory or
    the root, and passes anything else on as a snapshot's number or
    label, which the core resolves or refuses.
20. **The archive's `out` is named only away from the root.** C has
    the route pass the default name joined to the root. Passed always,
    it would put `--out` in the envelope's `command`, which a CLI run
    from the root does not print. So the route passes `out` only when
    the server's working directory is not the root, and otherwise lets
    the builder's default land it in the same place.
21. **`registry index`'s parity case is its refusal.** A `.idx` needs a
    typeset book, which the sample does not hold, so the parity case
    is the core's own refusal with no `index-terms.json` beside the
    `.idx` (`409`, as the CLI's exit 1). The core's tests with the
    faked `upmendex` already prove the index itself; the census binds
    the route's arguments to the builder and confines `idx`.
22. **A test-ordering leak, fixed.** `tests/core/test_config.py`'s
    reload tests reloaded `config` before `monkeypatch` restored the
    environment, so a later test in the same worker could meet a
    `BIB_FILE_PATH` of `/tmp/other.bib`. The new parity cases make that
    meeting likely under `-n auto`; the fixture now restores the
    environment itself before it reloads.
23. **The write views come with S5, not S6.** Render, Redline and
    Evidence need each route's file keys and its not-yet-printed keys,
    so `write_views.py` and `write-views.json` land with the download
    route, and S6 uses the same table for the Commands screen. A file
    key may be dotted (`look.pdf`, `page.png`) to reach into a nested
    payload.
24. **`formats` takes the CLI's text too.** A view's form draws the
    leaf's `--formats` as one text box, so a review route accepts the
    comma-separated text as well as a list, read as the CLI reads it.
25. **The facts were measured with Puppeteer.** Playwright is not
    installed on this host; Chrome for Testing 157 (new headless mode)
    and the pinned Firefox 161 ran through `puppeteer-core`, as the
    smoke test does. V1 holds in both, so Open ships beside Download.
    `pdf-facts.test.ts` holds the by-hand measurement.
26. **The smoke test reruns the agenda but does not recheck it.** On a
    fresh copy, `review agenda --baseline` refreshes `review support`,
    which loads the entailment model, for minutes on this host; the
    CLI does the same. vitest proves what Recheck agenda sends, and the
    parity cases prove the route.
27. **There is no CHANGELOG file.** Release notes go in the GitHub
    Release body (DEVELOPER-AGENTS.md, "Versioning and releases"), so
    this PR's description and commit body carry the change list, and
    the notes are written at the tag.
28. **R1 is above 5 s.** A PDF render of the sample's survey takes
    7.3 s, and a read queued behind it waits 6.8 s. Reported to the
    owner for the process pool (#1403), and nothing changed here, as F
    says.
29. **The MINOR is 8.1.0.** `main` moved to 8.0.0 (#1406, a MAJOR)
    while this PR was open, so the branch merged it and takes the next
    MINOR above it rather than 7.11.0.

The line numbers in sections A to G were checked on 2026-12-01. Of
them, only the ones items 3, 5, 6 and 10 above name were checked again
on 2026-12-04.

Written on branch `1335-harness-approval-facts` (`f3fdc5099`, whose
code matches `origin/main` at `0a9139079`, 7.5.2). It is the tenth of
thirteen plans written in sequence. It builds on
[plans/1269-tier-table.md](1269-tier-table.md) (its 27 tier-2 rows are
this issue's scope), [plans/1335-agent-session.md](1335-agent-session.md)
(`decide`, the scope guard, `write_scope=`, the row data),
[plans/1337-paper-pane.md](1337-paper-pane.md) (the core executor, the
`Refusal` handler, `tree_state`),
[plans/1339-draft-scope.md](1339-draft-scope.md) (the draft scope's
rows and paths), [plans/1342-landing-explorer.md](1342-landing-explorer.md)
and [plans/1343-steps-rail-subway.md](1343-steps-rail-subway.md) (the
screens, the actions table and its `ready` flag). None is redefined.

**Written for** whoever implements #1270, one PR at a time, and for
the owner, whose answer of 2026-12-01 to the one question is recorded
at the end.

**Assumed:**

- \#1261 is closed: its nine sub-issues are merged as their plans
  describe. #1269 is merged as its issue describes: a `GET` route per
  tier-1 row, its generic `CommandView` and `CommandForm.vue` driven by
  a parameter spec generated from each `build_parser()`, and its parity
  tests in `tests/feature-parity/`. #1269 has no plan of its own yet; if
  its plan names those parts differently, S6 follows its names.
- \#1275 is merged (all eight slices; P7 gave the seven regenerable
  writers `--json`), and #1276 generates a schema, a TypeScript type and
  a validator for every registered verb's payload.
- The questions of earlier plans that matter here are decided (owner,
  2026-12-01):
  - **#1335 Q1 (b):** under `read`, `decide` turns *allow* into *ask*
    for a write-selecting option (#1335 E, rule 7), so a flag-selected
    tier-2 row (`--write`, `--baseline`, `--out`) raises a card instead
    of meeting the guard's refusal.
  - **#1339 Q1 (c):** the webapp's runtime files, the bearer token
    among them, leave the project tree for a per-user folder that
    `decide` denies, so the agent cannot read the token these routes
    need.
  - **#1343 Q1 (a):** the steps payload is `dossier status --steps`;
    its `agenda.path` is what Recheck agenda sends (H).

**Not covered here:** `figure sync` and `draft references` (tier 4,
\#1272, tier table Q3); `draft tldr write` (#1272); the job runner and
`corpus sync` (#1271); the topic view and `corpus discover --html` and
`--app` (#1277, tier table R7); a process pool for slow core calls
(#1269, point 6).

## Intent

A person produces, from the page, every output the CLI regenerates
from inputs they own: a render, an evidence sidecar, a diff report and
its redline, a filed review report and its baseline recheck, a figure's
look, a dossier archive, a book's registries. Each button calls the
same core builder the CLI calls, in-process, and shows its payload; a
rendered file opens or downloads through `/api/` with the token. The
agent reaches the same commands only through `decide`.

## Decisions this plan builds on

Recorded in the issues and not reopened here.

1. **Tier 2's rows are the list of record**: 27 rows; `figure sync`,
   `draft references` and `draft tldr write` are tier 4; `draft
   figures` and `figure check` are tier 1 (#1270, revised 2026-12-01;
   tier table B, Q3).
2. **One authenticated `POST` per row**, in
   `chitragupta/webapp/_routes/<group>.py`, calling the core in-process
   and returning its payload; arguments built by hand from a validated
   form; no `argparse`, nothing under `cli/` (#1270; #1269, "Arguments
   are built by hand").
3. **No writer lock**; a second request for an output still being
   produced is `409` (#1270).
4. **Refusals match the CLI**: one typed refusal, mapped to an exit
   code by `cli/` and to a status by the route (#1270;
   `core/refusals.py:1-4`).
5. **One core executor**, a single worker thread for every in-process
   call; a disconnected client's call finishes and its result is
   dropped (#1269, points 1 and 5; #1337 C).
6. **Outputs land where the CLI writes them**; a path from the browser
   must resolve inside the project root (#1270).
7. **A rendered file is fetched through `/api/` with the token**, never
   from the static mount; inline PDF viewing is shown to work under the
   CSP in the smoke test before it ships (#1270).
8. **The agent reaches these verbs only through the approval model**:
   *ask* under `read`; under a draft scope, the rows bound to that draft
   run without a card (#1270; APPROVAL-MODEL.md; tier table G).
9. **Tier 2 asks no confirmation on the page** (#1269's tier table in
   its issue body, "Page confirms: no").
10. **One MINOR for this issue, on its last PR**; every earlier PR is a
    PATCH (owner, 2026-12-01).

## A. The routes, one per row

**Naming.** #1338's convention gives a read route the CLI's layer and
verb as its path. This plan keeps it and adds one rule for modes:

- a row whose write is the command itself takes the bare path, so the
  three always-filing aids share their path with #1269's unfiled `GET`
  view and differ by method: `GET` shows, `POST` files;
- a flag-selected row adds one segment naming its mode: the long flag
  without dashes (`write`, `out`, `baseline`, `draft`), or a word for
  the mode when the flag carries a value (`--format pdf` is `redline`)
  or when several flags select it (`back-matter`).

Options considered: (a) one route per verb with the mode as a body
field; (b) the method alone telling a read from a write on every path.
(a) breaks "one route per row" and puts the write selector back in the
browser's hands, which is what the guard exists to keep out; (b) has no
answer for a verb with two write modes (`agenda`, `diff`). **Chosen:
the rule above.** A route maps to exactly one row by its path, which
the census in S1 relies on.

**The table.** Bodies use the builder's own parameter names, so a test
can check them against its signature; "sets" are the arguments the
route fixes and the body may not hold.

| Row | Command and mode | Route | Body | The route sets |
| --- | --- | --- | --- | --- |
| 7 | `corpus discover --out` | `POST /api/corpus/discover/out` | every view argument of `build_discover` but `html` and `app`; `out` (output) | -- |
| 8, 9 | `corpus discover --html`, `--app` | none until #1277 (R7) | -- | -- |
| 20 | `draft dossier sections --citekeys --write` | `POST /api/draft/dossier/sections/write` | `draft` | `citekeys`, `write` |
| 30 | `draft dossier export` | `POST /api/draft/dossier/export` | `names`, `with_rendered` | `out` (C) |
| 38 | `draft evidence` | `POST /api/draft/evidence` | `draft`, `output_format` | -- |
| 39 | `draft render` | `POST /api/draft/render` | `input_path`, `output_format`, `documentclass`, `fontsize`, `papersize`, `margin`, `csl` (input), `collapse_citations`, `fragment`, `index_terms` (input) | -- |
| 51 | `draft registry build` | `POST /api/draft/registry/build` | `book` | -- |
| 52 | `… build --glossary/--notation/--index` | `POST /api/draft/registry/build/back-matter` | `book`; `glossary`, `notation`, `index` (output, at least one) | -- |
| 53 | `draft registry index --idx` | `POST /api/draft/registry/index` | `book`, `idx` (output) | -- |
| 59 | `draft diff` | `POST /api/draft/diff` | `draft`, `against` | `output_format="md"` |
| 60 | `draft diff --format pdf` | `POST /api/draft/diff/redline` | `draft`, `against` | `output_format="pdf"` |
| 61 | `review provenance` | `POST /api/review/provenance` | `draft`, `formats` | -- |
| 64 | `review verbatim scan --write` | `POST /api/review/verbatim/scan/write` | `draft`, `min_run`, `gap`, `limit`, `formats` | `write` |
| 68 | `review coverage --write` | `POST /api/review/coverage/write` | `draft`, `queries`, `k`, `formats` | `write` |
| 70 | `review synthesis --write` | `POST /api/review/synthesis/write` | `draft`, `unit`, `formats` | `write` |
| 72 | `review figure --write` | `POST /api/review/figure/write` | `draft`, `formats` | `write` |
| 74 | `review uncited --write` | `POST /api/review/uncited/write` | `draft`, `genre`, `formats` | `write` |
| 76 | `review quotation --write` | `POST /api/review/quotation/write` | `draft`, `formats` | `write` |
| 78 | `review support --write` | `POST /api/review/support/write` | `draft`, `formats` | `write` |
| 80 | `review union --write` | `POST /api/review/union/write` | `draft`, `formats` | `write` |
| 81 | `review agenda` | `POST /api/review/agenda` | `draft`, `formats` | `accept=()` |
| 82 | `review agenda --baseline` | `POST /api/review/agenda/baseline` | `draft`, `baseline` (input), `formats` | `accept=()` |
| 84 | `review digest` | `POST /api/review/digest` | `draft`, `formats` | -- |
| 85 | `review digest --baseline` | `POST /api/review/digest/baseline` | `draft`, `baseline` (input), `formats` | -- |
| 94 | `figure look` | `POST /api/figure/look` | `figure` (input) | `draft=None` |
| 95 | `figure look --draft` | `POST /api/figure/look/draft` | `figure`, `draft` (input) | -- |

That is 25 routes; rows 8 and 9 have none until #1277, as the tier
table's view column says. Rows 81 and 82 never pass `accept`: `review
agenda --accept` is row 83, tier 4 (#1272).

**Arguments the routes never take.** `output_dir` on `draft render`,
`draft evidence` and `figure look`: each output lands in the mirror the
CLI's default computes (`render_output/_paths.py:17`). Print-only
options: the route always returns the payload. `out` on export (C).

**Bodies.** One pydantic model per route, `extra="forbid"`, so `write`,
`accept`, `output_dir` or any unknown field is FastAPI's `422` before
the core runs. Strings are 1 to 512 characters, as #1338 and #1343
bound theirs; lists hold at most 64 items; `formats` items are a
`Literal` of `review.FORMATS` (`core/review/__init__.py:56`), read from
the core, never copied. `draft render`'s `--format` is not an allowlist
in the CLI (`cli/draft/render.py:21-27`: pandoc infers the writer), so
the route keeps it open but bounds it to `^[a-z0-9]{1,16}$`: no comma,
which the CLI refuses, and no separator, since the format becomes the
output file's suffix.

**What a route does**, in `_routes/_outputs.py`'s one helper:

1. confine each path argument (B);
2. claim the in-flight key (C), or answer `409`;
3. `await _executor.call(request, builder, **arguments,
   write_scope=scope.UNRESTRICTED)` (#1337 C; #1335 D);
4. release the key when the call ends, whether the client stayed;
5. return the builder's payload unchanged: envelope, fields, `notes`.

**Why `UNRESTRICTED`.** #1335 D names it for "a route acting on a
person's click", and #1269's routes pass `READ`. Passing it explicitly
keeps the route independent of the server's environment. What stops a
route from selecting another row is not the scope but the arguments it
builds, and a test proves that (S1): for each route, binding the
arguments it passes and matching them against `core/policy/rows.py`'s
predicates, the way `guard.admit` does, yields exactly its own row
besides the verb's base row. If #1335 does not expose that matching,
S1 adds `rows.matching(verb, arguments)` beside it.

**Refusals.** The core's refusal reaches #1337's handler, which answers
`exc.http_status` with `refusal_document(exc)` (`results.py:74`).
Statuses therefore come from the one definition
(`core/refusals.py:32-67`): `NotFound` 404, `OutsideProject` 403,
`UsageRefused` 400, `Conflict` 409, `ToolMissing` 503 (no pandoc or
LuaLaTeX), the ledger's 409 and 503, `RenderRefused` per its class.
What argparse refuses before any builder runs (a bad `choices` or
`type`) is the body model's `422`, which the parity test pairs with the
CLI's exit 2.

**Two CLI refusals to fix first.** P7 recorded that `draft render` and
`draft evidence` on a missing draft raise `FileNotFoundError` through
the decorator (1275 plan, P7), a traceback rather than a refusal, which
the route would turn into a `500`. S1 raises `NotFound` there instead,
as `review.reviewable` does (`core/review/_paths.py:27-32`): exit 1 is
unchanged, and the text becomes the refusal's line.

## B. Path confinement

`_routes/_paths.py` holds one function every route calls for every
path argument:

```python
def confined(value: str, field: str, within: Area) -> str: ...
```

1. `joined = os.path.normpath(config.PROJECT_ROOT / value)`; an
   absolute `value` replaces the root in the join, as `pathlib` does.
2. `config.resolves_inside(joined, root)` (`config_path.py:25`), with
   `root` from `within`. It resolves symlinks with `os.path.realpath`,
   treats a symlink loop as outside, and raises on a NUL byte. False,
   `OSError` or `ValueError` raises `OutsideProject` (403), naming the
   field and the area: "`csl` resolves outside the project."
3. Returns `os.path.relpath(joined, os.getcwd())`, or `joined` when no
   relative path exists (another Windows drive).

**The areas.**

| `Area` | Root | Used for |
| --- | --- | --- |
| `PROJECT` | the project root | drafts, books, figures and every read path (`csl`, `index_terms`, `baseline`, `figure`) |
| `OUTPUTS` | `content/rendered/` or `content/review/` | `corpus discover --out`, and the download route (D) |
| `RENDERED` | `content/rendered/` | `--glossary`, `--notation`, `--index`, `--idx` |

A draft is confined to the project, not to `content/`, on purpose: a
draft outside `content/` reaches the core, whose own
`OutsideContentDir` (`config_path.py:16`, 403) answers it, so the
route's status is the CLI's. An output path is confined to the
regenerable mirrors, not the project, because tier 2 writes "only files
rebuilt from inputs the human owns" (tier table A): a typed
`content/drafts/a.md` as `--out` would otherwise overwrite authored
text with no confirmation. The book track writes its back matter to
`content/rendered/<book>/` (`book-assembler/SKILL.md:83-84`, `:210-211`).

**Why `relpath` to the working directory.** The core resolves a
relative path against the working directory (`Path(draft)`), and the
server never changes it (#1269, point 2). The project root is not
always the working directory: `config.discover_project_root` walks up
from it, or reads `CHITRAGUPTA_PROJECT` (`core/config.py:50-86`). So
confinement checks the root-joined path, and the builder receives the
same path expressed from where it will resolve it: the check and the
use cannot disagree. Run from the project root, as the smoke test and
the docs do (`frontend/e2e/app.test.ts:32-35`), the builder receives
the page's string unchanged, so the envelope's `command`, which records
a path as given (`core/invocation.py:51-52`), and every filed report's
`Command:` line match a CLI run from the root.

**Options considered:** an absolute path to every builder (robust, but
every filed report, committed by the person, records the machine's
home directory); refusing any `..` or absolute path (stricter than the
issue's rule, and the payloads the page sends back hold absolute output
paths, `render.py:200`); the server calling `chdir` (ruled out by
\#1269, point 2).

**Which arguments are paths** is read from each builder's `Invocation`
(`kind="path"`, `core/invocation.py:11`). A test fails when a route
accepts a `kind="path"` argument without an `Area`, as #1339's binding
table does for the guard. Dossier names for `export` are not paths in
the `Invocation`; each is checked as a path under `content/dossiers/`
the same way.

## C. In flight: `409`

`_routes/_inflight.py` keeps a set of keys in the event loop (no lock:
only the loop touches it). The key is the route's path plus the body
model's `model_dump_json()` after B has normalised its paths. A model
fills its defaults, so an omitted default and a stated one collide.

- **Claimed** before the executor call, **released** in a `finally`
  when the call returns. A client that disconnects leaves the call to
  finish (#1269, point 5), so its key is held until then; a reload that
  clicks again sees `409`, not a second run queued behind the first.
- **The answer:** `raise Conflict("This output is already being
  produced; its result will be on disk when it finishes.")`, a core
  `Refusal` with no envelope, which #1337's handler returns as `{"refusal":
  {...}}` with `409`.
- **Not a lock across rows.** Rows that write the same files (`draft
  diff` and its redline both write `.diff.md`; `agenda --baseline`
  refiles the seven aids) queue on the one executor and run in order,
  so the second rewrites what the first wrote. That is the CLI's
  behaviour for two commands run one after the other.

Options considered: the canonical `command` as the key, which needs the
builder's private binding (`results._envelope`); the output paths,
which are known only after the builder runs. The body key is
webapp-only and changes no core module.

**`dossier export`'s archive** is written where the CLI run from the
project root writes it: `drafts-<names>-<date>.tar.gz` in the root
(`_archive.py:198-200`). The route passes `out` as that name joined to
the root, so the server's working directory cannot move it. S4 renames
`_default_out` to the public `default_archive_name`, unchanged, so the
route calls the core's rule rather than copying it.

## D. Serving a rendered file

`GET /api/output?path=<path>`, in `_routes/output_files.py`:

- the path as a payload gave it (absolute or relative), confined by B to
  `OUTPUTS`, or a file directly in the project root named as
  `default_archive_name` names one (`drafts-*.tar.gz`);
- `404` when it is not a regular file once resolved;
- `FileResponse` with the media type from the suffix (`pdf`, `docx`,
  `tex` and `md` as text, `json`, `png`, `gz`) and `Content-Disposition:
  attachment`. The middleware adds `no-store`, `nosniff` and the CSP to
  every `/api/` response (`_middleware.py:27-31`).

It serves outputs only, not any project file: the drafts, dossiers and
ledger already have their read routes, and a general file reader would
be a new capability behind the token.

**Never from the static mount.** `/` mounts `assets/webapp/app/`
(`_app.py:24`; `webapp_build.py:10`), which holds no project data and
which no route writes. The guards check the token on `/api/` only
(`_guards.py:95-103`), so anything there is readable by any local
process. A test renders, then asks the static mount for the output's
name, `content/rendered/...` and their `..` and encoded spellings, and
gets no file; `tree_state` of the app directory is unchanged by every
route.

**On the page** (`frontend/src/outputs/files.ts`, pure apart from the
DOM calls it is handed): `fetch` with the bearer header through #1336's
`request`, then `response.blob()`.

- **Download** (every file): `URL.createObjectURL(blob)`, an `<a
  download="<file name>">` clicked, the URL revoked on the next task.
  No CSP directive governs a download; fact V3 confirms it.
- **Open** (PDF only, when V1 passes): the PDF in a new top-level tab
  from a blob URL. A blob document inherits the creating page's policy
  under CSP 3, so whether the browser's PDF viewer runs under the
  inherited `object-src 'none'` is fact V1. The blob is typed
  `application/pdf` by the page, never by the server's header, and the
  new window's `opener` is cleared. Its URL is revoked when the tab
  reports load, or after 60 s.

**Why not inside the page.** An `<iframe>` of the `/api/` URL cannot
send the token, and every `/api/` response carries `frame-ancestors
'none'` (`_middleware.py:13-17`); `<object>` and `<embed>` meet
`object-src 'none'`; an `<iframe>` of a blob URL falls to `default-src
'self'`, which does not match `blob:`. Each needs a CSP change, which
\#1262 allows only with a recorded reason; V4 records that each is
blocked today. pdf.js would need no CSP change but adds a large
dependency for what the new tab gives; it is left out.

**If V1 fails** in Chrome or Firefox, S5 ships Download alone: the
page reads no browser name, so Open is shown everywhere or nowhere. A
V2 failure changes only how the tab is opened (V2's fallback).

## E. Which buttons light up, and where

\#1343's actions table carries `ready: false` and `run: null` per write
action, and "the PR that builds a route sets `ready`, adds `run` and
its confirmation" (its H). Tier 2 asks no confirmation (decision 9), so
`run` is the route call and the result opens in #1343's right `Sheet`.

| Screen | Action | Row | Route | Slice |
| --- | --- | --- | --- | --- |
| draft steps, Output | **Render** | 39 | `/api/draft/render`, `output_format` `pdf` | S5 |
| draft steps, Output | **Redline** | 60 | `/api/draft/diff/redline` | S5 |
| draft steps, Check | **Rerun agenda** | 81 | `/api/review/agenda` | S6 |
| draft steps, Output | Evidence (new entry) | 38 | `/api/draft/evidence` | S5 |
| draft steps, Check | Recheck agenda (new entry) | 82 | `/api/review/agenda/baseline`, `baseline` = the payload's `agenda.path` | S6 |

The two new entries follow #1343's pattern in the same table, and the
survey's task table already names their commands (Output: "Render,
evidence sidecar"; Check: the agenda). Recheck agenda is drawn only
when the steps payload has a filed agenda.

**Stay disabled**, each for its own tier:

- \#1343: Snapshot (row 16), Accept finding (row 83), Sign the outline
  (row 43), Accept chapter (row 49): tier 4, #1272. Assemble: not a CLI
  command; book-assembler composes the book, and `registry build`
  alone does not assemble it.
- \#1342: Sync (tier 3, #1271); the Book card (`spec init`, tier 4);
  the Reviews tab and "Cited in", which need a read command no tier
  lists. None of #1342's disabled controls is tier 2, so this issue
  lights none of them.
- \#1337: Pick (tier 4, #1272).

**The other routes on the page.** Where a verb has a tier-1 view in
\#1269's `CommandView` (the `--write` aids, `verbatim scan`, `dossier
sections`, the three aids' unfiled views), S6 adds **File the report**
(or **Write sections.md**) beside it, posting the same form to the
tier-2 route minus the fields that route refuses. A tier-2 row with no
tier-1 view (evidence, both diffs, export, the registry rows, both
looks) gets a `CommandView` of its own, its form from the same
generated spec filtered to the route's body. The form shapes the
request only; the route validates it (#1269).

**After a write** the steps store refreshes (#1343 F). The result
`Sheet` lists each path the payload names (`output`, `written`,
`redline`, `archive`, `path`, `pdf`) with Download, and Open for a PDF;
a refusal or a `409` shows `refusal.message`. Look with a draft whose
render was refused shows `render_refused`, the CLI's message (Q1). While
a call runs its button is `aria-busy`, and a second click waits on the
first (#1343 H's single-flight).

## F. A render in progress, and the stream

The agent's SSE stream and every non-core route run on the event loop;
a render's pandoc and LuaLaTeX run inside the builder on the executor
thread, so the loop never blocks. Reads that need the executor wait
behind the render, as a CLI command waits behind another in a terminal
(#1269, point 1).

**The test**: a builder patched to wait on a `threading.Event` stands in
for `build_render`; while the `POST` waits, the session stream (#1335's
fake Claude Code) delivers its deltas and keepalives, and `GET
/api/status` answers. The event is then set, and the render's payload
arrives.

**Fact R1** measures what a person waits for: the render's time on the
sample's `dt-overview/survey.md` and on the owner's largest draft, and
the delay a `GET /api/paper` queued behind it sees. #1269's point 6
says what follows if it is too long: a process pool, measured first,
never a thread pool. That is #1269's decision to take, not this
issue's, so R1 reports a queue delay above 5 s to the owner and changes
nothing here.

## G. The agent reaches these only through `decide`

\#1270's routes are the page's buttons. The agent runs the same
commands in its own shell, where each line meets `decide` (#1335 E;
\#1339 B) and the guard. Nothing here changes either; the test shows
the tier-2 rows land where the model says.

**`tests/core/policy/test_decide_tier2.py`**, one case per tier-2 row
read from `rows.py` (`tier == 2`), each with a sample line in the
skills' form, on the sample project's `dt-overview/survey.md` and a
second draft:

| Scope | Rows | Verdict |
| --- | --- | --- |
| `read` | 61, 81, 84 (bare) | *allow*; the guard prints and files nothing (#1335 D) |
| `read` | every other tier-2 row | *ask* |
| `draft:<bound>` | the 19 B4 rows, on the bound draft or its `figures/` | *allow*, no card |
| `draft:<bound>` | the same 19 rows on the other draft | *ask*, with `bind` (#1339 B) |
| any | 30, 51, 52, 53, 80 | *ask*, `every_time`, no grant |
| any | 7 (`--out`) | *ask* |

A row added to tier 2 without a sample line fails the test. Rows 8 and
9 are included: they ask, though they have no route.

**And the routes themselves are out of the agent's reach.** The same
file asserts that `curl` or `wget` to `127.0.0.1` is *deny* (network,
\#1335 E rule 2), that a read in the per-user runtime folder that
holds `open.html` is *deny* (#1339 Q1 (c)),
and that a `python -c` line opening a URL asks with the exact line, so
the person sees it. With the token outside the project tree, a request
the agent built would also fail the middleware's token check.

**End to end** (S6, `tests/webapp/agent/test_tier2_agent.py`, the fake
Claude Code on a copy of the sample project): under `read`, `draft
render` raises an `approval` event and nothing is written under
`content/rendered/` before an answer; bound to `survey.md`, it runs
with no `approval` event and the PDF appears (`--format md` on CI legs
without LuaLaTeX); bound to `survey.md`, rendering
`staleness-tutorial.md` raises an `approval` with `bind` set.

## Harness facts and browser facts to measure first

**No new harness fact.** The agent side changes nothing: `decide`, the
guard, the channels and the scope file are #1335's and #1339's, whose
facts are measured (`docs/HARNESS.md`, "Approval channels and per-call
checks") or measured in their plans (#1335 M1 to M8, #1339 D1 to D3).

These browser and server facts are each measured in the slice that
first relies on it, and recorded in the PR and `frontend/e2e/README.md`:

| # | Fact | How |
| --- | --- | --- |
| V1 | a PDF opened in a new top-level tab from a blob URL renders in the browser's viewer under the page's CSP, with no `securitypolicyviolation` and no download | smoke test with full Chrome for Testing in new headless mode, pinned like `e2e/chrome-version`, and Firefox; pass is the new target loaded, no download event, no CSP console error, and a non-blank screenshot. chrome-headless-shell, the smoke test's default (`e2e/app.test.ts:17-24`), is expected to have no PDF viewer and to download instead, so a run there is recorded and never counted as a pass. Safari goes into #1336 Q1's written check |
| V2 | the tab opens when `window.open` follows the click after the `fetch` resolves (transient user activation), in Chrome and Firefox | the same run, with the fetch delayed 1 s; if it fails, the page opens the window inside the click and points it at the blob after |
| V3 | the blob download raises no CSP violation, and the saved file's bytes equal the server's | `Browser.setDownloadBehavior` into a temporary directory, the file compared with the one on disk |
| V4 | `<iframe>` of the `/api/` URL and of a blob URL, `<object>` and `<embed>` are each blocked under today's CSP | the same run; recorded, so nobody adds one without a CSP decision |
| R1 | render time and the queued read's delay (F) | timed in `tests/webapp/`'s slow set and on the owner's draft |

## Slices

One PR each, test-first per DEVELOPER-AGENTS.md, every local check run,
and the docs each touches swept. Slices S1 to S4 need #1269 merged; S5
and S6 also need #1343's actions table.

### S1. The machinery, `draft render` and the census

- **Scope and files:** `webapp/_routes/__init__.py`, `_paths.py` (B),
  `_inflight.py` (C), `_outputs.py` (A's helper and the route table),
  `draft_outputs.py` with row 39; `webapp/_app.py` registers the table
  with `add_api_route` (`_app.py:23`), so the route census
  (`tests/webapp/test_webapp_app.py:83-92`) covers each route;
  `core/draft/render.py` and `core/evidence_appendix.py` raise
  `NotFound`; `tests/test_import_direction_scan.py` gains "webapp
  imports argparse"; `docs/SECURITY.md`, "Local webapp": the write
  routes and their confinement.
- **Tests first:**
  - `tests/webapp/test_webapp_paths.py`: `..` out of the root, an
    absolute path outside and one inside, a symlinked file and directory
    pointing out, a symlink loop, a NUL byte; each `OUTPUTS` and
    `RENDERED` boundary; the `relpath` from a working directory below
    the root; every `kind="path"` argument of a routed builder has an
    `Area`;
  - `tests/webapp/test_webapp_render.py`: the route's JSON against a
    fresh copy's `draft render … --json` (`--format md`, `tex`,
    `docx`; `pdf` marked `slow`), the files each wrote compared by
    `tree_state` (PDFs by text, as P7 did); every refusal class
    (missing draft 404, outside `content/` 403, no ledger 409, no pandoc
    503, a gate failure) against the CLI's refusal document and exit
    code; `output_dir`, `write` and an unknown field are `422`;
    `pdf/../x` as the format is `422`;
  - the `409` while a patched builder waits, released after it returns
    and after a client disconnect; the stream test (F); the call on the
    `chitragupta-core` thread;
  - the row-selection test (A) and `tests/webapp/test_tier2_routes.py`:
    every tier-2 row in `rows.py` has a route, or is in `NOT_YET`
    (this slice: 24 rows) or `DEFERRED` (8, 9, naming #1277);
  - `test_decide_tier2.py` (G), and the scan's planted `import
    argparse` under `chitragupta/webapp/`.
- **Done:** the first route of "Every regenerable-output verb … has a
  route"; "No route module imports `argparse` or anything under
  `cli/`"; "A path that resolves outside the project is refused";
  "`409`"; "A `draft render` in progress does not stall a concurrent
  `/api/` stream"; the `decide` half of "The agent reaches these verbs
  only through `decide`".

### S2. The draft's other outputs

- **Scope and files:** rows 20, 38, 59 and 60 in `draft_outputs.py`;
  `NOT_YET` loses them.
- **Tests first:** parity and files written, per route, on fresh
  copies: `sections --citekeys --write` on `survey.md`, `draft
  evidence` md and pdf, `draft diff` against a snapshot taken first and
  with no snapshot (the core's refusal), the redline (`slow`); a draft
  outside `content/drafts/` refused by `diff` with its status; `against`
  bounded.
- **Done:** four more rows of the route item, each with its refusal
  parity.

### S3. The review aids' filing

- **Scope and files:** `webapp/_routes/review_outputs.py`: rows 61, 64,
  68 to 80 even, 81, 82, 84 and 85; one route factory for the seven
  `--write` aids, since their bodies differ only by `queries`, `k`,
  `unit` and `genre`.
- **Tests first:** per aid, the filed report's files and the payload
  against the CLI's on a fresh copy; `formats` subsets; `--baseline`
  with the agenda and digest the bare routes just filed, with another
  aid's JSON (400) and with a path outside the project (403); `accept`
  in a body is `422`; `review union` on a draft that is not an assembled
  book refused as the CLI refuses it; `review support` skipped where
  the entailment model is absent, as its core tests are.
- **Done:** thirteen rows of the route item.

### S4. Figures, the book track, the archive and discover

- **Scope and files:** `figure_outputs.py` (94, 95),
  `book_outputs.py` (51, 52, 53), `draft_outputs.py` (30),
  `corpus_outputs.py` (7); `core/draft/dossier/_archive.py`'s
  `default_archive_name`; `render_refused` in `FigureLookPayload`
  (Q1).
- **Tests first:** `figure look` with and without `--draft` on a figure
  `figure new` makes first in the copy (the sample has none), a figure
  outside the project; with `--draft` on a draft whose render is
  refused, `pdf` is `null` and `render_refused` holds the message the
  text mode prints, and `null` when the render succeeds; `registry
  build` and back matter on `twin-basics`, a `--glossary` under
  `content/drafts/` refused (403) and none of the three given (`422`);
  `registry index` against the faked `upmendex` the core tests use;
  `export` writing the CLI's name at the root from a server whose
  working directory is a subdirectory; `discover --out` into
  `content/rendered/` and refused into `content/drafts/`; `NOT_YET`
  empty, `DEFERRED` still 8 and 9.
- **Done:** the route item complete: 25 routes, two deferred by R7.

### S5. Files on the page, and the draft-steps output actions

- **Scope and files:** `webapp/_routes/output_files.py` (D);
  `frontend/src/api/outputs.ts`, `outputs/files.ts`,
  `outputs/OutputResult.vue`; #1343's `actions/actions.ts`: Render and
  Redline `ready`, Evidence added; `frontend/e2e/README.md` (V1 to V4).
- **Tests first:** pytest: the download route with and without the
  token (401), an output under each mirror, the archive, a draft or
  `config.toml` refused (403), a directory (404); the static-mount test
  (D). vitest: `files.ts` with a fake `URL` and anchor; Open shown only
  for a PDF; `OutputResult` for each payload shape; Render and Redline
  rendered both ways equal, as #1343's test requires. Smoke: Render on
  the sample's draft at 1440 and 375px; the result's Download saves the
  PDF (V3); Open per V1 and V2; V4; `axe` on the `Sheet`.
- **Done:** "A rendered file can be downloaded only with the token, and
  the static mount never serves one".

### S6. The rest of the page, end to end (closes #1270)

- **Scope and files:** Rerun agenda `ready`, Recheck agenda added; #1269
  `CommandView`'s File the report and the per-row views (E);
  `tests/webapp/agent/test_tier2_agent.py` (G); `docs/ARCHITECTURE.md`'s
  module table; CHANGELOG; the MINOR bump and the release.
- **Tests first:** vitest for the new actions and the filtered forms
  (no field the route refuses is drawn); the end-to-end agent test;
  smoke: Rerun agenda then Recheck agenda on the sample's survey, the
  Check stage's count from the refreshed steps payload, `axe`.
- **Done:** "The agent reaches these verbs only through `decide` …";
  coverage and the citekey item, checked one by one in the PR body.
  Closes #1270.

## Versioning

S1 to S5 are PATCH bumps, each from `main` when its PR opens. S6 carries
the issue's one MINOR and its release. The routes are additive, as is
S4's `render_refused` field; S1's `NotFound` turns two tracebacks into
refusal lines at the same exit code, and S4's rename is internal. The
CHANGELOG names each.

## Risks, and what the plan rules out

**Boundaries.**

- `webapp/_routes/` imports the core and #1337's executor, never `cli/`
  or `argparse` (`tests/test_import_direction_scan.py`, extended in
  S1). It holds argument bounds and path confinement, no builder logic.
- The core imports nothing from `webapp/` (`TEST_LAYERS`, the same
  scan); S1 and S4 touch the core only to raise a refusal and to
  rename a helper.
- The page computes no domain state: every path it sends back is a
  payload's string, and the `ready` flag is the only switch.
- C1 and C2 hold for every new module (`docs/CODE-STANDARDS.md`); the
  aid factory keeps `review_outputs.py` under 250 lines.
- **Module layout.** The issue names `webapp/_routes/<group>.py`; the
  WA-1 plans put their read routes in flat modules (`webapp/paper.py`,
  `corpus.py`, `drafts.py`, `review.py`, `book.py`). This plan follows
  the issue for its own routes and moves nothing of WA-1's.
- No new gate. No route reads or writes a citekey; `draft render`'s
  own gate check (`render.py:123`) is the core's, unchanged. Fixtures
  use the sample project's keys and drafts.

**Ruled out:** a route that takes `write`, `accept`, `output_dir` or
any selector from the body; an output path outside the regenerable
mirrors; serving any file from the static mount; a general file-read
route; a CSP change; pdf.js in the bundle; a confirmation dialog on a
tier-2 button; `discover --html` and `--app` before #1277.

**Risks.**

- **A render blocks reads behind it** for seconds (F, R1). The fix is
  \#1269's, after measurement.
- **The agent and the person render the same draft at once.** The
  agent's command runs in its own process, outside the executor and
  the in-flight set; the last writer wins, and the cost is a re-run,
  which is what tier 2 means. #1339's per-tab draft lock binds the
  agent, not the person's buttons.
- **A symlink swapped between check and use** can redirect a write.
  Anyone who can do that already writes the project; `_output_dir` and
  `report_dir` confine again inside the core.
- **Open may be missing** where V1 fails; Download always works.

## Coverage

Python stays at 100% line and branch: `tests/webapp/` carries the
paths, the in-flight set, every route and the download route;
`tests/feature-parity/` or `tests/webapp/` the parity cases, with the
PDF ones marked `slow` as `pyproject.toml:152-155` defines;
`tests/core/policy/test_decide_tier2.py` the policy census;
`tests/webapp/agent/` the end-to-end case on the fake Claude Code. On
the CI legs that deselect `slow`, `--format md` and `tex` cases carry
the route's branches. vitest stays at 100% line, branch, function and
statement per file: `files.ts` and `outputs.ts` carry the branches,
component tests `OutputResult` and the action entries. The smoke test
counts toward neither bar.

## Questions for the owner

Answered by the owner on 2026-12-01; E and S4 apply the answer.

### Q1. A refused draft render inside `figure look`

`figure look --draft` re-renders the draft. When that render was
refused, the payload's `pdf` was `null` and the reason went to stderr
only (1275 plan, P7, "For the owner: add the message to the payload").
In the webapp nothing reads stderr, so Look with a draft showed no PDF
and no reason.

- **(a)** Add `render_refused: str | None` to `FigureLookPayload`, the
  message the CLI prints; additive, and the text mode is unchanged.
- **(b)** Leave the payload; the page says only that no PDF was made.

**Decided (owner, 2026-12-01): (a).** The refused render's message is
added to `figure look`'s payload as `render_refused`, additively; the
text mode is unchanged. S4 builds it.

Nothing else here conflicts with `docs/APPROVAL-MODEL.md` or the tier
table: every route is a tier-2 row the table assigns to #1270, called
on a person's click; rows 8 and 9 wait for #1277 as R7 says; and the
agent's path to the same commands is `decide`'s, unchanged.
