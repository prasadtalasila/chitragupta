# ✍ Iterating on a draft in the webapp

Status: **how-to.**

Change a draft that exists, by asking the agent or by editing it
yourself. This page assumes a draft with a dossier ([Write a
draft](WRITING-A-DRAFT.md)).

## 📖 Read, Edit and Side by side

A draft opens in **Read**, on its **Content** step.

- **Read** draws a Markdown draft with its math and its figures, and
  hides its HTML comments. A citation is a chip showing the citekey;
  point at it, focus it or tap it to [preview what the paper
  says](REVIEW.md#-from-a-citekey-to-its-paper). A citekey the citation
  gate does not know is marked as soon as the draft opens, and the marks
  follow each Save, citation check, gate the agent runs and corpus
  sync. A link
  such as `[see](#methods)` goes to
  the heading with that identifier. A `.tex` draft shows its source,
  highlighted, with its math drawn. A line of text stops at about 80
  characters on a wide screen; tables, figures and equations use the
  whole pane.
- **Edit** is the editor, in the same pane. Unsaved text survives a
  switch to Read and back. Reloading or closing the page while any text
  is unsaved asks first.
- **⫼ Side by side** shows Edit on the left and Read on the right,
  scrolled together; Read refreshes on Save. It needs a pane of 760px,
  or the button moves to the **⋯** menu, which says "Needs more width".
  In a window under 1200px the halves are tabs.

![Side by side: the editor on the left with its cards below it, the
drawn draft on the right, and the toolbar above
both](../images/web/draft-split-desktop.png)

To switch modes without the toolbar:

| From | Do | To |
| --- | --- | --- |
| Read | click or tap a paragraph, then **Edit here** beside it | Edit, at that line |
| Read | `Enter` on a focused paragraph | Edit, at that line |
| either | `Ctrl+Shift+E` | the other |
| Edit, nothing unsaved | `Esc` | Read |

In a `.tex` draft the click marks one line. `Esc`, or a click elsewhere in
the text, clears the mark. On a touch screen, **Edit** in the toolbar
opens at the first line in view.

### 🔒 While the agent holds the draft

From **Hand to agent** until **Take back**, you read the draft and do not
edit it, so the agent and you never write over each other. **Edit** and
**Side by side** are off, and a line under the toolbar says why, with
**Take back** at its end. The same holds for the skeleton and for
`scope.md`, `outline.md`, `sections.md` and `steering.md`, and in every
other tab of the webapp.

- Read shows the file as it is on disk, and looks again every two seconds.
  It keeps your place.
- Handing over a draft with text you have not saved asks **Save your
  changes first?**, naming the files. Nothing is handed over until they
  are saved.
- If the draft was handed over some other way, such as by a card you
  answered with *For this draft*, your unsaved text is kept. After Take
  back, **Open it in Edit** brings it back.

## 🧰 The toolbar

Every step that shows a file has these buttons, in this order:

| Button | What it does |
| --- | --- |
| ⫼ Side by side, Read, Edit | switches mode |
| Revise… | once the draft holds prose, [asks the agent for a change](#-asking-for-a-revision) |
| Hand to agent | lets the agent write this draft |
| Check citations | runs `draft gate`: says whether every citation is a parsed paper in your corpus, and Read marks those that are not |
| Stamp | runs `draft dossier stamp`, after a confirmation |
| Contributors | tints who wrote what, outside Edit ([Review a draft](REVIEW.md#-who-wrote-what)) |
| Carry… | on a Markdown draft's Content step, [carries a section to another draft](#-carrying-a-section-to-another-draft) |
| References… | on the Content step, always in the **⋯** menu: [writes the References section](WRITING-A-DRAFT.md#-step-6-gate-references-render) |

The mode you are in is filled in, with a bold label, and so is
Contributors while the tint is on. Check citations, Stamp and References…
show their mark from the draft's steps. A small sign on **⋯** means that
the References section is still to be written.

The toolbar is one row at every width. The buttons it has no room for
are in the **⋯** menu at its end, in the same order.

### 💬 The result line

**Check citations**, **Save**, **Stamp** and **References…** say their
result in one line under the toolbar, such as "All 4 citations are in your
corpus." A refusal shows there too.

- **Show it** goes to the first citation that is missing. Press it again
  for the next one.
- **Command** opens the console at the command that ran, with its full
  answer.

The line stays until the next of these runs, or until the draft changes
on disk.

### 🧭 The Next line

One line under the toolbar says what the draft needs next, with the
button that opens it. It is there on every step, and `draft dossier
status <draft> --steps` prints the same sentence. The first of these that
holds is the one it says:

1. The scope does not say who reads the draft or what it covers.
2. A skeleton waits to be read, or the draft is not written.
3. A citation is not in your library. **Show it** goes to it; press it
   again for the next one. With no library to check against, the line asks
   for a sync.
4. The draft was never reviewed, or it changed since its review. **Open
   Report** leads to the button that runs the review.
5. The review has findings. A finding you accept is no longer counted.
6. There is no PDF, or it is older than the draft.
7. The library changed since the draft was started.

After you do one, the line moves to the next. Fixing a finding changes the
draft, so the line asks for the review again.

The line only suggests: it blocks nothing, and it never writes or sends a
prompt by itself. *Nothing is waiting* does not mean every check was run,
since a check leaves no mark the line can read. It never names **Stamp**,
because a stamp after your own edit would hide that edit from the agent.
The line is hidden while the agent holds the draft, and while the guide
strip of a new draft shows.

## ✏ Step 1: edit the file where it is

Edit writes the draft at its own path. **Save** writes the file, then
runs the citation gate on it:

- A failing gate does not undo the save. The file is kept, and the
  failing citekey shows at its line, so you can fix it and save again.
- There is no Save [while the agent holds the
  draft](#-while-the-agent-holds-the-draft). Once its turn has ended,
  **Stop** stays in the Agent pane while a subagent runs on, and ends it.
  A save that meets the agent at work, or a rollback of the draft, is
  refused.
- Save is refused when the file changed on disk since Edit read it, up
  to the moment before Save writes it. **Compare** shows both texts,
  **Discard mine** loads the one on disk, and **Keep mine**, then
  **Replace it**, replaces it.
- Save is refused, before any snapshot, while an unfinished carry, Undo
  or rollback still has a file this Save writes to place: the draft, or
  the dossier's revision log or style-fix record when the Save carries
  an accepted rewrite or a style fix. The next carry, Undo or rollback
  on the draft, or the next webapp start, finishes it.
- When the file on disk is not what the webapp last saved (a skill or
  your own editor wrote it), Save takes a snapshot first.
- Save writes the draft with LF line endings, even one that had CRLF.

**Discard**, beside Save while there is unsaved
text, asks first, then loads the saved file again. A dossier file saves
the same way, without the gate, and is refused the same way while a
carry, Undo or rollback still has that file to place.

![Edit: the draft's Markdown in the editor with line numbers, Save above
it, the cards beside the lines they are about, and the result line under
the toolbar](../images/web/draft-edit-desktop.png)

### 🃏 The cards beside the text

Edit and Read put what the checks found in a margin, each card beside
its line. The margin is shown in Edit and hidden in Read until you open
it from its strip. There are eight kinds:

| Kind | One card for | From |
| --- | --- | --- |
| **Rewrite** | each request to rewrite words you selected, in Edit only | [the bar over the text](#-rewriting-words-you-select) |
| **Feedback** | each comment an agent made when you asked, in Edit only | `review feedback` |
| **Sources** | each paper a sentence cites | `review sources` |
| **Style** | each style finding, in Edit only | `draft style` |
| **Coverage** | each section heading | `review candidates` |
| **Uncited** | each sentence with no citation | `review uncited-cards` |
| **Verbatim** | each passage copied or restated from a source | `review verbatim-cards` |
| **Reader** | each thing the reader on a [reader card](PROFILES.md), or the draft's own, could not follow or found wrong | `review reader` |

**Draft › Skeleton** has a ninth, **Skeleton**, for [what is left to
settle](WRITING-A-DRAFT.md#-if-you-asked-for-a-skeleton-first) before a
skeleton is expanded.

Findings on nearby lines share one card, worst first. Click a line to
open it in place. The header above the cards holds:

- **Filters ▾**: for each kind, its filters with their counts, and its
  report's state with its **Run…** button, where it has one. *Done*, in
  every kind but Rewrite and Feedback, holds what you accepted,
  dismissed or rejected. Reader calls it *Settled*.
- **Hide ▸**, or `Ctrl+Shift+7`: folds the margin to a strip and, in
  Edit, puts a dot beside each line with a card. Click the strip or a
  dot to bring it back.
- **One capsule per kind**, which turns that kind on or off. A line under
  them names the kinds that this view does not have.
- **A status dot for each report**, green when it is current and amber
  while it is stale or running, such as "Support 2 d" or "Coverage
  stale". Click a dot to open the filters at that kind.

Edit and Read share one set of cards, so accepting in one shows in the
other. **Rephrase** and **Edit here** select the words in the editor,
and from Read switch to Edit first. After an **Accept** or a **Reject**
on a Sources, Coverage, Uncited or Verbatim card, **Undo** shows for a
few seconds. The browser remembers each view's filters, kinds, width and
whether its margin is hidden.

A card leaves without **Accept**, **Dismiss** or **Reject** in two ways:

- **Edit its sentence.** The card folds to one grey line, "edited ·
  checked when you save", and is no longer counted. Undo brings it back.
  After the save it goes, or comes back when the problem is still there.
  Click the grey line to open the card before that. Moving a line break
  within the paragraph is no edit. A card that belongs to a section or
  the whole draft does not fold.
- **Press ×**, "Hide for now", on a Style, Sources, Coverage, Uncited,
  Verbatim or Reader card. Nothing is recorded and no report changes. The header
  says "2 hidden until you reload", and **Show** beside it brings all of
  them back. The words stay underlined. If you edit the sentence of a
  hidden card, it comes back after the save when the problem is still
  there.

To change the margin's width, drag the line between the text and the
cards, or focus it and press `←` to widen the cards and `→` to narrow
them, all the way with `Shift`. `Home` makes them as wide as the window allows,
`End` as narrow as they go, and `Enter` hides them. A click or a tap on the
line's handle offers **Make narrow** and **Hide cards**.
The cards and the text each keep at least 320 px. In a view under 640 px
the cards sit in a list under the text instead, and **▾ Close** folds
it.

#### Style

**Review › Style** [lists the same findings on a page of their
own](REVIEW.md#-style-the-prose-and-the-papers-to-write-like).

`draft style` runs when Edit opens a draft and after each save. Each
finding's words are underlined in its severity's colour. The filters are
All, Errors, Warns, Hints and Done.

**Spelling is also checked while you type**, a second after you stop, on
the text in the editor, saved or not. Nothing is written. Once it has
checked, the browser's own spell checker is turned off, so a word is not
underlined twice; where the check cannot run, a line under the text says
why and the browser's checker stays on. An open spelling finding offers:

- **up to five corrections**, fetched when you open the finding; one that
  is already open, alone on its line, has **Suggest corrections**. A
  correction replaces only that word, and `Ctrl+Z` takes it back.
- **Add to dictionary**, which adds the word to
  `content/style/spelling.txt` for every draft of the project, as `draft
  style add-word` does, and checks the text again.
- **Dismiss here**, once the text is saved.

Any other open finding offers:

- **Delete "…"** or **Replace with "…"**, where `draft style` has a fix.
  It changes the text in the editor only. The other findings in that
  sentence stay open while their own words are unchanged.
- **Edit here**, where it has none.
- **Dismiss here** takes an optional reason and records the dismissal in
  the dossier, as `draft style dismiss` does. The finding comes back if
  that sentence changes. **Restore** is under Done.

**When you keep making the same choice**, a question shows above the Style
cards, such as "You dismissed “very” 7 times in 3 drafts. Stop reporting
“very”?" It comes after 5 such choices in at least 2 drafts of the
project, one question at a time. Only your own choices count: those an
agent made do not, and dismissing a word and fixing it cancel each other
out. A fix counts once you save it.

- **Show the 7 places** lists each draft, its date, your reason if you gave
  one, and the start of the sentence.
- **Yes** depends on what you kept doing. After dismissals, the word is no
  longer reported by that rule, and its cards and underlines go at once.
  After fixes, the skills are told which words to write or leave out before
  they draft or revise. Your drafts are not changed either way.
- **Not now** hides the question until you make 5 more such choices.
- **Undo** shows after a Yes, until you next save or dismiss.

A **Yes** covers every draft in the project. The line under the question
says how many findings of this draft are not shown, and **Preferences (3)**
lists those in force, each with **Remove**. Removing one brings its findings
back, and does not ask again until you make 5 more such choices.

The writing standards still win. A word that is no longer reported is
still one the standard advises against, and the skills go on avoiding
it. A wording you prefer never overrides a standard. You are never asked
to stop reporting a finding about evidence, a citation or how a number
is reported, nor one from a rule whose every match is wrong. The
command is `draft preferences`.

#### Sources

A Source card shows the passage the sentence matched and its page, the
wording band, and the entailment score as a bare number. The score says
how strongly the passage supports the sentence, and means little by
itself, so **Check** marks the lowest scores in the draft rather than
those under a cutoff. The filters are All, Weak, Absent (no support),
Check, Edited and Done, and several can be on at once. Before the first
check ends, every card reads "not checked yet" and has no passage.

- **See source** opens the paper over the page, on the passage the
  sentence matched. **Open whole paper** shows the rest, with the
  passage still marked. When a new parse of the paper no longer holds
  the passage, it says so rather than mark another. A citation matched
  only to a whole page opens the whole paper at that page. The citekey
  in the text [opens the paper too](REVIEW.md#-from-a-citekey-to-its-paper).
- **Accept**, on a card marked weak, no support or check, keeps the
  citation as it stands. It is `review agenda --accept`: the draft is
  not changed. **Un-accept**, under Done, takes it back. It lasts while
  the sentence and its section heading do.
- **Rephrase**, on the same cards, selects the sentence.

The sources are checked again for you, in the background, after each
save and when the file changes outside the webapp. Until then the card
of a sentence you edited shows no passage.

`review support` is not re-run for you, because it loads a model and can
take minutes. **Run support…** asks first, with how many citations it
will score and how long the last run took. It needs the `enrich` extra.
You can keep editing, or leave the page, while it runs, and **Stop** beside
it ends it with the last report unchanged.

#### Coverage

A Coverage card lists the corpus papers that the section's own recorded
queries found and the draft cites nowhere, best rank first. A section
with nothing left reads "✓ … nothing to judge"; queries that fit no one
section go on a **Whole draft** card. The filters are Open and Done.

- **See source** opens the paper on the passage the search retrieved.
  **Reject…**, under it, takes an optional reason and shows the row it
  will write to `rejected.md`.
- **Reject** writes that row at once, and **Add reason** shows for a few
  seconds after.
- **Unreject**, under Done, is offered only for a row the cards wrote,
  so they never remove your own reasoning.

No card inserts a citation. **Run coverage…**, shown while the report is
missing or out of date, asks first and runs in the background. A draft
with no recorded queries says so.

#### Uncited

A card quotes the sentence and its section. The filters are Bare, Nearby
(in a block that cites) and Done.

- **Find a source** searches the corpus for the sentence and lists each
  passage with its paper, page and snippet. **Copy citation** copies
  `[@key]` (`\citep{key}` in a LaTeX draft). Nothing is inserted: you
  paste it where it belongs, and the gate still checks it on save.
- **Accept** records that the sentence stands as it is, and **Unaccept**
  under Done takes it back.

The report is filed again after each save. In a genre where uncited
prose is ordinary there are no cards; the capsule is dashed and its
section says why.

#### Verbatim

A card names the paper and pages, and its badge says **copied**, **near
copy**, **restated**, or **restated, cited** where the paragraph cites
the paper. A near copy or a restatement shows the draft's words and the
source's, with the words that differ marked, unless the scan kept no
source text for it. One passage that several papers match is one card,
which lists the others. A passage already in quotation marks and cited
has no card, and neither has a review digest.

![Edit with only the Verbatim cards on: beside line 22 a copied passage
with Quote it, See source, Accept and Rephrase, and below it a near copy
with the draft's words above the source's and the one word that differs
in bold](../images/web/verbatim-cards-desktop.png)

The filters are **Open**, the default, **Cited**, which adds the
restatements that cite their paper, and **Done**.

- **Quote it** puts quotation marks round the passage, in the editor
  only. It is offered in Edit for a copied passage whose paragraph cites
  the paper, where the words read the same in the paper's own text.
  Otherwise the card may say "Add the citation first" or "Already in
  quotation marks".
- **See source** opens the paper on the passage that holds the words.
- **Accept** records that the passage stands, and **Unaccept** under
  Done takes it back. A new paper that matches the same words, or a
  change to the words or the section heading, brings the card back.

Copied and near-copied passages are read again after each save.
Restatements come from the last full run, so the status line gives its
age: "Verbatim 2 d". "Verbatim: 1 changed" counts restatements that no
longer match the draft, "Verbatim: age unknown" that the run was not
timed, and "Verbatim none" that no full run has compared restatements
yet; the card report says why. **Run verbatim…** asks first and runs it
in the background. It needs the `enrich` extra and an enriched corpus,
Docling sidecars included. **Stop** beside a running one ends it.

Accept and **Run verbatim…** can replace the filed verbatim report, so
copy it first if it is your `recheck` baseline.

#### Reader

**Read as…**, beside Feedback…, asks an agent to read the draft as the
reader on a card. You keep the draft and can go on editing; a line above the
text says that a reading runs, with **Cancel**. [Reader
cards](PROFILES.md#-step-4-answer-the-findings) has what each button on
these cards does.

#### Feedback

**Feedback…**, beside Save, asks the agent's opinion of one section. The
form starts on the section your cursor is in, and "What should it look
for?" takes a request in your own words, or nothing. **Add to prompt**
puts it in the agent's box; read it and press Send. Save first, since the
agent reads the saved file. If the draft is not handed to the agent, it
asks you twice on the way.

Each card is a **question**, a **note** or a **rewrite**, and the filters
are **All**, **Queries**, **Notes** and **Rewrites**.

- **Accept**, on a rewrite, puts its words in place of the sentence, in
  the editor only, wrapped like the paragraph round it. The Save credits
  the new words to the agent, and what you type over them to you. A
  rewrite that drops a citation or adds a number says so.
- **Edit here** selects the sentence.
- **Discard** and **Discard all** take cards away at once, with no undo.

Feedback is never saved. A card also goes when a Save leaves its sentence
changed, and all of them go when the page reloads.

### 🪄 Rewriting words you select

Select words in Edit and a bar offers to have the agent rewrite them. One
click sends the request, with no Send to press. You may select part of a
sentence.

| Button | What it asks for |
| --- | --- |
| **Tighten** | the same in fewer words |
| **Clarify** | words this draft's reader knows |
| **Add citation** | the same claim, citing a paper from the draft's kept evidence, and reworded only as far as that evidence needs |
| **Ask for…** | what you type, up to 500 characters. **Save as my action** also keeps it under a name |
| **My actions ▾** | an action you saved; the button shows once there is one |
| **✎** | nothing: it opens the list of actions, to change them |

The bar keeps to one row. Where it is narrow, as on a phone or with every
pane open, the count of words goes first, and then the buttons from the
right go under **⋯**.

A **Rewrite** card opens beside the text, with your words, the suggestion
and how many words each has. When you select part of a sentence, the rest
of it is shown dimmed round both, as it will stand after **Accept**, and a
long rest is shortened with "…". A full stop or comma the agent adds where
your sentence goes on is taken off. The card warns when the suggestion drops
a citation or adds a number the section does not have. A suggestion that
cites a paper it may not is never shown: the card says why instead.

- **Accept** puts the suggestion in the editor only, wrapped like the
  paragraph it joins. **Save** then writes the draft and adds an entry
  to the dossier's `revisions.md`. The agent is credited with the new
  words, and the words it kept stay credited to whoever wrote them. If
  you undo an accepted suggestion before you save, it gets no credit and
  no entry.
- **Refine it…** with **Send** asks for a change to the latest suggestion,
  and **Again** for another wording. Earlier suggestions fold to one line
  each, and only the latest can be accepted.
- **Reject** takes the card away at once and records nothing. **Stop**,
  while the agent writes, ends its turn.

**Add citation** shows the `quote:` your evidence keeps for each paper it adds,
or the `claim:`, marked as a summary, when there is no quote. When it finds
no support, the card says "No kept evidence supports this." and offers
**Find a source**, which searches the corpus as an Uncited card does. "12 of
40 kept papers were read" means that the rest were not sent: the evidence
was too long, or the paper is not parsed.

When the bar shows a reason instead of the buttons, put that right first:

- "Save first: the agent reads the saved file". Save an accepted suggestion
  too before you ask for the next.
- "Select words within one paragraph."
- "Headings, tables, equations and code cannot be rewritten here.", or "A
  block quotation cannot be rewritten here."
- "The agent is busy. Wait for it, or stop it." The agent answers one
  request at a time. Cards on other words may stay open.

"The bar just changed. Press again." means that the buttons moved just
before your click, so it was ignored.

From the keyboard, select the words, press `Tab` to reach the bar and
`Enter` to press a button. `Esc`, or `Shift+Tab` on the first button, goes
back to the text.

Saved actions belong to the project, so every draft has them. Under
**✎**, **Save** changes an action's instruction, **Save as new** keeps
it under another name, **Restore built-in** gives a built-in one its
first wording back, and **Delete** removes one of yours. Each happens at
once, without a second question. Changing Add citation changes its
wording, never what it may cite. The command is `draft actions`.

The cards go when you reload, and a card goes when a Save or another
writer changes its sentence. chitragupta writes a rejected suggestion to
no file. The agent's own history does keep the conversation, with every
suggestion it wrote and the evidence that Add citation sent. The Agent pane
shows a line for each request and never the suggestion.

The webapp refuses every tool the agent asks for while it writes a rewrite,
so it cannot change a file or ask you anything, even with the draft handed
to it. [SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md#local-webapp)
says what this leaves open under Codex. The agent's tools come back with
your next message. A draft cannot be handed over until the rewrite is done.

On a Markdown draft the bar also offers [Copy to… and Move
to…](#-carrying-a-section-to-another-draft), and in Read it offers those
alone. On a `.tex` draft it has only the rewrite buttons, and only in Edit.

## 💬 Asking for a revision

**Revise…**, on the toolbar, is there once the draft holds prose, and
waits while it has unsaved text. Say what should change, then choose how
far the agent looks:

| Choice | Skill | Cost |
| --- | --- | --- |
| **Only what this change needs** | `draft-reviser` | works from the saved evidence; the default |
| **Re-check against the whole corpus** | `corpus-reviser` | searches every sub-theme again, and costs much more |

**Add to prompt** puts the request in the agent's box. Edit it if you
like, then press Send.

## 🗂 Step 2: leave the dossier alone

**Open the dossier** in a draft's ⋯ menu on Home, or the address
`#/drafts/<key>/-/dossier`, opens its dossier page: the dossier's files
on the left, each with what it holds, and the chosen file beside the
Agent pane. `scope.md`, `sections.md`, `outline.md` and `steering.md`
open in Read or Edit, with Save. The rest open read-only, because the
pipeline writes them. **Open the draft ▸** goes back. The same files are
also on the draft's steps: Scope, Outline and [Working
notes](#-working-notes-and-upkeep).

Of the dossier, only `outline.md`, `scope.md`'s argument fields and
`style.md`'s ranges are yours to edit. Explain a change in the request
that hands the draft back, and the agent records it in `steering.md`.

Leave **Stamp** alone after a hand edit too. The next revision finds
your change by comparing the draft with its last stamp, and
`draft-reviser` stamps again once the gate passes.

## 🔁 Step 3: hand it back

1. Bind the draft: **Hand to agent** on its toolbar, or **Agent** in
   Home's Open dialog. Save first if it asks you to. The agent may then
   write this draft, its dossier and its figures, and [you read the
   draft](#-while-the-agent-holds-the-draft) until you take it back.
2. Ask in the Agent pane, in plain words, for example "tighten the
   methods section and keep every citation".
3. `draft-reviser` edits only the sections your request touches, works
   from the evidence the dossier keeps, gates the draft and logs the
   change in `revisions.md`. A card asks you before any other write.

## ↩ Taking the agent back, and rolling back

Once the draft is handed over, **Hand to agent** becomes the menu
**Agent writes ▾**:

- **Take back** unbinds the agent, which then only reads, and gives Edit
  back to you.
- **Roll back…** saves the present state as a snapshot, then puts the
  draft, its figures and its dossier files back as they were at the
  bind. It can itself be undone. The agent is not told until you press
  **Tell the agent** in the conversation.

On another draft's toolbar the button stays, with the note "The agent
writes …". Pressing it moves the grant after a confirmation naming both
drafts.

To roll back to any other version, use **Roll back…** on **Backup ›
Versions** ([Back up a draft](BACKUP.md#-roll-back-to-a-version)).

### ↩ Rolling back a webapp session

**Roll back…** undoes everything the agent did to the draft since you
bound it. Answering a card *For this draft* binds it too
([APPROVAL-MODEL.md](../APPROVAL-MODEL.md)).

**At the bind**, before the agent can write, the server takes a
`webapp-bind-<date>-<time>-<hex>` snapshot of the draft, its figures and
the dossier's top-level files. Binding the same draft again in the same
conversation reuses it.

**At the rollback**, the present state is saved first as a
`before-rollback-*` snapshot, so a rollback can itself be undone. The
draft, each figure and each dossier file the bind snapshot holds are then
written back, byte for byte. Nothing is deleted: a file created since the
bind stays on disk, and the conversation lists it. The draft is gated
again, and the gate mark in the Agent pane's header follows.

The agent is not told. The conversation shows a rollback item, and
**Tell the agent** fills the prompt box for you to send. A stale
whole-file `Write` from the agent cannot undo the rollback: Claude Code
refuses to write a file changed since it last read it.

**It is refused**, with the reason and nothing changed, when:

- a turn is running, a card is waiting, or a background subagent (a
  Codex child thread) is still running, since any of them could write
  the draft mid-restore;
- no draft is bound;
- the draft did not exist when you bound it: there is nothing to return
  to, and its own `mark-revision` snapshots are its history;
- the draft has been deleted since: the present state cannot be saved
  first;
- a carry, Undo or rollback is still writing one of its files, or left
  one unfinished that cannot be finished.

## 📦 Carrying a section to another draft

Open the Markdown draft you are carrying **from**, then start in one of
three ways:

- **⋯ beside a heading** in Read (hover, tap or focus the heading):
  **Copy section to another draft…** or **Move section to another
  draft…**.
- **Select text** in Read or Edit: a bar offers **Copy to…** and **Move
  to…**. The carry takes the whole blocks the selection touches.
- **Carry…** on the toolbar: the selection, else the section holding the
  cursor in Edit, else the focused block in Read.

A section whose heading the draft writes more than once is carried by
its lines.

Each waits with "Save first" while the editor has unsaved text, because
a carry reads the drafts from disk. Move is disabled while the agent is
bound to this draft, and the page says why; Copy is not.

The dialog has three steps:

1. **Choose where.** Copy or Move, the target draft, then a gap before
   one of its headings, or its end. When the target has an `outline.md`,
   its sections not yet written are offered too. A book's chapters are
   grouped under the book with their state. A draft that cannot be a
   target is disabled, with the reason.
2. **Choices**, only when one arises, each with its safe default
   selected.
3. **Review what travels.** The text as it will read, its figures, the
   figures, tables and equations it cites from outside itself, each with
   a tick, the citekeys and glossary terms, the gate's result, and a
   **Book** panel for a chapter. Unticking one leaves it behind.

Nothing is written until you press **Copy now** or **Move now** on that
last step. If a file changed since the review was built, the carry is
refused and offers **Look at it again**. It is also refused while the
agent or a rollback is writing a draft it would write.

The target then opens on the carried text, marked **carried**, under a
banner with **Undo**, **View changes** and a **Left for you** checklist.
Undo puts back only what the carry wrote, and refuses, naming the file,
if any of it changed since. **Draft › Carries**, under Advanced, lists
every carry into the draft, newest first, and offers Undo while it
holds. It also names a carry left unfinished, which the next carry,
Undo or rollback on that draft, or the next webapp start, finishes.

A carry takes the evidence, figures, mapped mathematics, glossary terms
and outline entry the text depends on. It is refused, and writes
nothing, when the result would fail the citation gate or either draft is
not Markdown.

## 🗒 Working notes and Upkeep

Two steps of the **Dossier** group, both under Advanced, look after what
the draft was written from.

**Working notes** has three tabs:

- **Sections** is `sections.md`: each heading, with the papers cited under
  it. **Write it from the draft…** replaces the file with what the draft
  holds now, so anything you added to it goes.
- **Evidence** is `evidence.md`, read only. **Section** shows the evidence
  of one section, by what `sections.md` lists for it. To change the file,
  ask the agent, or open it in a text editor.
- **Steering** is `steering.md`, the instructions the agent recorded.

**Upkeep** lists five jobs. Each says what it does and whether there is
anything to do:

| Job | What it does | Button | Command |
| --- | --- | --- | --- |
| Corpus changes | finds papers the draft relies on that have left the corpus, and new papers its searches would find | **Check** | `draft dossier status` |
| Renamed citekeys | swaps citekeys a sync recorded as renamed, in the draft and its dossier | **Apply…** | `draft dossier apply-renames` |
| Unused evidence | removes notes in `evidence.md` on papers the draft does not cite | **Prune…** | `draft dossier prune --apply` |
| Evidence wording | warns when a claim in `evidence.md` reads like its own quote | **Check** | `draft dossier check-evidence` |
| Acronyms | suggests acronyms your vocabulary lacks | **Check**, then **Add them…** | `draft dossier acronyms-suggest` |

**Show** lists what a job found. A button that ends in "…" asks before it
writes. In a terminal, `draft dossier upkeep` prints the same list.

## 📚 Re-grounding, renamed citekeys and the copy-edit pass

Re-grounding and the copy-edit pass are the agent's work: ask for them in
the Agent pane. [Upkeep](#-working-notes-and-upkeep) finds what the corpus
changed, and swaps renamed citekeys.
