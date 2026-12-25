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

- **Draft › TL;DR**, under Advanced, runs `draft tldr show` for a
  citekey you name. It shows the written summary, or the authors'
  abstract where nobody wrote one, with its source and whether it is
  stale. A paper's details beside the Ledger show either one too.
- **Write summary**, in a paper's header in the reader
  (`#/paper/<citekey>`), runs `draft tldr write` with the words you
  type, after a confirmation.

Neither generates a summary; the first terminal twin says why.

## 📖 A paper's own figures and equations

The reader (`#/paper/<citekey>`) shows each of a paper's figures, with
its caption and page, where it sits in the text, and typesets its
equations. `draft figures <citekey>` prints the same figures.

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

**Draft › Figures**, under Advanced, holds the figure commands in one
row:

| Button | Command |
| --- | --- |
| Figures | `draft figures`: the figures one paper has in the corpus, by its citekey |
| Check | `figure check`: the house rules, finding by finding |
| Sync | `figure sync --check`: which figure files carry a stale style block |
| Sync the figures | `figure sync`, after a confirmation: rewrites the stale blocks |
| Look | `figure look`: one figure alone on its page, as it will print |
| Look in the draft | `figure look --draft`: the same, on the draft's own page |
| Draw the figure | `figure new`, after a confirmation: a figure started from a layout's scaffold |

A file a button writes opens below the row, with **Open** or
**Download**. Read draws the draft's figures in place.

## 🖍 Drawing a figure: the `figure-drawer` skill

1. Bind the draft (**Hand to agent**).
2. Ask in the Agent pane, for example "add a figure showing the data
   flow". `figure-drawer` starts the figure with `figure new`, draws it
   and checks it. A card asks you before any write outside the draft.
3. Run **Review › Figure**, under Advanced, for `review figure` on the
   result.

## ✍ Hand-drawn figures

Not in the webapp. The prompt box takes text only, so it cannot carry a
photograph of a marked page or a sketch. Follow the third terminal twin
in an agent session that can take an image.
