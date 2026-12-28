# The original PDF in the paper reader: design

Status: **built, in review.** Approved 2026-12-27. The owner chose the switch,
selectable text, greyed-out buttons, approach A and the outlined passage in
conversation. Everything under "Builder's calls" was added while writing
this up.

**Written for** whoever builds or reviews the change. **It assumes** the
reader in `frontend/src/paper/` and the PDF viewer in
`frontend/src/outputs/PdfView.vue`. **Not covered here:** the build order,
which goes in the plan.

## Intent

Opening a corpus paper in the webapp shows its parsed text only. The owner
wants to see the actual PDF of a citekey as well, select text in it, and
pick or ask about what is selected.

This changes one decision:
[the figures design](paper-figures-and-equations-design.md) listed showing
the PDF page as a non-goal, since picking works on passages. Here the text
stays, and a selection in the PDF leads back to its passage.

## Design

1. The paper reader has a **Text | PDF** switch beside the title. A paper
   opens in Text. The switch is wherever the reader is: the paper page, the
   popups in Find, All papers, Topics and Citations, the Source, Coverage
   and Verbatim cards, and a draft's Outline and Retrieval steps.
2. **PDF** opens at the page being read, or the cited passage's page when
   opened from a card, at fit width.
3. Text in the PDF can be selected and copied.
4. **Pick** and **Ask agent** are greyed out and inactive in the PDF until
   a selection belongs to one parsed passage. They then act on **that whole
   passage**, exactly as they do from Text. Pick appears only where it does
   today.
5. Opened from a card, the PDF **outlines the cited passage** on its page.
   A passage without a box opens at its page with no outline.
6. With no PDF to show, **PDF** is greyed out and the reader says why.

| State | Buttons | Line shown |
| --- | --- | --- |
| Nothing selected | Greyed out | Select text in the PDF first |
| Inside one passage | Active | Matches passage 2 of 4, page 1 |
| Across several passages | Greyed out | Select text inside one paragraph |
| No passage there | Greyed out | This text is not in the parsed paper: copy only |
| Page has no text (a scan) | Greyed out | This page has no selectable text |
| PDF changed since the last sync | Greyed out | The PDF changed since the last sync: copy only |

**Non-goals:** storing selected PDF words as evidence, annotating the PDF,
searching inside it, and showing two pages at once.

## Approaches

| Approach | Trade-off | |
| --- | --- | --- |
| A. A selection finds its parsed passage | Needs a lookup; some selections match nothing | **Picked** |
| B. Selection only copies | Smaller, but the reader must find the passage again in Text | Not picked |
| File the selected words themselves | A later check could not trace them to a parsed passage | Ruled out |

### How a selection finds its passage

By **where it is on the page**. Each parsed passage's sidecar record already
holds its box (`bbox`), on all 426,210 passages of the owner's 638 parsed
papers. Both ways were measured on random selections of 8 to 10 words from
150 papers:

| | One passage | Several | None |
| --- | --- | --- | --- |
| By position (585 selections) | **88.4%** | 0% | 11.6% |
| By text (547 selections) | 73.3% | 1.1% | 25.6% |

"None" for text counts matches only on another page or across two
passages. Where position found one passage, its text held the selected
words in 515 of 517 cases.

When no box holds the selection, the text is tried on that page and
accepted only if exactly one passage holds it. That recovers 15 of the 68
misses, which makes about 91% in all.

**In the built viewer**, 468 selections in 20 of those papers gave 400
matches (85.5%). In 399 of the 400 the passage held the selected words.
24 of the 68 misses came from one paper where every line sampled was the
running head; without it, 90.1% matched. 15 misses were body text whose
passage starts on the page before.

## Builder's calls

- **The core does the lookup, not the browser.** `draft paper` gains
  options for a box on a page and the selected words. It answers with the
  passage and its index, as `--passage` does now. A new webapp route calls
  the same builder; `/api/paper` keeps its shape.
- **A new `corpus pdf <citekey>`** prints the PDF's path, or why there is
  none, so the CLI and the webapp offer the same thing.
- **The PDF is served by citekey only**, never by a path from the request.
  The path comes from the ledger through `ledger_paths.pdf_file()`, which
  refuses anything outside the bibliography's own folder.
- **The whole PDF is fetched when PDF is first pressed**, never before. In
  the owner's `papers/` folder the median is 1.6 MB, 19 of 1,305 files are
  over 25 MB, and the largest is 85 MB.
- **One viewer.** `PdfView.vue` gains a starting page and the pdf.js text
  layer, so rendered drafts and books become selectable too. No new
  dependency.
- **The page's security policy does not change.**
- **A paper parsed without boxes** uses the text match alone.
- **MINOR version**, as new backward-compatible functionality.

## Checks

- Core: a box inside one passage, across two, on none, and a paper with no
  boxes; a PDF that is missing, moved, outside the folder, or changed.
- Browser: each row of the state table, the starting page and the outline
  from a card, copying, and no security-policy refusal, at the desktop and
  phone sizes.
- The Help page and the reader's docs page describe the switch.
