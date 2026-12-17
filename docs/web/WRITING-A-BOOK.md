# 📕 Write a book in the webapp

**Terminal twins:** [Write a book](../WRITE-A-BOOK.md) and its step
pages: [Plan the outline](../book/OUTLINE.md),
[Sign the outline off](../book/SIGN-OFF.md),
[Write and accept the chapters](../book/CHAPTERS.md),
[Build the registries](../book/REGISTRIES.md) and
[Assemble, build and sign off](../book/ASSEMBLE.md).

Status: **how-to.**

**Written for** someone drafting a book through the browser.
**Assumed:** a synced corpus, and the terminal twin's opening sections,
which say why a book has two human sign-offs and everything between them
is mechanical. **Not covered here:** front matter, appendices, back matter, the
index, a changed outline and a retrofit. They have no screen of their
own: follow the terminal twin's workflow pages, and use the Book
screen's rows below where those pages name a command.

## 🔭 The steps, at a glance

`#/book/<book>` draws the book's pipeline as a subway of stages, each
with its panel. The stages are the terminal twin's steps, grouped:

| Stage | Terminal steps | Actions | Row of commands |
| --- | --- | --- | --- |
| Outline | 1, 2, 3 | Read, Edit and Diff since sign-off on `spec.md`; Align check; **Save**; **Sign the outline** | Seed the chapters |
| Chapters | 3b, 4 | Status; per chapter: Status, Gate, Show agenda, **Accept chapter** | Contract, Status |
| Assemble | 5, 6, 7 | Status, Gate, Assemble (not yet available) | Build, Build the back matter, Build the index, Check, Excerpt |

Each stage shows its state (done, current, blocked, changed since
sign-off), and the Chapters stage lists each chapter with its own. The
outline's stage is the spec's, or the spec's problems when it does not
parse. Reading the assembled book has no stage yet: it is your own
judgement, and no command records it.

![The Book screen: the Pipeline subway on the left with Outline done,
Chapters current with one chapter unwritten and one accepted, and
Assemble blocked; the Chapters panel in the middle with its Status
action and its Contract and Status row](../images/web/book-desktop.png)

## 📐 Step 1: plan the outline

On Home, choose the **Book** card. It asks for the book's folder under
`content/drafts/` and runs `draft spec init` after a confirmation, then
opens the Book screen at the Outline stage. A book that exists already
is refused, as in a terminal.

The Outline stage shows `spec.md` beside a tree of its parts, chapters
and sections, with the chapters that changed since the sign-off marked.
**Read** shows the text. **Edit** is a plain text box; **Save** runs
`draft spec write` after a confirmation, replacing `spec.md` with the
text in the box. Saving never signs the outline, and a signature already
given stays as it is. An outline that does not parse is refused and its
problems are listed under the box; the file is not touched. A save is
also refused when `spec.md` changed since the stage read it, perhaps in
a terminal; read it again, then edit. You may still write the outline in
your own editor, or ask the agent, as [Plan the
outline](../book/OUTLINE.md) describes. The agent may not rewrite it
without asking you each time.

**Align check** prints where the chapters and the outline disagree, in
the same panel.

## ✅ Step 2: sign the outline off

**Sign the outline…** sits in the bar above the text. It runs `draft
spec sign` after a confirmation worded as the agent's sign-off card is,
and is disabled while the box holds an edit you have not saved or
discarded. As in a terminal, the sign-off is yours and only yours.
**Diff since sign-off** shows what changed in `spec.md` since the text
you signed. `sign` keeps a copy of that text beside `signoff.md`
(`spec.signed.md`); an outline signed before that copy existed gets one
at its first edit in the webapp, and one edited in a terminal first has
none, so the diff says so and asks you to sign again.

## ✏ Steps 3 and 4: write and accept the chapters

1. **Outline › Seed the chapters** runs `draft spec seed`; its confirmation
   shows what the dry run would write.
2. Fill in each chapter's `outline.md`, from that chapter's draft
   workspace (**Prepare › Outline**, [Outline and
   retrieval](OUTLINE-AND-RETRIEVAL.md)).
3. **Chapters › Contract** prints a chapter's contract. Then ask the
   agent for the chapter, as [Write a draft](WRITING-A-DRAFT.md) does
   for any genre.
4. **Outline › Align check** reports where the chapters and the outline
   disagree.
5. On the chapter's row, **Gate** and **Show agenda**, then **Accept
   chapter**, which runs `draft unit accept` after a confirmation.
6. To move a section into or out of a chapter, open the chapter's draft
   and use **Carry…**. Chapters appear in the target list under their
   book, marked with their state. The review step's **Book** panel shows
   the chapter going from accepted to stale, the new registry and outline
   findings, an **Add it to the spec** tick (the outline then needs
   signing again), and **Left for you**, whose buttons open the Chapters,
   Assemble or Outline stage. See [Carry](../CARRY-TEXT.md#-carrying-into-and-out-of-a-book-chapter).

## 📖 Step 5: build the registries

The **Assemble** stage's row holds the registry commands:

- **Build** runs `draft registry build`.
- **Build the back matter** runs it and also writes the Glossary, the
  List of Symbols, the index's term table and the
  [solutions](../book/SOLUTIONS.md).
- **Check** runs `draft registry check`, which also reports a label
  defined in more than one chapter.
- **Excerpt** prints what the rest of the book settled that one
  chapter's generation should be told.

[Build the registries](../book/REGISTRIES.md) says what each holds.

## 📦 Steps 6 to 8: assemble, build and sign off

The **Assemble** button is not yet available in the webapp. Ask the
agent to assemble the book, which runs the `book-assembler` skill, or
follow [Assemble, build and sign off](../book/ASSEMBLE.md) in a terminal
for `book.tex`, the LaTeX runs and `review union`. **Build the index**
runs `draft registry index` once the book has compiled. The second
sign-off is reading the book, which no screen does for you.

## 🔧 Starting again

Starting a book is only Home's Book card, since `draft spec init`
refuses a book that exists. Open an existing book from Home's Continue
list.
