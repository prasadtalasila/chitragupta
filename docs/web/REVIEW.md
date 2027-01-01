# 🔍 Review a draft in the webapp

**Terminal twins:** [The review layer](../REVIEW.md),
[the agenda file](../AGENDA.md),
[citation provenance](../CITATION-PROVENANCE.md) and
[verbatim-reuse detection](../PLAGIARISM.md).

Status: **how-to.**

Decide whether a finished draft is good enough to hand over. This page
assumes a gated draft ([Write a draft](WRITING-A-DRAFT.md)); the
terminal twins say what each aid measures and how to read its report.

## 🔑 No review aid is a gate

A check that finds nothing is not a clean bill of health, and a check that
finds something blocks nothing. The draft saves, renders and backs up
whatever a report says.

## 🧩 The Checks page

**Review › Checks** holds the checks of a draft, grouped by the question
each answers. Choose one on the left to see it on the right. In a narrow
window you see the list, then one check, with **‹ All checks** to go back.

| Question | Check | Aid |
| --- | --- | --- |
| Do the sources hold? | Provenance: which passage in the source supports each citation | `review provenance` |
| | Support: whether the source says what the sentence claims (slow) | `review support` |
| | Quotation: whether each quote is in the source it cites | `review quotation` |
| | Coverage: whether your searches found papers the draft leaves out | `review coverage` |
| Is the wording mine? | Verbatim: whether any wording is copied from a paper (slow) | `review verbatim` |
| Is the argument supported? | Uncited: which sentences cite nothing | `review uncited` |
| | Synthesis: which paragraphs rest on one paper | `review synthesis` |
| Can this reader follow it? | Reader: what an agent found reading the draft as the reader on a card, or as its own (slow) | `review reader` |
| Who wrote it? | Authorship: which words are yours, a co-author's or an agent's | `review authorship` |
| This kind of document | Digest, in a verbatim digest only | `review digest` |
| | Union, only for a draft named `book.md` or `book.tex` in a book's folder | `review union` |

A book that **Assemble** made is checked where it was made, on the book's
[**Assemble** stage](WRITING-A-BOOK.md#-steps-6-and-7-assemble-and-build).

The check of a draft's figures, `review figure`, is on
[**Draft › Figures**](FIGURES-AND-TLDR.md#-figures-the-figures-step). The
prose has [a page of its own](#-style-the-prose-and-the-papers-to-write-like).

Opening the page runs nothing. It reads the reports on file, as
`review results` does in a terminal. In the list, *old* marks a report the
draft has changed since, *not run* a check with none, and *failed* a run that
ended with an error.

![Review › Checks on Verbatim: the checks on the left, grouped by
question, and on the right what the filed report counted and did not look
for, then its findings, each with its section, the shared words, the paper
and Show in draft](../images/web/verbatim-desktop.png)

An open check shows one sentence of what its report counted, then each
finding. The sentence says what the report did not look at. It is a count,
never a verdict.

- **Show in draft** goes to the finding's line in Read. Your browser's
  Back returns to the check.
- **Run**, or **Run again**, runs the check with its usual options and
  replaces its report. It files no PDF, which is most of the wait. It goes
  on if you leave the page.
- **Stop**, beside a running check, ends it. The last report stays as it
  was.
- **Run…**, on Reader, asks an agent for a reading instead ([Reader
  cards](PROFILES.md#-step-3-ask-for-a-reading)).
- **Run all but slow** runs the others one after another, with no PDF.
  Press **Stop** to end the one running and start no other.
- **Read the report** opens the whole report on the page.
- **Download ▾** offers the files the report has: PDF, Markdown, LaTeX and
  JSON. **Make the PDF** is there when the PDF is missing or older than the
  report.
- **More** holds the check with its options, and the other commands of its
  family. A line beside the buttons says when the report on file was given
  options of its own, since **Run again** would drop them.

Coverage needs a search to compare with. When the draft has none recorded,
the check says so and asks for a query.

**Other reports** lists what is on file for the draft and comes from none
of its checks, such as one an older release made.

A report is filed under `content/review/`, as a terminal's `--write` does,
and [what every report looks
like](../REVIEW.md#-what-every-report-looks-like) applies unchanged. A link
can narrow a check and its report to one paper: **Paper: …** above the
findings says so, and pressing it shows all of them again.

Style, Provenance, Support, Coverage, Uncited, Verbatim and Reader also put
their findings beside the text, as
[cards](DRAFT-ITERATION.md#-the-cards-beside-the-text).

### 🖊 Who wrote what

**Review › Checks › Authorship** shows one row for each author, with the
words, equations, code blocks and figures each wrote, how many are kept,
and their share. Text that changed with no record of who changed it counts
as a person's. **Declare author…** says who wrote it: **Author** starts as
`agents`, and you type over it to name a person. **Up to snapshot** limits
it to one version and the text before it, and a tick box to the change
that is not recorded yet. A confirmation says how many units change
author, and the report is filed again after ([what a declaration
does](../CLI.md#-declaring-an-author)).

**Contributors**, in the draft's toolbar outside Edit, tints the words an
agent run wrote that no one has changed since, and the equations, code
blocks and figures it created. Point at one, click it or tap it
for the skill that wrote it. It works on a Markdown draft only.

![Read view with the agent's untouched words tinted, and one sentence a
person rewrote left plain](../images/web/authorship-tint-desktop.png)

When a person has set
[`[author].id`](../DOSSIER.md#-sharing-a-draft-with-a-co-author), the
button also opens a row with one toggle for each author. Agents are on
at first. Each person has a colour, and pointing at a tinted word, or
clicking or tapping it, names who wrote it, with "(declared)" where a person [said
so](../CLI.md#-declaring-an-author). After six people the colours
repeat. Work recorded while no name was set is under **person**.

![Read view with two people's words and an agent's tinted apart, and a
toggle for each author above the
text](../images/web/authorship-authors-desktop.png)

## 🎨 Style: the prose, and the papers to write like

**Review › Style** has two tabs.

**Check this draft** runs `draft style` when you press **Check**. It lists
each finding with its sentence:

- **Delete "…"** or **Replace with "…"** changes the draft's file, after a
  confirmation that names each place and what it becomes. **Fix all *n*
  places** does the same for every place of one finding.
- **Dismiss…** takes an optional reason. The finding moves to **Dismissed**
  at the foot of the page, with **Restore**.
- **Show in draft** goes to its line.

When the draft changes, the fixes wait until you check again. **More** has
**Check in another language**, for this page's checks only. The Style cards
in Edit show the same findings, and check spelling while you type
([Style](DRAFT-ITERATION.md#style)).

**Papers to write like** is the style learnt from example papers
([`style.md`](../DOSSIER.md#stylemd-the-style-learnt-from-example-papers)):

1. Press **Choose papers…**. Search for a collection or a paper, and press
   its name to add it. Its **✕** removes it again. Mix as many of both as
   you like. A paper chosen twice counts once, and a range needs at least
   three.
2. Press **Measure**, and confirm. **Measured by the code** then shows the
   range of each feature in those papers.
3. Hand the draft to the agent, and press **Ask the agent to read them**.
   The request goes into the Agent pane's box. Read it, and press Send.
   **Seen by the agent** then lists the patterns it found and the papers
   each was seen in. The line under them counts its notes on the papers:
   up to date, out of date or missing.

**Where they clash with your standards** lists what the drafts will not
follow: the writing standards always win.

## 🗓 Activity: every draft at once

**Activity** in the top bar, or the address `#/activity`, lists every draft on
one screen: when it last changed, its step, its citations, its open agenda
items, and a chip per filed review report. A chip is blue when the report is
current, and amber, with its date, when the draft has changed since. A
`reader` report turns amber when its card or an earlier chapter changed, too.
A draft's name opens its steps. A report's chip opens it on **Checks**, on
**Figures** or, for the agenda, on **Report**. **Changed since**, **Draft**,
**Only drafts with stale reviews** and **Limit** narrow the list once you
press **Show**, and each filter set shows as a chip whose ✕ removes it. Below
900px the filters are behind a **Filters** button.

Nothing on it re-runs a review. In a terminal it is `review activity`.

## 🗺 The agenda, as one worklist

The agenda merges nine aids' filed reports into one ranked list. **It
reads their filed JSON and does not run them**, so file the aids you
want first. **Review › Report** shows it finding by finding:

- **Show the agenda** prints the agenda the filed reports make now,
  without filing it.
- **Read the report** opens the filed agenda's text on the page.
- **Rerun the agenda** files a fresh agenda from the filed reports.
- **Recheck the agenda**, once one is filed, runs `review agenda
  --baseline` against it. This re-runs the aids, and reports each
  finding as resolved, persisting, new or accepted.
- **Accept finding**, on each finding, records it as accepted after a
  confirmation. Later runs report it as accepted, not new. A card's
  **Accept** writes the same record ([the agenda
  file](../AGENDA.md#-accepting-a-citation-from-its-card)). A reader's
  finding has **Dismiss** instead, which asks nothing first. **Undo** shows
  after either.

![Review › Report: the filed agenda as a list of findings, each with its
class, section and citekey, and an Accept finding button under
each](../images/web/report-desktop.png)

To hand the `[unattended]` findings over, ask the agent in the Agent
pane to "work the review agenda". `agenda-reviser` repairs them one at a
time and gates after each.

## 🔖 From a citekey to its paper

While you check a sentence, its citekey takes you to the place in the
paper that was matched to that sentence. It works in Read and in Edit,
on Markdown and LaTeX drafts, with the cards shown or hidden.

| Do this on a citekey | You get |
| --- | --- |
| Point at it, or in Read move the focus to it | a preview: the paper's title, the page, the wording band and the first lines of the passage |
| `Shift`+click, or in Read `Enter` | the paper, open at that place |
| Tap it on a touch screen | the preview, whose **Open paper** opens the paper |

![Read view with the pointer on the second citekey of a paragraph: a box
under it holds the paper's title, "p. 1 · wording: weak", the matched
passage and an Open paper button](../images/web/citekey-preview-desktop.png)

`Esc` closes the preview, and closes the paper, which gives the focus
back to where it was. In Edit, `Shift`+click elsewhere still extends a
selection. The paper opens as **See source** on the sentence's [Source
card](DRAFT-ITERATION.md#sources) opens it, with **Accept** and
**Rephrase** when that card is flagged. What it opens at depends on the
evidence:

| The sentence's evidence | The preview says | The paper opens at |
| --- | --- | --- |
| a matched passage | the passage | the passage |
| a whole page only | that it is a whole page, not a passage | that page |
| none, as no words matched | that no passage shares the sentence's key words | its start, with the reason |
| not checked yet, or the sentence changed since | "Not checked yet", or that it changed | its start, with the reason |
| the paper has no readable text | the reason | nowhere, once the citation has been checked; before that, its start, with the reason |
| the citekey is not a parsed paper in your corpus | that it is not | nowhere |

A citekey typed since the last save is not checked until you save. The
reference list and a key in backticks are not citations, so they get no
preview.

While the cards are shown, the sources are [checked again for
you](DRAFT-ITERATION.md#sources). With the cards hidden, the check
starts when you point at a citekey that has not been checked, or whose
sentence changed. It runs in the background, once for each saved text,
and a preview still open fills in when it ends.

## 📖 Provenance and verbatim reuse

On the Checks page, **Provenance** gives, for each citation, the passage
in the cited source that supports it. **Verbatim** compares the draft with
the whole corpus. Its **More** has the rest of the family:

| Button | What it does |
| --- | --- |
| **Run with options…** | the scan, with the shortest run to look for and other limits |
| **Print to the console** | the same scan, printed and not filed |
| **Text overlap…** | the draft's paragraphs citing one source, against that source's text |
| **Locate…** | takes a citekey and a phrase, and gives the PDF page the phrase is on |
| **Recheck** | compares the draft with a filed report |
| **Re-file the verbatim report** | runs the quick half of the scan again and replaces the filed report |
| **Verbatim cards** | prints what the cards beside the text show |

An **Accept** on a Verbatim card, and **Run verbatim…** beside the
cards, can replace the filed scan report. Copy the report before you use
it as a `recheck` baseline.
[PLAGIARISM.md](../PLAGIARISM.md#-verbatim-cards) says why, and what
none of the checks can see.

## 💬 An opinion on one section

No aid says whether a section works for its reader. **Feedback…**, beside
Save in Edit, asks the agent for that: questions, notes and suggested
rewrites, as cards beside the sentences
([Iterating on a draft](DRAFT-ITERATION.md#-step-1-edit-the-file-where-it-is)).
Nothing keeps them. For new words in place of a passage you choose, [select
it in Edit](DRAFT-ITERATION.md#-rewriting-words-you-select). To ask
whether one kind of reader could follow the draft, and keep the answer, use
a [reader card](PROFILES.md).

## ⏱ What the review costs

The same as in a terminal: [What the layer
costs](../REVIEW.md#-what-the-layer-costs) has the figures.
