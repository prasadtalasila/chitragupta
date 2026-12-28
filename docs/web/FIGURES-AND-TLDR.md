# 🖍 TL;DR summaries and figures in the webapp

**Terminal twins:** [Per-citekey TL;DR](../TLDR.md),
[Drawing a figure](../FIGURE-DRAWER.md) and
[Hand-drawn figures](../MANUAL-FIGURE.md).

Status: **how-to.**

This page assumes a synced corpus and a draft ([Write a
draft](WRITING-A-DRAFT.md)). [TIKZ-STYLE.md](../TIKZ-STYLE.md) says what
a good figure looks like, and
[figure-checks/README.md](../figure-checks/README.md) what each `figure
check` finding means.

## 🔭 TL;DR: reading and writing a paper's summary

- **A paper's details**, on the Corpus screen (**Find** or **All
  papers**), show the written summary, or the authors' abstract where
  nobody wrote one, with its source and whether it is stale. This is
  `draft tldr show`.
- **Write summary**, in a paper's header in the reader
  (`#/paper/<citekey>`), runs `draft tldr write` with the words you
  type, after a confirmation.

Neither generates a summary; the first terminal twin says why.

## 📖 A paper's own figures and equations

The reader (`#/paper/<citekey>`) shows each of a paper's figures, with
its caption and page, where it sits in the text, and typesets its
equations. To list the figures of a paper by its citekey, with the text to
cite each by, run `draft figures <citekey>` in a terminal.

- Figures need the enrichment layer with
  [`[enrich].docling_images`](../CONFIG.md#-docling_images) on. Without
  it the reader says why it shows none.
- The reader draws a paper's passages together with its figures, or with
  the note saying why there are none, so nothing moves under the
  pointer once they show. A figure index that has not answered within a
  second no longer holds the passages back.
- You can look at a figure but not pick it: having a paper grants no
  right to reproduce its figures.
- A figure is placed by matching the text around it on its own page. One
  that matches nothing comes at the end of its page. A publisher's logo
  shows too where it is large enough to be indexed.
- A figure the parse kept no image of shows its caption and says so.
- An equation the parser misread shows its LaTeX, and so does one that
  holds a search match, so that the match can be marked. Picking an
  equation picks its LaTeX.
- Symbols inside a sentence stay plain text, because the parser records
  only an equation that stands on its own.

## 🎨 Figures: the Figures step

**Draft › Figures**, under Advanced, lists the draft's own figures, in the
draft's order. Read draws them in place too. For each figure the page
shows its picture, whether its house style is up to date, and what the
last layout check found on it:

| Button | What it does | Command |
| --- | --- | --- |
| **Show in draft** | goes to the figure's line in Read | none |
| **Look** | draws the figure as it will print. It shows while the page has no picture of the figure as it is now | `figure look` |
| **Update the style…** | rewrites an old or missing house style block, after a confirmation. It shows when there is one to update | `figure sync` |

A figure file the draft does not name shows the line to put in the text to
place it. A name in the draft with no figure file is listed too.

**New figure…** starts one from a layout: give it a one-word name, choose
the **Layout**, and press **Draw it…**. It runs `figure new` after a
confirmation.

**Layout check** shows once the draft has a figure. It runs `review figure`
over every figure in the draft. It works like the checks on the [Checks
page](REVIEW.md#-the-checks-page),
with **Run again**, **Read the report** and **Download ▾**. It is marked
as older when the draft or a figure changed after it.

**Figure conventions** says whether the draft uses them. In a survey, a
thesis chapter or a textbook chapter, **Use figure conventions…** switches
them on after a confirmation. The agent then learns what the source
figures of your kept evidence have in common, and **Read them** shows it.

**More** holds the rest: one figure checked against every rule (`figure
check`), which figures need the house style, updating several at once, and
the page of the draft that a figure is on (`figure look --draft`).

## 🖍 Drawing a figure: the `figure-drawer` skill

1. Bind the draft (**Hand to agent**).
2. Ask in the Agent pane, for example "add a figure showing the data
   flow". `figure-drawer` starts the figure with `figure new`, draws it
   and checks it. A card asks you before any write outside the draft.
3. Look at the result on **Draft › Figures**, and press **Run again**
   under **Layout check**.

## ✍ Hand-drawn figures

Not in the webapp. The prompt box takes text only, so it cannot carry a
photograph of a marked page or a sketch. Follow the third terminal twin
in an agent session that can take an image.
