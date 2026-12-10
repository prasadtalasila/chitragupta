# Figure conventions from the source figures a draft's passages reference

Status: **design, not yet built.** Written 2026-12-10. No issue filed
yet; rename this file `<issue>-figure-conventions.md` once one is.

**Written for** whoever builds the optional "figure conventions" step
for `survey-writer`, `thesis-chapter-writer` and
`textbook-chapter-writer`, the `figure-drawer` changes behind it, and
the reference-driven crop choice in `review-digest` (§5.9).

**Assumed** you know `figure-drawer`'s procedure
(`.claude/skills/figure-drawer/SKILL.md`), the dossier layout
(`content/dossiers/<genre>/<slug>/`), `retrieve search --unit passage`
(`chitragupta/core/draft/retrieval_passages.py`), `draft figures`
(`chitragupta/core/draft/draft_figures.py`), and how a `style.md`
switches on the learnt-style procedure
(`docs/writing-standards/styles/learnt-style.md`).

**Not covered here:** `tutorial-writer` and `deep-research` (it takes
no figure). `review-digest` gets the reference matching only, not the
conventions step (§5.9). Visual style: the house TikZ style in
`assets/tikz/cg-figstyle.tex` is unchanged and always wins.

## 1. Intent

A figure in a draft is the author's own TikZ, drawn by `figure-drawer`.
Today those figures are good on their own but are not consistent with
how the papers the draft relies on draw the same idea: different
component names, a different reading direction, a different grouping. A
reader who knows the literature should recognise our figure as the same
picture of the idea, drawn in the house style.

"Consistent" means **structure and naming**: which components appear
and what they are called, the direction of flow, what contains what,
what an edge means, and the notation. It never means the look.

The owner wants this **optional**, switched on per draft the way a
`style.md` switches on the learnt style.

## 2. Goals, non-goals, anti-goals

Goals:

- A source figure is eligible only if a passage the draft **kept**
  references it in text, and only once the enrichment layer's docling
  stage has written `<citekey>.figures.json`.
- The reference is caught **at retrieval time**, when the passage, its
  page and its text are in hand, and recorded in the dossier, so later
  sessions never have to reconstruct it.
- A vision-capable model looks at the referenced crops once per
  section and writes what they share, as text, into the dossier. Any
  model, with or without vision, can then draw from that text.
- `figure-drawer` reads that text when it picks a layout and again when
  it looks at its own render.

Non-goals:

- Making figures look like the sources' figures.
- Back-filling old dossiers automatically. A revision that re-retrieves
  (draft-reviser or corpus-reviser) picks the refs up; nothing else does.
- Classifying photos and screenshots in code. The vision step skips
  them and says so.

Anti-goals (a failure even if it works):

- **A close redraw of any one source figure.** `docs/writing-standards/figures.md`
  and AGENTS.md forbid it; citing a paper grants no right to its figure.
  Every conventions block must carry a "do not carry over" list, and the
  drawing takes content, never positions, as in
  `.claude/skills/figure-drawer/references/markup.md` §4.
- A source crop, or its path, inside a draft or a figure file.
- A citekey in a figure file, or a citekey that is not already in the
  draft's kept evidence.
- The step running when the person did not ask for it.
- A vision-less model (the local Codex/OpenCode models) being sent a PNG.

## 3. Evidence for the design

A read-only sample on 2026-12-10 took one section each from three real
drafts (survey §6.3 Mobility, thesis "Aggregation as a topology",
textbook §4 "Estimation as Predict and Correct"). 11 kept passages, 7
with a figure reference in or next to the kept text, 13 records
matched, 12 crops viewed, 3 of them photos/screenshots with no
structure. The conventions it wrote were usable: each named the
glossary term to prefer over a paper's acronym, a disagreement between
sources, and a gap that only our figure fills.

It also showed why the reference must be caught at retrieval time: of
nine dossiers, only two mention "Fig" in `evidence.md`, and the survey
and thesis dossiers record no pages, so the sample had to find each
kept claim's paragraph by hand. Two of its links were inferences.

## 4. Approaches considered

| | How | Trade-off | Decision |
| --- | --- | --- | --- |
| 1 | `retrieve search --unit passage` reports the figures each hit references; the skill copies them into the evidence block; a command gathers them per section | Exact and repeatable; touches retrieval, the evidence format and one command | **Chosen** |
| 2 | At drawing time, re-find each kept quote in `passages.json` by fuzzy match, then match refs | No retrieval change, works on old dossiers; the dossiers hold no pages, so it guesses | Rejected |
| 3 | Skill text only: the model greps for "Fig" | No code; untested and varies run to run | Rejected |

## 5. The design

### 5.1 The reference matcher (core, pure function)

A new module under `chitragupta/core/draft/` takes a paragraph's text
and returns the figure numbers it references. Decided forms, all
case-insensitive:

- `Fig. 3`, `Fig 3`, `Figure 3`, `FIGURE 7`
- plurals and lists: `Figs. 5 and 6`, `Figures 2, 3 and 5`
- ranges: `Figures 2–4`, `Figs. 2-4` (en dash or hyphen), expanded
- sub-panels: `4a`, `4(b)`, `Fig. 4b` → figure 4, panel kept for the
  report
- chapter-style numbers: `Fig. 14.3` → `14.3`, never truncated to `14`

Each number is resolved against the caption numbers in
`<citekey>.figures.json`, parsed with the same matcher from the caption's
leading label (`Fig. 14.`, `Figure 1:`, `FIGURE 7`). A reference with no
matching caption, and a record with no numbered caption, are **reported,
not guessed**. Page is a tiebreak only when two captions share a number.

### 5.2 Both retrieval commands carry the references

The genre writers keep text through `retrieve evidence` (full-text
windows, no page), not `retrieve search --unit passage`. Both get the
line; the writers keep retrieving as they do today.

- **`retrieve evidence`**: run the matcher on each returned window. A
  reference resolves by figure number against `figures.json`, so no page
  is needed. One line per window.
- **`retrieve search --unit passage`**: `PassageResult` gains a
  `figures` field; one line per hit. Builder's call: the paragraph only,
  or also the one after it (the sample found references next to, not in,
  the kept text about half the time); recommendation: plus the next,
  each ref tagged `in` or `next`.
- `--unit document` is unchanged: it has no paragraph.

Line forms, text and `--json` alike:

```text
      figures: Figure 14 of [@thelen_comprehensive_2022], p.24
      figures: none referenced
      figures: not indexed (run enrich --stages docling)
```

### 5.3 The evidence block records them, on every draft

**Decided: always recorded**, whether or not conventions are on, so
switching them on later needs no re-retrieval. A new optional field in a
kept-evidence block of `evidence.md`, tagged with the section that kept
it, because a block is one per citekey and a paper can serve two
sections:

```markdown
## thelen_comprehensive_2022

- relevance: ...
- claim: ... represented graphically as a hidden Markov model (its Fig. 14) ...
- figures (Estimation as Predict and Correct): Figure 14 of [@thelen_comprehensive_2022], p.24
```

Written only when a window or passage the skill kept references a
figure; copied verbatim from the `figures:` line. The skill names the
field in the step that writes it (a skill-shrink finding: fields named
only behind a pointer get dropped). The dossier evidence parser must
accept the field, more than one per block, and must not treat its
`[@...]` as a citation by the draft; check `review quotation` and the
gate read it as neither a misquote nor a new citekey.

### 5.4 Switching the step on

Mirror `style.md`:

- `dossier init --figure-conventions`, or `dossier figure-conventions
  --on <draft>` on an existing one, writes a skeleton
  `figure-conventions.md` and a `- figure-conventions: on` line in
  `scope.md`.
- Without the file, nothing in this plan applies and every skill runs
  as today.

### 5.5 Gathering the crops for a section

`python -m chitragupta.draft figures --draft <path> --section <heading>`
reads `sections.md` for the section's citekeys and `evidence.md` for
their `figures:` fields, resolves each to its record, and lists cite
string, caption and crop path. Read-only, like `draft figures
<citekey>`. Exit 0 with an empty list is a true answer.

### 5.6 `figure-conventions.md`

One block per section that gets a figure, written by the skill after
looking at the crops:

```markdown
## <section heading>

- figures: <cite strings looked at>
- skipped: <cite string> -- photo, no structure
- components: ...   (prefer the scope.md glossary term over a paper's)
- flow: ...
- grouping: ...
- edges: ...
- notation: ...
- disagreements: ...
- do-not-carry-over: ...
- gap-for-ours: ...
```

No coordinates, no stroke-by-stroke layout. Cap: five crops per
section. The procedure lives in one place,
`.claude/skills/figure-drawer/references/conventions.md`, and the three
genre skills point to it.

### 5.7 Who looks at the images

Only a model that can read images writes a block. A model that cannot
(the procedure must say how to tell: the harness offers no image
reading, or a read of a PNG fails) writes nothing, and says in chat
that the step needs a vision-capable model. It never sends a PNG.
Drawing from an existing block needs no vision.

### 5.8 Skill changes

- **Genre writers** (three): at retrieval, copy the search output's
  `figures:` line into the evidence block. At the figure step, when
  `figure-conventions.md` exists, write the section's block per
  `references/conventions.md` before handing to `figure-drawer`.
  Wording kept short; detail behind the pointer.
- **`figure-drawer`**: step 2 reads the section's block, if any, when
  choosing pattern and labels; step 8 reads the render against it
  (components named, flow, grouping, notation) and against its
  "do-not-carry-over" list. Step 1's "look, never copy" now points at
  the block.
- **`draft-reviser` and `corpus-reviser`**: whenever they re-retrieve,
  copy the `figures:` line into the evidence block the same way, so an
  old dossier gains refs as it is revised. Drawing itself goes through
  `figure-drawer` as now.

### 5.9 `review-digest`: the reference matching, not the conventions

A digest draws no figure (its step 9); under `docs/VERBATIM-DIGEST.md`
it places a source's own crop directly after the copied run it belongs
to. So it takes the matching half of this plan and none of the drawing
half:

- **Records the field.** It retrieves through survey-writer's workflow,
  so its evidence blocks get `- figures (<section>): ...` like any other
  draft (§5.3).
- **Chooses crops by reference.** Step 4 today lists every kept
  source's figures with `draft figures <citekey>` and keeps a crop by
  judgement. Instead, it places exactly the figures its copied runs
  reference, using the `figures:` lines, plus any the judgement rule
  still adds.
- **Closes `dangling-reference` before review.** A copied run that names
  a figure is either followed by that figure's crop or, when the line
  says `not indexed` or the ref is unresolved, handled by the existing
  repairs in `docs/VERBATIM-DIGEST.md`'s table (show it, bracketed
  substitution, or move the run's ends), so `review digest` does not
  have to find it.
- **No `figure-conventions.md`, no opt-in switch.** Both exist to guide
  drawing.
- The digest's licence to show crops is unchanged and stops at the
  digest.

## 6. Constraints

- The single-citekey rule (CLAUDE.md): the matcher only resolves
  citekeys already in the ledger and kept in the dossier.
- `draft figures` stays a reading aid: no crop path reaches a draft,
  except a verbatim digest's, as today (§5.9).
- **No skill-bench (owner, 2026-12-10).** The skill edits merge on
  their tests and a hand check of one real draft with conventions on,
  not on a bench run.
- One MINOR bump for the issue, on its last PR; earlier PRs are PATCH.
- Comments and docstrings only for critical constraints; none in tests.

## 7. Left to the builder

- Module and function names; how `figures.json` caption numbers are
  cached.
- Paragraph-only vs paragraph-plus-next (5.2), with the recommendation
  above.
- Exact flag names (`--figure-conventions`, `--section`), as long as
  they mirror the existing `--style-from` pattern.
- How the gate and `review quotation` are taught to ignore `figures:`.
