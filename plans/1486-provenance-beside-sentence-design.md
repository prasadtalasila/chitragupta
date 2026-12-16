# #1486 The supporting passage beside each cited sentence, in Edit and Read view

Issue: #1486 (CW-4 of epic #1482; builds on #1479). Wireframes: branch
`issue-assets/webapp-layout`, `wireframes/proposals/provenance-beside-sentence/final/`
(01-12, plus 10b). Earlier rounds sit beside it and are superseded by `final/`.

## Intent

A non-fiction writer in Chakrabarty et al. (C&C '24, §6.2) could not check
a generated fact because nothing showed where it came from. chitragupta
already knows: `review provenance` finds, for each citation, the passage in
the cited paper that shares the sentence's words, and `review support`
scores whether a passage entails the sentence. Both are reports, read away
from the text. This issue puts that evidence beside the sentence, in the
webapp's Edit view and Read view, and lets the author act on it there: see
the source, accept the citation as it stands, or rephrase the sentence.
Every action also exists in the CLI over the same core.

## Goals

- In Edit view and Read view, a margin panel of **cards**, shared by every
  card type. Two types now: **Style** (#1479's findings, Edit view only)
  and **Sources** (new). Later types register into the same panel.
- A Source card per citation showing the matched passage and page, the
  wording band, the entailment score, and the three actions
  **See source · Accept · Rephrase**.
- **See source** opens the cited paper in an overlay that reuses the
  Corpus page's reader (`frontend/src/paper/PaperReader.vue`), focused on
  the matched passage, with "Show the passage before / after" and "Open
  whole paper".
- **Accept** records the judgement in the review agenda's existing
  acceptance record (`review agenda --accept`). The draft is not changed.
- A card is never shown as current when its sentence has changed since the
  evidence was computed.
- CLI parity: a per-sentence lookup, a passage-focused `draft paper`, and
  an un-accept command.
- 100 % line and branch coverage (house bar), Python and frontend.

## Non-goals

- Style cards in Read view (they point at source-file columns that Read
  view does not have). The panel lists Style as "Edit view only".
- "Ignore this rule for this draft" for Vale findings. Skipped by the owner.
- A reason or a date on an acceptance.
- An agent-driven Rephrase. Rephrase selects the sentence for the author
  to retype, like #1479's "Edit here".
- Changing how `provenance` or `support` score anything, or their bands.

## Anti-goals

- A passage shown as current for a sentence that has changed since.
- A support score shown beside a passage it was not computed for.
- A fixed entailment cutoff. `support` is "ranked, never banded"
  (`chitragupta/core/review/claim_support.py`, `docs/REVIEW.md`); the agenda
  ranks rather than filters (`chitragupta/core/review/agenda/_items_findings.py:185`).
- A second acceptance record that can disagree with `review agenda`.
- The agent accepting on the author's behalf. `review agenda --accept` is
  policy row 83, tier 4, human only.
- Any computation of evidence in the browser (house rule: the core
  computes, the page displays).
- Any citekey in a fixture, doc or example that is not real. Use
  `docs/examples/sample-project`'s keys.

## Decisions made by the owner

1. **Both views.** Edit view and Read view show margin cards (not a
   popover in Read view). In Read view the panel is hidden by default.
2. **Freshness, option A.** `review provenance` re-runs after each save.
   A card stays current while its own sentence is unchanged; otherwise it
   is drawn dashed, "edited, re-checks after save", with no passage.
3. **Source view.** See source opens the Corpus page's Markdown reader in
   an overlay (not a PDF; no PDF route). ✕ or Esc closes it. It opens on
   the matched passage only, with "Show the passage before" / "after",
   which add one neighbouring passage per click, and "Open whole paper".
4. **Generic card selector.** One chip per card type (`Sources 4 · Style 5`),
   each type with its own sub-filters:
   - Sources: All · Weak · No support · Check · Edited · Accepted
   - Style: All · Errors · Warnings · Suggestions · Dismissed (#1479's chips, moved)
   Inline at wide widths, folded into "Filters ▾ (n on)" below. Remembered per view.
5. **Group cards (idea A).** Everything on a run of nearby lines folds into
   one card of one-line rows, mixed types, worst first. Each row has one
   quick action; clicking a row opens its full detail in place (several
   may be open). Style detail is #1479's: message, every fix choice,
   Dismiss, Edit here.
6. **Hide.** "Hide ▸" or Alt+C folds the panel to a 30 px strip with
   per-type counts; coloured dots beside line numbers mark lines with
   cards; clicking the strip or a dot reopens it. Under 640 px the panel
   is a drawer under the text, as #1479's cards are today; hidden, it is a
   single bar with counts.
7. **Scores.** The card shows the wording band and a bare entailment
   number, never an "entailed" label. When `support` scored a different
   passage than provenance matched, the card says so and links to that
   passage ("entailment 0.88 · p. 6 — the 0.88 is for a different
   passage, on p. 6").
8. **Check (Q1-A).** A source is marked **check** when its wording band is
   "supported" and its entailment score is among the **5 lowest** in the
   draft for such citations (count configurable). A rank, not a cutoff.
   The card adds "Same words, different claim: read the passage before
   trusting this citation."
9. **Buttons.** Every flagged source row (weak, no support, check) offers
   **See source · Accept · Rephrase**. A supported row offers See source
   only. A collapsed row's quick action is See source.
10. **Accept = agenda acceptance**, worded "Accept", with no reason. One
    click accepts (Q2-A); the row leaves its group for the Accepted filter
    and an "Accepted … · Undo" message shows for a few seconds. Un-accept
    is always available under the Accepted filter.
    **Later support runs (option A, taken by default 2026-12-15):** an
    accepted card stays accepted when support later scores its citation,
    and comes back only if that score puts it among the "check" citations.
    The agenda keeps listing the new `claim-support` item until it is
    accepted there, as it lists every scored citation today.
11. **Run support needs confirmation.** It is slow and loads a model. A
    dialog states the citation count, how long the last run on this draft
    took (or "can take several minutes" when unknown), that it runs in the
    background, and that it needs the `enrich` extra.
12. **Shipping.** Several PATCH PRs, then one final PR that bumps MINOR,
    closes #1486, and is released (release authorised). This overrides the
    usual one-PR-per-issue rule for this issue only.

## Approaches considered

- **Freshness.** (A, chosen) re-run provenance on save; (B) read filed
  reports only and label per sentence, with a Run button; (C) whole-report
  stale after any save. B makes the author click Run constantly while
  editing; C makes cards stale most of the time.
- **Dense lines.** (A, chosen) group card per line run; (B) one card per
  type per line with a pager; (C) merge same-rule findings and one card per
  sentence with a tab per citekey. B hides findings behind the pager; C
  partly reverses #1479's one-card-per-occurrence decision.
- **Dismissing a source.** (D1, chosen) reuse `review agenda --accept`;
  (D2) a new `sources-dismissed.md`. D2 leaves the agenda listing what the
  author set aside: two records that disagree.
- **Check.** (A, chosen) rank, bottom 5; (B) fixed cutoff 0.5, which
  reverses a documented rule; (C) no check state, which loses the
  misstated-claim warning, the one case only entailment catches.

## Design

### Core: one sources payload per draft

A new read in `chitragupta/core/review/` builds, for a draft, the list of
Source cards the webapp shows and the CLI prints. It reads, never scores:

- **Provenance findings**, from the provenance run (see Freshness). Each
  has `id` (hash of citekey + claim sentence), `line`, `citekey`, `claim`,
  `band`, and its passage (`page`, `text`).
- **The passage's digest** (`paper_passages.passage_digest`) and its index
  in the paper's passage list, so See source can find it.
  `/api/paper` and `review provenance` use the same ladder
  (`passages.source_passages`) in the same order.
- **Support findings**, from the filed `support` JSON when present, matched
  by the same finding id (provenance and support hash the same
  `(citekey, claim)` pair). `support`'s JSON gains the passage it scored
  (page, digest), so the card can tell whether it is the same passage
  (decision 7). Its Markdown report is unchanged.
- **State** per card: `supported` / `weak` / `no support` (provenance
  band), `check` (decision 8), `edited` (sentence changed since the
  evidence), `accepted` (in the acceptance record), and whether the support
  report is missing or stale.
- **Agenda item ids** for the card: the `unsupported-claim` item and, when
  support has scored it, the `claim-support` item, computed with
  `agenda._identity.item_id` and the section anchor, so Accept and
  Un-accept address exactly what the agenda shows.

The check rank (decision 8) lives here. *(Builder-check call)* It ranks
citations whose wording band is "supported" **and** whose support score is
current for the present sentence; accepted citations **stay in** the
ranking (they are shown as accepted, not flagged), so accepting does not
promote the next citation into "check"; a sentence citing the same key
twice counts once. Its count is a config key under
`[review]`, default 5; `docs/REVIEW.md` says why it is a rank.

### Freshness

- After each save, the webapp re-checks provenance **for the sentences
  whose finding id is not in the last provenance report**, on a background
  lane; a save never waits for it. Cards for unchanged sentences keep
  their evidence. *(Builder-check call)* The re-check **files** the result:
  it rewrites `<stem>.provenance.json` and `.md` through the existing
  `write_report` path, recomputing only the changed sentences and reusing
  the rest. One filed report means the cards, `--line`, and
  `review agenda --accept` (which resolves ids against the filed JSONs,
  `agenda/_accept.py:_resolve`) always see the same evidence. Same
  policy row as today (61).
- *(Builder-check call)* The same re-check also runs when the draft's
  modification time is newer than its provenance report: on opening the
  draft in the webapp, and whenever the webapp's existing mtime staleness
  check (#1452) sees the file change (the agent, another editor,
  `draft carry`, a CLI reviser). With no provenance report filed yet, the
  first open runs the whole report. The dashed card reads "changed since
  the last check · re-checking…" while one is pending.
- A card whose sentence is edited but not yet saved, or saved but not yet
  re-checked, is dashed: "edited, re-checks after save". Its See source
  is disabled.
- Support is never re-run automatically. A support score is shown only
  while the support report has a finding with the same id; otherwise the
  card says "support not run since this sentence changed".
- If the paper was re-parsed and the passage's digest is no longer in it,
  See source says "the paper was re-parsed; this passage is no longer in
  it" and offers Open whole paper. It never highlights a different
  passage.

### Accept and Un-accept

- Accept calls `review agenda <draft> --accept <id> [<id>]` with the
  card's one or two item ids (decision 10). Accepting a card accepts both
  of its flags. A card counts as accepted while its `unsupported-claim`
  item, or its `claim-support` item, is in the record; it returns only
  when it becomes "check" and that check's `claim-support` id is not in
  the record (decision 10, option A).
- The record (`content/review/<stem>.accepted.json`) is unchanged in
  format: no reason, no date.
- New: `review agenda <draft> --unaccept <id> [<id>]` removes entries.
  New policy row (the next free number; 123 at the time of writing): tier 4, human
  only, like row 83.
- What the author is told: the draft is not changed; the agenda and the
  cards stop flagging it until the sentence or its section heading
  changes; `dossier export` bundles the acceptance record and
  `dossier restore` brings it back; carrying a section to another
  draft (#1497) does not carry its acceptances.

### CLI

- `review provenance <draft> --line N` prints the cards for the sentence(s)
  on line N: citekey, page, passage index and count, passage text, wording
  band, entailment (with "different passage" or "not run since this
  sentence changed" as in the webapp), state, and the `draft paper`
  command to see the source. It runs the normal report (row 61 is
  unchanged).
- `draft paper <citekey> --passage <digest> [--context N]` prints the
  matched passage and N passages either side. Read-only; row 104 covers it.
- `review agenda --accept` / `--unaccept` as above.

### Webapp

- **Card panel.** `frontend/src/editor/StyleCards.vue`'s layout (cards
  level with their text, pushed down when they would overlap; a drawer
  under 640 px) moves into a type-independent panel. A card type
  registers: name, which views it appears in, how to load its cards, its
  sub-filters, its anchor (Edit: line and column via the CodeMirror
  `place`; Read: the rendered block's `data-line`,
  `frontend/src/document/render.ts:97`, and the claim text within it),
  and how a row and its detail render.
- **Group cards** per decision 5. A group is a run of lines whose cards
  would otherwise overlap.
- **Sources header line:** "Support report: <age>, <n> sentences changed
  since · Run support…".
- **See source overlay:** a dialog around `PaperReader`, opened with the
  passage selected by digest, in a focused mode that shows only the
  selected passage plus the ones the author expanded; "Open whole paper"
  switches the same reader to its normal feed.
- **Rephrase:** in Edit view, selects the claim sentence and focuses the
  editor; in Read view, switches to Edit view first.
- **Accept** posts to the agenda accept route; an "Accepted … · Undo"
  message calls un-accept.
- **Run support…** opens the confirmation (decision 11), then starts the
  existing support write route (row 78) as a background job; cards
  refresh when it finishes.

### Docs

`docs/REVIEW.md` (the check rank, the cards), `docs/AGENDA.md`
(`--unaccept`, acceptance from the webapp), `docs/CLI.md`
(`--line`, `--passage`/`--context`), the webapp help bundle, and an
INSPIRATION.md credit to Chakrabarty et al. (owed per the CW epic).

## Slices (separate PATCH PRs, then the MINOR)

1. **Core and CLI:** the sources payload, support JSON gaining its
   passage, the check rank, `--line`, `draft paper --passage/--context`,
   `--unaccept` and its policy row.
2. **Generic card panel, Style only:** move #1479's layout and chips into
   the panel with no visible change, so #1479's tests guard the refactor.
3. **Sources in Edit view:** group cards, freshness on save, Accept with
   Undo, Rephrase, Run support confirmation, Hide and the strip.
4. **Read view and the See source overlay.**
5. **Final PR:** docs and INSPIRATION.md, MINOR bump, closes #1486,
   release.

## Left to the builder

- Where the sources payload's route lives and its name; how the per-sentence
  re-check is exposed (a core function the webapp calls in-process is the
  house pattern; only corpus sync/enrich run as a subprocess).
- How "the last run took …" is measured. If no duration is recorded today,
  record it when support runs from the webapp; otherwise show "can take
  several minutes".
- The exact rule for which lines form one group card.
- How the focused overlay mode is added to `PaperReader` without changing
  the Corpus page.
- The Alt+C binding goes through `frontend/src/keys/shortcuts.ts`; if it
  clashes, pick another and say so in the PR.
- *(Builder-check call)* Read view for a `.tex` draft (`TexRead` has no
  `data-line`): anchor cards by the claim text inside the rendered
  paragraph; if no anchor can be found, the panel says "Sources: Edit view
  only for this draft" rather than guessing a position.
- Test structure, following the house rules (no comments in tests).

## Release

Slices 1-4 are PATCH bumps, merged on green CI. The final PR bumps MINOR,
closes #1486, and the release follows it (GitHub and PyPI).
