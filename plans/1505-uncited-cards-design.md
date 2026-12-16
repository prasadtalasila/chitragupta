# #1505 Uncited cards: each uncited sentence marked beside it, with a source to find or an acceptance to record

Issue: #1505. Builds on #1479 (card panel, Style) and #1486 (Sources
cards, `agenda --accept`/`--unaccept` from a card). Design for #1486:
`plans/1486-provenance-beside-sentence-design.md`; this one reuses its
panel, groups, filters, freshness and anchoring rules and says only what
differs.

## Intent

`review uncited` lists every sentence that carries no citation, but only
as a report read away from the text. An author revising a survey with
348 flagged sentences needs each one marked where it is, and needs to act
on it there: find a source in the corpus and cite it themselves, or
record that the sentence needs none. Every action also exists in the CLI
over the same core.

## Goals

- A third card type, **Uncited**, in the shared card panel, in **Edit
  view and Read view** (hidden by default in Read view, like Sources).
- One row per flagged sentence. Filters: **Bare** (default;
  `block_cites: false`), **In a citing block**, **Accepted**. Bare sorts
  above in-block.
- Actions: **Find a source**, **Accept** (with Undo) / **Unaccept**,
  **Edit here**.
- **One id per finding, everywhere.** An uncited finding's id becomes the
  agenda's `uncited-claim` item id (section heading + sentence). The
  report, the card, `--line` and `review agenda --accept` all name a
  sentence by the same 12 hex characters.
- The card never shows a sentence as current after it has changed.
- CLI parity: `review uncited-cards <draft>` and `review uncited <draft>
  --line N`.
- 100 % line and branch coverage, Python and frontend.

## Non-goals

- Inserting a citation. Find a source lists candidates; the author types
  the citation themselves.
- Logging Find a source's search in the dossier's `retrieval.md`. It uses
  the read-only retrieve route.
- Changing what `uncited` flags, `_units.UNCITED_PROSE`, or the
  exclusions in `_claims.py`.
- Changing provenance or support ids. Sources is untouched.
- Promoting `uncited` into a gate.

## Anti-goals

- Any citekey offered that is not in the ledger, or any generated,
  guessed or rewritten citekey (SOUL.md). Find a source shows only what
  `draft retrieve search` returned.
- A sentence shown as current after it changed.
- "No cards" shown for a genre where uncited prose is ordinary, as if
  the draft had been checked and found clean.
- The agent accepting on the author's behalf (`--accept` is row 83, tier
  4, human only).
- Evidence computed in the browser (house rule). The browser follows the
  spans the core sends; it never text-matches a sentence.
- A second acceptance record.

## Decisions made by the owner

1. **Both views**, hidden by default in Read view, like Sources.
2. **Find a source queries the sentence alone**, through the read-only
   `/api/draft/retrieve/search`; nothing is logged.
3. **The id is the agenda's.** `uncited_prose.finding_id` becomes
   `agenda._identity.item_id("uncited", "uncited-claim", section, None,
   sentence)`, with `section` from `agenda._identity.section_anchor`.
   Renaming a section heading gives its sentences new ids, so their
   acceptances lapse and they return, exactly as the agenda behaves today.
4. **Approach 1** (below): a separate card read beside the report.

## Approaches considered

1. **(Chosen) Card read beside the report.** `review uncited` gains only
   draft-derived fields; a new read, `review uncited-cards`, runs the aid
   live and joins acceptance, fingerprint and the genre note. Mirrors
   `review sources` beside `review provenance`.
2. **Everything in `review uncited`, including an accepted flag.** One
   command, but the filed report goes stale on every Accept, and an aid
   that reads only the draft starts reading agenda state.
3. **Browser joins report and acceptance record.** Breaks the
   core-computes rule.

## Design

### Core: the aid (`chitragupta/core/review/uncited_prose.py`)

- `finding_id` is replaced by the agenda's `item_id` (decision 3). The
  sections come from the draft text the same way the agenda gets them
  (`dossier._sections`), so the two cannot disagree; a test asserts that
  every finding's id equals its agenda item's id on the sample project's
  drafts.
- Each `UncitedFinding` gains `section: str | None` and
  `span: ClaimSpan | None`.
- The agenda's `uncited_id` detail stays (schema-stable) and now equals
  the item id. *(Claude's call.)*
- `assets/schemas/review/uncited.schema.json` gains the two fields.
- Filed reports written before this change carry old ids. Nothing
  persists uncited finding ids except those reports, and `accepted.json`
  already holds agenda ids, so no acceptance is lost; the next run
  rewrites the report. The sample project's four `*.uncited.{json,md}`
  are regenerated.

### Core: the span of an uncited sentence

`_claim_span.span_of` finds a sentence by its citekey; an uncited
sentence has none. A sibling, `sentence_span(lines, line, sentence)`,
finds the block holding `line` (`_blocks.spans`), locates `sentence` in
`_blocks.text_of(block)` and maps the offsets back with the existing
`_at`. Outside a plain paragraph, or if the sentence is not found, the
span is the whole block, as `span_of` does. LaTeX drafts go through the
same path.

*(Builder-check call.)* `Sentence.text` comes from processed lines
(`_claims._body` blanks inline code and replaces reference markers), so
an exact match in the raw paragraph will sometimes fail, and every
uncited sentence of that paragraph then shares the whole-block span. The
build measures the miss rate on the sample project and the main
project's drafts. Above 5 %, `_claims` carries each sentence's raw
offsets out instead; that changes where a sentence is, never what is
flagged, so the non-goal holds.

### Core: the card read (`chitragupta/core/review/uncited_cards.py`)

`review uncited-cards <draft> [--genre G]` (new policy row 125, tier 1,
read, like row 124). It runs the aid in-process on the saved draft (88-121 ms) and
returns:

- envelope fields; `genre`, `genre_source`, `standing`;
- `fingerprint` of the text the spans were read from (as `review
  sources`);
- `report`: `missing` / `current` / `stale`, the filed `uncited.json`
  against the draft's mtime. Accept needs a current filed report (below);
- `cards`: one per finding, in the aid's order: `id`, `line`, `section`,
  `sentence`, `span`, `block_cites`, `state` (`bare`, `in-block`,
  `accepted`), and `search`, the exact `draft retrieve search` command
  line for the CLI to print;
- `refile_running: bool`, false from the CLI (as `recheck_running`).

With `standing: ordinary` there are no cards, and the payload carries the
reason the panel shows: "Uncited prose is ordinary in a <genre>: no
cards." `genre_source` says where the genre came from.

### Accept and Unaccept

- *(Builder-check call)* Genre: when the filed report's `genre_source`
  says the genre came from `--genre`, the card read and the automatic
  re-file both reuse that genre, so a save never silently drops an
  author's override. Otherwise the genre resolves as today.
- Accept calls the existing agenda accept route with the card's id; Undo
  and Unaccept call the unaccept route (row 123). No new write.
- `agenda --accept` resolves ids against items built from the **filed**
  `uncited.json`. So after each save the webapp re-files `uncited.json`
  (row 74, `review uncited --write`, keeping the formats already filed)
  on the background lane, then reloads the cards. Opening a draft whose
  report is missing or older than the draft does the same. Accept is
  disabled, with "re-checking…", while `report` is not `current`.
- What the author is told is #1486's wording: the draft is not changed;
  the card and the agenda stop flagging the sentence until it or its
  section heading changes.

### Freshness

The card read runs the aid live on the saved text, so cards are current
the moment a save lands. *(Builder-check call)* Only a sentence edited
and **not yet saved** is drawn dashed: "edited, re-checks after save";
its Accept and Find a source are disabled; Edit here still works. After
a save, only Accept waits ("re-checking…") until the background re-file
has made the filed report current. The browser follows edits by mapping the core's spans
through the editor's changes, never by matching text.

### Find a source

- Opens in the row's detail. Calls `/api/draft/retrieve/search` with the
  sentence as `query` (default `k`, passage unit) and lists each result:
  title, citekey, page, the passage snippet.
- Each result offers **Copy citation**, which copies the key in the
  draft's syntax (`[@key]` for Markdown, `\citep{key}` for LaTeX) to the
  clipboard. Nothing is written to the draft. *(Claude's call: a copy
  button is not an insertion, and every key it copies came from the
  ledger.)*
- *(Builder-check call)* No "See passage": `SearchHit`
  (`core/draft/retrieve_hits.py`) carries no passage digest and
  `SourceOverlay.vue` takes only a Source card. Adding either would
  change the search JSON every drafting skill reads. Left for a later
  issue.
- Empty results say "No passage in the corpus matched this sentence."
- CLI parity: `--line` prints the `draft retrieve search` command for
  each row.

### CLI

- `review uncited-cards <draft>`: every card, as the webapp gets them,
  text or `--json`.
- `review uncited <draft> --line N`: the aid's normal report, then the
  cards for the block holding line N (id, state, section, sentence, the
  search command, and the accept command), as `review provenance --line
  N` does. Row 73/74 unchanged; `rows.py`'s flag list for `review
  uncited` gains `line`.

### Webapp

- `frontend/src/cards/uncitedType.ts` plus `frontend/src/cards/uncited/`
  (summary, quick, detail, header, context), registered beside Sources
  and Style; `views: ["edit", "read"]`; `multi: true` so Bare and In a
  citing block can both be on.
- `worst`, on the shared scale: bare 2.4, in-block 1.6, accepted 0
  (Sources: no support 2.8, weak 2.5). *(Claude's call.)*
- Quick action on a collapsed row: Find a source. Detail: the sentence,
  its section, Find a source, Accept, Edit here; under Accepted,
  Unaccept.
- Edit here in Read view switches to Edit view first, then selects the
  span.
- Header: "Uncited report: <age> · re-checking…" while a re-file runs;
  the ordinary-genre note when it applies.
- New UI stays in the lazily loaded workspace chunk (the initial bundle
  is near its 150,000 B cap).

### Docs

`docs/REVIEW.md` (uncited ids now equal agenda ids; the cards),
`docs/AGENDA.md` (one id), `docs/CLI.md` (`uncited-cards`, `--line`),
`docs/FEATURES.md`, the webapp help bundle (near its cap; trim to fit),
`docs/web/DRAFT-ITERATION.md`.

## Wireframes

Branch `issue-assets/webapp-layout`,
`wireframes/proposals/uncited-cards/final/01-08`, source
`wireframes/src/uncited-cards/final.py`. The search results drawn in 02
are illustrative text from the sample papers, not a recorded run.

## Parallel work: #1506 (Coverage cards)

#1506 adds a fourth card type at the same time. Expected overlaps, all
textual, settled by whichever PR merges second:

- `core/policy/rows.py`: both want row 125. The second takes the next
  free number.
- `pyproject.toml`: both bump MINOR. The second rebases to the next one.
- The card-type registration list in the webapp, and the `worst` scale
  (coverage rows are not defects; keep them below in-block 1.6).
- Docs both touch: `REVIEW.md`, `CLI.md`, `FEATURES.md`,
  `web/DRAFT-ITERATION.md`, `FEATURE-ROADMAP.md`, and the webapp help
  bundle and workspace chunk, which are both near their size caps: the
  second PR may have to trim.
- If #1506 extends `CardType` (`frontend/src/cards/types.ts`) or the
  panel layout for heading anchors, this PR adapts to it; this PR does
  not change either.
- If #1506 chooses `agenda`'s acceptance record, it adds to
  `_accept.ACCEPTABLE`; this PR does not touch that list.

## Shipping

One branch and one PR (`1505-uncited-cards`), one MINOR bump (9.24.0),
merged on green CI. A release only on the owner's say-so.

## Left to the builder

- How the background re-file is exposed to the panel (Sources'
  `recheck_running` pattern is the model).
- Read view anchoring for `.tex` drafts: as #1486, by the rendered
  block; if none, the panel says "Uncited: Edit view only for this
  draft".
- Test structure, house rules (no comments in tests); fixtures use only
  the sample project's real citekeys.
