# 🧪 Write a tutorial, start to finish

Status: **tutorial.**

**Written for** anyone who wants a hands-on lesson (a lab exercise, a
getting-started walkthrough, a "build X to learn Y") that a learner
follows at a keyboard to a working result. **Assumed:** nothing. This
page repeats what other documents also say, deliberately. **Not covered
here:** why each prose rule exists
([WRITING-STANDARDS.md](WRITING-STANDARDS.md)).

Sister tutorials: [a survey](WRITE-A-SURVEY.md),
[a thesis chapter](WRITE-A-THESIS-CHAPTER.md),
[a textbook chapter](WRITE-A-TEXTBOOK-CHAPTER.md),
[a deep-research report](WRITE-A-DEEP-RESEARCH-REPORT.md).

## 🧭 Table of contents

- [Is this the genre you want?](#-is-this-the-genre-you-want)
- [What you will have at the end](#-what-you-will-have-at-the-end)
- [Before you start](#-before-you-start)
- [Step 1: name the destination artifact](#-step-1-name-the-destination-artifact)
- [Step 2: open the dossier](#-step-2-open-the-dossier)
- [Step 3: write an outline (optional)](#-step-3-write-an-outline-optional)
- [Step 4: ask for the lesson](#-step-4-ask-for-the-lesson)
- [Step 5: the run-it step, which is not optional](#-step-5-the-run-it-step-which-is-not-optional)
- [Step 6: gate, render](#-step-6-gate-render)
- [Step 7: read the review aids](#-step-7-read-the-review-aids)
- [Step 8: change something](#-step-8-change-something)
- [When something goes wrong](#-when-something-goes-wrong)

## ⚖ Is this the genre you want?

A tutorial is for someone **doing**, at a keyboard, right now. It is
concrete, single-path, minimally explained, and it ends with something
that visibly works.

- If your reader is studying rather than doing, you want
  [a textbook chapter](WRITE-A-TEXTBOOK-CHAPTER.md).
- If your reader already knows what they want and needs only the steps,
  they want a how-to guide. Say so instead of writing a tutorial
  around it.
- If your reader is mapping a field, they want
  [a survey](WRITE-A-SURVEY.md).

The distinguishing rule of this genre: **citations appear only in the
closing "Where to go next" section**, never mid-lesson. A learner
following steps does not stop to read a paper.

## 🎯 What you will have at the end

For a lesson you decide to call `labs/first-twin`:

| Path | What it is |
| --- | --- |
| `content/drafts/labs/first-twin.md` | the lesson (the canonical copy) |
| `content/dossiers/labs/first-twin/` | scope, the happy path you chose, and every path you rejected |
| `content/rendered/labs/first-twin.pdf` | the typeset lesson |
| `content/rendered/labs/first-twin.tex` | the same, as LaTeX |
| `content/rendered/labs/first-twin.md` | a numbered Markdown copy |

The dossier's `rejected.md` is unusually useful in this genre. It
records every alternative path you walked away from and why (for
example, "Docker instead of a local interpreter: hides the thing being
taught"), so a later revision does not re-argue a decision you already made.

## 🔧 Before you start

```bash
pip install chitragupta-cli
chitragupta init my-labs
cd my-labs

mkdir -p papers
cp /path/to/your-library.bib papers/bibliography.bib

chitragupta corpus sync
```

Or clone the repository, run
`bash scripts/install_full_pipeline.sh all` on Debian or Ubuntu, or
`bash scripts/install_full_pipeline.sh python-deps` elsewhere, and
activate the `.venv-full` it creates. It writes `config.toml` too, and
`all` also installs the system packages, as root.

Keep the `-cli`: `chitragupta` on PyPI is another project, and
installing it in the same environment breaks this one. For the system
packages (poppler, Pandoc, TeX Live), `chitragupta doctor` says which are
missing. On Debian or Ubuntu, `chitragupta install os-deps` installs
them, as root.

A tutorial needs the smallest corpus of any genre, because it cites only
in its closing section, if at all. You can write one against an almost empty
ledger.

> Every command here also works as `python -m chitragupta.<layer> ...`.

## 🎯 Step 1: name the destination artifact

One sentence, naming a thing that visibly works:

> "A running digital twin of a water tank that prints the estimated level
> once a second and reacts when you change the inflow."

"An understanding of digital twins" does not count. If you cannot name
the thing in a sentence, the lesson is not scoped yet.

Then decide the slug:

| You are writing | Use |
| --- | --- |
| a lab for a course | `labs/first-twin` |
| a lesson beside other genres on one topic | `dt/tutorial` |
| a standalone walkthrough | `first-twin` |

Estimate how long it takes. A tutorial should be completable in one
sitting; if your path is three hours, cut it into two lessons now,
before a class has failed to finish it.

## 🗂 Step 2: open the dossier

```bash
chitragupta draft dossier init content/drafts/labs/first-twin.md \
    --genre tutorial
```

That writes eight files, and an `authorship/` folder where chitragupta
records who wrote each word. **Exactly one file is yours to fill in now:
`scope.md`.** One other, `rejected.md`, is unusually important in
this genre and is described below.

### What goes in `scope.md`

| Field | What goes in it | Why it is asked for |
| --- | --- | --- |
| `- language:` | a BCP-47 tag: `en-GB`, `en-US`, `en-IN` | ships **unset**. Command output and file contents keep whatever the tool emits; they are quoted material, not your prose |
| `## Reader` | the learner in one sentence, *including what they already know*; the words that reader knows are kept there too | the prerequisites section follows directly from it |
| `## Covers` | **the destination artifact**, named concretely, plus the capability left behind | if you cannot write this sentence the lesson is not scoped yet |
| `## Does not cover` | the variations, edge cases and alternate environments you refuse | this is what stops a later revision from quietly widening a 45-minute lesson |
| `## Glossary` | each recurring term with one definition | a lesson that calls the same thing three names loses a learner mid-step |

Set the dialect with the command:

```bash
chitragupta draft dossier set-language \
    content/drafts/labs/first-twin.md en-GB
```

If you have a [reader card](PROFILES.md) for this reader, name it too,
and the skill writes for it: which terms to use freely, which to explain,
and which wrong beliefs to put right.

```bash
chitragupta draft dossier set-card content/drafts/labs/first-twin.md my-reader
```

A filled-in tutorial `scope.md` (the whole file is at
[`examples/dossiers/tutorial/scope.md`](examples/dossiers/tutorial/scope.md)):

```markdown
# Scope

- genre: tutorial
- language: en-GB
- draft: content/drafts/labs/first-twin.md
- created: 2026-09-15
- corpus: 214 citekeys, digest `a31f0c4b77de`
- draft digest: not recorded (run `dossier stamp` once the draft is ready)

## Reader

A second-year student who has written Python before, has never used a
message queue, and is sitting at a lab machine with 45 minutes. They
have read chapter 3, so they know what an estimate and a variance are.

## Covers

The destination artifact: **a running digital twin of a water tank that
prints the estimated level once a second and visibly corrects itself
when you change the inflow by hand.**

## Does not cover

Deployment, containers, or anything that runs on hardware. Deliberate:
every one adds an install before the lesson starts, and the lesson has
45 minutes.

Tuning. The gain is given as a constant with a one-line justification
and a pointer onward.

## Glossary

- **Tank** -- the simulated physical asset. Always "the tank", never
  "the system" or "the plant".
- **Twin** -- the Python process holding the estimate.
- **Reading** -- one noisy level measurement from the simulator.
- **Estimate** -- the twin's current best level, printed each second.
```

### The file this genre gets the most out of: `rejected.md`

In other genres `rejected.md` holds retrieved sources that were turned
down. A tutorial adds a second use, and it is the most useful entry a
lesson's dossier holds: a `## Rejected paths` section with its own
two-column table:

```markdown
## Rejected paths

| alternative | why not chosen |
| --- | --- |
| Poetry instead of a venv | one more install before the lesson starts |
| Docker instead of a local interpreter | hides the thing being taught |
| Real hardware instead of the simulator | 45 minutes, and half the lab has no board |
| Deriving the gain in step 3 | that is chapter 3; deriving it here stops the lesson dead |
```

The prose can only show the path you kept. Without this table a revision
re-argues every branch you already decided.

## 🗺 Step 3: write an outline (optional)

Most tutorials do not need one: the steps *are* the outline, and they
come from walking the path. If you want to fix the shape first:

```bash
chitragupta draft dossier init content/drafts/labs/first-twin.md \
    --genre tutorial --outline
```

Four fields per section:

| Field | What goes in it | What the skill does with it |
| --- | --- | --- |
| `brief:` | steering in your own words | consumed once, **never appears in the lesson** |
| `claim:` | your own prose | rewritten and backed by your papers. **Rare in this genre**: a tutorial makes few claims about the literature |
| `queries:` | a `-` list of search terms | run **verbatim**. In a tutorial these belong to the closing section only |
| `picks:` | passages you chose, one `- \`citekey\`, p. N: passage` line each | filed verbatim under the section by the webapp's **Pick** or `draft dossier pick`; counts as declaring the section |

A section needs at least a `brief:`, a `claim:`, a `queries:` list or a
`picks:` line. A tutorial's outline is almost all briefs, with one `queries:`
block at the end, the only place this genre may cite.

A worked example (the whole file is at
[`examples/dossiers/tutorial/outline.md`](examples/dossiers/tutorial/outline.md)):

```markdown
## What you will build

brief: Show the end result first -- the printed output, verbatim. Seeing
the destination is what makes someone willing to start.

## What you need

brief: Exact versions. "Python 3.11+, Docker 24+", never "a recent
Python".

## Step 1 -- Install and check

brief: One action per step, imperative verb first. End with the command
that proves it worked.

## Step 2 -- Model the tank

brief: Smallest model that moves. No configuration file yet.

## Step 3 -- Feed it real readings

## Step 4 -- Watch it correct itself

brief: This is the payoff step. The learner must see the estimate
converge; if they cannot see it, the lesson has not landed.

## Where to go next

brief: The only place citations may appear. Point at the two corpus
papers that explain what we just did by hand.

queries:

- state estimation tutorial introduction
- digital twin synchronisation
```

## 🗣 Step 4: ask for the lesson

> Write a hands-on tutorial into `content/drafts/labs/first-twin.md`. The
> learner builds a running digital twin of a water tank that prints the
> estimated level every second. They know Python, not control theory.
> About 45 minutes.

"Tutorial", "hands-on lesson", "getting-started walkthrough" or "lab
exercise" selects `tutorial-writer`.

What it does: a task analysis (walking the whole path first, writing down
every command and decision, including the ones an expert does without
noticing, which are the ones a lesson omits and a learner fails on), the
front matter, the steps, the ending, and a "Where to go next"
that is the only place it may cite. Where a step reads more clearly as a
diagram, it hands the drawing to `figure-drawer`, which writes the TikZ
file and its ASCII twin ([FIGURE-DRAWER.md](FIGURE-DRAWER.md)).

## 🏃 Step 5: the run-it step, which is not optional

The skill runs the lesson end to end before presenting it, in a scratch
directory, and fixes what does not work. **Do it yourself too**, on a
clean machine or a fresh container, because you are the one who knows
what your students have installed.

Two failures a run catches and a read-through never does:

- a step that assumes state an earlier step did not create;
- a command that works in your shell because of something in your
  environment that is not in the prerequisites.

If a step cannot be run here because it needs hardware or an account
you do not have, say so in the lesson instead of presenting an
unverified path as verified.

## ✅ Step 6: gate, render

```bash
chitragupta draft gate content/drafts/labs/first-twin.md
```

If the lesson cites nothing, the gate passes trivially. If "Where to go
next" cites, build the references section:

```bash
chitragupta draft references content/drafts/labs/first-twin.md
```

Render:

```bash
chitragupta draft render content/drafts/labs/first-twin.md --format pdf
chitragupta draft render content/drafts/labs/first-twin.md --format tex
chitragupta draft render content/drafts/labs/first-twin.md --format md
```

Stamp it:

```bash
chitragupta draft dossier stamp content/drafts/labs/first-twin.md
```

## 🔍 Step 7: read the review aids

`--write` files the scan's report under `content/review/labs/` for the
agenda below to read.

```bash
chitragupta draft style content/drafts/labs/first-twin.md
chitragupta review verbatim scan content/drafts/labs/first-twin.md --write
```

| Aid | Reads for | Why it matters in a lesson |
| --- | --- | --- |
| `draft style` | defect markers, a word that may be misspelt, an acronym never expanded at first use, dialect, wide code lines, and table, figure and equation ids and references | **the most useful one here.** An unexpanded acronym mid-task stops a learner who cannot look it up without losing their place |
| `review verbatim` | wording shared with any parsed source | a lesson quoting a source's prose reads as borrowed rather than taught |

A long code block can also be reported as a wide line by the typesetting
checks. The render wraps it with a `,→` continuation marker, so it is a
quality note and the page is not broken. A line a learner has to retype
is still worth shortening.

To see in one screen what each aid last found, and which reports are older
than the draft:

```bash
chitragupta review results content/drafts/labs/first-twin.md
```

An agent can also read the lesson as its reader, and report what that reader
cannot follow ([PROFILES.md](PROFILES.md)).

### The agenda: all of them as one worklist

```bash
chitragupta review agenda content/drafts/labs/first-twin.md
```

The agenda merges the reports the aids above filed into one ranked
worklist. It never runs an aid itself, and it names any aid whose report
is absent. [AGENDA.md](AGENDA.md) explains every section of the file;
[WRITE-A-SURVEY.md's step 7](WRITE-A-SURVEY.md#the-agenda-all-of-them-as-one-worklist)
covers the `[unattended]`/`[surfaced]` classes, `--baseline` and
`--accept`. What follows is the part specific to a tutorial.

A tutorial that cites only in its closing section produces the shortest
agenda of any genre (the fixed "How to read this" paragraph is left
out):

```markdown
# Agenda: content/drafts/labs/first-twin.md

> **Review aid, not a gate.** This report is evidence for a human
> judgement, never a verdict. A driver may read it back; no draft is
> blocked by what it says. See SOUL.md, and docs/ARCHITECTURE.md's
> "Layer 4: the review layer".

- Draft: `content/drafts/labs/first-twin.md`
- Command: `python -m chitragupta.review agenda content/drafts/labs/first-twin.md --json`
- chitragupta 9.55.0

## Sources

- Citation provenance: not run
- Verbatim scan: read
- Citation coverage: not run
- Multi-source synthesis: not run
- TikZ layout check: not run
- Uncited prose: not run
- Quotation integrity: not run
- Claim support: not run
- Prose (style_check): read
- Dossier drift: read
- Recorded-but-uncited citekeys: read
- Accepted items: none recorded for this draft

## Summary

- 2 prose

## Findings

### prose

- `5a8bf91ec244` [surfaced] (Step 1 -- Install and check):
  chitragupta.WideCodeLine: `python -m tanksim --seed 42 --rate 1
  --noise` (1x)
- `c14d0b7e9a33` [unattended] (Step 4 -- Watch it correct itself):
  chitragupta.Acronyms: `RMS` (1x)
```

The wide line is `[surfaced]`: its rule leaves the call to you, because a long
line may be deliberate in a block verified to run. It is one a learner has to
type, so shortening it is worth doing even though the render would wrap it.
The acronym is `[unattended]`: ask to "work the review agenda" and
`agenda-reviser` repairs it, re-running the gate afterwards and logging
the attempt in `revisions.md`. The unexpanded acronym is the finding this
genre should take most seriously, because a learner three steps into a lesson
cannot pause to look one up.

Most aids read `not run` here, which is expected: a lesson with no
claims has nothing for claim support to score, and one with no figures
has nothing for the TikZ check to measure. The agenda names them as
absent, so none of them reads as passed.

## 📝 Step 8: change something

Never re-run the genre skill. Ask for a revision:

> Step 3 assumes the queue is already running. Add the start command to
> step 2 and re-check that the lesson runs from a clean container.

That selects `draft-reviser`, which reads the dossier, including the
rejected paths, and edits only what is affected. A request to redraw or
fix a figure goes to `figure-drawer` the same way.

After a hand edit:

```bash
chitragupta draft gate content/drafts/labs/first-twin.md
chitragupta draft dossier stamp content/drafts/labs/first-twin.md
```

Back it up, because `content/drafts/` is gitignored:

```bash
chitragupta draft dossier export labs/first-twin
```

To keep a version you may want back, take a snapshot first (`draft dossier
snapshot <draft> --label "..."`). `--at` backs up one version alone, and
`draft dossier backups` lists the files you have
([MIGRATION.md](MIGRATION.md#one-version-alone)).

## 🚑 When something goes wrong

| What you see | What it means | What to do |
| --- | --- | --- |
| The lesson explains more than it instructs | it drifted toward a textbook chapter | ask for it to be cut back to actions; move explanation to "Where to go next" |
| Citations appear mid-lesson | the genre rule was missed | ask `draft-reviser` to move them to the closing section |
| A learner gets stuck at one step every time | a prerequisite is implicit | walk the path on a clean machine, then add what you find to "What you need" |
| The lesson takes twice the stated time | too much in one sitting | split it into two lessons, each with its own working result |
| `gate` says `FAIL` | a citekey in "Where to go next" is not in the corpus | correct it or drop it |
| `[missing-binary]` from `render` | no `pandoc`, or for pdf no LuaLaTeX or its fonts (`chitragupta doctor` says which) | install them; the `.md` lesson is unaffected |
