# 🖥 The webapp

**Terminal twins:** every task page in this section opens by naming the
terminal page it mirrors, and the
[documentation index](../INDEX.md#-terminal-and-webapp-side-by-side)
lists each pair.

Status: **reference.**

This page describes what every screen shares, and assumes a project with
a synced corpus ([Import your library](IMPORT-LIBRARY.md)).
[APPROVAL-MODEL.md](../APPROVAL-MODEL.md) says what the agent may do,
and each task has its own page:

| Task | Page |
| --- | --- |
| Start the webapp and a first draft | [Quickstart](QUICKSTART.md) |
| Sync and enrich the corpus | [Import your library](IMPORT-LIBRARY.md) |
| Write a survey, chapter, tutorial, report or digest | [Write a draft](WRITING-A-DRAFT.md) |
| Ask your papers a question, and keep the answer | [Query your papers](QUERY.md) |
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

Each button runs one of the CLI's commands ([where each
lives](../CLI.md#-where-each-command-lives-in-the-webapp)). Handing a
draft to the agent, saving a file you edited, and asking the agent for a
[summary](QUERY.md#-step-2-summarise) or a
[rewrite](DRAFT-ITERATION.md#-rewriting-words-you-select) have no CLI
command.

## 🧭 The shape of every screen

![A draft open on its Content step: the step menu on the left, the
draft in Read with its toolbar in the middle, the console under both
showing a gate run, the Agent pane on the right and the status bar at
the bottom](../images/web/draft-read-desktop.png)

- **The top bar** holds the name, which goes Home, and the version; the
  place switcher, **Home | Corpus | Activity**; the breadcrumb, whose
  earlier crumbs are links; the search box (`Ctrl+K`); whether the
  server is **Connected**; the theme; and Help (`F1`). The number beside
  Activity counts the drafts with a review older than the draft.
- **The search box** has a switch. **Find**, the default, offers
  citekeys, authors and titles as you type, and `Enter` shows every match
  in Corpus › Find. **Query** opens the [Query page](QUERY.md) for the
  words in the box, or a saved query like them.
- **The side pane** (a draft's steps, the Corpus menu, a paper's
  results) and **the main pane** share the middle, with the console
  under both.
- **The Agent pane** is on the right. Its header names the draft the
  agent may write, or says *Reads only*. The control beside **Send**
  chooses the [model and effort](#-the-agents-model-and-effort).
- **The status bar** gives the last sync, how many dossiers have
  drifted, **Health** and **Sync**. **Health** opens what the ledger
  holds, what drifted in each dossier, and a link to Doctor.

To resize a pane, drag its handle, or focus the handle and press `←` or
`→`. `Enter` collapses or restores the pane, and a double-click sets the
default width. The browser keeps the widths. The cards beside a draft
have [a handle of their
own](DRAFT-ITERATION.md#-the-cards-beside-the-text).

The button in a side pane's header hides it, as `Ctrl+Shift+8` does;
`Ctrl+Shift+9` hides the Agent pane. A hidden pane leaves a strip that
brings it back: its name, or for the steps, the Corpus menu and a book's
pipeline, one icon per group. The conversation keeps running while its
pane is hidden, and a card that waits for your answer opens the pane.

On narrower windows the layout folds:

- **900 to 1199px:** the steps, the Corpus menu and a book's pipeline
  become the icon strip, and an icon opens its group in a drawer. The
  place switcher becomes one button that names the place.
- **Below 900px:** each screen becomes a row of tabs, the Agent always
  last, and the console a bar above them.

## 🧠 The agent's model and effort

Click the control beside **Send** before the first message to choose:

- **Model** lists what the running agent offers. *Agent's own setting*
  leaves the choice to that agent's own config, as in a terminal.
- **Effort** lists the levels the chosen model supports, and is absent
  for a model with none.

The first message fixes both for the conversation. To change them, start
a new conversation, which begins with your last choice selected.

If the agent reports a different model from the one you chose, the
conversation says so; Codex reports one only when it starts a thread or
reroutes a turn. An agent that lists no models has no control, and uses
its own setting.

To run a model the agent does not list, set it in the agent's own
config: `~/.claude/settings.json`, `~/.codex/config.toml` or
`~/.config/opencode/opencode.json`.

## 📝 A draft and its steps

Home's **Continue** tree lists each draft once, by genre and folder, and
each book. A draft's row opens a dialog with [**Agent**, **Read** and
**Edit**](WRITING-A-DRAFT.md#-step-5-while-it-works); a book's row opens
the [Book screen](WRITING-A-BOOK.md). The row's chips open the
**Draft**, its
[**Dossier**](DRAFT-ITERATION.md#-step-2-leave-the-dossier-alone) and
its [**Reviews**](REVIEW.md#-the-review-page), and say *drift* for a
drifted dossier, *N stale* or *current* for the reviews, and *No
reviews* where none is filed. On narrower windows the chips are a ⋯
menu, then a sheet that a tap on the row opens. A dossier folder whose
draft is not on disk is under **Show folders without a draft**.

| Address | Opens |
| --- | --- |
| `#/drafts/<key>?step=&mode=&section=` | the draft, in **Read** on its **Content** step unless the link names others |
| `#/drafts/<key>/-/dossier` | its dossier |
| `#/drafts/<key>/-/reviews` | its review reports |

The key is the dossier's path under `content/dossiers/`, such as
`dt-overview/survey`. A document with no dossier goes back Home: start
it from a card to make one.

The side pane is the step menu. It lists the steps ticked for this
draft, and a draft starts with the guided ones:

| Group | Guided steps | Further steps |
| --- | --- | --- |
| Prepare | Scope, Outline | Sections, Retrieval, Language |
| Draft | Skeleton, Content, References, Render | Carries, Evidence sidecar, Figures, Redline, TL;DR |
| Review | Style, Text overlap, Report | Style notes, Figure, Verbatim, Coverage, Provenance, Quotation, Support, Synthesis, Uncited, Union, Authorship, Digest |
| Cost | Tokens | none |
| Backup | Snapshot, Versions, Roll back, Restore, Reviewer copy | Declare author, Mark revision, Export |
| Dossier | none | Status, Brief, Check evidence, Acronyms, Prune, Skeleton stage, Style sample, Steering, Figure conventions |

To change which steps show, press **Advanced**, then **+ Add a step**.
Tick a step to show it and untick it to hide it, a guided one included;
the search finds a step by its name or its command, and **Reset to
guided** puts the list back. This browser keeps the ticks, per draft. A
link can name a step that is not ticked; it then shows marked *Not in
your steps*, with **Add**.

![+ Add a step open under Advanced: a search box above the steps, listed
by group, each with a box to tick, the guided ones ticked and marked
"guided"](../images/web/steps-palette-desktop.png)

Each step's mark comes from `draft dossier status --steps`: ✓ done, ▸
current, ○ pending, – not used, ◌ not recorded by any file and ?
unknown. ◐ is filled in, not run yet, for Scope, Outline and Retrieval,
and ready to expand for Skeleton.
**!** on Render means its files are out of date. A step without a mark
is one the status does not report.

What a step shows:

- **A file**: Content is the draft; Scope, Sections and Steering are the
  dossier's own files. Each has the
  [toolbar](DRAFT-ITERATION.md#-the-toolbar).
- **A row of commands**, one button each, with its options as words in a
  form below. A read prints its answer to the console. A write that
  names a file opens it read-only below the row and offers **Download**,
  or **Open** for a PDF. A write to what you authored asks first, in a
  dialog whose focus starts on Cancel.
- **A view of its own**: [Outline and
  Retrieval](OUTLINE-AND-RETRIEVAL.md),
  [Skeleton](WRITING-A-DRAFT.md#-if-you-asked-for-a-skeleton-first),
  [Render](WRITING-A-DRAFT.md#-step-6-gate-references-render),
  [Report](REVIEW.md#-the-agenda-as-one-worklist),
  [Versions](BACKUP.md#-compare-two-versions) and
  [Carries](DRAFT-ITERATION.md#-carrying-a-section-to-another-draft).
- **Tokens**: what the harness sessions spent on this draft, as `draft
  tokens show --draft <draft> --by session` reports it, with one row per
  session. The step menu shows the total beside the step's name. A total
  marked `≥` is a lower bound: the session's last call or two are
  missing. No money amounts are shown
  ([CLI.md](../CLI.md#-chitragupta-draft-tokens)).

## 📚 The Corpus screen

The Corpus screen, `#/corpus/<view>`, gathers every corpus command under
a menu of five groups:

| Group | View | What it is |
| --- | --- | --- |
| Papers | Find | papers by citekey, author or title |
| Papers | Query | what your papers say about a subject ([Query your papers](QUERY.md)) |
| Papers | Ledger | every paper in the ledger, as a sortable table |
| Papers | Usage | how the drafts used a paper, a topic or each other ([Where the drafts used a paper](EXPLORE.md#-where-the-drafts-used-a-paper)) |
| Topics | Table, Graph, Path, Disagreements | the topic graph ([Explore the graph](EXPLORE.md)) |
| Citations | Table, Graph | what the corpus cites and what cites it, from an optional file ([Citations](EXPLORE.md#-citations-what-your-corpus-cites-and-what-cites-it)) |
| Maintain | Sync, Enrich | the two jobs ([Import your library](IMPORT-LIBRARY.md)) |
| Maintain | Discover | `corpus discover`: **Ask**, and **Write the overview** to a Markdown file |
| Project | Tokens | what the harness sessions spent (below) |
| Project | Doctor | `chitragupta doctor` |

![Corpus › Find: the Corpus menu on the left, a search for "digital
twin" listing four papers, and the chosen paper's details beside the
table with Open paper, Ask agent and Copy
citekey](../images/web/corpus-search-desktop.png)

Find and Ledger filter by **Status** and by **Collection**. Choosing a
row shows its details beside the table, with a link to each draft that
cites the paper. **Open paper**, or a double-click on the row, opens the
reader, `#/paper/<citekey>`: the results on the left, the paper's
passages, and an outline to [pick
into](OUTLINE-AND-RETRIEVAL.md#-picking-from-the-reader). **← Results**
or `Esc` goes back to the table as you left it.

**Project › Tokens**, `#/corpus/tokens`, runs `draft tokens show`. **Group
by** takes Draft, Skill, Harness or Session, and the **Draft** list
narrows the table to one draft. A draft's name opens its Tokens step.
Sessions that no skill or bound draft marked are **unattributed**.

## 🧾 The console

Every command you start adds one entry to the console: the command as
`chitragupta …` with its flags, then the answer as plain text built from
its JSON. A refusal names the command and gives the core's words. Hand
to agent, Take back and the agent menu's Roll back have no CLI command,
so their entries read "webapp: …".

**Copy** copies every entry and **Clear** empties the console, as a
reload does. The bar folds it to one line showing the last command. A
run opens the console, except below 900px, where the bar marks new
output instead.

![A narrow window: the toolbar with Side by side disabled and "Needs
more width" beside it, the draft in Read, the console showing a gate
run, and the Steps, Draft and Agent tabs at the
bottom](../images/web/console-narrow.png)

## ⌨ Keyboard shortcuts

On macOS, `Ctrl` becomes `Cmd` in the rows marked *primary*, and stays
`Ctrl` in the rest.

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
| `Shift+click`, or `Enter` on a citekey | Open the cited paper at the passage matched to that sentence |
| `F1` | Open Help |
| `Ctrl+/` (primary) | Show this list of shortcuts |
| `Esc` | Close a drawer or dialog, leave a text box, or clear the search; in Edit with nothing unsaved, go back to Read |
| `↑ ↓ Home End Enter` | Move between the Paper pane's passages, and select the focused one |
| `F3 / Shift+F3` | Go to the next or previous marked word, in a paper opened from a query |
| `Ctrl+Enter` (primary) | Send the message from the prompt box, ask the agent about a focused passage, or run the command whose form has focus |
| `Ctrl+.` (primary) | Stop the agent's turn |
| `↑` | Recall the last message, in an empty prompt box |
| `← →` | Resize the pane, on a resize handle |
| `Enter` | Collapse or restore the pane, on a resize handle |
| `↑ ↓` | Make the console taller or shorter, on its resize handle |

Below 900px the pane keys switch the tab instead. `Ctrl+/` shows this
list in the webapp.
