# 🔍 Review a draft in the webapp

**Terminal twins:** [The review layer](../REVIEW.md),
[the agenda file](../AGENDA.md),
[citation provenance](../CITATION-PROVENANCE.md) and
[verbatim-reuse detection](../PLAGIARISM.md).

Status: **how-to.**

**Written for** you, after a draft is finished, deciding from the
browser whether it is good enough to hand over. **Assumed:** a gated
draft ([Write a draft](WRITING-A-DRAFT.md)). **Not covered here:** what
each aid measures and how to read its report, which the terminal twins
cover and which is the same whichever way you run it.

## 🔑 The one thing to understand first

As in a terminal, no review aid is a gate. A step that finds nothing is
not a clean bill of health, and a step that finds something blocks
nothing: the draft saves, renders and backs up whatever a report says.

## 🧩 The aids, as steps

The **Review** group holds the aids. Style, Text overlap and Report are
guided; the rest are under Advanced, **+ Add a step**.

| Step | What its buttons run |
| --- | --- |
| Style (guided) | `draft style` |
| Text overlap (guided) | `review verbatim overlap` |
| Report (guided) | `review agenda`: show, rerun, recheck against a baseline, accept a finding |
| Style notes | `draft style-notes show` |
| Verbatim | `review verbatim scan`, `scan --write` (**File scan report**), `overlap`, `locate` (**Locate…**) and `recheck` |
| Provenance | `review provenance`, to read or to file |
| Figure, Coverage, Quotation, Support, Synthesis, Uncited, Union | the `review` aid of that name, to read or to file (**File the report**) |
| Digest | `review digest`, to read, to file, or to recheck against a baseline |

A read prints its answer to the console. **File the report** writes
what a terminal's `--write` writes under `content/review/`, the report
and its JSON sibling, and opens the report read-only below the buttons
with **Download**.

## 📄 What every report looks like

The same as in a terminal, since the step runs the same command, so the
terminal twin's
[What every report looks like](../REVIEW.md#-what-every-report-looks-like)
applies unchanged.

## 🗺 The agenda, as one worklist

**Review › Report** shows the filed agenda, the eight aids merged into
one ranked list, finding by finding:

- **Show the agenda** prints the filed agenda to the console.
- **Rerun the agenda** runs the aids again and files a fresh agenda.
- **Recheck the agenda**, once one is filed, runs
  `review agenda --baseline` against it and reports each finding as
  resolved, persisting, new or accepted.
- **Accept finding**, on each finding, records it as accepted after a
  confirmation, so later runs report it as accepted, not new.

![Review › Report: the filed agenda as a list of findings, each with its
class, section and citekey, and an Accept finding button under
each](../images/web/report-desktop.png)

To hand the `[unattended]` findings over, ask the agent to "work the
review agenda" in the Agent pane, as the agenda file's terminal twin
says; `agenda-reviser` repairs them one at a time and gates after each.

## 📖 Provenance and verbatim reuse

**Review › Provenance** is `review provenance`: for each citation, the
passage in the cited source that supports it, and its score. **Review ›
Verbatim** is the whole `review verbatim` family; **Text overlap**, the
guided step, is its `overlap` alone: the draft's sentences citing one
source, against that source's text. **Locate…** asks for a citekey and
a phrase, and gives the PDF page the phrase is on. The
tiers each check runs, and what none of them can see, are
[PLAGIARISM.md](../PLAGIARISM.md)'s.

![Review › Verbatim: the filed scan's Markdown, TeX, PDF and JSON files,
each with Download and the PDF with Open, above the scan report shown
read-only](../images/web/verbatim-desktop.png)

## ⏱ What the review costs

The same as in a terminal:
[What the layer costs](../REVIEW.md#-what-the-layer-costs) has the
figures.
