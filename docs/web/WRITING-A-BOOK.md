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
| Chapters | 3b, 4 | One table of the chapters by part, with **Accept**, **Re-accept**, **Open** or **Write…** on each row, a ⋯ menu, **Gate part**, **Accept ready**, **Gate all**, **Agenda all** and **Accept selected** | none |
| Assemble | 5, 6, 7 | Status, Gate, Assemble (not yet available) | Build, Build the back matter, Build the index, Check, Excerpt |

Each stage shows its state (done, current, blocked, changed since
sign-off). The outline's stage is the spec's, or the spec's problems when
it does not parse. Reading the assembled book has no stage yet: it is
your own judgement, and no command records it.

![The Book screen: the Pipeline subway on the left with Outline done,
Chapters current and Assemble blocked; the Chapters table in the middle,
grouped by part, with its Next banner, filters and one button on each
row](../images/web/book-desktop.png)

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
3. On **Chapters**, a chapter that is not written has **Write…**. It
   reads the unit's contract and puts a request built from its brief in
   the Agent pane's prompt box. Nothing is sent, and the draft is not
   handed to the agent: hand it over from the draft's page, read the
   request, and send it, as [Write a draft](WRITING-A-DRAFT.md) does for
   any genre. The row's ⋯ menu also prints the **Unit contract**.
4. **Outline › Align check** reports where the chapters and the outline
   disagree.
5. Review each chapter from its row, as the next section describes, then
   **Accept** it.
6. To move a section into or out of a chapter, open the chapter's draft
   and use **Carry…**. Chapters appear in the target list under their
   book, marked with their state. The review step's **Book** panel shows
   the chapter going from accepted to stale, the new registry and outline
   findings, an **Add it to the spec** tick (the outline then needs
   signing again), and **Left for you**, whose buttons open the Chapters,
   Assemble or Outline stage. See [Carry](../CARRY-TEXT.md#-carrying-into-and-out-of-a-book-chapter).

### The Chapters table

The Chapters stage is one table, grouped by part, with a **Next** banner
above it that names the next chapter that needs you and a button for it.
Each part has a row of its own, and **All**, **Needs action**, **Stale**
and **Accepted** cut the table down to what you want to see. Each row
shows the chapter's number (appendices are lettered), its state
(`accepted`, `changed since accepted`, `drafted, not accepted` or `not
written yet`), the gate's verdict on its draft, and how many findings
are open on its review agenda.

- The chapter's name links to its draft page.
- Each row has one button: **Open** for an accepted chapter, **Re-accept**
  for a stale one, **Accept** for a drafted one and **Write…** for one
  not written. **Open** shows the rendered chapter in an overlay, the
  draft's Render view with its stale-render warning and **Re-render**,
  and the gate and agenda in its footer.
- **Accept** and **Re-accept** run `draft unit accept` after a
  confirmation. Grounding papers are chosen there, in the dialog's
  sources, and none is ticked until you tick it.
- The row's ⋯ menu holds **Open rendered**, **Edit the draft**,
  **Changes since the last snapshot** (the draft's Redline step: an
  accepted chapter keeps its digest and not its text, so there is no
  diff against the accepted text), **Unit contract**, **Run gate**,
  **Show agenda**, **Render this chapter**, **Copy section to another
  draft…** (open the draft, select the section, and use Carry) and
  **Dossier**.
- A part's row has **Gate part** and **Accept ready (n)**, which counts
  the part's drafted and stale chapters whose gate does not fail. The
  book bar has **Gate all**, **Agenda all** and a link to the Outline
  stage.
- Ticking rows turns on a bar with **Gate**, **Agenda** and **Accept
  selected**. Accepting several chapters, from there or from **Accept
  ready**, is one dialog that lists every unit and what it will be
  recorded with: a unit already accepted keeps the grounding papers
  recorded with it, and a first acceptance records none. Each unit
  runs the citation gate first and is recorded on its own digest, and a
  unit the gate or the contract refuses is left as it was while the
  others go on. This is `draft unit accept-many`; only a person runs it,
  since an agent is refused it and accepts one unit at a time with its
  own card.

Every result prints in the paper below the table, never in a side sheet,
with names relative to the book. At 375px the table has no Gate or
Agenda column; each chapter's name carries them under it.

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
