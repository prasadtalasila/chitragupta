# Open a Paper From Its Citekey: Implementation Plan

Status: **built** in #1587 (9.43.0). On the way: a citekey at a place the core
does not count gets no card, where Task 4 let it borrow its line's.

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Hovering a citekey in a draft previews its evidence, and Shift+click
opens the paper at the passage matched to that sentence, in Read and Edit
view.

**Architecture:** `review sources` sends each citing sentence with its
citekeys and their places in the draft file. One lookup in the webapp turns a
place into a card. Each view only reports which place was pointed at; one
shared host decides what to show, and the existing overlay opens the paper.

**Tech Stack:** Python core, Vue 3, CodeMirror 6, markdown-it, reka-ui
popover, vitest, puppeteer.

**Spec:** [citekey-opens-paper-design.md](citekey-opens-paper-design.md), Part
2. PR 2 of 2; needs
[citekey-own-sentence-plan.md](citekey-own-sentence-plan.md) merged.

## Global Constraints

- MINOR bump. Merge when CI is green; tag and release only when the owner says
  so.
- Lines count from 1. Columns count from 0, in characters, not UTF-16 units.
- The webapp never guesses between two sentences: with no single answer, the
  paper opens from its start.
- No request on hover. Right-click and a plain click keep what they do today.
- It works with the card panel hidden and with any filter on.
- The reference list and backticked keys are not citations and get nothing.
- No text matching in the browser to find a sentence.
- No new inline `<style>` or `style=` in HTML strings: the CSP refuses them.
- 100 % coverage in both suites; no comments in tests; say "webapp".

## Review Focus

- `Esc` with a preview open in Edit view closes the preview only; it does not
  switch to Read view. (Task 6)
- Typing while a preview is open or about to open closes it, so it never
  covers the text being typed. (Task 6)
- An unsaved edit above a citekey, or inside the key itself: the first still
  opens the right passage; the second is "not checked yet". (Task 5)
- An emoji before the citekey on its line: the place still matches. (Tasks 4,
  5)
- Read view where the draft changed on disk since the cards were read: the
  preview says so, and no old passage is shown as current. (Task 7)

---

### Task 1: Cards before the first check

**Files:**

- Modify: `chitragupta/core/review/_sources_cards.py`, `sources.py`,
  `_sources_render.py`
- Modify: `frontend/src/cards/sourcesType.ts`,
  `frontend/src/cards/sources/labels.ts`, `SourceDetail.vue`
- Regenerate: `assets/schemas/review/{sources,provenance}.schema.json`
- Test: `tests/core/review/test_sources.py`,
  `frontend/tests/cards-sources-runs.test.ts`

**Interfaces:**

- Produces: `SourceState` gains `"unchecked"`. Such a card has its `span`,
  `band=None`, `passage=None`, no agenda ids.

- [ ] **Step 1: Write the failing tests.** Replace
  `test_no_provenance_report_has_no_cards_and_says_so`:

```python
def test_with_no_provenance_report_every_citation_is_an_unchecked_card(self):
    payload = sources.build_sources(_draft())
    assert payload["provenance_report"] == "missing"
    assert [(c["citekey"], c["state"], c["band"]) for c in payload["cards"]] == [
        (OVERVIEW, "unchecked", None), (SYNC, "unchecked", None), (FACTORY, "unchecked", None)]
    assert all(card["span"] for card in payload["cards"])
```

Front end: `shows unchecked rows before the first check and fills them in when
it ends`. A row reads "not checked yet" and offers See source, but not Accept
or Rephrase.

- [ ] **Step 2: Run and see them fail.** `/workspace/.venv-full/bin/python -m
  pytest tests/core/review/test_sources.py -v`

- [ ] **Step 3: Implement.** Copy: CLI and card say `not checked yet`. Tone as
  `edited`; `WORST` 1.4; shown under **All** only. `settle` returns
  "unchecked" before any other rule.

- [ ] **Step 4: Regenerate the schemas, run both suites' touched files.**
  Expected: PASS

- [ ] **Step 5: Commit**: `Show a card for every citation before the first
  check`

### Task 2: Send each sentence with its citekeys and places

**Files:**

- Create: `chitragupta/core/review/_cited_sentences.py`
- Modify: `chitragupta/core/review/sources.py`
- Regenerate: `assets/schemas/review/sources.schema.json`
- Test: `tests/core/review/test_cited_sentences.py` (create)

**Interfaces:**

- Consumes: `Citing` from PR 1, `SourceCard["key"]`.
- Produces:

```python
class CitedPlace(TypedDict):
    line: int
    from_col: int
    to_col: int

class CitedKey(TypedDict):
    citekey: str
    card: str            # the SourceCard's key
    places: list[CitedPlace]

class CitedSentence(TypedDict):
    span: ClaimSpan
    citekeys: list[CitedKey]

def cited_sentences(text: str, found: list[Citing], cards: list[SourceCard]) -> list[CitedSentence]: ...
```

- `SourcesPayload` gains `sentences: list[CitedSentence]`.

- [ ] **Step 1: Write the failing tests**

- `test_a_sentence_holds_each_of_its_citekeys_once_with_every_place`: for
  `Twins [@A] drift [@B] and lag [@A].`, one sentence; A has two places and B
  one.
- `test_two_sentences_on_one_line_are_two_entries`
- `test_a_wrapped_citation_places_each_key_on_its_own_line`: `[@A;\n@B]` gives
  lines 1 and 2.
- `test_columns_count_characters`: `🙂 Twins [@A].` gives `from_col` 9 and
  `to_col` 9 + `len("@A")`.
- `test_every_card_is_named_exactly_once`: over each sample draft, the `card`
  values equal the payload's card keys, in order.
- `test_a_backticked_key_and_the_reference_list_have_no_place`

- [ ] **Step 2: Run and see them fail.** `/workspace/.venv-full/bin/python -m
  pytest tests/core/review/test_cited_sentences.py -v`

- [ ] **Step 3: Implement**, grouping consecutive entries whose
  `Citing.sentence` is equal.

- [ ] **Step 4: Regenerate, run `tests/core/review tests/webapp
  tests/feature-parity tests/test_schemas_current.py`.** Expected: PASS

- [ ] **Step 5: Commit**: `Send each citing sentence's citekeys and their
  places`

### Task 3: Open a paper at a page

**Files:**

- Modify: `chitragupta/core/draft/paper_passages.py`,
  `chitragupta/cli/draft/paper.py`,
  `chitragupta/core/review/_sources_render.py` (`_see`)
- Modify: `frontend/src/paper/PaperOverlay.vue`, `SourceOverlay.vue`
- Regenerate: `assets/schemas/draft/paper.params.json`
- Test: `tests/core/draft/test_paper_passages.py`, `tests/cli/draft/`'s `draft
  paper` test, `frontend/tests/source-overlay.test.ts`

**Interfaces:**

- Produces: `build_paper(citekey, *, passage=None, context=0, page: int | None
  = None)`, CLI `--page N`.
- Produces: `PaperOverlay` takes an optional `reason?: string`, shown as a
  `role="status"` line. With `passage = {page: N, digest: null}` it opens the
  whole paper scrolled to the first passage of page N, marked.

- [ ] **Step 1: Write the failing tests**

- Python: `--page 2` returns the passages from the first to the last on page
  2, with `first` set, printed in full; a page with none is refused with `This
  paper has no passage on page 9.`; `--page` with `--passage` is refused with
  `Give --page or --passage, not both.`; `_see` prints `--page N` for a
  whole-page match.
- Front end: change `opens the whole paper at its start with no passage, a
  page-only one, or an unreadable source`, so that the page-only case marks
  and scrolls to that page's first passage with the header `p. 6 · matched
  page · wording: supported`. Add `says the reason it was given when it opens
  from the start`.

- [ ] **Step 2: Run and see them fail**

- [ ] **Step 3: Implement.** The overlay scrolls once the paper has loaded and
  its feed is drawn. A page the paper no longer has opens the start and says
  `This paper no longer has a page N.`

- [ ] **Step 4: Run the touched files in both suites.** Expected: PASS

- [ ] **Step 5: Commit**: `Open a paper at the page a citation was matched to`

### Task 4: Read view knows where each citekey sits

**Files:**

- Create: `frontend/src/document/cited.ts`
- Modify: `frontend/src/document/render.ts`, `tex.ts`, `MarkdownRead.vue`,
  `TexRead.vue`
- Test: `frontend/tests/document-cited.test.ts` (create),
  `document-render.test.ts`

**Interfaces:**

- Consumes: `CitedSentence` (Task 2).
- Produces, in `cited.ts`:

```ts
export interface At { line: number; column: number | null; toLine?: number }
export interface Pointed { citekey: string; at: At; rect: DOMRect }
export interface CiteHost {
  readonly active: boolean;
  point(pointed: Pointed): void;
  leave(): void;
  open(pointed: Pointed): void;
}
export const CITE: InjectionKey<CiteHost>;
export function cardAt(sentences: readonly CitedSentence[], citekey: string, at: At): string | null;
```

- `cardAt`: with a column, the place holding it. Otherwise, or if none holds
  it, the one card every place of that key on lines `line` to `toLine` shares;
  null when there are none or several.
- Produces: a chip carries `data-at="line:column"`, the column of its `@` or
  key in the source line, or `data-at="line-toLine"` in a figure caption.

- [ ] **Step 1: Write the failing tests**

- `cardAt`: exact place; two sentences on one line told apart by column; no
  column and one card on the line; no column and two cards gives null; unknown
  key gives null.
- Rendering, checking `data-at` on: a wrapped paragraph; an indented
  continuation line; a blockquote; a list item; the second cell of a table
  row; a caption; a line that starts with an emoji.
- `draws a bare @key as a chip, and leaves an email address alone`.
- For every sample draft, each drawn chip's `cardAt` equals the core's card.
  Use `review sources --json` output saved as a fixture by a script in
  `tests/`, not typed by hand.
- With no host injected, both views behave as today, title tip included.
- With a host: Shift+click and `Enter` call `open`; hover, focus and a touch
  tap call `point`; leaving calls `leave`; a plain mouse click calls neither;
  a double-click still edits.

- [ ] **Step 2: Run and see them fail.** `npx vitest run
  tests/document-cited.test.ts`

- [ ] **Step 3: Implement**

Record the offset within the inline content when the rule runs. In a core rule
after `inline`, turn it into a line and column: the content's line number
gives the source line, and `indexOf` of that content line in the source line
gives the column. When `indexOf` fails, emit the line alone. In `TexRead`, a
chip's place comes from its key's offset in the document; a cite command drawn
as text is found with `posAtCoords`. Both views `inject(CITE, null)`, and draw
the old tip only when there is no active host.

- [ ] **Step 4: Run the document tests, typecheck and lint.** Expected: PASS

- [ ] **Step 5: Commit**: `Record where each citekey in Read view sits in the
  draft`

### Task 5: Edit view knows where each citekey sits

**Files:**

- Create: `frontend/src/editor/cited.ts`
- Modify: `frontend/src/editor/codemirror.ts`, `tracked.ts` (export `offset`)
- Test: `frontend/tests/editor-cited.test.ts` (create)

**Interfaces:**

- Consumes: `CitedSentence`, `baseField` and `offset` from `tracked.ts`.
- Produces, on `Editor`:

```ts
cite(sentences: readonly CitedSentence[], known: ReadonlySet<string>): void;
citedAt(x: number, y: number): { citekey: string; card: string | null; rect: DOMRect } | null;
onCite(handlers: { point(found: Cited): void; leave(): void; open(found: Cited): void; typed(): void }): void;
```

`Cited` is `citedAt`'s non-null result. `known` is the ledger's keys.

- [ ] **Step 1: Write the failing tests**

- Finds the card at a place; finds it after unsaved lines are typed above;
  survives Undo.
- An edit inside the key gives `card: null` for the new key when it is
  `known`, and null when it is not.
- A key typed since the last read gives `card: null`.
- A place after an emoji is found.
- Shift+mousedown on a citekey calls `open` and leaves the selection as it
  was; elsewhere it extends the selection; right-click and plain click call
  nothing.
- 500 places are tracked within the time bound the existing 500-card test
  uses.

- [ ] **Step 2: Run and see them fail.** `npx vitest run
  tests/editor-cited.test.ts`

- [ ] **Step 3: Implement.** Hold places in a `StateField` of a `RangeSet`,
  placed in the base text and mapped through every change since. A range whose
  text no longer holds its citekey counts as unplaced. An unplaced key is a
  token after `@`, or inside a `\…cite…{}` argument, that `known` holds.

- [ ] **Step 4: Run the editor tests.** Expected: PASS

- [ ] **Step 5: Commit**: `Follow each citekey through unsaved edits`

### Task 6: The preview, and one host for both views

**Files:**

- Create: `frontend/src/cards/sources/CitePreview.vue`,
  `frontend/src/cards/sources/citeHost.ts`
- Modify: `frontend/src/cards/sources/shared.ts`, `SeeSource.vue`, `labels.ts`
- Test: `frontend/tests/cite-preview.test.ts` (create)

**Interfaces:**

- Consumes: `CiteHost`, `Pointed`, `cardAt` (Task 4), `PaperOverlay`'s
  `reason` (Task 3).
- Produces: `useCiteHost(sources: SourcesContext): CiteHost & { shown: Preview
  | null; pointCard(found: Cited): void; openCard(found: Cited): void;
  close(): void }`.
- Produces: `shared.state.bare: { citekey: string; reason: string; by: symbol
  } | null`, the paper opened with no card.
- Produces: `previewSays(card: SourceCard | null, state: SourceState | null,
  known: boolean): string`, in `labels.ts`.

Copy, exact:

| Case | Text |
| --- | --- |
| No card, key in the ledger | `Not checked yet: save to check this citation.` |
| `unchecked` | `Not checked yet.` |
| `edited` | what the card says today |
| Key not in the ledger | `Not in the ledger.` and no Open paper button |
| Unreadable paper | `The source cannot be read: <note>.` and no Open paper button |
| Whole page | `p. N: a whole page, not a passage that can be quoted.` |

- [ ] **Step 1: Write the failing tests** (fake timers)

- Opens 350 ms after `point`, not before; moving away earlier shows nothing.
- Stays open while the pointer is on it; closes 200 ms after leaving both.
- Shows the title, `p. N · wording: <band>`, at most three lines of the
  passage, **Open paper**, and the hint `Shift+click`, or `Shift+click ·
  Enter` in Read view.
- Each copy row above, by exact text.
- `open` closes the preview and opens the See source overlay for the card;
  Accept and Rephrase appear for a flagged one.
- With no card, `open` shows `PaperOverlay` with `passage` null and the
  reason.
- `Esc` closes the preview, calls `stopPropagation`, and leaves Edit view
  shown.
- `typed()` closes an open preview and cancels a waiting one.
- The preview never takes focus, and keyboard focus on a chip reaches its
  **Open paper** action through `Enter`.

- [ ] **Step 2: Run and see them fail.** `npx vitest run
  tests/cite-preview.test.ts`

- [ ] **Step 3: Implement** with the existing popover, anchored to the
  citekey's rectangle, `max-w` 25rem, and `open-auto-focus` prevented.

- [ ] **Step 4: Run the card tests.** Expected: PASS

- [ ] **Step 5: Commit**: `Preview a citation's evidence at its citekey`

### Task 7: Wire both views

**Files:**

- Modify: `frontend/src/cards/ReadCards.vue`,
  `frontend/src/editor/DraftEditor.vue`, `frontend/src/styles/base.css`
- Test: `frontend/tests/cards-read.test.ts`,
  `frontend/tests/cards-sources.test.ts`

**Interfaces:**

- Consumes: everything above. `ReadCards` provides `CITE`; `active` is false
  for a dossier file. `DraftEditor` calls `editor.cite` whenever the cards are
  placed, and `onCite` once.

- [ ] **Step 1: Write the failing tests**

- Read, Markdown and TeX: Shift+click on the second citation of a paragraph
  opens the second sentence's passage.
- Read: works with the panel hidden, and with every filter set to hide the
  card.
- Read: when the cards' fingerprint is not the shown text's, the preview says
  `the shown text is out of date · reloading…` and shows no passage.
- Edit: Shift+click opens the passage; after a save and re-check, a newly
  typed citekey shows its passage.
- Side by side: the overlay is drawn once.
- A dossier file and the rendered-output viewer show no preview.

- [ ] **Step 2: Run and see them fail**

- [ ] **Step 3: Wire it**

- [ ] **Step 4: Run every front-end check.** `npm run typecheck && npm run
  lint && npm test && npm run build && npm run size`. Expected: all pass. If
  the first-load size is over its cap, keep the new code in the editor's and
  reader's chunks; do not raise the cap.

- [ ] **Step 5: Commit**: `Open a paper from its citekey in Read and Edit
  view`

### Task 8: End to end, docs, version, PR

**Files:**

- Create: `frontend/e2e/citekey.test.ts`; modify `frontend/e2e/README.md`
- Modify: `frontend/src/keys/shortcuts.ts`, `docs/web/REVIEW.md`,
  `docs/CITATION-PROVENANCE.md`, `docs/CLI.md`, `docs/FEATURES.md`,
  `pyproject.toml`, `uv.lock`

- [ ] **Step 1: Write the end-to-end tests**, on a copy of the sample project,
  in Chrome and Firefox

- Read and Edit view on `survey.md`, and Read view on `trust-chapter.tex`:
  Shift+click a citekey, see `[data-matched]`, close with `Esc`, focus back
  where it was.
- Edit: type a line above, then Shift+click; the same passage opens.
- Read: hover shows the preview; `axe-core` finds nothing serious with it
  open.
- 390 px wide: a tap shows the preview whole inside the window.
- No console error, CSP refusal or failed request.

- [ ] **Step 2: Add the shortcut row**: keys `Shift+click, or Enter on a
  citekey`, description `Open the cited paper at the passage matched to that
  sentence`.

- [ ] **Step 3: Update the docs.** `REVIEW.md` gets the gesture, the preview,
  the "not checked yet" state and a picture taken by the docs screenshot
  tests; `CLI.md` gets `--page` and `sentences`.

- [ ] **Step 4: Bump the MINOR version; run everything**

Run: `/workspace/.venv-full/bin/python -m pytest -n auto --cov
--cov-report=term-missing`, `bash scripts/check_local.sh`, then in `frontend/`
`npm run e2e` and `npm run e2e:firefox`.
Expected: all pass

- [ ] **Step 5: Commit and open the PR**, listing the schema changes.
