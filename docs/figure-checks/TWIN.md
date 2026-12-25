# 🔤 Figure checks: the ASCII twin

Status: **reference.**

The rules about a figure's ASCII twin. Every figure exists as a TikZ
picture, `<name>.tex`, for the PDF and LaTeX renders, and as a 7-bit
ASCII diagram, `<name>.txt`, beside it. The twin is the only figure the
`md`, `docx` and `html` renders show, so it must name what the TikZ
names ([WRITING-STANDARDS.md §10](../WRITING-STANDARDS.md#-10-figures)).
[README.md](README.md) explains how to read a report and record an
exception.

The twin is written by hand, so the two drift. These rules read both
files from source, so they hold whether or not the figure compiles.
"Appears in the twin" means every word, as a whole word, in any order,
case aside, after markup is stripped and maths dropped (ASCII cannot
spell `\hat{x}`), as is any word with a letter outside ASCII (`µs`). A
gloss is never compared: the twin may reword it to fit. Whether the
arrows join the same boxes is yours to check by eye.

Only a node's label is read. Text set by `label=`, `pin=`,
`node contents=` or a `matrix of nodes` is not compared, and a figure
using one lists `t1-labels` under "not measured", naming the spelling;
a quoted label (the `quotes` library) does the same for `t2-tags`.
Check that text by eye.

The figures are files in [examples/][examples]; TikZ listings show the
picture only. A pair's renders look the same, so this page shows the
twins instead of images.

## 🧭 Rules on this page

### `twin-missing`

**Catches.** No `<name>.txt` beside the figure. Target: `figure`. The
three comparisons below are then listed under "not measured". This rule
cannot be allowed: the only fix is to write the twin.

Faulty: `faulty.tex` has no `faulty.txt` beside it.

```latex
\node[cgbox, text width=26mm] (parse) {\cglab{Parse}{read the PDF}};
\node[cgkey, text width=26mm, right=8mm of parse] (index) {\cglab{Index}{store passages}};
\draw[cgedge] (parse) -- (index);
```

```text
  twin-missing          figure     no faulty.txt beside the figure
not measured
  t1-labels: no twin
  t2-tags: no twin
  t3-panels: no twin
```

Fixed: the same picture, with `fixed.txt` written beside it.

```text
+--------------+   +================+
|    Parse     |-->#     Index      #
| read the PDF |   # store passages #
+--------------+   +================+
```

**Fix.** Write `<name>.txt` beside the figure (the twin step of the
skill). Cannot be allowed.

### `t1-labels`

**Catches.** A name in the TikZ that is not in the twin: a node
label's first line (`\cglab`'s name), a zone title or a legend entry.
Target: the node, or the name's text for an unnamed node.

Faulty: the TikZ names the gate `Citation gate`.

```latex
\node[cgbox, text width=26mm] (draft) {\cglab{Draft}{cite from the ledger}};
\node[cgkey, text width=26mm, right=8mm of draft] (gate) {\cglab{Citation gate}{check citekeys}};
\draw[cgedge] (draft) -- (gate);
```

The twin shortens it to `Gate`.

```text
+----------------------+   +================+
|        Draft         |-->#      Gate      #
| cite from the ledger |   # check citekeys #
+----------------------+   +================+
```

```text
  t1-labels             gate       missing "citation"
```

Fixed: the twin uses the TikZ's words.

```text
+----------------------+   +================+
|        Draft         |-->#  Citation gate #
| cite from the ledger |   # check citekeys #
+----------------------+   +================+
```

**Fix.** Use the TikZ's words for that name in the twin: `4-ch relay`
for `4-channel relay` drops `channel`. A gloss is not compared, so
reword those freely.

### `t2-tags`

**Catches.** A line of a node placed on a `\draw` or `\path` (a tag,
whatever its style) that is not in the twin, compared as `t1-labels`.
Target: the edge, `a->b`, or the tag's text where it joins no two
names.

Faulty: the TikZ tags the arrow `writes passages`.

```latex
\node[cgbox, text width=26mm] (index) {\cglab{Index}{store passages}};
\node[cgkey, text width=26mm, right=38mm of index] (ledger) {\cglab{Ledger}{one SQLite file}};
\draw[cgedge] (index) -- node[cgtag] {writes passages} (ledger);
```

The twin's arrow has no tag.

```text
+----------------+                   +=================+
|     Index      |------------------>#     Ledger      #
| store passages |                   # one SQLite file #
+----------------+                   +=================+
```

```text
  t2-tags               index->ledger missing "writes"
```

Only `writes` is missing: `passages` is in Index's gloss.

Fixed: the tag goes on the twin's arrow.

```text
                 writes passages
+----------------+                   +=================+
|     Index      |------------------>#     Ledger      #
| store passages |                   # one SQLite file #
+----------------+                   +=================+
```

**Fix.** Put the tag on the twin's arrow, in the TikZ's words.

### `t3-panels`

**Catches.** The panel letters opening a label line in the TikZ,
`(a)`, `(b)`, that are not the set of `(<letter>)` tokens in the twin.
Target: `figure`. Only a letter in parentheses counts, so `a)` or `(A)`
is not a panel letter.

Faulty: the TikZ letters its two panels `(a) before` and `(b) after`.

```latex
\node[cgbox] (draft-a) {draft};
\node[cgnone, below=of draft-a] (gate-a) {no gate};
\node[cgbox, right=16mm of draft-a] (draft-b) {draft};
\node[cgkey] (gate-b) at (draft-b |- gate-a) {gate};
\draw[cgedge] (draft-a) -- (gate-a);
\draw[cgedge] (draft-b) -- (gate-b);
\begin{scope}[on background layer]
  \node[cgzone=cgMute, fit=(draft-a)(gate-a)] (panel-a) {};
  \node[cgzone=cgMute, fit=(draft-b)(gate-b)] (panel-b) {};
\end{scope}
\node[below=2mm of panel-a, font=\normalsize\bfseries] (label-a) {(a) before};
\node[below=2mm of panel-b, font=\normalsize\bfseries] (label-b) {(b) after};
```

The twin writes `a)` and `b)`.

```text
. . . . . . . . . . .    . . . . . . . . . . .
:  +------------+   :    :  +------------+   :
:  |   draft    |   :    :  |   draft    |   :
:  +------------+   :    :  +------------+   :
:         |         :    :         |         :
:         v         :    :         v         :
:  +- - - - - - +   :    :  +============+   :
:  |  no gate   |   :    :  #    gate    #   :
:  +- - - - - - +   :    :  +============+   :
. . . . . . . . . . .    . . . . . . . . . . .
     a) before                b) after
```

```text
  t3-panels             figure     tex (a), (b); twin none
```

Fixed: the twin's last line.

```text
     (a) before               (b) after
```

**Fix.** Letter the twin's panels as the TikZ's: the same `(a)`, `(b)`.

[examples]: https://github.com/prasadtalasila/chitragupta/tree/main/docs/figure-checks/examples
