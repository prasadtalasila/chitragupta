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

A step that finds nothing is not a clean bill of health, and a step that
finds something blocks nothing. The draft saves, renders and backs up
whatever a report says.

## 🧩 The aids, as steps

The **Review** group holds the aids. Style, Text overlap and Report are
guided steps; the rest are under Advanced, **+ Add a step**.

| Step | What its buttons run |
| --- | --- |
| Style (guided) | `draft style`, its `fix`, `dismiss` and `restore` |
| Text overlap (guided) | `review verbatim overlap`: the draft's paragraphs citing one source, against that source's text |
| Report (guided) | `review agenda`: show, file, recheck against a baseline, accept a finding |
| Style notes | `draft style-notes show` |
| Verbatim | the whole `review verbatim` family |
| Provenance | `review provenance`, to read, to file, or to check the changed sentences |
| Figure, Coverage, Quotation, Support, Synthesis, Uncited, Union | the `review` aid of that name, to read or to file |
| Digest | `review digest`, to read, to file, or to recheck against a baseline |
| Authorship | `review authorship`, to read or to file |

A read prints its answer to the console. **File the report** writes what
a terminal's `--write` writes under `content/review/`: the report and
its JSON sibling. The report then opens read-only below the buttons,
with **Download**. [What every report looks
like](../REVIEW.md#-what-every-report-looks-like) applies unchanged.

Style, Provenance, Support, Coverage, Uncited and Verbatim also put
their findings beside the text, as
[cards](DRAFT-ITERATION.md#-the-cards-beside-the-text).

### 🖊 Who wrote what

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

## 📋 The review page

**Open reviews** in a draft's ⋯ menu on Home, or the address
`#/drafts/<key>/-/reviews`, opens its review page: one row per review
kind, each with the age of its filed report or "not run". The agenda
opens first once it has run. **.md** and **.json** switch between a
report and its JSON sibling. Both are read-only, since the next run of
the aid rewrites them. A kind never run names the command that files its
report.

## 🗓 Activity: every draft at once

**Activity** in the top bar, or the address `#/activity`, lists every
draft on one screen: when it last changed, its step, its citations, its
open agenda items, and a chip per filed review report. A chip is blue when
the report is newer than the draft, and amber, with its date, when it is
older. A draft's name opens its steps; a report's chip opens that
report. **Changed since**, **Draft**, **Only drafts with stale reviews**
and **Limit** narrow the list once you press **Show**, and each filter
set shows as a chip whose ✕ removes it. Below 900px the filters are
behind a **Filters** button.

Nothing on it re-runs a review. In a terminal it is `review activity`.

## 🗺 The agenda, as one worklist

The agenda merges eight aids' filed reports into one ranked list. **It
reads their filed JSON and does not run them**, so file the aids you
want first. **Review › Report** shows it finding by finding:

- **Show the agenda** prints the agenda the filed reports make now,
  without filing it.
- **Rerun the agenda** files a fresh agenda from the filed reports.
- **Recheck the agenda**, once one is filed, runs `review agenda
  --baseline` against it. This re-runs the aids, and reports each
  finding as resolved, persisting, new or accepted.
- **Accept finding**, on each finding, records it as accepted after a
  confirmation. Later runs report it as accepted, not new. A card's
  **Accept** writes the same record ([the agenda
  file](../AGENDA.md#-accepting-a-citation-from-its-card)).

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

**Review › Provenance** gives, for each citation, the passage in the
cited source that supports it, and its score. **Review › Verbatim**
scans the draft against the whole corpus:

| Button | What it does |
| --- | --- |
| **Scan** | prints the findings |
| **File scan report** | files them |
| **Overlap** | the Text overlap step, for one source |
| **Locate…** | takes a citekey and a phrase, and gives the PDF page the phrase is on |
| **Recheck** | compares the draft with a filed report |
| **Re-file the verbatim report** | runs the scan again and replaces the filed report |
| **Verbatim cards** | prints what the cards beside the text show |

An **Accept** on a Verbatim card, and **Run verbatim…** beside the
cards, can replace the filed scan report. Copy the report before you use
it as a `recheck` baseline.
[PLAGIARISM.md](../PLAGIARISM.md#-verbatim-cards) says why, and what
none of the checks can see.

![Review › Verbatim: the filed scan's Markdown, TeX, PDF and JSON files,
each with Download and the PDF with Open, above the scan report shown
read-only](../images/web/verbatim-desktop.png)

## 💬 An opinion on one section

No aid says whether a section works for its reader. **Feedback…**, beside
Save in Edit, asks the agent for that: questions, notes and suggested
rewrites, as cards beside the sentences
([Iterating on a draft](DRAFT-ITERATION.md#-step-1-edit-the-file-where-it-is)).
Nothing keeps them. For new words in place of a passage you choose, [select
it in Edit](DRAFT-ITERATION.md#-rewriting-words-you-select).

## ⏱ What the review costs

The same as in a terminal: [What the layer
costs](../REVIEW.md#-what-the-layer-costs) has the figures.
