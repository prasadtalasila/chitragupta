# Figures and Equations in the Paper Reader Implementation Plan

Status: **approved design, not built.** Written 2026-12-23.

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** The webapp's paper reader typesets equations and shows each
figure, with its caption, at its place in the text.

**Architecture:** The core works out where each figure belongs and adds it
to `draft figures <citekey>`. One new read route serves an image the
paper's index names. The Vue reader typesets `formula` passages with KaTeX
and draws figures inside the virtual list's rows.

**Tech Stack:** Python 3 + FastAPI, Vue 3 + Pinia, KaTeX 0.19.1 (already a
dependency). Nothing new is installed.

**Spec:**
[paper-figures-and-equations-design.md](paper-figures-and-equations-design.md)

## Global Constraints

- `GET /api/paper` and `PaperPayload` keep their shape.
- The CSP does not change: images are `data:` URLs, KaTeX output is MathML
  only, and no `style` attribute reaches the HTML.
- KaTeX loads by dynamic import. `npm --prefix frontend run size` must
  pass its 150,000 B budget.
- Reads write nothing. `content/docling/` is read as a path, never through
  `chitragupta.core.corpus.enrich`.
- Fixtures use only the sample project's citekeys, or `a2024` where
  `test_draft_figures.py` already does.
- Comments only for critical constraints; none in tests.
- Run `cp config.toml.example config.toml` once in the worktree. Run
  Python as `.venv-full/bin/python`.
- One PR. Version: the next MINOR above `main` (9.37.0 as of writing).

## Review Focus

- Search hit inside an equation: the match is visible and marked, not lost in
  typeset maths (Task 3).
- Paper enriched while the webapp is open: figures appear without a page reload
  (Task 4).
- Image file deleted since enrichment: caption and "image missing", and the
  text still reads (Task 4).
- Short passages hidden around a figure: the figure still shows (Task 4).
- A two-line focused view (`only`): it is not flooded with the paper's other
  figures (Task 4).

---

### Task 1: The core places each figure

**Files:**

- Create: `chitragupta/core/draft/_figure_places.py`
- Modify: `chitragupta/core/draft/draft_figures.py` (`FigureRecord`,
  `build_figures`)
- Regenerate: `assets/schemas/draft/figures.schema.json` with `python -m
  scripts.gen_schemas`
- Test: `tests/core/draft/test_figure_places.py`,
  `tests/core/draft/test_draft_figures.py`

**Interfaces:**

- Consumes: `passages.source_passages(con, citekey) -> tuple[list[Passage], str
  | None]`
- Produces: `places(records: list[dict], markdown: str, passages:
  list[Passage]) -> list[int]`,
  one entry per record. `n` means "shown before passage `n`";
  `len(passages)` means after the last. `FigureRecord` gains
  `before: NotRequired[int | None]`, set only on the `<citekey>` form,
  and `None` when the paper has no passages.

The rule, for each record:

1. Find the line `![Image](<record["image"]>)` in the Markdown. From it,
   look outward 1 to 30 non-blank lines, the line above first at each
   distance. A line matches a passage when their normalised texts are equal
   and the passage's page equals the record's page. Skip `table` passages:
   the sidecar lists them all at the end.
2. Normalise: strip a leading `#`s, `-`, `*` or `1.` marker,
   `html.unescape`, drop `[\W_]+`, keep the first 80 characters. Empty
   never matches.
3. A match above at `i` gives `i + 1` (the highest such `i`); below gives
   `i` (the lowest).
4. No match, no image or no Markdown: one past the last non-table passage
   whose page is at most the record's page; `0` if there is none. A record
   with no page gives `len(passages)`.

- [ ] **Step 1: Write the failing tests**

```python
def _p(text, page, label="text"):
    return Passage(page=page, words=set(), text=text, label=label)

BODY = [_p("Intro text", 1), _p("Same words", 1), _p("Same words", 2), _p("Last_word & more", 2), _p("| t |", 1, "table")]

def _fig(page, image="a_artifacts/picture_000000.png"):
    return {"page": page, "image": image}

REF = "![Image](a_artifacts/picture_000000.png)"

@pytest.mark.parametrize("markdown, page, expected", [
    (f"Intro text\n\n{REF}\n\nSame words", 1, 1),
    (f"{REF}\n\nIntro text", 1, 0),
    (f"Same words\n\n{REF}", 2, 3),
    (f"- Last\\_word &amp; more\n\n{REF}", 2, 4),
    (f"Nothing known\n\n{REF}", 1, 2),
    ("", 2, 4),
    ("", 9, 4),
])
def test_a_figure_is_placed_by_text_on_its_own_page(markdown, page, expected):
    assert places([_fig(page)], markdown, BODY) == [expected]

def test_a_figure_with_no_page_goes_last():
    assert places([_fig(None)], "", BODY) == [5]

def test_a_figure_before_every_page_with_text_goes_first():
    assert places([_fig(1)], "", [_p("Later", 3)]) == [0]
```

  In `test_draft_figures.py`: `build_figures("a2024")` on a planted
  sidecar, `.md` and index returns `before` on every record; with no
  passages it is `None`; the `--draft --section` form has no `before` key.
  Update the existing whole-payload assertion.

- [ ] **Step 2:** Run `.venv-full/bin/python -m pytest
  tests/core/draft/test_figure_places.py tests/core/draft/test_draft_figures.py
  -v`. Expected: FAIL, no module `_figure_places`.
- [ ] **Step 3:** Implement `places`, then call it from `build_figures`'s
  citekey branch. Read the Markdown from `citekey_path(config.DOCLING_DIR,
  citekey, ".md")` with `errors="replace"`; a missing file is `""`.
- [ ] **Step 4:** Run `python -m scripts.gen_schemas`, then the Step 2 command
  plus `tests/test_gen_schemas.py tests/cli/draft/test_draft_figures.py
  tests/feature-parity`. Expected: PASS.
- [ ] **Step 5:** Commit: "Say where each of a paper's figures belongs in its
  text".

### Task 2: Serve one image of a paper

**Files:**

- Modify: `chitragupta/webapp/paper.py`,
  `tests/feature-parity/_parity_exclusions.py`, `docs/SECURITY.md`
- Test: `tests/webapp/test_webapp_paper_figure.py`

**Interfaces:**

- Consumes: `draft_figures.figures(citekey)`; `MEDIA` and `MAX_BYTES` from
  `_routes/draft_figure.py`; `unlinked` and `refused` from `_paths.py`
- Produces: `GET /api/paper/figure?citekey=<key>&image=<name>`, where
  `<name>` is a record's `image` value exactly. Answers the PNG bytes.

- [ ] **Step 1: Write the failing tests**, on the sample papers with a planted
  index and PNG:
  - `test_an_image_the_index_names_is_served`: 200, `image/png`, the exact
    bytes
  - `test_an_image_the_index_does_not_name_is_404`: a real PNG in the same
    folder, and another paper's image
  - `test_an_index_naming_a_file_outside_the_folder_is_403`: index entry
    `../../config.toml`
  - `test_a_symlinked_image_is_refused`: 403
  - `test_a_missing_image_file_is_404`
  - `test_an_image_over_ten_megabytes_is_refused`: 422
  - `test_a_paper_with_no_index_is_404` and `test_an_unknown_paper_is_404`
  - `test_an_extra_parameter_is_refused`: 422
  - `test_no_token_is_refused`: the same status as `/api/paper` without one
  - `test_serving_an_image_changes_nothing`: `freeze` and `tree_state`, as in
    `test_webapp_paper.py`
- [ ] **Step 2:** Run `.venv-full/bin/python -m pytest
  tests/webapp/test_webapp_paper_figure.py -v`. Expected: FAIL with 404s.
- [ ] **Step 3:** Implement `async def paper_figure(request, citekey, image) ->
  Response` and register it in `add`. Look the name up through
  `_executor.call(..., write_scope=READ)`. Only a suffix in `MEDIA` that starts
  with `image/` is served. Add the `WEBAPP_ONLY` entry: kind `SUPPORT`, "an
  image of a paper, which a terminal opens from `draft figures`".
- [ ] **Step 4:** In `docs/SECURITY.md`, beside "The paper reader's route
  writes nothing", say what the route serves and refuses.
- [ ] **Step 5:** Run Step 2's command plus `tests/feature-parity
  tests/webapp`. Expected: PASS.
- [ ] **Step 6:** Commit: "Serve the images a paper's figure index names".

### Task 3: Typeset equations

**Files:**

- Create: `frontend/src/paper/typeset.ts`, `frontend/src/paper/FormulaText.vue`
- Modify: `frontend/src/paper/PassageBlock.vue`, `frontend/src/paper/short.ts`,
  `docs/CONFIG.md`, `docs/SECURITY.md`
- Test: `frontend/tests/paper-formula.test.ts`,
  `frontend/tests/paper-pure.test.ts`

**Interfaces:**

- Produces: `typeset(tex: string): string | null` (MathML HTML, or `null`
  when KaTeX refuses it); `<FormulaText :text :index />`

- [ ] **Step 1: Write the failing tests**

```ts
it("typesets an equation, and one whose alignment marks lost their environment", () => {
  expect(typeset("\\frac { d x } { d t }")).toContain("<mfrac>");
  expect(typeset("a & = b \\\\ c & = d")).toContain("<mtable");
});
it("gives nothing for an equation the parser misread", () => {
  expect(typeset("\\left( x")).toBeNull();
});
it("writes no style attribute, link or raw markup", () => {
  expect(typeset("\\color{red} x")).not.toMatch(/\sstyle=/);
  expect(typeset("\\href{javascript:alert(1)}{x}") ?? "").not.toContain("href=");
  expect(typeset("\\text{<img src=x>}")).not.toContain("<img");
});
```

  With the reader mounted: a `formula` passage holds a `<math>` element;
  a refused one shows its LaTeX; one with a search match shows its LaTeX
  with a `<mark>`, and returns to `<math>` when the search is cleared; a
  `text` passage holding `$x$` stays plain text; Pick still sends
  `passage.text`. In `paper-pure`:
  `expect(isShort(passage("E = mc^2", "formula"), 60)).toBe(false)`.

- [ ] **Step 2:** Run `npm --prefix frontend test -- paper-formula paper-pure`.
  Expected: FAIL.
- [ ] **Step 3:** Implement. `typeset` tries the text, then
  `\begin{aligned}…\end{aligned}`, with `{ output: "mathml", displayMode: true,
  throwOnError: true, strict: "ignore" }`, and strips `style` as
  `document/math.ts` does. `FormulaText` imports it dynamically, shows
  `PassageText` until it arrives, on `null`, and while `search.marksAt("paper",
  index)` has spans. It sets `innerHTML` on a `.draft-math` element, as
  `document/tex.ts` does. Add `"formula"` to the never-short labels.
- [ ] **Step 4:** In `docs/CONFIG.md`, "Headings are never hidden" becomes
  "Headings and equations are never hidden". In `docs/SECURITY.md`, say that
  the Paper pane shows plain text except equations, which are KaTeX's MathML.
- [ ] **Step 5:** Run Step 2's command, then `npm --prefix frontend run
  typecheck`, `run lint`, `run build` and `run size`. Expected: all pass.
- [ ] **Step 6:** Commit: "Typeset a paper's equations in the reader".

### Task 4: Show figures in the text

**Files:**

- Create: `frontend/src/paper/figures.ts`, `frontend/src/paper/PaperFigure.vue`
- Modify: `frontend/src/api/explorer.ts`, `frontend/src/stores/detail.ts`,
  `frontend/src/paper/{PaperReader,PassageFeed,PassageBlock}.vue`,
  `frontend/src/paper/estimate.ts`, `frontend/src/stores/jobs.ts` (which calls
  `usePaperStore().forget()` after a sync or enrich, and now calls
  `forgetFigures()` too)
- Test: `frontend/tests/paper-figures.test.ts`, `frontend/e2e/paper.test.ts`

**Interfaces:**

- Consumes: `FigureRecord.before` (Task 1), `/api/paper/figure` (Task 2),
  `dataUrlOf` from `api/dossierFile.ts`
- Produces:
  - `getPaperFigure(citekey: string, image: string): Promise<Blob>`
  - `interface Placed { above: FigureRecord[]; below: FigureRecord[] }`
  - `placed(figures: readonly FigureRecord[], rows: readonly number[], only:
    boolean): Map<number, Placed>`, keyed by passage index
  - `useDetailStore().forgetFigures(): void`
  - `estimate(passage, placed?: Placed): number`

- [ ] **Step 1: Write the failing tests**

```ts
const fig = (before: number | null, image: string | null = "a/p.png") => ({ page: 1, caption: null, cite: "c", image, image_path: image, before });

it("puts a figure above its passage, the next one shown, or below the last", () => {
  expect(placed([fig(2)], [0, 2, 5], false).get(2)?.above).toHaveLength(1);
  expect(placed([fig(3)], [0, 2, 5], false).get(5)?.above).toHaveLength(1);
  expect(placed([fig(6)], [0, 2, 5], false).get(5)?.below).toHaveLength(1);
});
it("leaves out a figure with no image or no place", () => {
  expect(placed([fig(0, null), fig(null)], [0], false).size).toBe(0);
});
it("shows a focused view only the figures of its own passages", () => {
  expect(placed([fig(2), fig(9)], [2, 3], true).size).toBe(1);
});
```

  With the reader mounted: the image is a `data:` URL whose `alt` is the
  caption, or `Figure on page 4` without one; caption and page show under
  it; clicking it selects nothing; a 404 shows the caption and "The image
  file is missing."; no index shows "Figures are not shown:" and the
  core's reason; an empty list shows no message; a failed figures request
  leaves the text readable and says "The figures could not load.";
  `forgetFigures()` while a paper is open asks again.

- [ ] **Step 2:** Run `npm --prefix frontend test -- paper-figures`. Expected:
  FAIL.
- [ ] **Step 3:** Implement. `PaperReader` reads `detail.read("figures",
  citekey)`, and again when its entry is forgotten. `PassageBlock` draws
  `above` and `below` inside its `<article>`, so the list measures them, with
  `@click.stop` on each figure. `PaperFigure` fetches on mount and keeps the
  shown paper's URLs in a map that is cleared when the paper changes. It sets
  `width` and `height` from `bbox` in points times 4/3, with `max-w-full
  h-auto`, so nothing jumps when an image arrives; `estimate` adds the same
  height.
- [ ] **Step 4:** Add an e2e case to `paper.test.ts`: plant an index, `.md`,
  PNG and one `formula` passage in the copied sample project; the `<img>` has
  `naturalWidth > 0`, a `<math>` is visible, the page has no horizontal scroll
  at the narrow width, and `seriousViolations` is empty.
- [ ] **Step 5:** Run `npm --prefix frontend test`, `run typecheck`, `run
  lint`, `run build`, `run size`, then `run e2e -- paper.test.ts`. Expected:
  all pass.
- [ ] **Step 6:** Commit: "Show a paper's figures at their place in the
  reader".

### Task 5: Docs, version and a look at real papers

**Files:**

- Modify: `docs/web/FIGURES-AND-TLDR.md`, `docs/FEATURES.md`, `docs/CLI.md`,
  `pyproject.toml`, `uv.lock`, both plan files' `Status:` lines

- [ ] **Step 1:** Document the figures and equations in the reader, the
  `before` field, and the limits: inline maths stays text, and figures need
  `[enrich].docling_images`. Do not touch the `WRITE-A-*` guides.
- [ ] **Step 2:** Grep `docs/` for claims this makes false: "plain text",
  "Paper pane", "draft figures".
- [ ] **Step 3:** Bump the version to the next MINOR above `origin/main`.
- [ ] **Step 4:** Run the webapp read-only against the owner's library and look
  at three papers: `abbiati_modelling_2024` (captioned figures), one with many
  equations, and one two-column paper. Take a screenshot of each for the owner;
  do not commit them, as the figures are copyrighted.
- [ ] **Step 5:** Run `bash scripts/check_local.sh`. Expected: every check
  passes.
- [ ] **Step 6:** Commit, then follow "Shipping a code change" in
  `DEVELOPER-AGENTS.md`. List `assets/schemas/draft/figures.schema.json` under
  "Schema changes" as PATCH class.
