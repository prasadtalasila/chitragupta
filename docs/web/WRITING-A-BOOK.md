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

`#/book/<book>` draws the book's pipeline as a subway of stops, each
with its panel. The stops are the terminal twin's steps, grouped:

| Stop | Terminal steps | Actions | Row of commands |
| --- | --- | --- | --- |
| Spec | 1, 3 | Status, Spec status, Show outline | Seed the chapters, Align |
| Sign-off 1 | 2 | Status, Spec status, Show outline, **Sign the outline** | none |
| Chapters | 3b, 4 | Status; per chapter: Status, Gate, Show agenda, **Accept chapter** | Contract, Status |
| Assemble | 5, 6, 7 | Status, Gate, Assemble (not yet available) | Build, Build the back matter, Build the index, Check, Excerpt |
| Sign-off 2 | 8 | Status | none |

Each stop shows its state (done, current, blocked, not recorded), and
the Chapters stop lists each chapter with its own.

![The Book screen: the Pipeline subway on the left with Spec and
Sign-off 1 done, Chapters current with one chapter unwritten and one
accepted, Assemble blocked and Sign-off 2 not recorded; the Chapters
panel in the middle with its Status action and its Contract and Status
row](../images/web/book-desktop.png)

## 📐 Step 1: plan the outline

On Home, choose the **Book** card. It asks for the book's folder under
`content/drafts/` and runs `draft spec init` after a confirmation, then
opens the Book screen. A book that exists already is refused, as in a
terminal. The webapp has no editor for `spec.md`: write the parts,
chapters and sections in your own editor or ask the agent, as
[Plan the outline](../book/OUTLINE.md) describes, and check them with
the Spec stop's **Show outline** and **Spec status**.

## ✅ Step 2: sign the outline off

**Sign-off 1 › Sign the outline** runs `draft spec sign` after a
confirmation worded as the agent's sign-off card is. As in a terminal,
the sign-off is yours and only yours.

## ✏ Steps 3 and 4: write and accept the chapters

1. **Spec › Seed the chapters** runs `draft spec seed`; its confirmation
   shows what the dry run would write.
2. Fill in each chapter's `outline.md`, from that chapter's draft
   workspace (**Prepare › Outline**, [Outline and
   retrieval](OUTLINE-AND-RETRIEVAL.md)).
3. **Chapters › Contract** prints a chapter's contract. Then ask the
   agent for the chapter, as [Write a draft](WRITING-A-DRAFT.md) does
   for any genre.
4. **Spec › Align** reports where the chapters and the outline disagree.
5. On the chapter's row, **Gate** and **Show agenda**, then **Accept
   chapter**, which runs `draft unit accept` after a confirmation.
6. To move a section into or out of a chapter, open the chapter's draft
   and use **Carry…**. Chapters appear in the target list under their
   book, marked with their state. The review step's **Book** panel shows
   the chapter going from accepted to stale, the new registry and outline
   findings, an **Add it to the spec** tick (the outline then needs
   signing again), and **Left for you**, whose buttons open the Chapters,
   Assemble or Outline stop. See [Carry](../CARRY-TEXT.md#-carrying-into-and-out-of-a-book-chapter).

## 📖 Step 5: build the registries

The **Assemble** stop's row holds the registry commands:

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
