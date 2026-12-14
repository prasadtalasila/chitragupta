# issue-assets/webapp-layout

Images and their HTML sources for the webapp layout decisions in issues #1261 and #1274.
Not part of any release.

This page shows **the selected wireframes, one per page of the webapp**, in the order a person meets them. They agree with each other and with #1261's body as of 2026-12-01. They are rendered from `wireframes/src/selected.html#<board>` (boards `SL`, `AC`, `E1`, `E3`, `R1`, `BK`, `A3`, `D2`, `WR`), with headless Chrome at device scale factor 2. Each board shows 1440, 1024 and 375 px unless it says otherwise. The options that were not chosen are listed at the end.

## Landing: new draft and continue

![Landing](wireframes/selected/01-landing.png)

The first page. A paper search sits on top. Genre cards start a new draft (Book is the dashed card), and a Continue list with Drafts, Dossiers and Reviews tabs reopens work in progress. A corpus health strip along the bottom shows the paper count, the last sync and any drifted dossiers. Its Sync button is shown disabled until the job runner exists. Below 900px the page keeps only the Continue list, a "+ New" button and a one-line health summary.

## The approval card

![Approval card](wireframes/selected/02-approval-card.png)

When the agent asks to do something its current scope does not cover, a card blocks the Agent pane until you answer. It never times out. The card shows the exact command, the draft it touches, why it asks, and the agent's last words. For a first write to a draft the answers are Once, For this draft, For this conversation, or Deny; "For this draft" lets the same conversation keep drafting. A sign-off card (phone) states what is recorded, and offers only Once or Deny.

## Corpus explorer

![Corpus explorer](wireframes/selected/03-corpus-explorer.png)

A full-width search over the corpus. One box has an All / Citekey / Author / Title switch, and the results are a sortable table. The selected paper's details sit beside the table: its status, passages, figures, the drafts that cite it, Open paper, and Ask agent. At 900–1199px the details slide in as a sheet. Below 900px the table turns into cards, and tapping one opens its details full screen.

## Quick-find palette

![Quick-find palette](wireframes/selected/04-quick-find.png)

`Ctrl K` opens a palette from any page. As you type, matches are grouped into Citekeys, Authors and Titles. Choosing a paper opens it; choosing an author opens a page listing their papers. The Agent pane stays visible on desktop. Below 900px the palette becomes a full-screen search page with the same groups.

## Opening a paper from the explorer

![Paper from the explorer](wireframes/selected/05-paper-from-explorer.png)

Opening a paper narrows the results table to a list column. The reader takes the middle, and the Agent stays on the right. The reader is the same Paper component as the outline screen. ↑ and ↓ in the list move to the next paper without closing the reader. At 900–1199px the list moves into a drawer with Prev and Next. Below 900px the reader opens full screen, and ← returns to the results.

## Going back to the results

![Back to the results](wireframes/selected/06-back-to-results.png)

There are three ways back, and each returns to the same query, filters, scroll position and selected row:
- **← Results**, or `Esc`;
- **⤢ Table** on the list's header;
- the top-bar breadcrumb, or the browser's Back.

The paper you had open stays selected in the table, with its details beside it. On a phone, ← in the top bar returns to the results.

## Draft steps: the checklist rail

![Draft steps](wireframes/selected/07-draft-steps.png)

A draft's home. The rail lists the genre's steps, each step's sub-tasks, and the commands they run. Each is marked done, current or pending, with findings counts on later steps. The current step fills the middle. In the Outline step shown, that is the Corpus and Paper panes for picking passages, and the Agent stays right. At 900–1199px the rail moves behind a Steps button. Below 900px the checklist is the screen.

## Book: the pipeline subway

![Book subway](wireframes/selected/08-book-subway.png)

A book's progress drawn top to bottom:
- Spec, then Sign-off 1;
- Chapters, each branching off with its own state;
- Assemble, then Sign-off 2.

The selected stop's panel fills the middle. For a chapter it shows that chapter's own steps, gate and agenda counts. At 900–1199px the subway keeps only its stops and chapter dots. Below 900px the subway is the screen, and a selected stop opens as a bottom sheet.

## Write actions, shown disabled

![Write actions disabled](wireframes/selected/09-write-actions-disabled.png)

How the draft-steps and book screens look before their write routes exist. Read actions work now: Check outline, Gate, Spec status, Show outline. Write actions (Snapshot, Render, Sign the outline, Accept chapter, Assemble) keep their place but are disabled. Hovering one says only "Not yet available in the webapp"; nothing on the page names an issue or a PR. Meanwhile the agent can still do these, after an approval card.

## Options considered and not chosen

The older boards stay for the record. They predate some of the decisions above, for example Pick drawn as active.
- `wireframes/screens/`: landing H2 and H3 (H3's footer was kept), explorer E2, readers R2 and R3, draft rails A1 and A2, and book layouts D1 and D3. Each was rendered from `wireframes/src/screens.html#<board>` at device scale factor 4.
- `wireframes/options/`: the three write-action options for #1343. Option 1 was chosen, without its note naming issues.
- `wireframes/search-alternatives.png` and `docs-ideas.png`: earlier studies for the top-bar search and the Help sheet.

The first standalone outline screen (`wireframes.png`), and its layout studies (`breakpoints.png`, `container-queries.png`), were removed on 2026-12-01. Its three panes now live in the draft-steps screen's Outline step and the explorer's reader, and its pane minimums were superseded by #1261's pane-width rules. They remain in this branch's history.

## Proposals for #1396 and #1397

Not yet selected: drawn 2026-12-03 for discussion on the issues. Numbered orange markers point at what changes; they are not part of the design. Rendered from `wireframes/src/proposals-1396-1397.html#<board>` (boards `HM`, `TR`, `SE`, `NM`) with headless Chrome at device scale factor 2.

![#1396 a way home](wireframes/proposals/home-1396.png)

#1396: the top-bar name links home and keeps its look; every breadcrumb starts with Home, in the existing breadcrumb pill (earlier crumbs muted, the current one bold); Ctrl+Shift+0 goes home. On a phone the name is a 44px target.

![#1397 drafts tree](wireframes/proposals/drafts-tree-1397.png)

#1397: the landing's Drafts tab as genre ▸ folder ▸ draft, each draft by its title with its file and age as secondary text, and no step chip; a book shows its state. Books sit in a Book group; drafts with no recorded genre in "No genre recorded". At 900–1199px the genre cards give way to a "+ New" button, as on a phone, which opens the same New draft sheet.

![#1397 draft selector](wireframes/proposals/draft-selector-1397.png)

#1397: the top-bar selector lists the same tree and shows the bound draft by title; the draft breadcrumb reads Home ▸ genre ▸ draft title. A URL naming a file with no dossier goes to Home with a notice.

![#1397 the draft's name](wireframes/proposals/draft-name-1397.png)

#1397's open question: label a draft by its first heading (A) or by its file name (B).

## Proposals for #1272

Not yet selected: drawn 2026-12-04 for discussion on the issue. Two open questions about Pick in the Paper pane: how a pick knows its section (Q1, options 1–4), and how the draft is chosen when the Paper pane is opened with no draft in context (Q2, designs A–C). Numbered orange markers point at what changes; they are not part of the design. Rendered from `wireframes/src/proposals-1272.html#<board>` (boards `P1`, `P2`, `P3`, `P4`, `QA`, `QB`, `QC`) with headless Chrome at device scale factor 2.

![Q1 option 1: a chooser on every pick](wireframes/proposals/pick-chooser-1272.png)

Q1 option 1: Pick opens a list of the draft's sections, from `outline.md`, or from the draft's headings when there is none (and then says the pick writes the skeleton outline). Nothing is preselected.

![Q1 option 2: a current section](wireframes/proposals/pick-current-section-1272.png)

Q1 option 2: a section selector beside the draft selector; Pick reads "Pick → §2" and files there in one click until the section is changed. On a phone the section sits in the ☰ menu sheet.

![Q1 option 3: combined](wireframes/proposals/pick-combined-1272.png)

Q1 option 3: picks go to the current section, with a toast naming it; with none set, the chooser appears and can set one ("Send later picks here too").

![Q1 option 4: last-used preselected](wireframes/proposals/pick-last-used-1272.png)

Q1 option 4, recommended: option 1's chooser with the last-used section preselected, so Pick then Enter files it. Shows the picked state (where it was filed, with Open outline) and a duplicate pick reporting "already picked", which adds nothing.

![Q2 A: the draft from context](wireframes/proposals/pick-draft-context-1272.png)

Q2 A: the draft screen you are on, else the top-bar selector (#1397), names the draft; with neither, Pick is disabled with a hint. The selector is also the agent's write scope.

![Q2 B: draft then section](wireframes/proposals/pick-draft-two-step-1272.png)

Q2 B: Pick ▾ asks for the draft, then the section, in one popover, with the context draft preselected. A file with no dossier offers Create dossier, and the pick waits.

![Q2 C: a target strip and picks tray](wireframes/proposals/pick-target-strip-1272.png)

Q2 C: a "Picking for: draft ▸ section" strip pinned in the Paper pane, set once, with a tray of this session's picks; Pick is disabled until a target is set.

## Proposals for #1277

Not yet selected: drawn 2026-12-05 for the webapp's Topics screen (`#/topics`), which replaces the standalone topic-graph app (`corpus discover --app`) and the `--html` page. Each design covers the nine views of `docs/EXPLORE-WEB.md`, and the boards between them show the grouped view, the slider, ego rings, path, why-no-edge, the disagreement grid and the filters. Every number on screen comes from a route; the browser only lays out and draws. Numbered orange markers point at what changes; they are not part of the design. Rendered from `wireframes/src/proposals-1277.html#<board>` (boards `T1`, `T2`, `T3`) with headless Chrome at device scale factor 2.

![Design 1: controls rail, canvas, details](wireframes/proposals/topics-app-rail-1277.png)

Design 1: today's app inside the webapp. A controls rail on the left, the canvas in the middle, and Details on the right, where the Agent becomes a tab next to Details on this screen only.

![Design 2: toolbar over the canvas, inspector beside the Agent](wireframes/proposals/topics-toolbar-inspector-1277.png)

Design 2, recommended: one toolbar over the canvas (search, pinned chips, Nodes, Edges, Groups), plus a second row of pair actions once two topics are pinned. Results open in an inspector column, and the Agent keeps its column as on every other screen.

![Design 3: the topic table first](wireframes/proposals/topics-table-first-1277.png)

Design 3: like the corpus explorer. A sortable topic table grouped by the slider's cut, with a smaller graph for the selected topic beside it, and Pairs and Clusters tabs for path, why-no-edge and the grid.

### Table first, with a way into the graph (#1277, second round)

**Selected (owner, 2026-12-05): Design A**, with every setting (pins, selected topic, Nodes, Edges, the Groups cut and the rest) kept across the switch in both directions. Drawn 2026-12-05 after the owner asked for Design 3's table combined with the graph-centric Design 2: the Topics page opens on the table, and a button takes you to the graph view. Each board shows the table view, the graph view after the button, and the phone. Boards `H1`, `H2`, `H3` in the same source file.

![Design A: a Table | Graph switch](wireframes/proposals/topics-switch-1277.png)

Design A, recommended: a Table | Graph switch in the header changes the whole view and keeps pins, filters, the Groups cut and the selected topic. Each view has its own URL. Ticking two pins in the table offers the paths, why-no-edge and the grid; in the graph view the same pins arrive as chips.

![Design B: a preview graph and Open graph view](wireframes/proposals/topics-preview-1277.png)

Design B: the table page has a small preview of the selected topic's rings, and ⤢ Open graph view opens the full canvas as its own page. ← Table or Esc returns to the same row and scroll.

![Design C: the table narrows to a list beside the graph](wireframes/proposals/topics-list-beside-graph-1277.png)

Design C: ◉ Show graph shrinks the table to a list column beside the canvas, like opening a paper in the explorer. ↑↓ moves through topics while the canvas follows.

## Proposals for the draft screen: steps, actions, Read and Edit

Not yet selected: drawn 2026-12-05. When a draft opens, the steps sit on the left and the draft opens in Read in the middle pane. Edit opens in that pane too, so the editor overlay goes away. The boards differ in where the step actions (Status, Render, Stamp and the rest) go now that the step's own body no longer fills the middle. Numbered orange markers point at what changes; they are not part of the design. Rendered from `wireframes/src/proposals-draft-panel.html#<board>` (boards `U1`, `U2`, `U3`, `RE`) with headless Chrome at device scale factor 2.

![Design 1: each action on the task it does](wireframes/proposals/step-actions-on-tasks.png)

Design 1 (recommended): a pending task carries its action as the main button, and a done task keeps a quiet ↻ to run it again. Actions that belong to no single task (Status, Snapshot, Redline; Gate and Show agenda on Check) sit at the foot of the selected step. This makes the link between a step and its command plain. It needs a rail about 330px wide.

![Design 2: a step strip over the draft](wireframes/proposals/step-actions-strip.png)

Design 2: the rail is a plain checklist. The selected step's actions sit in one strip between the draft's header and its text, with the next action first and ⋯ for the overflow. It is closest to today's layout.

![Design 3: a next-action card and a Draft menu](wireframes/proposals/step-next-action-menu.png)

Design 3: the rail leads with a card naming the next pending task and its one button. Every other action is in a Draft ▾ menu, grouped This draft, Output and Dossier. It is the calmest screen, but anything other than the next action takes two clicks.

![Read and Edit](wireframes/proposals/draft-read-edit.png)

Moving between Read and Edit: all four ways asked for are shown together.
- A Read | Edit switch in the draft's header (also Ctrl+E). It keeps the scroll position and any unsaved text.
- Double-clicking a paragraph in Read opens Edit at that line.
- From 1200px, Side by side shows both panes, scrolling together.
- On a phone, a Draft tab joins Steps and Agent.

### What Read shows: is there a CodeMirror preview?

Checked 2026-12-05.
- **CodeMirror 6 has no official preview or live-preview mode.** `@codemirror/lang-markdown` only parses and highlights. Its maintainer has said a WYSIWYG mode would mean "fighting against the library" (discuss.codemirror.net threads 2403 and 2997).
- **Community live-preview extensions exist but do not fit.** `codemirror-live-markdown` (0.5.1-alpha, MIT) and `codemirror-markdown-hybrid` (1.2.2, MIT) are maintained and render KaTeX and tables. `@retronav/ixora` and `codemirror-rich-markdoc` are abandoned, and HyperMD is CodeMirror 5 only. None of them understands pandoc citations (`[@citekey]`), figures or pandoc tables, and none previews LaTeX, which thesis chapters use.
- **Recommended: Read is the server's pandoc render as HTML.** `draft render` already passes its output format straight to pandoc, with the ledger's bibliography, `math.md` and figures. A Read route can therefore return HTML through the same gate as the PDF: citations, math and `.tex` drafts look as they will in print, and the browser only shows the result. Read shows saved text; unsaved edits appear after Save, or live beside the editor in Side by side.
- **Not recommended:** a browser renderer such as markdown-it with KaTeX. It is instant, but it is not pandoc, so citations would need custom handling, and it puts work in the browser that the webapp keeps on the server. Showing the last PDF is also out: it is stale until Render runs, and it cannot keep your place when you switch to Edit.

### Settled with these proposals

- The draft screen's banner reads **Hand to agent**; the bind dialog's buttons read **Agent**, **Read** and **Edit**.
- Menus, dialogs and the Agent pane name a draft by its title, with the path as a tooltip.
- A step or task marked ✓ no longer also says "done"; the word stays for screen readers.
- The task command lines and their Copy buttons are gone from the draft screen; its buttons run the same commands through the API.

## Proposals for the draft workspace: steps, console, outline, corpus (second round)

Not yet selected: drawn 2026-12-06 from the owner's second round of requirements. Every design keeps the left menu, the paper panel and the Agent. Numbered orange markers point at what changes; they are not part of the design. Rendered from `wireframes/src/proposals-draft-workspace.html#<board>` (boards `G`, `C`, `P`, `K`, `V`) with headless Chrome at device scale factor 2.

### Where each command goes

| Group | Guided shows | Advanced adds |
| --- | --- | --- |
| Prepare | Scope, Outline | Sections, Retrieval (`draft retrieve search`, `draft retrieve evidence`, `draft dossier pick`), Skeleton, Language |
| Draft | Content, References, Render | Evidence sidecar, Figures (`draft figures`, `figure …`), Redline (`draft diff`) |
| Dossier | (none) | Status, Brief, Check evidence, Acronyms, Renames, Prune, Style sample (`draft dossier style`) |
| Review | Style (`draft style`), Text overlap (`review verbatim overlap`), Report (`review agenda`) | Figure, Verbatim (scan, overlap, locate, recheck), Coverage, Provenance, Quotation, Support, Synthesis, Uncited, Union, Digest |
| Backup | Snapshot, Versions, Restore, Reviewer copy (`draft diff --format pdf`) | Mark revision, Export (`draft dossier export`) |

Gate and Stamp are in the draft's toolbar, not in the menu. Corpus and ledger commands get their own screen (Q4). Book commands (`draft spec`, `draft unit`, `draft registry`) stay on the Book screen.

![Q1 Guided and Advanced](wireframes/proposals/draft-steps-guided-advanced.png)

Q1: how Advanced adds steps. A: a + beside each group. B: one + Add a step that opens a palette. C (recommended): Advanced lists every command, and ★ puts a step into Guided.

![Q2 the console](wireframes/proposals/draft-console-location.png)

Q2: where JSON-only output goes. A (recommended): a folding panel under the paper panel. B: an Output tab in the Agent pane. C: a strip across the bottom of the screen.

![Q3 paper beside outline, retrieval and Pick](wireframes/proposals/draft-paper-outline-retrieval.png)

Q3: the paper panel splits, with the paper on the left and the last selected draft's outline on the right, its cursor on the target section. Retrieval runs a section's own queries and lists the passages with Pick.

![Q4 one corpus view](wireframes/proposals/corpus-unified-view.png)

Q4: one Corpus screen for every corpus and ledger command. A (recommended): a left menu, Papers, Maintain and Health. B: tabs.

![Q5 the Draft toolbar and the verbatim step](wireframes/proposals/draft-toolbar-verbatim.png)

Q5: the Draft toolbar (⫼, Read, Edit, Gate, Stamp, Hand to agent) and Review › Verbatim. Each verbatim operation is a button; saved reports open in Read, and JSON-only results go to the console.

### Read preview in the browser

The owner accepts a JavaScript preview for now, with no HTML or PDF rendering.

- **Markdown drafts:** `markdown-it` with a KaTeX math plugin, loaded only when Read first opens, so the 150 KB first-load budget is untouched.
  - **Citations:** `[@citekey]` is drawn as a chip showing the key, with the title from the ledger on hover. Keys the gate does not know are marked. The preview never makes up a label.
  - **Figures:** images come through the existing file routes; a TikZ figure shows its ASCII twin.
  - **Math references:** `math.md` keys are resolved from the dossier's file, which the server provides.
- **LaTeX sources (theses):** the same CodeMirror view with LaTeX highlighting, made read-only. KaTeX widgets draw each `$…$` and equation in place, `\section` lines are styled as headings, and `\citep`/`\citet` become the same chips. `latex.js` renders whole documents but breaks on custom packages and macros, so it is not recommended.
- **KaTeX is fine:** MIT-licensed, fast, and widely used. It covers the math, not the whole document. Temml (MathML output, smaller) is the alternative if bundle size matters.

### Open points

- The guided list has four groups, while the command mapping also names Dossier. Advanced shows Dossier as a fifth group; Guided keeps four.
- The corpus search already runs `draft retrieve search` (passage retrieval). What Q3 adds is per-section queries from `outline.md`, and Pick into that section.

## Draft workspace, round 3: console, Dossier group, adding steps, Pick and Topics

Drawn 2026-12-06 from the owner's round-3 choices: Q1-B, Q4-A, and Q3 and Q5 as drawn. Rendered from `wireframes/src/proposals-draft-workspace-2.html#<board>` (boards `R`, `T`) with headless Chrome at device scale factor 2.

![Round 3: console, Dossier group, + Add a step, Pick](wireframes/proposals/draft-console-dossier-pick.png)

- **Console:** it runs under the left menu and the paper panel, and the Agent pane keeps the full height. Each entry is the command the webapp ran, as a terminal command: `chitragupta`, the verb, the positionals and the flags. The server already returns this in every payload's `command` field, built from the arguments the route bound. That field reads `python -m chitragupta.<group> …`, so the console shows it as `chitragupta <group> …`.
- **Dossier group:** last, below Backup. It lists only the dossier steps ticked in + Add a step, and disappears when none is ticked.
- **+ Add a step (Q1-B):** one palette with every step ticked or unticked, including those Guided shows, so a person can hide one as well as add one. Reset to guided restores the four groups.
- **Pick:** the outline has no Draft button, because it is always the draft open on the left. Each Pick saves at once (`draft dossier pick --apply`) and says where it went. There is no Save button.

![Topics in the Corpus screen](wireframes/proposals/corpus-topics-integration.png)

Topics in the Corpus screen (Q4-A):
- **T1:** Papers › Topics, with today's Topics screen unchanged. Recommended first.
- **T2:** a Topics group with one menu item per view.
- **T3:** topics beside the selected topic's papers, split as the outline is.

## Selected: the draft workspace (2026-12-06)

These are the pages the draft-workspace PR builds or rebuilds, at 1440px. They follow the owner's choices of 2026-12-05 and 2026-12-06:
- Read is the default, with Edit, Side by side and the toolbar ⫼ · Read · Edit · Gate · Stamp · Hand to agent;
- Guided | Advanced steps, with Q1-B's tick-and-untick palette and a Dossier group shown only when one of its steps is ticked;
- the console under the menu and the paper panel, showing the command as typed and the terminal's plain text;
- the paper beside the outline, with Pick saved at once;
- the Corpus screen (Q4-A), with Topics as a group (T2);
- CodeMirror 6 kept, with a markdown-it + KaTeX preview.

Rendered from `wireframes/src/selected-draft-workspace.html#<board>` (boards `S1` to `S5`, `X`) with headless Chrome at device scale factor 2.

![Draft: Read and side by side](wireframes/selected/draft-workspace/01-draft-read-and-side-by-side.png)

![Steps: + Add a step and Verbatim](wireframes/selected/draft-workspace/02-steps-add-and-verbatim.png)

![Outline: Pick and retrieval](wireframes/selected/draft-workspace/03-outline-pick-and-retrieval.png)

![Corpus: Ledger and Topics](wireframes/selected/draft-workspace/04-corpus-ledger-and-topics.png)

![Home: bind dialog; Corpus: Sync](wireframes/selected/draft-workspace/05-home-bind-and-sync.png)

Still open: where a Pick goes when no draft is on screen, and whether the top-bar draft selector stays.

![Question: Pick target and the selector](wireframes/selected/draft-workspace/06-question-pick-target-and-selector.png)

## #1423: no way to discard a kept outline buffer (screenshots, 2026-12-07)

These are real webapp screenshots from PR #1425 on a copy of the sample project, at 1440×900. They show what happens after you edit `outline.md` in the Outline step's Edit mode, leave the step without saving, and come back.

![Sections view: Pick disabled, no Discard](wireframes/screens/1423/a-outline-sections-pick-disabled.png)

**Sections view.** Pick is disabled, and its tooltip says "Save or discard the outline first". The outline's header offers only Sections, Side by side, Read and Edit, so there is nothing to discard with.

![Edit: only Save](wireframes/screens/1423/b-outline-edit-no-discard.png)

**After you click Edit.** The kept text is there (line 15 is the unsaved note), but the editor offers only **Save** and the words "Unsaved changes". Its one discard control, "Discard mine", appears only when the file changed on disk. So the only way out is to save the text, or to delete it by hand and then save.

![Retrieval: Add to queries disabled](wireframes/screens/1423/c-retrieval-add-query-disabled.png)

**Retrieval.** The same problem: "Add to … queries" is disabled with the same reason.

## #1423 demo recordings (2026-12-07)

Recorded from PR #1425's branch with the `demo-recorder` skill, each on a throwaway copy of the sample project. The owner chooses which of these go into `docs/DEMO.md` and the README.

**CLI tour** (36 numbered steps, from `pip install` to `review verbatim overlap`; 80×32 terminal, retimed):

| File | Length | Size |
| --- | --- | --- |
| [cli.mp4](demo/1423/cli.mp4) (704×648) | 1:48 | 3.7 MB |
| [cli.webm](demo/1423/cli.webm) (704×648) | 1:48 | 1.4 MB |
| [cli.gif](demo/1423/cli.gif) (691×647) | 1:48 | 5.4 MB |
| [cli.svg](demo/1423/cli.svg) (animated, svg-term) | 2:19 | 0.3 MB |

**Webapp tour, desktop** (1408×1296 viewport at scale 1): Home and the Agent/Read/Edit dialog; Read with citation chips, Edit, Side by side; Gate and Stamp in the console; Guided, Advanced and + Add a step with a Dossier step ticked; Outline with Skeleton and Pick; Retrieval with Pick and Add to queries; Discard outline changes; Review › Verbatim and Report; Render; Snapshot; Hand to agent with a stand-in agent's edit, then Agent writes ▾ › Take back; Corpus › Ledger, Search and the reader's draft selector; Topics Table, Graph, Path and Disagreements; a re-parse Sync running into the Book screen. Waits on the server are sped up ×4 and say so.

| File | Length | Size |
| --- | --- | --- |
| [webapp-desktop.mp4](demo/1423/webapp-desktop.mp4) (1408×1296) | 3:33 | 5.7 MB |
| [webapp-desktop.webm](demo/1423/webapp-desktop.webm) (1408×1296) | 3:33 | 6.7 MB |
| [webapp-desktop.gif](demo/1423/webapp-desktop.gif) (704 wide, 6 fps) | 3:33 | 4.7 MB |

**Webapp tour, narrow** (704×648 viewport at scale 2, so 1408×1296 frames): the same flow through the tabs where the layout differs: Home and the dialog, the Draft tab's Read and Edit, Gate and the folded console, the Steps tab, Outline's Paper and Outline tabs with Skeleton and Pick, the Agent tab with a stand-in turn and Take back, the Corpus tab, Topics Table and Graph, and the Book screen.

| File | Length | Size |
| --- | --- | --- |
| [webapp-narrow.mp4](demo/1423/webapp-narrow.mp4) (1408×1296) | 1:36 | 0.9 MB |
| [webapp-narrow.webm](demo/1423/webapp-narrow.webm) (1408×1296) | 1:36 | 1.0 MB |
| [webapp-narrow.gif](demo/1423/webapp-narrow.gif) (704 wide, 6 fps) | 1:36 | 2.4 MB |

## Proposals for the 2026-12-09 layout requests

Not yet selected: drawn 2026-12-09 for discussion, three options (A, B, C) per request, each with its trade-off; "my pick" marks a recommendation, not a decision. Numbered orange markers point at what changes. Rendered from `wireframes/src/proposals-layout-2026-12-09.html#<board>` (boards `CT`, `DS`, `RV`, `NV`, `PN`, `CO`) with headless Chrome at device scale factor 2, desktop width only.

![Continue: Dossiers and Reviews as the genre tree](wireframes/proposals/continue-tree-1209.png)

Continue's Dossiers and Reviews tabs take the Drafts tab's genre ▸ draft tree, one row per draft. Dossier folders with no draft on disk (the backup copies) leave the main list.

![The dossier page](wireframes/proposals/dossier-page-1209.png)

A dossier opens a page whose left panel lists its files; the paper panel reads or edits the chosen one.

![The review page](wireframes/proposals/review-page-1209.png)

A draft's reviews open the same way: one row per review kind on the left, the report in the paper panel.

![Top bar, breadcrumbs and the corpus](wireframes/proposals/topbar-crumbs-corpus-1209.png)

The top bar keeps the linked name and the version and drops the repeated folder name; every crumb but the last is a link; three ways to reach the corpus directly.

![Hide the side panels](wireframes/proposals/hide-panels-1209.png)

Hiding the left panel and the Agent panel: header collapse buttons, top-bar toggles, or a Focus mode.

![The Collection filter](wireframes/proposals/collection-filter-1209.png)

The Collection select is capped to the results column instead of growing to its longest option.

### Selected 2026-12-09, at three widths

Chosen by the owner on 2026-12-09: Collection filter A, Continue B, dossier page A, review page A, hide panels A, and the project folder name removed from the top bar. Rendered from the same source (boards `SC`, `SN`, `SD`, `SR`, `SH`) at 1440, 1024 and 375 px.

![Collection filter, selected](wireframes/selected/layout-1209/01-collection-filter.png)

![Continue tree, selected](wireframes/selected/layout-1209/02-continue-tree.png)

![Dossier page, selected](wireframes/selected/layout-1209/03-dossier-page.png)

![Review page, selected](wireframes/selected/layout-1209/04-review-page.png)

![Hide panels, selected](wireframes/selected/layout-1209/05-hide-panels.png)

### A corpus button inside the search bar (proposal, board `SB`)

Not yet selected. Replaces the top-bar board's ways to the corpus: a button inside the top-bar search field (and Home's "Find papers" field) opens the corpus, or searches it when the field holds text.

![Corpus button in the search bar](wireframes/proposals/corpus-button-1209.png)

### Carry paragraphs and sections between drafts (selected design, plan `plans/carry-between-drafts.md`)

The selected boards for copying or moving a section or a selection of blocks to another draft, in the current layout (Steps panel, draft panel, Agent panel). Sources are in `wireframes/src/carry-between-drafts/`. The sample project's names are used; the figure, table, equation and rejection are illustrative. The section-entry option the owner chose is the ⋯ button beside a heading (board 1).

![1 Start: a section button and a selection bar](wireframes/proposals/carry-between-drafts/1-start-from-section-or-selection.png)

A ⋯ overlay beside the hovered, tapped or focused heading, or a selection bar, starts a carry; the toolbar has a Carry… entry.

![2 Choose the target and the position](wireframes/proposals/carry-between-drafts/2-choose-target-and-position.png)

![3 Review what travels](wireframes/proposals/carry-between-drafts/3-review-what-travels.png)

Text, figures, cited blocks brought along automatically, citekeys (including a paper the target had rejected), a per-file list of dossier writes, and the checks.

![4 Choices to confirm](wireframes/proposals/carry-between-drafts/4-choices-to-confirm.png)

![5 Done, with Undo](wireframes/proposals/carry-between-drafts/5-done-with-undo.png)

![6 The Carries step](wireframes/proposals/carry-between-drafts/6-carries-step.png)

![7 The command line](wireframes/proposals/carry-between-drafts/7-cli-dry-run.png)

![8 A selection in Edit mode](wireframes/proposals/carry-between-drafts/9-selection-in-edit-mode.png)

A selection that starts and ends mid-paragraph becomes the whole blocks it touches.

### Style findings beside the draft (proposal, 2026-12-14)

Not yet selected: drawn for showing `draft style` (Vale) findings in the draft's Edit view, where the author can resolve them on the spot, with a CLI twin. The six findings are real `draft style` output on a copy of the sample project's survey with four tells added; the screens are HTML mockups. Sources are in `wireframes/src/style-findings-in-context/`, rendered with headless Chrome at device scale factor 2.

![1 Today](wireframes/proposals/style-findings-in-context/1-today.png)

Today: whole lines underlined, a plain list below, only after Save.

![2 Proposed: margin cards](wireframes/proposals/style-findings-in-context/2-proposed-margin-cards.png)

Exact words underlined; one card per finding beside its line, with a one-click fix where Vale has one, Edit here, and Dismiss here (kept in the dossier, returns if the sentence changes).

![3 The command line](wireframes/proposals/style-findings-in-context/3-cli-parity.png)

Stable finding ids, and `fix` and `dismiss` verbs (names illustrative).
