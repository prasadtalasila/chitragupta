# issue-assets/webapp-layout

Images and their HTML sources for the webapp layout decisions in issues #1261 and #1274.
Not part of any release.

This page shows **the selected wireframes, one per page of the webapp**, in the order a person meets them. They agree with each other and with #1261's body as of 2026-12-01. They are rendered from `wireframes/src/selected.html#<board>` (boards `SL`, `AC`, `E1`, `E3`, `R1`, `BK`, `A3`, `D2`, `WR`) and `wireframes/src/selected-outline.html`, with headless Chrome at device scale factor 2. Each board shows 1440, 1024 and 375 px unless it says otherwise. The options that were not chosen are listed at the end.

## Landing: new draft and continue

![Landing](wireframes/selected/01-landing.png)

The first page. A paper search sits on top. Genre cards start a new draft (Book is the dashed card), and a Continue list with Drafts, Dossiers and Reviews tabs reopens work in progress. A corpus health strip along the bottom shows the paper count, the last sync and any drifted dossiers. Its Sync button is shown disabled until the job runner exists. Below 900px the page keeps only the Continue list, a "+ New" button and a one-line health summary.

## Outline screen: Corpus, Paper and Agent

![Outline screen](wireframes/selected/02-outline-screen.png)

The working screen for finding passages:
- **Corpus** lists the ledger, filtered by the top-bar search.
- **Paper** shows the parsed text one passage per block, with lines capped at 80 characters.
- **Agent** holds the long-running conversation.

**Ask agent** sends a passage to the prompt with its citekey and page. **Pick** is shown disabled until picks are built. The top bar carries the draft selector, the harness, the search, the connection state, the theme toggle and Help. Below 900px the panes become tabs. Loading, error, empty and server-stopped states are drawn at the bottom.

## The approval card

![Approval card](wireframes/selected/03-approval-card.png)

When the agent asks to do something its current scope does not cover, a card blocks the Agent pane until you answer. It never times out. The card shows the exact command, the draft it touches, why it asks, and the agent's last words. For a first write to a draft the answers are Once, For this draft, For this conversation, or Deny; "For this draft" lets the same conversation keep drafting. A sign-off card (phone) states what is recorded, and offers only Once or Deny.

## Corpus explorer

![Corpus explorer](wireframes/selected/04-corpus-explorer.png)

A full-width search over the corpus. One box has an All / Citekey / Author / Title switch, and the results are a sortable table. The selected paper's details sit beside the table: its status, passages, figures, the drafts that cite it, Open paper, and Ask agent. At 900–1199px the details slide in as a sheet. Below 900px the table turns into cards, and tapping one opens its details full screen.

## Quick-find palette

![Quick-find palette](wireframes/selected/05-quick-find.png)

`Ctrl K` opens a palette from any page. As you type, matches are grouped into Citekeys, Authors and Titles. Choosing a paper opens it; choosing an author opens a page listing their papers. The Agent pane stays visible on desktop. Below 900px the palette becomes a full-screen search page with the same groups.

## Opening a paper from the explorer

![Paper from the explorer](wireframes/selected/06-paper-from-explorer.png)

Opening a paper narrows the results table to a list column. The reader takes the middle, and the Agent stays on the right. The reader is the same Paper component as the outline screen. ↑ and ↓ in the list move to the next paper without closing the reader. At 900–1199px the list moves into a drawer with Prev and Next. Below 900px the reader opens full screen, and ← returns to the results.

## Going back to the results

![Back to the results](wireframes/selected/07-back-to-results.png)

There are three ways back, and each returns to the same query, filters, scroll position and selected row:
- **← Results**, or `Esc`;
- **⤢ Table** on the list's header;
- the top-bar breadcrumb, or the browser's Back.

The paper you had open stays selected in the table, with its details beside it. On a phone, ← in the top bar returns to the results.

## Draft steps: the checklist rail

![Draft steps](wireframes/selected/08-draft-steps.png)

A draft's home. The rail lists the genre's steps and each step's sub-tasks, marked done, current or pending, with the commands they run and the findings counts on later steps. The current step's screen fills the middle (here, picking passages for the outline), and the Agent stays on the right. At 900–1199px the rail moves behind a Steps button. Below 900px the checklist is the screen, and Continue opens the current sub-task.

## Book: the pipeline subway

![Book subway](wireframes/selected/09-book-subway.png)

A book's progress drawn top to bottom:
- Spec, then Sign-off 1;
- Chapters, each branching off with its own state;
- Assemble, then Sign-off 2.

The selected stop's panel fills the middle. For a chapter it shows that chapter's own steps, gate and agenda counts. At 900–1199px the subway keeps only its stops and chapter dots. Below 900px the subway is the screen, and a selected stop opens as a bottom sheet.

## Write actions, shown disabled

![Write actions disabled](wireframes/selected/10-write-actions-disabled.png)

How the draft-steps and book screens look before their write routes exist. Read actions work now: Check outline, Gate, Spec status, Show outline. Write actions (Snapshot, Render, Sign the outline, Accept chapter, Assemble) keep their place but are disabled. Hovering one says only "Not yet available in the webapp"; nothing on the page names an issue or a PR. Meanwhile the agent can still do these, after an approval card.

## Options considered and not chosen

The older boards stay for the record. They predate some of the decisions above, for example Pick drawn as active.
- `wireframes/screens/`: landing H2 and H3 (H3's footer was kept), explorer E2, readers R2 and R3, draft rails A1 and A2, and book layouts D1 and D3. Each was rendered from `wireframes/src/screens.html#<board>` at device scale factor 4.
- `wireframes/options/`: the three write-action options for #1343. Option 1 was chosen, without its note naming issues.
- `wireframes/wireframes.png`, `breakpoints.png`, `container-queries.png`, `search-alternatives.png` and `docs-ideas.png` are the earlier layout studies behind #1261's layout decisions.
