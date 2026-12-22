# ✍ Iterating on a draft in the webapp

**Terminal twins:** [Iterating on a draft](../DRAFT-ITERATION.md) and
[Hand-editing a draft](../USER-EDITS.md).

Status: **how-to.**

**Written for** an author changing a draft that exists, by asking the
agent or by editing it themselves in the browser. **Assumed:** a draft
with a dossier ([Write a draft](WRITING-A-DRAFT.md)). **Not covered
here:** why the revision loop works from the dossier, which the first
terminal twin explains.

## 📖 Read, Edit and Side by side

A draft opens in **Read**, on its **Content** step.

- **Read** draws a Markdown draft with its math (KaTeX, as MathML) and
  its figures, and hides its HTML comments.
  - A citation is a chip showing the citekey. Hover or focus shows the
    paper's title from the ledger. After a Gate, a citekey the gate did
    not know is marked.
  - A link such as `[see](#methods)` scrolls to the heading with that
    identifier and focuses it. A link to no heading does nothing.
  - A `.tex` draft shows its source, highlighted and read-only, with
    its math drawn and its section lines styled as headings.
- **Edit** is the editor, in the same pane. Unsaved text survives a
  switch to Read and back.
- **⫼ Side by side** shows Edit on the left and Read on the right,
  scrolled together; Read refreshes on Save. Each half needs at least
  380px. Where they do not fit, the two become tabs, and the button
  says "Needs more width".

![Side by side: the editor on the left and the drawn draft on the
right, the toolbar above both](../images/web/draft-split-desktop.png)

To switch modes:

| From | Do | To |
| --- | --- | --- |
| Read | double-click a paragraph, or `Enter` on a focused one | Edit, at that line |
| either | `Ctrl+Shift+E` | the other |
| Edit, nothing unsaved | `Esc` | Read |
| either | the toolbar's ⫼ Side by side, Read or Edit | that mode |

## 🧰 The toolbar

Every step that shows a file has these buttons, in this order:

| Button | What it does |
| --- | --- |
| ⫼ Side by side, Read, Edit | switches mode, as above |
| Gate | runs `draft gate`. The console shows the result, and Read marks the citekeys the gate did not know |
| Stamp | runs `draft dossier stamp`, after a confirmation |
| Hand to agent | lets the agent write this draft |

Gate and Stamp show their mark from the draft's steps.

## ✏ Step 1: edit the file where it is

Edit writes the draft at its own path, as the second terminal twin asks
of your own editor. **Save** writes the file, then runs the citation
gate on it:

- A failing gate does not undo the save. The file is kept, and the
  failing citekey shows at its line, so you can fix it and save again.
- Save is refused when the file changed on disk since Edit read it, or
  while the agent bound to the draft has a turn running.
- When the file on disk is not what the webapp last saved (a skill or
  your own editor wrote it), Save takes a snapshot first.

**Discard**, beside Save while there is unsaved text, asks first, then
drops the text and loads the saved file again. A dossier file saves the
same way, without the gate.

`draft style` runs when Edit opens a draft and after each save. Each
finding's words are underlined in its severity's colour, and its card
sits in a margin beside its line, or in a list below the editor when
the pane is narrow. Findings on nearby lines share one card, worst
first, one line each with a single action: the fix when there is
exactly one, otherwise **Dismiss**. Click a finding to open it in place.
The margin's header sits at the top of the card column, above the
cards, so the editor starts right under Save. It holds **Cards · N**,
**Filters ▾** and **Hide ▸**; a capsule per kind of card, which turns
that kind on or off (off, it is struck through and its cards are
hidden); a line of status dots, one per kind with a report, green when
the report is current and amber while it is stale or running, such as
"Support 2 d", "Support: 3 changed" (sentences changed since support
last ran) or "Coverage stale"; and any message that needs you, such
as an **Undo**. **Filters ▾** opens one menu with a section per kind:
its capsule, its filters with their counts, and its report with its
**Run…** button. A kind that is off has its section greyed. Click a
status dot to open the menu at that kind; `Esc` closes it. Style's
filters are All, Errors, Warns, Hints and Done. **Hide ▸**, or
`Ctrl+Shift+7`, folds the margin to a strip and puts a dot beside each
line with a card; click the strip or a dot to bring it back. When the
pane is narrow, the same header heads the list below the editor, and
**▾ Close** folds it to the header's first two rows. Edit remembers the
filters, the kinds turned off and whether the margin is hidden. An open
finding offers:

- **Delete "…"** or **Replace with "…"**, where `draft style` has a
  fix. It changes the text in the editor only, so you can fix several
  and save once. The card greys out until the save's style run. Once
  you have edited the words themselves, the fix is disabled.
- **Edit here** selects the words in the editor.
- **Dismiss here** takes an optional reason and records the dismissal
  in the dossier, as `draft style dismiss` does. It comes back if that
  sentence changes. A dismissed card shows only under Done, with
  **Restore**.

The margin holds a second kind of card, **Sources**: one per citation,
from `review sources`. Its filters are All, Weak, Absent (no support),
Check, Edited and Done, and you can pick several at once, Weak and
Absent together for instance; All leaves out the accepted ones. Done,
in every kind, holds what you accepted, dismissed or rejected. A group
card can mix kinds. A Source card shows
the passage the sentence matched and its page, the wording band, and the
entailment score as a bare number; what each means, and why **Check**
marks the lowest scores rather than those under a cutoff, is in [the
review
layer](../REVIEW.md#-the-evidence-beside-each-sentence-review-sources).
A card marked weak, no support or check offers three actions; a
supported one offers See source alone:

- **See source** opens the cited paper on that passage (below).
- **Accept** keeps the citation as it stands. It is `review agenda
  --accept`: the draft is not changed, and the card moves to the
  Done filter, with **Undo** for a few seconds under the status dots.
  **Un-accept** under Done takes it back. [The agenda file](../AGENDA.md#-accepting-a-citation-from-its-card)
  says how long an acceptance lasts.
- **Rephrase** selects the sentence in the editor for you to rewrite.

The sources are checked again for you: after each save, when you open a
draft whose file is newer than its provenance report, and when the file
changes outside the webapp (the agent, your own editor, `draft carry`).
The webapp notices that last case when the window regains focus, every
30 seconds while the page is visible, and when an agent turn ends. Each
re-check is `review provenance --recheck`: it scores only the sentences
that changed, in the background, and a save never waits for it. Until it
has, a card whose sentence you edited is dashed, with no passage, and
reads "edited, re-checks after save", or "changed since the last check ·
re-checking…" once the save is made. A draft with no provenance report
reads "checking sources…" while the first one runs.

`review support` is not re-run for you, because it loads a model and
can take minutes. The Sources section of **Filters ▾** gives the support
report's age and how many sentences changed since, and **Run support…**
asks first: it
names how many citations it will score, how long the last run on this
draft took (or that it can take several minutes), that it runs in the
background while you keep editing, and that it needs the `enrich`
extra. The run carries on if you leave the page, and the cards update
when it ends.

A third kind, **Uncited**, has a card for each sentence that carries no
citation, from `review uncited-cards`. Its filters are Bare, Nearby (in
a block that cites) and Done, and Bare and Nearby can be on together.
A card quotes the sentence and its section, and offers:

- **Find a source** searches the corpus for the sentence and lists each
  passage with its paper, page and snippet. **Copy citation** copies
  `[@key]` (`\citep{key}` in a LaTeX draft). Nothing is inserted: you
  paste it where it belongs, and the gate still checks it on save.
- **Accept** records that the sentence stands as it is, with `review
  agenda --accept`, and **Unaccept** under Done takes it back
  ([the agenda file](../AGENDA.md#-accepting-a-sentence-from-its-card)).
  It reads "re-checking…" until the uncited report matches the saved file.
- **Edit here** selects the sentence in the editor.

The uncited report is filed again after each save, and when the file
changes outside the webapp, as the sources are; its section of the menu
says "Re-checks after each save". In a genre where uncited prose is
ordinary, its capsule is dashed and its section says why.

A fifth kind, **Verbatim**, has a card for each passage the draft copies
from a source or restates closely, from `review verbatim-cards`
([the review layer](../REVIEW.md#-the-flagged-passages-beside-the-text-review-verbatim-cards)
says what it reads). A card names the paper and pages and shows the
draft's words with the source's beside them, the words that differ
marked. Its badge says **copied**, **near copy** or **restated**, and a
restatement whose paragraph cites the paper says **restated, cited**.
One passage that several papers match is one card, which lists the
others as "The same words are in …". The filters are **Open**, the
default, which holds copied and near-copied passages and restatements
whose paper is not cited; **Cited**, which adds the restatements that
cite their paper; and **Done**, which holds the accepted ones. A passage
already in quotation marks and cited has no card. A card offers:

- **Quote it**, where the card can say it would not misquote: the passage
  is copied word for word, its paragraph cites the paper shown, none of
  it is in quotation marks yet, and it reads the same in the paper's own
  text. It puts `"…"`, or ` ``…'' ` in a LaTeX draft, round the passage in
  the editor only, and you save when you want to. Where it is not offered
  the card says "Add the citation first" or "Already in quotation marks",
  and says nothing for a near copy, or where the words do not read the
  same in the paper. Read view has no Quote it, since it shows the saved text.
- **See source** opens the paper on the passage that holds the words,
  in the overlay the Source cards use. The overlay's footer has **Accept**
  and **Rephrase**.
- **Accept** records that the passage stands, with `review agenda
  --accept` ([the agenda file](../AGENDA.md#-accepting-a-passage-from-its-card)),
  and any kind of passage can be accepted. **Undo** shows for a few
  seconds, and **Unaccept** under Done takes it back. A new paper that
  matches the same words, a change to the words, or a change to the
  section heading brings the card back. Accept reads "Accepting…" and
  the panel says which line while it works, which can take several
  seconds.
- **Rephrase** selects the passage in the editor.

The copied and near-copied passages are read again from the saved text
after each save, in the background, so a save never waits for them. The
restatements come from the last full run, which a save does not repeat,
so the status line says how old it is: "Verbatim 2 d". It turns amber
and reads "Verbatim: 1 changed" when some of the run's restatements no
longer match the draft (they are dropped from the cards, never moved to
similar text, and counted until the next full run), and "Verbatim: age
unknown" when the report has no recorded run time. It reads "Verbatim
none" when the full run has never been made, and the report line says
so, so that no card list reads as "checked". **Run verbatim…** in
**Filters ▾** asks first, with how long the last run took (or that it
can take several minutes), and runs the full scan in the background
while you keep editing. It needs the `enrich` extra and an enriched
corpus. A card whose words you have edited is dashed and reads "edited,
re-checks after save"; only Rephrase works on it. A review digest has no
cards, and the Verbatim section says why.

Accept, **Run verbatim…** and the filing that Accept sometimes does first
replace the filed verbatim report. `verbatim recheck` takes that report
as its baseline, so copy it first to compare a repair against it
([PLAGIARISM.md](../PLAGIARISM.md#-verbatim-cards)).

**Feedback…**, beside Save, asks the agent for its opinion of one
section. The form starts on the section your cursor is in, and "What
should it look for?" takes a short request of your own, or nothing.
**Add to prompt** puts the request in the agent's box; you read it and
press Send. Save first: the agent reads the saved file. If the draft is
not handed to the agent, it asks you twice on the way, once for the file
it hands its comments over in and once for the command that checks them.

The comments come back as **Feedback** cards, in Edit view only, each a
**question**, a **note** or a **rewrite**. The filters are **All**,
**Queries**, **Notes** and **Rewrites**. A card offers:

- **Accept**, on a rewrite: puts its words in the editor in place of the
  sentence, as one line, and you save when you want to. The Save credits
  the new words to the agent, and anything you type over them to you. A
  rewrite that drops a citation or adds a number says so first.
- **Edit here** selects the sentence.
- **Discard** takes the card away at once, and **Discard all** takes every
  one. There is no undo.

Feedback is never saved. A card also goes when a Save leaves its sentence
changed, and every one goes when the page reloads.

Read has the same margin, hidden until you open it from its strip. It
holds the Source, Uncited, Coverage and Verbatim cards; the Style capsule is
disabled and its section says "Edit view only",
since a finding points at columns of the source that Read does not
draw. Each card sits beside the paragraph that holds its sentence. Edit
and Read share one set of cards, so accepting in one shows in the
other. When the cards were read from a newer file than Read shows, Read
loads the file again. Read checks the sources again only while its
cards are shown. **Rephrase** there switches to Edit with the sentence
selected. `Ctrl+Shift+7` hides or shows the cards in view; side by
side, those of the half that has focus, or Edit's.

**The margin's width.** Drag the line between the text and the cards, or
focus it and press `←` to widen the cards and `→` to narrow them, by 2 %
of the view's width a press and all the way with `Shift`. `Home` makes
the cards as wide as the window allows, `End` as narrow as they go,
and `Enter` hides them. Double-click the line to set the width back to
the minimum. The cards stay at least 320 px wide, and the text keeps at
least 320 px, so a narrow window narrows the cards without forgetting the
width you chose. Edit and Read each remember their own. The line is not
there when the view is under 640 px wide: the cards then sit under the
text, in a list at most half the window tall.

**See source**, in either view, opens the cited paper over the page, on
the passage the sentence matched, found by its text's digest. **▲ Show
the passage before** and **▼ Show the passage after** add one passage
each; **Open whole paper** shows the rest with the passage still marked;
✕ or `Esc` closes it. When the paper was parsed again and the passage
is gone, it says so rather than mark another. A source with no passage
opens at the paper's start.

A third kind, **Coverage**, sits beside each section heading, in Edit
and Read alike. It lists the corpus papers that the section's own
recorded queries found and the draft cites nowhere, best rank first,
from `review candidates`; a paper already in the dossier's
`rejected.md` is left out and counted under the **Done** filter, beside
**Open**. A
section with nothing left reads "✓ … nothing to judge"; queries that
fit no one section go on a **Whole draft** card. Every row offers:

- **See source**, which opens the paper on the passage the search
  retrieved, in the same overlay as Sources. Its footer has
  **Reject…**, which opens a box inside the overlay for an optional
  reason and shows the row it will write.
- **Reject**, one click, which writes that row with "rejected from
  coverage card, no reason given". **Undo** and **Add reason** show
  for a few seconds after.

Nothing on a Coverage card inserts a citation. Under **Done**, a row
the cards wrote offers **Unreject**; one written while drafting does
not, so the cards never remove your own reasoning. Its status dot and
its section of the menu say whether the coverage report is current;
**Run coverage…** asks first,
with the number of recorded queries and how long the last run took,
and runs in the background. A draft with no recorded queries says so,
and no query is made up.

The Source overlay's footer now carries the card's own actions too: on
a weak, no-support or check citation, **Accept** and **Rephrase** sit
under the passage, so you can act while reading.

![Edit: the draft's Markdown in the editor with line numbers, Save and
"Saved on disk" above it, and the console showing the gate's
result](../images/web/draft-edit-desktop.png)

## 🗂 Step 2: leave the dossier alone

A draft's **Dossier** chip in Home's Continue tree, or the address
`#/drafts/<key>/-/dossier`, opens its dossier page: the dossier's files
on the left, each with what it holds, and the chosen file beside the
Agent pane. `scope.md`, `sections.md`, `outline.md` and `steering.md`
open in Read or Edit, with Save; the server saves only these four.
`evidence.md`, `rejected.md`, `retrieval.md`, `revisions.md` and
`README.md` open read-only, because the pipeline writes them. Opening
another file with unsaved edits asks first. The breadcrumb's title goes
back to the draft.

The webapp opens these files in the same editor as the draft, but the
second terminal twin's rule holds: of the dossier, only `outline.md` is
yours to edit. To explain a change, say why in the
request that hands the draft back, and the agent records it in
`steering.md`.

Leave **Stamp** alone after a hand edit too. The next revision finds
your change by comparing the draft with its last stamp, and
`draft-reviser` stamps again once the gate passes.

## 🔁 Step 3: hand it back

1. Bind the draft: **Hand to agent** on its toolbar, or **Agent** in
   Home's Open dialog. The agent may then write this draft and nothing
   else.
2. Ask in the Agent pane, in plain words, for example "tighten the
   methods section and keep every citation".
3. `draft-reviser` runs the revision loop the first terminal twin
   describes. A card asks you before any other write.

**Dossier › Status**, under Advanced, runs `draft dossier status`, the
same check as in a terminal.

## ↩ Taking the agent back, and rolling back

Once the draft is handed over, **Hand to agent** becomes the menu
**Agent writes ▾**:

- **Take back** unbinds the agent, which may then only read.
- **Roll back…** saves the present state as a snapshot, then puts the
  draft, its figures and its dossier files back as they were at the
  bind. The snapshot means a rollback can itself be undone.

On another draft's toolbar, the button stays, with the note "The agent
writes …". Pressing it moves the grant after a confirmation naming both
drafts.

The first terminal twin's
[Rolling back a webapp session](../DRAFT-ITERATION.md#-rolling-back-a-webapp-session)
says what a rollback restores, what it leaves and when it is refused.
To roll back to any other version, use **Backup › Roll back**
([Back up a draft](BACKUP.md)), or `draft dossier rollback` in a
terminal.

## 📦 Carrying a section to another draft

**Terminal twin:** [Carrying a section to another draft](../DRAFT-ITERATION.md#-carrying-a-section-to-another-draft).

Open the draft you are carrying **from**, then start in one of three
ways:

- **⋯ beside a heading** in Read (hover, tap or focus the heading):
  **Copy section to another draft…** or **Move section to another
  draft…**.
- **Select text** in Read or Edit: a bar offers **Copy to…** and
  **Move to…**. The selection itself is left alone; the carry takes the
  whole blocks it touches.
- **Carry…** on the toolbar: the selection, else the section holding
  the cursor in Edit, else the focused block in Read.

Each is disabled with "Save first" while the editor has unsaved text.
Move is disabled while the agent is bound to this draft; Copy is
not. A section whose heading the draft repeats is carried by its lines,
and a heading the target repeats offers no gap before it.

The dialog asks where (Copy or Move, the target draft, and the gap
between its headings), then any choice that arises, each with its safe
default selected, then shows what travels: the text, each figure's
`.txt` twin, the blocks brought along because the text cites them (untick
one to leave it behind), the citekeys and any paper the target had
rejected, the dossier writes and the gate's result. Nothing is written
until you confirm on that last step.

The target then opens on the carried text, marked **carried**, under a
banner with **Undo**, **View changes** and a **Left for you** checklist.
Undo puts back only what the carry wrote, and refuses, naming the file,
if any of it changed since. Like the carry, it waits with "Save first"
while the editor has unsaved text, and it warns when a figure it
deletes is used by another draft in the same folder. **Draft ›
Carries**, under Advanced, lists every carry into the draft and offers
Undo while it holds. If a carry or an Undo stands but a file is still to
be placed, its banner names the file, and the Carries step names a carry
left unfinished; the next carry or Undo on that draft, or the next webapp
start, finishes it.
[CARRY-TEXT.md](../CARRY-TEXT.md) has what travels, file by file, and
when a carry is refused.

## 📚 Re-grounding, renamed citekeys and the copy-edit pass

These are the agent's work, in the webapp as in a terminal: ask for
them in the Agent pane. **Dossier › Acronyms** runs `acronyms-suggest`
and `apply-renames`, and **Prepare › Sections** writes `sections.md`.
