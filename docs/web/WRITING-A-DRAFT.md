# ✍ Write a draft in the webapp

**Terminal twins:** [Write a survey](../WRITE-A-SURVEY.md),
[a thesis chapter](../WRITE-A-THESIS-CHAPTER.md),
[a textbook chapter](../WRITE-A-TEXTBOOK-CHAPTER.md),
[a tutorial](../WRITE-A-TUTORIAL.md),
[a deep-research report](../WRITE-A-DEEP-RESEARCH-REPORT.md) and
[a verbatim digest](../VERBATIM-DIGEST.md).

Status: **how-to.**

**Written for** an author who wants one draft out of their own library
and would rather follow it in a browser than a terminal. **Assumed:** a
synced corpus ([Import your library](IMPORT-LIBRARY.md)) and the webapp
running ([Quickstart](QUICKSTART.md)). **Not covered here:** what each
genre asks of the scope and the outline, which is its terminal twin's
Steps 1 to 3, and why each rule exists
([WRITING-STANDARDS.md](../WRITING-STANDARDS.md)). A book is
[Write a book](WRITING-A-BOOK.md).

## 🧭 Which card, which skill, which terminal twin

| Card on Home | Skill the request names | File | Terminal twin |
| --- | --- | --- | --- |
| Survey | `survey-writer` | `.md` | [WRITE-A-SURVEY.md](../WRITE-A-SURVEY.md) |
| Thesis chapter | `thesis-chapter-writer` | `.tex` | [WRITE-A-THESIS-CHAPTER.md](../WRITE-A-THESIS-CHAPTER.md) |
| Textbook chapter | `textbook-chapter-writer` | `.md` | [WRITE-A-TEXTBOOK-CHAPTER.md](../WRITE-A-TEXTBOOK-CHAPTER.md) |
| Tutorial | `tutorial-writer` | `.md` | [WRITE-A-TUTORIAL.md](../WRITE-A-TUTORIAL.md) |
| Deep research | `deep-research` | `.md` | [WRITE-A-DEEP-RESEARCH-REPORT.md](../WRITE-A-DEEP-RESEARCH-REPORT.md) |
| Digest | `review-digest` | `.md` | [VERBATIM-DIGEST.md](../VERBATIM-DIGEST.md) |

## 🎯 What you will have at the end

The same files as in a terminal: the draft under `content/drafts/`, its
dossier under `content/dossiers/`, the rendered copies under
`content/rendered/`, and whichever review reports you chose to file
under `content/review/`. The citation gate holds in the webapp as it
does anywhere: every citekey in the draft is in your `.bib` export and
was picked up by a real parse of a real PDF.

## 🔧 Before you start

Sync the corpus (**Corpus › Maintain › Sync**) and check the Ledger
lists your papers. The installs and the project directory are the
terminal twin's; the webapp starts only inside a project.

## 📐 Step 1: the topic and the file

On Home, under **Start a draft**, choose the genre's card. Its dialog
asks two things:

- **What is it about?** The topic, in your words.
- **File**: the draft's path, suggested from the topic and the genre's
  suffix. A draft that may gain figures is best in its own directory,
  such as `content/drafts/topic/survey.md`.

**Start** binds the agent to that file: it may write it, and nothing
else. The dialog then fills the Agent pane's prompt box with the
request, naming the genre, the file, the skill and the topic. Nothing is
sent yet. If the file exists already, the dialog says so and offers
**Add the request to the prompt** instead.

## 🗂 Step 2: the dossier

The webapp has no New dossier button: the skill makes the dossier when
it starts. To settle the reader, the scope and the glossary first, as
the terminal twin's Step 2 does:

1. Run its `chitragupta draft dossier init` in a terminal.
2. Open the draft from Home's Continue list.
3. Edit **Prepare › Scope**, which shows `scope.md` with the same
   toolbar as the draft.

## 🗺 Step 3: an outline (optional)

**Prepare › Outline** shows `outline.md` beside a paper, and every pick
files a passage into a section. With no outline yet it links to
**Prepare › Skeleton**, which writes one from the draft's headings.
[Outline and retrieval](OUTLINE-AND-RETRIEVAL.md) has the whole step.

## 🗣 Step 4: ask for the draft

Read the request in the prompt box, add the venue, the length and any
source that must be in it, and send it with `Ctrl+Enter`. The genre
skill runs in the Agent pane's conversation. Whenever it wants to write
something outside the bound draft, or run a command that changes the
project, a card asks you first
([APPROVAL-MODEL.md](../APPROVAL-MODEL.md)).

## ⏳ Step 5: while it works

The conversation shows each step of the skill as it runs, and the
console shows nothing until you press a button yourself. `Ctrl+.` stops
the agent's turn. Once the draft exists, open it from Home's Continue
list; its dialog offers **Agent**, **Read** and **Edit**:

| Button | What it does |
| --- | --- |
| Agent | binds the agent to this draft, then opens it |
| Read | opens it in Read, leaving the agent's grant as it was |
| Edit | opens it in Edit, leaving the agent's grant as it was |

![Home with a textbook chapter's Open dialog: its title, "Let the
agent write it, read it, or edit it yourself", and the Agent, Read and
Edit buttons](../images/web/home-desktop.png)

**Hand to agent**, on a draft's own toolbar, does the same as Agent.
The button then becomes the menu **Agent writes ▾**, with **Take back**
and **Roll back…** ([Iterating on a draft](DRAFT-ITERATION.md)).

![A draft handed to the agent: the toolbar's Agent writes menu open on
Take back and Roll back, and the Agent pane's header naming the draft
it writes](../images/web/agent-desktop.png)

## ✅ Step 6: gate, references, render

The skill runs these itself. After a hand edit, run them yourself, in
order:

1. **Gate**, on the toolbar, runs `draft gate`; the console shows the
   result, and Read marks any citekey the gate did not know.
2. **Draft › References** runs `draft references` after a
   confirmation.
3. **Draft › Render** opens on the draft's rendered files. A line at the
   top says whether they are older than the draft: **Draft changed
   since last render.** when the draft file was saved after any of
   them, **Up to date.** when it was not, and **Not rendered yet.** when
   there are none. The comparison is by file modification time. While
   any file is older, the step reads *out of date* in the steps list.
   Below the line is one card each for PDF, Markdown, LaTeX and Word,
   with **Download**, **View** for all but Word, and **↗** to open the
   PDF in a new tab. A file older than the draft is tagged *old*, and a
   format never rendered shows a dashed card.

   **Re-render** shows the `draft render` options, named in words, below
   the cards. **Render** runs `draft render` once for each format, in
   the order Markdown, LaTeX, PDF, Word, and marks each one done or
   names the reason it was refused. One refused format does not stop
   the rest. Fragment, Index terms and Omit solutions go to the LaTeX
   render only.

   **View** opens the file below the cards. Markdown shows its images
   and its equations, including those written in the dossier's
   `math.md`. LaTeX shows its source with the equations typeset. A PDF
   shows one page at a time, with page and zoom buttons.

![Draft › Render with the draft saved after its last render: the line
"Draft changed since last render.", the PDF, Markdown, LaTeX and Word
cards each tagged old, Render marked out of date in the steps list, and
staleness-chapter.pdf open in the viewer at page 1 of
2](../images/web/render-desktop.png)

**Draft › Evidence sidecar**, under Advanced, writes the evidence sidecar
for the genres that keep one.

## 🔍 Step 7: read the review aids

The **Review** group's guided steps are Style, Text overlap and Report,
the agenda that merges the rest. [Review a draft](REVIEW.md) covers each.
A digest's own report is **Review › Digest**, under Advanced.

## 📝 Step 8: change something

Ask in the Agent pane, in plain words, as the terminal twin does: the
bound agent revises the draft with `draft-reviser`. Or change it
yourself in Edit: Save writes the file, then runs the gate on it.
[Iterating on a draft](DRAFT-ITERATION.md) has both.

## 💾 Step 9: back it up

**Backup › Snapshot** keeps the draft as it stands, and
[Back up a draft](BACKUP.md) has the rest.

## 🚑 When something goes wrong

A refusal in the console names the command and gives the core's words,
as a terminal would. A refused write leaves the files as they were. The
terminal twin's last section applies unchanged. When you doubt the
toolchain, **Corpus › Health › Doctor** runs `chitragupta doctor`.
