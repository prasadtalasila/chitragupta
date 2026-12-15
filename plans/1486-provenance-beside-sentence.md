# #1486 The supporting passage beside each cited sentence: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Source cards (passage, page, wording band, entailment, See source ·
Accept · Rephrase) beside every cited sentence in the webapp's Edit and Read
views, inside a generic card panel shared with #1479's Style cards, with CLI
parity.

**Architecture:** the core builds one *sources payload* per draft from the
filed provenance and support reports and the agenda's acceptance record; the
CLI prints it (`review provenance --line`), the webapp reads it through a
route and draws it. The browser computes nothing about evidence.

**Tech Stack:** Python 3.12+, argparse CLI, FastAPI/Starlette routes with
pydantic bodies, Vue 3 + CodeMirror 6 + markdown-it, pytest, vitest,
Playwright e2e.

**Spec:** `plans/1486-provenance-beside-sentence-design.md`. Read it first;
its "Decisions made by the owner" are binding and this plan does not
restate them. Wireframes: branch `issue-assets/webapp-layout`,
`wireframes/proposals/provenance-beside-sentence/final/`.

## Global Constraints

- Read `DEVELOPER-AGENTS.md` and `docs/CODE-STANDARDS.md` before the first
  edit: module ≤ 250 code lines, function ≤ 25 statements, comments only for
  a binding constraint, none in tests.
- In a `.claude/worktrees` checkout run `cp config.toml.example config.toml`
  once before pytest (untracked).
- Citekeys in fixtures, docs and examples: only real ones from
  `docs/examples/sample-project/papers/bibliography.bib` or keys the existing
  provenance/support tests already use. Never invent one.
- `assets/schemas/` is generated: change the core TypedDict, then
  `python -m scripts.gen_schemas`. `frontend/src/api/generated/` is never
  committed.
- 100 % line and branch coverage, Python and frontend; `bash
  scripts/check_local.sh` green before each push.
- Every webapp feature has a CLI twin over the same core function (owner
  rule). Agent limits are policy rows, not a missing CLI verb.
- Wording on screen: **See source**, **Accept**, **Rephrase**,
  **Run support…**, "check", "Accepted … · Undo". Never "Dismiss" on a
  source, never "entailed"/"verified".
- Commits and PRs: no AI co-author trailer. Version: each of PR 1-4 takes the
  next PATCH; PR 5 takes the MINOR and closes #1486.

## Review Focus

1. A draft with **no provenance report filed yet** opened in the webapp: the
   panel shows "checking sources…", runs the full report once, then cards.
   Never an empty panel that looks like "no citations". (Task 1.4 test.)
2. A citation whose **source is unreadable** (provenance `note` set, page-only
   passages): a card with the note, See source opens the whole paper, no
   "0.00" score. (Task 1.1 test.)
3. The **same citekey cited twice in one sentence**, and two sentences with
   identical text citing the same key (same finding id): one card per
   (line, citekey), check rank counts the id once. (Task 1.2 test.)
4. **Paper re-parsed** so the passage digest is gone: See source shows
   "this passage is no longer in the paper" and Open whole paper; CLI
   `draft paper --passage <digest>` refuses with the same sentence, exit 2.
   (Task 1.3 test.)
5. **Accept clicked, then Undo, then the sentence edited**: the record holds
   no entry after Undo; an edited sentence gets a new id and its card is
   unaccepted. (Task 3.3 test.)

---

## PR 1 — Core and CLI (PATCH)

Branch `1486-1-core`. Files map: new `chitragupta/core/review/sources.py`
(payload + check rank), `chitragupta/core/review/_sources_render.py` (CLI
text), changes to `claim_support.py`/`_claim_support_render.py`,
`citation_provenance.py`, `agenda/_accept.py`, `agenda/__init__.py`,
`core/draft/paper_passages.py`, `core/policy/rows.py`, CLI modules under
`chitragupta/cli/review/` and `chitragupta/cli/draft/paper.py`. Tests mirror
under `tests/core/review/`, `tests/cli/`.

### Task 1.1: Sources payload

**Interfaces — Produces** (in `chitragupta/core/review/sources.py`):

```python
SourceState = Literal["supported", "weak", "no support", "check", "edited", "accepted"]

class SourcePassage(TypedDict):
    page: int | None
    text: str | None
    digest: str | None      # paper_passages.passage_digest(text); None when page-only
    index: int | None       # position in paper_passages(citekey)["passages"]

class SourceSupport(TypedDict):
    score: float | None
    same_passage: bool      # support scored the passage shown
    passage: SourcePassage | None   # the one support scored, when different
    stale: bool             # no support finding with this id

class SourceCard(TypedDict):
    id: str                 # provenance finding id (citekey + claim)
    line: int
    citekey: str
    claim: str
    band: str               # provenance band verbatim
    state: SourceState
    passage: SourcePassage | None
    support: SourceSupport | None   # None when no support report is filed
    note: str | None        # provenance note (unreadable source)
    agenda_ids: list[str]   # unsupported-claim and/or claim-support item ids

class SourcesPayload(review.AidEnvelope):
    cards: list[SourceCard]         # in line order
    support_report: Literal["missing", "current", "stale"]
    changed_since_support: int      # sentences whose id is absent from support
    citations: int                  # count `Run support…` shows

def sources_payload(draft: Path) -> SourcesPayload
```

- [ ] Tests in `tests/core/review/test_sources.py`: `test_card_per_citation_in_line_order`,
  `test_band_maps_to_state` (supported/weak/no support found → the three
  states), `test_unreadable_source_keeps_note_and_no_score`,
  `test_support_same_passage_true_when_digests_match`,
  `test_support_different_passage_carries_its_page`,
  `test_support_stale_when_id_absent`, `test_no_support_report_gives_none`,
  `test_agenda_ids_match_agenda_items` (equal to the ids
  `collect_agenda` raises for that citation). Build drafts and ledgers with
  the fixtures `tests/core/review/test_citation_provenance.py` and
  `test_review_claim_support.py` already use. Run; FAIL.
- [ ] `claim_support`: the support JSON finding gains
  `passage: {"page", "digest"}` (the scored passage). Markdown unchanged.
  Regenerate schemas.
- [ ] Implement `sources_payload`; it reads the filed
  `<stem>.provenance.json` and `<stem>.support.json` (never runs an aid) and
  computes ids with `agenda._identity.item_id` + `section_anchor`. Run; PASS.
- [ ] Commit.

### Task 1.2: Check rank and accepted state

**Interfaces — Produces:** `def check_ids(cards: list[SourceCard], count: int) -> set[str]`;
config key `[review] check_count`, `config.REVIEW_CHECK_COUNT`, default `5`.

- [ ] Tests: `test_check_is_lowest_scores_among_supported_wording`,
  `test_check_ignores_stale_or_missing_support`,
  `test_accepted_cards_stay_in_rank` (accepting a check card does not make
  the 6th lowest a check), `test_duplicate_id_counted_once`,
  `test_check_count_from_config`, `test_accepted_state_when_any_agenda_id_recorded`,
  `test_accepted_card_returns_when_it_becomes_check_unaccepted` (option A:
  accepted via `unsupported-claim` only, later in bottom 5 with an
  unaccepted `claim-support` id → state `check`). FAIL.
- [ ] Implement; `state` precedence: edited > accepted (unless option-A
  return) > check > band. PASS. Commit.

### Task 1.3: `draft paper --passage/--context`

**Interfaces — Produces:** `build_paper(citekey, *, passage: str | None = None, context: int = 0)`;
with `passage`, payload `passages` holds the matched one and `context` either
side, plus `focus: int` (its index in the full list).

- [ ] Tests in `tests/core/draft/test_paper_passages.py` and the CLI test:
  `test_passage_and_context_window`, `test_context_clamped_at_ends`,
  `test_unknown_digest_refused` (message "this passage is no longer in the
  paper", exit 2). FAIL → implement → PASS. Row 104 unchanged; add a policy
  test that `draft paper k --passage d --context 2` stays tier 1. Commit.

### Task 1.4: Per-sentence provenance re-check, filed

**Interfaces — Produces:** `def recheck(draft: Path) -> Report` in
`citation_provenance.py`: re-scores only claims whose finding id is absent
from the filed JSON, reuses the rest, and files `.md` + `.json` through
`write_report`. With no filed JSON it runs the full report.

- [ ] Tests: `test_recheck_reuses_unchanged_findings` (score call count =
  changed claims only), `test_recheck_files_report`,
  `test_recheck_without_report_runs_all`,
  `test_recheck_result_equals_full_run` (same findings as `build_report`).
  FAIL → implement → PASS. Commit.

### Task 1.5: `review provenance --line N` and `review agenda --unaccept`

- [ ] `review provenance <draft> --line N` prints the cards for line N from
  `sources_payload` after the normal run (row 61 unchanged), text via
  `_sources_render.py`, `--json` the cards. Output shape: the example in the
  spec's CLI section (citekey, page, "passage i of n", passage, wording,
  entailment or "different passage, p. X" or "support not run since this
  sentence changed", state, `draft paper … --passage …` line).
- [ ] `review agenda <draft> --unaccept <id>…` removes entries from
  `<stem>.accepted.json`; unknown id refused, exit 2. New row (next free
  number, 123 at writing): tier 4, `_HUMAN`, flags `("--unaccept",)`.
  Webapp `/api/review/agenda/unaccept` beside the existing accept route in
  `webapp/_routes/project_authored.py` + `authored_views.py`.
- [ ] Tests: CLI text and JSON for `--line`, line with no citation (prints
  "no citation on line N", exit 0), `--unaccept` round trip, refusal,
  policy tier test, tier-4 route test in `tests/webapp/test_tier4_routes.py`.
- [ ] Docs: `docs/CLI.md` entries. Regenerate schemas. `check_local.sh`.
  PATCH bump. Commit, PR, Fable review, merge on green.

## PR 2 — Generic card panel, Style only (PATCH)

Branch `1486-2-panel`. No visible change: #1479's tests must pass unmodified
except imports/selectors that moved.

### Task 2.1: Card types and the panel

**Interfaces — Produces** (`frontend/src/cards/`):

```ts
export type View = "edit" | "read";
export interface CardRow { id: string; line: number; worst: number; type: string }
export interface CardType<R extends CardRow = CardRow> {
  name: string;                         // chip label, e.g. "Style"
  views: readonly View[];
  filters: readonly { key: string; label: string; test(row: R): boolean }[];
  rows(): R[];                          // already loaded, reactive
  quick: Component;                     // collapsed row's one action
  detail: Component;                    // opened row
}
CardPanel.vue  props { view: View; types: CardType[]; anchor(row): number | null; revision: number }
```

- `frontend/src/cards/CardPanel.vue`: type chips (types not in `view` shown
  disabled "· Edit view only"), per-type filter rows inline ≥ 1440 px else
  "Filters ▾ (n on)" popover, group cards (rows whose anchors fall within one
  card height merge; worst first), Hide ▸ / Alt+C (through
  `frontend/src/keys/shortcuts.ts`) → 30 px strip with counts, drawer under
  640 px. Filter and hidden state persisted per view (existing store
  pattern).
- `frontend/src/cards/styleType.ts`: Style as a `CardType` built from
  `StyleFinding` (`editor/findings.ts`); its quick action and detail reuse
  `StyleCards.vue`'s fix / dismiss / restore / Edit here logic, moved, not
  rewritten.
- [ ] Tests (`frontend/tests/cards-panel.test.ts`): chips and counts,
  disabled type in read view, filters inline vs popover by width, grouping
  of overlapping anchors, worst-first order, hide/strip/reopen, Alt+C,
  drawer under 640, persistence per view. Port
  `editor-style-cards.test.ts` to drive Style through the panel. FAIL →
  implement → PASS.
- [ ] Gutter dots when hidden: CodeMirror gutter marker per line with rows.
- [ ] e2e `frontend/e2e/style-cards.ts` passes unchanged. `check_local.sh`.
  PATCH. PR, Fable review, merge on green.

## PR 3 — Sources in Edit view (PATCH)

Branch `1486-3-sources-edit`.

### Task 3.1: Route and loading

- [ ] Read route `GET /api/review/sources?draft=` → `sources_payload`
  (follow `ReadRoute` in `webapp/_routes/review_reads.py`; tier 1 read).
  Write route `POST /api/review/provenance/recheck` → `recheck` on the spare
  lane (row 61). Tests in `tests/webapp/test_read_views.py` /
  `test_tier2_routes.py`.
- [ ] `frontend/src/api/sources.ts`: `getSources(draft)`, `recheck(draft)`,
  `accept(draft, ids)`, `unaccept(draft, ids)`.
- [ ] Trigger recheck after each save and when the draft's mtime is newer
  than the provenance report (on open, and from the existing #1452 mtime
  check). While pending, edited cards read "changed since the last check ·
  re-checking…". Vitest for each trigger.

### Task 3.2: Sources card type

- [ ] `frontend/src/cards/sourcesType.ts` + `SourceDetail.vue`: filters All ·
  Weak · No support · Check · Edited · Accepted; quick action See source;
  detail = passage with page, `wording: <band>` pill, `entailment 0.88` or
  `entailment 0.88 · p. 6` + "The 0.88 is for a different passage, on p. 6,
  which the entailment model chose." + link, or "support not run since this
  sentence changed"; check note "Same words, different claim: read the
  passage before trusting this citation."; buttons See source · Accept ·
  Rephrase on weak / no support / check, See source only on supported;
  edited card dashed with See source disabled.
- [ ] Header line "Support report: <age>, <n> sentences changed since ·
  Run support…"; confirmation dialog copy per spec decision 11 (citations
  count; last duration when recorded, else "can take several minutes";
  background; `enrich` extra). Run starts route row 78 as a job; cards
  reload on completion. Record the run's duration where the job finishes
  if nothing records it today.
- [ ] Tests (`frontend/tests/cards-sources.test.ts`) for every string and
  state above, from fixtures built on sample-project keys.

### Task 3.3: Accept, Undo, Rephrase

- [ ] Accept posts `agenda_ids`; row leaves for Accepted; toast "Accepted
  <citekey> · line <n> · Undo" ~5 s; Undo → unaccept. Accepted filter rows
  carry Un-accept. Rephrase selects the claim sentence in CodeMirror and
  focuses it.
- [ ] Tests incl. Review Focus 5. e2e: one flow open → expand → Accept →
  Undo on the seed reader project. `check_local.sh`. PATCH. PR, Fable
  review, merge on green.

## PR 4 — Read view and the See source overlay (PATCH)

Branch `1486-4-read-overlay`.

### Task 4.1: Read view panel

- [ ] Mount `CardPanel` in the Markdown read view
  (`frontend/src/document/MarkdownRead.vue`) with `view="read"`, hidden by
  default. Anchor = rendered block `data-line` + claim text offset within
  it. For `TexRead` (no `data-line`) anchor by claim text; if none found,
  panel says "Sources: Edit view only for this draft". Rephrase switches to
  Edit view with the sentence selected.
- [ ] Tests: anchoring, hidden default, tex fallback, Rephrase switch.

### Task 4.2: See source overlay

- [ ] `frontend/src/paper/SourceOverlay.vue`: dialog (✕, Esc) wrapping
  `PaperReader` in a focused mode: only the passage at `focus` plus expanded
  neighbours; "▲ Show the passage before" / "▼ … after" add one each;
  "Open whole paper" switches to the normal feed. Matched passage
  highlighted with its header "p. N · matched passage · wording … ·
  entailment …". Find by digest in the loaded paper; missing digest →
  "the paper was re-parsed; this passage is no longer in it" + Open whole
  paper; no passage (no support / page-only) → opens the whole paper at its
  start. The Corpus page's reader behaviour is unchanged (its tests pass
  unmodified).
- [ ] Tests (`frontend/tests/source-overlay.test.ts`) for each case and Esc.
  e2e: open from an Edit-view card and close. `check_local.sh`. PATCH. PR,
  Fable review, merge on green.

## PR 5 — Docs, MINOR, release

Branch `1486-5-release`.

- [ ] `docs/REVIEW.md` (cards, check as a rank and why), `docs/AGENDA.md`
  (`--unaccept`, Accept from the webapp, what Accept does not change),
  `docs/web/DRAFT-ITERATION.md` (panel, filters, hide, overlay), webapp help
  bundle (watch the size cap), `INSPIRATION.md` credit to Chakrabarty et al.
  C&C '24 §6.2, `docs/ROADMAP` row for CW-4 marked done.
- [ ] MINOR bump, PR body closes #1486, Fable review, merge on green, then
  tag and release (GitHub + PyPI) per DEVELOPER-AGENTS.md.
