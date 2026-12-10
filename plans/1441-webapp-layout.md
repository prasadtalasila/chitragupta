# Webapp layout: Continue tree, dossier and review pages, pane collapse

Status: **plan, not started.** Written 2026-12-09 for #1441. All four decisions
confirmed by the owner on 2026-12-10.

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Build the owner's 2026-12-09 layout choices in the webapp: a single
Continue tree, a dossier page, a review page, visible pane collapse, a corpus
button in the search bar, a capped Collection filter, linked breadcrumbs and a
top bar without the project folder name.

**Architecture:** Two new read routes (a dossier's file list, a draft's review
reports) and one widened read (any dossier file, saves still limited to four).
Two new screens, `dossier` and `review`, reuse `ScreenLayout` with a new `files`
side pane. Everything else is a change inside an existing component.

**Tech Stack:** FastAPI routes in `chitragupta/webapp/_routes/`, schemas via
`scripts/gen_schemas.py` → `assets/schemas/` → `frontend/scripts/gen-api.mjs`;
Vue 3 + shadcn-vue + Pinia in `frontend/src/`; vitest (`frontend/tests/`,
`frontend/e2e/`), pytest (`tests/webapp/`).

**Spec:** the selected wireframes on branch `issue-assets/webapp-layout`,
`wireframes/selected/layout-1209/01…05-*.png` and
`wireframes/proposals/corpus-button-1209.png` option A, source
`wireframes/src/proposals-layout-2026-12-09.html` (boards `SC`, `SN`, `SD`,
`SR`, `SH`, `SB`).

**Written for:** whoever builds this, in one branch and one PR. **Assumed:**
`DEVELOPER-AGENTS.md` and `docs/CODE-STANDARDS.md` are read; the worktree has
`config.toml` copied from `config.toml.example`. **Not covered here:** the
approval-policy gaps found in the 2026-12-09 `security.jsonl` (combined `ls`
flags, `ls -R` inside `content/` answered `read_outside`, harmless `2>&1 | head`
trailers, `AskUserQuestion` as an unknown tool). They are a separate issue.

## Decisions

1. **Review reports are read-only.** Every `review` run rewrites its `.md` and
   `.json`, so an edit would be lost silently. The review page shows the report
   and the agent can act on it; it offers no Edit.
2. **Pipeline-written dossier files are read-only.** The save route accepts only
   `scope.md`, `outline.md`, `sections.md`, `steering.md` (`dossier_file.py`,
   `Name`). `evidence.md`, `rejected.md`, `retrieval.md`, `revisions.md` and
   `README.md` open read-only.
3. **No per-file counts in v1** (the wireframe's "Kept evidence · 41"): the left
   panel shows a fixed one-line description per file. **No status chips on
   review rows in v1** ("3 open", "2 weak"); a row shows the report's age or
   "not run".
4. **URL scheme B** (owner, 2026-12-10). The draft key is the dossier list's
   `name` (the dossier's path under `content/dossiers/`, e.g.
   `dt-overview/survey`); the view follows `/-/`: `/#/drafts/<key>`,
   `/#/drafts/<key>/-/dossier/<file>`, `/#/drafts/<key>/-/reviews/<kind>`. The
   page maps key → draft path through the dossier list it already loads, so it
   never composes a domain path. Old `/#/draft/content/drafts/…` links redirect.
   Books keep `/#/book/<book>`.

## Global Constraints

- One branch, one PR; every commit on it is a PATCH; the single MINOR bump and
  release go on the last commit (owner rule). Current version 9.6.2.
- No AI co-author trailers in commits or the PR.
- Comments and docstrings only for critical constraints; none in tests.
- Call the browser app "the webapp".
- New disabled actions never show issue or PR numbers.
- Below 900px a screen is one pane at a time behind bottom tabs; touch targets
  44px.
- Shortcuts follow the existing Ctrl+Shift+digit scheme; Ctrl+B, Ctrl+J and
  Ctrl+Shift+C are taken by browsers.

## Review Focus

- A draft key with spaces or non-ASCII characters, or a topic folder named
  `dossier` or `-`, must round-trip through `/drafts/<key>/-/…` unchanged.
- A dossier file changed on disk while open in Edit must show the existing "This
  file changed on disk…" refusal, not overwrite it.
- A draft with no review folder at all must show every kind as "not run", not an
  error.
- An approval card arriving while the Agent pane is collapsed must reopen it; a
  card must never wait unseen.
- A Collection name longer than the results column, at 1024px, must not cross
  into the paper half.

---

### Task 1: Top bar without the project folder name

**Files:**

- Modify: `frontend/src/shell/TopBar.vue` (the `connection.project` span)
- Test: `frontend/tests/topbar.test.ts`

- [ ] **Step 1: Write the failing tests**
      `"shows the name once, then the version"` (header text matches
      `/^chitragupta\s*v\d/`, project name absent) and
      `"keeps the folder name in the home link's title"` (`title` equals
      `Home · <project>`), at the wide and narrow tiers.
- [ ] **Step 2:** `cd frontend && npx vitest run tests/topbar.test.ts`; expect
      FAIL.
- [ ] **Step 3:** delete the span; add `:title="`Home · ${connection.project}`"`
      to the home `RouterLink`.
- [ ] **Step 4:** rerun; expect PASS.
- [ ] **Step 5:** commit "Drop the project folder name from the top bar".

### Task 2: Every breadcrumb but the last is a link

**Files:**

- Modify: `frontend/src/shell/BreadcrumbNav.vue:31-55`,
  `frontend/src/landing/ContinueList.vue`, `frontend/src/landing/DraftTree.vue`
- Test: `frontend/tests/breadcrumb.test.ts`, `frontend/tests/landing.test.ts`

**Interfaces:**

- Produces: Home reads `?genre=<genre id>` and opens that genre's group,
  collapsing the others; `DraftTree` prop `open?: string`.

- [ ] **Step 1: Write the failing tests**: on the corpus screen the crumbs are
      `Home→/`, `Corpus→/corpus/ledger`, group `Papers→/corpus/ledger`,
      `Topics→/corpus/topics/table`, last crumb no link; on a draft, genre crumb
      → `{ path: "/", query: { genre: entry.genre } }`; on `/?genre=survey` the
      landing tree has only the Survey group expanded.
- [ ] **Step 2:** run both files; expect FAIL.
- [ ] **Step 3:** give each crumb a `to` (a group's target is its first view in
      `CORPUS_VIEWS`); pass `route.query.genre` to `DraftTree` as `open`.
- [ ] **Step 4:** rerun; expect PASS.
- [ ] **Step 5:** commit "Make every breadcrumb but the last a link".

### Task 2b: URL scheme B for the draft screen

**Files:**

- Create: `frontend/src/lib/draftUrls.ts`
- Modify: `frontend/src/router.ts`, `frontend/src/screens/DraftWorkspace.vue`,
  every place that builds a draft link today (`agent/AgentGrant.vue`,
  `outline/OutlinePane.vue`, `steps/ConfirmBind.vue`, `outline/useOutline.ts`,
  `shell/BreadcrumbNav.vue`, `landing/DraftTree.vue`)
- Test: create `frontend/tests/draft-urls.test.ts`; update the e2e tests that
  open `/#/draft/…`

**Interfaces:**

- Produces:
  `draftUrl(key: string, view?: "dossier" | "reviews", item?: string): string`;
  `keyOf(draftPath: string, entries: DossierEntry[]): string | null`;
  `draftOf(key: string, entries: DossierEntry[]): string | null`; routes
  `drafts` (`/drafts/:key(.*)`), `dossier`
  (`/drafts/:key(.*)/-/dossier/:file?`), `reviews`
  (`/drafts/:key(.*)/-/reviews/:kind?`), the two specific ones registered first.
  `/draft/:draft(.*)` stays only as a redirect.

- [ ] **Step 1: Write the failing tests**: `draftUrl("dt-overview/survey")` is
      `/drafts/dt-overview/survey`; with `"dossier", "evidence.md"` it is
      `/drafts/dt-overview/survey/-/dossier/evidence.md`; a key `a/dossier/b`
      and a key with a space round-trip through the router to the same key and
      view; `/#/draft/content/drafts/dt-overview/survey.md` lands on
      `/#/drafts/dt-overview/survey`; a key with no dossier lands on Home with
      the existing "is not a draft" notice; every in-app draft link uses
      `draftUrl`.
- [ ] **Step 2:** run; expect FAIL.
- [ ] **Step 3:** implement; the draft screen reads its draft path from
      `draftOf(route.params.key, landing.dossiers)`.
- [ ] **Step 4:** rerun, plus the draft e2e; expect PASS.
- [ ] **Step 5:** commit "Address drafts by their dossier key".

### Task 3: Collection filter capped to the results column

**Files:**

- Modify: `frontend/src/explorer/ExplorerSearch.vue:60-73`
- Test: `frontend/e2e/explorer.test.ts` (measured in a real browser; jsdom has
  no layout)

- [ ] **Step 1: Write the failing e2e test**
      `"the Collection select stays inside the results column"`: seed a
      collection whose display name is 200 characters; at 1440 and 1024 px,
      assert

  ```text
  select.getBoundingClientRect().right <= firstPane.getBoundingClientRect().right
  ```

- [ ] **Step 2:** `npm run e2e -- e2e/explorer.test.ts`; expect FAIL.
- [ ] **Step 3:** Status and Collection each on their own line (`basis-full`);
      Collection's label `flex min-w-0 basis-full`, select
      `min-w-0 w-full truncate` with `:title` set to the chosen option's
      display.
- [ ] **Step 4:** rerun; expect PASS.
- [ ] **Step 5:** commit "Keep the Collection filter inside the results column".

### Task 4: Corpus button inside the search bar (option A)

**Files:**

- Modify: `frontend/src/shell/SearchBox.vue`,
  `frontend/src/landing/PaperSearch.vue`
- Create: `frontend/src/search/CorpusButton.vue`
- Test: `frontend/tests/search-box.test.ts`, `frontend/tests/landing.test.ts`

**Interfaces:**

- Produces: `<CorpusButton :query="string" :compact="boolean" />`, a
  `RouterLink` named "Open the corpus"; target
  `{ name: "search", query: { q } }` when `query.trim()` is non-empty, else
  `/corpus/ledger`.

- [ ] **Step 1: Write the failing tests**: wide tier shows the label "Corpus";
      medium and narrow show the icon only with the same accessible name; empty
      and whitespace-only query → `/corpus/ledger`; `"step size"` →
      `/corpus/search?q=step%20size`; it follows the input in tab order; the
      Ctrl K hint moves left of it; Home's "Find a paper" form has the same
      button.
- [ ] **Step 2:** run; expect FAIL.
- [ ] **Step 3:** build `CorpusButton` (lucide `Library` icon) and place it
      inside both fields' right end.
- [ ] **Step 4:** rerun; expect PASS.
- [ ] **Step 5:** commit "Put a Corpus button inside the search bar".

### Task 5: Collapse buttons, labelled strips and shortcuts for the side panes

**Files:**

- Create: `frontend/src/shell/PaneCollapse.vue`
- Modify: `frontend/src/shell/PaneStrip.vue`, `frontend/src/keys/shortcuts.ts`,
  `frontend/src/agent/AgentHeader.vue`, the header of each left pane (draft
  steps rail, results list, corpus menu `corpus/CorpusMenu.vue`, book subway),
  `frontend/src/stores/agent.ts`
- Test: `frontend/tests/layout.test.ts`, `frontend/tests/shortcuts.test.ts`,
  create `frontend/tests/pane-collapse.test.ts`

**Interfaces:**

- Consumes: `layout.setCollapsed(pane: SidePane, collapsed: boolean)`,
  `layout.collapsed`, `shell.corpusDrawerOpen`.
- Produces: `<PaneCollapse :pane="SidePane" />`, labelled "Hide the {name}";
  shortcut actions `toggle-side` (Ctrl+Shift+8, `Digit8`) and `toggle-agent`
  (Ctrl+Shift+9, `Digit9`).

- [ ] **Step 1: Write the failing tests**: clicking « in a left pane's header
      sets `collapsed[side]`; » in the Agent header sets `collapsed.agent`; the
      strip shows the pane's name vertically and its button reopens it;
      Ctrl+Shift+8 toggles the side pane at the wide tier and opens the drawer
      at the medium tier; Ctrl+Shift+9 toggles the Agent; both do nothing below
      900px; with the Agent collapsed, `agent.waiting` turning true sets
      `collapsed.agent` false; the shortcut dialog lists both keys.
- [ ] **Step 2:** run the three files; expect FAIL.
- [ ] **Step 3:** add `PaneCollapse` to each header (left panes: right end;
      Agent: left end); add a `writing-mode: vertical-rl` label to `PaneStrip`;
      register the two shortcuts; add a watcher on `waiting`.
- [ ] **Step 4:** rerun; expect PASS.
- [ ] **Step 5:** commit "Show a collapse button on every side pane".

### Task 6: Read routes for a dossier's files

**Files:**

- Modify: `chitragupta/webapp/_routes/dossier_file.py`,
  `chitragupta/webapp/_routes/__init__.py`, `chitragupta/webapp/api_shapes.py`
- Regenerate: `assets/schemas/api/dossier-file.schema.json`, new
  `assets/schemas/api/dossier-files.schema.json`
- Test: `tests/webapp/test_webapp_dossier_file.py`

**Interfaces:**

- Produces: `GET /api/draft/dossier/files?draft=<path>` →
  `DossierFiles{draft: str, dossier: str, files: list[DossierFileEntry]}`,
  `DossierFileEntry{name: str, editable: bool, modified: str}`, only names in

  ```text
  ORDER = ("scope.md", "sections.md", "outline.md", "evidence.md", "rejected.md", "retrieval.md", "steering.md", "revisions.md", "README.md")
  ```

  that exist, in that order. `GET /api/draft/dossier/file` accepts any name in
  `ORDER` and gains `editable: bool`; `POST` keeps `Name` (four names).

- [ ] **Step 1: Write the failing tests**: the list for the sample dossier holds
      its files in `ORDER` with `editable` true for exactly the four; a missing
      `outline.md` is absent from the list; `GET …/file?name=evidence.md`
      returns its text with `editable: false`; `POST` with `evidence.md` is
      refused (422); `name=../scope.md` and a file not in `ORDER` are refused; a
      draft with no dossier answers 404.
- [ ] **Step 2:** `uv run pytest tests/webapp/test_webapp_dossier_file.py -q`;
      expect FAIL.
- [ ] **Step 3:** implement with the existing `_located` confinement; register
      the route; add both shapes; run `uv run python scripts/gen_schemas.py`.
- [ ] **Step 4:** rerun; expect PASS.
- [ ] **Step 5:** commit "Serve a dossier's file list and its read-only files".

### Task 7: Read routes for a draft's review reports

**Files:**

- Create: `chitragupta/webapp/_routes/review_files.py`
- Modify: `chitragupta/webapp/_routes/__init__.py`,
  `chitragupta/webapp/api_shapes.py`
- Regenerate: `assets/schemas/api/review-files.schema.json`,
  `assets/schemas/api/review-index.schema.json`
- Test: create `tests/webapp/test_webapp_review_files.py`

**Interfaces:**

- Produces: `GET /api/review/files?draft=<path>` →
  `ReviewFiles{draft: str, folder: str, reports: list[ReviewReport]}`,
  `ReviewReport{kind: str, md: str | None, json: str | None, modified: str | None}`,
  kinds in

  ```text
  KINDS = ("agenda", "coverage", "provenance", "support", "synthesis", "uncited", "verbatim", "quotation")
  ```

  always present (both paths `None` = not run), any other kind on disk appended
  alphabetically. `GET /api/review/index` →
  `ReviewIndex{drafts: list[{draft: str, reports: int}]}` for every draft in the
  dossier list. Paths are project-relative and readable through the existing
  `GET /api/output?path=`. Folder from `core/review/_paths.report_dir`.

- [ ] **Step 1: Write the failing tests** against
      `docs/examples/sample-project`: `survey`'s reports match its files on
      disk; `quotation` for `survey` is `None`/`None`; a draft with no review
      folder returns all eight kinds not run; the index counts `survey`'s
      reports; a draft path outside `content/drafts/` is refused.
- [ ] **Step 2:** `uv run pytest tests/webapp/test_webapp_review_files.py -q`;
      expect FAIL.
- [ ] **Step 3:** implement; register both routes; regenerate schemas.
- [ ] **Step 4:** rerun; expect PASS.
- [ ] **Step 5:** commit "List a draft's review reports".

### Task 8: The dossier page

**Files:**

- Modify: `frontend/src/router.ts`, `frontend/src/shell/screens.ts`,
  `frontend/src/layout/sizes.ts`, `frontend/src/shell/PaneStrip.vue` (name),
  `frontend/src/shell/BreadcrumbNav.vue`,
  `frontend/src/workspace/DraftDocument.vue`, `frontend/src/api/dossierFile.ts`
- Create: `frontend/src/screens/DossierScreen.vue`,
  `frontend/src/dossier/DossierFiles.vue`,
  `frontend/src/dossier/descriptions.ts`
- Test: create `frontend/tests/dossier-screen.test.ts`; add a case to
  `frontend/e2e/screens.test.ts`

**Interfaces:**

- Consumes: Task 6's routes; `DraftDocument` props `draft`, `name`.
- Produces: route

  ```text
  route `dossier` from Task 2b, meta { screen: "dossier" }; :file selects the file
  ```

  `Screen` gains `"dossier"` with

  ```text
  { flex: "file", side: "files", tabs: ["files", "file", "agent"], second: "file", first: "files", middle: "file", yields: true }
  ```

  `SidePane` gains `"files"` (default 260, minimum 200); `Tab` gains `"files"`
  ("Files") and `"file"` ("File"); `DraftDocument` prop `readOnly?: boolean`
  hides Edit; `getDossierFiles(draft): Promise<DossierFiles>`.

- [ ] **Step 1: Write the failing tests**: the left pane lists the sample
      dossier's files with their descriptions and selects `scope.md` first;
      choosing `evidence.md` shows Read only, no Edit; choosing `outline.md`
      offers Edit and Save; switching file with unsaved edits asks first; crumbs
      read Home ▸ genre ▸ title ▸ Dossier, the title crumb → `draftUrl(key)`;
      below 900px the tabs are Files · File · Agent and choosing a file switches
      to File; at 1024px the files pane is a strip whose drawer covers it.
- [ ] **Step 2:** run; expect FAIL.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** rerun, plus `npm run e2e -- e2e/screens.test.ts`; expect PASS.
- [ ] **Step 5:** commit "Add the dossier page".

### Task 9: The review page

**Files:**

- Modify: `frontend/src/router.ts`, `frontend/src/shell/screens.ts`,
  `frontend/src/shell/BreadcrumbNav.vue`
- Create: `frontend/src/screens/ReviewScreen.vue`,
  `frontend/src/review/ReviewList.vue`, `frontend/src/api/reviewFiles.ts`
- Test: create `frontend/tests/review-screen.test.ts`; add a case to
  `frontend/e2e/screens.test.ts`

**Interfaces:**

- Consumes: Task 7's routes; `GET /api/output`; `document/MarkdownRead.vue`;
  Task 8's `files` side pane.
- Produces: Task 2b's route `reviews` (`:kind` selects the report); `Screen`
  `"review"` with tabs `["reviews", "report", "agent"]` (`Tab` gains `"reviews"`
  "Reviews" and `"report"` "Report"; side pane `files`, `first: "files"`);
  `getReviewFiles(draft)`, `getReviewIndex()`.

- [ ] **Step 1: Write the failing tests**: one row per kind named Agenda,
      Coverage, …, each with its age or "not run"; Agenda selected first when
      run; the report renders as Markdown with no Edit; ".json" shows the JSON
      in a `<pre>`; a not-run kind shows "Not run yet" and the command that runs
      it; crumbs end in Reviews.
- [ ] **Step 2:** run; expect FAIL.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** rerun; expect PASS.
- [ ] **Step 5:** commit "Add the review page".

### Task 10: Continue as one tree (option B)

**Files:**

- Modify: `frontend/src/landing/ContinueList.vue`,
  `frontend/src/landing/DraftTree.vue`, `frontend/src/landing/tree.ts`,
  `frontend/src/stores/landing.ts`
- Create: `frontend/src/landing/DraftActions.vue`
- Test: `frontend/tests/landing.test.ts`, `frontend/tests/landing-pure.test.ts`

**Interfaces:**

- Consumes: `landing.drafts` (`DossierEntry`), `status.drift` (`DriftEntry`,
  joined on `draft`), Task 7's `getReviewIndex()`, Task 8/9 routes.
- Produces:

  ```text
  <DraftActions :entry="DossierEntry" :drifted="boolean" :reviews="number" :mode="'chips' | 'menu' | 'sheet'" />
  ```

- [ ] **Step 1: Write the failing tests**: no Drafts/Dossiers/Reviews tabs; each
      draft appears once; the wide tier shows Draft, Dossier, Reviews chips
      linking to `draftUrl(key)`, `draftUrl(key, "dossier")`,
      `draftUrl(key, "reviews")`; a drifted dossier's chip says "drift"; zero
      reports shows "No reviews", disabled; the medium tier shows a ⋯ menu with
      the same three; the narrow tier opens a bottom sheet on tap; drift entries
      with `draft === null` do not appear in the tree and are listed under "Show
      folders without a draft (N)" with `DossierRow`; the index failing leaves
      the chips without counts rather than hiding the tree.
- [ ] **Step 2:** run; expect FAIL.
- [ ] **Step 3:** implement.
- [ ] **Step 4:** rerun; expect PASS.
- [ ] **Step 5:** commit "Show Continue as one tree with Draft, Dossier and
      Reviews".

### Task 11: Docs, screenshots, version

**Files:**

- Modify: `docs/web/DRAFT-ITERATION.md`, `docs/web/REVIEW.md`,
  `docs/web/EXPLORE.md` (only pages in the mkdocs site), the webapp help in
  `frontend/src/help/`, regenerated docs screenshots
  (`frontend/e2e/docs-screenshots.test.ts`), version files and CHANGELOG per
  `DEVELOPER-AGENTS.md`.

- [ ] **Step 1:** update the three pages and help for the dossier page, the
      review page, the Continue tree, the corpus button and pane collapse.
- [ ] **Step 2:** regenerate the screenshots; run `bash scripts/check_local.sh`;
      expect it clean.
- [ ] **Step 3:** MINOR bump 9.6.2 → 9.7.0 on this last commit; commit "Release
      the layout changes".
