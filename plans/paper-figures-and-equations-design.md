# Figures and equations in the paper reader: design

Status: **built, in review.** Written 2026-12-23. The owner approved
the approach in conversation; the numbers and the "Builder's calls"
below were added while writing it up.

**Written for** whoever builds or reviews the change. **It assumes**
[docs/web/FIGURES-AND-TLDR.md](../docs/web/FIGURES-AND-TLDR.md) and the
reader in `frontend/src/paper/`. **Not covered here:** the build order,
which is [the plan](paper-figures-and-equations.md).

## Intent

Opening a corpus paper in the webapp shows its text, but no images, and
shows each equation as raw LaTeX. The owner wants both shown.

## What is there today

Measured on the owner's 638 parsed papers:

- 8,685 figure images in 626 papers sit in `content/docling/`, indexed by
  `<citekey>.figures.json`. The reader never asks for them.
- 2,549 passages have the label `formula`, holding LaTeX. KaTeX 0.19.1 is
  already a dependency. It typesets 2,002 of them as they are, and 346
  more once wrapped in `aligned`: 92% in all. The other 201 are parser
  misreadings.
- The parsed Markdown marks where each image goes. Looking outward from
  that mark for a passage **on the figure's own page** places 8,279
  images (95%). Another 367 have passages on their page but no match, and
  39 are on a page with no passage. Matching text without checking the
  page puts many on the wrong page.

## Design

1. A `formula` passage is typeset with KaTeX. One that KaTeX refuses
   shows its LaTeX as text, as now.
2. Each figure shows with its caption and page at its place among the
   passages. One with no matching text goes after the last passage of its
   page.
3. Figures are a reading aid. They cannot be selected, picked or sent to
   the agent, which keeps "Figures and copyright" in `DEVELOPER.md`.
   Picking a formula still picks its LaTeX text, unchanged.
4. When a paper has no figure index, the reader says so and gives the
   core's reason. A paper with an index and no figures shows no message.

**Non-goals:** maths inside a sentence, which the parser does not record
as LaTeX; showing the PDF page, which [a later
design](paper-pdf-switch-design.md) added; repairing misread equations.

## Approaches

| Approach | Trade-off | |
| --- | --- | --- |
| Typeset and place figures in the text | Placement is matched, so a few figures land at the end of their page | **Picked** |
| A separate Figures tab | Simplest, but loses each figure's place | Not picked |
| Show the original PDF page | Most faithful, inline maths included; larger, as picking and search work on passages | Not picked |

## Builder's calls

- **The core places figures, not the page.** `draft figures <citekey>`
  gains a `before` field, so the CLI and the webapp give the same answer.
  `/api/paper` keeps its shape.
- **Short equations are never hidden.** The reader hides passages under
  60 characters; `formula` joins the headings as exempt.
- **An equation holding a search match shows its LaTeX**, so the match can
  be marked.
- **An image is served only when the paper's own index names it.**
- **MINOR version**, as new backward-compatible functionality.
