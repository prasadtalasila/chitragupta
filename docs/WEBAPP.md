# 🖥 The webapp

Status: **implemented in 9.2.0.**

**Written for** anyone drafting through the browser instead of the
terminal. **Assumed:** a project with a synced corpus
([ZOTERO.md](ZOTERO.md)) and a draft or two started.
**Not covered here:** what the agent may do, which is
[APPROVAL-MODEL.md](APPROVAL-MODEL.md), and the Topics views, which are
[EXPLORE-WEB.md](EXPLORE-WEB.md).

```console
chitragupta webapp
```

Open the link it prints. The server listens on the loopback interface
only, and the link carries the token every request needs
([SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md)).
A button runs one of the CLI's commands, and the console shows the
command a terminal would run; handing a draft to the agent and saving a
file you edited are the webapp's own. The census in
[CLI.md](CLI.md#-where-each-command-lives-in-the-webapp) says where each
command lives.

## 🧭 The shape of every screen

- **The top bar**: the name, which goes Home; the breadcrumb; the search
  box (`Ctrl+K`), which marks the words in the open paper and in the
  conversation and offers citekeys, authors and titles as you type;
  Help (`F1`), the shortcut list (`Ctrl+/`), the theme and the menu.
- **The work column**: a side pane (a draft's steps, the Corpus menu or
  a paper's results) beside the main pane, with the console under both.
- **The Agent pane**, at full height on the right. Its header names the
  draft the agent may write, or says *Reads only*.
- **The status bar**: the last sync, how many dossiers have drifted,
  **Health** and **Sync**.

Each pane's handle resizes it with the mouse or with `←` and `→`, and
`Enter` on a handle collapses or restores the pane. Widths are kept in
the browser.

From 900 to 1199px a draft's steps, the Corpus menu and the book's
subway become an icon strip, one icon per group, whose icons open that
group in a sheet; a paper's results open in a sheet from a button. Below
900px each screen is a row of tabs (a draft's are Steps, Draft and
Agent; the Corpus screen's are Corpus, View and Agent), and the console
is a bar above them.

## 📝 A draft

`#/draft/<path>?step=&mode=&section=` opens a draft in **Read** on its
**Content** step. Home's Continue list and its New draft cards lead
there; a document with no dossier goes back Home with a notice, since a
dossier is made from New draft. The last draft opened is remembered, and
the reader's draft selector starts on it.

### Read, Edit and Side by side

- **Read** draws Markdown with its math (KaTeX, as MathML) and its
  figures, which come through their own route. A citation is a chip
  showing the citekey; hover or focus shows the paper's title from the
  ledger. After a Gate, a citekey the gate did not know is marked. A
  `.tex` draft shows its source, highlighted and read-only, with its
  math drawn and its section lines styled as headings. HTML comments in
  a Markdown draft are not shown. A link such as `[see](#methods)`
  scrolls to and focuses the heading with that identifier, as Pandoc
  makes it or as a `{#methods}` after the heading names it; a link to
  no heading does nothing.
- **Edit** is the editor in the same pane. A draft saves through the
  citation gate, and a failing gate's citekey shows at its line. A
  dossier file saves with no gate. Unsaved text survives a switch to
  Read and back. **Discard**, beside Save while there is unsaved text,
  asks first, then drops it and loads the saved file again.
- **⫼ Side by side** shows Edit on the left and Read on the right,
  scrolled together, and Read refreshes on Save. It needs two halves of
  at least 380px; where they do not fit, the two become tabs, and the
  button says "Needs more width".

To switch: the toolbar; a double-click in Read, or `Enter` on a focused
paragraph, which opens Edit at that line; `Ctrl+Shift+E`; and `Esc` in
Edit with nothing unsaved, which goes back to Read.

### The toolbar

On every step that shows a file, in this order:

| Button | What it does |
| --- | --- |
| ⫼ Side by side, Read, Edit | the mode switch above |
| Gate | runs `draft gate`; the console shows the result, and Read marks the citekeys it did not know |
| Stamp | `draft dossier stamp`, after a confirmation |
| Hand to agent | lets the agent write this draft |

Once the draft is handed over, **Hand to agent** becomes the menu
**Agent writes ▾**, with **Take back** and **Roll back…**
([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-rolling-back-a-webapp-session)).
On another draft's toolbar the button stays, with the note "The agent
writes …", and moves the grant after a confirmation naming both drafts.
Gate and Stamp show their mark from the draft's steps.

### The steps

The side pane is the step menu, which lists the steps ticked for this
draft. A draft starts with the guided ones:

| Group | Guided steps |
| --- | --- |
| Prepare | Scope, Outline |
| Draft | Content, References, Render |
| Review | Style, Text overlap, Report |
| Backup | Snapshot, Versions, Restore, Reviewer copy |

**Guided** and **Advanced** list the same steps; Advanced adds **+ Add a
step**, which opens every step in the catalogue with a box to tick, and
a search that finds a step by its name or its command. Ticking shows a
step and unticking hides it, a guided one included; **Reset to guided**
puts the list back. The ticks are kept in this browser, per draft. The
fifth group, **Dossier** (Status, Brief, Check evidence, Acronyms,
Prune, Style sample, Steering), shows only once one of its steps is
ticked. A link can name a step that is not ticked: it shows, marked "Not
in your steps", with **Add**.

A step's mark comes from `draft dossier status --steps`: ✓ done, ▸
current, ○ pending, – not used, ◌ not recorded by any file, and ? unknown,
each with its word for a screen reader. A step the status does not
report shows no mark.

What a step shows:

- **A file**: Content is the draft; Scope, Sections and Steering are
  the dossier's own files. Each has the toolbar.
- **A row of commands**, one button each, with its options as words in
  a form below. A read prints its answer to the console. A write that
  names a file opens it read-only below the row and offers Download, or
  Open for a PDF. A write to what you authored asks first, in a dialog
  whose focus starts on Cancel.
- **Report**: the filed review agenda, with **Show the agenda**,
  **Rerun the agenda**, **Recheck the agenda** once one is filed, and
  **Accept finding** on each finding.
- **Render** and **Reviewer copy**: the rendered files. Render offers its
  format as PDF, LaTeX, Markdown or Word; Reviewer copy writes the
  redline.
- **Outline** and **Retrieval**, below.

### Outline, Retrieval and Pick

Both split the pane: the outline on the right, and on the left a paper
(Outline) or the passages a search found (Retrieval). The outline shows
each section's brief, claims, queries and picks, and the problems
`draft dossier outline` reports. A pick whose citekey the ledger does not
hold is marked "Not in the ledger". With no `outline.md` it offers a
link to Prepare › Skeleton, which writes it. Clicking a section makes it
the cursor (`?section=`), and every Pick files into that section. The
outline's own Read, Edit and Side by side sit in its header, so
`outline.md` is edited like any other dossier file and checked again
after each save.

- **Prepare › Outline**: find a paper by citekey, author or title,
  then pick from its passages. Each passage's **Pick → *section***
  files it at once: a toast says where, the console shows the command,
  and the outline reloads.
- **Prepare › Retrieval**: the **Query** box offers the cursor
  section's queries, or takes another, and runs `draft retrieve search`
  over paragraphs. Each paragraph shows its paper, page and text, with
  Pick, **Read the paper** and **Evidence**. Searching asks for no
  confirmation. **Add to *section*'s queries** shows while the box
  holds a query the section does not declare; it asks first, then
  writes the query into `outline.md`.

Pick is disabled, with the reason, while the outline has unsaved edits
or no section is chosen. With unsaved edits, the outline's sections and
Retrieval say "Save or discard the outline first" beside **Discard
outline changes**, which asks first, drops the edits and enables Pick
and Add again; `outline.md` is not written. Where two halves of 380px
do not fit, the split becomes the tabs Paper | Outline.

## 📚 The Corpus screen

`#/corpus/<view>` gathers every corpus command, under a menu of four
groups:

| Group | View | What it is |
| --- | --- | --- |
| Papers | Ledger | every paper in the ledger, as a sortable table |
| Papers | Search | the same table for a search, by field |
| Topics | Table, Graph, Path, Disagreements | the topic graph ([EXPLORE-WEB.md](EXPLORE-WEB.md)) |
| Maintain | Sync | `corpus sync`, with its options as words; re-parse and remove stale ask first |
| Maintain | Enrich | the enrichment stages, chosen by what each does |
| Maintain | Discover | `corpus discover`: **Ask**, and **Write the overview** to a Markdown file |
| Health | Doctor | `chitragupta doctor` |

A row's details sit beside the table. Opening a paper goes to the
reader, `#/paper/<citekey>`: the results list on the left, the paper's
passages beside an outline, and a draft selector in the paper's header.
It starts on the last draft opened, or "Choose a draft"; Pick waits for
a draft and a section. The breadcrumb's Search, the ← Results button and
`Esc` go back to the table as you left it.

Old addresses still work: `#/corpus` opens Search, `#/topics` and
`#/topics/graph` open Table and Graph, and `#/commands/doctor` opens
Doctor, each keeping its query.

## 📕 The Book screen

`#/book/<book>` draws a book's pipeline as a subway of stops, each with
its panel. Beside each stop's status and its actions (Sign the outline,
Accept chapter), a row of commands runs the book's own:

| Stop | Commands |
| --- | --- |
| Spec | Seed the chapters, Align |
| Chapters | Contract, Status |
| Assemble | Build, Build the back matter, Build the index, Check, Excerpt |

Starting a book is Home's New draft, since `draft spec init` refuses a
book that exists.

## 🧾 The console

Every command a person starts appends one entry: the command as
`chitragupta …` with its flags, then the answer as plain text built from
its JSON. A refusal names the command and gives the core's words. Hand
to agent, Take back and Roll back have no CLI command, so their entries
read "webapp: …". A sync or enrich is one entry that grows as the job
runs. **Copy** copies every entry, **Clear** empties the console, and
nothing is kept after a reload.

The console's bar folds it to one line showing the last command; its
height and the fold are kept with the pane widths. A run opens it,
except below 900px, where the bar marks new output instead. The
console is the one place the webapp shows flags; every form names its
options in words.

## ⌨ Keyboard shortcuts

`Ctrl` is `Cmd` on macOS for the rows marked *primary*; the pane keys,
the console and the mode switch use `Ctrl` everywhere, since macOS
takes `Cmd+Shift+3` for a screenshot.

| Keys | What they do |
| --- | --- |
| `Ctrl+K` (primary) | Focus the search bar |
| `Ctrl+Shift+1` | Focus the side pane: the steps, the Corpus menu or the results |
| `Ctrl+Shift+2` | Focus the main pane: the step, the view or the paper |
| `Ctrl+Shift+3` | Focus the Agent pane |
| `Ctrl+Shift+0` | Go to the home screen |
| ``Ctrl+Shift+` `` | Open or fold the console |
| `Ctrl+Shift+E` | Switch the draft between Read and Edit |
| Double-click, or `Enter` on a block | Edit the draft at that line, from Read |
| `F1` | Open Help |
| `Ctrl+/` (primary) | Show the list of shortcuts |
| `Esc` | Close a drawer or dialog, leave a text box, or clear the search; in Edit with nothing unsaved, go back to Read |
| `↑ ↓ Home End Enter` | Move between the Paper pane's passages, and select the focused one |
| `F3`, `Shift+F3` | Go to the next or previous search match |
| `Ctrl+Enter` (primary) | Send the prompt, ask the agent about a focused passage, or run the command whose form has focus |
| `Ctrl+.` (primary) | Stop the agent's turn |
| `↑` | Recall the last message, in an empty prompt box |
| `←` `→` | Resize the pane, on a resize handle |
| `Enter` | Collapse or restore the pane, on a resize handle |
| `↑` `↓` | Make the console taller or shorter, on its resize handle |

Below 900px the pane keys switch the tab instead. `Ctrl+/` shows this
list in the webapp, from the same table the keys are matched against.
