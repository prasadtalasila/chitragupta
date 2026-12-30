# 🪟 User interface

Status: **reference.**

The webapp is one page with a side pane, a main pane and an agent. This
page names each part and says what it does. To learn them by using them,
follow the [beginner's tutorial](TUTORIAL.md). The screenshots come from
the [sample project](../examples/README.md).

## 🧭 Basic layout

![A draft open in the webapp with its parts numbered: 1 the top bar, 2
the side pane, 3 the main pane, 4 the cards, 5 the console, 6 the Agent
pane and 7 the status bar](../images/web/ui-layout-desktop.png)

1. **Top bar**: where you are, the search box and Help.
2. **Side pane**: the menu of the place you are in. For a draft it holds
   the steps.
3. **Main pane**: the draft, paper, table or graph you are working on.
4. **Cards**: what the checks found, beside the draft's text.
5. **Console**: each command a button ran, with its answer.
6. **Agent pane**: your conversation with the coding agent.
7. **Status bar**: how fresh the corpus is, and **Sync**.

The top bar, the Agent pane, the console and the status bar stay the
same on every screen. Only the side pane and the main pane change.

## 🔝 Top bar

From left to right:

- **chitragupta** goes Home. The version is beside it
  on a wide window, and in its tooltip on any.
- **Home**, **Corpus**, **Profiles** and **Activity** are the four
  places. The number beside Activity counts the drafts with a review
  older than the draft.
- **The breadcrumb** says where you are. Its earlier parts are links.
- **The search box** (`Ctrl+K`) has a switch. **Find**, the default,
  offers citekeys, authors and titles as you type, and `Enter` shows
  every match in Corpus › Find. **Query** opens the [Query
  page](QUERY.md) for the words in the box, or a saved query like them.
  Below 900px a **Search** button shows and hides the box under the
  page's heading. On Home it starts shown.
- **Connected** says whether the server answers.
- **The theme button** switches between light and dark. Until you first
  press it, the webapp follows your system's setting.
- **Help** (`F1`) opens this documentation beside your work, at the
  section about the screen you are on. **All help** lists every page, and
  **This page** goes back to that section.

## 🏠 Home

![Home: the Start a draft cards on the left, and the Continue tree on the
right, each draft with its drift and stale marks and a ⋯
menu](../images/web/home-desktop.png)

**Start a draft** has a card for each kind of document ([Write a
draft](WRITING-A-DRAFT.md)). **Continue** lists what you have. Where
the two do not fit side by side, in a window under about 1340px with
the Agent pane at its usual width, Continue takes the whole width and
**+ New draft** above it opens the cards. **Restore from a file…** puts
drafts back from a [backup
file](BACKUP.md#restore-from-a-backup-file).

The **Continue** tree lists each draft once, by genre and folder, and
each book. A draft's row opens a dialog with [**Agent**, **Read** and
**Edit**](WRITING-A-DRAFT.md#-step-5-while-it-works); a book's row opens
the [Book screen](WRITING-A-BOOK.md). The row's ⋯
menu opens the draft, its
[**Dossier**](DRAFT-ITERATION.md#-step-2-leave-the-dossier-alone) and
its [**Checks**](REVIEW.md#-the-checks-page). Beside it, *drift* marks
a drifted dossier and opens it, *N stale* counts the reports older than
the draft and opens them, and *current* says that none is. Below 900px a tap
on the row opens a sheet with the same choices. A dossier folder whose
draft is not on disk is under **Show folders without a draft**.

| Address | Opens |
| --- | --- |
| `#/drafts/<key>?step=&mode=&section=` | the draft, in **Read** on its **Content** step unless the link names others |
| `#/drafts/<key>/-/dossier` | its dossier |

The key is the dossier's path under `content/dossiers/`, such as
`dt-overview/survey`. A link to a step or a page that an earlier release
had, such as `#/drafts/<key>/-/reviews`, opens the one that took it over. A
document with no dossier goes back Home: start it from a card to make one.

## 🪜 Side pane: a draft's steps

The side pane is the step menu. It lists the steps ticked for this
draft, and a draft starts with the guided ones:

| Group | Guided steps | Further steps |
| --- | --- | --- |
| Prepare | Scope, Outline | none |
| Draft | Skeleton, Content, Render | Figures, Carries |
| Review | Checks, Style, Report | none |
| Cost | Tokens | none |
| Backup | Versions | none |
| Dossier | none | Working notes, Upkeep |

| Step | What you do there |
| --- | --- |
| Scope | read and edit `scope.md`, and set the draft's language |
| Outline | plan the sections, and [find passages for them](OUTLINE-AND-RETRIEVAL.md) |
| Skeleton | cut and reorder [the points before the prose](WRITING-A-DRAFT.md#-if-you-asked-for-a-skeleton-first) |
| Content | read and edit the draft |
| Render | make [the PDF, Markdown, LaTeX and Word files](WRITING-A-DRAFT.md#-step-6-gate-references-render), and the evidence for reviewers |
| Figures | see, start and check [the draft's figures](FIGURES-AND-TLDR.md#-figures-the-figures-step) |
| Carries | see and undo [the sections carried into this draft](DRAFT-ITERATION.md#-carrying-a-section-to-another-draft) |
| Checks | run [every check](REVIEW.md#-the-checks-page), and read what each last found |
| Style | [check the prose](REVIEW.md#-style-the-prose-and-the-papers-to-write-like), and choose papers to write like |
| Report | work through [the findings of every check in one list](REVIEW.md#-the-agenda-as-one-worklist) |
| Tokens | see what the draft cost (below) |
| Versions | [snapshot, compare, roll back, back up and restore](BACKUP.md) |
| Working notes | read [the section map, the kept evidence and the steering notes](DRAFT-ITERATION.md#-working-notes-and-upkeep) |
| Upkeep | [keep the dossier in step](DRAFT-ITERATION.md#-working-notes-and-upkeep) with the draft and the corpus |

To change which steps show, press **Advanced**, then **+ Add a step**.
Tick a step to show it and untick it to hide it, a guided one included.
The search finds a step by its name, by a command it runs, or by the name
of a step it took over, such as "Snapshot". **Reset to guided** puts the
list back. This browser keeps the ticks, per draft. A link can name a step
that is not ticked; it then shows marked *Not in your steps*, with
**Add**.

![+ Add a step open under Advanced: a search box above the steps, listed
by group, each with a box to tick, the guided ones ticked and marked
"guided"](../images/web/steps-palette-desktop.png)

Each step's mark comes from `draft dossier status --steps`: ✓ done, ▸
current, ○ pending, – not used, ◌ not tracked, for a step that leaves no
file to read, and ? unknown. ◐ is filled in, not run yet, for Scope and
Outline, and ready to expand for Skeleton. **!** on Render means its files
are out of date. A step without a mark is one the status does not report.
**next** marks the step [the Next
line](DRAFT-ITERATION.md#-the-next-line) names.
The References section has no step: its mark is on **References…** in
Content's ⋯ menu.

What a step shows:

- **A file**: Content is the draft, and Scope is the dossier's
  `scope.md`. Each has the [toolbar](DRAFT-ITERATION.md#-the-toolbar).
- **A page of its own**, for each of the others. Results show on the page.
  A write to what you authored asks first, in a dialog whose focus starts
  on Cancel.
- **More**, at the foot of a page, holds the options and commands its
  buttons do not cover, each with a form. Their answers print to the
  console, unless the command files a report the page shows.
- **Tokens**: what the harness sessions spent on this draft, as `draft
  tokens show --draft <draft> --by session` reports it, with one row per
  session. The step menu shows the total beside the step's name. A total
  marked `≥` is a lower bound: the session's last call or two are
  missing. A `*` means it includes what the session did before the run
  started, and a `†` that it was marked from a Codex session whose
  subagent threads were not counted; the notes under the table say so.
  No money amounts are shown
  ([CLI.md](../CLI.md#-chitragupta-draft-tokens)).

## 📄 Main pane: a draft

A draft opens in **Read**. The toolbar above it switches to **Edit** or
**Side by side**, runs **Check citations**, and hands the draft to the
agent. A line under it says how the last check, save or stamp went.
[Iterating on a draft](DRAFT-ITERATION.md#-the-toolbar) has every button.

![Side by side: the editor on the left with its cards below it, the
drawn draft on the right, and the toolbar above
both](../images/web/draft-split-desktop.png)

**The cards** sit in a margin beside the text, each level with the line
it is about: a source to check, a style finding, a sentence with no
citation. Edit shows them. Read keeps them folded to a strip, with a
count for each kind, until you click it. `Ctrl+Shift+7` hides or shows
them. [The cards beside the
text](DRAFT-ITERATION.md#-the-cards-beside-the-text) explains each kind.

## 📚 Corpus

The Corpus screen, `#/corpus/<view>`, gathers every corpus command under
a menu of five groups:

| Group | View | What it is |
| --- | --- | --- |
| Papers | Find | papers by citekey, author or title |
| Papers | Query | what your papers say about a subject ([Query your papers](QUERY.md)) |
| Papers | All papers | every paper in your corpus, as a sortable table |
| Papers | Usage | how the drafts used a paper, a topic or each other ([Where the drafts used a paper](EXPLORE.md#-where-the-drafts-used-a-paper)) |
| Topics | Topics | the topic graph, as a table, a graph or the path between two topics ([Explore the graph](EXPLORE.md)) |
| Topics | Disagreements | topics that are close in meaning but share few papers, or the other way round ([Where the two families disagree](EXPLORE.md#-where-the-two-families-disagree)) |
| Topics | Ask about topics | six questions about topics and papers, answered on the page ([Ask about topics](EXPLORE.md#-ask-about-topics)) |
| Citations | Citations | what the corpus cites and what cites it, from an optional file ([Citations](EXPLORE.md#-citations-what-your-corpus-cites-and-what-cites-it)) |
| Maintain | Sync and enrich | the two jobs, on one page ([Import your library](IMPORT-LIBRARY.md)) |
| Project | Tokens | what the harness sessions spent (below) |
| Project | Doctor | `chitragupta doctor` |

Topics and Citations have a bar at the top of the page that switches
between their views.

![Corpus › Find: the Corpus menu on the left, a search for "digital
twin" listing four papers, and the chosen paper's details in a popup over
the table, with Open paper, Ask agent and Copy
citekey](../images/web/corpus-search-desktop.png)

Find and All papers filter by **Status** and by **Collection**. Click a
row, or press `Enter` on the chosen one, and its details open in [a
popup](EXPLORE.md#-the-details-popup), with a link to each draft that
cites the paper. **Open paper**, or a click on the title in the table,
reads the paper in the popup.

**Open full page** there opens the reader, `#/paper/<citekey>`: the
results on the left, the paper's passages, and an outline to [pick
into](OUTLINE-AND-RETRIEVAL.md#-picking-from-the-reader). **← Results**
or `Esc` goes back to the table as you left it.

**Project › Tokens**, `#/corpus/tokens`, runs `draft tokens show`. **Group
by** takes Draft, Skill, Harness or Session, and the **Draft** list
narrows the table to one draft. A draft's name opens its Tokens step.
Session work that no skill or bound draft marked is **unattributed**,
shown as "not tied to a draft": a session that never marked, what came
before a start line, and what came after the turn of the last mark.

## 👥 Profiles

**Profiles**, `#/profiles/readers/cards`, lists the reader cards. A card
describes one kind of reader: which terms they use freely, which need a
reminder and which an explanation. A **sample** comes with chitragupta
and is never changed; press **Copy to edit** and name the copy to make
one of your own. **New card…** asks who the reader is and fills the
agent's box, for you to send.

Your own card opens in an editor with two views of the same text:

- **Sections** has a box for each part of the card. Type a term and press
  `Enter` to add it to a list; the × beside a term takes it out.
- **Markdown** is the file itself. While it has a problem, the page lists
  each one with its line, and Sections is off until they are mended.

**Save** checks the card first. If the file changed on disk since you
opened it, nothing is written over: you compare the two texts and choose.
**Ask agent to revise…** fills the agent's box, and **Delete…** asks
first.

## 🗓 Activity

**Activity** lists every draft on one screen, with its step, its
citation check and which reviews are out of date ([Review a
draft](REVIEW.md#-activity-every-draft-at-once)).

## 🧾 Console

Every command you start adds one entry to the console: the command as
`chitragupta …` with its flags, then the answer as plain text built from
its JSON. A refusal names the command and gives the core's words. Hand
to agent, Take back and the agent menu's Roll back have no CLI command,
so their entries read "webapp: …".

**Copy** copies every entry and **Clear** empties the console, as a
reload does.

The console starts folded to one bar that shows the last command. Press
**Console** to open it; the browser keeps your choice. **Check
citations**, **Save** and **Stamp** say their result
[under the draft's toolbar](DRAFT-ITERATION.md#-the-result-line) and only
mark the bar. A run whose answer has no other place, such as a read
under Advanced, opens the console, except below 900px, where the bar
marks new output instead.

![A narrow window: the toolbar as one row ending in ⋯, the draft in
Read, the console showing a gate run, and the Steps, Draft
and Agent tabs at the bottom](../images/web/console-narrow.png)

## 🤖 Agent pane

The header names the draft the agent may write, or says *Reads only*.
**Hand to agent**, on a draft, lets it write that draft. For anything
else that changes the project, it asks you first with a card
([APPROVAL-MODEL.md](../APPROVAL-MODEL.md)). Type under **Message the
agent** and press **Send**. The pencil in the header starts a new
conversation.

![A draft handed to the agent: Side by side and Edit are off, and the line
under the toolbar says why, "The agent is writing this draft. Take it back
to edit it.", with a Take back button; the Agent pane's header names the
draft it writes](../images/web/agent-desktop.png)

### 🧠 The agent's model and effort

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

## 📊 Status bar

The status bar gives the time of the last sync, such as "Last sync at 25
Dec 2026, 09:24", how many dossiers have drifted, **Health** and
**Sync**. While a sync runs, its progress takes the place of the time:
"Syncing 2 of 5". An enrich shows its progress beside the time. Click the
progress, or **Sync**, to open the **Sync and enrich** page. **Health**
opens **All papers** in numbers, what drifted in each dossier, and a link to
Doctor.

## ↔ Resize and hide panes

![The same draft with the side pane and the Agent pane hidden: each is a
narrow strip at its edge, and the draft has the width between
them](../images/web/ui-hidden-panes-desktop.png)

To resize a pane, drag its handle, or focus the handle and press `←` or
`→`. `Enter` collapses or restores the pane. A click or a tap on the
handle offers **Reset width** and **Hide pane**, or **Show pane** when it
is hidden. The browser keeps the widths. The cards beside a draft
have [a handle of their
own](DRAFT-ITERATION.md#-the-cards-beside-the-text).

The button in a side pane's header hides it, as `Ctrl+Shift+8` does;
`Ctrl+Shift+9` hides the Agent pane. A hidden pane leaves a strip that
brings it back. For the steps, the Corpus menu and a book's pipeline, the
strip is an arrow above a row of icons. The arrow opens the pane. An icon
opens it at that group; in a book's pipeline it shows that stage. The
conversation keeps running while its pane is hidden, and a card that
waits for your answer opens the pane.

## 📱 Narrow windows

On narrower windows the layout folds:

- **900 to 1199px:** the steps, the Corpus menu and a book's pipeline
  become the icon strip. The arrow opens all of it in a drawer, and an
  icon of the steps or the menu only its group. The place switcher
  becomes one button that names the place.
- **Below 900px:** each screen becomes a row of tabs, the Agent always
  last, and the console a bar above them. A draft opens on its **Draft**
  tab, with its steps on the **Steps** tab beside it. A draft's
  toolbar puts what its row has no room for in a **⋯** menu, as it does
  at every width.

## ⏭ Next steps

- [Beginner's tutorial](TUTORIAL.md): use these parts on a sample
  project.
- [Keyboard shortcuts](KEYBOARD-SHORTCUTS.md): reach them without the
  mouse.
- [Webapp cheat sheet](CHEATSHEET.md): find the button for a task.
