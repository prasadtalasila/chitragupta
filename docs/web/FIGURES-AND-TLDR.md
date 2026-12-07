# 🖍 TL;DR summaries and figures in the webapp

**Terminal twins:** [Per-citekey TL;DR](../TLDR.md),
[Drawing a figure](../FIGURE-DRAWER.md) and
[Hand-drawn figures](../MANUAL-FIGURE.md).

Status: **how-to.**

**Written for** an author who keeps a summary of a paper, or adds,
checks and fixes a draft's figures, from the browser. **Assumed:** a
synced corpus and a draft ([Write a draft](WRITING-A-DRAFT.md)). **Not
covered here:** what a good figure looks like
([TIKZ-STYLE.md](../TIKZ-STYLE.md)) and what each `figure check`
finding means ([figure-checks/README.md](../figure-checks/README.md)).

## 🔭 TL;DR: reading and writing a paper's summary

Each command has its own place:

- **Draft › TL;DR**, under Advanced, runs `draft tldr show` for a
  citekey you name. It shows the written summary, or the authors'
  abstract where nobody wrote one, with its source and whether it is
  stale.
- **Write summary**, in a paper's header in the reader
  (`#/paper/<citekey>`), runs `draft tldr write` with the words you
  type, after a confirmation. The webapp sends what you typed, never a
  passage's text.

As in a terminal, neither generates a summary; the first terminal twin
says why.

## 🎨 Figures: the Figures step

**Draft › Figures**, under Advanced, holds the figure commands in one
row:

| Button | Command |
| --- | --- |
| Figures | `draft figures`: the figures the draft references, and their files |
| Check | `figure check`: the house rules, finding by finding |
| Sync | `figure sync --check`: which figure files carry a stale style block |
| Sync the figures | `figure sync`, after a confirmation: rewrites the stale blocks |
| Look | `figure look`: one figure alone on its page, as it will print |
| Look in the draft | `figure look --draft`: the same, on the draft's own page |
| Draw the figure | `figure new`, after a confirmation: a figure started from a layout's scaffold |

A file a button writes, such as a look's PDF or PNG, opens below the
row with **Open** or **Download**. Read draws the draft's figures in
place.

## 🖍 Drawing a figure: the `figure-drawer` skill

1. Bind the draft (**Hand to agent**).
2. Ask in the Agent pane, for example "add a figure showing the data
   flow". That runs `figure-drawer`, as the second terminal twin's
   "Three ways it runs" says: it starts the figure with `figure new`,
   draws it and checks it. A card asks you before any write outside the
   draft.
3. Run **Review › Figure**, under Advanced, for `review figure` on the
   result.

## ✍ Hand-drawn figures

Not in the webapp. The prompt box takes text only, so it cannot carry a
photograph of a marked page or a sketch. Follow the third terminal twin
in an agent session that can take an image.
