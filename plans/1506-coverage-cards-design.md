# #1506 Coverage cards: the uncited papers each section's own queries found

Issue: #1506. Builds on #1479 (card panel) and #1486 (Source cards, paper
overlay). Wireframes: branch `issue-assets/webapp-layout`,
`wireframes/proposals/coverage-cards/` (c01-c13 plus c08b), generator in
`wireframes/src/coverage-cards/coverage.py`. All wireframes use the real
draft `content/drafts/deep-research/digital-twin-platforms.md` and its real
search results.

## Intent

`review coverage` re-runs a draft's recorded retrieval queries and lists
the top-k papers the draft does not cite. Today the list is flat (one
finding per citekey, no query, no line), long (75 per draft on average,
146 uncited on dt-platforms), and read away from the text. An author revising a
survey or chapter wants to decide, **section by section**, whether a source
was missed, and to record "considered and left out" so the next revision
does not ask again.

This issue puts those papers beside the section whose queries found them,
as a new **Coverage** card type, and lets the author open the paper on the
retrieved passage or reject it. A rejection is written to the dossier's
`rejected.md`, which already holds that kind of judgement and is read by
the next revision. Nothing ever inserts a citation.

## Goals

- A **Coverage** card at each `##` heading of the draft, listing the
  papers that the section's queries found, that the draft cites nowhere,
  and that `rejected.md` does not already name. Best rank first, no cap.
- A **Whole draft** card at the title line for queries that fit no single
  section.
- Per row: **See source** and **Reject**, side by side. Reject on a row is
  one click.
- **See source** opens the #1486 overlay on the passage the coverage
  search retrieved. Its footer has **Reject…**, which opens an inline,
  optional reason box inside the overlay.
- The overlay gains a footer of card actions for every card type: the
  Sources overlay shows **Accept** and **Rephrase** there for flagged
  citations.
- `retrieval.md` gains a `section` column, written from now on, so new
  drafts place queries exactly.
- CLI parity: `review coverage <draft> --section <heading>`,
  `--reject <citekey> [--reason <text>]`, `--unreject <citekey>`.
- 100 % line and branch coverage, Python and frontend.

## Non-goals

- Any action that inserts, adds or suggests a citation.
- An agenda class for coverage (the issue rules it out: an uncited
  candidate is a judgement, not a defect).
- Changing how `retrieval.search` ranks, or `review coverage`'s report
  numbers (`coverage_pct`, totals).
- A cap or "top N" per section.
- Back-filling the `section` column into existing `retrieval.md` files.

## Anti-goals

- A citekey shown that the ledger did not return. Every row comes from
  `retrieval.search` over the ledger; the card only reads it.
- A card that deletes a judgement the author or a drafting session wrote:
  `--unreject` removes only rows that `--reject` wrote.
- A save that waits on the searches (29 s on dt-platforms, see
  Constraints).
- Query-to-section placement computed in the browser. The core computes
  each card's anchor; the page displays it (#1486's lesson: browser text
  matching failed on 179/3098 real claims).
- An agent rejecting a paper on the author's behalf.

## Decisions made by the owner (2026-12-16)

1. **Hide what is already judged.** Show only uncited papers whose citekey
   does not appear anywhere in `rejected.md`, under any query. Rejecting
   appends a row to `rejected.md`.
2. **Reason is optional.** With none typed, the reason cell reads
   `rejected from coverage card, no reason given`, so the column is never
   blank.
3. **Undo.** `--unreject` (and the card's Unreject and the toast's Undo)
   removes only a row the reject command wrote. Hand-written rows show
   "written while drafting" and no Unreject.
4. **No cap.** Every unjudged paper shows, best rank first.
5. **Placement.** Text match now, plus a new `section` column in
   `retrieval.md` from now on (see Design §2).
6. **Reject on a row is one click** (fixed reason, toast with Undo and Add
   reason). **Reject…** in the overlay opens a reason box **inside the
   overlay** (no second dialog).
7. **See source** reuses the #1486 overlay and its conventions, opened on
   the retrieved passage.
8. **The Sources overlay also gets a footer** with Accept and Rephrase on
   flagged citations (weak, no support, check). This changes a shipped
   #1486 screen; the owner approved it (wireframe c13).
9. **One PR** for the whole issue, MINOR bump, per the house rule.
10. Wireframes on the real dt-platforms draft.
11. **The `rejected.md` reader fix applies everywhere** (see Constraints).

## Constraints found during the brainstorm

- **`rejected.md` parsing.** `rejected_row_lines`
  (`chitragupta/core/draft/dossier/_citekeys.py:45`) calls `_citekeys`
  without `known`, so it reads only backticked keys. dt-platforms'
  `rejected.md` has 77 rows with bare, comma-listed, sometimes annotated
  keys (`marosi_interoperable_2022 (dup)`), and parses as **0** rows.
  Passing the ledger's keys as `known` reads them (66 of dt-platforms'
  candidates become "already rejected"). **Owner decision (2026-12-16):
  fix it everywhere in this PR.** One rule for "this draft rejected that
  paper", used by every reader and by the remover:
  - `rejected_row_lines` / `rejected_rows` / `rejected_reasons` read bare,
    comma-listed and annotated keys (with `known`);
  - `dossier discover` (`_discover_rows.py`) and drift (`_drift.py`) get
    that for free, and their output grows on real dossiers. Tests and
    docs for both are updated to match;
  - `_rejected_rows.drop_rejected` (used by `dossier renames` and carry)
    matches keys by the same rule, so a rename or carry never leaves a
    rejection behind that the cards still show.
- **Placement data.** None of dt-platforms' 96 recorded queries is an
  `outline.md` query or a heading. 11 of 21 real dossiers have an
  `outline.md`; surveys use headings as queries; deep-research without an
  outline uses free-form queries.
- **Cost.** `compute_coverage` on dt-platforms (96 queries, k=5) takes
  **29.4 s** (measured twice, 2026-12-16), not the ~305 ms in
  `docs/PERFORMANCE.md`, which was measured on a small draft.
- **Initial JS budget.** About 150,000 B with only a few hundred bytes
  of headroom (#1486). All new UI goes in the lazily loaded workspace
  chunk.
- **Policy.** Every new verb needs a row in
  `chitragupta/core/policy/rows.py` (highest row today: 124).

## Approaches considered

- **Shipping:** several PATCH PRs then a MINOR (as #1486) / **one PR (chosen
  by the owner)** / a separate issue for the overlay change (rejected: the
  Coverage overlay needs the same refactor, so the two would block each
  other).
- **Where a rejection lives:** `rejected.md` (chosen) / the agenda's
  acceptance record (rejected: the 200+ existing judgements in
  `rejected.md` would stay invisible to the card, and coverage has no
  agenda item).
- **Placement:** outline/headings only (rejected: all of dt-platforms
  lands in Whole draft) / text match only / **text match now plus a
  `section` column from now on (chosen)**.
- **Panel instead of cards** (the issue's fallback): not needed; the
  heading-anchored group cards fit the #1486 panel (c01).

## Design

### 1. Core: the coverage report keeps its queries

`compute_coverage` already loops query by query. It keeps, per candidate,
every `(query, rank, snippet)` that surfaced it. The report's uncited
findings gain `queries: [{query, rank}]`. Existing fields, ids and totals
do not change, so filed reports and `review agenda` keep working.

### 2. Core: placing each query at a section

Each recorded query gets one placement, tried in this order:

1. **`section` column** in `retrieval.md` names a heading that exists in
   the draft → that heading. (`exact`)
2. **`outline.md`** declares the query under a section whose heading
   exists in the draft → that heading. (`outline`)
3. The query **equals a `##` heading** (case- and whitespace-folded) →
   that heading. (`heading`)
4. **Text match:** score the query against each `##` section's text
   (heading plus body to the next `##`) with the ledger's own BM25
   tokeniser; place it at the best section when that score is above
   zero and at least 1.2 × the runner-up. (`text`)
5. Otherwise → **Whole draft**. (`none`)

Sections that are report apparatus are skipped as targets: the draft's
title line, `References`, and for deep-research the Summary, Synthesis
Briefing, Contradiction Map and Peer-Review scorecard. The builder takes
that list from the genre's template, not from this doc.

The brainstorm's prototype of step 4 (simple BM25 over `##` sections,
ratio 1.2) placed 68 of dt-platforms' 96 queries at a section and 28 in
Whole draft. Its misses (a "documentation" query sent to Whole draft
though the draft has a `### Documentation maturity` subsection) suggest
scoring `###` text but placing at the enclosing `##`. That is the builder's
call, measured on the 21 real dossiers.

The placement method is part of each row's detail ("placed here by
matching the query to this section's text", c02), so a wrong placement is
visible.

### 3. `retrieval.md` gains a `section` column

`draft retrieve search --log <draft>` gains `--section "<heading>"`, logged
as a twelfth cell. `_retrieval_rows` accepts 12 cells (older widths keep
padding; ten stays refused). When `--section` is absent and the query is
declared under an `outline.md` section, the logger fills the cell from the
outline. Each genre skill that logs retrieval passes `--section` for
the queries it runs for a section. A skill edit follows the carried-over
skill rules (no issue numbers in skill files, bench with `skill-bench`
before merging). Policy row 34's `allowed` args gain `section`.

### 4. Core: the cards' payload

A new read, `review coverage-cards <draft>` (name is the builder's), in
the same pattern as `review sources`
(`chitragupta/core/review/sources.py`): it **reads the filed
`<stem>.coverage.json` and never runs the searches**. On each call it
recomputes the cheap parts from the current files:

- cited set from the draft's current text,
- rejected set from `rejected.md` (with `known`),
- each `##` heading's current line,
- placement (§2), since it reads the current section text.

Each card carries: its heading and line (or `whole`), the queries placed
there with their placement method, rows to judge (citekey, title, best
rank, every `{query, rank}`, and the retrieved passage as `{page, index,
digest}` for the overlay), and rows already rejected (citekey, the
`rejected.md` reason, and whether `--reject` wrote it).

The retrieved passage is the parsed passage that holds most of the
search snippet (dt-platforms example: robles_composit_2026, passage 305 of
a snippet spanning 305-307, p. 13). The core maps snippet to passage, as
issue #1486 does for provenance. The browser only finds it by digest.

**Freshness.** The report is stale when the corpus was synced after it
was filed, or `retrieval.md` gained queries. Then the panel shows "Run
coverage…", confirming with the query count and the last run's duration
(a `<stem>.coverage.run.json` like `_support_run.py`). The run goes on the
background lane, and the page stays usable while it runs. Rejecting
and saving never re-run the searches: they only change the cheap parts
above. The wireframes' "re-checked on save" status line means exactly
that.

### 5. Reject and unreject

- `review coverage <draft> --reject <citekey> [--reason <text>]` appends
  `| <citekey> | <best query> | <reason or the fixed text> |` to
  `rejected.md`, creating the table from the dossier template if absent.
  It refuses a citekey not among the draft's current uncited candidates.
- Rows written by the command carry a marker so `--unreject` can find
  them and nothing else. The marker's form is the builder's call (a
  trailing HTML comment in the row is one option); it must survive
  `dossier renames` (`_renames.py` rewrites `rejected.md`) and must not
  break `rejected_row_lines`' three-cell rule.
- `--unreject <citekey>` removes those rows only; if the key is rejected
  only by hand-written rows it refuses and says so.
- Both are human-only policy rows (tier 4, `_HUMAN`, like row 123's
  `--unaccept`).
- Webapp routes call the same core, for parity (the owner's rule: every
  feature in both surfaces, over one core).

### 6. The overlay, generalised

`frontend/src/paper/SourceOverlay.vue` takes a `SourceCard` today. It
becomes a generic paper overlay taking: citekey, passage `{page, index,
digest}` or none, the description line, the marker header, and a footer
slot. All its conventions stay: ✕ or Esc closes it, ▲/▼ add one
neighbouring passage per click, "Open whole paper", "The paper was
re-parsed…" when the digest is gone, and the Corpus reader's state is
restored on close.

- **Sources** passes today's values ("Cited at line N: …", the
  wording/entailment header, the support note) and, for weak / no
  support / check rows, footer **Accept** and **Rephrase**. Accept runs
  the existing `review agenda --accept` path and closes the overlay with
  the usual Undo toast. Rephrase closes it and selects the sentence in
  Edit view, as the card's button does. Supported rows: empty footer (c13).
- **Coverage** passes "Found for § <heading> by "<query>", rank N · not
  cited in this draft", header `p. N · matched passage`, and footer
  **Reject…**. That opens an inline box (optional reason, a preview of the
  row to be written, Cancel / Reject). Reject closes the overlay and
  removes the row (c03).

### 7. The Coverage card type

A third `CardType` in `frontend/src/cards/`, beside `sourcesType.ts` and
`styleType.ts`:

- chip `Coverage <n to judge>`; views: Edit and Read; hidden by default in
  Read view, like Sources.
- filters: **To judge** (default), **Rejected**.
- one group card per heading, anchored at the heading's line; Whole draft
  at the title line; a heading with nothing to judge shows one green line
  "✓ <heading> · nothing to judge" (c01).
- row (summary/quick): citekey · best rank · "N queries" when more than
  one; quick actions **See source** and **Reject**. Detail: title,
  retrieved passage, every query and rank, placement method (c02).
- one-click Reject → toast "Rejected … · written to rejected.md · Undo ·
  Add reason". Add reason reopens the overlay's reason box for that row
  (c04).
- Rejected filter: reason, "from this card, <date>" with **Unreject**,
  or "written while drafting" without it (c05).
- disabled chip "Coverage · no recorded queries" when `retrieval.md` has
  no rows (c12). No query is ever invented.
- under 640 px: the drawer, as for other types (c10).

### 8. CLI

`review coverage <draft> --section "<heading>"` prints one section's rows
(rank, citekey, query) and its already-rejected rows (c11). Without
`--query`, queries come from `retrieval.md` as `review agenda` already
does. `--write` and `--formats` unchanged.

### 9. Calls made after the builder check (my calls, for the owner to check)

- **The CLI's new flags read the filed report, as the cards do.**
  `--section`, `--reject` and `--unreject` read `<stem>.coverage.json`
  plus the cheap parts of §4, through the same core as the cards, and
  never run the searches. With no filed report, `--section` and `--reject`
  refuse and say to run `review coverage <draft> --write` first. With a
  stale one, `--section` prints with a "stale" line and `--reject` still
  works (a rejection is a judgement about a paper, not about a ranking).
  Plain `review coverage` keeps running the searches and filing, as today.
- **Carry.** Carry may remove a row `--reject` wrote, like any rejected
  row (reopening a paper is exactly what carry does). Carry's Undo must
  restore the row byte for byte, marker included, so Unreject still
  works afterwards; a test covers it. `--unreject` is not logged in the
  carry/redo journal (#1498): it is its own undo.

## Left to the builder

- Command and route names; payload shape beyond the fields above.
- The text-match details (tokeniser reuse, `###` scoring, the 1.2 ratio)
  as long as it is measured on the 21 real dossiers and the numbers go in
  the PR.
- The reject-marker form, within §5's constraints.
- Caching the per-query search results (`retrieval_cache.py` may already
  serve).
- Exact wording of toasts and empty states, matching the wireframes.

## Testing and docs

- House bar: 100 % line and branch coverage; no comments in tests.
- Fixtures use only `docs/examples/sample-project` citekeys. Never a
  made-up key (CLAUDE.md's one rule).
- A parser test on a real-shaped `rejected.md` row with bare,
  comma-listed and annotated keys.
- e2e: one-click Reject and Undo; the overlay's reason box; Sources
  overlay footer Accept.
- Docs: `docs/REVIEW.md` (coverage section), the webapp guide's cards
  page, `docs/PERFORMANCE.md` (the 29 s figure), policy table.

## Release

One PR, MINOR bump. Release only if the owner says so.
