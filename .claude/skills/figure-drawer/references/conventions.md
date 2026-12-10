# figure-drawer: conventions from the source figures

Read this when the draft's dossier holds `figure-conventions.md`. It
does when the person asked for it: `python -m chitragupta.draft dossier
init <draft> --genre <genre> --figure-conventions` wrote it and a
`- figure-conventions: on` line in `scope.md`. With no such file, this
page does not apply and nothing below runs. Paths are from the project
root.

The goal is a figure a reader of the cited papers recognises: the same
components under the same names, the same reading direction, the same
grouping, the same notation, drawn in the house style. Never the
sources' look, and never a redraw of any one of them
(`.claude/skills/figure-drawer/references/figures.md` §5).

## 1. Which figures count

Only a figure that a passage the draft **kept** references in its text
("Fig. 3", "Figures 2-4") counts, and only once the enrichment layer's
docling stage has indexed it. The writers record each one in
`evidence.md` as a `- figures (<section>): <cite>` line, copied from the
`figures:` line `retrieve evidence` or `retrieve search --unit passage`
prints. A figure nobody's kept text references does not count, however
relevant it looks.

## 2. Gather the section's figures

```bash
python -m chitragupta.draft figures --draft content/drafts/<topic>/<name>.md --section "<heading>"
```

`<heading>` is the section heading as the `figures (...)` lines name it.
The command lists each figure's cite string, caption and crop path, and
any `unmatched:` cite no index record carries. Look at five crops at
most; when there are more, take the ones whose captions name the
section's subject. Nothing listed: write no block, and say so in one
line.

## 3. Who may look

Only a model that can read images writes a block. If your harness offers
no way to read an image file, or reading a PNG fails, write nothing and
tell the person in one line that this step needs a vision-capable model.
Never send a PNG to a model that cannot read one. Drawing from a block
that already exists needs no vision (§5).

## 4. Write the section's block

Open each crop. Skip a photo, a screenshot or a plot with no structure,
and list it under `skipped:`. Then append one block to
`figure-conventions.md`:

```markdown
## <section heading>

- figures: <cite strings looked at>
- skipped: <cite string> -- <photo | screenshot | chart, no structure>
- components: <what recurs, and the name to use>
- flow: <reading direction; what sits at either end>
- grouping: <what contains what; tiers, layers, boundaries>
- edges: <data, control, feedback; labelled or not>
- notation: <symbols, and which to use>
- disagreements: <where the sources differ>
- do-not-carry-over: <anything distinctive to one figure>
- gap-for-ours: <what no source draws that this section needs>
```

- **Names come from `scope.md`'s glossary** when it has the term; a
  paper's acronym is reported as a synonym, never adopted.
- **No coordinates and no stroke-by-stroke layout.** A block describes
  content and structure, as `.claude/skills/figure-drawer/references/markup.md`
  §4 takes content and not positions from a sketch.
- **`do-not-carry-over:` is never empty.** Icons, logos, colour coding,
  one paper's box arrangement, its legend: name them.
- **No citekey outside the cite strings**, and those stay in this file:
  never in a figure file.

Done when the block is in the file, or the one line saying why not is in
chat.

## 5. Draw from the block

- **Step 2 (pattern, then layout):** the block's `components`, `flow`
  and `grouping` are input to the pattern and the labels. Where the
  block names a glossary term, the node uses it.
- **Step 3 (taste gate):** a component the block lists may still go;
  `gap-for-ours` is a reason to keep a node, not a licence to add many.
- **Step 8 (look):** read the render against the block, row by row:
  components named as the block says, flow in its direction, grouping
  as it says, notation as it says. Then against `do-not-carry-over`:
  nothing on that list appears. A mismatch is fixed in the layout, or
  is a deliberate departure you name when you return.
