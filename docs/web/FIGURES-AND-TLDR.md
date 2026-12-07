# 🖍 TL;DR summaries and figures in the webapp

**Terminal twins:** [Per-citekey TL;DR](../TLDR.md),
[Drawing a figure](../FIGURE-DRAWER.md) and
[Hand-drawn figures](../MANUAL-FIGURE.md).

Status: **how-to.**

**Written for** an author keeping a summary of a paper, or adding,
checking and fixing a draft's figures, from the browser. **Assumed:** a
synced corpus and a draft ([Write a draft](WRITING-A-DRAFT.md)). **Not
covered here:** what a good figure looks like
([TIKZ-STYLE.md](../TIKZ-STYLE.md)) and what each `figure check`
finding means ([figure-checks/README.md](../figure-checks/README.md)).

## 🔭 TL;DR: reading and writing a paper's summary

Two places, one per command:

- **Draft › TL;DR**, under Advanced, runs `draft tldr show` for a
  citekey you name: the written summary, or the authors' abstract where
  nobody wrote one, with its source and whether it is stale.
- **Write summary**, in a paper's header in the reader
  (`#/paper/<citekey>`), runs `draft tldr write` with the words you
  type, after a confirmation. The summary is yours: the webapp sends
  what you typed and never a passage's text.

Neither generates a summary, as in a terminal: the declined design is
the first terminal twin's.

## 🎨 Figures: the Figures step

**Draft › Figures**, under Advanced, is the figure commands as one row:

| Button | Command |
| --- | --- |
| Figures | `draft figures`: the figures the draft references, and their files |
| Check | `figure check`: the house rules, finding by finding |
| Sync | `figure sync --check`: which figure files carry a stale style block |
| Sync the figures | `figure sync`, after a confirmation: rewrites the stale blocks |
| Look | `figure look`: one figure alone on its page, as it will print |
| Look in the draft | `figure look --draft`: the same, on the draft's own page |
| Draw the figure | `figure new`, after a confirmation: a figure started from a layout's scaffold |

A file a button writes, a look's PDF or PNG among them, opens below the
row with **Open** or **Download**. Read draws the draft's figures in
place.

## 🖍 Drawing a figure: the `figure-drawer` skill

Ask in the Agent pane, with the draft bound, as the second terminal
twin's "Three ways it runs" says: "add a figure showing …" runs
`figure-drawer`, which starts the figure with `figure new`, draws it,
and checks it. Each write outside the draft asks you first in a card.
**Review › Figure**, under Advanced, runs `review figure` on the result.

## ✍ Hand-drawn figures

Not in the webapp: the prompt box takes text only, so it has no way to
hand over a photograph of a marked page or a sketch. Follow the third
terminal twin in an agent session that can take an image.
