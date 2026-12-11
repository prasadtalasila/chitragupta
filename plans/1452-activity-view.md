# Activity view Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

Status: **planned, not built.** Written 2026-12-11 for issue #1452 on branch
`1452-activity-view`. **Build starts only after #1455 has merged and this
branch is rebased on that `main`** (Task 0).

**Goal:** `review activity` gives one read-only row per draft (last change,
each review report current or stale, open agenda items, gate result,
workflow step), and the webapp shows it on a custom Activity screen reached
through a new place switcher (Home | Corpus | Activity) in the top bar of
every screen.

**Architecture:** a review-layer builder derives every row on each call from
files on disk: `build_dossier_list()` for the drafts,
`dossier/_steps.steps_entry()` for gate, agenda and step,
`draft_diff/_revlog.entries()` for the last logged change, and the review
report files' modification times for staleness. Nothing is stored and no
lock is taken. `review_index` gains a per-draft stale count so Home's tree
and the switcher's badge stay cheap.

**Tech Stack:** Python standard library, argparse, the `Invocation` /
`Envelope` / `ReadRoute` plumbing, `scripts/gen_schemas.py`; Vue 3,
vue-router, Pinia, shadcn-vue, vitest, the Chrome e2e harness.

**Spec:** [plans/1452-activity-view-design.md](1452-activity-view-design.md)
(approved 2026-12-11). Pattern to copy for every registration file: commit
4e8f5a648 (`draft dossier discover`, #1454) and #1455's PR.

## Global Constraints

- Read-only and lock-free; no report, cache or index is written.
- Stale means: the newer of a report's `.md`/`.json` modification times is
  **strictly older** than the draft file's modification time.
- `activity` is **not** a review aid: not in `core/review.AIDS`, never
  passed to `report_path`; the "eleven aids" wording stays.
- The browser computes nothing: every mark, count and label comes from a
  payload.
- No citekey appears anywhere in the payload, CLI text or screen.
- No new check is promoted into a gate.
- 100% line and branch coverage (Python and frontend), as CI enforces.
- One branch, one PR, one MINOR bump (next MINOR after `main` at rebase
  time), released after merge.
- No comments or docstrings except for critical constraints; none in tests.

## Review Focus

1. A draft whose dossier is missing or records no genre: the row still
   appears, with `step: null` and the reason text. Test in Task 3.
2. `revisions.md` missing, empty, holding only the template comment, or a
   malformed date (`2026-13-40`): falls back to the file date, never raises.
   Tests in Tasks 1 and 3.
3. No ledger (a fresh project): rows still appear with `gate: null` and
   `gate_problem` set; the command does not exit 1. Test in Task 3.
4. A report present only as `.json`, or only as `.md`, and a report whose
   time equals the draft's: counts once; equal time is `current`. Tests in
   Task 2.
5. `--since` that is not `YYYY-MM-DD`, and `--limit 0`: refused as a usage
   error (exit 2, the `UsageRefused` path), not a traceback. Tests in Task
   4.

---

### Task 0: Rebase and align with #1455

**Files:** none new; re-read `plans/1455-usage-panel.md` and #1455's merged
diff.

- [ ] **Step 1:** `git fetch origin main && git rebase origin/main`; resolve
      conflicts (only `plans/` exists on this branch).
- [ ] **Step 2:** Read #1455's final `draft dossier discover` parser and
      payload. If its filter vocabulary differs from `--draft`, `--limit`,
      `total`, `filters`, `summary`, rename this plan's flags and fields to
      match before Task 3, and note the renames under this task.
- [ ] **Step 3:** If #1456 has merged, note the module that compares
      modification times (`webapp/_routes/_mtime.py` in its plan); Task 2
      moves it down to `chitragupta/core/` and reuses it instead of writing
      a second one.
- [ ] **Step 4:** Copy `config.toml.example` to `config.toml` in the
      worktree; run `uv run pytest -x -q` and `cd frontend && npm test` to
      get a green baseline.

**Task 0 outcome (2026-12-11, after rebase on f81fd79e7, `main` 9.12.0):**
Issue #1455 merged as PR #1459 and #1456 as PR #1457. #1455's payload carries
`filters`, `summary`, `total` and `truncated`; its `Filters` has no `limit`.
So: `ActivityFilters` drops `limit`, and the payload gains `truncated: bool`
(`total > len(rows)`). #1456 left `webapp/_routes/_mtime.py` (`iso_at`,
`iso_modified`); Task 2 moves it to `chitragupta/core/mtime.py` and the
webapp imports it from there. This issue's version is 9.13.0.

### Task 1: `revisions.md` bullet entries

**Files:**

- Modify: `chitragupta/core/draft/draft_diff/_revlog.py` (`_ENTRY_START`)
- Test: `tests/core/draft/test_draft_diff_revlog.py` (extend the existing
  revlog tests; create the file if none exists)

**Interfaces:**

- Produces: `entries(revisions_md: str) -> list[LogEntry]` now also matches
  `- YYYY-MM-DD: title` lines; `LogEntry.date` stays `"YYYY-MM-DD"`.

- [ ] **Step 1: Failing tests**

```python
def test_bullet_entries_are_entries():
    text = "# Revisions\n\n- 2026-11-07: cut repeated runs\n  Sections: Simulation\n- 2026-11-09 - tidy\n"
    found = entries(text)
    assert [e.date for e in found] == ["2026-11-07", "2026-11-09"]
    assert found[0].title == "cut repeated runs"
    assert found[0].sections == ["Simulation"]

def test_heading_entries_still_parse():
    assert [e.date for e in entries("## 2026-09-17 -- first\n")] == ["2026-09-17"]

def test_a_bullet_without_a_date_is_not_an_entry():
    assert entries("- Sections: a\n- nothing dated\n") == []
```

- [ ] **Step 2:** Run `uv run pytest
      tests/core/draft/test_draft_diff_revlog.py -q`; expect the first test
      to FAIL (0 entries).
- [ ] **Step 3:** Change `_ENTRY_START` to accept an optional leading dash
      before the date, and a trailing `:` as a separator alongside `--`,
      `—`, `-`.
- [ ] **Step 4:** Run the file plus `uv run pytest tests -q -k "draft_diff
      or revlog"`; expect PASS.
- [ ] **Step 5:** Commit: `Read bullet-style revisions.md entries in draft
      diff (#1452)`.

### Task 2: Review report files and staleness in the review layer

**Files:**

- Create: `chitragupta/core/review/_report_files.py`
- Modify: `chitragupta/webapp/_routes/review_files.py` (use it; add `stale`
  to `ReviewCount`)
- Modify: `frontend/src/api/reviewFiles.ts`,
  `frontend/src/stores/landing.ts` (read `stale`)
- Test: `tests/core/review/test_report_files.py`,
  `tests/webapp/test_webapp_review_files.py`

**Interfaces:**

- Produces (`_report_files.py`):
  - `KINDS: tuple[str, ...]` (moved verbatim from `review_files.py`)
  - `class ReportFile(TypedDict): kind: str; md: str | None; json: str |
    None; modified: str | None; status: Literal["current", "stale"] | None`
  - `def report_files(draft: Path) -> list[ReportFile]` — every kind in
    `KINDS` plus any other suffix found, `status` `None` when neither file
    exists
  - `def is_stale(report_mtime: float, draft_mtime: float) -> bool` —
    `report_mtime < draft_mtime` (or the moved #1456 helper)
- Produces (route): `ReviewCount` gains `stale: int`; `/api/review/files`
  reports gain `status`. URLs unchanged.
- Produces (frontend): `landing.reviews: Record<string, { reports: number;
  stale: number }> | null`; `landing.staleDrafts: number | null` (drafts
  with `stale > 0`).

- [ ] **Step 1: Failing tests** (use `os.utime` to set times; fixtures from
      `tests/core/review/conftest.py`)

```python
def test_report_older_than_draft_is_stale(tmp_drafts):
    draft = tmp_drafts.draft("survey/a.md", mtime=200)
    tmp_drafts.report(draft, "support", "md", mtime=100)
    assert _status(report_files(draft), "support") == "stale"

def test_equal_times_are_current(tmp_drafts):
    draft = tmp_drafts.draft("survey/a.md", mtime=200)
    tmp_drafts.report(draft, "support", "json", mtime=200)
    assert _status(report_files(draft), "support") == "current"

def test_newer_of_md_and_json_decides(tmp_drafts):
    draft = tmp_drafts.draft("survey/a.md", mtime=200)
    tmp_drafts.report(draft, "verbatim", "md", mtime=100)
    tmp_drafts.report(draft, "verbatim", "json", mtime=300)
    assert _status(report_files(draft), "verbatim") == "current"

def test_missing_report_has_no_status(tmp_drafts):
    draft = tmp_drafts.draft("survey/a.md", mtime=200)
    assert _status(report_files(draft), "coverage") is None
```

Route test: `GET /api/review/index` returns `{"draft": ..., "reports": 2,
"stale": 1}` for a draft with one stale and one current report.

- [ ] **Step 2:** Run both test files; expect FAIL (module missing, no
      `stale`).
- [ ] **Step 3:** Implement `_report_files.py`; make `review_files.py`
      import `KINDS`, `report_files` from it and drop its private copies;
      add `stale` to `_index`.
- [ ] **Step 4:** Update `reviewFiles.ts` types and `landing.ts`; adjust
      `frontend/tests/landing-store.test.ts` for the new shape and add
      `staleDrafts` cases (null while loading, count when ready).
- [ ] **Step 5:** Run `uv run pytest tests/core/review tests/webapp -q` and
      `cd frontend && npm test -- landing`; expect PASS.
- [ ] **Step 6:** Commit: `Mark review reports older than their draft as
      stale (#1452)`.

### Task 3: `build_activity`

**Files:**

- Create: `chitragupta/core/review/activity.py` (builder, `Invocation`,
  payload types); split rows into
  `chitragupta/core/review/_activity_rows.py` if the file passes ~200 lines
- Test: `tests/core/review/test_activity.py`

**Interfaces:**

- Consumes: `build_dossier_list()`, `steps_entry(Path) -> StepsEntry`,
  `_revlog.entries`, `report_files`, `REVISIONS_MD`, `dossier_dir`.
- Produces:
  - `ACTIVITY = Invocation("review activity", Option("since", "--since"),
    Option("draft", "--draft"), Flag("stale", "--stale"), Option("limit",
    "--limit", kind="int", default=50))`
  - `class LastChange(TypedDict): date: str | None; source:
    Literal["revisions", "file"] | None`
  - `class ActivityRow(TypedDict): draft: str | None; dossier: str; title:
    str | None; genre: str | None; last_change: LastChange; step: str |
    None; step_label: str | None; step_reason: str | None; gate:
    Literal["pass", "fail"] | None; gate_failures: int | None; gate_problem:
    str | None; open_items: int | None; agenda_stale: bool; reports:
    list[ReportFile]; stale_reports: int`
  - `class ActivitySummary(TypedDict): shown: int; with_stale: int;
    gate_failing: int`
  - `class ActivityFilters(TypedDict): since: str | None; draft: str | None;
    stale: bool; limit: int`
  - `class ReviewActivityPayload(Envelope): view: Literal["activity"];
    filters: ActivityFilters; total: int; summary: ActivitySummary; rows:
    list[ActivityRow]`
  - `@results.command(ACTIVITY) def build_activity(*, since: str | None =
    None, draft: str | None = None, stale: bool = False, limit: int = 50) ->
    ReviewActivityPayload`

Rules the tests pin:

- `last_change`: the later of the newest dated `revisions.md` entry and the
  draft file's date (`build_dossier_list()`'s `modified`, date part);
  `source` names which. Invalid dates are ignored. A draft with neither:
  both `None`, sorted last.
- Rows sort by `last_change.date` descending, then dossier name ascending.
- `--since D` keeps rows whose date is `>= D`; `--draft` keeps dossiers
  whose name contains the text (case-insensitive), as `discover --draft`
  resolves; `--stale` keeps rows with `stale_reports > 0`. `total` counts
  after filtering, before `--limit`.
- `open_items`: `len(entry.agenda["items"])`, `None` without an agenda;
  `agenda_stale` = `entry.agenda["older_than_draft"]`.
- `gate`: `"pass"`/`"fail"` from `entry.gate`, `gate_failures` the failing
  count; with `gate_problem` set, `gate` is `None`.
- `since` not `YYYY-MM-DD` or `limit < 1` raise `UsageRefused`. No dossiers:
  empty rows plus `events.note("No drafts found, so there is no activity to
  show.")`.

- [ ] **Step 1: Failing tests**, one per rule above plus Review Focus 1-3,
      e.g.

```python
def test_bullet_revision_newer_than_file_wins(project):
    project.draft("review-digest/sim.md", modified="2026-11-01")
    project.revisions("review-digest/sim", "- 2026-11-07: cut repeats\n")
    row = build_activity()["rows"][0]
    assert row["last_change"] == {"date": "2026-11-07", "source": "revisions"}

def test_unknown_genre_keeps_the_row(project):
    project.draft("misc/x.md", genre=None)
    row = build_activity()["rows"][0]
    assert row["step"] is None and row["step_reason"]

def test_no_ledger_reports_gate_problem(project_without_ledger):
    row = build_activity()["rows"][0]
    assert row["gate"] is None and row["gate_problem"]

def test_since_filters_and_total_counts_before_limit(project_with_three_drafts):
    payload = build_activity(since="2026-11-05", limit=1)
    assert payload["total"] == 2 and len(payload["rows"]) == 1

def test_bad_since_is_refused():
    with pytest.raises(UsageRefused):
        build_activity(since="11/05/2026")
```

- [ ] **Step 2:** Run `uv run pytest tests/core/review/test_activity.py -q`;
      expect FAIL (import error).
- [ ] **Step 3:** Implement the builder.
- [ ] **Step 4:** Run the file; expect PASS; then `uv run pytest tests/core
      -q`.
- [ ] **Step 5:** Measure on `/workspace` (23 dossiers): `time uv run python
      -m chitragupta.review activity --json >/dev/null` after Task 4; record
      the time in the PR body (design measured 0.8 s for `steps_entry`
      alone).
- [ ] **Step 6:** Commit: `Derive one activity row per draft in the review
      layer (#1452)`.

### Task 4: CLI verb, policy row, schema and docs

**Files:**

- Create: `chitragupta/cli/review/activity.py` (`build_parser`, `run`,
  `render_text`)
- Modify: `chitragupta/cli/review/_registry.py` (add `VERBS` beside `AIDS`
  for non-aid verbs; the drift check still compares only `AIDS`),
  `chitragupta/cli/review/__init__.py` (register both maps; `DESCRIPTION`
  unchanged), `chitragupta/cli/command_help.py` (help line),
  `chitragupta/core/policy/rows.py` (`Row(<next free>, "review activity", 1,
  **_RD)`; `DISPLAY["review activity"] = "since draft stale limit"`)
- Generate: `assets/schemas/review/activity.schema.json` and `.params.json`
  via `uv run python scripts/gen_schemas.py`
- Docs: `docs/REVIEW.md` (new section "Activity across drafts", saying it is
  not an aid), `docs/CLI.md`, `docs/ARCHITECTURE.md` (file-table rows for
  `activity.py`, `_report_files.py`), `docs/APPROVAL-MODEL.md` (the new row)
- Tests: `tests/cli/review/test_activity.py`; update the
  census/parity/packaging tables the #1454 commit touched
  (`tests/cli/test_census.py`, `tests/cli/test_json_refusals.py`,
  `tests/core/policy/test_rows.py`, `tests/feature-parity/*`,
  `tests/test_packaging_command_table.py`, `tests/test_features_doc.py`) —
  let each failing table name what it needs

**Interfaces:**

- Consumes: `build_activity`, `ACTIVITY`.
- Produces: `python -m chitragupta.review activity [--since D] [--draft T]
  [--stale] [--limit N] [--json]`; text output exactly as
  `wf1452/4-cli.png`: a summary line, a header row `changed  draft  step
  gate  agenda  reviews`, one line per draft, `*` after a date whose source
  is `file`, and the two footer lines.

- [ ] **Step 1: Failing tests**: text output for a two-draft fixture (golden
      string); `--json` round-trips the payload; `--since 11/05/2026` and
      `--limit 0` exit 2 with the refusal on stderr; `python -m
      chitragupta.review --help` lists `activity`.
- [ ] **Step 2:** Run; expect FAIL.
- [ ] **Step 3:** Implement parser, renderer, registry, help, policy row;
      run `gen_schemas.py`.
- [ ] **Step 4:** Run `uv run pytest tests -q -x`; fix each census table it
      names; expect PASS.
- [ ] **Step 5:** Write the docs; run `uv run pytest tests/test_docs_pins.py
      tests/test_features_doc.py -q`.
- [ ] **Step 6:** Commit: `Add review activity to the CLI (#1452)`.

### Task 5: Read route

**Files:**

- Modify: `chitragupta/webapp/_routes/review_reads.py` (`class
  Activity(Query): since: Text | None = None; draft: Text | None = None;
  stale: bool = False; limit: Count | None = None` and a
  `ReadRoute("/api/review/activity", Activity, build_activity, ...)`),
  `chitragupta/webapp/_routes/read_views.py`
  (`ReadView("/api/review/activity", "review activity", _same("since",
  "draft", "stale", "limit"))`)
- Regenerate: `assets/schemas/webapp/read-views.json`, frontend generated
  types (`npm run gen:types` or the #1276 script)
- Test: `tests/webapp/test_review_activity_route.py`,
  `tests/webapp/test_read_views.py`

- [ ] **Step 1: Failing tests**: `GET
      /api/review/activity?since=2026-11-05&stale=true` equals the builder's
      payload for the same arguments; an undeclared key is refused (400);
      `since=bad` gives the refusal's status.
- [ ] **Step 2:** Run; expect FAIL.
- [ ] **Step 3:** Add the route and view; regenerate.
- [ ] **Step 4:** Run `uv run pytest tests/webapp -q`; expect PASS.
- [ ] **Step 5:** Commit: `Serve review activity to the webapp (#1452)`.

### Task 6: Activity screen

**Files:**

- Create: `frontend/src/api/activity.ts` (`getActivity(filters:
  ActivityFilters): Promise<ReviewActivityPayload>`),
  `frontend/src/stores/activity.ts` (state
  `idle|loading|ready|error|offline`, `filters` mirrored to the route
  query), `frontend/src/activity/ActivityScreen.vue`, `ActivityFilters.vue`
  (form + removable chips), `ActivityTable.vue` (desktop/tablet),
  `ActivityCards.vue` (narrow), `ReportChip.vue`
- Modify: `frontend/src/router.ts` (`{ path: "/activity", name: "activity",
  component: ActivityScreen, meta: { screen: "activity" } }`),
  `frontend/src/shell/screens.ts` (`Screen` gains `"activity"`, `Tab` gains
  `"activity"`, `SCREENS.activity = { flex: "main", side: null, tabs:
  ["activity", "agent"], first: "main", middle: null }`, `OWN.activity =
  "activity"`, `TAB_TITLES.activity = "Activity"`)
- Test: `frontend/tests/activity-store.test.ts`,
  `frontend/tests/activity-screen.test.ts`

Behaviour (from `wf1452/2-activity.png`, `3-phone.png`):

- Filters: Changed since (date input), Draft (text, suggestions = dossier
  names from `landing`'s list), "Only drafts with stale reviews", Limit;
  **Show** writes them to the query and loads. One chip per set filter; ✕
  clears it and reloads.
- Summary: `"{shown} of {total} drafts · {with_stale} with stale reviews ·
  {gate_failing} fails the gate"` from `summary`/`total`.
- Row/card: dossier name links to `/drafts/<draft>`; Last change date plus
  source (`revisions.md` / `file date`); step label pill; gate pill (`pass`
  green, `fail · N` red, problem text muted); agenda (`N open`, `· stale`
  amber when `agenda_stale`, `none filed` when null); one `ReportChip` per
  report with a status: green `kind` when current, amber `kind · D Mon` when
  stale; each links to `/drafts/<draft>/-/reviews/<kind>`.
- Narrow tier: cards, and the filters behind a **Filters (n)** button
  opening a Sheet.
- Footer line: "Read only. Nothing here re-runs a review or the gate; run
  them from the draft's Steps."

- [ ] **Step 1: Failing tests**: store loads from the query and writes back
      on Show; removing a chip drops that key and reloads; table renders the
      three gate states, both agenda states and both chip states from a
      fixture payload; narrow tier renders cards; no date or count is
      computed in the component (fixture values appear verbatim).
- [ ] **Step 2:** Run `cd frontend && npm test -- activity`; expect FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `npm test` and `npm run lint`; expect PASS with 100%
      coverage.
- [ ] **Step 5:** Commit: `Show every draft's activity on its own screen
      (#1452)`.

### Task 7: Place switcher and Home marks

**Files:**

- Create: `frontend/src/shell/PlaceSwitcher.vue`,
  `frontend/src/shell/places.ts` (`type Place = "home" | "corpus" |
  "activity"`; `placeOf(screen: Screen): Place` — landing, draft, book,
  dossier, review → `home`; corpus, reader → `corpus`; activity →
  `activity`; `PLACES` with label, route and icon)
- Modify: `frontend/src/shell/TopBar.vue` (switcher after the logo/version;
  segmented at `wide`, a `DropdownMenu` labelled "{Place} ▾" at `medium` and
  `narrow`), `frontend/src/shell/BreadcrumbNav.vue` (drop the leading Home
  crumb from every trail; landing and activity show no crumbs),
  `frontend/src/shell/screens.ts` (`SCREENS.landing.tabs = ["home",
  "agent"]`), `frontend/src/landing/ContinueList.vue` (remove the Topics
  link), `frontend/src/landing/DraftActions.vue` (amber `"{n} stale"` chip
  or green `current` from `landing.reviews[draft].stale`; title text `"{n}
  of {reports} reports are older than the draft"`)
- Test: `frontend/tests/place-switcher.test.ts`, update `topbar.test.ts`,
  `breadcrumb.test.ts`, `landing-tree.test.ts`, `landing.test.ts`,
  `corpus-screen.test.ts`; e2e `frontend/e2e/places.e2e.test.ts`

Behaviour (from `wf1452/8-nav-switcher.png`):

- The current place is filled (segmented) or named (dropdown). Choosing one
  navigates to `/`, `/corpus/search` or `/activity`.
- Activity shows `landing.staleDrafts` as a badge when it is above 0, on its
  segment and on the closed dropdown; hidden while null.
- Keyboard: segments are a `role="tablist"`-free group of links with
  `aria-current="page"` on the current one; the dropdown is the shadcn-vue
  `DropdownMenu`.

- [ ] **Step 1: Failing tests**: `placeOf` for all eight screens; segmented
      at wide and dropdown at medium/narrow; badge shown at 4, hidden at 0
      and null; breadcrumb for a draft no longer starts with Home; Home tree
      shows `2 stale` and `current`; Continue has no Topics link; landing
      narrow tabs are Home and Agent.
- [ ] **Step 2:** Run `npm test -- place topbar breadcrumb landing`; expect
      FAIL.
- [ ] **Step 3:** Implement.
- [ ] **Step 4:** Run `npm test`; then the e2e: for each screen (landing,
      corpus, reader, draft, dossier, review, book, activity) at 1440, 1024
      and 375 px, the switcher is visible, names the right place, and
      reaches Activity; run `npm run e2e` with `CHROME_PATH` set per
      `reference_headless_chrome_for_smoke_tests`.
- [ ] **Step 5:** Update `docs/web/` (the Home and navigation pages, and a
      new Activity page linked from `docs/web/README.md`) and refresh any
      doc screenshot the docs-screenshots test names.
- [ ] **Step 6:** Commit: `Switch between Home, Corpus and Activity from
      every screen (#1452)`.

### Task 8: Whole-branch check, version, PR

- [ ] **Step 1:** Bump `pyproject.toml` to the next MINOR after
      `origin/main`'s version; `uv lock`.
- [ ] **Step 2:** Run `bash scripts/check_local.sh`; expect green.
- [ ] **Step 3:** Whole-branch review by a Fable reviewer subagent (the
      owner asked for Fable); fix what it confirms.
- [ ] **Step 4:** Push, open one PR closing #1452, follow it to green CI,
      merge with `scripts/merge_pr.py`, then tag and release per
      DEVELOPER-AGENTS.md's "Versioning and releases".
