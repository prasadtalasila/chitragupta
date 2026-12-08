# #1423: a draft workspace and one Corpus screen

Status: **shipped**, by
[PR #1425](https://github.com/prasadtalasila/chitragupta/pull/1425),
merged 2026-12-08 and released as 9.2.0. Design decided by the owner on
2026-12-05, 2026-12-06 and 2026-12-07, revised after Fable's design
review of 2026-12-07 (B1 to B9, then R1 to R5) and signed off by Fable
the same day. "What changed on the way" below records where the build
departs from this design. Two follow-ups were filed rather than built
here: [#1426](https://github.com/prasadtalasila/chitragupta/issues/1426)
(`\(…\)` math in Markdown drafts) and
[#1427](https://github.com/prasadtalasila/chitragupta/issues/1427)
(the Agent pane splits streaming text around a gate line).

**Written for** the agent or subagent building a slice of #1423, and
for the reviewer signing off its design and its code.
**Assumed:** the webapp as of `main` at `70124374c` (9.0.0) plus this
branch's first commit `99960a590`, the owner's decisions listed
below, and the wireframes on `issue-assets/webapp-layout`.
**Not covered here:** the CLI (unchanged) and the agent harness. The
API gains two route groups (dossier files, draft figures) and one route
keeps a field it dropped (Pick's `command`); no other route changes.

## Intent

The draft screen and the corpus screens become one shape: a left menu,
the paper panel, a console beneath both, and the Agent pane at full
height. A draft opens in Read. Its steps choose what the paper panel
shows. Output that is a file opens in the paper panel; output that is
only JSON goes to the console as plain text, under the command a
terminal would run. Every corpus and ledger command lives in one Corpus
screen. The Commands screen, the top-bar draft selector and the step
action rows go.

The selected pages are under `wireframes/selected/draft-workspace/` on
`issue-assets/webapp-layout` (boards S1 to S5 and X), and the design
boards before them in the same README. Where a board and this plan
differ, this plan holds (for example, the Sync form's options are words,
not the `--reparse` the board shows).

## The owner's decisions

1. **Draft opens in Read** in the paper panel, the steps on the left.
   Edit opens in the paper panel too; the editor overlay goes.
2. **Toolbar:** ⫼ Side by side, Read, Edit, Gate, Stamp, Hand to agent,
   in that order. Once the draft is handed to the agent, Hand to agent
   becomes a menu, "Agent writes ▾", holding Take back and Roll back….
3. **Switching:** the toolbar, double-click in Read (Edit at that
   line), **Ctrl+Shift+E**, and Side by side with scrolling kept
   together.
4. **Read preview** in the browser: markdown-it with KaTeX for
   Markdown; for `.tex`, the CodeMirror 6 source, read-only and
   highlighted, with its math drawn. No HTML or PDF rendering for Read.
   CodeMirror 6 stays the editor (md-editor-v3 was weighed and not
   taken). **Figures show as images**, through a new route.
5. **Left menu:** Guided | Advanced. Groups Prepare, Draft, Review,
   Backup, then Dossier, which shows only when one of its steps is
   ticked.
6. **Guided starts with:** Prepare (Scope, Outline); Draft (Content,
   References, Render); Review (Style, Text overlap, Report); Backup
   (Snapshot, Versions, Restore, Reviewer copy).
7. **Adding steps (Q1-B):** in Advanced, one "+ Add a step" opens a
   palette of every step, ticked or not. Ticking shows a step;
   unticking hides it, a guided one included. "Reset to guided"
   restores item 6. Guided shows the ticked steps. Ticks are kept **in
   the browser, per draft**.
8. **Console** under the left menu and the paper panel; the Agent pane
   runs to the bottom. Each entry shows the command as `chitragupta …`
   with its flags, and the result as **plain text built from the JSON**
   (the CLI's renderers are not reused: the webapp may not import the
   CLI).
9. **Outline and Pick (Q3):** Prepare › Outline and Prepare › Retrieval
   split the paper panel, the paper or the retrieved passages on the
   left and the outline on the right. There is no Draft button on the
   outline: it is the open draft's. Each Pick files into the section
   under the outline's cursor and **saves at once**. Pick's
   choose-a-draft code and tests go.
10. **Corpus screen (Q4-A)** with Topics as a group (T2): Papers (Ledger,
    Search), Topics (Table, Graph, Path, Disagreements), Maintain
    (Sync, Enrich, Discover), Health (Doctor). Registry is not on it.
11. **A paper opened from Corpus › Search** sits beside an outline. A
    draft selector in the paper's header names the draft; it starts on
    the last opened draft if there is one, and always lets the person
    choose.
12. **The top-bar draft selector goes.** The Agent pane's header names
    the draft the agent may write, by title.
13. **Options are words, never flags**, in every form ("Remove stale",
    not `--remove-stale`). Only the console's command line shows flags.
14. **The Commands screen goes.** Book commands (`draft spec`, `draft
    unit`, `draft registry`) move to the Book screen as button rows on
    its stops; every other command becomes an Advanced step.
15. **`outline.md` is editable** in the webapp like the other dossier
    files, re-checked after each save.
16. **One PR**, signed off by Fable on design and on code, CI green,
    merged only on the owner's approval.

## The design

### Layout

- **One side pane per screen stays** (`shell/screens.ts`,
  `layout/tiers.ts` `fit` are unchanged in shape). Everything that sits
  beside the main view (the outline, Edit beside Read, a topic's or a
  paper's details) is a split *inside* the flexible pane.
- `ScreenLayout` becomes an outer horizontal group of the *work column*
  and the Agent pane. The work column is a vertical stack: today's
  horizontal group (side pane, flexible pane) over the console. The
  Agent pane keeps its handle, width, collapse and full height.
- **The console** is open by default, as every board draws it. It folds
  to a 28 px bar that shows the last command, and the fold is saved
  with the layout. It opens again by its bar, by any run a person
  starts, and by **Ctrl+Shift+Backquote** (`ctrl`, `code: "Backquote"`; not Cmd,
  which switches windows on macOS). Its open height is saved like the
  pane widths.
- **Splits inside the flexible pane** need two halves of at least
  380 px each. Where they do not fit, at any tier, the split becomes two
  tabs inside the pane ("Paper | Outline", "Edit | Read", "Table |
  Details"), and ⫼ Side by side is shown disabled with the reason "Needs
  more width". Before that, at the wide tier, a side pane that has an
  icon form yields to it, as the rail does today.
- **Icon forms:** the draft's step menu keeps the rail's icon form (one
  icon per group, its steps in a sheet). The Corpus screen gets
  `yields: true` and an icon form for its menu (one icon per group).
  The reader's results list has no icon form; its split goes to tabs
  when the halves do not fit.
- **Tiers.** Wide (≥1200 px): as drawn. Medium (900 to 1199 px): the
  side pane is its icon form or a sheet, as today, and the console spans
  the work column. Narrow (<900 px): bottom tabs. The draft's tabs are
  Steps, Draft and Agent; the corpus screen's are Corpus, View and
  Agent. The console is a fold bar above the tabs.

### Console

- `stores/console.ts` keeps the session's entries: the command, the
  plain text, whether it failed, and the time. Clear and Copy act on
  them. Entries are not persisted. `role="log"`; a job's streamed lines
  update one entry, announced once when it ends, not line by line.
- **Where the command comes from** (review B1):
  - A read, a plain write and a job: the payload's `command`.
  - A tier-4 write, which goes through the existing confirmation dialog
    (Stamp, Snapshot, Restore, References, Set language and the other
    `confirm` views): `.payload.command`.
  - Pick: `webapp/_routes/picks.py` stops hiding `command` (it hides only
    `verb`, `version` and `view`, so `notes` pass too, and the console
    shows them). `Picked` gains both in `api_shapes`, and the schemas
    regenerate.
  - A refusal: no payload. The entry names the route's verb and the
    refusal's text.
  - Hand to agent, Take back and Roll back have no CLI command. Their
    entries read "webapp: …" with no `$` line.
- **Rewriting the command:** the first words `python -m
  chitragupta.<layer>` become `chitragupta <layer>`, and a trailing
  `--json` is dropped.
- **The text** (`console/text.ts`): each of the payload's `notes` and
  `lines` (where present) as lines, then every other field but the
  envelope (`verb`, `command`, `version`) as `Label: value`. Lists of
  scalars are joined with commas; lists of objects become one indented
  line per object; nested objects indent. Labels use `labelOf`. No
  verb is special-cased.
- **What appends:** every read the webapp runs for a person (a step's
  read view, Gate, Status, Doctor, Discover); every write (Stamp,
  Snapshot, Pick, a step's write view, Sync, Enrich). A write that
  names files also opens the first in the paper panel. Background
  refreshes (the steps payload after a gate, polling) do not append.

### Draft workspace (`#/draft/<draft>?step=&mode=&section=`)

- `screens/DraftWorkspace.vue` replaces `DraftStepsScreen.vue`. The
  side pane is the step menu (`<nav>`, the open step `aria-current`);
  the flexible pane is the step's view. `step` defaults to `content`,
  `mode` to `read`. Opening a workspace sets `chitragupta.lastDraft`.
- **States kept from today:** a document with no dossier redirects
  Home with its notice (a dossier is created from Home's New draft, as
  today); `!entry.known` shows its reason; loading, error and offline
  as today.
- **Old links:** `?step=scope|evidence|outline|draft|check|output` map
  to `scope`, `retrieval`, `outline`, `content`, `report` and `render`.
  A step a URL names is shown even when it is not ticked, marked "not
  in your steps" with Add.
- **Step catalogue** (`workspace/catalogue.ts`): one entry per step,
  `{ id, group, label, guided, view, runs, marks }`. `view` is one of:
  - `document`: a file in Read, Edit or Side by side. Content is the
    draft; Scope, Sections and Steering are dossier files.
  - `outline` / `retrieval`: the split of item 9.
  - `runs`: a row of buttons, one per command. A read view prints to
    the console. A write view's file opens **read-only** below the row,
    since filed reports have no save route.
  - `agenda`: Review › Report, the filed agenda with its accept and
    recheck actions (today's `AgendaList`).
  - `outputs`: Draft › Render and Backup › Reviewer copy, the rendered
    files with a format choice. Markdown and TeX show in the paper panel
    as text; a PDF shows as a link that opens the existing viewer in a
    new tab, and as a download.
- **The catalogue:**

  | Group | Steps |
  | --- | --- |
  | Prepare | Scope, Outline, Sections, Retrieval (search; evidence and its log), Skeleton, Language |
  | Draft | Content, References, Render, Evidence sidecar, Figures (`draft figures`, every `figure` command), Redline (`draft diff`), TL;DR (`draft tldr show`) |
  | Review | Style, Text overlap, Report, Style notes (`draft style-notes show`), Figure, Verbatim (Scan, Overlap, Locate…, Recheck), Coverage, Provenance, Quotation, Support, Synthesis, Uncited, Union, Digest |
  | Backup | Snapshot, Versions, Restore, Reviewer copy, Mark revision, Export |
  | Dossier | Status, Brief, Check evidence, Acronyms (suggest, apply renames), Prune, Style sample, Steering |

  A test pins that every view in `read-views.json` and
  `write-views.json` has exactly one home: a catalogue entry, a Book
  row or `ActionsBar` action, a Corpus view, Home's New draft (`draft
  dossier init`, `draft spec init`), or a named exclusion with its
  reason (`draft dossier list`, which the webapp reads for its own
  lists). No command is left without a form.
- **Marks** come from the steps payload (`StepsEntry.stages[].tasks[]`,
  ids in `core/draft/dossier/_steps_table.py`):

  | Catalogue step | Payload id |
  | --- | --- |
  | Scope | stage `scope` |
  | Language | task `scope.language` |
  | Outline | stage `outline` |
  | Retrieval | stage `evidence` |
  | Sections | task `draft.map` |
  | Content | task `draft.write` |
  | References | task `output.references` |
  | Render | task `output.render` |
  | Style | task `check.prose` |
  | Report | task `check.agenda`, else stage `check` |

  Gate and Stamp in the toolbar show `check.gate` and `output.stamp`.
  A step with no mapping shows no mark. The marks are ✓ ▸ ○ – ◌ with the
  word sr-only beside a ✓.
- **Ticks:** `chitragupta.steps.<draft>` in localStorage holds the
  ticked ids; absent, it means item 6. Reads and writes go through
  `lib/storage` and survive a throwing storage.

### Toolbar and the agent's grant

- `workspace/DraftToolbar.vue`, `role="toolbar"` with `lib/roving`, on
  `document` views of the draft. It holds:
  - the mode switch;
  - Gate, a read whose failure also marks the unknown citekeys in Read;
  - Stamp, a tier-4 write through the confirmation dialog;
  - Hand to agent, or "Agent writes ▾" with Take back and Roll back….
    Roll back opens today's `RollbackDialog`.
- **On draft B while the agent writes draft A,** the toolbar shows Hand
  to agent, with the note "The agent writes A". Choosing it moves the
  grant to B after a confirmation naming both.
- **The Agent pane's header** shows "Writes: `DraftName`" with the
  gate's mark (pass, fail or unchecked, sr text as today) and links to
  that draft. With no grant it shows "Reads only". The selector's
  `scopeNotice` alert moves under this header. Take back and Roll back
  are on the bound draft's toolbar only. From Corpus, Home or Book, the
  header's link goes to that draft.

### Dossier files: one new route group

- `GET /api/draft/dossier/file?draft=&name=` and its `POST` save, in
  `webapp/_routes/dossier_file.py`, built like `draft_text.py`.
- **Names:** `name` is one of the human's own files: `scope.md`,
  `outline.md`, `sections.md`, `steering.md`. Anything else is refused.
- **Confinement:** the resolved path must lie inside `DOSSIERS`
  (`webapp/_paths.py`), under that draft's dossier, and a symlink below
  the project root is refused (a project whose root sits behind a
  symlink still works).
- **Absent file:** a GET answers 404 with the action that creates it.
  For `outline.md` that is Write the outline (`draft dossier skeleton`).
  A save never creates a file.
- **Save rules:**
  - Today's `expect` fingerprint applies: a file changed on disk since
    it was read is refused.
  - A save is refused while the agent bound to the draft has a turn.
  - A pre-save snapshot is taken, keyed by `(draft, name)` in
    `app.state.saved`.
  - There is no gate on save.
- **Checking `outline.md`** (review B2, R1): after a save of
  `outline.md` the outline is re-read with `draft dossier outline`, and
  its `problems` show above the outline. The outline pane also marks
  every pick whose citekey is not in the ledger (an unfiltered ledger
  read, below), since the citation gate does not read `outline.md`.
  Such a pick is shown with "Not in the ledger" and is never offered as
  evidence.
- **Docs:** `docs/SECURITY.md` and `docs/APPROVAL-MODEL.md` say that
  the human may edit `outline.md` in the webapp as in a text editor,
  while the pick route still names a passage and never carries its
  text. `core/policy/draft_paths.py`'s note on `outline.md` gains the
  same sentence.
- **Pick against an open outline:** Pick is disabled, with the reason
  "Save or discard the outline first", while the outline has unsaved
  edits. After a Pick, an open outline with no unsaved edits reloads.
- **Registration:** the response shapes go into `webapp/api_shapes.py`,
  and the frontend types are regenerated with `scripts/gen_schemas.py`.
  The census lists the pair under `WEBAPP_ONLY`'s `EDITOR`, with a named
  proof test for each method.

### Draft figures: one new route

- `GET /api/draft/figure?draft=&path=` in `webapp/_routes/draft_figure.py`
  serves one image a draft references.
- **Confinement:** the file must lie inside the draft's own folder under
  `DRAFTS`, and a symlink below the project root is refused.
- **Types:** the suffix must be `.png`, `.jpg`, `.jpeg` or `.svg`, or
  `.txt` for a TikZ figure's ASCII twin.
- **Size:** at most 10 MB.
- **Behind the token,** like every API route.
- Read fetches each image with the token and shows it through a `data:`
  URL, which the CSP's `img-src 'self' data:` already allows. An SVG is
  shown only as an image, never inlined.
- A `.tex` figure (TikZ) shows its `.txt` twin in a `<pre>`, or the
  caption alone if there is none. A `.pdf` or `.eps` figure shows its
  caption and file name alone.
- Census: `WEBAPP_ONLY`'s `EDITOR`, with its proof test.

### Read and Edit

- `document/MarkdownRead.vue` renders with `markdown-it` (`html:
  false`, linkify off). A small in-repo plugin (`document/math.ts`)
  turns `$…$` and `$$…$$` into KaTeX with **`output: "mathml"`**: the
  page's CSP forbids inline `style` attributes, which KaTeX's HTML
  output needs, and MathML needs neither them nor KaTeX's fonts. No
  third-party markdown-it math plugin is added.
- Table alignment uses the workaround in `frontend/build/help-markdown.ts`
  (classes, not `style` attributes). A test asserts that no rendered
  Read holds a `style` attribute.
- `[@citekey]` (and `[@a; @b]`) become chips showing the key. A chip's
  title comes from `stores/ledgerTitles.ts`, one unfiltered `corpus
  ledger` list read on the first Read (the corpus store's rows are
  filtered), and falls back to the key alone. It shows on hover and on
  focus (each chip is focusable). The outline pane uses the same store
  for its ledger check. A key the
  last gate called unknown is marked. Each block carries `data-line`
  from markdown-it's source map.
- `document/TexRead.vue` is CodeMirror 6 with the `stex` legacy mode,
  read-only. Widgets draw `$…$`, `\[…\]` and `equation` environments
  with KaTeX (MathML); `\section`-level lines are styled as headings;
  `\citep` and `\citet` become the same chips. Its scroll sync uses line
  numbers.
- **Edit** is today's `DraftEditor` in the pane, not a sheet. A draft
  saves through the draft-text route and its gate; a dossier file
  through the new route. Unsaved text survives a switch to Read and
  back.
- **Side by side:** Edit left, Read right. Read shows the saved text and
  refreshes on Save; the two scroll together by `data-line` or line
  number.
- **Switching:**
  - Double-click in Read opens Edit at that block's line. Enter on a
    focused block does the same, the keyboard's way in.
  - Ctrl+Shift+E (`ctrl`, `code: "KeyE"`, like the pane shortcuts)
    toggles Read and Edit. Firefox binds it to its devtools; the
    Firefox e2e run checks that the page's handler wins.
  - Esc in Edit with nothing unsaved returns to Read.
  - The shortcuts list and Help name all three.
  - Changing the shortcut table needs the Safari hand check in the PR
    (`DEVELOPER-AGENTS.md`).
- **Dependencies:** `markdown-it` (already a devDependency, 15.0.3)
  moves to `dependencies`, and `katex` is added, pinned exactly. Both
  are MIT. They load in a lazy chunk on the first Read, so the 150 KB
  first-load budget is unchanged. Both are named in the PR's Impact
  section and in `THIRD-PARTY-NOTICES.md` if its rules ask.

### Outline and Pick

- `outline/OutlinePane.vue` shows `draft dossier outline`'s sections
  (heading, brief, claims, queries, picks) and its `problems`. With no
  `outline.md` it offers Write the outline. Clicking a section sets the
  cursor (`?section=`), and the cursor's section is the target of Pick.
- **Prepare › Outline:**
  - Left: a paper chooser (a search box using today's corpus search)
    and the chosen paper's passages (`PaperReader`), each with "Pick →
    <section>".
  - Right: the outline.
  - The ⫼ / Read / Edit of the outline file sit in the outline's header.
- **Prepare › Retrieval** (the owner's decision, 2026-12-07):
  - Left: the cursor section's queries ("Query ▾" chooses one, or types
    another) run through `draft retrieve search --unit passage`. It
    lists retrieved paragraphs best first, each with its paper, page
    and text and a one-click "Pick → <section>". Evidence (`draft
    retrieve evidence`) is a second button for the chosen paper.
  - Running a search asks for no confirmation. The read route takes
    `unit` and still refuses `log`, `y_prev` and `origin`, so its only
    writes are the two named caches.
  - "Add to <section>'s queries" shows while the Query box holds a
    query the section does not declare. It is the only confirmation:
    after it, the query goes into the section's `queries:` in
    `outline.md` through the dossier-file route, with its `expect`
    fingerprint. It is disabled while the outline has unsaved edits.
  - Right: the outline.
- **Pick** posts today's pick route at once, with the section as
  `heading`. The outline then refreshes, a toast says where the passage
  was filed, and the console logs the command. `PickPopover`'s draft and
  section steps go; Pick is one button.
- **From Corpus › Search:** the reader splits the same way. Its header
  holds a draft selector (`DraftName` titles) starting on
  `chitragupta.lastDraft` if set, else "Choose a draft". Pick is
  disabled, with the reason, until a draft and a section are chosen.

### Corpus screen (`#/corpus/<view>`)

- `screens/CorpusScreen.vue`, with `corpus/CorpusMenu.vue` as its side
  pane.
  - **Papers › Ledger:** today's explorer table with no query.
  - **Papers › Search:** today's explorer with its query. The details
    become a split inside the pane, tabs where it does not fit (Layout).
  - **The reader** (`#/paper/<citekey>`) keeps its results list as the
    side pane in place of the menu, with Home › Corpus › Search in the
    breadcrumb as the way back. The paper and the outline split the
    pane.
  - **Topics:** Table, Graph, Path and Disagreements, today's Topics
    screen split into four views. The Table | Graph switch goes; the
    details are a split on the right.
  - **Maintain:** Sync and Enrich (today's job forms) and Discover (its
    read and write views as `runs`).
  - **Health:** Doctor (its read view).
- **Redirects:**
  - `#/corpus` goes to `#/corpus/search` with the query kept.
  - `#/topics` and `#/topics/graph` go to `#/corpus/topics/table` and
    `/graph`.
  - `#/commands/doctor` goes to `#/corpus/doctor`.
  - Any other `#/commands…` goes Home.

### Book screen

The stops gain `runs` rows for the book commands that had only the
Commands screen:

- Spec: seed and align (`draft spec init` stays on Home, since it
  refuses an existing book).
- Chapters: unit contract.
- Assembly: registry build, index, check and excerpt.

`ActionsBar` stays for the Book screen, without its `top` prop.

### What goes

- **The Commands screen:** `screens/CommandsScreen.vue`,
  `commands/CommandList.vue`, `CommandView.vue`, `stores/commands.ts`,
  the `commands` screen spec, pane and tab, and every link to
  `#/commands`. The landing's "All commands" link goes, and the health
  sheet's Doctor link goes to `#/corpus/doctor`.
- **Moved, not removed:** `specs.ts`, `fields.ts`, `CommandForm.vue`,
  `FieldControl.vue`, `PayloadReport.vue` and `report*` move to
  `src/runs/` and serve the `runs` views and the Book rows.
- **The top-bar selector:** `shell/DraftSelector.vue`, `DraftChoices.vue`
  and their uses in the top bar, the menu sheet and the status bar.
- **The old draft screen:** `steps/BindBanner.vue`, `StepBody.vue`,
  `StepsRail.vue`, `StepsIcons.vue` and the draft stages of
  `actions/actions.ts`.
- **The editor sheet** and `?edit=1`. `ConfirmBind`'s Edit goes to
  `?mode=edit`, and its Read to `?mode=read`.
- **Pick's chooser:** `PickPopover`'s draft and section steps.
- **The Topics page:** `#/topics` as its own page.

## Slices

Each slice is one or more commits on `1423-draft-workspace`, built by
one fresh subagent. Each leaves typecheck, lint, unit tests at 100%
coverage, the build, size, and the Python suite and census green. The
e2e tests a slice touches are updated in that slice. At most two
subagents run at once. The order keeps every slice standing on its own
(review B9).

1. **S1 Layout and console:** the layout, the console store, text and
   component, the command rewrite, every run appending, and Pick's
   `command`. Nothing is removed yet.
2. **S2 Workspace shell, Read and Edit:**
   - `DraftWorkspace` replaces the steps screen, keeping today's rail
     and step bodies in the side pane for now (checked to wrap, and to
     pass axe, at 375 px).
   - `MarkdownRead` and `TexRead`, the modes, switching, scroll sync,
     the math plugin and the dependencies.
   - Both new route groups, landed as the slice's first commit so the
     Python suite and the census are green before the frontend work.
   - The toolbar with its agent menu, and the Agent header.
   - **Then** the top-bar selector, the banner and the editor sheet go.
3. **S3 Steps:**
   - The catalogue and its coverage test, the step menu, Guided |
     Advanced, the palette, ticks, the Dossier group and the marks.
   - The `document`, `runs`, `agenda` and `outputs` views, Verbatim,
     and the Book rows.
   - The old rail and step bodies go, except the Outline step's, which
     stays until S4.
4. **S4 Outline and Pick:** `OutlinePane`, the two splits, Pick at once,
   the reader split and its draft selector, and `PickPopover`'s chooser
   removed.
5. **S5 Corpus screen:** the menu, the views, the Topics split, the
   redirects, the Commands screen's removal and the move to `runs/`.
6. **S6 Words, docs, version:**
   - The options-as-words audit of every form.
   - The docs.
   - 9.1.0.
   - The e2e suite in Chrome and Firefox.
   - A last pass for anything nothing uses any more.

## Documentation

- **A new page,** `docs/WEBAPP.md`, in the nav, which the in-app Help
  also serves. It covers the draft workspace, the console, the Corpus
  screen and the keyboard shortcuts.
- **Approval and security:** `docs/APPROVAL-MODEL.md` (the selector's
  removal, the toolbar's menu, editing `outline.md`) and
  `docs/SECURITY.md` (the dossier-file and figure routes, `outline.md`).
- **Rollback:** `docs/DRAFT-ITERATION.md`, rolling back from the
  toolbar.
- **Architecture:** `docs/ARCHITECTURE.md`, which names the selector,
  the Commands screen and the route modules.
- **Topics:** `docs/EXPLORE-WEB.md` and the pages naming `#/topics`
  (`README.md`, `docs/TOPIC-DISCOVERY.md`, `docs/EXPLORE-CLI.md`,
  `docs/DEMO.md`, `docs/FEATURES.md`, `docs/TOPIC-DISCOVERY-GRAPH.md`)
  move to Corpus › Topics.
- **Developer docs:** `DEVELOPER-AGENTS.md`'s Commands-screen sentences
  and its e2e file list, and `frontend/e2e/README.md`.
- **Unchanged:** `docs/CLI.md`'s census table stays as rendered, since
  the CLI-facing routes do not change.
- **After merge:** record the closing PR at the top of this plan.

## Tests

- **Unit:** each new component and store at 100%. Also:
  - the catalogue's coverage test;
  - the console text on payloads from every layer's fixtures;
  - the command rewrite;
  - the redirects and the old `?step=` links;
  - ticks with a throwing storage;
  - no `style` attribute anywhere in rendered Read;
  - each tier's splits and tabs.
- **e2e,** with axe-core in both themes on each new page:
  - a draft opens in Read; Edit and Save; Side by side;
  - Gate to the console;
  - adding a step with + Add a step, and a Dossier step;
  - Pick from Outline and from Search;
  - the corpus menu through each view, and the Topics views;
  - Sync.
- **Python:** the dossier-file group and the figure route at 100%:
  read, save, the name allowlist, an absent file, a moved file, an
  agent's turn, symlinks, outside the project, and the suffix and size
  limits. Also Pick's `command`. The census keeps 104 rows and 97
  routed; `EDITOR` grows from 2 to 5.

## Risks

- **MathML differs a little across browsers.** Chrome and Firefox both
  render MathML Core, and the e2e suite runs in both.
- **The layout change touches every screen.** S1 only adds the console,
  so the later slices start from a green suite.
- **Size of the PR:** about 10,000 lines added and 3,000 removed. Each
  slice is reviewed as it lands, and Fable signs off the whole.

## What changed on the way

Recorded as built, for the reviewer comparing the code with the design
above.

- **S1, layout:** besides the console, S1 removed the far-pane restore
  on a drag and the keyboard pins no group needed once the Agent sat
  beside the work column. The work column's and the flexible pane's
  minimums are in px and read no saved width, so no drag changes them,
  and a side pane's width is saved only from its own handle.
- **S2, Read and the routes:** the draft-text route answers 404 for a
  draft whose file is gone while its dossier remains. Read hides HTML
  comments in a Markdown draft, except a figure marker, which it draws
  with its caption.
- **S3, steps:** the toolbar lives on every `document` step (Content,
  Scope, Sections, Steering), not on the draft alone. Backup › Reviewer
  copy is `draft diff redline`, in an `outputs` view. Review › Text
  overlap runs `review verbatim overlap`, the one view with a second,
  named home (Verbatim's Overlap).
- **S4, Retrieval:** the owner's decision of 2026-12-07 holds as
  written above. A search lists paragraphs (`unit=passage`) with no
  confirmation, and "Add to <section>'s queries" is the only one.
- **S5, Corpus screen:** `PayloadReport` and the `report*` modules were
  deleted with the Commands screen rather than moved to `src/runs/`;
  the console's plain text replaced them. The corpus-wide `corpus
  topics` read sits under Topics › Table as **Seed topic matches**.
- **S6, words and docs:**
  - A form labels a short flag in words ("Number of results" for
    `--k`, "Run length" for `--n`), and a flag the CLI's help mentions
    becomes the words its field shows. The job sheet no longer prints
    the job's command; the console does.
  - The corpus store keeps only the ledger summary the top-bar search
    needs. The search's "corpus" pane, the list's snapshot and the
    filters only the removed Corpus pane used are gone, with their
    tests.
  - `docs/WEBAPP.md` is new and in the nav; the approval, security,
    rollback, architecture and topic pages name the toolbar, the
    dossier-file and figure routes and Corpus › Topics. The census
    section of `docs/CLI.md` now names the catalogue, the Corpus views
    and the Book rows as the page's buttons, since `actions.ts` holds
    only the Book screen's and the status bar's.
  - The owner raised the Help folder's cap from 7,000,000 to 7,500,000
    bytes on 2026-12-07, so the `docs/web/` pages show all their
    screenshots; the folder then held 7,416,687 bytes in 239 files.
  - The topic screenshots under `docs/images/discovery/` predate the
    Corpus screen and were not retaken; the pages say so.
