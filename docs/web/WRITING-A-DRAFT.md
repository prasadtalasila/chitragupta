# ✍ Write a draft in the webapp

**Terminal twins:** [Write a survey](../WRITE-A-SURVEY.md),
[a thesis chapter](../WRITE-A-THESIS-CHAPTER.md),
[a textbook chapter](../WRITE-A-TEXTBOOK-CHAPTER.md),
[a tutorial](../WRITE-A-TUTORIAL.md),
[a deep-research report](../WRITE-A-DEEP-RESEARCH-REPORT.md) and
[a verbatim digest](../VERBATIM-DIGEST.md).

Status: **how-to.**

This page takes one draft from a card on Home to a rendered file, and
assumes a synced corpus ([Import your library](IMPORT-LIBRARY.md)) and
the webapp running ([Quickstart](QUICKSTART.md)). A book is [Write a
book](WRITING-A-BOOK.md).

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

The draft under `content/drafts/`, its dossier under
`content/dossiers/`, the rendered copies under `content/rendered/`, and
the review reports you filed under `content/review/`. Every citekey in
the draft is in your `.bib` export and was picked up by a real parse of
a real PDF.

## 🔧 Before you start

Check that **Corpus › Papers › Ledger** lists your papers. The installs
and the project directory are the terminal twin's; the webapp starts
only inside a project.

## 📐 Step 1: start the draft

On Home, under **Start a draft**, choose the genre's card (below 1200px,
press **+ New** first). Its dialog has two tabs.

**Simple** asks three things:

- **Title**: the draft's heading.
- **What is it about?** The topic, in your words. It may stay empty.
- **File**: the draft's path, suggested from the title and the genre's
  suffix. A draft that may gain figures is best in its own directory,
  such as `content/drafts/topic/survey.md`.

**Advanced** adds what the terminal twin's Steps 1 to 3 settle, each
optional:

| Step | What it holds |
| --- | --- |
| 1 Basics | the same title, topic and file |
| 2 Reader & scope | the reader, what the draft covers and does not cover, and its language, as a tag such as `en-GB` |
| 3 Argument | the condition, consequence and question, the key terms, and the objections, one per line as `objection \| section` |
| 4 Outline | the sections, each with a brief, claims and queries; and, where the genre has them, **Learn the style from example papers** and **Figure conventions** |

The example papers come from a **Collection**, from **Papers** you find
in the ledger, or from the ones another draft learnt from (**Same as a
draft**).

![The New survey dialog on Advanced, at 4 Outline: one section filled
in with its brief and a query, the two Options below it, and Back and
Create draft](../images/web/new-draft-outline-desktop.png)

![The same dialog on a narrow window, the step tabs spread across the
full width](../images/web/new-draft-outline-narrow.png)

While **Next** or **Create draft** is disabled, a line under the form
says why: an empty title or file, a language that is not a tag, a
section with a heading but nothing in it, or a style with no source
picked. A section left wholly empty is ignored.

## 🗂 Step 2: create it, and the dossier comes with it

**Create draft** asks first, then runs `chitragupta draft dossier init`:
the draft file headed by the title, and the dossier with the scope, the
outline and the style you filled in. The agent is not involved. The
draft's page opens, on its Retrieval step if you used Advanced.

A strip at the top guides a draft that has only its title:

![The step strip of a new draft: Basics ticked, Scope and Pick evidence
not yet done, Outline filled in but not run yet, and a Hand to agent
button](../images/web/draft-strip-desktop.png)

| Part | Ticks once |
| --- | --- |
| **Basics** | the draft exists |
| **Scope** | `scope.md` names the reader and what the draft covers, and a language is recorded |
| **Outline** | every query `outline.md` declares has run and the draft has a heading for each outline section |
| **Pick evidence** | retrieval is logged and `evidence.md` holds a block |

◐ marks a part you have filled in that has not run yet. Each name links
to its step. The strip goes away when the draft gains prose or the agent
is handed it. You can complete the scope later in **Prepare › Scope**,
and the figure style in **Dossier › Figure conventions**.

## 🗺 Step 3: an outline (optional)

**Prepare › Outline** shows `outline.md` beside a paper, and every pick
files a passage into a section. [Outline and
retrieval](OUTLINE-AND-RETRIEVAL.md) has the whole step.

## 🗣 Step 4: hand it to the agent

Press **Hand to agent**, on the strip or on the draft's toolbar. That
binds the agent to the file: it may write that draft, its dossier and
its figures. On a draft that still has only its title, it also puts the
request in the prompt box. Nothing is sent yet. If the agent is writing
another draft, a dialog asks before the grant moves.

Read the request, add the venue, the length and any source that must be
in it, and send it with `Ctrl+Enter`. Whenever the agent wants to write
outside the bound draft, or to run a command that changes the project, a
card asks you first ([APPROVAL-MODEL.md](../APPROVAL-MODEL.md)).

## ⏳ Step 5: while it works

The conversation shows each step of the skill as it runs. `Ctrl+.` stops
the agent's turn. Open the draft from Home's Continue tree; its dialog
offers three buttons:

| Button | What it does |
| --- | --- |
| Agent | binds the agent to this draft, then opens it |
| Read | opens it in Read, leaving the agent's grant as it was |
| Edit | opens it in Edit, leaving the agent's grant as it was |

**Hand to agent**, on a draft's own toolbar, does the same as Agent. The
button then becomes the menu **Agent writes ▾**, with **Take back** and
**Roll back…** ([Iterating on a
draft](DRAFT-ITERATION.md#-taking-the-agent-back-and-rolling-back)).

![A draft handed to the agent: the toolbar's Agent writes menu open on
Take back and Roll back, and the Agent pane's header naming the draft
it writes](../images/web/agent-desktop.png)

## ✅ Step 6: gate, references, render

The skill runs these itself. After a hand edit, run them yourself, in
order:

1. **Gate**, on the toolbar, runs `draft gate`; the console shows the
   result, and Read marks any citekey the gate did not know.
2. **Draft › References** runs `draft references` after a confirmation.
3. **Draft › Render** shows the rendered files, one card each for PDF,
   Markdown, LaTeX and Word.

A line at the top of Render says whether the files are older than the
draft: **Draft changed since last render.**, **Up to date.** or **Not
rendered yet.** It compares the files' modification times. An older file
is tagged *old*, and the step reads *out of date* in the steps list.

- **Re-render** shows the `draft render` options. **Render** then runs
  it once for each format, in the order Markdown, LaTeX, PDF, Word. One
  refused format gives its reason and does not stop the rest. Fragment,
  Index terms and Omit solutions apply to the LaTeX file only.
- **View** opens a file below the cards: Markdown with its images and
  equations, those in the dossier's `math.md` included; LaTeX as its
  source with the equations typeset; a PDF one page at a time. Word only
  downloads, and **↗** opens the PDF in a new tab.

![Draft › Render with the draft saved after its last render: the line
"Draft changed since last render.", the PDF, Markdown, LaTeX and Word
cards each tagged old, Render marked out of date in the steps list, and
staleness-chapter.pdf open in the viewer at page 1 of
2](../images/web/render-desktop.png)

**Draft › Evidence sidecar**, under Advanced, writes the evidence
sidecar for the genres that keep one.

## 🔍 Step 7: read the review aids

[Review a draft](REVIEW.md) covers the steps of the **Review** group. A
digest's own report is **Review › Digest**, under Advanced.

## 📝 Step 8: change something

Ask in the Agent pane, in plain words, or change it yourself in Edit.
[Iterating on a draft](DRAFT-ITERATION.md) has both.

## 💾 Step 9: back it up

**Backup › Snapshot** keeps the draft as it stands ([Back up a
draft](BACKUP.md)).

## 🚑 When something goes wrong

A refusal in the console names the command and gives the core's words. A
refused write leaves the files as they were. The terminal twin's last
section applies unchanged. When you doubt the toolchain, **Corpus ›
Project › Doctor** runs `chitragupta doctor`.
