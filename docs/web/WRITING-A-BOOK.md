# 📕 Write a book in the webapp

**Terminal twins:** [Write a book](../WRITE-A-BOOK.md) and its step
pages: [Plan the outline](../book/OUTLINE.md),
[Sign the outline off](../book/SIGN-OFF.md),
[Write and accept the chapters](../book/CHAPTERS.md),
[Build the registries](../book/REGISTRIES.md) and
[Assemble, build and sign off](../book/ASSEMBLE.md).

Status: **how-to.**

This page assumes a synced corpus, and the terminal twin's opening
sections, which say why a book has two human sign-offs. Front matter,
appendices, back matter, the index, a changed outline and a retrofit
have no screen of their own: follow the terminal twin's pages, and use
the Book screen where they name a command.

## 🔭 The steps, at a glance

`#/book/<book>` shows the book's pipeline as four stages, each with its
panel. The stages are the terminal twin's steps, grouped:

| Stage | Terminal steps | What you do there |
| --- | --- | --- |
| Outline | 1, 2, 3 | read, edit and compare `spec.md`, check it against the chapters, sign it, seed the chapters |
| Chapters | 3b, 4 | write, gate, review and accept each chapter |
| Assemble | 5, 6, 7 | build the whole book as one job, or one piece at a time |
| Read | 8 | read what was built |

Each stage shows its state, such as *done*, *current*, *blocked* or
*changed since sign-off*.

A **Next** line at the top of each stage says what that stage needs, with
the button for it: sign the outline, write or review a chapter, assemble,
or read. `draft spec status <book> --pipeline` prints the same sentences.
The line only suggests, and it writes nothing by itself.

![The Book screen: the Pipeline on the left with Outline done, Chapters
current, Assemble blocked and Read pending; the Chapters table in the
middle, grouped by part, with its Next line, filters and one button on
each row](../images/web/book-desktop.png)

## 📐 Step 1: plan the outline

On Home, choose the **Book** card. It asks for the book's folder under
`content/drafts/` and runs `draft spec init` after a confirmation, then
opens the Outline stage. A book that exists already is refused.

The Outline stage shows `spec.md` beside a tree of its parts, chapters
and sections, with the chapters that changed since the sign-off marked,
and the Next line naming them.
**Read** shows the text and **Edit** is a plain text box. **Save** runs
`draft spec write` after a confirmation. It never signs the outline, and
a signature already given stays as it is. Two things refuse a save, and
leave the file untouched:

- an outline that does not parse, whose problems are listed under the
  box;
- a `spec.md` that changed on disk since you began editing. **Reload
  from disk** loads it, and loses your edit.

You may also write the outline in your own editor, or ask the agent
([Plan the outline](../book/OUTLINE.md)), which has to ask you each time
it rewrites it.

**Align check** prints where the chapters and the outline disagree, once
there are chapters.

## ✅ Step 2: sign the outline off

**Sign the outline…** sits on the Next line until the outline is signed, and
then in the box under it. It runs `draft spec sign` after a confirmation,
where you may give a name to sign as. It is disabled while the box holds an
edit you have not saved or discarded. The sign-off is yours alone.

**Diff since sign-off** shows what changed in `spec.md` since the text
you signed. Signing keeps a copy of that text (`spec.signed.md`); where
there is no copy, the diff says so and asks you to sign again.

## ✏ Steps 3 and 4: write and accept the chapters

1. On **Outline**, open **Seed the chapters from the outline**. It runs
   `draft spec seed`; its confirmation shows what the dry run would
   write.
2. Fill in each chapter's `outline.md`, from that chapter's draft page
   (**Prepare › Outline**, [Outline and
   retrieval](OUTLINE-AND-RETRIEVAL.md)).
3. On **Chapters**, press **Write…** on a chapter that is not written.
   It puts a request built from the unit's brief in the Agent pane's
   prompt box. Nothing is sent, and the draft is not handed to the
   agent: hand it over from the draft's page, read the request, and send
   it, as [Write a draft](WRITING-A-DRAFT.md) does for any genre.
4. Review each chapter from its row, then **Accept** it.

To move a section into or out of a chapter, open the chapter's draft and
use **Carry…** ([Carrying a
section](DRAFT-ITERATION.md#-carrying-a-section-to-another-draft)). The
review step's **Book** panel shows what the carry does to the book, and
**Left for you** has buttons to the stages that need you next
([CARRY-TEXT.md](../CARRY-TEXT.md#-carrying-into-and-out-of-a-book-chapter)).

### The Chapters table

The table is grouped by part. The **Next** line above it names the
next chapter that needs you, with a button for it. **All**, **Needs
action**, **Stale** and **Accepted** choose the rows. Each row shows the
chapter's number (appendices are lettered), its state, whether its
citations check out, and how many findings are open on its review
agenda. The chapter's name links to its draft page. Each row has one
button:

| State | Button | What it does |
| --- | --- | --- |
| `not written yet` | **Write…** | fills the prompt box, as above |
| `drafted, not accepted` | **Accept** | runs `draft unit accept` after a confirmation |
| `changed since accepted` | **Re-accept** | the same |
| `accepted` | **Open** | shows the rendered chapter in an overlay, with **Re-render**, and its citations and agenda |

An accepted chapter also reads `changed since accepted` when the
outline's sections no longer match its headings. **Re-accept** is refused
until they do, and **Align check** on the Outline stage names the
differences.

The dialog of **Accept** lists the chapter's sources as grounding
papers, and none is ticked until you tick it.

The row's ⋯ menu holds **Open rendered**, **Edit the draft**, **Changes
since the last snapshot**, **Unit contract**, **Check citations**,
**Show agenda**, **Render this chapter**, **Copy section to another
draft…** and **Dossier**. **Changes since the last snapshot** opens the
chapter's [Versions page](BACKUP.md#-compare-two-versions) with its newest
report. An accepted chapter keeps its digest and not
its text, so there is no diff against the accepted text.

To work on several chapters at once:

- **Check part** and **Accept ready (n)** act on one part, and **Check
  all citations** and **Agenda all** on the book. *Ready* counts the drafted and
  stale chapters whose citations do not fail.
- Ticking rows turns on a bar with **Check citations**, **Agenda** and **Accept
  selected**.

Accepting several is one dialog that lists every unit: a unit already
accepted keeps the grounding papers recorded with it, and a first
acceptance records none. The citations of each unit are checked first, and
a unit the check or the contract refuses is left as it was while the
others go on. This is `draft unit accept-many`, which only a person can
run: an agent accepts one unit at a time, each with its own card.

Every result prints below the table.

## 📖 Step 5: build the registries

**Assemble…** runs the check and the build for you, in order. To build
one piece alone, open **Single steps** on the **Assemble** stage:

- **Build** runs `draft registry build`.
- **Build the back matter** runs it and also writes the Glossary, the
  List of Symbols, the index's term table and the
  [solutions](../book/SOLUTIONS.md).
- **Build the index** runs `draft registry index` once the book has
  compiled.
- **Check** runs `draft registry check`, which also reports a label
  defined in more than one chapter.
- **Excerpt** prints what the rest of the book settled that one
  chapter's generation should be told.

[Build the registries](../book/REGISTRIES.md) says what each holds.

## 📦 Steps 6 and 7: assemble and build

The **Assemble** stage runs [`draft book
assemble`](../CLI.md#-chitragupta-draft-book) as a job. The page states
what must hold first: the outline is signed, every chapter is accepted,
and the book has an author. **Assemble…** stays off until the first two
hold; the Next line says which comes first, with a button to its stage.

**Assemble…** opens one confirmation, and no later step asks again. In
it:

- **Build the PDF** is ticked. The style check and the verbatim scan of
  every chapter are not; both are advisory, and the scan is slow.
- **Author** is filled from the outline's `- author:` line. A name typed
  there is for that build only, so the outline needs no new sign-off.
  With no name in either place the button stays off, and nothing is
  invented.

While it runs, the page shows the ten steps, each marked *stops on
failure* or *reports only*, the step it is on, how long it has run, and
**Stop**. A reload, or a second window, shows the same run. A step that
stops the run is marked, and the Next line has a button to the stage that
fixes it. A tool
this machine lacks (TeX Live, pandoc, poppler) stops or skips its own
step.

A finished run lists the files it built, with size and time, and prints
what it found: the registry check's findings, the citations' count, the
LaTeX warnings, any figure alone on a page. **Assemble again** runs it
again; a chapter whose inputs are those of the last run keeps its
Markdown and Word. The run writes no prose and changes no chapter.

Under the results, **Did every paper the chapters cite reach the book?**
opens the one check that reads a whole book, `review union`. **Check the
book** files its report and shows it on the page.

[Assemble, build and sign off](../book/ASSEMBLE.md) has the terminal
twin, and `draft book status` prints what the last run did.

## 📖 Step 8: read the book

The **Read** stage shows what the assembly built. It records nothing and
has nothing to sign. Reading the book is the second human gate, and it
rests on your own judgement.

- **Show** picks what to read: **Entire book**, then the front matter,
  each part's chapters and the appendices, each with its page range in
  `book.pdf`. A chapter with no page range has no PDF of its own.
- **PDF** is the chapter's pages cut from `book.pdf`, so its numbering
  and citations read as they do in the book.
- **LaTeX** is the chapter's fragment as the book includes it, with
  citations resolved in the book's one bibliography.
- **Markdown** and **Word ↓** are the chapter's standalone render, with
  its own reference list, not the book's. Word downloads; the others
  open in the viewer.
- A format that was not built is greyed, with the reason. The **Entire
  book** has only the PDF and `book.tex`.
- **Download** saves what is shown, and **Open in a new tab ↗** opens a
  PDF. The list at the side names each PDF; press a name to show it.

The Next line leads to Assemble when the book is out of date, and gives
the reasons: a chapter, its acceptance or the outline changed after the
build, or the built book lacks a chapter. It does the same when the last
assembly did not finish. Nothing records that you read the book, so for a
current one it says that nothing is waiting.

A link to `#/book/<book>?stop=read&unit=<chapter>` opens Read on one
chapter.

## 🔧 Starting again

The Book card only starts a new book. Open an existing one from Home's
Continue tree.
