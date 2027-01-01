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

Check that **Corpus › Papers › All papers** lists your papers. The installs
and the project directory are the terminal twin's; the webapp starts
only inside a project.

## 📐 Step 1: start the draft

On Home, under **Start a draft**, choose the genre's card (in a
window under about 1340px, press **+ New draft** first). Its dialog has two tabs.

**Simple** asks these:

- **Title**: the draft's heading.
- **What is it about?** The topic, in your words. It may stay empty.
- **Who is the reader?** In your own words: what they know, and what they want.
  The text goes under `## Reader` in the draft's Scope. It may stay empty.
- **File**: the draft's path, suggested from the title and the genre's
  suffix. A draft that may gain figures is best in its own directory,
  such as `content/drafts/topic/survey.md`.
- **What should the agent write first?** For a survey, a thesis chapter
  or a textbook chapter: **The full draft**, or **A skeleton** of its
  points for you to cut and reorder first
  ([below](#-if-you-asked-for-a-skeleton-first)).

**Advanced** adds what the terminal twin's Steps 1 to 3 settle, each
optional:

| Step | What it holds |
| --- | --- |
| 1 Basics | the title, the topic, the file, and what the agent writes first |
| 2 Reader & scope | the **Reader card** the draft is written for, **No card** at first; the same box, **Who is the reader?**; what the draft covers and does not cover; and its **Language**: British, American or Indian English, **Other…** for a tag such as `de-DE`, or **Settle later**, as it is at first |
| 3 Argument | the condition, consequence and question, the key terms, and the objections, one per line as `objection \| section` |
| 4 Outline | the sections, each with a brief, claims and queries; and, where the genre has them, **Learn the style from example papers** and **Figure conventions** |

The [reader card](PROFILES.md) says which terms the reader knows. Your text
adds what is special to this draft.

![The New survey dialog on Advanced, at 2 Reader & scope: the reader card
ECE + ME chosen, two sentences on who the reader is, what the draft covers
and does not cover, and British English as its
language](../images/web/new-draft-reader-desktop.png)

The example papers are any mix of collections and single papers, chosen
from one search box under **Papers**, or the ones another draft learnt from
(**Same as a draft**).

![The New survey dialog on Advanced, at 4 Outline: one section filled
in with its brief and a query, the two Options below it, and Back and
Create draft](../images/web/new-draft-outline-desktop.png)

![The same dialog on a narrow window, the step tabs spread across the
full width](../images/web/new-draft-outline-narrow.png)

While **Next** or **Create draft** is disabled, a line under the form says
why: an empty title or file, a line that starts with `#` in a box where it
would read as a heading, a language that is not a tag, a card that can no
longer be used, a section with a heading but nothing in it, or a style with no
source picked. A section left wholly empty is ignored.

## 🗂 Step 2: create it, and the dossier comes with it

**Create draft** asks first, then runs `chitragupta draft dossier init`:
the draft file headed by the title, and the dossier with the scope, the
outline and the style you filled in. The agent is not involved. The
draft's page opens: on its Outline step with Retrieval beside it if you
used Advanced, on its Skeleton step if you asked for a skeleton under
Simple, and else on Content.

A strip at the top guides a draft that has only its title, or whose
skeleton is not written yet:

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
to its step, and **Pick evidence** opens the outline with Retrieval. The
strip goes away when the draft gains prose or the agent is handed it.

You can complete the scope later in **Prepare › Scope**. Above the text there
are two lists, the draft's **Language** and its **Reader card**. A choice in
either asks before it changes the file. **Other…** takes any other language, by
its tag. The figure conventions are on **Draft › Figures**, and the example
papers on **Review › Style**.

![Prepare › Scope of a new draft: British English and the reader card
ECE + ME in two lists on one line, with Open the card beside them, and
below them the scope, which records both and holds the text about the
reader](../images/web/scope-card-desktop.png)

## 🗺 Step 3: an outline (optional)

**Prepare › Outline** shows `outline.md`. **Retrieval** opens a search and
a paper beside it, and every pick files a passage into a section. [Outline and
retrieval](OUTLINE-AND-RETRIEVAL.md) has the whole step.

## 🗣 Step 4: hand it to the agent

Press **Hand to agent**, on the strip or on the draft's toolbar. That binds
the agent to the file: it may write that draft, its dossier and its
figures. If you have text that is not saved, a dialog asks to save it
first. From then on you read the draft and do not edit it, until you press
**Take back** ([While the agent holds the
draft](DRAFT-ITERATION.md#-while-the-agent-holds-the-draft)). On a draft
that still has only its title, it also puts the request in the prompt box,
which names `skeleton-writer` instead of the genre's skill if you asked for
a skeleton. Nothing is sent yet. If the agent is writing another draft, a
dialog asks before the grant moves.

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
| Read | opens it in Read, leaving the agent's grant as it was. Read follows what the agent writes |
| Edit | opens it in Edit, leaving the agent's grant as it was. While the agent holds this draft, it opens in Read |

**Hand to agent**, on a draft's own toolbar, does the same as Agent. The
button then becomes the menu **Agent writes ▾**, with **Take back** and
**Roll back…** ([Iterating on a
draft](DRAFT-ITERATION.md#-taking-the-agent-back-and-rolling-back)).

![A draft handed to the agent: Side by side and Edit are off, and the line
under the toolbar says why, "The agent is writing this draft. Take it back
to edit it.", with a Take back button; the Agent pane's header names the
draft it writes](../images/web/agent-desktop.png)

## 🦴 If you asked for a skeleton first

The agent writes the points, one a paragraph with its citekeys, and
stops ([GENRE.md](../GENRE.md#-a-skeleton-first)). You cut and reorder
them on **Draft › Skeleton**, then ask for the full draft. A draft with
only a title can ask for one there too: **Ask for a skeleton first**.

A chip beside the draft's name says how far it is: **Skeleton planned**,
**Skeleton**, **Expanding**, **Draft** or **Revised** ([the stage of a
draft](../DOSSIER.md#-the-stage-of-a-draft)). Until the prose is
finished, **Content** says "The full draft is not written yet" and links
to the skeleton: points are never shown as if they were prose.

### Cut, reorder and settle

Press **Take back** first, since the agent still holds the draft. If the
step was open meanwhile, it stays in Read: press **Edit**. Otherwise it
opens in Edit. Delete a point's paragraph to cut it, move it to
reorder it, then save. The line above the text counts the points, and what
you cut, moved and added since the agent wrote them: click a count to
list them. **N to settle** counts the **Skeleton** cards beside the text:

| Card | What you can do |
| --- | --- |
| **Claim without a source**: a claim of your outline the agent found nothing for | **Find a source** opens the [Query page](QUERY.md) with its words. **Keep as uncited** makes it a point, in a textbook chapter only. **Drop** deletes the line; the outline keeps the claim |
| **Pick not used** | **Add as a point** starts a point that cites it. **Drop here and in outline…** removes it from both files |
| **Reworded, or cut?**: a new point may be an old one in other words, or an old one's words are still in the text | **Same point**, or **I cut the old one** |
| **Heading differs** from the outline's | **Use the draft's heading**, **Use the outline's heading** or **Leave both** ([Outline and retrieval](OUTLINE-AND-RETRIEVAL.md#-when-a-heading-differs-from-the-draft)) |
| **Objective with no section**, in a textbook chapter | **Go to objectives** |
| **Point without support**: it cites nothing, or a paper with no `evidence.md` block | **Find a source** or **Drop**; in a textbook chapter, **Keep as uncited** for a point that cites nothing |
| **Not read as a point**: a paragraph with no marker | **Edit here** |

A card that edits the draft changes the open text only, and waits for
**Save**. Three write at once: an answer about a rewording goes to the
dossier, and dropping a pick or using the draft's heading changes
`outline.md`, after a confirmation. The dropped pick's own line in the
skeleton still goes with your next Save.

![Draft › Skeleton: the stage chip and the line "3 points, 1 cut, 5 to
settle" above the points in the editor, with Expand to a full draft on
the right, and Skeleton cards beside the points they are
about](../images/web/skeleton-desktop.png)

### Expand it

**Expand to a full draft** needs a saved draft. It first keeps your
version as the `skeleton-edited` snapshot, because the expansion
overwrites the file, then puts a request for `skeleton-expander` in the
prompt box. It sends nothing. If the snapshot fails, there is no request.
Press **Hand to agent** again before you send it, or the agent asks you
before it writes.
You may expand with cards still open: the agent asks you about a
rewording, and leaves out each claim without a source and each unused
pick, and says so.

Afterwards Content holds the prose, and Draft › Skeleton is a read-only
record of the points you approved and those you cut. **Show beside the
draft** puts the two next to each other. **Roll back to it…** puts the
skeleton back after a confirmation, and snapshots the present draft first.
While the prose is being written, **Ask for the expansion again** stands
in place of Show beside the draft.

**More**, at the foot of the step, records the skeleton's stage by hand, as
`draft dossier stage` does. The skills and **Expand to a full draft** do it
for you.

![Draft › Skeleton after expanding: "As you approved it", Read only, the
approved points with their citekeys and the cut one in grey, with Roll
back to it and Show beside the
draft](../images/web/skeleton-record-desktop.png)

## ✅ Step 6: gate, references, render

The skill runs these itself. After a hand edit, run them yourself, in
order:

1. **Check citations**, on the toolbar, runs `draft gate`; the line under
   the toolbar shows the result, and Read marks any citekey the gate did not know.
2. **References…**, last in Content's **⋯** menu, writes the References
   section after a dialog. **Heading** starts at the heading your draft
   already uses, and the dialog says what will be replaced. A small sign
   on **⋯** means that the section is still to be written. It is off for a
   LaTeX draft, whose references belong to the document that includes it.
3. **Draft › Render** shows the rendered files, one card each for PDF,
   Markdown, LaTeX and Word.

A line at the top of Render says whether the files are older than the
draft: **Draft changed since last render.**, **Up to date.** or **Not
rendered yet.** It compares the files' modification times. An older file
is tagged *old*, and the step reads *out of date* in the steps list.

- **Re-render ▾** offers two choices. It reads **Render ▾** the first time,
  and **Re-render now ▾** when the files are older than the draft.
  **Defaults** renders all four files at once. **Customize…** opens the
  `draft render` options first, and closes the form when you press
  **Render**. Fragment, Index terms and Omit solutions apply to the LaTeX
  file only.
- The page shows each format as it is rendered. One refused format gives
  its reason, which stays until the next render, and does not stop the
  rest. The render goes on if you leave the page.
- **View** opens a file below the cards: Markdown with its images and
  equations, those in the dossier's `math.md` included; LaTeX as its
  source with the equations typeset; a PDF one page at a time. Word only
  downloads, and **↗** opens the PDF in a new tab.

![Draft › Render with the draft saved after its last render: the line
"Draft changed since last render.", the PDF, Markdown, LaTeX and Word
cards each tagged old, Render marked out of date in the steps list, the
Evidence for reviewers card, and staleness-chapter.pdf open in the viewer
at page 1 of 2](../images/web/render-desktop.png)

**Evidence for reviewers**, below the files, makes the evidence sidecar: a
file that lists each cited paper you kept exact words from, with those
words ([which genres keep
one](../DOSSIER.md#-the-evidence-sidecar-decided-per-genre)). Give it to a
supervisor or an examiner who wants to check your sources. It holds
copyrighted wording, so do not publish it. **Make it ▾** asks for the
format. The card counts the papers and quotes, and says when the file is
out of date, or that no quote is kept yet and what to do about it.

## 🔍 Step 7: read the review aids

[Review a draft](REVIEW.md) covers the steps of the **Review** group:
Checks, Style and Report. A digest's own report is **Digest**, on
**Review › Checks**.

## 📝 Step 8: change something

Press [**Revise…**](DRAFT-ITERATION.md#-asking-for-a-revision) on the
toolbar, ask in the Agent pane in plain words, or change it yourself in
Edit.
[Iterating on a draft](DRAFT-ITERATION.md) has both.

## 💾 Step 9: back it up

On **Backup › Versions**, **Take a snapshot…** keeps the draft as it
stands, and **Back up everything…** writes it to a file you can keep
elsewhere ([Back up a draft](BACKUP.md)).

## 🚑 When something goes wrong

A refusal gives the core's words, under the draft's toolbar or in the
console. A
refused write leaves the files as they were. The terminal twin's last
section applies unchanged. When you doubt the toolchain, **Corpus ›
Project › Doctor** runs `chitragupta doctor`.
