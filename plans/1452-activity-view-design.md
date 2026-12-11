# Activity view: design

Status: **design approved by the owner on 2026-12-11; not built.** Written 2026-12-11
for issue #1452, on branch `1452-activity-view` (from `main` at
4e8f5a648). The implementation plan comes after this and must not start
coding until #1455 has merged (see Sequencing).

## Intent

A person returning to a project after weeks away opens drafts one by one
to learn what happened. #1450 answers cross-draft questions about
*papers*; nothing answers them about *drafts*. This view gives one row per
draft: when it last changed, which of its review reports are older than
the draft, how many agenda items are still open, whether it passes the
gate, and which workflow step it is on.

The most valuable column is staleness. Today a review report written
before the draft's last edit reads as current.

## Goals

- One read-only command, `review activity`, one row per draft in the
  dossier list.
- Each row: last change, each review report marked `current` or `stale`,
  open agenda items, gate result, workflow step.
- `--since <date>` keeps only drafts that changed on or after that date.
- `--json`, with a schema in `assets/schemas/`, as every read command has.
- A custom Activity screen showing the same payload, and stale marks on
  Home's Continue tree, which already counts each draft's review reports.

## Non-goals

- Re-running a review, re-gating, or repairing a draft. The view reports;
  the person decides what to run.
- A "draft changed since last render" signal. #1456 owns that, in the
  webapp only.
- Book-level rows (`union`, assembled books). Units appear as the drafts
  they are, if the dossier list has them.
- Citekeys. The view is about drafts, not papers, and prints none.

## Anti-goals (a failure even if it works)

- A stored index or cache. Every answer is derived on the call.
- A report rewritten to carry a date or a fingerprint. Reports stay
  byte-identical across reruns (`core/review/__init__.py`, `header`).
- Anything the browser computes. The payload carries every mark and count
  the page shows.
- A check promoted into a gate. Staleness and open items are advisory.
- Taking the write lock. The view must work during a `sync`.

## Constraints

- **Layering.** The drafting layer must not read review reports
  (`docs/ARCHITECTURE.md`). The review layer already reads drafting
  files (dossier, sections, drift). So the command is a review-layer verb.
- **Lock-free and read-only**, like `dossier discover`.
- **Reader shape copies #1455's final one**: views chosen by flag,
  filters that combine with a blank meaning all, `--limit` with `total`
  reported, `--json`, a `filters` echo and a `summary` of counts in the
  payload. #1455 is still changing that shape, so the plan is written
  against what merges.
- **100% line and branch coverage**, as every PR in this repo.
- **One branch, one PR, one MINOR bump**, per the owner's
  one-PR-per-issue rule (this overrides the issue's "1-2 PRs").

## Approaches considered

| Approach | Trade-off | Verdict |
| --- | --- | --- |
| **Derive on each call** in one review-layer builder that reads the files on disk and calls the existing in-process builders | Cheap, always current, matches `dossier discover` and the issue | **Chosen** |
| Stored index refreshed by a command | Faster on huge projects, but goes stale and needs its own refresh; the issue says measure first, and every source is a small file | Rejected |
| Shell out to each existing command per draft and merge output | One subprocess per draft per column; slow, and the merge logic would end up in the webapp | Rejected |

**Staleness rule (owner's choice, option A):** a report is `stale` when
the newer of its `.md`/`.json` files' modification times is older than
the draft file's modification time. Same rule #1456 uses for renders.
Rejected: recording the draft's digest in every report (option B); exact
and copy-proof, but changes all eleven aids' report formats. Revisit only
if modification times give wrong answers in practice (a `git checkout`
or a copied project resets them).

## The design

### Command

`python -m chitragupta.review activity [--since YYYY-MM-DD] [--draft <dossier name>] [--stale] [--limit N] [--json]`

- `--draft` narrows to one draft; `--stale` keeps only drafts with at
  least one stale report. They combine with `--since`. No flag means
  every draft. (Builder's call: drop or rename these if #1455's final
  flag vocabulary suggests other names; keep `--since`.)
- Rows sort by last change, newest first; a draft with no known change
  date sorts last.

### Row fields and their sources

Most of a row already exists: `dossier/_steps.steps_entry(draft)` returns
the gate result, the filed agenda (its items, and `older_than_draft` by
modification time) and the current stage. The builder calls it once per
draft and adds what it lacks. Measured 2026-12-11 on the owner's project:
23 dossiers, `build_dossier_list()` 0.01 s, `steps_entry` over all of them
0.8 s. That is fast enough to derive on every call; no index.

| Field | Source | Notes |
| --- | --- | --- |
| `draft`, `dossier`, `title`, `genre` | `build_dossier_list()` and `steps_entry` | Same draft list Home and `review_files._index` use |
| `last_change` | the newer of (a) the newest dated entry in the dossier's `revisions.md` and (b) the draft file's date (`build_dossier_list()`'s `modified`) | Carries `source: revisions / file`. Taking the newer catches a hand edit made after the last logged revision. Dates only, no time of day |
| `reports[]` | `review_files`' kind list and file glob, moved into the review layer | Each: `kind`, `modified`, `status` (`current` / `stale`) by the staleness rule |
| `open_items` | `steps_entry(...).agenda` | The filed `agenda.json` items are already the open ones: `agenda/__init__.py` drops accepted and stale-span items before filing, so nothing is subtracted again. `null` when no agenda is filed (not "stale"). When `older_than_draft`, the count is shown with a stale mark. Never re-runs the agenda (a slow verb) |
| `gate` | `steps_entry(...).gate` / `gate_problem` | `pass` / `fail` plus the failing count, or the problem text |
| `step` | `steps_entry(...).current` and that stage's `label` | `null`, with `steps_entry`'s `reason`, for a dossier with no known genre |

**Reading `revisions.md`.** Reuse `draft_diff/_revlog.entries`. Its entry
pattern accepts `## YYYY-MM-DD ...` headings but not the bullet form
`- YYYY-MM-DD: ...` that the review-digest dossiers use, so those entries
are missed today (also by `draft diff`). Extend the pattern to accept a
leading `- `; that fixes `draft diff` too, and is tested on both shapes.

**`--since`** compares `last_change` by date: a draft changed on the given
day is kept.

Payload also carries `filters` (resolved), `total`, and a `summary`:
drafts shown, drafts with a stale report, drafts failing the gate.

### Code placement

- Builder: `chitragupta/core/review/activity.py` (plus private helpers as
  needed). **It is not an aid**: it never files a report, so it stays out
  of `review.AIDS` and out of `report_path`'s suffixes, and the
  "eleven aids" count does not change. It is a verb on the review
  dispatcher beside the aids; if `cli/review/_registry.py`'s check that
  the registry equals `AIDS` stands in the way, the registry learns a
  separate list of non-aid verbs. (Designer's call, made after the
  builder check.)
- Layering note: `steps_entry` lives in the drafting layer and already
  reads the filed agenda report. The activity builder calls it from the
  review layer, which is the allowed direction.
- The report-listing logic now in `webapp/_routes/review_files.py`
  (`KINDS`, `_kinds`, `_report`, `_modified`) moves to the review layer so
  both the route and the builder use one copy. The route keeps its URLs
  and payloads unchanged.
- Modification-time comparison: reuse #1456's `webapp/_routes/_mtime.py`
  if it has merged, moved down to `core/` if the builder needs it there;
  otherwise a small helper in `core/review/`, consolidated on rebase.

### Webapp

**Owner's choice (2026-12-11): a custom Activity screen**, not the generic
read-view form. The reason is the one #1455 gives for its Usage view:
cards and chips read better than console text. Wireframes (draft names
are real, the figures are made up) are in the session scratchpad,
`wf1452/1-home.png` to `5-placement.png`.

- `GET /api/review/activity` through `ReadRoute`, listed in
  `read_views.py` so its CLI leaf and fields stay in `read-views.json`.
  The screen is its own component, as #1455's Usage view is.
- Desktop: a filter bar (changed since, draft, stale only, limit), chips
  you can remove for each filter, a summary line, then one row per draft:
  draft, last change and its source, step, gate, agenda, and one chip per
  review report (green when current, amber with its date when stale).
  Clicking a draft opens its Steps; clicking a report chip opens that
  review.
- Phone: rows become cards; the filters fold into one Filters sheet.
- Home's Continue tree: each draft gets an amber "N stale" chip, or a
  green "current" one, beside its Reviews count.
- **Navigation: the place switcher (owner's choice, 2026-12-11,
  `8-nav-switcher.png`).** One control in the top bar names the current
  place and switches between Home, Corpus and Activity, on every screen.
  - Desktop (1200px and up): a segmented control after the logo and
    version, with the current place filled.
  - Tablet (900-1199px) and phone (under 900px): the same choices in a
    "Home ▾" dropdown on the place's name.
  - Activity carries the count of drafts with a stale review as a badge,
    on the segment and on the closed dropdown, so it stays visible.
  - It replaces the "Home" crumb. Draft, Book, Dossier and Review screens
    show their own crumbs after it.
  - The underlined Topics link below Home's Continue list goes. Topics is
    reached through Corpus, whose menu already lists it.
  - Phone bottom tabs keep holding each screen's own panes. Home's tabs
    drop Corpus, which the switcher now reaches, leaving Home and Agent.
  - Rejected: text links in the top bar (`6-nav-links.png`; takes about
    210px and pushes search to an icon below 1000px), and a left icon
    rail (`7-nav-rail.png`; two columns of navigation beside the left
    panes of Draft, Dossier and Review).
  - This touches the shell (`TopBar.vue`, `BreadcrumbNav.vue`,
    `screens.ts`, `NarrowTabs.vue`, `ContinueList.vue`) for every screen,
    so its end-to-end tests cover each screen at all three widths.

### Docs

`docs/REVIEW.md` (the new aid), `docs/CLI.md`, `docs/ARCHITECTURE.md`
(file table rows), and the webapp guide page that covers Home. Not the
five WRITE-A-* guides.

## Sequencing

1. Wait for #1455 to merge; read its final reader shape and flags.
2. If #1456 has merged, reuse its modification-time helper.
3. Write the implementation plan (`plans/1452-activity-view.md`) against
   that `main`, then build.

## Left to the builder

- Exact private module split and names under `core/review/`.
- Whether Home's stale mark comes from the activity payload or an
  extended `review_index`.
- Text output layout of the CLI (one line per draft is the default
  expectation).
- Re-measuring on the largest local project and recording the time in
  the PR; only if it is slow does a stored index come back for
  discussion.

## Calls made after the builder check

A reviewer read this design cold and asked five questions. All were
answerable from the code or settled as minor; none needed the owner:

1. `activity` is a non-aid verb, not in `review.AIDS` (Code placement).
2. Open items are the filed agenda's items as they stand; no second
   subtraction, no agenda re-run (Row fields).
3. Rows come from `steps_entry`, measured at 0.8 s for 23 drafts.
4. `revisions.md` is read with `_revlog.entries`, extended to the bullet
   form; `--since` is date-only.
5. A stale agenda keeps its count with a stale mark; no agenda is `null`.
