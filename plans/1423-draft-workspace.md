# #1423: a draft workspace and one Corpus screen

Status: **design decided by the owner on 2026-12-05 and 2026-12-06**;
this plan awaits the design sign-off. One PR, one MINOR bump (9.1.0), no
release until the owner says so.

**Written for** the agent or subagent building a slice of #1423, and
for the reviewer signing off its design and its code.
**Assumed:** the webapp as of `main` at `70124374c` (9.0.0) plus this
branch's first commit `99960a590`, the owner's decisions listed
below, and the wireframes on `issue-assets/webapp-layout`.
**Not covered here:** the Book screen (unchanged but for what is
named), the CLI (unchanged), and the agent harness. The API gains one
route pair (below); no other route changes.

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
boards before them in the same README.

## The owner's decisions

1. **Draft opens in Read** in the paper panel, the steps on the left.
   Edit opens in the paper panel too; the editor overlay goes.
2. **Toolbar:** ⫼ Side by side, Read, Edit, Gate, Stamp, Hand to agent,
   in that order. Once the draft is handed to the agent, Hand to agent
   becomes a menu, "Agent writes ▾", holding Take back and Roll back….
3. **Switching:** the toolbar, double-click in Read (Edit at that
   line), Ctrl+E, and Side by side with scrolling kept together.
4. **Read preview** in the browser: markdown-it with KaTeX for
   Markdown; for `.tex`, the CodeMirror 6 source, read-only and
   highlighted, with its math drawn. No HTML or PDF rendering for Read.
   CodeMirror 6 stays the editor (md-editor-v3 was weighed and not
   taken).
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
    (Sync, Enrich, Discover), Health (Doctor).
11. **A paper opened from Corpus › Search** sits beside an outline. A
    draft selector in the paper's header names the draft; it starts on
    the last opened draft if there is one, and always lets the person
    choose.
12. **The top-bar draft selector goes.** The Agent pane's header names
    the draft the agent may write, by title.
13. **Options are words, never flags**, in every form ("Remove stale",
    not `--remove-stale`). Only the console's command line shows flags.
14. **The Commands screen goes.** Its forms move into the steps and the
    Corpus screen.
15. **One PR**, signed off by Fable on design and on code, CI green,
    merged only on the owner's approval.

## The design

### Layout

- `ScreenLayout` becomes: an outer horizontal group of the *work
  column* and the Agent pane; the work column is a vertical stack of
  the existing horizontal group (side pane, flexible pane) over the
  console. The Agent pane keeps its handle, width and collapse.
- The console folds to a 28 px bar showing the last command. It opens
  by its bar, by a new run, and by Ctrl+` (shortcuts list and Help
  updated). Its height is a saved layout width like the others.
- **Tiers.** Wide (≥1200 px): as drawn. Medium (900 to 1199 px): the
  side pane is its icon form or a sheet, as today; the console spans
  the work column. Narrow (<900 px): tabs. The draft's tabs are Steps,
  Draft and Agent; the corpus screen's are Corpus, View and Agent; the
  console is a fold bar above the tabs.

### Console

- `stores/console.ts` keeps the session's entries: the command, the
  plain text, whether it failed, and the time. Clear and Copy act on
  them. Entries are not persisted.
- **The command** is the payload's `command` with its first words
  `python -m chitragupta.<layer>` written as `chitragupta <layer>`, and
  a trailing `--json` dropped. A refusal has no payload; its entry
  shows the route's verb and the refusal's text.
- **The text** (`console/text.ts`): each of the payload's `notes` and
  `lines` (where present) as lines, then every other field but the
  envelope (`verb`, `command`, `version`) as `Label: value`. Lists of
  scalars are joined with commas; lists of objects become one indented
  line per object; nested objects indent. Labels use `labelOf`. No
  verb is special-cased.
- **What appends.** Every read the webapp runs for a person: a step's
  read view, Gate, Status, a corpus Doctor or Discover read. Every
  write: Stamp, Snapshot, Pick, a step's write view, Sync and Enrich
  (their job lines stream into one entry). A write that names files
  also opens the first in the paper panel. Background refreshes (the
  steps payload after a gate, the agent's polling) do not append.

### Draft workspace (`#/draft/<draft>?step=&mode=`)

- `screens/DraftWorkspace.vue` replaces `DraftStepsScreen.vue`. The
  side pane is the step menu; the flexible pane is the step's view;
  `step` defaults to `content`, `mode` to `read`.
- **Step catalogue** (`workspace/catalogue.ts`): one entry per step,
  `{ id, group, label, guided, view }`. `view` is one of:
  - `document`: a file in Read, Edit or Side by side (Content is the
    draft; Scope is the dossier's scope file; Outline uses `outline`).
  - `outline` / `retrieval`: the split of item 9.
  - `runs`: a row of buttons, one per command, each a read view (to the
    console) or a write view (its file opens in Read below the row).
  - `agenda`: Review › Report, the filed agenda with its accept and
    recheck actions (today's `AgendaList`).
  - `outputs`: Draft › Render and Backup › Reviewer copy, the rendered
    files (md, tex, pdf) with a format choice and the existing viewer.
- **The catalogue's contents.** Prepare: Scope, Outline, Sections,
  Retrieval, Skeleton, Language. Draft: Content, References, Render,
  Evidence sidecar, Figures, Redline. Review: Style, Text overlap,
  Report, Figure, Verbatim (Scan, Overlap, Locate…, Recheck),
  Coverage, Provenance, Quotation, Support, Synthesis, Uncited, Union,
  Digest. Backup: Snapshot, Versions, Restore, Reviewer copy, Mark
  revision, Export. Dossier: Status, Brief, Check evidence, Acronyms
  (suggest, apply renames), Prune, Style sample. Each entry names the
  existing read or write views it runs (`read-views.json`,
  `write-views.json`); a test pins that every draft, dossier and review
  view of those files appears in exactly one entry, book commands
  excepted.
- **Marks.** A step whose id matches a task or stage of the steps
  payload shows that state's icon (✓, ▸, ○, –, ◌); "done" is sr-only.
  Others show no mark.
- **Ticks.** `chitragupta.steps.<draft>` in localStorage holds the
  ticked ids; absent, it means item 6. Reads and writes go through
  `lib/storage` and survive a throwing storage.
- **Toolbar** (`workspace/DraftToolbar.vue`), on `document` views of
  the draft: the mode switch, Gate (a read; its failure also marks the
  unknown citekeys in Read), Stamp (a write), and Hand to agent or
  "Agent writes ▾" (Take back; Roll back… opens today's
  `RollbackDialog`). Every result goes to the console.

### Dossier files: one new route pair

The draft has `GET /api/draft/text` and its save; a dossier file has
neither. Scope, and the outline in Edit, need them.

- `GET /api/draft/dossier/file?draft=&name=` and its `POST` save,
  `webapp/_routes/dossier_file.py`, built like `draft_text.py`. They
  share its confinement, its `expect` fingerprint (a save of a file
  changed on disk since it was read is refused), its refusal while the
  agent bound to the draft has a turn, and its pre-save snapshot.
- `name` is one of the human's own files: `scope.md`, `outline.md`,
  `sections.md`, `steering.md`. Anything else is refused. There is no
  gate on save: these hold no citations of the draft's own.
- The census lists both under `WEBAPP_ONLY`'s `EDITOR`, beside the
  draft-text pair (2 becomes 4), with the reason "the editor's own
  file I/O". Python tests at 100%, like `test_draft_text`.

### Read and Edit

- `document/MarkdownRead.vue` renders with `markdown-it` and a KaTeX
  plugin, **`output: "mathml"`**: the page's CSP forbids inline style
  attributes, which KaTeX's HTML output needs; MathML needs neither
  them nor KaTeX's fonts. `[@citekey]` (and `[@a; @b]`) become chips
  showing the key, the ledger's title on hover; a key the last gate
  called unknown is marked. Figures load through the existing file
  routes; a TikZ figure shows its ASCII twin. Each block carries
  `data-line` from markdown-it's source map.
- `document/TexRead.vue` is CodeMirror 6 with the `stex` legacy mode,
  read-only, and widgets drawing `$…$`, `\[…\]` and `equation`
  environments with KaTeX (MathML); `\section`-level lines styled as
  headings; `\citep`/`\citet` as the same chips.
- Edit is today's `DraftEditor` in the pane, not a sheet. Save gates as
  today. Unsaved text survives a switch to Read and back.
- Side by side: Edit left, Read right; Read shows the saved text and
  refreshes on Save; the two scroll together by `data-line`.
- Double-click in Read opens Edit at that block's line. Ctrl+E toggles
  Read and Edit. Esc in Edit with nothing unsaved returns to Read.
- `markdown-it`, `katex` and the plugin load in a lazy chunk on the
  first Read; the 150 KB first-load budget is unchanged. Each is pinned
  exactly, MIT-licensed, and named in the PR's Impact section.

### Outline and Pick

- `outline/OutlinePane.vue` shows `draft dossier outline`'s sections:
  heading, brief, claims, queries, picks. Clicking a section sets the
  cursor (`?section=`); the cursor's section is the target of Pick.
- **Prepare › Outline:** left, a paper chooser (a search box using
  today's corpus search) and the chosen paper's passages
  (`PaperReader`), each with "Pick → <section>". Right, the outline.
- **Prepare › Retrieval:** left, the cursor section's queries (a
  "Query ▾" to choose one or type another) run through `draft retrieve
  search`, the passages best first, each with Pick. Right, the outline.
- **Pick** posts today's pick route at once, with the section as
  `heading`; the outline refreshes, a toast says where it was filed,
  and the console logs the command. `PickPopover`'s draft and section
  steps go; Pick is one button.
- **From Corpus › Search:** the reader splits the same way. Its header
  holds a draft selector (`DraftName` titles): the last opened draft
  (`chitragupta.lastDraft`, set whenever a draft workspace opens) if
  there is one, else "Choose a draft". Pick is disabled, with the
  reason, until a draft and a section are chosen.

### Corpus screen (`#/corpus/<view>`)

- `screens/CorpusScreen.vue` with `corpus/CorpusMenu.vue`.
  - **Papers:** Ledger (today's explorer table with no query) and Search
    (today's explorer with its query, and `#/paper/<citekey>` as its
    reader, now with the outline split).
  - **Topics:** Table, Graph, Path and Disagreements, today's Topics
    screen split into four views. The Table | Graph switch goes; the
    details stay on the right.
  - **Maintain:** Sync and Enrich (today's job forms), Discover (its
    read and write views as `runs`).
  - **Health:** Doctor (its read view).
- **Redirects:**
  - `#/corpus` goes to `#/corpus/search` with the query kept.
  - `#/topics` and `#/topics/graph` go to `#/corpus/topics/table` and
    `/graph`.
  - `#/commands/doctor` goes to `#/corpus/doctor`.
  - Any other `#/commands…` goes Home.

### What goes

- `screens/CommandsScreen.vue`, `commands/CommandList.vue`,
  `CommandView.vue`, `stores/commands.ts`, the `commands` screen spec,
  pane and tab, and every link to `#/commands`. `specs.ts`, `fields.ts`,
  `CommandForm.vue`, `FieldControl.vue`, `PayloadReport.vue` and
  `report*` move to `src/runs/` and serve the `runs` views.
- `shell/DraftSelector.vue`, `DraftChoices.vue` and their uses in the
  top bar, menu sheet and status bar. The Agent pane's header shows
  `Writes: <DraftName>` or "Reads only".
- `steps/BindBanner.vue`, `StepBody.vue`, `StepsRail.vue`,
  `StepsIcons.vue` and the draft stages of `actions/actions.ts`
  (`ActionsBar` stays for the Book screen, without its `top` prop).
- The editor sheet and `?edit=1`; `ConfirmBind`'s Edit goes to
  `?mode=edit`, Read to `?mode=read`.
- `PickPopover`'s draft and section steps.
- The `#/topics` screen as its own page.

## Slices

Each slice is commits on `1423-draft-workspace`, built by one fresh
subagent, leaving typecheck, lint, unit tests at 100% coverage, build
and size green. The e2e tests touched by a slice are updated in it.
At most two subagents run at once.

1. **S1 Layout and console:** the layout, the console store, text and
   component, the command rewrite, every run appending; the top-bar
   draft selector gone and the Agent header naming the draft.
2. **S2 Read and Edit:** `MarkdownRead`, `TexRead`, the modes,
   switching, scroll sync, the toolbar with Gate, Stamp and Hand to
   agent or its menu. The new dependencies. The dossier-file route
   pair and its census entry.
3. **S3 Steps:** the catalogue and its coverage test, the step menu,
   Guided | Advanced, the palette, ticks, the Dossier group, marks, the
   `document`, `runs`, `agenda` and `outputs` views, Verbatim. The draft
   workspace screen replaces the steps screen; what goes, goes.
4. **S4 Outline and Pick:** `OutlinePane`, the two splits, Pick at
   once, the reader split and its draft selector, the last-draft key.
5. **S5 Corpus screen:** the menu, the views, the Topics split, the
   redirects, the Commands screen's removal and the move to `runs/`.
6. **S6 Words, docs, version:** the options-as-words audit of every
   form; the docs; 9.1.0; THIRD-PARTY-NOTICES; the e2e suite in Chrome
   and Firefox; a last pass for what nothing uses any more.

## Documentation

- A new `docs/WEBAPP.md` in the nav, which the in-app Help also
  serves. It covers the draft workspace, the console, the Corpus screen
  and the keyboard shortcuts.
- `docs/APPROVAL-MODEL.md` changes for the selector's removal and the
  toolbar's menu.
- `docs/DRAFT-ITERATION.md` changes for rolling back from the toolbar.
- `docs/EXPLORE-WEB.md` and the pages naming `#/topics` (`README.md`,
  `docs/TOPIC-DISCOVERY.md`, `docs/EXPLORE-CLI.md`, `docs/DEMO.md`,
  `docs/FEATURES.md`) change for Corpus › Topics.
- `DEVELOPER-AGENTS.md`'s Commands-screen sentences change.
- `docs/CLI.md`'s census table stays as rendered: the routes do not
  change.

## Tests

- **Unit:** each new component and store at 100%. The catalogue's
  coverage test; the console text on payloads from every layer's
  fixtures; the command rewrite; the redirects; ticks with a throwing
  storage; the CSP-safe preview (no `style` attribute anywhere in
  rendered Read).
- **e2e:** a draft opens in Read; Edit and Save; Side by side; Gate to
  the console; + Add a step and a Dossier step; Pick from Outline and
  from Search; the corpus menu through each view; the Topics views;
  Sync. axe-core in both themes on each new page.
- **Python:** the dossier-file route pair at 100% (read, save, the
  name allowlist, a moved file, an agent's turn, outside the project).
  The census stays at 104 rows and 97 routed; `EDITOR` grows to 4.

## Risks

- **MathML rendering differs a little across browsers;** Chrome and
  Firefox both render MathML Core. The e2e suite runs in both.
- **The layout change touches every screen.** S1 keeps each screen's
  panes and only adds the console, so the remaining slices start from
  a green suite.
- **Size of the PR.** It is about 10,000 lines added and 3,000 removed.
  Each slice is reviewed as it lands, and Fable signs off the whole.
