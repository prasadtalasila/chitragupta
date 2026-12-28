# A citation graph that can be read (#1701): design

Status: **built in PR #1721 (9.57.0).** Approved by the owner on 2026-12-28. Built
in one PR with #1707.

## Why

An author exploring what their papers cite wants to see how papers relate. With
810 papers the graph is one dense mass, and a filter hides papers without
spreading the rest out.

## What the author gets

1. **The graph opens empty.** It holds an **Around** box and the 8 most linked
   papers as buttons. The whole network is never drawn.
2. **Around takes one or more citekeys** (or papers outside the corpus), as
   chips. Each has its own colour. The graph shows them, the papers linked to
   them, and only the links that touch a chosen paper.
3. **Across: year.** The years stay at the bottom edge. A year is as wide as
   its papers need; empty years are skipped.
4. **Up: citations**, from the file's total count. The numbers stay at the left
   edge. Steps run 0, 1, 2, 5, 10 and so on, and a crowded step is taller than
   an empty one.
5. **Both directions scroll**, with thin scroll bars. A column is at least 72
   px (56 on a phone), or as wide as the longest name when names are on.
6. **How many papers: a slider** beside the count, "30 of 137 papers". It runs
   from 10 to all, in tens, starts at 30, and adds the most linked first. It
   acts on release. It is hidden when there are 10 papers or fewer. A chosen
   number is kept when the papers or filters change, up to what there is.
7. **Links.** The arrow runs from the cited paper to the paper citing it. Links
   share a line at the chosen paper's height and drop beside each neighbour,
   never through another paper: where one is in the way, a link runs a little
   above or below that line.
8. **Names** are off at first; a button shows them. Pointing at a paper shows
   its name, title, year and citations.
9. **A click opens the All papers popup**, with **Add to graph** or **Remove
   from graph**. A paper outside the corpus keeps today's Citations popup, with
   the same button.
10. **+ and −** stretch or shrink the citation axis. **Fit** shows the whole
    graph without scrolling.
11. **A legend** gives each chosen paper's colour, in corpus, outside, year
    estimated, and the arrow's direction.

### Filters

- **Cited by** and **Cites** are two toggles, each with a minimum number of
  links. On a phone they sit in the Filters panel.
- The Filters panel shows the two axis fields first, then the tick-box fields
  known for at least half of the papers. The rest fold under **More filters**.
  No field list is written in the code.
- Its counts are for the papers around the choice. Chosen papers always stay.
- Every change redraws at once; there is no Update button. Papers that stay
  glide to their new places, unless the reader asked for reduced motion.

**A paper with no year** is placed midway between the newest paper it cites and
the first paper citing it, in its own colour. With one side known it sits at
that year. The popup says the year is estimated, and from what range. With
neither side known it is not drawn, and the page says how many were left out.

**Messages:** a paper without links, filters that match nothing, and a network
file with no year or no citation count each get a sentence and a way on (the
table, or Clear filters).

## Where the work happens

- **Core:** picks the papers around a choice, applies direction, minimum links,
  filters and the number, and estimates years. `corpus citations` gains the
  matching options, so CLI and webapp agree.
- **Browser:** places papers and draws. It decides nothing about which papers
  belong.
- **Address:** the chosen papers, directions, minimums, number, names and
  filters are kept in the address, so a reload or a link shows the same graph,
  and moving between Table and Graph keeps them.
- **Removed:** the whole-network layout (`citations/places.ts`) and the faint
  links.

## Approaches considered

| Question | Chosen | Not chosen, and why |
| --- | --- | --- |
| Layout | Own positions, Cytoscape's `preset` | Klay: chooses both coordinates, so it cannot hold the axes. CiSE: only useful without axes. Both add a package |
| Links | `round-segments` with our own corners | Straight and curved: a dense fan. `round-taxi`: ran through papers in narrow columns |
| Too many papers | Slider from 30 | Fixed limit: hides papers. "Show 30 more": one way only |
| Crowded citations | Taller axis with uneven steps | One even log scale: most of the scroll was empty |
| Scroll bars | Thin | Paper map: more to build. System: differs in each browser |

## Constraints

- #1540's rule that a filter never moves the view ends here, by the owner's
  decision.
- Theme colours go through `readTokens`, since Cytoscape cannot read `oklch()`;
  a test fails if an unconverted colour reaches the graph.
- No attribute of the network file is hardcoded, except the two the axes are
  made of, year and citation count, which are read only if the file declares
  them.
- Everything works by mouse, keyboard and touch, in both themes, in Chrome and
  Firefox.
- No new package. No citekey is generated or rewritten, and no gate is added.
- Line and branch coverage stays at 100%. docs/web, the in-app Help and the
  screenshots follow in the same PR.

## Success criteria changed on the issue

"A visible way back to the full graph" no longer applies, because there is no
full graph. In its place: removing the last chosen paper returns to the empty
start.

## Not in scope

- The Citations table, apart from sharing the filters.
- #1707, the topic graph, which has its own design and the same PR.
