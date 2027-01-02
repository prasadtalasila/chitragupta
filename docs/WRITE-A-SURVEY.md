# 📚 Write a survey, start to finish

Status: **tutorial.**

**Written for** an author who wants a literature survey, a related-work
section or a "state of the art" chapter out of their own library, and who
has not used this pipeline before. **Assumed:** nothing. This page
deliberately repeats what other documents also say, so that you can
finish a draft without leaving it. **Not covered here:** how the
retrieval ranking works ([RETRIEVAL.md](RETRIEVAL.md)) and why each rule
exists ([WRITING-STANDARDS.md](WRITING-STANDARDS.md)).

Sister tutorials: [a thesis chapter](WRITE-A-THESIS-CHAPTER.md),
[a textbook chapter](WRITE-A-TEXTBOOK-CHAPTER.md),
[a tutorial](WRITE-A-TUTORIAL.md),
[a deep-research report](WRITE-A-DEEP-RESEARCH-REPORT.md).

## 🧭 Table of contents

- [What you will have at the end](#-what-you-will-have-at-the-end)
- [Before you start](#-before-you-start)
- [Step 1: settle the slug, reader and scope](#-step-1-settle-the-slug-reader-and-scope)
- [Step 2: open the dossier](#-step-2-open-the-dossier)
- [Step 3: write an outline (optional, recommended)](#-step-3-write-an-outline-optional-recommended)
- [Step 4: ask for the draft](#-step-4-ask-for-the-draft)
- [Step 5: what the skill does while you wait](#-step-5-what-the-skill-does-while-you-wait)
- [Step 6: gate, references, render](#-step-6-gate-references-render)
- [Step 7: read the review aids](#-step-7-read-the-review-aids)
- [Step 8: change something](#-step-8-change-something)
- [Step 9: back it up](#-step-9-back-it-up)
- [When something goes wrong](#-when-something-goes-wrong)

## 🎯 What you will have at the end

For a draft you decide to call `dt/survey`:

| Path | What it is |
| --- | --- |
| `content/drafts/dt/survey.md` | the draft itself, with `[@citekey]` markers; the canonical copy |
| `content/dossiers/dt/survey/` | why it says what it says: scope, kept evidence, rejected candidates, every search run |
| `content/rendered/dt/survey.pdf` | the typeset PDF, IEEE-numbered |
| `content/rendered/dt/survey.tex` | the same, as LaTeX |
| `content/rendered/dt/survey.md` | a numbered Markdown copy, for a reader who will not open a PDF |
| `content/rendered/dt/survey.evidence.pdf` | the evidence sidecar: each cited source with the verbatim spans that justified it |
| `content/review/dt/survey.*.md` | the review reports you chose to keep |

Every citekey in that draft appears in your own `.bib` export **and** was
picked up by a real parse of a real PDF. The gate in step 6 enforces
this, and it is the one guarantee the pipeline exists to make.

## 🔧 Before you start

There are three things to do, once per machine.

**1. Install it and get a project directory.** Either

```bash
pip install chitragupta-cli
chitragupta init my-project
cd my-project
```

or clone the repository, run
`bash scripts/install_full_pipeline.sh all` on Debian or Ubuntu, or
`bash scripts/install_full_pipeline.sh python-deps` elsewhere, and
activate the `.venv-full` it creates. It writes `config.toml` too, and
`all` also installs the system packages, as root.
Nothing on this page differs by which you chose.

Keep the `-cli`: `chitragupta` on PyPI is another project, and
installing it in the same environment breaks this one. For the system
packages (poppler, Pandoc, TeX Live), `chitragupta doctor` says which are
missing. On Debian or Ubuntu, `chitragupta install os-deps` installs
them, as root.

**2. Export your library to BibTeX**, at `papers/bibliography.bib`:

```bash
mkdir -p papers
cp /path/to/your-library.bib papers/bibliography.bib
```

Your reference manager must export the PDF file paths with the entries,
or the sync below will record citekeys with no text behind them and
retrieval will find nothing. Zotero users: see
[IMPORT-CORPUS.md](IMPORT-CORPUS.md).

**3. Build the corpus.** This reads the bib, parses each PDF and writes
`content/ledger.sqlite`:

```bash
chitragupta corpus sync
```

It takes minutes on a small library and can be re-run any time. Check
that it found text, not just entries; with no flags, `ledger` prints a
summary:

```bash
chitragupta corpus ledger
chitragupta corpus ledger --status no_pdf     # entries with no PDF attached
```

If nothing is `parsed`, either the bib has no usable PDF paths or
`pdftotext` is not installed; `corpus sync` says which. Fix that before
going further, because a survey cannot be written from a corpus with no
text in it.

> Every command on this page also works as
> `python -m chitragupta.<layer> ...`, so `python -m chitragupta.corpus
> sync` is the same thing. Use whichever your install gives you.

## 📐 Step 1: settle the slug, reader and scope

Decide three things before any searching happens. They are cheap now and
expensive later.

**The slug** is the draft's path under `content/drafts/`, without the
suffix. It may contain directories, and the dossier and every render
mirror it:

| You are writing | Use |
| --- | --- |
| a standalone survey | `survey` -> `content/drafts/survey.md` |
| one of several documents on one topic | `dt/survey` -> `content/drafts/dt/survey.md` |
| a chapter of a book | `books/digital-twins/survey` |

Moving it later means moving the dossier and the renders too, so pick
now.

**The reader** is one sentence: "a first-year PhD student who knows
control theory but not digital twins", "a grant reviewer outside the
field", "the related-work section of a paper for IEEE TSE". Everything
downstream, such as how much is explained and which sources earn space,
follows from this.

**The scope** is two lists: what the survey covers, and what it
deliberately does not. Write the second one. A reader who can tell an
omission from an oversight trusts the rest.

## 🗂 Step 2: open the dossier

The dossier is the draft's working memory. Create it before drafting:

```bash
chitragupta draft dossier init content/drafts/dt/survey.md --genre survey
```

That writes `content/dossiers/dt/survey/` with eight files, and an
`authorship/` folder where chitragupta records who wrote each word.
**Exactly one file is yours to fill in: `scope.md`.** The other seven are written
for you as the draft is produced: `evidence.md` (what was kept and
why), `rejected.md` (what was turned down and why), `sections.md` (which
section cites which citekey), `retrieval.md` (every search that ran),
`steering.md`, `revisions.md`, and a `README.md` explaining the rest.

### What goes in `scope.md`

`init` writes the file with every heading present and empty. Five things
are yours; the empty lines from `problem.condition:` to `objections:` are
optional ([DOSSIER.md](DOSSIER.md#scopemd-the-boundary)):

| Field | What goes in it | Why it is asked for |
| --- | --- | --- |
| `- language:` | a BCP-47 tag: `en-GB`, `en-US`, `en-IN` | ships **unset**; a draft whose dialect nobody chose silently gets the model's own |
| `## Reader` | one concrete sentence: who this is for and what they already know; the words that reader knows are kept there too | every later revision is judged against it |
| `## Covers` | the themes the survey will address | the positive half of scope |
| `## Does not cover` | what it deliberately will not, **including any sub-theme the corpus turned out too thin to support** | so a reader can tell an omission from an oversight |
| `## Glossary` | each recurring term with the one definition the whole survey uses | it stops terminology drifting between revisions |

The `genre:`, `draft:`, `created:` and `corpus:` lines are stamped by
`init`. `draft digest:` is filled later by `dossier stamp`.

Set the dialect with the command instead of editing the line, so the
format is right:

```bash
chitragupta draft dossier set-language content/drafts/dt/survey.md en-GB
```

If you have a [reader card](PROFILES.md) for this reader, name it too,
and the skill writes for it: which terms to use freely, which to explain,
and which wrong beliefs to put right.

```bash
chitragupta draft dossier set-card content/drafts/dt/survey.md my-reader
```

`en-US` for most IEEE and ACM venues, `en-GB` for most European funders,
`en-IN` where that is the house style.

If the survey should read like papers you admire, name them now. Repeat
`--from` to mix collections and single papers:

```bash
chitragupta draft dossier style content/drafts/dt/survey.md \
    --from 'collection "Surveys I like"'
```

This measures how those papers write into the dossier's `style.md`, for the
skill to aim for ([DOSSIER.md](DOSSIER.md#stylemd-the-style-learnt-from-example-papers)).

Here is a filled-in survey `scope.md`, which you can copy and edit. The
whole file is at
[`examples/dossiers/survey/scope.md`](examples/dossiers/survey/scope.md):

```markdown
# Scope

- genre: survey
- language: en-GB
- draft: content/drafts/dt/survey.md
- created: 2026-09-15
- corpus: 214 citekeys, digest `a31f0c4b77de`
- draft digest: not recorded (run `dossier stamp` once the draft is ready)

## Reader

A first-year PhD student who has a control-engineering background, has
read perhaps five digital-twin papers, and needs to know what the field
agrees on, where it contradicts itself, and which questions are still
open enough to build a thesis on.

## Covers

Definitional families and how they differ; fidelity as a design choice
rather than a quality score; synchronisation between asset and model,
including staleness and dropped links; and validation practice.

## Does not cover

Vendor platforms and middleware: the corpus holds three papers naming
products, none of which compares them.

Security and access control. **Not a scoping judgement but a corpus
one**: seven candidates were retrieved and all seven were position
papers with no evaluation, so the theme is named here rather than
written thinly.

## Glossary

- **Digital twin** -- a virtual representation of an asset with
  automatic, bidirectional data flow between the two.
- **Digital shadow** -- automatic flow from asset to model only. The
  distinction is load-bearing here: several papers claim "twin" for what
  this definition calls a shadow.
- **Fidelity** -- how closely the model reproduces the asset's behaviour
  *on the quantities the twin's decision depends on*, never in general.
```

The second exclusion records a **corpus** finding, not a preference. Six
months later that sentence tells you "we could not" from "we decided not
to", and only the first is worth revisiting.

Check it any time with:

```bash
chitragupta draft dossier status content/drafts/dt/survey.md
```

## 🗺 Step 3: write an outline (optional, recommended)

You can let the skill decide the sections. You will usually get a better
survey if you declare them yourself. Add the file:

```bash
chitragupta draft dossier init content/drafts/dt/survey.md \
    --genre survey --outline
```

Before filling it in, see what the corpus holds, so you do not declare a
section it cannot support:

```bash
chitragupta draft retrieve search "digital twin fidelity" --k 15
```

Then edit `content/dossiers/dt/survey/outline.md`. It has exactly four
fields, all optional per section but at least one of them
required:

| Field | What goes in it | What the skill does with it |
| --- | --- | --- |
| `brief:` | steering, in your own words: what to emphasise, what to skip, how long | consumed once and **never appears in the draft** |
| `claim:` | your own prose: a sentence or short block you believe is true | rewritten into the draft, and **backed by your papers**: any sentence the corpus cannot support is reported back instead of shipped |
| `queries:` | a `-` list of search terms | run **verbatim**, instead of the skill inventing its own sub-themes |
| `picks:` | passages you chose, one `- \`citekey\`, p. N: passage` line each | filed verbatim under the section by the webapp's **Pick** or `draft dossier pick`; counts as declaring the section |

Three rules to know before you write one:

- **A section needs at least a `brief:`, a `claim:`, a `queries:` list
  or a `picks:` line.** `--check` exits 1 if one has none of these.
- **`queries:` is optional alongside a brief or a claim.** A framing or
  gap-analysis section usually has nothing to retrieve, so leave it out
  there.
- **A `#` level-1 line is the file's title** and is passed over; sections
  start at `##`.

Declared queries **bind**: the skill runs yours instead of inventing
sub-themes. If a section comes up thin it may add its own, logged
distinctly, so `dossier status` can later tell you whether the draft ran
what you declared.

Here is a worked example for a survey of digital-twin literature. The
whole file is at
[`examples/dossiers/survey/outline.md`](examples/dossiers/survey/outline.md):

```markdown
## What a digital twin is taken to mean

brief: Establish that the term is contested. Three or four definitional
families, not a list of every paper's phrasing.

queries:

- digital twin definition
- digital twin taxonomy classification

## Fidelity and when it matters

claim: Higher model fidelity is not uniformly better; it is chosen
against the decision the twin supports.

queries:

- digital twin model fidelity
- surrogate model accuracy tradeoff

## Synchronisation with the physical asset

brief: The data half. Sampling rate, staleness, and what happens when
the link drops. Skip vendor middleware.

queries:

- digital twin data synchronisation latency
- sensor sampling rate state estimation

## Validation, and why it is mostly unsolved

brief: This is the gap the survey is really for. Be blunt about how
little of the corpus validates against the physical asset.

queries:

- digital twin validation verification
- model validation physical experiment
```

Validate the shape before drafting:

```bash
chitragupta draft dossier outline content/drafts/dt/survey.md --check
```

It exits 1 if a section declares nothing (no `brief:`, `claim:`, `queries:` or
`picks:`), has two `brief:` blocks, or holds a line it cannot read.

## 🗣 Step 4: ask for the draft

You do not invoke the skill by name. Ask in ordinary words, in a session
whose working directory is this project:

> Write a literature survey on digital-twin fidelity and validation,
> into `content/drafts/dt/survey.md`. The dossier and outline are already
> there.

That phrasing ("write a survey" / "literature review" / "related-work
section") is what selects `survey-writer`. If you name the draft path
and say the dossier exists, it will use yours instead of making a second
one.

If they matter to you, say two more things in the same request: the
venue or length you are aiming at, and any source you already know must
be in there.

To see the points before the prose, ask for a skeleton instead: "write a
skeleton of a survey on digital-twin fidelity". The skill writes one point
a paragraph with its citekeys, and stops. You cut and reorder the points,
then ask to expand the skeleton into the full survey
([GENRE.md](GENRE.md#-a-skeleton-first)).

## ⏳ Step 5: what the skill does while you wait

In order, the skill does the following, and reports each step as it
goes:

1. **Retrieves broadly**, over-fetching on purpose, per sub-theme or per
   declared `queries:` line.
2. **Scores every candidate itself** before it counts as evidence, and
   writes both the keeps (`evidence.md`) and the rejects with reasons
   (`rejected.md`). The second file exists so you can see which sources
   were considered and dropped.
3. **Re-searches** any sub-theme that came up thin, with reformulated
   queries.
4. **Clusters by judgement** into themes, and checks for disagreement
   between sources before writing a word.
5. **Drafts** in Markdown with `[@citekey]` markers, a comparison table,
   and a gap analysis, the part of a survey most worth reading.
6. **Hands any figure it decides on to `figure-drawer`**, which draws
   the TikZ file and its ASCII twin
   ([FIGURE-DRAWER.md](FIGURE-DRAWER.md)).
7. **Never writes a citekey it did not get from a retrieval result.**

Where the corpus is thin it says so instead of filling the hole with a
plausible sentence.

## ✅ Step 6: gate, references, render

The skill runs these itself. Run them yourself after any hand edit; this
is the sequence that turns a draft into a document.

**The gate** is the one hard check in this pipeline:

```bash
chitragupta draft gate content/drafts/dt/survey.md
```

`OK` means every `[@citekey]` in the draft is real. `FAIL` names the
offending line; the fix is to correct the key or drop the claim, never to
add the key to the bib by hand.

**The references section**, built from exactly the gated citekeys:

```bash
chitragupta draft references content/drafts/dt/survey.md
```

Leave the body's `[@citekey]` markers alone and do not hand-number them.
Pandoc assigns `[1]`, `[2]` at render time.

**The renders:**

```bash
chitragupta draft render content/drafts/dt/survey.md --format pdf
chitragupta draft render content/drafts/dt/survey.md --format tex
chitragupta draft render content/drafts/dt/survey.md --format md
```

**The evidence sidecar**, which a survey should always emit:

```bash
chitragupta draft evidence content/drafts/dt/survey.md --format pdf
```

It lists each cited source with the verbatim spans that justified it,
grouped by the section that leans on them. It holds copyrighted wording, so
do not publish it. If it prints `no quoted
evidence recorded`, the command worked and the run captured no
quotations.

## 🔍 Step 7: read the review aids

None of these can block anything, and all of them exit 0. You read them
and decide. `--write` files each report under
`content/review/dt/`, in Markdown plus JSON, for the agenda below to
read; `provenance` files its report on every run and has no `--write`.

```bash
chitragupta draft style content/drafts/dt/survey.md
chitragupta review verbatim scan content/drafts/dt/survey.md --write
chitragupta review synthesis content/drafts/dt/survey.md --write
chitragupta review uncited content/drafts/dt/survey.md --write
chitragupta review provenance content/drafts/dt/survey.md
chitragupta review quotation content/drafts/dt/survey.md --write
chitragupta review support content/drafts/dt/survey.md --write

# coverage checks the queries the draft's searches recorded; name others,
# such as the ones your outline declared, by repeating the flag:
chitragupta review coverage content/drafts/dt/survey.md --write \
    --query "digital twin model fidelity" \
    --query "digital twin validation verification"
```

`review support` needs the enrichment layer (`chitragupta install enrich`,
several GB). Without it the command says so, exits 0 and files no report.

What each is for, and what a finding from it means:

| Aid | Reads for | A finding means |
| --- | --- | --- |
| `draft style` | defect markers, a word that may be misspelt, an acronym never expanded at first use, dialect against `scope.md`, and table, figure and equation ids and references | a place to look, not a defect: a marker inside a quotation is correct as it stands |
| `review verbatim` | wording shared with any parsed source, cited or not | a run of words that also appears in a source. A `quoted` run that cites its source is a legitimate quotation; `long` and `short` are the buckets to read |
| `review coverage` | how much of what retrieval surfaced got cited | a query whose top results the draft ignored: sometimes correct, sometimes a theme you dropped by accident |
| `review synthesis` | paragraphs that summarise sources in sequence instead of synthesising them | the classic survey failure: three sentences, three citekeys, no connection drawn |
| `review uncited` | claims that read like they need a source and have none | a sentence making a factual claim on nobody's authority |
| `review provenance` | whether the cited source's text matches the claim, worst matches first | a citation whose source says little or nothing of what the sentence claims |
| `review quotation` | whether a quoted span matches the source it cites | a quotation that has drifted from what the paper says |
| `review support` | whether the cited source entails the claim | a citation that is real but does not carry the sentence's weight |
| `review reader` | what the survey's reader cannot follow, and which numbers look wrong; an agent does the reading ([PROFILES.md](PROFILES.md)) | a model's judgement: check it before you change the text |

`draft style` has no `--write`; the agenda runs it itself.

To see in one screen what each aid last found, and which reports are older
than the draft:

```bash
chitragupta review results content/drafts/dt/survey.md
```

### The agenda: all of them as one worklist

[AGENDA.md](AGENDA.md) explains every section of an agenda file in
full; what follows is the short version for this genre.

Instead of reading each report in turn, merge them:

```bash
chitragupta review agenda content/drafts/dt/survey.md
```

The agenda **reads the aids' filed JSON and never runs an aid**, so run
the aids you want included first, as above, then the agenda. It names
any aid whose report is absent instead of silently omitting it.

Every item carries three things: a **class**, a **section anchor** where
the finding has a place in the draft, and whether it is `unattended` or
`surfaced`.

| | Meaning | Classes |
| --- | --- | --- |
| `[unattended]` | safe for an automated pass to repair without asking | most `prose`, the short runs a verbatim scan finds, `missing-citekey` |
| `[surfaced]` | a judgement only you can make | `unsupported-claim`, `claim-support`, `uncited-claim`, `recorded-but-uncited`, `misquoted`, `reader-correction`, `reader-wording`; also a long verbatim run, a restatement or a run of proper names, and a `prose` finding whose right repair may be to leave the text |

This is what the report looks like for the survey we have been building,
in the shape a real run produces. The fixed "How to read this" paragraph,
the `claim-support` items (one per scored citation) and the matched words
under each `verbatim-run` are left out, and the findings list is an
excerpt:

```markdown
# Agenda: content/drafts/dt/survey.md

> **Review aid, not a gate.** This report is evidence for a human
> judgement, never a verdict. A driver may read it back; no draft is
> blocked by what it says. See SOUL.md, and docs/ARCHITECTURE.md's
> "Layer 4: the review layer".

- Draft: `content/drafts/dt/survey.md`
- Command: `python -m chitragupta.review agenda content/drafts/dt/survey.md --json`
- chitragupta 9.55.0

## Sources

- Citation provenance: read
- Verbatim scan: read
- Citation coverage: read
- Multi-source synthesis: read, no item class defined
- TikZ layout check: not run
- Uncited prose: read
- Quotation integrity: read
- Claim support: read
- Prose (style_check): read
- Dossier drift: read
- Recorded-but-uncited citekeys: read
- Accepted items: none recorded for this draft

## Summary

- 6 verbatim-run
- 2 prose
- 4 unsupported-claim
- 3 uncited-claim

## Findings

### verbatim-run

- `6bdcbebedc51` [unattended] (2. Fidelity is chosen, not maximised):
  13-word verbatim run citing `rasheed_dt_2020`
- `84cebc824e5b` [unattended] (2. Fidelity is chosen, not maximised):
  15-word skip-gram match citing `rasheed_dt_2020`, 6 matched
- `15443321c043` [unattended] (3. Keeping the twin in step): 9-word
  verbatim run citing `jones_characterising_2020`

### prose

- `5a8bf91ec244` [unattended] (4. Comparison of the surveyed
  approaches): chitragupta.DefectMarkers: `obviously` (1x)

### unsupported-claim

- `401e348db58b` [surfaced] (6. Gaps and what would close them):
  `[@tao_digital_2019]` scores no support found: `No study in this
  corpus measures the cost of a fidelity increase against the`
- `289df3c9be7c` [surfaced] (5. Validation, and why it is mostly
  absent): `[@grieves_origins_2017]` scores weak: `Most validation here
  compares model against model rather than against the asset`

### uncited-claim

- `a1971eb28d62` [surfaced] (1. What the field means by "digital twin"):
  `Practitioners routinely use the term for what this survey calls a
  shadow`
```

The `[surfaced]` items are the ones worth your time. In the excerpt
above, the `unsupported-claim` in the Gaps section is the survey's
weakest sentence and the `uncited-claim` is a real claim about practice
that no source in the corpus makes. Fix those by asking for a revision
(step 8).

The `[unattended]` ones can be handed off: ask to "work the review
agenda" and `agenda-reviser` repairs them one at a time, re-running the
gate and a baseline recheck after each, and logging every attempt
(refusals and reverts included) in `revisions.md`.

To see whether a round of edits helped, re-run against the previous
agenda:

```bash
chitragupta review agenda content/drafts/dt/survey.md \
    --baseline content/review/dt/survey.agenda.json
```

That is the one mode that re-runs the aids. It reports each finding as
`resolved`, `persisting`, `new` or `accepted`, with the objective count
before and after. A repair that fixes one thing and breaks another
therefore shows up as a flat count with a non-empty `new` list, and not
as success.

If you have considered a surfaced item and decided it stands, record
that instead of re-reading it every round:

```bash
chitragupta review agenda content/drafts/dt/survey.md --accept 401e348db58b
```

Only `claim-support`, `reader-correction`, `reader-wording`,
`uncited-claim`, `unsupported-claim` and `verbatim-run` may be accepted;
anything else is refused with exit code 2.

## 📝 Step 8: change something

**Never re-run the genre skill to make a change.** It would re-search the
whole corpus and write a different draft. Ask for a revision instead:

> Shorten section 3 and drop the two 2019 sources in favour of the newer
> ones.

That selects `draft-reviser`, which reads the dossier, edits only the
affected sections, and logs what it changed in `revisions.md`. It is
cheap, while re-running the genre skill is the most expensive mistake
available here ([TOKENS.md](TOKENS.md)).

After a hand edit of your own, re-stamp so later drift reports know what
they are comparing against:

```bash
chitragupta draft gate content/drafts/dt/survey.md
chitragupta draft dossier stamp content/drafts/dt/survey.md
```

If you later re-sync the corpus and want to know whether any draft now
cites something that left:

```bash
chitragupta draft dossier status --all
```

## 💾 Step 9: back it up

`content/drafts/` and `content/dossiers/` are gitignored on purpose,
because your writing is not this repository's to commit. Bundle them
yourself:

```bash
chitragupta draft dossier export dt/survey
```

That writes a `.tar.gz` holding the draft, its figures, its dossier and
its review reports. Add `--with-rendered` to include the PDFs. A second one
on the same day gets a new name, so it never replaces the first.

To name a version you may want back, take a snapshot, and back up that
version alone if you like:

```bash
chitragupta draft dossier snapshot content/drafts/dt/survey.md --label "sent to Ana"
chitragupta draft dossier export dt/survey --at "sent to Ana"
chitragupta draft dossier backups content/drafts/dt/survey.md   # the files you have
```

The version's file holds nothing written after it, but its authorship
record keeps words you wrote and deleted before it, and its dossier
quotes your sources. Do not send it to anyone as if it held only the
text ([MIGRATION.md](MIGRATION.md#one-version-alone)).

## 🚑 When something goes wrong

| What you see | What it means | What to do |
| --- | --- | --- |
| `No bib file at .../papers/bibliography.bib` | no bib export | export your library there and re-run `corpus sync` |
| The ledger has entries but 0 parsed | the bib has no PDF paths, or `pdftotext` is missing (`corpus sync` says which) | re-export with file paths attached, or install poppler, then `corpus sync` |
| The skill says the ledger is empty and refuses | no corpus yet | `chitragupta corpus sync` |
| `gate` says `FAIL` | a citekey is not in the corpus | correct it, or drop the claim; never add it by hand |
| `[missing-binary]` from `render` | no `pandoc`, or for pdf no LuaLaTeX or its fonts (`chitragupta doctor` says which) | install them; the `.md` draft is unaffected |
| The survey reads thin in one theme | the corpus is thin there | add papers to the bib, `corpus sync`, then ask `corpus-reviser` for a whole-corpus pass |
| You want a change and are tempted to re-run the skill | -- | ask for a revision instead; see step 8 |
