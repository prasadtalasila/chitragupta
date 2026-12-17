# #1505 Uncited cards Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Mark each sentence `review uncited` flags beside it in the webapp's
Edit and Read views, with Find a source, Accept/Unaccept and Edit here, and give
the CLI the same rows.

**Architecture:** The aid (`uncited_prose.py`) gains draft-derived fields only:
the agenda's own id, the section, a span. A new read, `review uncited-cards`,
runs the aid live on the saved draft and joins acceptance, fingerprint and the
genre note, mirroring `review sources`. The webapp re-files `uncited.json` on a
background lane after each save so `agenda --accept` resolves the card's id; the
frontend adds a third `CardType` to the shared panel.

**Tech Stack:** Python 3.12+ (core, CLI, FastAPI webapp routes), Vue 3 + Pinia +
vitest (frontend), JSON Schema → generated TS types (`scripts/gen_schemas.py`,
`frontend/scripts/gen-api.mjs`).

**Spec:** `plans/1505-uncited-cards-design.md` (read it first; it builds on
`plans/1486-provenance-beside-sentence-design.md`). Wireframes: branch
`issue-assets/webapp-layout`, `wireframes/proposals/uncited-cards/final/01-08`.

## Global Constraints

- One branch `1505-uncited-cards`, one PR, one MINOR bump: `9.23.0` → `9.24.0`,
  closes #1505. No release.
- 100 % line and branch coverage, Python and frontend.
- At most 25 statements per function, 250 code lines per module
  (`tests/test_code_standards_scan.py`).
- No comments in tests; comments and docstrings in code only for critical
  constraints.
- No citekey that is not in `docs/examples/sample-project`'s bib in any fixture,
  doc or example. Never generate, guess or rewrite one.
- No new gate; `uncited` stays a review aid. No browser computation of evidence:
  the browser follows core spans, never text-matches.
- New policy row **125**: `Row(125, "review uncited-cards", 1, **_RD)`. If #1506
  merged first and took 125, use the next free number.
- `review agenda --accept` (row 83) and `--unaccept` (row 123) are reused
  unchanged; `_accept.ACCEPTABLE` is not touched.
- New UI stays in the lazily loaded workspace chunk; `npm run size` must pass;
  the help bundle must stay under its cap.
- Commits and the PR carry no AI co-author trailer. PR-body bullets start with a
  letters-only verb.
- In a `.claude/worktrees` checkout copy `config.toml.example` to `config.toml`
  before running pytest.

## Review Focus

1. **Two identical uncited sentences in one section** share one id (the agenda's
   hash collides the same way). Expected: both cards show; accepting one accepts
   both; rows stay distinct in the panel (keyed `id:line`, as Sources). Test in
   Task 2.
2. **A sentence before the first heading** has `section: null`; its id is still
   the agenda's. Test in Task 1.
3. **A LaTeX draft** (`trust-chapter.tex`): spans resolve and Copy citation
   copies `\citep{key}`. Tests in Tasks 1 and 4.
4. **Accept clicked while the filed report is stale or missing** must never
   surface `NotAcceptable` raw: Accept is disabled with "re-checking…" until
   `report == "current"`. Test in Task 4.
5. **An author's `--genre` override** survives a save: the re-file reuses it.
   Test in Task 2 (core) and Task 3 (route).

---

### Task 1: The aid's id, section and span

**Files:**

- Modify: `chitragupta/core/review/uncited_prose.py`
- Modify: `chitragupta/core/review/_claim_span.py` (add `sentence_span`)
- Modify: `chitragupta/core/review/agenda/_items_findings.py:217-237` (only if
  `uncited_id` needs no change, leave it; it now equals the item id)
- Regenerate: `assets/schemas/review/uncited.schema.json` (`python -m
  scripts.gen_schemas`); the sample project's reports by hand (its
  `regenerate.sh` does not touch review reports): `python -m chitragupta.review
  uncited <draft> --write --formats md` for each of the four drafts under
  `docs/examples/sample-project/content/drafts/dt-overview/`, then re-file
  `survey.agenda.json` and `trust-chapter.agenda.json` (they hold the old
  `uncited_id`) with `review agenda <draft> --formats md` (the agenda always
  files; it has no `--write`). Use `--formats md` for the uncited reports too.
  Run from `docs/examples/sample-project` so its `config.toml` applies.
- Modify: the module docstrings of `uncited_prose.py` and `_blocks.py:10-11`,
  which say the aid reads no corpus: it now imports `dossier` for sections (no
  import cycle; checked).
- Test: `tests/core/review/test_review_uncited.py`,
  `tests/core/review/test_claim_span.py` (or the existing span test module)

**Interfaces:**

- Produces: `uncited_prose.finding_id(section: str | None, sentence: str) ->
  str` returning `agenda._identity.item_id("uncited", "uncited-claim", section,
  None, sentence)`; `UncitedFinding` gains `section: str | None`, `span:
  ClaimSpan | None`; `_claim_span.sentence_span(lines: list[str], line: int,
  sentence: str) -> ClaimSpan`.

- [ ] **Step 1: Write failing tests**
  - `test_finding_ids_equal_agenda_item_ids`: for each sample-project draft
    (`survey.md`, `staleness-chapter.md`, `trust-chapter.tex`, read with
    `--genre survey` where ordinary), every finding's `id` equals the
    `uncited-claim` item id the agenda builds for it (build items via
    `agenda._items_findings.uncited_claim_items` over the payload and
    `dossier.sections(text)`).
  - `test_sentence_before_first_heading_has_no_section`: a draft whose first
    paragraph precedes any heading gives `section is None` and `id ==
    item_id("uncited","uncited-claim",None,None,sentence)`.
  - `test_section_rename_changes_id`: same sentence, renamed heading → different
    id.
  - `test_sentence_span_exact_in_plain_paragraph`: survey.md line 22's "A twin
    is only as trustworthy as its last synchronisation." → `from_line=22,
    from_col=0, to_line=22, to_col=58`.
  - `test_sentence_span_multi_line`: survey.md lines 16-18 sentence →
    `from_line=16, to_line=18`, `to_col` at the closing period.
  - `test_sentence_span_falls_back_to_block`: a sentence containing inline code
    (masked by `_claims`) → whole-block span.
  - `test_sentence_span_duplicate_in_paragraph`: the same sentence twice in one
    paragraph → each finding's span starts on its own `line` (pick the
    occurrence whose start maps to `line`).
  - `test_sentence_span_latex`: one finding of `trust-chapter.tex` gets a
    non-null span within its block.
- [ ] **Step 2: Run** `pytest tests/core/review/test_review_uncited.py -q` → the
      new tests FAIL.
- [ ] **Step 3: Implement.** `sentence_span` finds the block holding `line` with
      `_blocks.spans`; if `_blocks._is_plain_paragraph`, finds each occurrence
      of `sentence` in `_blocks.text_of(block)`, keeps the first whose start
      maps (via `_at`) to `line`, and maps start/end with `_at`; otherwise, or
      when not found, returns the whole block as `span_of` does. `findings()`
      computes `sections = dossier.sections(text)` once and
      `section_anchor(sections, s.line)` per sentence. Sort order unchanged.
- [ ] **Step 4: Measure** the exact-match miss rate: a throwaway script over the
      sample project and, if present, `/workspace/content/drafts/**` (read-only)
      counting findings whose span is the whole block of a multi-sentence
      paragraph. Record the number in the PR body. If above 5 %, stop and report
      to the controller (the design's fallback is a larger change to `_claims`).
- [ ] **Step 5: Regenerate** schemas and the sample project's uncited reports;
      run `pytest tests/core/review tests/test_schemas_current.py -q` → PASS.
- [ ] **Step 6: Commit** `Name each uncited finding by its agenda id, and give
      it a section and a span (#1505)`.

### Task 2: The card read, `review uncited-cards`, and `review uncited --line`

**Files:**

- Create: `chitragupta/core/review/_uncited_cards.py` (leaf: card building,
  imported by both `uncited_prose.build_uncited(line=…)` and `uncited_cards.py`,
  so there is no import cycle, as `_sources_cards.py` is for provenance)
- Create: `chitragupta/core/review/uncited_cards.py` (the command)
- Create: `chitragupta/cli/review/uncited_cards.py`
- Modify: `chitragupta/cli/review/__init__.py` (register the leaf),
  `chitragupta/cli/review/uncited.py` (`--line`),
  `chitragupta/core/review/uncited_prose.py` (`line` param on `build_uncited`)
- Modify: `chitragupta/core/policy/rows.py` (row 125; flag list `"review
  uncited": "genre line formats"`, `"review uncited-cards": "genre"`)
- Regenerate: `assets/schemas/review/uncited-cards.{schema,params}.json`,
  `uncited.params.json`
- Test: `tests/core/review/test_uncited_cards.py`,
  `tests/cli/review/test_uncited_cards.py`, `tests/cli/review/test_uncited.py`,
  the policy-row tests

**Interfaces:**

- Consumes: Task 1's `UncitedFinding` (`id`, `line`, `section`, `sentence`,
  `span`, `block_cites`).
- Produces:
  - `UncitedCardState = Literal["bare", "in-block", "accepted"]`
  - `class UncitedCard(TypedDict)` (in `_uncited_cards.py`): `id, line, section,
    sentence, span, block_cites, state, search: str | None, accept: str`.
    `search` is `None` when the sentence is longer than
    `_uncited_cards.MAX_QUERY = 512` (a core constant; a webapp test pins it
    equal to `chitragupta/webapp/corpus.py:21`'s `MAX_TEXT`, since core may not
    import webapp); the card then says the sentence is too long to search.
  - `_uncited_cards.cards(draft: Path, text: str, findings:
    list[UncitedFinding]) -> list[UncitedCard]`
  - `class UncitedCardsPayload(review.AidEnvelope, results.Noted)`: `genre,
    genre_source, standing, note: str | None, report:
    Literal["missing","current","stale"], fingerprint: str, latex: bool, cards:
    list[UncitedCard], refile_running: bool`
  - `build_uncited_cards(draft: Path, *, genre: str | None = None, envelope:
    Envelope) -> UncitedCardsPayload` decorated with
    `@results.command(Invocation("review uncited-cards", Positional("draft",
    kind="path"), Option("genre", "--genre")))`
  - `uncited_cards.filed_genre(draft: Path) -> str | None`: the filed report's
    `genre` when its `genre_source` names the flag, else `None`.
  - `build_uncited(..., line: int | None = None)`: with `line`, payload gains
    `cards`: the cards of the block holding `line` (never filed), as
    `citation_provenance._line_cards`.

- [ ] **Step 1: Write failing tests**
  - `test_cards_follow_aid_order_and_state`: survey.md → 8 cards, first is line
    16 with `state == "bare"`, the rest `in-block`; `fingerprint` equals `review
    sources`'s for the same file.
  - `test_accepted_state_from_record`: write `accepted.json` with the line-16
    card's id → that card's `state == "accepted"`.
  - `test_duplicate_sentence_same_section_both_cards` (Review Focus 1): two
    equal uncited sentences in one section → two cards, same `id`, different
    `line`; accepting the id marks both accepted.
  - `test_report_states`: no filed `uncited.json` → `"missing"`; filed after the
    draft's mtime → `"current"`; draft touched later → `"stale"`.
  - `test_ordinary_genre_note`: `staleness-tutorial.md` → `cards == []`,
    `standing == "ordinary"`, `note == "Uncited prose is ordinary in a tutorial:
    no cards."`.
  - `test_filed_genre_override_reused` (Review Focus 5): file `review uncited
    --genre survey --write` on the tutorial → `build_uncited_cards(tutorial)`
    without `genre` reads it strictly (cards present, `genre_source` names the
    flag).
  - `test_search_and_accept_commands`: card `search ==
    shlex.join(["python","-m","chitragupta.draft","retrieve","search",sentence,"--unit","passage"])`;
    a 513-character sentence gives `search is None`; `accept ==
    _accept.accept_command(draft, [id])`.
  - `test_latex_flag`: `trust-chapter.tex` → `latex is True`.
  - CLI: `review uncited-cards <survey> --json` parses and matches the core
    payload; text output lists `line 16 [bare] § 1. Introduction`; `review
    uncited <survey> --line 17` prints the line-16 card with its search and
    accept commands and files nothing.
  - Policy: row 125 resolves for `review uncited-cards`, tier 1, read; `--line`
    is a known flag of `review uncited`.
- [ ] **Step 2: Run** the new tests → FAIL.
- [ ] **Step 3: Implement** `uncited_cards.py` (≤250 lines): read the draft's
      bytes once (as `sources.py:95-96`) and build the report, spans and
      fingerprint from that one text, so they cannot disagree; run the aid on it
      with `genre or filed_genre(draft)`, take `findings`, settle state from
      `_accept.accepted_ids(_accept.load(draft))`, `fingerprint([draft], {draft:
      data})` as `sources.py`, `report` state as `sources._provenance_state` but
      for `"uncited"`. CLI renderer mirrors `cli/review/sources.py`. `--line`:
      `show_then_file` renders text from the payload it shows first
      (`core/review/__init__.py:227-240`, `cli/review/_emit.py:71-80`), so build
      the cards first, `review.show` the payload **with** `cards`, then
      `file_report` the payload **without** `cards` when `write`. Rendering via
      a shared `_uncited_render.card_lines(card)`. Add a CLI test that `review
      uncited <survey> --line 17 --write` prints the card and the filed JSON has
      no `cards` key.
- [ ] **Step 4: Regenerate** schemas; run `pytest tests/core/review
      tests/cli/review tests/core/policy tests/test_schemas_current.py -q` →
      PASS.
- [ ] **Step 5: Commit** `Add review uncited-cards and review uncited --line
      (#1505)`.

### Task 3: Webapp routes

**Files:**

- Modify: `chitragupta/webapp/_routes/review_reads.py` (read route),
  `chitragupta/webapp/_routes/review_writes.py` (spare re-file route),
  `chitragupta/webapp/_routes/read_views.py` (CLI/webapp parity entry), any
  route/parity registry tests list
- Test: the existing webapp route test modules for `review sources` and
  `provenance/recheck` (add sibling tests)

**Interfaces:**

- Consumes: Task 2's `build_uncited_cards`, `filed_genre`.
- Produces: `GET /api/review/uncited-cards?draft=…[&genre=…]` →
  `UncitedCardsPayload` with `refile_running` from `in_flight(request, REFILE,
  draft)`; `REFILE = "/api/review/uncited/refile"`, a `SpareRoute(REFILE, 74,
  DraftBody, build_uncited, lambda b: {"draft": aid_draft(b), "write": True,
  "genre": filed_genre(...), "formats": review.filed_formats(draft,
  "uncited")})` (`filed_formats` never returns an empty list).

- [ ] **Step 1: Write failing tests**: the read route returns the core payload
      with `refile_running: false`; while a refile is in flight it reports
      `true`; a duplicate refile is dropped with the house 503; a refile and a
      Sources recheck of the same draft can run together on the spare lane; the
      refile keeps a filed `--genre` and the formats already filed; the parity
      census lists both routes.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement** following
      `RECHECK`/`/api/review/sources`. **Step 4: Run** `pytest tests/webapp -q`
      → PASS.
- [ ] **Step 5: Commit** `Serve the Uncited cards, and re-file the uncited
      report on the spare lane (#1505)`.

### Task 4: Span tracking for more than one card type

Today only Sources tracks spans, and three places assume it. This task makes
them type-neutral with no visible change, so Sources' existing tests guard it.

**Files:**

- Modify: `frontend/src/editor/tracked.ts:89-100` (`track` replaces the whole
  map), `frontend/src/editor/codemirror.ts:37`,
  `frontend/src/cards/ReadCards.vue:27-33,51`,
  `frontend/src/cards/sources/shared.ts:15,64`,
  `frontend/src/cards/sources/context.ts:55-63`,
  `frontend/src/editor/DraftEditor.vue:31,58,101-102` (the `claim` prop),
  `frontend/src/workspace/DraftDocument.vue:161,219-220,232` (carries the claim)
- Test: `frontend/tests/cards-sources*.test.ts` (unchanged, must pass), new
  `frontend/tests/tracked-owners.test.ts`

**Interfaces:**

- Produces: `track(owner: string, rows)` replaces only `owner`'s entries;
  tracked ids are namespaced `` `${owner}:${id}` `` internally, and
  `unsaved/saved/placeTracked/selectClaim` take `(owner, id)`. `CardType` gains
  `tracked?: boolean`; `DraftEditor.anchor` uses `placeTracked(type.name,
  row.id)` when `type.tracked`, else `place(row.id)`. A Read-view claim carries
  its type: `rephrase({ type, id })`, and Sources' watcher ignores claims whose
  `type` is not `"Sources"`.

- [ ] **Step 1: Write failing tests**: tracking rows for owner A then owner B
      keeps A's rows placed; a claim for type "Uncited" does not call Sources'
      `claimed`; a tracked non-Sources type is anchored by `placeTracked`.
- [ ] **Step 2: Run** → FAIL. **Step 3: Implement.** **Step 4: Run** `npm run
      typecheck && npm test` → PASS, Sources' tests unchanged.
- [ ] **Step 5: Commit** `Track card spans per card type, so a second type can
      follow its sentences (#1505)`.

### Task 5: Frontend Uncited card type

**Files:**

- Modify: `frontend/src/api/corpus.ts:35` (`searchCorpus` gains an optional
  `unit`; the route's parameter is `q`, `chitragupta/webapp/corpus.py:68`)
- Create: `frontend/src/api/uncited.ts` (`getUncitedCards(draft)`,
  `refileUncited(draft)`), `frontend/src/cards/uncitedType.ts`,
  `frontend/src/cards/uncited/{context.ts,runs.ts,UncitedHeader.vue,UncitedSummary.vue,UncitedQuick.vue,UncitedDetail.vue,FindSource.vue}`
- Modify: `frontend/src/editor/DraftEditor.vue:60`,
  `frontend/src/cards/ReadCards.vue:47` (register the type third), any card-tone
  token
- Test: `frontend/tests/cards-uncited*.test.ts`,
  `frontend/tests/uncited-data.ts` (fixtures from the sample project's survey
  only)

**Interfaces:**

- Consumes: Task 4's `track(owner, rows)`, `tracked: true`, typed claims; Task
  3's routes; generated type `@/api/generated/review/uncited-cards`; the agenda
  accept/unaccept API Sources uses (`frontend/src/cards/sources/shared.ts`);
  `searchCorpus` (read-only `GET /api/draft/retrieve/search`,
  `chitragupta/webapp/corpus.py:67-90`).
- Produces: `useUncitedType(source): CardType<UncitedRow>` with `name:
  "Uncited"`, `views: ["edit","read"]`, `multi: true`, filters in order `bare`
  ("Bare", default), `in-block` ("In a citing block"), `accepted` ("Accepted");
  `worst`: bare 2.4, in-block 1.6, accepted 0; row id ``
  `${card.id}:${card.line}` ``.

- [ ] **Step 1: Write failing tests** (vitest, mirroring
      `cards-sources*.test.ts`):
  - type shape: name, views, filter keys/order, default Bare only, worst values.
  - edited unsaved sentence (span changed through the editor's mapping) →
    dashed, Find a source and Accept disabled, Edit here enabled.
  - after save: `refileUncited` sent once on the spare lane; while `report !==
    "current"` or `refile_running`, Accept disabled with "re-checking…" (Review
    Focus 4); a busy refusal is waited out, not shown.
  - Accept posts the card's id; toast "Accepted the uncited sentence at line N ·
    Undo"; Undo calls unaccept; the row moves to Accepted where Unaccept shows.
  - Find a source: `searchCorpus` with `q` = sentence and `unit: "passage"`; a
    card whose `search` is null shows "This sentence is too long to search" and
    no button; lists title, citekey, page, snippet; empty → "No passage in the
    corpus matched this sentence."; Copy citation writes `[@key]` (Markdown) or
    `\citep{key}` (`latex: true`, Review Focus 3) to the clipboard; nothing is
    sent to any write route.
  - Edit here: Edit view selects the span; Read view switches to Edit first, and
    Uncited's own claim watcher calls `claimed()` so the claim is cleared.
  - ordinary genre: chip "Uncited · none" and the payload's `note` in the
    header.
  - Read view: anchors by line like Sources; `.tex` with no anchor → "Uncited:
    Edit view only for this draft".
- [ ] **Step 2: Run** `cd frontend && npm test -- cards-uncited` → FAIL.
- [ ] **Step 3: Implement**, reusing Sources' runs store pattern
      (`frontend/src/cards/sources/runs.ts`) for the re-file. Keep everything in
      the workspace chunk.
- [ ] **Step 4: Run** `npm run typecheck && npm run lint && npm test && npm run
      build && npm run size` → all pass, coverage 100 %.
- [ ] **Step 5: Commit** `Show the Uncited cards beside each uncited sentence in
      Edit and Read view (#1505)`.

### Task 6: Docs, version, checks, PR

**Files:**

- Modify: `docs/REVIEW.md` (ids now equal agenda ids; the cards),
  `docs/AGENDA.md` (one id), `docs/CLI.md` (`uncited-cards`, `--line`),
  `docs/FEATURES.md`, `docs/web/DRAFT-ITERATION.md`, `docs/FEATURE-ROADMAP.md`
  (#1505 shipped), the webapp help bundle source, `CHANGELOG`/release-notes file
  if the repo keeps one, `pyproject.toml` + lockfile version `9.24.0`
- Test: the docs/help-bundle size and link tests

- [ ] **Step 1: Write** the docs; keep the help bundle under its cap (trim
      elsewhere if needed, say so in the PR).
- [ ] **Step 2: Bump** to `9.24.0` the way `scripts/check_version_bump.py`
      expects.
- [ ] **Step 3: Run** `bash scripts/check_local.sh` → all green (split
      full-suite runs if slow).
- [ ] **Step 4: Commit** `Document the Uncited cards, and bump to 9.24.0
      (#1505)`; push `1505-uncited-cards`; open the PR (template headings; body
      closes #1505, reports the Task 1 miss rate, names the #1506 overlaps from
      the design).

- The PR's #1506 overlap list names Task 4's `CardType.tracked` addition.
