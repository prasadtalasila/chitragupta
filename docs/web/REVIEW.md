# 🔍 Review a draft in the webapp

**Terminal twins:** [The review layer](../REVIEW.md),
[the agenda file](../AGENDA.md),
[citation provenance](../CITATION-PROVENANCE.md) and
[verbatim-reuse detection](../PLAGIARISM.md).

Status: **how-to.**

**Written for** you, once a draft is finished, deciding from the
browser whether it is good enough to hand over. **Assumed:** a gated
draft ([Write a draft](WRITING-A-DRAFT.md)). **Not covered here:** what
each aid measures and how to read its report. The terminal twins cover
both, and neither changes with where you run the aid.

## 🔑 No review aid is a gate

As in a terminal, a step that finds nothing is not a clean bill of
health, and a step that finds something blocks nothing. The draft
saves, renders and backs up whatever a report says.

## 🧩 The aids, as steps

The **Review** group holds the aids. Style, Text overlap and Report are
guided steps; the rest are under Advanced, **+ Add a step**.

| Step | What its buttons run |
| --- | --- |
| Style (guided) | `draft style` |
| Text overlap (guided) | `review verbatim overlap` |
| Report (guided) | `review agenda`: show, file, recheck against a baseline, accept a finding |
| Style notes | `draft style-notes show` |
| Verbatim | `review verbatim scan`, `scan --write` (**File scan report**), `overlap`, `locate` (**Locate…**) and `recheck` |
| Provenance | `review provenance`, to read or to file |
| Figure, Coverage, Quotation, Support, Synthesis, Uncited, Union | the `review` aid of that name, to read or to file (**File the report**) |
| Digest | `review digest`, to read, to file, or to recheck against a baseline |
| Authorship | `review authorship`, to read or to file: who wrote the words, equations, code blocks and figures, and each one's share of the draft |

A read prints its answer to the console. **File the report** writes
what a terminal's `--write` writes under `content/review/`: the report
and its JSON sibling. The report then opens read-only below the
buttons, with **Download**.

**Agent text**, in the draft's toolbar outside Edit, tints the words an
agent run wrote that no one has changed since, and the equations, code
blocks and figures it created, from the same report; hover one for the
skill that wrote it. It works on a Markdown draft only.

When the report names a person ([`[author].id`](../DOSSIER.md#-sharing-a-draft-with-a-co-author)),
the button becomes **Authors** after its first press and opens a row with
one toggle for each author, in the report's order. Agents are on at
first. Each person has a colour, and hovering a tinted word names who
wrote it. After six people the colours repeat.

![Read view with two people's words and an agent's tinted apart](../images/web/authorship-authors-desktop.png)

![Read view with the agent's untouched words tinted](../images/web/authorship-tint-desktop.png)

Each step runs the same command as a terminal, so the terminal twin's
[What every report looks like](../REVIEW.md#-what-every-report-looks-like)
applies unchanged.

## 📋 The review page

A draft's **Reviews** chip in Home's Continue tree, or the address
`#/drafts/<key>/-/reviews`, opens its review page: one row per review
kind (Agenda, Coverage, Provenance, Support, Synthesis, Uncited,
Verbatim, Quotation), each with the age of its filed report or "not
run". The agenda opens first once it has run. The chosen report shows
read-only, since the next run of its aid rewrites it; **.json** shows
its JSON sibling. A kind never run says so and names the command that
files its report.

## 🗓 Activity: every draft at once

**Activity** in the top bar's place switcher, or the address
`#/activity`, lists every draft on one screen: when it last changed,
its step, its gate, its open agenda items, and a chip per filed review
report, green when it is newer than the draft and amber, with its date,
when it is older. A draft's name opens its steps; a report's chip opens
that report. **Changed since**, **Draft**, **Only drafts with stale
reviews** and **Limit** narrow the list, and each filter set shows as a
chip whose ✕ removes it. Below 900px the rows are cards and the filters
sit behind a **Filters** button. Home's Continue tree marks the same
thing per draft: an amber *N stale* beside Reviews, or *current*. It is
`review activity` on the command line, and nothing on it re-runs a
review.

## 🗺 The agenda, as one worklist

The agenda merges eight aids' filed reports into one ranked list.
**It reads their filed JSON and does not run them**, so file the aids
you want first. **Review › Report** shows it finding by finding:

- **Show the agenda** prints the agenda the filed reports make now,
  without filing it.
- **Rerun the agenda** files a fresh agenda from the filed reports.
- **Recheck the agenda**, once one is filed, runs `review agenda
  --baseline` against it. This re-runs the aids, and reports each
  finding as resolved, persisting, new or accepted.
- **Accept finding**, on each finding, records it as accepted after a
  confirmation. Later runs report it as accepted, not new. A Source
  card's **Accept** writes the same record
  ([the agenda file](../AGENDA.md#-accepting-a-citation-from-its-card)).

![Review › Report: the filed agenda as a list of findings, each with its
class, section and citekey, and an Accept finding button under
each](../images/web/report-desktop.png)

To hand the `[unattended]` findings over, ask the agent in the Agent
pane to "work the review agenda", as [the agenda file](../AGENDA.md)
says. `agenda-reviser` repairs them one at a time and gates after each.

## 📖 Provenance and verbatim reuse

- **Review › Provenance** is `review provenance`: for each citation,
  the passage in the cited source that supports it, and its score.
- The **Source cards** in Edit and Read put the same passage, and the
  `review support` score, beside each cited sentence, with See source,
  Accept and Rephrase ([Iterating on a draft](DRAFT-ITERATION.md#-step-1-edit-the-file-where-it-is)).
- **Review › Verbatim** is the whole `review verbatim` family.
- The **Verbatim cards** in Edit and Read put each flagged passage
  beside its text, with the source's words next to the draft's, and offer
  Quote it, See source, Accept and Rephrase. Accept is `review agenda
  --accept` for the passage's ids, and, like **Run verbatim…** in the
  cards' **Filters ▾**, can replace the filed scan report, so copy the
  report before you use it as a `recheck` baseline
  ([Iterating on a draft](DRAFT-ITERATION.md#-step-1-edit-the-file-where-it-is),
  [the review layer](../REVIEW.md#-the-flagged-passages-beside-the-text-review-verbatim-cards)).
- The **Feedback cards** in Edit are an agent's questions, notes and
  suggested rewrites on one section, asked for with **Feedback…** beside
  Save. They are its opinion and not a check, and nothing keeps them
  ([Iterating on a draft](DRAFT-ITERATION.md#-step-1-edit-the-file-where-it-is),
  [the review layer](../REVIEW.md#-feedback-on-one-section-review-feedback)).
- **Text overlap**, the guided step, is its `overlap` alone: the
  draft's sentences citing one source, against that source's text.
- **Locate…** takes a citekey and a phrase, and gives the PDF page the
  phrase is on.

Which tiers each check runs, and what none of them can see, is
[PLAGIARISM.md](../PLAGIARISM.md)'s subject.

![Review › Verbatim: the filed scan's Markdown, TeX, PDF and JSON files,
each with Download and the PDF with Open, above the scan report shown
read-only](../images/web/verbatim-desktop.png)

## ⏱ What the review costs

The same as in a terminal:
[What the layer costs](../REVIEW.md#-what-the-layer-costs) has the
figures.
