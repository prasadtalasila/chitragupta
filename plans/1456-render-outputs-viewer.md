# Render step: output files, render status and an in-page viewer

Status: **built, in review.** Written 2026-12-11, for
[issue 1456](https://github.com/prasadtalasila/chitragupta/issues/1456).

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Written for** whoever builds the Render step's new panel. **It assumes**
[DEVELOPER-AGENTS.md](../DEVELOPER-AGENTS.md),
[docs/CODE-STANDARDS.md](../docs/CODE-STANDARDS.md), and
`chitragupta/webapp/_routes/review_files.py`, the route this one copies.
**Not covered here:** a "draft changed" signal in `dossier status
--steps` or on the CLI, or a viewer anywhere other than the Render step.

**Goal:** On **Draft › Render**, the panel opens with a status line saying
whether the outputs are older than the draft. Below it are one card per
format, each with View and Download, and a **Re-render** button that shows
the render form in place. One click renders every format. Under the cards,
an in-page viewer shows the rendered Markdown with its images, the LaTeX
with its equations rendered, or the PDF.

**Architecture:** A new read route, `GET /api/draft/rendered`, lists a
draft's rendered files with their modification times. It also says which
files are older than the draft, comparing file modification times as the
owner chose. The page keeps that answer in a Pinia store, so the panel and
the Steps sidebar read the same value. Rendering every format is four
calls, made one after another, to the existing `POST /api/draft/render`.
The viewer reuses `MarkdownRead` and `TexRead` and adds a pdf.js canvas
view. The page's CSP has `frame-ancestors 'none'` and `object-src 'none'`
and allows no `blob:` frame, so an `<iframe>` or `<embed>` cannot show the
PDF. pdf.js needs no change to the policy.

**Tech Stack:** FastAPI route + TypedDict (Python), Vue 3 + Pinia +
shadcn-vue, `katex` and `markdown-it` (already in use), `pdfjs-dist`
(new).

**Spec (the owner's decisions, 2026-12-11):**

- The wireframe "Idea A (revised)" was approved: a status line, then the
  format cards with Re-render on the right, then the form (when open), then
  the viewer, all in the Render panel.
- **Staleness is decided by file modification time:** an output is out of
  date when its mtime is older than the draft file's mtime.
- Status line: amber "Draft changed since last render." plus the draft's
  save time, the outputs' time and a "Re-render now" button; green "Up to
  date." when nothing is stale.
- Sidebar: the Render step shows `!` and "out of date" while any output is
  stale. Each stale card has an "old" tag.
- Cards are PDF, Markdown, LaTeX and Word, in that order. A file that
  exists has View (not Word) and Download. The PDF card also has an "open
  in new tab" button, which is today's Open. A missing file is a dashed card
  that says "not rendered yet" and "Re-render creates it".
- The Re-render form is today's render form without Output format. Render
  writes every format, showing a progress pill per format.
- The viewer: Markdown with its images inline; LaTeX source with
  display and inline maths rendered; PDF with page and zoom controls.
  Each has Download and Close.
- The Markdown viewer also renders the draft's `math.md` ASCII spans
  as equations (owner, 2026-12-11), though the rendered file keeps them as
  code spans.

## Global Constraints

- Never add a citekey to a fixture, test or doc. Use the sample project's
  drafts that already exist: `content/drafts/dt-overview/survey.md` and
  `content/drafts/twin-basics/ch-staleness.md` (`tests/webapp/authored.py`).
- Comments and docstrings only for a critical constraint, and none in tests
  (house style).
- The CSP in `chitragupta/webapp/_middleware.py` does not change.
- `frontend/src/api/generated/` is generated: change the Python type, then
  run `python -m scripts.gen_schemas` and `node scripts/gen-api.mjs`, from
  `frontend/`.
- Every new dependency is pinned to an exact version (as
  `frontend/package.json` already does).
- Call the browser app "the webapp".
- In a `.claude/worktrees` checkout, copy `config.toml.example` to
  `config.toml` before running pytest.
- Version: this is one issue, so one MINOR bump, on its single PR.

## Review Focus

1. **A draft that was never rendered** (no folder under
   `content/rendered/`). Expect four dashed cards, no status line about
   staleness ("Not rendered yet."), and no error. Pinned in Task 1 and
   Task 5.
2. **PDF fails while the others succeed** (no LuaLaTeX). Expect the md,
   tex and docx pills to show success, the pdf pill to show the refusal's
   text, and the cards to refresh. Pinned in Task 4.
3. **Fragment or Omit solutions ticked.** The core refuses `omit_solutions`
   unless `fragment` is set and the format is tex. Expect those options,
   plus Index terms, to be sent with the tex render only, and the form to
   say so. Pinned in Task 4.
4. **The draft and its output saved in the same second.** Compare
   `st_mtime_ns`. An output whose mtime equals the draft's is not stale.
   Pinned in Task 1.
5. **A rendered Markdown image that is a `.jpg` or `.svg`.**
   `GET /api/output` serves only `.png` as an image today, so the viewer
   would get `application/octet-stream` and show a broken image. Expect
   the image to show. Pinned in Task 1.

---

### Task 1: `GET /api/draft/rendered`

**Files:**

- Create: `chitragupta/webapp/_routes/render_files.py`
- Create: `chitragupta/webapp/_routes/_mtime.py`, holding
  `review_files._modified`
  moved here as `iso_modified(paths: list[Path]) -> str | None`.
  `review_files.py` imports it from here.
- Modify: `chitragupta/webapp/_routes/__init__.py`, to register
  `render_files.add(app)`
- Modify: `chitragupta/webapp/_routes/output_files.py`, adding `.jpg`/`.jpeg`
  (`image/jpeg`) and `.svg` (`image/svg+xml`) to `MEDIA`
- Modify: `chitragupta/webapp/api_shapes.py`, adding `"api/rendered-files":
  RenderedFiles`
- Modify: `tests/feature-parity/_parity_exclusions.py`, adding
  `("GET", "/api/draft/rendered"): Only("SUPPORT", "a draft's rendered files and
  whether they are older than the draft, which a terminal shows with ls -l")`
- Generated: `assets/schemas/api/rendered-files.json` (run `python -m
  scripts.gen_schemas`)
- Test: `tests/webapp/test_webapp_render_files.py`, plus one case in
  the output-route tests for `.svg`/`.jpg`

**Interfaces:**

- Produces:

  ```python
  FORMATS = ("pdf", "md", "tex", "docx")

  class RenderedFile(TypedDict):
      format: str            # one of FORMATS
      path: str | None       # project-relative, as GET /api/output takes it
      size: int | None       # bytes
      modified: str | None   # ISO 8601 UTC, "...Z"
      stale: bool            # exists and st_mtime_ns < the draft's

  class RenderedFiles(TypedDict):
      draft: str
      folder: str            # project-relative rendered folder
      draft_modified: str    # ISO 8601 UTC
      files: list[RenderedFile]   # always four, in FORMATS order
      stale: bool            # any file stale
  ```

  Route: `GET /api/draft/rendered?draft=<project-relative draft path>`,
  refused/confined exactly like `review_files.review_files` (`DRAFTS`,
  `NotFound` for a
  missing draft), run through `_executor.call`.
- Folder: `config.mirrored_dir(path, config.DRAFTS_DIR, config.RENDERED_DIR) or
  config.RENDERED_DIR`,
  the rule `render_output._paths._output_dir` applies. Each file is `folder /
  f"{stem}.{fmt}"`.

- [ ] **Step 1: Write the failing tests** in
      `tests/webapp/test_webapp_render_files.py`, using the `project`/`client`
      fixtures and `HEADERS`, `SURVEY` and `UNIT_DRAFT` from
      `tests.webapp.authored`:
  - `test_the_four_formats_in_order_with_paths_that_exist_or_none`:
    `[f["format"] for f in files] == ["pdf", "md", "tex", "docx"]`. For each
    file, `path` is `content/rendered/dt-overview/survey.<fmt>` when that file
    exists in the sample project and `None` otherwise, and when `path` is `None`
    so are `size` and `modified`.
  - `test_an_output_older_than_the_draft_is_stale`: `os.utime` sets
    `survey.md`'s rendered copy to the draft's `st_mtime_ns - 1_000_000_000`.
    That file is then `stale is True`, and so is the top-level `stale`.
  - `test_an_output_as_new_as_the_draft_is_not_stale`: give every existing
    output the draft's exact `st_mtime_ns`; then all `stale is False`.
  - `test_a_draft_never_rendered_has_four_missing_files_and_is_not_stale`:
    `UNIT_DRAFT` (create no folder); every `path is None`, `stale is False`.
  - `test_a_draft_outside_the_drafts_folder_is_refused`: parametrized like
    `test_webapp_review_files.py`'s test of the same name.
  - `test_a_missing_draft_is_not_found`: 404.
  - In the output-route tests: a `.svg` and a `.jpg` under `content/rendered/`
    come back with `image/svg+xml` and `image/jpeg`.
- [ ] **Step 2: Run them and see them fail.** Command: `uv run pytest
      tests/webapp/test_webapp_render_files.py -q`. Expected: they fail with 404
      for the route.
- [ ] **Step 3: Implement** `render_files.py` (`_files(draft: str) ->
      RenderedFiles`, `rendered_files(request, draft)`, `add(app)`),
      `_mtime.py`, and the `MEDIA`, `api_shapes`, parity and `__init__` edits.
      Then run `uv run python -m scripts.gen_schemas`.
- [ ] **Step 4: Run them and see them pass.** Command: `uv run pytest
      tests/webapp/test_webapp_render_files.py
      tests/webapp/test_webapp_review_files.py tests/test_schemas_current.py
      tests/feature-parity -q`. Expected: all pass.
- [ ] **Step 5: Commit.** Message: `Add GET /api/draft/rendered: a draft's
      rendered files and which are older than it`

### Task 2: `GET /api/draft/rendered/markdown`, with `math.md` applied

**Files:**

- Create: `chitragupta/core/draft/rendered_markdown.py`
- Modify: `chitragupta/webapp/_routes/render_files.py`, to add the route
- Modify: `chitragupta/webapp/api_shapes.py`, adding
  `"api/rendered-markdown": RenderedMarkdown`
- Modify: `tests/feature-parity/_parity_exclusions.py`, adding
  `("GET", "/api/draft/rendered/markdown"): Only("SUPPORT", "a draft's rendered
  Markdown with its math.md spans as equations, for the webapp's viewer")`
- Generated: `assets/schemas/api/rendered-markdown.json`
- Test: `tests/core/draft/test_rendered_markdown.py`, plus cases in
  `tests/webapp/test_webapp_render_files.py`

**Interfaces:**

- Consumes: Task 1's folder rule and `RenderedFile.path`.
- Produces:
  - Core: `with_math(draft: Path, text: str) -> str`, which returns
    `render_output._math.substitute(text,
    render_output._math.load_mapping(draft))`.
    It lives in core, so the webapp never imports a private render module,
    and it reuses the substitution `pdf` and `tex` renders use, fences
    excepted, so the browser never re-implements it.
  - Route: `GET /api/draft/rendered/markdown?draft=<draft path>` returns
    `RenderedMarkdown(TypedDict): path: str; text: str`. `text` is the
    rendered `<stem>.md` with `with_math` applied. If no rendered `.md`
    exists, the route raises `NotFound`. It is refused and confined like
    Task 1's route.

- [ ] **Step 1: Write the failing tests:**
  - `test_a_mapped_span_becomes_dollar_math`: with a `math.md` row
    `` `k = 4` `` → `` `k = 4` `` written to a temp draft's mapping path
    (`_math.mapping_path`), `with_math` turns the text
    ``set `k = 4` now`` into `set $k = 4$ now`.
  - `test_an_unmapped_span_and_a_fence_stay`: a backtick span with no row,
    and a mapped key inside a fenced block, come back unchanged.
  - `test_a_draft_with_no_math_md_returns_the_text_unchanged`.
  - Route: for `SURVEY`, `text` equals the rendered `survey.md` on disk
    when the draft has no `math.md`. With a `math.md` row added, the mapped
    span reads as `$...$`. With the rendered `.md` deleted, the route
    returns 404.
- [ ] **Step 2: Run them and see them fail.** Command:
  `uv run pytest tests/core/draft/test_rendered_markdown.py
  tests/webapp/test_webapp_render_files.py -q`.
- [ ] **Step 3: Implement** the core function, the route, the shape and
  the parity row, then run `uv run python -m scripts.gen_schemas`.
- [ ] **Step 4: Run them, and the schema and parity tests, and see them
  pass.**
- [ ] **Step 5: Commit.** Message:
  `Serve a draft's rendered Markdown with its math.md spans as equations`

### Task 3: Rendered store and the sidebar's "out of date"

**Files:**

- Create: `frontend/src/api/rendered.ts`
- Create: `frontend/src/stores/rendered.ts`
- Modify: `frontend/src/steps/marks.ts`, adding `STALE_MARK`
- Modify: `frontend/src/workspace/catalogue.ts`: `markOf(found, entry,
  staleRender = false)`, a
  `"render"` member of `StepView`, and the render step's view set to `"render"`
- Modify: `frontend/src/workspace/StepMenu.vue` and `StepsSide.vue`: a
  `staleRender: boolean` prop
  passed through to `markOf`
- Modify: `frontend/src/screens/DraftWorkspace.vue`: `rendered.refresh(draft)`
  wherever
  `steps.refresh(draft)` is called, and `staleRender` added to `side`
- Test: `frontend/tests/rendered-store.test.ts`,
  `frontend/tests/step-menu-stale.test.ts`
  (or extend the existing catalogue/step-menu test files if present)

**Interfaces:**

- Consumes: `RenderedFiles` from Task 1, generated as
  `@/api/generated/api/rendered-files` (+ `.validate.js`).
- Produces:
  - `getRendered(draft: string): Promise<RenderedFiles>`
    (`getPayload(at("/api/draft/rendered", { draft }), validate)`, as
    `reviewFiles.ts` does)
  - `useRenderedStore()` with `drafts: Record<string, RenderedLoad>` where
    `RenderedLoad = { state: "loading" | "ready" | "error" | "offline"; files:
    RenderedFiles | null; problem: string | null }`,
    and `refresh(draft: string): Promise<void>` deduplicating in-flight loads
    like `useStepsStore`
  - `STALE_MARK: Mark = { icon: "!", words: "out of date" }`
  - `markOf(found: Step, entry: StepsEntry | null, staleRender?: boolean): Mark
    | null`: returns `STALE_MARK` when `found.id === "render" && staleRender`,
    otherwise behaves as it does today

- [ ] **Step 1: Write the failing tests:**
  - `markOf(stepOf("render")!, entry, true)` equals `STALE_MARK`.
  - `markOf(stepOf("render")!, entry, false)` equals today's mark from `entry`.
  - `markOf(stepOf("content")!, entry, true)` is not `STALE_MARK`.
  - The store: `refresh` called twice at once fetches once; a refusal gives
    `state: "error"` and keeps the previous `files`.
  - `StepMenu` with `staleRender` shows the text "out of date" on the Render
    row, and does not show it without the prop.
- [ ] **Step 2: Run them and see them fail.** Command: `cd frontend && npx
      vitest run tests/rendered-store.test.ts tests/step-menu-stale.test.ts`.
      Expected: they fail.
- [ ] **Step 3: Implement** the files listed above. Until Task 5 lands,
      `StepView.vue` renders `RunsView` for `step.view === 'render'` too (add
      `'render'` to its `v-else-if` condition), so the step keeps working at
      this commit.
- [ ] **Step 4: Run them, then the suite.** Command: `cd frontend && npx vitest
      run && npm run typecheck`. Expected: all pass.
- [ ] **Step 5: Commit.** Message: `Keep a draft's rendered files in a store and
      mark Render out of date in the steps`

### Task 4: Render every format from one form

**Files:**

- Create: `frontend/src/outputs/renderAll.ts`
- Create: `frontend/src/outputs/RenderForm.vue`
- Test: `frontend/tests/render-all.test.ts`,
  `frontend/tests/render-form.test.ts`

**Interfaces:**

- Consumes: the field machinery `RunsView.vue` uses. That is
  `specFor`, `fieldsOf`, `shownFields`, `startOf`, `blank`, `toQuery`,
  `problemsOf` and `placed` from `@/runs/*`, `resolve("POST
  /api/draft/render")`,
  `CommandForm.vue`, and `postWrite` and `logged`.
- Produces:

  ```ts
  export const RENDER_ORDER = ["md", "tex", "pdf", "docx"] as const;
  export type RenderFormat = (typeof RENDER_ORDER)[number];
  export type Pill = { format: RenderFormat; state: "waiting" | "running" | "done" | "failed"; problem?: string };
  export const TEX_ONLY = ["fragment", "index_terms", "omit_solutions"] as const;
  export function bodyFor(format: RenderFormat, body: Record<string, unknown>): Record<string, unknown>;
  export async function renderAll(
    body: Record<string, unknown>,
    post: (format: RenderFormat, body: Record<string, unknown>) => Promise<unknown>,
    onPill: (pills: readonly Pill[]) => void,
  ): Promise<readonly Pill[]>;
  ```

  `bodyFor` sets `output_format` and drops every `TEX_ONLY` key unless the
  format is `"tex"`. `renderAll` posts in `RENDER_ORDER`, one at a time. It
  never stops at a failure: a failed format records `loadProblem(error)`
  text and the next one runs.
  `RenderForm.vue` props `{ draft: string }`, emits `rendered: [pills: readonly
  Pill[]]`
  and `cancel: []`. It shows the fields minus `output_format`, a line
  "Fragment, Index terms and Omit solutions apply to the LaTeX file only.",
  the buttons **Render** and **Cancel**, and the pills, labelled
  `md`/`tex`/`pdf`/`docx`, each with its state in words for screen readers.

- [ ] **Step 1: Write the failing tests:**
  - `bodyFor("pdf", { input_path: "x", fragment: true, omit_solutions: true,
    margin: "1in" })` equals `{ input_path: "x", margin: "1in", output_format:
    "pdf" }`.
  - `bodyFor("tex", same)` keeps `fragment` and `omit_solutions`.
  - `renderAll` with a `post` that rejects for `"pdf"`: returns pills `done,
    done, failed, done`, in `RENDER_ORDER`, with the pdf problem set. `post` was
    called four times in order. `onPill` saw a `running` state for each format.
  - `RenderForm` has no Output format field. Submitting calls `postWrite` four
    times with `output_format` `md`, `tex`, `pdf`, `docx`, then emits
    `rendered`. Cancel emits `cancel`.
- [ ] **Step 2: Run them and see them fail.** Command: `cd frontend && npx
      vitest run tests/render-all.test.ts tests/render-form.test.ts`. Expected:
      they fail.
- [ ] **Step 3: Implement** `renderAll.ts` and `RenderForm.vue`. Each post goes
      through `logged("draft render", postWrite(view, bodyFor(...)))`, so each
      run shows in the Console as today. A 422 on a field is placed in the form
      the way `RunsView.refused` does it.
- [ ] **Step 4: Run them and see them pass.** Same command, then `npm run
      typecheck`.
- [ ] **Step 5: Commit.** Message: `Render every format from one Re-render form`

### Task 5: The Render panel: status line, cards, Re-render

**Files:**

- Create: `frontend/src/outputs/RenderView.vue`
- Create: `frontend/src/outputs/stamps.ts`
- Modify: `frontend/src/workspace/StepView.vue`, which renders `RenderView` for
  `step.view === 'render'`
- Test: `frontend/tests/render-view.test.ts`

**Interfaces:**

- Consumes: `useRenderedStore` (Task 3), `RenderForm` and `Pill` (Task 4),
  and `getOutput`, `save` and `open` from `@/outputs/files`.
- Produces: `RenderView.vue` with props `{ draft: string }` and emits
  `wrote: []`. It exposes a `viewing: Ref<"pdf" | "md" | "tex" | null>`
  that Task 6 fills. `stamps.ts` has
  `clock(iso: string, now: Date): string`, giving `HH:MM` for today and
  `D Mon HH:MM` otherwise, in local time.
- Copy (exact):
  - stale: **"Draft changed since last render."** `Draft saved
    {clock(draft_modified)} · outputs from {clock(oldest stale file's modified)}
    — the files below are out of date.` and a button **"Re-render now"**
  - fresh: **"Up to date."** `Outputs rendered {clock(newest file's modified)}
    from the current draft.`
  - none: **"Not rendered yet."** `Re-render writes PDF, Markdown, LaTeX and
    Word.`
  - a missing card: `not rendered yet` / `Re-render creates it`
  - a stale card: the tag `old`
- Behaviour: **Re-render** toggles `RenderForm` below the cards, with
  `aria-expanded` set. **Re-render now** opens the form and focuses its
  first field. After `rendered`, the panel calls
  `rendered.refresh(draft)` and emits `wrote`, and the form stays open with
  its pills showing. Download uses `save`, and the PDF card's ↗ uses
  `open`, as `OutputFiles.vue` does today. Loading and refusal states say
  so in words.

- [ ] **Step 1: Write the failing tests** (mount with a Pinia store seeded with
      a `RenderedFiles`):
  - Stale seed: the text "Draft changed since last render." appears; each stale
    card has `old`; there is a button "Re-render now".
  - Fresh seed: "Up to date." appears, with no `old` anywhere.
  - All four `path: null`: "Not rendered yet.", and four cards with "not
    rendered yet" and no View or Download buttons.
  - Word card: a Download button and no View button.
  - Clicking **Re-render** shows the form, and `aria-expanded` is `"true"`;
    clicking it again hides the form.
  - The form's `rendered` triggers `refresh` and emits `wrote`.
  - `clock("2026-12-11T10:42:00Z", sameDay)` gives `HH:MM`; a date on another
    day gives the date form.
- [ ] **Step 2: Run them and see them fail.** Command: `cd frontend && npx
      vitest run tests/render-view.test.ts`.
- [ ] **Step 3: Implement** `RenderView.vue`, `stamps.ts` and the `StepView.vue`
      branch (remove the temporary `'render'` → `RunsView` from Task 3).
- [ ] **Step 4: Run them, then the suite.** Command: `cd frontend && npx vitest
      run && npm run typecheck && npm run lint`.
- [ ] **Step 5: Commit.** Message: `Open Draft › Render on its files, its render
      status and Re-render`

### Task 6: The in-page viewer: Markdown, LaTeX, PDF

**Files:**

- Create: `frontend/src/outputs/OutputViewer.vue`
- Create: `frontend/src/outputs/PdfView.vue`
- Modify: `frontend/src/document/MarkdownRead.vue`: optional prop
  `figure?: (path: string) => Promise<Blob>`, defaulting to
  `(path) => getFigure(props.draft, path)`
- Modify: `frontend/src/outputs/RenderView.vue`: View sets `viewing`; the viewer
  goes below the cards (and below the form when open)
- Modify: `frontend/package.json` and lockfile: add `pdfjs-dist` pinned
  exactly at `6.5.438` (Apache-2.0), or at a newer release at least 14
  days old
- Test: `frontend/tests/output-viewer.test.ts`,
  `frontend/tests/markdown-read-figure.test.ts`

**Interfaces:**

- Consumes: `RenderedFiles.folder`/`files` (Task 1), `viewing` (Task 5),
  `getOutput`, `MarkdownRead`, `TexRead`.
- Produces: `OutputViewer.vue` props
  `{ draft: string; folder: string; file: RenderedFile }`, emits `close: []`.
  Its header shows the file name, the kind (`Markdown`, `LaTeX · math rendered`
  or `PDF`), **Download** and **Close**.
  - md: the text from `getRenderedMarkdown(draft)` (Task 2, wrapped in
    `frontend/src/api/rendered.ts` beside `getRendered`), shown in
    `MarkdownRead` with
    a `figure` loader that calls `getOutput(folder + "/" + path)`, and
    `:unknown="[]"`. What the file holds, from `render_output.render`'s md
    path: `$...$` and `$$...$$` pass through unchanged, and `MarkdownRead`
    turns them into KaTeX MathML. Math kept as an ASCII backtick span via
    `math.md` stays a code span in the file, because the md path gets an
    empty mapping. Task 2's route turns it into `$...$` before the viewer
    sees it.
    Local images are copied beside the file (`_copy_local_images`), so a
    relative `figures/x.png` resolves against `folder`. A TikZ figure's
    `<!-- figure: -->` marker became its ASCII twin in a code fence, which
    shows as `<pre>`. Citations are already numbered.
  - tex: `TexRead` with `:unknown="[]"`, and its `edit` event ignored.
  - pdf: `PdfView` props `{ blob: Blob }`. It has page ◀ n / N ▶, zoom
    − / % / + and fit width, and draws one page at a time to a `<canvas>`
    with `pdfjs-dist` 6.5.438. To keep the CSP as it is:
    - `GlobalWorkerOptions.workerSrc` is the bundled worker
      (`pdfjs-dist/build/pdf.worker.min.mjs?url`). It is served from
      `'self'`; a cross-origin worker would get a `blob:` wrapper, which
      the CSP refuses.
    - `getDocument({ data: new Uint8Array(await blob.arrayBuffer()), ... })`:
      the bytes come from `getOutput`, which sends the token, so pdf.js never
      fetches the PDF itself.
    - `useWasm: false`, because `script-src` has no `'wasm-unsafe-eval'`.
      JPEG 2000 and JBIG2 images then decode with pdf.js's
      `*_nowasm_fallback.js` modules.
    - `wasmUrl`, `cMapUrl`, `standardFontDataUrl` and `iccUrl` point at
      `/pdfjs/wasm/`, `/pdfjs/cmaps/`, `/pdfjs/standard_fonts/` and
      `/pdfjs/iccs/`. The build copies those four folders from
      `node_modules/pdfjs-dist` into the static assets, so every fetch
      stays on `'self'`.
    - `disableFontFace` stays `false`. Embedded fonts then load through
      `document.fonts.add(new FontFace(...))`, which no CSP directive
      governs. Its fallback writes a `<style>` element with no nonce,
      which the CSP refuses.
    - There is no text layer and no annotation layer, so no inline
      styles. The module is loaded with `import()` the first time a
      PDF is viewed, so no other screen pays for it (474 KB, plus a
      1.27 MB worker).

- [ ] **Step 1: Write the failing tests:**
  - `MarkdownRead` with a `figure` prop calls it with the image path from
    `![x](figures/a.png)` and not `getFigure`.
  - `OutputViewer` for md mounts `MarkdownRead`, and its figure loader asks for
    `content/rendered/dt-overview/figures/a.png`. With text holding
    `$$s = t_r - t_w$$`, `$B$`, `![x](figures/a.jpg)` and a fenced ASCII
    block, the viewer shows a `math[display="block"]`, an inline `math`, an
    `img` whose `src` starts with `data:image/jpeg`, and a `pre`.
  - For tex it mounts `TexRead`, and a `$x^2$` in the text produces a `.katex`
    element (as the existing TexRead tests check).
  - For pdf it mounts `PdfView`; with `pdfjs-dist` mocked, ▶ moves from page 1
    to page 2 and stops at the last page, and + raises the zoom percentage.
  - Close emits `close`.
  - `PdfView` calls `getDocument` with `useWasm: false`, `data` set, no
    `url`, and every `*Url` option starting with `/pdfjs/`.
- [ ] **Step 2: Run them and see them fail.** Command: `cd frontend && npx
      vitest run tests/output-viewer.test.ts
      tests/markdown-read-figure.test.ts`.
- [ ] **Step 3: Implement** the files and the `pdfjs-dist` dependency (`npm
      install --save-exact pdfjs-dist@<version>`).
- [ ] **Step 4: Run them, then the suite and build.** Command: `cd frontend &&
      npx vitest run && npm run typecheck && npm run lint && npm run build`.
      Expected: all pass, and the build emits the pdf.js worker as an asset.
- [ ] **Step 5: Commit.** Message: `View a rendered Markdown, LaTeX or PDF file
      inside the Render panel`

### Task 7: End to end, docs, release

**Files:**

- Modify: `frontend/e2e/outputs.test.ts`: the render case uses the new panel
- Modify: `frontend/e2e/docs-screenshots.test.ts`: the render shot shows the
  stale status, the cards and the PDF in the viewer
- Modify: `docs/web/WRITING-A-DRAFT.md` (item 3 and the figure's alt text), and
  regenerate `docs/images/web/render-desktop.png`
- Modify: the version (MINOR) and changelog, per DEVELOPER-AGENTS.md's release
  rules

- [ ] **Step 1: Update the e2e render case.** It opens `?step=render`; asserts
      the status line; `touch`es the draft (via `app.project` and `utimesSync`)
      and reloads to see "Draft changed since last render." and the sidebar's
      "out of date"; clicks Re-render, then Render; waits for four pills that
      are each done or failed; and asserts at least the md card's View opens a
      viewer. If `survey.pdf` exists, its View draws a `<canvas>`.
      `app.problems` is `[]`, which proves no CSP refusal.
- [ ] **Step 2: Run the e2e and see it pass.** Command: `cd frontend && npm run
      e2e -- outputs.test.ts`. Expected: pass on Chrome. Firefox follows the
      existing `skipIf` rules.
- [ ] **Step 3: Update the screenshot case and the docs page; regenerate the
      screenshot.** Command: `cd frontend && npm run e2e --
      docs-screenshots.test.ts -t "Render"`.
- [ ] **Step 4: Run the full local checks.** Command: `bash
      scripts/check_local.sh` (DEVELOPER-AGENTS.md, "Before claiming a task
      complete"). Expected: green.
- [ ] **Step 5: Commit, bump MINOR, push and open the PR.** Link this plan and
      the issue from the PR. When it merges, change this file's Status line to
      name the PR.
