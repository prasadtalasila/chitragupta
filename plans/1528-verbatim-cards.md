# #1528 Verbatim cards Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Show each copied or restated passage beside it with the source's
wording, in the webapp's Edit and Read views and the CLI, with Quote it, See
source, Accept and Rephrase, in a card panel that can be resized.

**Architecture:** Two scan faults are fixed first. A new read, `review
verbatim-cards`, runs the two lexical tiers live, joins the filed embedding
findings, and adds spans, word marks, passages and acceptance. Accept reuses
`review agenda --accept`, re-filing the report's lexical half only when the
filed report lacks the card's ids. The frontend adds a fifth `CardType` and
makes the shared panel resizable.

**Tech Stack:** Python 3.12+ (core, CLI, FastAPI routes), Vue 3 + Pinia +
CodeMirror + reka-ui + vitest, JSON Schema to generated TS types.

**Spec:** `plans/1528-verbatim-cards-design.md` (read it first). Wireframes:
branch `issue-assets/webapp-layout`, `wireframes/proposals/verbatim-cards/`.
The pattern to follow throughout is #1505's commit, `fed22808b`: the same
files, registries and censuses change here.

## Global Constraints

- Branch `1528-verbatim-cards`, one PR, closes #1528, MINOR **9.31.0**. Merges
  after #1533 (9.29.0) and #1540 (9.30.0). No release without the owner's word.
- 100 % line and branch coverage, Python and frontend.
- At most 25 statements per function and 250 code lines per module.
- No docstrings or full-line comments in tests; in code, only binding
  constraints.
- Fixtures, docs and examples use only citekeys from
  `docs/examples/sample-project`'s bib. Never generate, guess or rewrite one.
- The core computes every span, mark, edit and state; the browser never matches
  text to find a passage.
- No new gate. `--accept` stays row 83, tier 4, human only.
- New policy row: `Row(<next free number>, "review verbatim-cards", 1, **_RD)`;
  134 on today's `main`, renumbered if #1540 takes it.
- New UI loads in the draft workspace's lazy chunk; `npm run size` passes
  (initial JS budget 150,000 bytes).
- "Webapp", never "workbench", in all wording. No AI co-author trailers.
- Copy `config.toml.example` to `config.toml` in the worktree before pytest.

## Review Focus

1. **A scan report filed by an older version** has no `aligned_citekeys`, and
   may lack `names` or `source_text`. Expected: cards still build, using the
   fallbacks. Task 3.
2. **The same copied words twice in one section** share one finding id and one
   agenda id. Expected: two cards, keyed `id:line`; accepting one accepts both.
   Task 3.
3. **An emoji or other wide character before the passage.** Columns are code
   points, the editor's are UTF-16. Expected: Quote it wraps exactly the
   passage. Task 7.
4. **Typing inside the passage, then clicking Quote it.** Expected: the button
   is disabled; a stale click changes nothing. Task 7.
5. **A project with no synced corpus.** Expected: the read answers with no
   cards and says why, never a 500. Task 3.

## File map

| File | Holds |
| --- | --- |
| `core/review/verbatim_check/_masking.py` | the LaTeX fixes |
| `core/review/verbatim_check/_lexical.py` (new) | tiers 1 and 2 together, and the re-file's merge with filed embedding findings |
| `core/review/_verbatim_run.py` (new) | the last full run's duration and time |
| `core/review/passage_diff.py` | `marked`, which `annotate` renders |
| `core/review/_verbatim_cards.py` (new) | grouping, joining, card building |
| `core/review/_verbatim_quote.py` (new) | Quote it's edit |
| `core/review/verbatim_cards.py` (new) | payload and builder |
| `cli/review/verbatim_cards.py` (new) | the verb, and `scan --line`'s text |
| `frontend/src/cards/verbatim/`, `verbatimType.ts` (new) | the card type |
| `frontend/src/cards/width.ts` (new) | the panel's width |

Paths without a prefix are under `chitragupta/`.

---

### Task 1: The scan reads LaTeX quotations, and shows source text once

**Files:**

- Modify: `core/review/verbatim_check/_masking.py`,
  `core/review/overlap_segments.py`, `core/review/overlap_embed.py`
- Test: `tests/core/review/test_verbatim_check.py`,
  `test_overlap_segments.py`, `test_overlap_embed.py`

**Interfaces:**

- Produces: `_quote_char_spans(text: str, *, latex: bool = False)`,
  `_mask_for_scan(text: str, *, latex: bool = False)`;
  `SourceSentence(text: str, page: int, sentence: int = 0, first_word: int = 0)`,
  `sentence` numbering the sentences of one source;
  `overlap_segments.joined(span: Sequence[SourceSentence]) -> str`.

- [ ] **Step 1: Write the failing tests**

```python
TWO = "He says ``the digital twin'' \\citep{a} and that ``it must stay'' \\citep{b}."

def test_two_latex_quotations_leave_every_word_and_citation(self):
    words, cited = _tokenize_draft(TWO, latex=True)
    assert [w.text for w in words] == (
        "he says the digital twin and that it must stay".split())
    assert [w.text for w in words if w.quoted] == "the digital twin it must stay".split()
    assert cited == [{"a", "b"}]

def test_a_latex_quotation_never_crosses_a_blank_line(self):
    words, _ = _tokenize_draft("``open one\n\ntwo'' three", latex=True)
    assert not any(w.quoted for w in words)

def test_latex_quotes_are_not_read_in_markdown(self):
    assert _quote_char_spans("``one two''") == []

def test_overlapping_windows_join_without_repeating(self):
    words = " ".join(f"w{i}" for i in range(WINDOW_WORDS * 2))
    windows = source_sentences(con_with_passage(words + "."), KEY)
    assert len(windows) > 1
    assert joined(windows) == words + "."

def test_two_equal_sentences_are_both_kept(self):
    assert joined([SourceSentence("Yes.", 1, 0, 0), SourceSentence("Yes.", 1, 1, 0)]) == "Yes. Yes."
```

  `a` and `b` in `TWO` become two sample-project citekeys; `con_with_passage`
  is whatever `TestSourceSentences` already uses to store one passage. Also
  assert that an
  existing embedding fixture's finding `id` is unchanged by the join.

- [ ] **Step 2: Run** `pytest tests/core/review/test_verbatim_check.py
      tests/core/review/test_overlap_segments.py -q`. Expected: the new tests
      fail.
- [ ] **Step 3: Implement.** `_tokenize_draft` passes its `latex` to both
      functions; `_mask_for_scan` passes it to `citation_gate._blank_code`. The
      LaTeX quote pattern opens with two backticks, closes with two apostrophes,
      and refuses a blank line, as `quote_spans._BODY` does. `joined` appends,
      for a window of the same `sentence`, only the words past the last one
      taken. `_align_section` uses it for `source_text`.
- [ ] **Step 4: Run** `pytest tests/core/review -q`. Expected: PASS.
- [ ] **Step 5: Commit** `Read LaTeX quotations in the verbatim scan, and stop
      repeating source text (#1528)`.

### Task 2: Re-file the lexical half, and time a full run

**Files:**

- Create: `core/review/verbatim_check/_lexical.py`, `core/review/_verbatim_run.py`
- Modify: `core/review/verbatim_check/_scan.py`, `_scan_cmd.py`, `_embed.py`,
  `cli/review/verbatim.py`; regenerate `assets/schemas/review/verbatim/*`
- Test: `tests/core/review/test_verbatim_lexical.py` (new),
  `tests/cli/review/test_verbatim.py`

**Interfaces:**

- Produces:
  - `_lexical.Scanned`, a dataclass: `findings: list[dict]`, `suppressed: int`,
    `words`, `word_strs`, `paragraph_citekeys`, `newlines`, `text`, `allowlist`;
  - `_lexical.scan(draft: Path, min_run: int | None, gap: int,
    text: str | None = None) -> Scanned`,
    the exact and skip-gram half `scan_findings` now calls;
  - `_lexical.kept_embedding(filed: list[dict], scanned: Scanned)
    -> tuple[list[dict], int]`:
    the filed embedding findings still in the draft, relocated, and how many
    were dropped;
  - every finding gains `aligned_citekeys: list[str]`, sorted, last in
    `_PAYLOAD_FIELDS`; on lexical findings, the papers matching at its position;
  - `build_verbatim_scan(..., lexical: bool = False)`;
  - `_verbatim_run.record(draft: Path, seconds: float)` and
    `last(draft: Path) -> tuple[str | None, float | None]` (ISO time, seconds),
    in `<stem>.verbatim.run.json`.

- [ ] **Step 1: Write the failing tests**
  - `test_kept_finding_moves_with_its_words`: insert a line above the passage;
    the kept finding has the same `id`, `line` one higher, and
    `text[char_start:char_end] == draft_text`.
  - `test_repeated_words_take_the_nearest_occurrence`: with the words twice in
    the draft, the one nearest the filed `char_start` is chosen.
  - `test_changed_words_are_dropped_and_counted`: returns `([], 1)`.
  - `test_a_finding_a_lexical_run_now_overlaps_is_dropped`, same citekey only;
    not counted as changed.
  - `test_adding_the_citation_makes_a_kept_finding_cited`: the filed finding has
    `aligned_citekeys == ["sample_dt_overview_2024", "sample_dt_sync_2023"]` and
    `cites_source` false; adding either key to the paragraph gives true.
  - `test_an_older_finding_keeps_its_filed_citation`: no `aligned_citekeys`,
    filed true gives true; filed false gives true only when the paragraph cites
    its own `citekey`.
  - `test_quoting_a_kept_finding_marks_it_quoted`.
  - `test_lexical_refile_says_the_restatements_are_older`: `tiers_not_run ==
    [{"tier": "embedding", "reason": <text>, "partial": True}]`, the reason
    containing "from an earlier run"; with no filed report, `partial` is False
    and the reason contains "did not run".
  - `test_lexical_refile_keeps_the_filed_reasons`: an earlier `tiers_not_run`
    entry is still listed, and re-filing twice adds the new entry once.
  - `test_lexical_uses_the_filed_floor_and_no_limit`: a report filed with
    `min_run` 10, `gap` 0, `limit` 1 is re-filed with 10, 0 and `None`.
  - `test_lexical_never_loads_the_embedder`: patch `_embed_tier_findings` to
    raise; the call succeeds.
  - `test_lexical_without_write_is_refused`: exit 2, "--lexical needs --write".
  - `test_a_full_written_scan_records_its_time_and_a_lexical_one_does_not`.
- [ ] **Step 2: Run** the two files. Expected: FAIL.
- [ ] **Step 3: Implement.** Move the lexical half of `scan_findings` into
      `_lexical.scan`; its result must be unchanged (the existing scan tests are
      the check). `--lexical` keeps the formats already filed
      (`review.filed_formats`). Time a run with `time.monotonic`, as
      `claim_support.py:218` does, only when `write` is set and tier 3 ran.
- [ ] **Step 4: Run** `python -m scripts.gen_schemas`, then `pytest
      tests/core/review tests/cli/review tests/test_schemas_current.py
      tests/test_code_standards_scan.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** `Re-file a scan's lexical half without running the
      embedding tier (#1528)`.

### Task 3: The card read

**Files:**

- Modify: `core/review/passage_diff.py`, `core/review/_claim_span.py`,
  `core/review/_sources_cards.py` (rename `_Papers` to `Papers`, shared)
- Create: `core/review/_verbatim_cards.py`, `_verbatim_quote.py`,
  `verbatim_cards.py`
- Test: `tests/core/review/test_passage_diff.py`,
  `test_verbatim_cards.py` (new), `test_verbatim_quote.py` (new)

**Interfaces:**

- Consumes: Task 2's `_lexical.scan`, `kept_embedding`, `_verbatim_run.last`.
- Produces:

```python
class Marked(TypedDict):
    text: str
    mark: Literal["none", "changed", "dropped"]

def marked(draft_text: str, source_text: str) -> tuple[list[Marked], list[Marked]]  # passage_diff
def span_at(text: str, start: int, end: int) -> ClaimSpan                           # _claim_span

class QuoteEdit(TypedDict):
    match: str
    text: str

def quote_edit(finding: dict, scanned: Scanned, *, latex: bool) -> QuoteEdit | None  # _verbatim_quote

class AlsoIn(TypedDict):
    citekey: str
    page: int
    end_page: int

class VerbatimCard(TypedDict):
    id: str; line: int; span: ClaimSpan
    kind: Literal["copied", "near copy", "restated"]
    state: Literal["open", "cited", "accepted"]
    cites_source: bool; quoted: bool
    citekey: str; page: int; end_page: int; score: float | None
    matched_words: int
    draft: list[Marked]; source: list[Marked] | None
    passage: SourcePassage | None
    also: list[AlsoIn]
    quote: QuoteEdit | None
    agenda_ids: list[str]; accepted_ids: list[str]
    # Whether the filed report lacks an id Accept needs.
    needs_refile: bool

class Restatements(TypedDict):
    run_at: str | None; seconds: float | None; changed: int
    not_run: list[TierNotRun]

class VerbatimCardsPayload(review.AidEnvelope, results.Noted):
    note: str | None; fingerprint: str; latex: bool
    restatements: Restatements; scan_running: bool; cards: list[VerbatimCard]

def build_verbatim_cards(draft: Path, *, envelope: Envelope) -> VerbatimCardsPayload
```

- [ ] **Step 1: Write the failing tests**
  - Diff: `test_marks_rejoin_to_the_text` (joined `text` equals each input), and
    the existing `annotate` tests unchanged.
  - Grouping: `test_contained_runs_make_one_card` (longest shown, the other in
    `also`, both ids in `agenda_ids`); `test_overlap_without_containment_is_two`;
    `test_among_equals_the_cited_paper_is_shown`, then citekey order;
    `test_two_pages_of_one_paper_are_one_card`.
  - State: `test_restated_and_cited_is_cited`; `test_copied_and_cited_is_open`;
    `test_quoted_and_cited_has_no_card`; `test_quoted_and_uncited_is_open`;
    `test_accepted_only_when_every_id_is_recorded`.
  - `test_agenda_ids_are_the_agendas`: file the scan for each sample-project
    draft and assert each card's ids are ids `verbatim_run_items` builds.
  - `test_the_same_words_twice_in_one_section_are_two_cards`: equal `id`,
    different `line`.
  - `test_an_older_report_still_makes_cards`: delete `aligned_citekeys`, `names`
    and `source_text` from the filed JSON; a restated card with no source text
    has `source is None`.
  - `test_an_unsynced_project_has_no_cards_and_says_why`: an empty ledger gives
    `cards == []` and a non-empty `restatements["not_run"]`.
  - `test_a_digest_has_a_note_and_no_cards`: `_units.resolve_standing` gives
    genre `digest`; the note is "A review digest is copied source text by
    design: no cards."
  - `test_the_read_writes_nothing` and `test_the_read_never_loads_the_embedder`.
  - `test_passage_holds_the_source_words`: its digest is that of the passage on
    the finding's pages sharing most words with the source; an unreadable paper
    gives None.
  - `test_needs_refile_until_the_filed_report_has_the_ids`.
  - Quote it: an exact, cited, unquoted run gives `{"match": m, "text":
    f'"{m}"'}`, and with `latex=True` two backticks, `m`, two apostrophes. It is
    None for: a near copy; `matched_words != span_words`; a paragraph citing only
    another paper; any quoted word; a passage crossing a blank line; one holding
    `[@`, `\cite`, a double quotation mark, or an odd number of `*`, `_` or a
    backtick, or unbalanced braces.
- [ ] **Step 2: Run** the three files. Expected: FAIL.
- [ ] **Step 3: Implement.** `annotate` renders `marked`. Agenda ids come from
      `item_id("verbatim", "verbatim-run", section_anchor(sections, line),
      citekey, fragment)`, the call `_items_findings.py:54` makes. `long`, `short`
      and `quoted` come from `_scan._bucket`; `quoted` ones are left out. The
      payload's `min_run` and `gap` come from the filed report, never `limit`.
- [ ] **Step 4: Run** `pytest tests/core/review
      tests/test_code_standards_scan.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** `Build a card for each copied or restated passage
      (#1528)`.

### Task 4: Accept a verbatim run, and the CLI

**Files:**

- Create: `cli/review/verbatim_cards.py`
- Modify: `core/review/agenda/_accept.py`, `core/review/agenda/__init__.py`
  (the "Disjoint today" comment), `cli/review/verbatim.py`,
  `cli/review/_registry.py`, `cli/command_help.py`, `core/policy/rows.py`,
  `core/policy/display.py`
- Test: `tests/core/review/test_review_agenda.py`,
  `tests/cli/review/test_verbatim_cards.py` (new), and the census tests #1505
  changed: `tests/cli/test_census.py`, `test_command_order.py`,
  `test_json_refusals.py`, `test_policy_leaves.py`,
  `tests/core/policy/test_rows.py`, `tests/test_packaging_command_table.py`

**Interfaces:**

- Consumes: `build_verbatim_cards`.
- Produces: `review verbatim-cards <draft> [--json]`;
  `review verbatim scan <draft> --line N`, whose payload gains `cards:
  NotRequired[list[VerbatimCard]]`, never filed.

- [ ] **Step 1: Write the failing tests**
  - `test_a_verbatim_run_can_be_accepted` for a long copy, a short copy and a
    restatement: off `items`, in `suppressed`, and a short copy no longer counts
    in `objective_class_count`.
  - `test_changed_words_bring_an_accepted_run_back`.
  - Replace `TestStaleAndAcceptedDoNotOverlap` with
    `test_a_stale_accepted_run_is_stale_not_suppressed`.
  - `test_line_prints_only_the_block_holding_it`, and an unflagged line prints
    "No verbatim finding on line N."
  - `test_each_card_prints_its_accept_command`: `review agenda <draft> --accept
    <id>`, one flag per id, preceded by the `--lexical` command when
    `needs_refile`.
  - `test_line_cards_are_not_filed`: with `--write --line N`, the filed JSON has
    no `cards`.
- [ ] **Step 2: Run** those files. Expected: FAIL.
- [ ] **Step 3: Implement.** Follow `cli/review/uncited_cards.py`.
- [ ] **Step 4: Run** `python -m scripts.gen_schemas`, then `pytest tests/cli
      tests/core tests/test_packaging_command_table.py -q`. Expected: PASS.
- [ ] **Step 5: Commit** `Accept a verbatim run, and print its card from the
      command line (#1528)`.

### Task 5: The webapp routes

**Files:**

- Modify: `webapp/_routes/review_reads.py`, `review_writes.py`,
  `read_views.py`, `write_views.py`; regenerate `assets/schemas/webapp/*`
- Test: `tests/webapp/test_webapp_verbatim_cards.py` (new),
  `test_core_calls_scan.py`, `test_tier2_routes.py`,
  `test_webapp_slow_routes.py`, `test_webapp_spare.py`,
  `tests/feature-parity/`

**Interfaces:**

- Produces: `GET /api/review/verbatim-cards?draft=`, on the background lane;
  `POST /api/review/verbatim/refile {draft}` (row 64, a `SpareRoute` calling
  `build_verbatim_scan(write=True, lexical=True)`); the existing
  `POST /api/review/verbatim/scan/write`, named `SCAN_WRITE`, is the full run.

- [ ] **Step 1: Write the failing tests**
  - `test_the_read_matches_the_cli` (parity case, digest draft included).
  - `test_scan_running_while_a_full_run_is_in_flight`, following
    `test_webapp_sources_running.py`.
  - `test_refile_keeps_formats_and_restatements`.
  - `test_accept_after_refile_records_every_id`: a copy absent from the filed
    report; refile, then accept through the existing confirm route; the next
    read says `accepted`.
  - `test_a_quick_read_does_not_wait_behind_the_cards`, following
    `test_webapp_slow_lane.py`.
- [ ] **Step 2: Run** the file. Expected: FAIL.
- [ ] **Step 3: Implement**, following `REFILE` and `_refiling`.
- [ ] **Step 4: Run** `pytest tests/webapp tests/feature-parity -q`. Expected:
      PASS.
- [ ] **Step 5: Commit** `Serve Verbatim cards and their re-file (#1528)`.

### Task 6: A resizable card panel

**Files:**

- Create: `frontend/src/cards/width.ts`
- Modify: `frontend/src/cards/CardPanel.vue`, `state.ts`
- Test: `frontend/tests/cards-width.test.ts` (new), `cards-panel.test.ts`,
  `cards-hide.test.ts`, `cards-pure.test.ts`

**Interfaces:**

- Produces: `CARDS_MIN = 320`, `TEXT_MIN = 320`,
  `fittedWidth(chosen: number, total: number): number`; `CardsState` gains
  `width: number`.

- [ ] **Step 1: Write the failing tests**

```ts
it.each([[320, 1440, 320], [600, 1440, 600], [900, 1000, 680], [100, 1440, 320], [600, 640, 320]])(
  "fits %i in %i as %i", (chosen, total, shown) => expect(fittedWidth(chosen, total)).toBe(shown));
```

Then, in the same files:

- A stored `width` that is missing, negative or not a number reads as 320.
- Dragging to 600 stores 600 for that view only.
- A window narrowed to 800 shows 480 and still stores 600; widened again it
  shows 600.
- Double-click on the handle returns to 320; arrow keys move it; its label is
  "Resize the cards panel".
- No handle when the cards are hidden, absent, or under 640 px.
- Under 640 px the list's box has the class `max-h-[50vh]`.
- Hiding and showing the cards, and crossing 640 px, never remounts the slot
  (the editor keeps its text and scroll).

- [ ] **Step 2: Run** `npx vitest run tests/cards-width.test.ts
      tests/cards-panel.test.ts`. Expected: FAIL.
- [ ] **Step 3: Implement** with `ResizablePanelGroup`, `ResizablePanel`
      (`size-unit="px"`) and `ResizableHandle`, as `ScreenLayout.vue` does. The
      slot must stay in one place in the template in every mode, or the editor
      is destroyed; if reka's group cannot allow that, keep the current flex row
      and give the handle its own pointer and key listeners.
- [ ] **Step 4: Run** `npx vitest run` and `npm run size`. Expected: PASS.
- [ ] **Step 5: Commit** `Let the cards panel be resized (#1528)`.

### Task 7: The Verbatim card type

**Files:**

- Create: `frontend/src/api/verbatim.ts`, `frontend/src/cards/verbatimType.ts`,
  `frontend/src/cards/verbatim/{context,shared,runs}.ts`,
  `Verbatim{Summary,Quick,Detail,Report,Messages}.vue`, `SeeVerbatim.vue`,
  `Marked.vue`
- Modify: `frontend/src/editor/tracked.ts`, `codemirror.ts`,
  `DraftEditor.vue`, `cards/ReadCards.vue`, `cards/sources/shared.ts` (`Spans`),
  `cards/readSpans.ts`, `styles/tokens.css`, `styles/base.css`
- Test: `frontend/tests/cards-verbatim.test.ts`, `cards-verbatim-runs.test.ts`,
  `cards-verbatim-read.test.ts`, `cards-verbatim-api.test.ts`,
  `editor-tracked.test.ts`; `frontend/e2e/verbatim.test.ts`

**Interfaces:**

- Consumes: Task 5's routes, generated types, `acceptSources` and
  `unacceptSources` from `@/api/sources`, `PaperOverlay`.
- Produces: `getVerbatimCards`, `refileVerbatim`, `runVerbatim(draft, formats)`;
  `useVerbatimType(source): CardType<VerbatimRow>`;
  `replaceClaim(owner: string, id: string, match: string, text: string): boolean`
  on the editor's tracked API.

- [ ] **Step 1: Write the failing tests**
  - Filters `Open` (default), `Cited`, `Done`, `additive`; badge wording
    `copied`, `near copy`, `restated`, `restated, cited`, `accepted`.
  - A copied card shows "Draft and source: the same 17 words" and one block; a
    restated card shows `Draft` and `Source` blocks, `changed` in `<strong>` and
    `dropped` in `<em>`, rendered as text (a `<b>` in the source stays literal).
  - The opened row names the full citekey, `p. 5` or `pp. 5-6`, whether the
    paragraph cites the paper, and "The same words are in ..." for `also`.
  - Buttons by card: Quote it only with `quote`; "Add the citation first" for a
    copied, uncited card; "Already in quotation marks" for a quoted one.
  - `replaceClaim` returns true and wraps exactly the passage when an emoji
    precedes it on the line; returns false and changes nothing when the span no
    longer reads as `match`. After it, the card is `edited` and nothing has been
    saved.
  - An edited card is dashed, says "edited, re-checks after save", and only
    Rephrase is enabled.
  - Read view has no Quote it; Rephrase hands over to Edit view.
  - Accept with `needs_refile` calls refile, reads the cards again, then accepts
    the ids now on that card; a card that has gone shows "The passage changed;
    nothing was accepted." Without `needs_refile` there is no refile.
  - Undo and Unaccept restore the card.
  - Run verbatim... opens a dialog quoting the last time, or "It can take
    several minutes." with none; it posts the formats already filed; a run
    started by an earlier page shows as running and is not sent again.
  - Status: "Verbatim 2 d" green; "Verbatim: 3 changed" amber when
    `restatements.changed` is 3; "Verbatim none" when tier 3 never ran.
  - `note` gives a dashed capsule and no cards, as Uncited.
  - Saving reads the cards again; an answer from before the save is dropped.
- [ ] **Step 2: Run** `npx vitest run tests/cards-verbatim*`. Expected: FAIL.
- [ ] **Step 3: Implement**, following `cards/uncited/` and
      `cards/sources/runs.ts`. Sort weights 2.6, 2.55, 2.3 and 0. Tokens
      `--verbatim` and `--verbatim-foreground` (hue 330, contrast 4.5:1 in both
      themes).
- [ ] **Step 4: Write the e2e test** on the sample copy: a copied passage shows
      its card, Quote it changes the buffer, the save removes the card; dragging
      the panel in Edit view keeps each card level with its line after rewrap
      (within 4 px, unless pushed down by the card above).
- [ ] **Step 5: Run** `npm test` (it generates the API types first), `npm run
      typecheck`, `npm run lint`, `npm run build`, `npm run size` and `npm run
      e2e -- e2e/verbatim.test.ts`. Expected: PASS, 100 % coverage.
- [ ] **Step 6: Commit** `Show Verbatim cards beside copied and restated
      passages (#1528)`.

### Task 8: Docs, sample project, version, PR

**Files:**

- Modify: `docs/PLAGIARISM.md`, `docs/CLI.md`, `docs/REVIEW.md`,
  `docs/AGENDA.md`, `docs/AUTHORSHIP.md` (this issue's row),
  `docs/web/REVIEW.md`, `docs/web/DRAFT-ITERATION.md`, `docs/FEATURES.md`,
  `docs/PACKAGING.md`,
  `.claude/skills/agenda-reviser/references/repair-verbatim-run.md` only if it
  says a run cannot be accepted, `pyproject.toml`, `uv.lock`
- Regenerate: the sample project's `*.verbatim.*` and dependent
  `*.agenda.json`; the web docs' card screenshots

- [ ] **Step 1:** Write the docs. `docs/PLAGIARISM.md` says how LaTeX quotations
      are read; `docs/CLI.md` says to copy a scan report before comparing against
      it, since `--lexical` and Run verbatim replace it.
- [ ] **Step 2:** Regenerate the sample project's reports from its own directory
      and read the diff: only `source_text`, `aligned_citekeys`, the version and
      any LaTeX finding may change.
- [ ] **Step 3:** Merge `origin/main`, take the next free policy row, set the
      version, run `python -m scripts.gen_schemas`.
- [ ] **Step 4: Run** `pytest`, `bash scripts/check_local.sh` and the
      OpenCodeReview step of `DEVELOPER-AGENTS.md`. Expected: all pass.
- [ ] **Step 5:** Open the PR ("closes #1528"), naming the LaTeX scan change and
      the narrower Quote it. Merge with `scripts/merge_pr.py` once CI is green
      and #1533 and #1540 are in. Ask the owner before tagging.
