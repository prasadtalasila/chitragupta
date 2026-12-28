# A topic graph around the topics you choose (#1707): design

Status: **built in PR #1721 (9.57.0).** Approved by the owner on 2026-12-28. Built
in one PR with #1701.

## Why

An author exploring a large corpus wants to read the part they care about. With
137 topics and 1,040 links the graph is a dense mass, and choosing a topic only
fades the rest.

## What the author gets

1. **The graph opens empty**, with an **Around** box and a **Show groups**
   button.
2. **Around takes one or more topics**, as chips. These are today's pins.
3. **CiSE layout.** Each chosen topic sits in the middle of its own circle;
   topics linked only to it stand around it; topics it shares with another
   chosen topic stand between the circles.
4. **Only links from one step to the next are drawn**, and links between two
   chosen topics.
5. **The other topics are always hidden.** There is no Dim choice. A line says
   "23 of 137 topics".
6. **A slider for how many topics**, 10 to all, starting at 30: the closest
   first, then the most strongly linked. It acts on release and is hidden for
   10 topics or fewer.
7. **Names** are on at first; the button turns them off and on. Names stand
   outside the circle, and a name that would cover another shows when its topic
   is pointed at.
8. **Fit**, + and −, and dragging, as a graph without axes allows. Thin scroll
   bars are not needed here: the drawing is moved, not scrolled.
9. **A legend** for the chosen topic, the four origins, the two kinds of link,
   and size.

### Filters, each with a chip and ✕, and **Clear filters**

| Filter | Values |
| --- | --- |
| Steps | 1 (first), 2, All |
| Topics | Seed, Keyword, Corroborated, Emergent (today's Nodes) |
| Links | Shares papers, Semantically near (today's Edges) |
| Papers | At least N; also `corpus discover --min-papers N` |

A chosen topic always stays, whatever the filters. The last kind of topic and
the last kind of link cannot be turned off, as now. Every change redraws at
once; topics that stay glide to their new places, unless the reader asked for
reduced motion.

**Show groups** draws today's group boxes, with the Groups slider, **Open all**
and **Close all**. Open all is dimmed above 60 topics, with the reason beside
it. Choosing a topic leaves this view.

### Clicks

| Click | Overlay |
| --- | --- |
| A topic | Name, number of papers, **Add to graph** or **Remove from graph**, **Open in table**, and all its papers as a table of citekeys and titles. Below it, its linked topics and today's Theme or bridge |
| A link | The two names, each a button that opens that topic; which kinds of link hold; the papers in both, in the same table |
| A citekey or title | Today's paper overlay, in place of the table |

- An emergent topic also shows its keywords, in both overlays.
- Escape closes the overlay in front: from a paper back to the table, then the
  table. ✕ closes both.
- A link reacts within 6 px on each side; the chosen link is marked.
- A semantically near link without shared papers shows the closest pair of
  papers instead.
- Each linked topic in a topic's overlay has a button for the papers they
  share, so every link opens by keyboard and touch.

**What goes:** Pin and Unpin (now Add to graph), Look around (now the linked
topics and Steps), and Open papers as nodes with its three-topic cap (now the
table).

## Where the work happens

- **Core:** the minimum of papers, the topics within the steps, their order,
  and the shared papers. Chosen topics are kept through the minimum.
- **Browser:** places and draws.
- **Address:** chosen topics, steps, number, names, filters and groups are
  kept, so a reload, a link, and a move between Table and Graph keep them. Old
  addresses with `pin=` still work.
- **Also filtered by Papers:** the Table and Ask about topics, which says so.

## Approaches considered

| Question | Chosen | Not chosen, and why |
| --- | --- | --- |
| Layout | CiSE | Concentric rings: two chosen topics share one centre. Axes: topics have no year, and closeness is hard to read |
| Other topics | Hidden | Dim: draws 1,040 links whatever is chosen, so `devops` loses its own 17 |
| Too many | Slider | A fixed limit |
| Papers of a topic | Table in the overlay | Papers as nodes: up to 83 more nodes |

More than 80 topics are placed in plain circles instead, since CiSE then
takes seconds with the page standing still.

CiSE needs two corrections: the chosen topic is moved to the middle of its
circle, and circles with no link between them are placed side by side.

## Constraints

- One new package, `cytoscape-cise` (MIT, about 58 kB compressed), in the
  graph's own chunk and never in the initial JS.
- `--min-papers` is refused with `--path`, as `--origins` is.
- Theme colours go through `readTokens`. Everything works by mouse, keyboard
  and touch, in both themes, in Chrome and Firefox.
- No citekey is generated or rewritten, and no gate is added. Coverage stays at
  100%. docs/web, the in-app Help and the screenshots follow in the same PR.

## Changed from the issue as filed

"Other topics: Dim or Hide" is dropped: they are always hidden. Reach starts at
1 step.
