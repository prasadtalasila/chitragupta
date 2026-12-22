# 🖥 The webapp

**Terminal twins:** every task page in this section opens by naming the
terminal page it mirrors, and the
[documentation index](../INDEX.md#-terminal-and-webapp-side-by-side)
lists each pair.

Status: **implemented in 9.2.0.**

**Written for** anyone drafting through the browser instead of the
terminal. **Assumed:** a project with a synced corpus
([Import your library](IMPORT-LIBRARY.md)) and a draft or two started.
**Not covered here:** what the agent may do, which is
[APPROVAL-MODEL.md](../APPROVAL-MODEL.md), and each task, which has its
own page:

| Task | Page |
| --- | --- |
| Start the webapp and a first draft | [Quickstart](QUICKSTART.md) |
| Sync and enrich the corpus | [Import your library](IMPORT-LIBRARY.md) |
| Write a survey, chapter, tutorial, report or digest | [Write a draft](WRITING-A-DRAFT.md) |
| Plan the sections and gather the evidence | [Outline and retrieval](OUTLINE-AND-RETRIEVAL.md) |
| Write a book | [Write a book](WRITING-A-BOOK.md) |
| Read, edit and roll back a draft | [Iterating on a draft](DRAFT-ITERATION.md) |
| TL;DR summaries and figures | [TL;DR and figures](FIGURES-AND-TLDR.md) |
| Run the review aids | [Review a draft](REVIEW.md) |
| Snapshot, restore and export | [Back up a draft](BACKUP.md) |
| Explore the topic graph and the citations | [Explore the graph](EXPLORE.md) |

```console
chitragupta webapp --agent claude
```

Open the link it prints. The server listens on the loopback interface
only, and the link carries the token every request needs
([SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md)).

Each button runs one of the CLI's commands, and the console shows the
command a terminal would run. Two actions have no CLI command: handing
a draft to the agent, and saving a file you edited. The census in
[CLI.md](../CLI.md#-where-each-command-lives-in-the-webapp) says where
each command lives.

## 🧭 The shape of every screen

![A draft open on its Content step: the step menu on the left, the
draft in Read with its toolbar in the middle, the console under both
showing a gate run, the Agent pane on the right and the status bar at
the bottom](../images/web/draft-read-desktop.png)

- **The top bar**: the name, which goes Home, and the version (the
  project folder's name is in the name's tooltip); the place switcher,
  **Home | Corpus | Activity**, with the current place filled (below
  1200px it is one button naming the place, which opens the three);
  Activity carries how many drafts have a review older than the draft;
  then the breadcrumb within the place, whose every crumb but the last is
  a link; the search box (`Ctrl+K`), which
  marks the words in the open paper and in the conversation and offers
  citekeys, authors and titles as you type; Help (`F1`), the shortcut
  list (`Ctrl+/`), the theme and the menu.
- **Corpus**, the button at the search box's end, opens Corpus › Papers
  › Ledger, or Corpus › Search for the words in the box. Home's Find a
  paper box has the same button.
- **The work column**: a side pane (a draft's steps, the Corpus menu or
  a paper's results) beside the main pane, with the console under both.
- **The Agent pane**, at full height on the right. Its header names the
  draft the agent may write, or says *Reads only*. The control beside
  **Send** chooses the [model and effort](#-the-agents-model-and-effort).
- **The status bar**: the last sync, how many dossiers have drifted,
  **Health** and **Sync**.

Drag a pane's handle to resize the pane, or focus the handle and press
`←` or `→`. `Enter` on a handle collapses or restores the pane. The
browser keeps the widths.

The cards beside a draft in Edit or Read have a handle of their own,
between the text and the cards. Drag it to widen or narrow the cards,
which stay at least 320 px wide while the text keeps at least 320 px.
Focused, it takes `←` and `→` (2 % of the view's width a press, all the
way with `Shift`), `Home` for as wide as the window allows, `End` for
as narrow as they go, and `Enter` to hide the cards. Double-click it to
set the width back to the minimum. Edit and Read each keep their own
width in the browser. Under 640 px there is no handle: the cards sit
under the text. [Iterating on a draft](DRAFT-ITERATION.md#-step-1-edit-the-file-where-it-is)
describes the cards.

Each side pane's header has a button that hides it: at its right end on
the left pane, at its left end on the Agent pane. A hidden results list,
file list or Agent pane leaves a strip with its name written down it,
which brings it back; the step menu, the Corpus menu and the book's
subway fold to their icon strip. `Ctrl+Shift+8` hides or shows the side
pane and `Ctrl+Shift+9` the Agent pane. The conversation keeps running
while its pane is hidden, and an approval card brings the pane back.

On narrower windows the layout folds:

- **900 to 1199px:** a draft's steps, the Corpus menu and the book's
  subway become an icon strip, one icon per group. An icon opens its
  group in a sheet. A paper's results open in a sheet from a button.
- **Below 900px:** each screen becomes a row of tabs, and the console a
  bar above them. A draft's tabs are Steps, Draft and Agent; its
  dossier's Files, File and Agent; its reviews' Reviews, Report and
  Agent; the Corpus screen's Corpus, View and Agent.

## 🧠 The agent's model and effort

The control beside **Send** in the Agent pane shows the model and effort
the agent runs with. Click it before the first message to choose:

- **Model** lists what the running agent offers. *Agent's own setting*
  leaves the choice to that agent's own config, as in a terminal.
- **Effort** lists the levels the chosen model supports, and is absent
  for a model with none.

The first message fixes both for the conversation. To change them, start
a new conversation, which begins with your last choice selected. The
webapp sends the choice again when the agent restarts and when a reload
resumes the conversation.

If the agent reports a different model from the one you chose, the
conversation says so. Codex names a model only when it starts a thread
or reroutes a turn, so a chosen Codex model is shown as chosen. Without
a list from the agent there is no control, and the agent uses its own
setting.

A model the agent does not list cannot be chosen here. Set it in the
agent's own config: `~/.claude/settings.json`, `~/.codex/config.toml` or
`~/.config/opencode/opencode.json`.

## 📝 A draft and its steps

A draft opens at `#/drafts/<key>?step=&mode=&section=`, in **Read** on
its **Content** step. The key is its dossier's path under
`content/dossiers/`, such as `dt-overview/survey`. Its dossier is at
`#/drafts/<key>/-/dossier` ([Iterating on a draft](DRAFT-ITERATION.md))
and its review reports at `#/drafts/<key>/-/reviews`
([Review a draft](REVIEW.md)). An older `#/draft/<path>` link still
opens the draft.

Home's Continue tree lists each draft once, by genre. Its row opens the
draft; its **Draft**, **Dossier** and **Reviews** chips open the draft,
the dossier and the reviews (a ⋯ menu from 900 to 1199px, a sheet on a
tap below 900px). A drifted dossier's chip says so, and a draft with no
review reports reads "No reviews". A dossier folder whose draft is not
on disk is listed under **Show folders without a draft**. A document
with no dossier goes back Home with a notice, since a dossier is made
from New draft. The webapp remembers the last draft
opened, and the reader's draft selector starts on it.
[Iterating on a draft](DRAFT-ITERATION.md) covers Read, Edit and the
toolbar.

The side pane is the step menu. It lists the steps ticked for this
draft, and a draft starts with the guided ones:

| Group | Guided steps |
| --- | --- |
| Prepare | Scope, Outline |
| Draft | Content, References, Render |
| Review | Style, Text overlap, Report |
| Cost | Tokens |
| Backup | Snapshot, Versions, Roll back, Restore, Reviewer copy |

To change which steps show:

- **Guided** and **Advanced** list the same steps. Advanced adds
  **+ Add a step**, which opens every step in the catalogue with a box
  to tick, and a search that finds a step by its name or its command.
- Ticking a step shows it; unticking hides it, a guided one included.
  **Reset to guided** puts the list back.
- This browser keeps the ticks, per draft.
- The sixth group, **Dossier** (Status, Brief, Check evidence, Acronyms,
  Prune, Style sample, Steering, Figure conventions), shows only once
  one of its steps is ticked.
- A link can name a step that is not ticked. The step then shows,
  marked "Not in your steps", with **Add**.

![+ Add a step open under Advanced: every step in the catalogue by
group, each with a box to tick, the guided ones ticked and marked
"guided", with Reset to guided and Done at the
foot](../images/web/steps-palette-desktop.png)

The steps beyond the guided ones, by group:

| Group | Further steps |
| --- | --- |
| Prepare | Sections, Retrieval, Skeleton, Language |
| Draft | Carries, Evidence sidecar, Figures, Redline, TL;DR |
| Review | Style notes, Figure, Verbatim, Coverage, Provenance, Quotation, Support, Synthesis, Uncited, Union, Authorship, Digest |
| Backup | Declare author, Mark revision, Export |

Each step's mark comes from `draft dossier status --steps`: ✓ done,
▸ current, ○ pending, ◐ filled in but not run yet (Scope, Outline and
Retrieval only, and Pick evidence on a new draft's strip), – not
used, ◌ not recorded by any file, and
? unknown. A screen reader hears the word. A step the status does not
report has no mark.

What a step shows:

- **A file**: Content is the draft; Scope, Sections and Steering are
  the dossier's own files. Each has the toolbar.
- **A row of commands**, one button each, with its options as words in
  a form below. A read prints its answer to the console. A write that
  names a file opens it read-only below the row and offers Download, or
  Open for a PDF. A write to what you authored asks first, in a dialog
  whose focus starts on Cancel.
- **Report**: the filed review agenda ([Review a draft](REVIEW.md)).
- **Render** and **Reviewer copy**: the rendered files.
- **Outline** and **Retrieval**: the outline beside a paper or a search
  ([Outline and retrieval](OUTLINE-AND-RETRIEVAL.md)).
- **Tokens**: what the harness sessions spent on this draft, as `draft
  tokens show --draft <draft> --by session` reports it
  ([CLI.md](../CLI.md#-chitragupta-draft-tokens)). The step menu shows
  the draft's total beside the step's name. The panel gives the total,
  the sessions and harnesses, and the output tokens, then one row per
  session: when it ended, its harness, model, effort and skill, and its
  input, output and total. An effort the harness did not log says *not
  recorded*. A total marked `≥` is a lower bound: no end-of-turn
  hook closed that session, so its last call or two are missing. A turn
  in the agent pane that ends with this draft bound is marked to it by
  the webapp, with no skill, unless a skill marked it during the turn. No
  money amounts are shown. A draft no skill has marked says so, and
  names the command that records it.
- **Carries**: every carry into this draft, newest first, with Undo
  while each still holds, and the files it wrote, the rows it took out
  of `rejected.md`, the choices it took and its snapshots, and a line
  for a carry left unfinished, which the next carry or Undo, or the
  next webapp start, finishes
  ([Carrying a section](DRAFT-ITERATION.md#-carrying-a-section-to-another-draft)).

## 📚 The Corpus screen

The Corpus screen, `#/corpus/<view>`, gathers every corpus command
under a menu of six groups:

| Group | View | What it is |
| --- | --- | --- |
| Papers | Ledger | every paper in the ledger, as a sortable table |
| Papers | Search | the same table for a search, by field |
| Papers | Usage | how the drafts used a paper, a topic or each other ([Where the drafts used a paper](EXPLORE.md#-where-the-drafts-used-a-paper)) |
| Topics | Table, Graph, Path, Disagreements | the topic graph ([Explore the graph](EXPLORE.md)) |
| Citations | Table, Graph | what the corpus cites and what cites it, from an optional file ([Citations](EXPLORE.md#-citations-what-your-corpus-cites-and-what-cites-it)) |
| Cost | Tokens | what the harness sessions spent, grouped by draft, skill, harness or session (below) |
| Maintain | Sync | `corpus sync`, with its options as words; re-parse and remove stale ask first |
| Maintain | Enrich | the enrichment stages, chosen by what each does |
| Maintain | Discover | `corpus discover`: **Ask**, and **Write the overview** to a Markdown file |
| Health | Doctor | `chitragupta doctor` |

![Corpus › Search: the Corpus menu on the left, a search for "digital
twin" listing four papers, the chosen paper's details beside the table
with Open paper, Ask agent and Copy citekey, and the ledger's rows in
the console](../images/web/corpus-search-desktop.png)

Search and Ledger filter by **Status** and by **Collection**, each on
its own line. A long collection name is cut short to the table's width,
with the whole name in its tooltip.

Choosing a row shows its details beside the table. **Open paper** goes
to the reader, `#/paper/<citekey>`:

- the results list on the left;
- the paper's passages beside an outline;
- a draft selector in the paper's header, which starts on the last
  draft opened, or on "Choose a draft". Pick waits until a draft and a
  section are chosen.

The breadcrumb's Search, the ← Results button and `Esc` go back to the
table as you left it.

**Cost › Tokens**, `#/corpus/tokens`, runs `draft tokens show`. The
menu shows the corpus-wide total beside it. The **Group by** buttons
(Draft, Skill, Harness, Session) and the **Draft** list, which narrows
the table to one draft, are kept in the address (`?by=&draft=`). Each
row gives its sessions, input, output and total, with a bar for its
share, and the last row adds them up. Under Draft, a draft's name opens
its Tokens step, and sessions that were never marked (a terminal
session that ran no skill, or an agent-pane conversation that never
had a draft bound) are **unattributed**. The line above the table
names the log and how many lines it holds.

Old addresses still work: `#/corpus` opens Search, `#/topics` and
`#/topics/graph` open Table and Graph, and `#/commands/doctor` opens
Doctor, each keeping its query.

## 🧾 The console

Every command you start adds one entry to the console: the command as
`chitragupta …` with its flags, then the answer as plain text built from
its JSON. For example, Gate adds `$ chitragupta draft gate
content/drafts/…` followed by the gate's files and citations.

- A refusal names the command and gives the core's words.
- Hand to agent, Take back and the agent menu's Roll back have no CLI
  command, so their entries read "webapp: …".
- A sync or enrich is one entry that grows as the job runs.
- **Copy** copies every entry and **Clear** empties the console. A
  reload empties it too.

The console's bar folds it to one line showing the last command. The
browser keeps its height and the fold with the pane widths. A run opens
the console, except below 900px, where the bar marks new output
instead.

The console is the one place the webapp shows flags. Every form names
its options in words.

![A phone-width draft: the toolbar with Side by side disabled and
"Needs more width" beside it, the draft in Read, the console showing a
gate run, and the Steps, Draft and Agent tabs at the
bottom](../images/web/console-narrow.png)

## ⌨ Keyboard shortcuts

On macOS, `Ctrl` becomes `Cmd` in the rows marked *primary*. The pane
keys, the console, the mode switch and the cards use `Ctrl` everywhere,
since macOS takes `Cmd+Shift+3` for a screenshot.

| Keys | What they do |
| --- | --- |
| `Ctrl+K` (primary) | Focus the search bar |
| `Ctrl+Shift+1` | Focus the side pane: the steps, the Corpus menu or the results |
| `Ctrl+Shift+2` | Focus the main pane: the step, the view or the paper |
| `Ctrl+Shift+3` | Focus the Agent pane |
| `Ctrl+Shift+8` | Hide or show the side pane: the steps, the Corpus menu, the results, or a dossier's files or a draft's reviews |
| `Ctrl+Shift+9` | Hide or show the Agent pane |
| `Ctrl+Shift+0` | Go to the home screen |
| ``Ctrl+Shift+` `` | Open or fold the console |
| `Ctrl+Shift+E` | Switch the draft between Read and Edit |
| `Ctrl+Shift+7` | Hide or show the cards beside the draft, in Edit or Read |
| Double-click, or `Enter` on a block | Edit the draft at that line, from Read |
| `F1` | Open Help |
| `Ctrl+/` (primary) | Show this list of shortcuts |
| `Esc` | Close a drawer or dialog, leave a text box, or clear the search; in Edit with nothing unsaved, go back to Read |
| `↑ ↓ Home End Enter` | Move between the Paper pane's passages, and select the focused one |
| `F3 / Shift+F3` | Go to the next or previous search match |
| `Ctrl+Enter` (primary) | Send the message from the prompt box, ask the agent about a focused passage, or run the command whose form has focus |
| `Ctrl+.` (primary) | Stop the agent's turn |
| `↑` | Recall the last message, in an empty prompt box |
| `← →` | Resize the pane, on a resize handle |
| `Enter` | Collapse or restore the pane, on a resize handle |
| `↑ ↓` | Make the console taller or shorter, on its resize handle |

Below 900px the pane keys switch the tab instead. `Ctrl+/` shows this
list in the webapp, drawn from the same table the keys are matched
against.
