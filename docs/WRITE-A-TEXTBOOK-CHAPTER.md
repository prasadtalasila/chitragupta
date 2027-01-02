# 📘 Write a textbook chapter, start to finish

Status: **tutorial.**

**Written for** a lecturer or course author who wants a chapter of
teaching material (learning objectives, motivation, worked examples,
exercises) and who has not used this pipeline before. **Assumed:**
nothing. This page repeats what other documents also say, deliberately.
**Not covered here:** why each prose rule exists
([WRITING-STANDARDS.md](WRITING-STANDARDS.md)) and how a whole book is
assembled from chapters ([WRITE-A-BOOK.md](WRITE-A-BOOK.md)).

Sister tutorials: [a survey](WRITE-A-SURVEY.md),
[a thesis chapter](WRITE-A-THESIS-CHAPTER.md),
[a tutorial](WRITE-A-TUTORIAL.md),
[a deep-research report](WRITE-A-DEEP-RESEARCH-REPORT.md).

## 🧭 Table of contents

- [Is this the genre you want?](#-is-this-the-genre-you-want)
- [What you will have at the end](#-what-you-will-have-at-the-end)
- [Before you start](#-before-you-start)
- [Step 1: the student, the objectives, the slug](#-step-1-the-student-the-objectives-the-slug)
- [Step 2: open the dossier](#-step-2-open-the-dossier)
- [Step 3: write an outline (optional, recommended)](#-step-3-write-an-outline-optional-recommended)
- [Step 4: ask for the chapter](#-step-4-ask-for-the-chapter)
- [Step 5: gate, references, render](#-step-5-gate-references-render)
- [Step 6: read the review aids](#-step-6-read-the-review-aids)
- [Step 7: change something](#-step-7-change-something)
- [Step 8: chapters into a book](#-step-8-chapters-into-a-book)
- [When something goes wrong](#-when-something-goes-wrong)

## ⚖ Is this the genre you want?

A textbook chapter is for a student who is studying the topic, not
yet doing it. It explains, then shows worked applications.

If your reader will be sitting at a keyboard following your steps to a
working result, you want [a tutorial](WRITE-A-TUTORIAL.md) instead.
If your reader is a researcher mapping a field, you want
[a survey](WRITE-A-SURVEY.md).

This genre is not citation-dense. Most of the content is your own
worked examples and exercises; the corpus is there for motivation and
background. Citations are still gated, so any that appear must be real,
but a chapter with three citations is normal.

## 🎯 What you will have at the end

For a chapter you decide to call `course/ch3-state-estimation`:

| Path | What it is |
| --- | --- |
| `content/drafts/course/ch3-state-estimation.md` | the chapter (the canonical copy) |
| `content/dossiers/course/ch3-state-estimation/` | scope, objectives, any evidence kept, every search run |
| `content/rendered/course/ch3-state-estimation.pdf` | the typeset chapter |
| `content/rendered/course/ch3-state-estimation.tex` | the same, as LaTeX, for your course template |
| `content/rendered/course/ch3-state-estimation.md` | a numbered Markdown copy |

## 🔧 Before you start

```bash
pip install chitragupta-cli
chitragupta init my-course
cd my-course

mkdir -p papers
cp /path/to/your-library.bib papers/bibliography.bib

chitragupta corpus sync
chitragupta corpus ledger
```

Or, instead of the first three lines, clone the repository, run
`bash scripts/install_full_pipeline.sh all` on Debian or Ubuntu, or
`bash scripts/install_full_pipeline.sh python-deps` elsewhere, and
activate the `.venv-full` it creates. It writes `config.toml` too, and
`all` also installs the system packages, as root.

Keep the `-cli`: `chitragupta` on PyPI is another project, and
installing it in the same environment breaks this one. For the system
packages (poppler, Pandoc, TeX Live), `chitragupta doctor` says which are
missing. On Debian or Ubuntu, `chitragupta install os-deps` installs
them, as root.

A textbook chapter can be written against a small corpus. You need
enough to motivate the topic and point students onward, not a full
literature map. If you have no library at all, the chapter can still be
drafted; it cites nothing, and the gate has nothing to check.

> Every command here also works as `python -m chitragupta.<layer> ...`.

## 🎓 Step 1: the student, the objectives, the slug

**The student** is your reader, stated concretely: "second-year
undergraduates who have had one linear-algebra course and no signals
course". What is assumed, what is recapped and how fast the worked
examples move all follow from that sentence.

**The learning objectives** are three to five, each concrete and
testable. "By the end of this chapter a student can..."

- ...state what a state estimator does and why a raw measurement is not
  enough.
- ...derive the one-dimensional Kalman update from the two variances.
- ...hand-compute two steps of the filter on given numbers.
- ...say when the assumptions fail and what happens then.

Write these before anything else. They are the chapter's contract, and
the exercises at the end are how a student checks they hold.

**The slug** is the path under `content/drafts/`:

| You are writing | Use |
| --- | --- |
| one chapter of a course | `course/ch3-state-estimation` |
| a chapter of a book being assembled | `books/control/ch3-state-estimation` |
| a standalone handout | `state-estimation-handout` |

## 🗂 Step 2: open the dossier

```bash
chitragupta draft dossier init \
    content/drafts/course/ch3-state-estimation.md --genre textbook-chapter
```

That writes eight files, and an `authorship/` folder where chitragupta
records who wrote each word. **Exactly one file is yours to fill in:
`scope.md`.**
The rest (`evidence.md`, `rejected.md`, `sections.md`, `retrieval.md`,
`steering.md`, `revisions.md`, `README.md`) are written for you as the
chapter is produced.

### What goes in `scope.md`

`init` writes it with every heading present and empty. Five things
are yours; the empty lines from `problem.condition:` to `objections:` are
optional ([DOSSIER.md](DOSSIER.md#scopemd-the-boundary)):

| Field | What goes in it | Why it is asked for |
| --- | --- | --- |
| `- language:` | a BCP-47 tag: `en-GB`, `en-US`, `en-IN` | ships **unset**; a chapter whose dialect nobody chose silently gets the model's own |
| `## Reader` | the student, concretely, including the courses they have had; the words that reader knows are kept there too | decides what is assumed, what is recapped, and how fast the worked examples move |
| `## Covers` | the chapter's content **and its learning objectives** | this genre has no other home for the objectives, and they are the chapter's contract |
| `## Does not cover` | what is deferred to a later chapter or a lab | students who see a term with no treatment assume they missed it |
| `## Glossary` | each recurring term with one definition; its symbol, if it has one, goes in the dossier's `math.md` under `## Symbols` | a term that drifts between sections is a student's lost afternoon; in a book, these bullets are the Glossary, and those symbols the List of Symbols |

Set the dialect with the command, so the format is right:

```bash
chitragupta draft dossier set-language \
    content/drafts/course/ch3-state-estimation.md en-GB
```

If you have a [reader card](PROFILES.md) for this reader, name it too,
and the skill writes for it: which terms to use freely, which to explain,
and which wrong beliefs to put right.

```bash
chitragupta draft dossier set-card content/drafts/course/ch3-state-estimation.md my-reader
```

A filled-in textbook-chapter `scope.md` (the whole file is at
[`examples/dossiers/textbook-chapter/scope.md`](examples/dossiers/textbook-chapter/scope.md)):

```markdown
# Scope

- genre: textbook-chapter
- language: en-GB
- draft: content/drafts/course/ch3-state-estimation.md
- created: 2026-09-15
- corpus: 214 citekeys, digest `a31f0c4b77de`
- draft digest: not recorded (run `dossier stamp` once the draft is ready)

## Reader

Second-year undergraduates who have had one linear-algebra course and no
signals or probability course beyond a first module. They have seen a
mean and a variance; they have not seen a covariance matrix, and will
not in this chapter.

## Covers

Why a raw measurement is not enough; the one-dimensional estimator built
from two variances; two steps worked by hand; a faded example the
student finishes; and an honest section on which assumptions break.

Learning objectives -- by the end a student can:

1. state what a state estimator does and why a raw reading is not enough;
2. derive the one-dimensional update from the two variances;
3. hand-compute two steps on given numbers;
4. say when the assumptions fail and what happens then.

## Does not cover

The matrix form. That is chapter 4, and reaching for it here would cost
the derivation its arithmetic-only property.

Implementation. There is no code in this chapter -- students who want to
build one are pointed at the lab, which is a tutorial.

## Glossary

- **State** -- the quantity we want to know and cannot measure directly.
  Never "the system" or "the value".
- **Estimate** -- our current best guess of the state, always paired
  with its variance. A number without its variance is never called an
  estimate in this chapter.
- **Gain** -- the weight given to a new measurement against the
  current estimate, between 0 and 1.
```

Putting the objectives in `## Covers` is the convention for this genre:
they are scope, the exercises test them, and a later revision that
drops one is then visible.

## 🗺 Step 3: write an outline (optional, recommended)

A textbook chapter has a shape students expect, and declaring it is
cheap:

```bash
chitragupta draft dossier init \
    content/drafts/course/ch3-state-estimation.md \
    --genre textbook-chapter --outline
```

Edit `content/dossiers/course/ch3-state-estimation/outline.md`. Four
fields per section:

| Field | What goes in it | What the skill does with it |
| --- | --- | --- |
| `brief:` | steering in your own words: what to emphasise, what to leave out, how long | consumed once, **never appears in the chapter** |
| `claim:` | your own prose, where you want a specific statement made | rewritten and backed by your papers; anything the corpus cannot support is reported rather than shipped |
| `queries:` | a `-` list of search terms | run **verbatim** instead of the skill inventing sub-themes |
| `picks:` | passages you chose, one `- \`citekey\`, p. N: passage` line each | filed verbatim under the section by the webapp's **Pick** or `draft dossier pick`; counts as declaring the section |

A section needs at least a `brief:`, a `claim:`, a `queries:` list or a
`picks:` line. In this genre most sections have only a `brief:` and no
`queries:` at all, because a worked example and a set of exercises are yours to
design, not the corpus'. An outline of almost all briefs is normal here.

A worked example (the whole file is at
[`examples/dossiers/textbook-chapter/outline.md`](examples/dossiers/textbook-chapter/outline.md)):

```markdown
## Learning objectives

brief: The four objectives, verbatim as agreed. No prose around them.

## Why a raw measurement is not enough

brief: Motivate before mechanism. One concrete scenario -- a robot whose
wheel encoder drifts -- carried through the whole chapter.

queries:

- state estimation sensor noise motivation

## The idea in one dimension

brief: Build the update from two variances. Arithmetic only, no matrix
algebra -- that is chapter 4.

## Worked example: two steps by hand

brief: Fully worked, every number shown. Then a faded version where the
student supplies the second step.

## When the assumptions fail

brief: Non-Gaussian noise and an unmodelled bias. Honest about what
breaks; this is where students who go on to research start.

queries:

- kalman filter assumption violation bias

## Exercises

brief: Six, mixed difficulty, hints for the last two. At least one that
cannot be done by pattern-matching the worked example. Each is labelled
`**Exercise N (Objective M, easy|medium|hard).**`.

## Summary and where to go next
```

Validate:

```bash
chitragupta draft dossier outline \
    content/drafts/course/ch3-state-estimation.md --check
```

## 🗣 Step 4: ask for the chapter

> Draft a textbook chapter on one-dimensional state estimation into
> `content/drafts/course/ch3-state-estimation.md`, for second-year
> undergraduates with one linear-algebra course. The objectives and
> outline are in the dossier.

"Textbook chapter", "lecture notes", "course reader" or "worked-examples
handout" selects `textbook-chapter-writer`.

What it does: establishes the objectives, writes a short background on
the concepts the chapter relies on, motivates the need before the
mechanism, writes worked then faded examples, writes exercises with hints
or solutions, closes each section that introduces a glossary term with a
"check yourself" question, ends with a summary tied to the objectives,
and reads the whole thing back as the student before handing it over. The
chapter does not print its scope; that stays in `scope.md`. Where a
diagram would teach better than prose, it hands the drawing to
`figure-drawer`, which writes the TikZ file and its ASCII twin
([FIGURE-DRAWER.md](FIGURE-DRAWER.md)). Where it cites, it cites real
citekeys from your corpus only.

To see the points before the prose, ask for a skeleton instead: "write a
skeleton of a chapter on state estimation". The skill writes one point a
paragraph with its citekeys, and stops. You cut and reorder the points,
then ask to expand the skeleton into the full chapter
([GENRE.md](GENRE.md#-a-skeleton-first)).

## ✅ Step 5: gate, references, render

```bash
chitragupta draft gate content/drafts/course/ch3-state-estimation.md
```

If the chapter cites nothing, the gate passes trivially, which is
expected for this genre.

If it does cite, build the references section from exactly the gated
keys:

```bash
chitragupta draft references content/drafts/course/ch3-state-estimation.md
```

Render:

```bash
chitragupta draft render \
    content/drafts/course/ch3-state-estimation.md --format pdf
chitragupta draft render \
    content/drafts/course/ch3-state-estimation.md --format tex
chitragupta draft render \
    content/drafts/course/ch3-state-estimation.md --format md
```

Then stamp:

```bash
chitragupta draft dossier stamp \
    content/drafts/course/ch3-state-estimation.md
```

## 🔍 Step 6: read the review aids

All advisory, all exit 0. `--write` files a report under
`content/review/course/` for the agenda below to read.

```bash
chitragupta draft style content/drafts/course/ch3-state-estimation.md
chitragupta review verbatim scan \
    content/drafts/course/ch3-state-estimation.md --write
chitragupta review figure content/drafts/course/ch3-state-estimation.md --write
```

What each is for here:

| Aid | Reads for | Why it matters in teaching material |
| --- | --- | --- |
| `review verbatim` | wording shared with any parsed source, cited or not | the one that matters most. A chapter that reuses a source's wording is a copyright problem in a way a private research note is not |
| `draft style` | defect markers, a word that may be misspelt, an acronym never expanded at first use, dialect, and table, figure and equation ids and references | a student meets every acronym for the first time; an unexpanded one costs them the paragraph |
| `review figure` | overlapping nodes, overlong labels, and the edge list | confirm the edge list against your own prose: a diagram that wires the concepts up wrongly teaches the wrong thing convincingly |

`review uncited` is deliberately gentler on this genre, since prose
with no citation is the normal state of a textbook and is not a
finding.

To see in one screen what each aid last found, and which reports are older
than the draft:

```bash
chitragupta review results content/drafts/course/ch3-state-estimation.md
```

An agent can also read the chapter as its reader, and report what that reader
cannot follow ([PROFILES.md](PROFILES.md)).

### The agenda: all of them as one worklist

```bash
chitragupta review agenda content/drafts/course/ch3-state-estimation.md
```

The agenda merges the reports the aids above filed into one ranked
worklist. It never runs an aid itself, and it names any aid whose report
is absent. [AGENDA.md](AGENDA.md) explains every section of the file;
[WRITE-A-SURVEY.md's step 7](WRITE-A-SURVEY.md#the-agenda-all-of-them-as-one-worklist)
covers the `[unattended]`/`[surfaced]` classes, `--baseline` and
`--accept`. What follows is the part specific to a textbook chapter.

A chapter that cites lightly produces a short agenda, and that is the
expected shape here (the fixed "How to read this" paragraph and the
matched words under the `verbatim-run` are left out):

```markdown
# Agenda: content/drafts/course/ch3-state-estimation.md

> **Review aid, not a gate.** This report is evidence for a human
> judgement, never a verdict. A driver may read it back; no draft is
> blocked by what it says. See SOUL.md, and docs/ARCHITECTURE.md's
> "Layer 4: the review layer".

- Draft: `content/drafts/course/ch3-state-estimation.md`
- Command: `python -m chitragupta.review agenda content/drafts/course/ch3-state-estimation.md --json`
- chitragupta 9.55.0

## Sources

- Citation provenance: not run
- Verbatim scan: read
- Citation coverage: not run
- Multi-source synthesis: not run
- TikZ layout check: read, no item class defined
- Uncited prose: not run
- Quotation integrity: not run
- Claim support: not run
- Prose (style_check): read
- Dossier drift: read
- Recorded-but-uncited citekeys: read
- Accepted items: none recorded for this draft

## Summary

- 1 verbatim-run
- 3 prose

## Findings

### verbatim-run

- `1561cffaa101` [unattended] (2. Why a raw measurement is not enough):
  10-word verbatim run citing `bar_shalom_estimation_2001`

### prose

- `5a8bf91ec244` [unattended] (2. Why a raw measurement is not enough):
  chitragupta.Acronyms: `RMS` (1x)
- `c14d0b7e9a33` [unattended] (5. When the assumptions fail):
  chitragupta.DefectMarkers: `obviously` (1x)
- `7e2a55c1b09d` [unattended] (6. Exercises): chitragupta.DialectGB:
  `analyze` (1x)
```

All four are `[unattended]`, which is typical for a chapter whose content
is mostly your own: an acronym a student meets before its expansion, a
defect marker, a US spelling in a chapter that declared `en-GB`, and one
phrase that matches a textbook you cited. Hand them off: ask to "work the
review agenda" and `agenda-reviser` repairs them one at a time,
re-running the gate after each and logging every attempt in
`revisions.md`.

The `DialectGB` finding is `[unattended]` because `scope.md` records
`language: en-GB`. Leave that line unset and this whole class of finding
does not exist, unless `[style].language` in `config.toml` names a
dialect; the findings are then `[surfaced]`.

## 📝 Step 7: change something

Never re-run the genre skill. Ask for a revision:

> Exercise 4 is harder than the worked example prepares them for. Replace
> it with one that uses the same numbers as the worked example, and move
> the current one to the end as a challenge.

That selects `draft-reviser`, which edits only what is affected and logs
it in `revisions.md`. A request to redraw or fix a figure goes to
`figure-drawer` the same way.

After a hand edit:

```bash
chitragupta draft gate content/drafts/course/ch3-state-estimation.md
chitragupta draft dossier stamp \
    content/drafts/course/ch3-state-estimation.md
```

Back it up, because `content/drafts/` is gitignored:

```bash
chitragupta draft dossier export course/ch3-state-estimation
```

To keep a version you may want back, take a snapshot first (`draft dossier
snapshot <draft> --label "..."`). `--at` backs up one version alone, and
`draft dossier backups` lists the files you have
([MIGRATION.md](MIGRATION.md#one-version-alone)).

## 📗 Step 8: chapters into a book

If this chapter is one of many, the book track keeps them consistent: a
signed outline (`chitragupta draft spec`), per-chapter acceptance records
(`chitragupta draft unit`), a cross-reference check
(`chitragupta draft registry check`), and the `book-assembler` skill,
which composes the accepted chapters into one LaTeX book. Start at
[WRITE-A-BOOK.md](WRITE-A-BOOK.md) before drafting chapter two:
retrofitting the outline afterwards costs more than declaring it now.

## 🚑 When something goes wrong

| What you see | What it means | What to do |
| --- | --- | --- |
| The chapter cites nothing | normal for this genre | nothing; the gate passes trivially |
| The chapter is citation-heavy and reads like a survey | the wrong genre ran | ask for a textbook chapter explicitly, or revise toward worked examples |
| Worked examples feel abstract | the motivating scenario was never fixed | give one concrete scenario and ask `draft-reviser` to carry it through |
| `gate` says `FAIL` | a citekey is not in the corpus | correct it or drop the claim |
| `[missing-binary]` from `render` | no `pandoc`, or for pdf no LuaLaTeX or its fonts (`chitragupta doctor` says which) | install them; the `.md` chapter is unaffected |
| Students need to *do* rather than study | you want the other genre | see [WRITE-A-TUTORIAL.md](WRITE-A-TUTORIAL.md) |
