# The Original PDF in the Paper Reader Implementation Plan

Status: **built, in review.** Written 2026-12-27.

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** The webapp's paper reader shows a citekey's actual PDF beside its
parsed text, and a selection in the PDF can be copied, picked or asked about.

**Architecture:** The core says where a citekey's PDF is (`corpus pdf`) and
which parsed passage sits at given points of a page (`draft paper --at`). The
webapp serves the PDF's bytes by citekey and both answers as reads. The Vue
reader gets a Text | PDF switch over the existing pdf.js viewer, which gains a
text layer.

**Tech Stack:** Python 3 + FastAPI, Vue 3 + Pinia, pdfjs-dist 6.5.438
(already a dependency). Nothing new is installed.

**Spec:** [paper-pdf-switch-design.md](paper-pdf-switch-design.md)

## Global Constraints

- `GET /api/paper` and `PaperPayload` keep their shape.
- The CSP in `chitragupta/webapp/_middleware.py` does not change.
- A PDF is served by citekey only. Its path comes from the ledger through
  `ledger_paths.pdf_file()`, never from the request.
- The PDF's bytes are asked for only after **PDF** is pressed.
- Evidence comes from parsed passages only: no selected PDF word is stored.
- Text matching is the core's, never the browser's.
- Points and boxes are in PDF points from the page's **bottom-left** corner,
  as the sidecar's `bbox` (`[left, top, right, bottom]`) already is.
- `npm --prefix frontend run size` stays within its 170,000 B budget: the new
  view and its validators load by dynamic import.
- Core refusals keep the terms "ledger" and "gate"; the webapp's own text
  uses the wording in the design's state table, exactly.
- Fixtures use only the sample project's citekeys.
- No docstrings or full-line comments in tests; elsewhere only critical
  constraints. No issue or PR numbers in docs, skills or code.
- One PR. Version: the next MINOR above `main` (built as 9.56.0). Policy
  row 165; check both again before pushing.
- Once in the worktree: `cp config.toml.example config.toml`. Python is
  `/workspace/.venv-full/bin/python`.

## Review Focus

- Pressing Pick or Ask agent must not lose the selection it acts on, though
  the press moves focus out of the page (Task 4).
- A paper whose parse failed has no passages but does have a PDF: the switch
  still works, and the buttons stay greyed out (Task 5).
- Changing page quickly must not leave the last page's text layer or
  selection over the new page (Task 4).
- A PDF touched but not altered (new date, same bytes) is not "changed"
  (Task 1).
- The paper is re-parsed while its PDF is open: a match is never picked under
  an old passage's text (Task 5).

---

### Task 1: `corpus pdf`: where a citekey's PDF is

**Files:**

- Create: `chitragupta/core/corpus/paper_pdf.py`,
  `chitragupta/cli/corpus/pdf.py`,
  `chitragupta/webapp/_routes/paper_pdf_reads.py`
- Modify: `chitragupta/core/policy/rows.py` (`Row(161, "corpus pdf", 1,
  **_RD)`), `chitragupta/webapp/_routes/read_views.py` (a `ReadView` for
  `/api/corpus/pdf`, leaf `corpus pdf`, `_same("citekey")`),
  `chitragupta/webapp/paper.py`, `docs/CLI.md`, `docs/CLI-CHEATSHEET.md`,
  `docs/SECURITY.md`, and wherever `corpus citations` is registered as a leaf
  or a route module
- Regenerate: `python -m scripts.gen_schemas`
- Test: `tests/core/corpus/test_paper_pdf.py`,
  `tests/cli/corpus/test_pdf.py`, `tests/webapp/test_webapp_paper_pdf.py`,
  `tests/feature-parity/_parity_cases_read.py`,
  `tests/feature-parity/_parity_exclusions.py`,
  `tests/webapp/test_read_views.py`

**Interfaces:**

- Produces:

```python
class PdfPayload(Envelope, results.Noted):
    citekey: str
    path: str | None      # absolute; None when there is nothing to open
    reason: str | None    # set exactly when path is None
    changed: bool         # its bytes differ from those last synced

@results.command(Invocation("corpus pdf", Positional("citekey")))
def build_pdf(citekey: str) -> PdfPayload
```

- `GET /api/corpus/pdf?citekey=` answers `PdfPayload`;
  `GET /api/paper/pdf?citekey=` answers the bytes as `application/pdf`.

`changed`: an equal `(pdf_size, pdf_mtime_ns)` means unchanged; otherwise
compare the file's hash (`ledger_upsert._hash_pdf`, made public as `hash_pdf`)
with `pdf_hash`. A row with no `pdf_hash` is not changed.

Reasons, exactly:

| Case | `reason` |
| --- | --- |
| `pdf_path` empty | `This paper has no PDF in your bibliography.` |
| `pdf_file()` gives None | `The PDF is outside the bibliography's own folder.` |
| Not a file | `The PDF is no longer where it was at the last sync.` |
| `OSError` reading it | `The PDF cannot be read.` |

An unusable citekey raises `UsageRefused` and one not in the ledger raises
`NotFound`, worded as `paper_passages()` words them. Having no PDF is an
answer, exit 0.

- [ ] **Step 1: Write the failing core tests**

```python
def test_a_synced_pdf_is_named_by_its_absolute_path(...):
    assert (found["path"], found["reason"], found["changed"]) == (str(pdf), None, False)

@pytest.mark.parametrize("case, reason", [("none", NO_PDF), ("outside", OUTSIDE), ("gone", GONE), ("unreadable", UNREADABLE)])
def test_a_pdf_that_cannot_be_shown_says_why(case, reason, ...):
    assert (found["path"], found["reason"]) == (None, reason)

def test_a_touched_pdf_with_the_same_bytes_is_not_changed(...): assert found["changed"] is False
def test_new_bytes_are_changed(...): assert found["changed"] is True
def test_a_row_with_no_hash_is_not_changed(...): assert found["changed"] is False
def test_a_citekey_not_in_the_corpus_is_not_found(...): NotFound
def test_an_unusable_citekey_is_refused(...): UsageRefused for ".."
```

- [ ] **Step 2: Run them.** `python -m pytest
  tests/core/corpus/test_paper_pdf.py -q`. Expected: import error.
- [ ] **Step 3: Implement `build_pdf`** with `ledger.read_connection()`.
- [ ] **Step 4: Run them.** Expected: PASS.
- [ ] **Step 5: Write the failing CLI and route tests**

```python
def test_it_prints_the_path_alone(...): assert out == f"{pdf}\n"
def test_it_prints_the_reason_when_there_is_none(...): assert (code, out) == (0, f"{NO_PDF}\n")
def test_a_changed_pdf_adds_a_line(...): assert "changed since the last sync" in out

def test_the_bytes_are_served_as_a_pdf(client):
    assert (r.status_code, r.headers["content-type"], r.content) == (200, "application/pdf", BYTES)
def test_no_pdf_is_404_with_the_reason(client): 404, GONE in r.text
def test_a_ledger_path_outside_the_folder_is_never_served(client): 404
def test_a_second_parameter_is_refused(client): 422 for ?citekey=KEY&path=/etc/passwd
def test_without_the_token_it_is_401(client): as the figure route's own test asserts
def test_serving_writes_nothing(client): freeze / tree_state, as test_webapp_paper_figure.py does
```

- [ ] **Step 6: Implement the CLI module, both routes, the row and the view.**
  `/api/paper/pdf` sits beside `/api/paper/figure` and uses `refused()` and
  `FileResponse` as it does, with no size limit. Give it a `SUPPORT` entry in
  `_parity_exclusions.py` ("a paper's PDF, which a terminal opens from the
  path `corpus pdf` prints") and a `NO_VIEW` entry; give `/api/corpus/pdf` a
  parity `Case` with row 165. Add the CLI reference entry, one cheat-sheet row
  ("Find a paper's PDF") and a bullet beside the figure route's in
  `docs/SECURITY.md`.
- [ ] **Step 7: Regenerate and run.** `python -m scripts.gen_schemas`, then
  `python -m pytest tests/core/corpus/test_paper_pdf.py
  tests/cli/corpus/test_pdf.py tests/cli/test_census.py
  tests/webapp/test_webapp_paper_pdf.py tests/webapp/test_read_views.py
  tests/feature-parity tests/test_schemas_current.py -q`. Expected: PASS.
- [ ] **Step 8: Commit** `Say where a citekey's PDF is, and serve it to the
  webapp by citekey alone`.

---

### Task 2: `draft paper --at`: the passage at a place on a page

**Files:**

- Create: `chitragupta/core/draft/_passage_at.py`,
  `chitragupta/core/draft/_flat_text.py`
- Modify: `chitragupta/core/draft/passages.py` (`Passage.box`,
  `_from_sidecar`), `chitragupta/core/draft/paper_passages.py`,
  `chitragupta/core/review/_quotation_match.py` (imports `flatten`,
  `strip_markers`, `SLIVER` from `_flat_text`, where they move unchanged),
  `chitragupta/cli/draft/paper.py`, `chitragupta/core/policy/display.py`
  (`"draft paper": "passage context page at words"`),
  `chitragupta/webapp/_routes/paper_pdf_reads.py`,
  `chitragupta/webapp/_routes/read_views.py`, `docs/CLI.md`
- Regenerate: `python -m scripts.gen_schemas`
- Test: `tests/core/draft/test_passage_at.py`,
  `tests/core/draft/test_paper_passages.py`, the CLI test of `draft paper`,
  `tests/webapp/test_webapp_paper_pdf.py`, the parity cases

**Interfaces:**

- Produces:

```python
Box = tuple[float, float, float, float]      # left, top, right, bottom
Point = tuple[float, float]                  # x, y
Selection = Literal["one", "several", "none"]

# _passage_at.py
def passage_at(passages: list[PaperPassage], boxes: list[Box | None], page: int,
               at: Sequence[Point], words: str | None) -> tuple[Selection, int | None]

# paper_passages.py
class PaperDocument(...):
    selection: NotRequired[Selection]        # only with `at`
    box: NotRequired[Box | None]             # whenever `focus` is set
def build_paper(citekey, *, passage=None, context=0, page=None,
                at: Sequence[str] = (), words: str | None = None) -> PaperDocument
```

- CLI: `draft paper KEY --page N --at X,Y [--at X,Y ...] [--words TEXT]`.
- `GET /api/draft/paper?citekey=&passage=&page=&at=X,Y&at=…&words=` answers
  the whole `PaperDocument`, validated in the page by `draft/paper`.
- With `selection == "one"`: `passages` holds that passage, and `focus` and
  `first` are its index in the whole paper. Otherwise `passages` is empty and
  `focus` is absent.

Rule of `passage_at`, in order:

1. Each point belongs to the smallest box on `page` that holds it, with a
   2-point margin. A box's top and bottom may come in either order.
2. Points in two or more passages: `several`.
3. All held points in one passage, and they are at least 60% of all points:
   `one`.
4. Otherwise, if `words` flattens to at least `SLIVER` (8) characters after
   `strip_markers`, and exactly one passage on `page` holds it flattened:
   `one`.
5. Otherwise `none`.

A box that is not four finite numbers is read as None.

- [ ] **Step 1: Write the failing tests for `passage_at`**

```python
def test_points_inside_one_box_name_its_passage(): ("one", 1)
def test_points_in_two_boxes_are_several(): ("several", None)
def test_a_box_nested_in_another_wins(): ("one", 2)
def test_the_same_place_on_another_page_is_not_a_match(): ("none", None)
def test_most_points_outside_every_box_is_none(): ("none", None)
def test_words_find_the_passage_when_no_box_does(): ("one", 0)
def test_hyphens_ligatures_and_reference_marks_do_not_stop_the_words(): ("one", 0)
def test_words_in_two_passages_are_none(): ("none", None)
def test_seven_characters_are_too_few_for_words(): ("none", None)
def test_a_paper_without_boxes_uses_the_words(): ("one", 0)
def test_a_box_with_top_below_bottom_still_holds_its_points(): ("one", 0)
```

- [ ] **Step 2: Run.** `python -m pytest tests/core/draft/test_passage_at.py
  -q`. Expected: import error.
- [ ] **Step 3: Move the three text helpers, implement `passage_at`, and read
  `box` in `_from_sidecar`.**
- [ ] **Step 4: Run** the same file plus `tests/core/review -k quotation`.
  Expected: PASS, with no quotation test edited.
- [ ] **Step 5: Write the failing `build_paper`, CLI and route tests**

```python
def test_a_place_answers_the_passage_with_its_index_and_box(...):
    assert (d["selection"], d["focus"], d["first"], d["box"]) == ("one", 1, 1, [...])
    assert [p["text"] for p in d["passages"]] == [RECORDS[1]["text"]]
def test_no_match_holds_no_passages(...): ("none", []) and "focus" not in d
def test_a_digest_answers_its_box(...): d["box"] == [...]
def test_a_passage_without_a_box_says_none(...): d["box"] is None
def test_a_place_needs_a_page(...): UsageRefused "Give --page with --at."
def test_words_need_a_place(...): UsageRefused "Give --at with --words."
def test_a_place_that_is_not_two_numbers_is_refused(...): "--at takes X,Y in PDF points." for "3", "a,b", "nan,1"
def test_a_page_with_no_passages_is_none_not_a_refusal(...): selection "none"
def test_api_paper_has_neither_new_key(client): {"selection", "box"} & r.json().keys() == set()
def test_more_than_200_places_are_refused(client): the status `Many` gives over its bound
```

- [ ] **Step 6: Implement.** In `paper_passages.py`, one private reader
  returns the payload and its boxes, so `paper_passages()` is unchanged. The
  route is a `ReadRoute` with `at: tuple[Text, ...]`, at most 200, as
  `citation_reads.Citations.filter` is, and a `ReadView` for leaf `draft
  paper`. The CLI prints `The selection covers several passages.` or `No
  passage holds that place.` in place of the list.
- [ ] **Step 7: Regenerate, then run** `python -m pytest tests/core/draft
  tests/core/review tests/cli/draft tests/webapp tests/feature-parity
  tests/test_schemas_current.py -n auto -q`. Expected: PASS.
- [ ] **Step 8: Commit** `Find the parsed passage at a place on a paper's
  page`.

---

### Task 3: The page's own geometry

**Files:**

- Create: `frontend/src/outputs/pdfPoints.ts`
- Test: `frontend/tests/pdf-points.test.ts`

**Interfaces:**

- Produces:

```ts
export type Box = readonly [left: number, top: number, right: number, bottom: number];
export type Point = readonly [x: number, y: number];
export interface Rect { left: number; top: number; width: number; height: number }
export const MAX_POINTS = 200;
export function pointsOf(rects: readonly Rect[], sheet: Rect, scale: number): Point[];
export function placeOf(box: Box, scale: number, sheetHeight: number): Record<"left" | "top" | "width" | "height", string>;
```

`pointsOf` gives each rectangle's centre in PDF points from the sheet's
bottom-left. It uses the drawn sheet, not pdf.js's own conversion, so a
cropped or rotated page needs no special case. Rectangles with no width or
height, or centred off the sheet, are dropped; over 200, they are thinned
evenly and the first and last are kept. Each value has one decimal.

- [ ] **Step 1: Write the failing tests**

```ts
it("gives a rectangle's centre from the bottom left, whatever the zoom", () => {
  const sheet = { left: 100, top: 50, width: 1200, height: 1600 };
  expect(pointsOf([{ left: 300, top: 250, width: 200, height: 20 }], sheet, 2)).toEqual([[150, 695]]);
});
it("drops empty rectangles and ones off the sheet", ...toEqual([]));
it("thins 500 rectangles to 200, first and last kept", ...);
it("places a box over the sheet", () => {
  expect(placeOf([10, 90, 60, 70], 2, 200)).toEqual({ left: "20px", top: "20px", width: "100px", height: "40px" });
});
it("places a box whose top and bottom are swapped the same way", ...);
```

- [ ] **Step 2: Run.** `npm --prefix frontend test -- pdf-points`. Expected:
  FAIL, no module.
- [ ] **Step 3: Implement, and run again.** Expected: PASS.
- [ ] **Step 4: Commit** `Turn a selection on a drawn page into PDF points`.

---

### Task 4: Selectable text in the PDF viewer

**Files:**

- Create: `frontend/src/outputs/PdfTextLayer.vue`
- Modify: `frontend/src/outputs/PdfView.vue`
- Test: `frontend/tests/pdf-view.test.ts`,
  `frontend/tests/output-viewer.test.ts` (its pdf.js mock gains `TextLayer`),
  `frontend/e2e/outputs.test.ts`

**Interfaces:**

- Consumes: Task 3's `pointsOf`, `placeOf`, `Box`, `Point`.
- Produces, on `PdfView`:

```ts
defineProps<{ blob: Blob; start?: number; fitted?: boolean; outline?: { page: number; box: Box } | null }>();
export interface Chosen { page: number; points: Point[]; words: string }
defineEmits<{ chosen: [Chosen | null]; page: [{ page: number; text: boolean }] }>();
```

`start` is clamped to the PDF's pages. `page` fires after each page is drawn;
`text` is false when the page holds no text.

What the builder cannot guess:

- `TextLayer` comes from the same dynamic `pdfjs-dist` import. Its viewport is
  at the CSS scale, **without** `devicePixelRatio`, which the canvas uses.
- The layer needs `--total-scale-factor` (that scale), `--scale-round-x` and
  `--scale-round-y` (`1px`) set through `element.style`. Copy only the
  `.textLayer` rules needed from `pdfjs-dist/web/pdf_viewer.css`: text
  transparent, spans absolute, `white-space: pre`, `transform-origin: 0 0`,
  and the `::selection` colour. Do not import that whole file.
- A new page or zoom cancels the old layer, empties it and emits
  `chosen: null`; the viewer's own newest-ticket rule covers both canvas and
  layer.
- `selectionchange` is read 150 ms after the last one. A selection inside the
  sheet emits its rectangles' points and its text. An empty one emits `null`
  **only if the last pointer or key press was inside the sheet**, so pressing
  a button outside keeps the choice.
- The outline is a bordered `div` with `data-cited` and `pointer-events:
  none`, drawn only on its own page and scrolled into view when first drawn.

- [ ] **Step 1: Write the failing unit tests**

```ts
it("opens at the page asked for, clamped to the last one", ...getPage called with 3 for start 99 of 3);
it("fits the width on opening when asked", ...);
it("draws the text layer at the CSS scale, not the canvas's", ...viewport scale 1 with devicePixelRatio 2);
it("says what is chosen, with its page and points", ...emitted("chosen").at(-1) equals [{ page: 1, points: [[150, 695]], words: "digital twin" }]);
it("keeps the choice when a press outside the sheet empties the selection", ...no null emitted);
it("drops the choice on a press inside the sheet", ...null);
it("drops the choice and the old text layer on another page", ...null, cancel called);
it("draws no text layer for a page a newer one overtook", ...);
it("says a page has no text", ...emitted("page").at(-1) equals [{ page: 1, text: false }]);
it("outlines the passage on its own page only", ...[data-cited] on page 2, none on page 1);
```

- [ ] **Step 2: Run.** `npm --prefix frontend test -- pdf-view
  output-viewer`. Expected: FAIL.
- [ ] **Step 3: Implement**, with no change to `OutputViewer.vue`.
- [ ] **Step 4: Run again.** Expected: PASS.
- [ ] **Step 5: Extend the e2e test** that views a rendered PDF: drag across a
  line, `getSelection().toString()` holds that line's words, and the page
  reports no CSP refusal. Run `npm --prefix frontend run build`, then `npm
  --prefix frontend run e2e -- e2e/outputs.test.ts`. Expected: PASS.
- [ ] **Step 6: Commit** `Let text in a shown PDF be selected and copied`.

---

### Task 5: The Text | PDF switch in the paper reader

**Files:**

- Create: `frontend/src/paper/PaperPdf.vue`,
  `frontend/src/paper/ViewSwitch.vue`, `frontend/src/paper/pdfChoice.ts`,
  `frontend/src/api/paperPdf.ts`
- Modify: `frontend/src/paper/PaperReader.vue`,
  `frontend/src/paper/PassageBlock.vue` (exports nothing new; its `WHOLE`
  constant moves to `labels.ts`)
- Test: `frontend/tests/paper-pdf.test.ts`,
  `frontend/tests/paper-pdf-choice.test.ts`,
  `frontend/tests/paper-reader.test.ts`,
  `frontend/tests/source-overlay.test.ts`

**Interfaces:**

- Consumes: Tasks 1 and 2's routes, Task 4's `PdfView`, `useAskAgent()`,
  `PickButton`, `OUTLINE`, `digestOf`.
- Produces:

```ts
// api/paperPdf.ts
export function getPdfInfo(citekey: string): Promise<PdfPayload>;
export function getPdf(citekey: string): Promise<Blob>;
export function getAt(citekey: string, chosen: Chosen): Promise<PaperDocument>;
export function getCited(citekey: string, digest: string): Promise<PaperDocument>;

// pdfChoice.ts
export type Choice =
  | { state: "nothing" | "looking" | "several" | "none" | "textless" | "changed" | "failed" }
  | { state: "one"; index: number };
export function lineOf(choice: Choice, payload: PaperPayload | null): string;

// PaperPdf.vue
defineProps<{ citekey: string; blob: Blob; changed: boolean; start: number; cited: number | null }>();
// ViewSwitch.vue: v-model "text" | "pdf", and `why: string | null`, the reason PDF is greyed out
```

Lines, exactly:

| State | Line |
| --- | --- |
| `nothing` | `Select text in the PDF first` |
| `looking` | `Finding the passage…` |
| `one` | `Matches passage 2 of 4, page 1` |
| `several` | `Select text inside one paragraph` |
| `none` | `This text is not in the parsed paper: copy only` |
| `textless` | `This page has no selectable text` |
| `changed` | `The PDF changed since the last sync: copy only` |
| `failed` | `The passage could not be looked up. Select the text again.` |

Behaviour:

- `ViewSwitch` uses the existing `Tabs`, labelled "Text | PDF", in the header
  after the title. It shows in the reader's `ready` **and** `empty` views. A
  greyed-out **PDF** is `aria-disabled`, takes focus, and its reason is a line
  under the header.
- `getPdfInfo` is read when the reader opens. The bytes are read on the first
  press of **PDF** and kept while that paper is open. A new citekey returns to
  Text and drops them.
- In PDF: the feed, the short-passages line, the figures note, the header's
  own Ask agent and the overlay's `before` and `after` slots are not drawn.
  Write summary and the `start` and `end` slots stay.
- `start` is the marked passage's page, else the page of the passage at the
  top of the feed (`paper.place`), else 1. `cited` is `marked.index`, unless
  `marked.page` is set, which names a page and not a passage.
- The row above the viewer holds Pick (only with an injected outline), Ask
  agent and the line, `aria-live="polite"`. Anything but `one` draws
  `UnavailableButton`s with `said` pointing at the line. With `one`, Pick
  still obeys the outline's own `why`, and `WHOLE` for a whole-page passage.
- Pick calls `outline.pick(citekey, index, passage.text)` and Ask agent calls
  `ask(payload, index)`, both with the passage from the reader's **own**
  payload.
- An answer is used only if it is the newest, and only if its passage's text
  equals the payload's at that index. If they differ, call
  `paper.retry(citekey)` and go to `nothing`.
- `changed` never looks anything up, and draws no outline.

- [ ] **Step 1: Write the failing tests**

```ts
// paper-pdf-choice: each row of the table above, through lineOf

// paper-reader
it("asks for the PDF's bytes on the first press, once", ...);
it("greys out PDF and says why there is none", ...aria-disabled "true", the reason shown, no bytes asked for);
it("offers PDF for a paper with no passages", ...);
it("goes back to Text for another paper", ...);
it("opens at the page being read", ...start 2);
it("returns to the same place in Text", ...);

// paper-pdf
it("greys out Pick and Ask agent until text is chosen", ...);
it("picks the whole matched passage", ...pick called with (OVERVIEW, 1, passages[1].text));
it("asks about the whole matched passage", ...);
it.each(["several", "none"])("stays greyed out for %s", ...);
it("shows no Pick without an outline", ...);
it("keeps Pick greyed out while the outline has a reason", ...NO_SECTION's words);
it("ignores an answer a newer selection overtook", ...);
it("reads the paper again when the match's text differs", ...retry called, pick not possible);
it("looks nothing up once the PDF changed", ...no request);

// source-overlay
it("outlines the cited passage in the PDF", ...outline { page: 2, box });
it("opens a card's page with no outline when it names no passage", ...outline null);
```

- [ ] **Step 2: Run.** `npm --prefix frontend test -- paper-pdf paper-reader
  source-overlay`. Expected: FAIL.
- [ ] **Step 3: Implement.** `PaperPdf` and `api/paperPdf.ts` load by dynamic
  import from `PaperReader`.
- [ ] **Step 4: Run** `npm --prefix frontend test`, `run typecheck`, `run
  lint`, `run build` and `run size`. Expected: all pass, size within budget.
- [ ] **Step 5: Commit** `Show a paper's actual PDF beside its text, and pick
  from it`.

---

### Task 6: The real browser, the docs and the version

**Files:**

- Create: `frontend/e2e/paper-pdf.test.ts`
- Modify: `docs/web/OUTLINE-AND-RETRIEVAL.md`, `docs/web/EXPLORE.md`,
  `docs/web/REVIEW.md`, `docs/web/CHEATSHEET.md`, `docs/FEATURES.md`,
  `frontend/src/help/pages.ts` if a page's mapping changes,
  `plans/paper-figures-and-equations-design.md` (its non-goal points to the
  new design), both plan files' status lines, `pyproject.toml`, `uv.lock`

**Interfaces:**

- Consumes: everything above, on a copy of the sample project
  (`launch({ sample: true, papers })`). Its PDFs are real; the test writes the
  passage sidecar for `sample_dt_overview_2024` with boxes read from
  `pdftotext -bbox-layout`, so positions are true to the page.

- [ ] **Step 1: Write the e2e tests**, at 1440 × 900 and at the phone size
  `popup-kit.ts` uses:

```ts
it("shows the PDF at the page being read, in the page, the popup and a draft's outline", ...);
it("picks a dragged selection into the outline's section", ...outline.md on disk holds the passage's digest);
it("greys out Pick for a selection across two paragraphs, and for a running head", ...);
it("keeps the selection while Pick is pressed", ...);
it("opens a source card's PDF with its passage outlined", ...);
it("greys out PDF once the file is moved away", ...);
it("passes axe and raises no CSP refusal in the PDF view", ...);
```

- [ ] **Step 2: Run** `npm --prefix frontend run e2e --
  e2e/paper-pdf.test.ts`, then with `run e2e:firefox`. Expected: PASS in both.
- [ ] **Step 3: Check against the real library, read-only, on a copy.** Copy
  the ledger, `content/parsed/` and twenty PDFs of mixed publishers into a
  scratch project, and select text in each at two zooms. Record how many match
  one passage in the design's table. Expected: near the measured 91%. Well
  below that, stop and find out why.
- [ ] **Step 4: Update the docs.** Each page above gains the switch in its own
  words; the reader's page explains why a selection can be copy only. Leave
  any page a skill names as it is, other than the command reference.
- [ ] **Step 5: Bump the version, then run every check** in
  `DEVELOPER-AGENTS.md`'s "Before claiming a task complete", including the
  full `pytest` run with coverage. Expected: all pass, 100% coverage.
- [ ] **Step 6: Commit** `Document the PDF view, and test it in a real
  browser`, then open the PR.
