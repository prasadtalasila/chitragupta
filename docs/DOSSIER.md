# 🗂 The dossier

Status: **reference.**

This page is the format of a draft's dossier, for whoever reads one back:
most often `draft-reviser`, picking up a draft weeks later. What to *do*
with one (revising, re-grounding, dispatching a subagent, backing up) is
in [DRAFT-ITERATION.md](DRAFT-ITERATION.md).

A dossier is working state a machine reloads; a review report
([REVIEW.md](REVIEW.md)) is evidence you weigh.

One dossier per draft, mirroring the draft's own path at any depth, with
no registry:

```text
content/drafts/dt-for-engineers/survey.md
   -> content/dossiers/dt-for-engineers/survey/
```

`content/rendered/` mirrors the same path, which is how `dossier export
<topic> --with-rendered` finds the renders.

`dossier init` writes the first eight files below, and only the ones that
are missing. The rest appear when something needs them, and their absence
is not a defect.

| File | What it holds |
| --- | --- |
| `README.md` | what the directory is and how to back it up; for a person, parsed by nothing |
| `scope.md` | genre, stage, reader, dialect, the author's argument fields, what the draft covers and excludes, the arc, glossary, corpus fingerprint, draft fingerprint |
| `evidence.md` | each kept citekey, why it was kept, and its claim |
| `rejected.md` | candidates retrieved and turned down, with the reason |
| `sections.md` | section heading -> the citekeys cited under it |
| `steering.md` | what the user asked for in chat that the draft doesn't show |
| `revisions.md` | append-only log of what changed and why |
| `retrieval.md` | every retrieval call and the size of what it returned |
| `outline.md` | your own per-section brief, claim, declared queries or picks |
| `skeleton-settled.json` | your answers about a skeleton's possible rewordings, each `same` or `cut` under the id `dossier points` printed. Written by `dossier points --settle` ([the stage of a draft](#-the-stage-of-a-draft)) |
| `math.md` | ASCII in the draft -> the LaTeX it renders as, spans that are code, and what each symbol means |
| `paper.md` | a research paper's inputs: the software, venue, message, contributions and the evidence for each. Written by `init` for that genre only |
| `style.md` | the writing style learnt from example papers |
| `style-dismissed.md` | the style findings you dismissed: a table of `id`, `rule`, `match`, `sentence`, `reason`, `date` and `by`. Your row has no `by`, as in an earlier release; only an agent's has it, `agent`. Written by `draft style dismiss` and `restore` |
| `style-fixed.md` | the style fixes applied: a table of `id`, `rule`, `match`, `replacement` (empty where the fix removed the words), the `sentence` before the fix, `date` and `by`, which is `person` or `agent`. Written by `draft style fix` and by a Save in the webapp that carries one. [`draft preferences`](CLI.md#-chitragupta-draft-preferences) counts this table and the one above |
| `figure-conventions.md` | per section that gets a figure, what the source figures its kept evidence references share: components and names, flow, grouping, edges, notation, disagreements, what not to carry over. Its presence is the opt-in, written by `dossier init --figure-conventions`; `figure-drawer` writes its blocks ([FIGURE-DRAWER.md](FIGURE-DRAWER.md)) |
| `provenance.json` | for each section and citekey, why that source supports the claim. Written by `thesis-chapter-writer` and `deep-research` ([why it is separate](#-why-not-merge-the-provenance-json-into-the-rest-of-the-dossier)) |
| `authorship/` | who wrote each word, equation, code block and figure, for `review authorship`: a journal with one line a step and one file a person (`journal/<id>.jsonl`), and the labels and text it gives now (`labels.json`, `head.*`), which are written again when missing. Commands write it, never a person or an agent. The formats are in [AUTHORSHIP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTHORSHIP.md) |
| `feedback.json` | an agent's comments on the way to `review feedback`, which deletes the file as it reads it ([CLI.md](CLI.md#-chitragupta-review-feedback)). In no snapshot or export |
| `reader.json` | what an agent found reading as a card's reader, on the way to `review reader`, which deletes the file as it reads it ([CLI.md](CLI.md#-chitragupta-review-reader)). In no snapshot or export |
| `versions/` | numbered snapshots: the draft, both forms of its figures, and in a `dossier/` folder the dossier's top-level files, which `dossier rollback` writes back and `draft diff` ignores ([when each is taken](DRAFT-ITERATION.md#-snapshot-mark-revision-and-export-compared)) |
| `carries/` | one record per `draft carry` into this draft, which Undo reads ([CARRY-TEXT.md](CARRY-TEXT.md)) |

A snapshot copies only top-level files (never `feedback.json` or
`reader.json`), so it holds none of the three folders and a rollback does
not rewind them. `dossier export` bundles them all, less the files in
`authorship/` that belong to one machine (the open run, the lock and the
label caches), and `dossier restore` never unpacks those from any bundle.

Four dossiers written by real drafting runs are committed under
`docs/examples/sample-project/content/dossiers/dt-overview/`. The
survey's
[`evidence.md`](examples/sample-project/content/dossiers/dt-overview/survey/evidence.md)
and
[`rejected.md`](examples/sample-project/content/dossiers/dt-overview/survey/rejected.md)
show both halves of one judgement.

## 📁 Every file, one by one

### `README.md`: the label on the folder

**Written** once by `dossier init`; **read** by a person. Missing,
nothing breaks, and `init` writes it back.

### `scope.md`: the boundary

**Written** by `dossier init`, then by the genre skill as it settles the
draft with you: the reader, the dialect, what the draft covers and
deliberately excludes, any House style it commits to, the arc, and a
glossary. **Read** by every reviser before any edit, by `dossier status`,
the acronym checks, `draft style`, a book's `registry`, and `render`.

```markdown
# Scope

- genre: survey
- language: en-GB
- card: my-engineers
- corpus: 5 citekeys, digest `ded95cf5e89c`
- draft digest: `02a5914a9d6e`

## Reader

An engineer joining a digital-twin project who has read none of the corpus.

## Covers
## Does not cover
## Arc

**Opening.** Teams already mirror a physical asset in software.

**Challenge.** ...

**Action.** ...

**Resolution.** ...

## Glossary

- **Digital shadow (DS)** -- an automated flow from PT to DO, and a
  return flow that exists but is carried by a person.
```

The header's lines:

| Line | Holds |
| --- | --- |
| `genre:`, `draft:`, `created:` | written by `init` |
| `stage:` | where the draft is, from a planned skeleton to a revised draft ([below](#-the-stage-of-a-draft)); absent until `init --skeleton` or the first `stamp` |
| `language:` | a BCP-47 tag, so an en-GB draft stays en-GB through a later revision; `not settled` until someone chooses. `dossier set-language` writes it |
| `card:` | the [reader card](PROFILES.md#-write-a-draft-for-a-card) the draft is written for; absent for none. `dossier set-card` writes it, and no skill does |
| `corpus:` | the [corpus fingerprint](#-the-corpus-fingerprint) |
| `draft digest:` | the [draft fingerprint](#-the-draft-fingerprint-feature-roadmapmds-e3), written by `dossier stamp` |
| `collection:` | the Zotero collection every search is scoped to; absent or `(whole corpus)` means none |
| `style:`, `figure-conventions:` | present when the draft uses `style.md` or `figure-conventions.md` |
| `problem.condition:` to `objections:` | the argument fields, below |

Only a line above the first `##` is a setting. The exception is
`draft digest:`: a stamp adds it at the end of a file that has none.

A tutorial adds a `## Verified environment` section, what it was run on.

#### What the reader knows

Under `## Reader`, beside the description, a `###` part for each [reader
card](PROFILES.md) holds the words that this draft's reader knows. **Reader
knows this** writes them, or `review reader --knows`, and you may:

```markdown
## Reader

An engineering graduate, mechanical or electronics.

### ece-me

- broker
  > The report reads from a message broker.
- broker (in another sense)
  > The broker sold the shares.
```

- The heading is the card's file name, or `draft-reader` when the draft was
  read as its own reader.
- A word is one bullet. The sentences it was met in stand below it, each on a
  line with `>`. A word may stand without one.
- `(in another sense)` after a word says that the reader also knows it as those
  sentences use it. It counts for those sentences alone, and in no later
  chapter. The bullet without it is the usual sense.
- In a book the words count in the later chapters too ([what counts
  where](PROFILES.md#-what-the-reader-knows-and-where)).
- Any other line in a part is passed over, and the report says which.
- Taking off the last word takes the part off.

**The description of the reader** is the whole of `## Reader` without these
words and their sentences, so marking a word never makes a reading stale.
Text of yours in a card's part stays in the description; a part that holds
only words, or nothing, does not. A `###` heading of your own, such as
`### Background`, belongs to it with all the text under it. Under a name no
card has, such as `### goals`, that holds for bullets too, unless a sentence
with `>` stands below them. A skill that rewrites `## Reader` leaves the parts
as they are.

**The argument fields** are five bullets, shipped empty:
`problem.condition`, `problem.consequence`, `question`, `key_terms` and
`objections`. They are yours: no skill writes them, `agenda-reviser` may
not touch `scope.md` at all, and an empty or absent field skips the
checks that read it. `key_terms` is one term per indented sub-bullet, or
a comma list on one line; `objections` is one `- objection -> Section`
sub-bullet each (the section part is optional). `draft style` reports a
body section, Markdown or LaTeX, that uses none of the key terms
(`KeyTermsAbsent`).

Fill them before the drafting skill runs: run `dossier init` yourself,
fill the fields, then ask for the draft. The skill's own `dossier init`
leaves yours as written. (`dossier init --title ... --prepare FILE.json`
and the webapp's new-draft page fill them for you from what you give.)
`survey-writer`, `thesis-chapter-writer` and `deep-research` read them
first and skip each empty one: the opening frames the problem from
`problem.condition` and `problem.consequence`, the draft states
`question` before its objectives, and each objection is answered in the
section it names. A dossier with no such bullets reads as empty, and you
may type them into the header yourself.

**The arc** is the skill's: four labelled paragraphs, **Opening.**,
**Challenge.**, **Action.** and **Resolution.**, which those three skills
write at their outline step, directly before `## Glossary`, and build
from the argument fields where they are filled. The skill's reread checks
that the Opening, Challenge and Resolution alone carry the draft's key
points. Nothing parses it, and a digest has none.

**The glossary** is one bullet per term, `- **Term** -- definition`, with
a wrapped definition indented and a trailing abbreviation in brackets
belonging to the term. `registry check` reports and `registry build
--glossary` refuses any other shape: a colon instead of ` -- `, two terms
in one bullet, a definition that cites, or a symbol. A symbol and its
meaning live in `math.md`'s `## Symbols`, linked to its term as ``| `M_0`
| **Baseline** |``. A book prints the bullets as written ([the Glossary
and List of
Symbols](book/REGISTRIES.md#-the-glossary-and-the-list-of-symbols)), so a
drafting note belongs in `steering.md`. In a textbook chapter, `draft
style` finds the section where each term first appears and reports one
that closes with no Check yourself block (`SectionNoCheck`).

**May:** change the scope statement only when you agreed to it, and
keep the glossary in step with the prose. **May not:** edit the two
digest lines by hand; only `stamp` and a re-grounding pass rewrite them.
**Missing or stale:** a reviser cannot tell an omission from an
exclusion. A stale corpus line is what drift detection reads, so it is
never "refreshed" to silence `status`.

### `evidence.md`: what was kept, and why

One block per kept citekey, carrying `relevance:`, `claim:` and an
optional `quote:`; [the contract](#-evidencemds-claimquote-contract-a2)
says what each may be used for. Where two blocks share a citekey, the
**first** is the one every reader gets, and `check-evidence` reports the
rest.

### `rejected.md`: the candidates turned down, with the reason

**Written** by the genre skill and every reviser, one row per candidate
retrieved, read and turned down, and by **Reject** on a Coverage card
(`review coverage --reject`), whose row ends with a dated
`<!-- coverage-card -->` mark. **Read** by every later reviser and by a
re-grounding pass, which needs the reason and not only the citekey.

```markdown
| citekey | query that surfaced it | why rejected |
|---|---|---|
| `sample_std_interop_2021` | digital twin synchronisation staleness | surfaced for this query but says nothing about staleness; kept for the integration theme instead |
```

"Nothing better in the corpus" is worth revisiting when the corpus grows;
"a different field" is not. **May:** add rows; move a citekey to
`evidence.md` when a change genuinely reopens it, and say why in
`revisions.md`. **May not:** re-judge a listed candidate as though it
were new. **Missing:** the next revision re-reads the same papers to
reach the same judgement.

The citekey cell may list several keys and carry a note in brackets.
Every corpus key named anywhere in the cell counts as rejected, one
inside the bracket included: `key_a (dup of key_b)` rejects both, so keep
a note that names a different paper out of the cell. A `|` in the query
or the reason is written `\|`, and every reader shows it as `|`.

### `sections.md`: which citekeys are cited under which heading

Rebuilt from the draft; see
[derived, not maintained](#-sectionsmd-is-derived-not-maintained).

### `steering.md`: what you asked for that the prose cannot show

**Written** by the genre skill and every reviser: one dated entry per
instruction you gave in chat. **Read** by every reviser before it edits.

```markdown
- Keep it under 1,000 words -- this is a documentation sample.
- British English.
- Close with gaps, not a summary of summaries.
```

A drafting note moved out of something that prints it goes here too,
under a dated heading such as `## Moved from the glossary (2026-11-04)`.
**May:** append. **May not:** rewrite or drop an earlier entry because a
later revision went another way; add the new instruction instead.
**Missing:** a revision months later silently undoes a decision you made
deliberately, the commonest way a revised draft comes back subtly wrong.

### `revisions.md`: an append-only log of what changed and why

**Written** by every reviser, one entry per session, newest last, naming
what changed, which sections and why, including attempts that failed:
`agenda-reviser` logs every attempt, refusals and reverts included.
`dossier apply-renames` and a carry add their own entry, and so does a Save
in the webapp that holds rewrites you accepted. **Read** by the
next reviser, by you, and by `draft diff`, which needs the entry's shape
([Reviewing a revision](DRAFT-ITERATION.md#-reviewing-a-revision)).

```markdown
## 2026-09-02 -- first complete draft

Drafted from the five kept evidence blocks; all three declared queries
answered. Gate passed on first run.
```

A Save's entry has a line for each rewrite of selected words, with the
action or the instruction in your words and how the replaced sentence began:

```markdown
## 2026-12-23 -- 2 rewrites accepted in the webapp

Sections: 2. Keeping the twin true
- Tighten: "Comparing periodic pull, threshold push and event-driven sync…"
- Own instruction, "lead with the staleness result": "Trust is behavioural as much as it is…"
```

The `Sections:` line gives each title whole. `draft diff` looks for the
draft's own titles in it first, so a title may hold a comma. An accepted
Feedback comment adds no line. If the log cannot be written, the draft is
saved all the same.

**May:** append. **May not:** edit history. `dossier prune` and
`dossier sections --write` log nothing, so the step that runs one logs
it here. **Missing:** a repair tried and reverted is tried again.

### `retrieval.md`: every retrieval call, and the size of what came back

**Written** only by commands: `draft retrieve ... --log <draft>` appends
a row per call, and `dossier mark-revision` a `revision` marker row at
the start of each reviser pass. **Read** by `dossier status` (cost per
revision, whether the outline's declared queries ran), by a re-grounding
pass, by the Coverage cards, and by
`bench/bench_retrieval_live_logs.py`'s replay. The template's own comment
explains every column:

```text
date        2026-09-02
mode        search
query       anomaly detection state stream
asked       5
results     3
chars       1247
collection  (empty: corpus-wide)
origin      declared
expanded    what acronym expansion or spelling correction added
k1, b       the two BM25 settings the call ran with
section     the draft heading the call was run for
```

An older row that stops at an earlier column is read as empty after it.

The log **bounds re-grounding**: after the corpus moves, candidates come
from the queries recorded here, so that pass cannot invent a new search
and become a full re-draft. It records characters, not tokens: enough to
compare two runs, not to price a draft. **Missing or edited:**
re-grounding has nothing to bound it, and `status` cannot say whether the
outline was followed.

### `outline.md`: the human's own structure, declared instead of guessed

**Optional.** **Written** by you, after `dossier init --outline` (or
added later), before drafting; **read** by `dossier outline`, by the
genre skill, which drafts from it, and by `dossier status`. Each section
is a `##`-or-deeper heading (a level-1 line is the file's title) with at
least one of:

- `brief:`, steering that never appears in the draft;
- `claim:`, your own prose, one block or more, which the skill rewrites;
  a sentence that can't be grounded is reported instead of shipped;
- `queries:`, a list a genre skill runs verbatim instead of inventing
  sub-themes; a section with only these is written from what they find;
- `picks:`, passages you chose.

```markdown
## Failure modes of co-simulation

brief: Focus on timestep mismatch and solver divergence; skip
FMI-specific tooling.

queries:
- failure modes co-simulation
- timestep mismatch solver divergence
```

`dossier outline <draft>` prints the sections and `--check` only
validates them. **May:** a skill adds an `--origin extended` query when a
declared section came up thin. **May not:** a skill rewrites your
outline.

`retrieval.md`'s `origin` column (`declared`, `extended` or `reground`)
lets `dossier status` say whether the draft followed its outline. A
declared query whose every run returned nothing counts as run but not
answered, and is named separately:

```text
Outline: 2 declared queries run (1 with no evidence), 1 not, 0 extended, 0 regrounded.
  no evidence  Fault tolerance: 'fault injection digital twin'
  not run   Fault tolerance: 'co-simulation standards validation'
```

This is advisory, and **binary**: one attempt that returned results
counts as answered.

**The five words.** A skill treats each of them differently:

| | What it is | Written by | In the draft |
| --- | --- | --- | --- |
| Brief | An instruction about a section: what to cover, stress or leave out | you | Never. It is obeyed, not quoted |
| Claim | Something you want the section to say. It is not evidence | you | Reworded, and only with a source found for it |
| Query | Words to search the corpus with | you | Never. Only what it finds can be used |
| Pick | A passage you chose as evidence | you | As support for something the draft says, citing its paper |
| Point | One thing a [skeleton](#-the-stage-of-a-draft) says the draft will say, with what supports it. It is in the draft file, not here | the skill, then you | It becomes the prose |

The `claim:` of an `evidence.md` block is a different thing: what a
source establishes, in the drafter's words. No link from a claim to a
point or a sentence is recorded, so nothing in code can report a claim
the draft left out. The skills are told to check for one.

**A heading changed in one file only.** Queries and picks reach a section
by its heading. `dossier status` names each outline heading the draft
lacks, with the likeliest new one and the command that renames it:

```bash
python -m chitragupta.draft dossier rename-heading <draft> --from "<old>" --to "<new>" --apply
```

It changes that heading in `outline.md`, keeps everything under it, and
updates the `figures (<old>):` lines of `evidence.md`. `dossier drop-pick`
removes one pick. Each is a dry run without `--apply`, never writes the
draft, and asks a person each time an agent wants to apply it.

**Picks: passages you chose, filed under their section.** You pick one in
the webapp, with **Pick** beside a passage
([where](web/OUTLINE-AND-RETRIEVAL.md#-step-2-pick-passages-from-a-paper)),
or with `draft dossier pick --apply` (a passage's index and digest as
`draft paper` prints them), or several at once, with their query under
`queries:`, by [sending a query](web/QUERY.md#-step-4-send-it-to-a-draft).
Each is one line: a backticked citekey, its page or `?`, and the passage
verbatim, its line breaks folded to spaces.

```markdown
## Keeping the twin true

picks:
- `sample_dt_overview_2024`, p. 2: A digital twin is more than a simulation of an asset ...
```

The citekey is the ledger's and the span the parsed paper's own text,
never text the browser sends. A pick adds lines and never rewrites one:
under the section's `picks:`, or as a new `picks:` at the section's end,
or as a new `##` heading at the file's end when the outline lacks it; the
same pick again adds nothing, and a heading that occurs twice is
refused. A genre skill records each pick in `evidence.md` as a block
whose `quote:` is the span verbatim, and writes its `claim:` itself.
`dossier status` reports the picks, each one under a heading the draft
no longer has, and each picked citekey the ledger no longer holds; it
drops none.

**An outline from the draft's headings.** With no `outline.md`, a
person's first pick on a draft writes one first (an agent's pick there
is refused, and an agent's pick anywhere asks the person first): the
draft's title as the level-1 line and one heading per section,
References left out, with nothing declared. `draft dossier skeleton
<draft>` writes the same file, and so does **Start from the draft's
headings** under **Prepare › Outline** in the webapp. It refuses when
`outline.md` exists: an outline is never regenerated. It is a person's
command, always denied to the agent. It has nothing to do with a
[skeleton of points](#-the-stage-of-a-draft), which is a draft.

### `math.md`: how the draft's mathematics is set, and what each symbol means

**Optional.** A draft with no mathematics, or only inline `$…$`, has
none. **Written** by a genre skill that writes Markdown, when a draft
first has mapped mathematics, and kept in step by every reviser. **Read**
by `render` for every format that reaches pandoc (not `--format md`); by
`dossier status`, which reports a row the draft no longer uses; and by a
book's `registry`. It holds up to three tables: a mapping from the exact
ASCII span to its LaTeX, a one-column "Not mathematics" table of spans
that are code, and `## Symbols`. Their format and rules are in
[WRITING-STANDARDS.md](WRITING-STANDARDS.md) §12.

**May:** add, re-key or drop a row as the quantity is added, reworded or
cut. **May not:** borrow another unit's row; each unit's mathematics
resolves through its own mapping. **Missing or stale:** a draft and its
dossier are tied by **path alone**, and there is no `dossier rename`, so
moving a draft orphans its mapping; `render` refuses when a
`<!-- math -->` marker has no mapping, and lists rewording gaps and
orphans among its `[math]` warnings.

### `style.md`: the style learnt from example papers

**Optional.** Only a draft whose author named example papers has one.
**Written** by `dossier init --style-from` and re-measured by
`dossier style --from`, both of which write `## Measured` and the
`found-by: table` conflicts; the drafting skill writes `## Observed`
and the `found-by: skill` conflicts, from the per-paper notes in
`content/style/citekeys/<citekey>.md`. **Read** by the genre writers and
both revisers, which follow
[learnt-style.md](writing-standards/styles/learnt-style.md), and by
`draft style`, which checks a draft against it.

```markdown
# Style learnt from example papers

- source: collection "My SE papers" (5 papers)
- papers: <citekey>, <citekey>, ...
- measured-with: Vale 3.26.0, vendored detectors

## Measured

| feature | low | high | papers | values | repair |
| --- | --- | --- | --- | --- | --- |
| avg-sentence-words | 18.7 | 24.1 | 5 | 18.7, 19.2, 21.0, 22.8, 24.1 | guidance |
| we-per-paragraph-max | 2 | 4 | 5 | 2, 3, 3, 4, 4 | review |
| heading-case | sentence | sentence | 5 | sentence x5 | edit |

## Observed

- <a pattern, in the skill's words>
  seen-in: <citekey>, <citekey>

## Conflicts with the writing standards

- feature: avg-sentence-words
  standard: <the section that limits it>
  found-by: table
```

The source line names each collection, and counts the papers chosen
singly beside them. When both kinds were chosen, a `- chosen-singly:` line
names those papers. A paper chosen twice is in `papers` once.

The table has one row per feature, in the order `avg-sentence-words`,
`passive-share`, `longest-sentence-words`, `we-per-paragraph-max`,
`heading-case`. `low` and `high` are the smallest and largest value
among the papers; for `heading-case` both are the case when every
paper agrees. With fewer than three papers measured they are `-` and
the feature is neither aimed at nor checked. `repair` is fixed per
feature: `edit` for `heading-case`, `review` for
`we-per-paragraph-max`, `guidance` for the rest. `draft style` reports
only the `edit` and `review` features; the skill aims for a `guidance`
range and nothing checks it.

**May:** edit `low` and `high` to move a range; a re-measure reports
such an edit and leaves it. The skill edits `## Observed` and adds
`found-by: skill` conflicts, nothing else. **May not:** quote an
example paper. Each pattern under `## Observed` needs two or more papers
in `seen-in:`, and `dossier style --check` reports any 8-word run copied
from a listed paper. **The standards win:** a feature or pattern under
Conflicts is not aimed at, and no field overrules that. **Missing or
stale:** a `style.md` that no longer parses (a missing section, a wrapped
conflict line, a table row of the wrong shape) disables every profile
check, and `draft style` warns and names the line. A single bad value,
such as a `low` that is not a number, disables only that feature, with a
warning. `dossier style --check` still reads the rest of a file whose
conflict lines are wrong: it lists each line it cannot read, with its
number, and exits 1. `dossier style --from` refuses a file that does not parse,
because it keeps `## Observed`: fix the line it names, or delete
`style.md` and run it again.

`content/style/citekeys/<citekey>.md` is shared by every draft: a header
with a fingerprint of the paper's parsed text, then observations in the
skill's words, never measured numbers. `style-notes show` reports a note
`fresh`, `stale` (the paper was re-parsed) or `missing`.

## 🔑 Which tokens count as a citekey, and why the rule has two halves

A citekey is read out of a dossier from a backticked or `@`-prefixed
token. The default shape is a letter, then at least one `_`, `:` or `-`
followed by more alphanumerics, so `@noauthor_digital_nodate` is a
citekey and `@someone` and `@2` are not. The separator is required
because the set is also compared with the ledger the other way round,
where an invented token would be reported as a broken citation.

On its own that rule would hide `Doe2024`, the default style of several
reference managers, so such a paper could leave the corpus unreported. A
separator-free token therefore counts when it is in the ledger, or when
the dossier *declares* it by opening an `evidence.md` heading with it.
Only a declared key (in an `evidence.md` heading or a `sections.md` cell)
can be reported missing; a backticked word in prose never is. The one
exception is a key the last sync found stale: it is reported wherever the
draft or its dossier mentions it, before `--remove-stale` prunes its row.

## 💡 Why Markdown

A model and a person both read it, and a restored archive stays legible
without this code. The commands read a few fixed lines, headings and
tables, and one that does not parse after a hand edit mostly reads as
absent rather than as an error. A malformed dossier makes the next
revision less efficient, never a draft wrong, because the citation gate
still stands between any draft and you.

## 📖 `evidence.md`'s `claim:`/`quote:` contract (A2)

```markdown
## `sample_dt_sync_2023`

relevance: why this source bears on the sub-theme
claim: what the source establishes, in the drafter's own words
quote: an optional verbatim span, quotable-only
```

- **`relevance:`** says why this source bears on the sub-theme.
- **`claim:`** is required, and is **the only field a drafting step may
  write prose from.** Whoever judged the evidence writes it then, before
  any sentence of the draft exists. A claim written from memory, once the
  passage is off screen, cannot be a lightly edited copy of it.
- **`quote:`** is optional, verbatim, and usable in a draft **only**
  inside quotation marks with an attribution. One is captured only when a
  quotation is intended: when the evidence is judged, or later by a
  reviser when a person asks for that quotation, copied from the source
  and kept only if `review quotation` finds it. It may repeat, one line
  per passage, each checked and printed on its own. Write the span bare:
  a page locator at its end (`(p. 24)`) and quotation marks around the
  whole of it are stripped before anything reads it, since the page is
  found by locating the span.
- **`figures (<section>):`** is optional and may repeat, one line per
  section that kept the source. It lists, separated by semicolons, the
  cite strings of the source figures the kept passage references, copied
  from the `figures:` line `retrieve search` and `retrieve evidence`
  print (`- figures (2. Layers): Figure 3 of [@<citekey>], p.7`). No
  drafting step writes prose from it; `draft figures --draft <draft>
  --section "<heading>"` reads it.

`relevance:`, `claim:` and a legacy `support:` are read once: the first
counts, and `check-evidence` warns about the rest.

**In a verbatim digest** ([VERBATIM-DIGEST.md](VERBATIM-DIGEST.md)) the
body is copied runs, each with its citation. There a source's `quote:`
lines record the passages the digest leans on most, `review digest`
checks every other run where it stands, and `claim:` is drafted from only
for the drafter's own sentences.

**A `support:` field.** An older block may carry `support:` instead of
`claim:`/`quote:`, in practice a raw 600-character retrieval window.
It is **read but never written**, and nothing rewrites one. The two
readers treat a `support:`-only block differently, each on the safe side:

| | Reads it as... | Why |
| --- | --- | --- |
| A drafting or revising skill | `quote:` | unknown provenance is quotable-only, which *restricts* what the skill may do with it |
| The evidence sidecar (`chitragupta/core/draft/evidence_appendix.py`) | nothing at all | printing a raw retrieval window as an attributed quotation would publish it |

So the sidecar reads `quote:` and only `quote:`. It leaves `claim:` out
because that is the drafter's wording, and quoting it back would
attribute this project's prose to the source.

### 📖 The evidence sidecar, decided per genre

Four of the six drafting skills also render an **evidence sidecar**,
`content/rendered/<topic>/<name>.evidence.{md,pdf}`, listing each cited
source and the verbatim spans its dossier marked quotable
([CLI.md](CLI.md#-chitragupta-draft-evidence)):

| Skill | Emits one? | Why |
| --- | --- | --- |
| `deep-research` | **yes** | Showing its work is the product |
| `survey-writer` | **yes** | Citation-dense, and its reader is mapping a field |
| `thesis-chapter-writer` | **yes** | An examiner is the ideal reader, and a standalone sidecar is never `\input` into the thesis |
| `textbook-chapter-writer` | **yes, and usually empty** | Most chapters capture no `quote:`, and then nothing is written |
| `review-digest` | **no** | Every copied run is already cited source wording |
| `tutorial-writer` | **no** | It cites only in "Where to go next", and its reader needs the next command |

A sidecar is never committed (`.gitignore` excludes it), because it
carries verbatim wording from copyrighted sources.

**The self-check.** `draft dossier check-evidence <draft>` first names
any citekey carrying more than one block and any block that repeats
`relevance:`, `claim:` or `support:`. Then it compares each `claim:` with
each of its block's `quote:` lines, stemmed, and warns when the claim
reads like a quote with its words moved. It is advisory and prints no
score: [AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md)'s R3 rules out a
similarity number a drafting step could optimise against. `--score` shows
it to a person reading by hand.

## 💡 Why several files rather than one

A revision loads only what it needs. `scope.md` and `sections.md` are
small and almost always relevant; `rejected.md` is the largest and is
needed only when a change reopens a sub-theme.

## 🔄 `sections.md` is derived, not maintained

A heading owns a line range and a citekey is cited on a line, so the
table can be computed. Kept by hand it can be wrong, and then it hands
`draft-reviser` the wrong section for a citation.

```bash
python -m chitragupta.draft dossier sections content/drafts/<slug>.md --citekeys --write
```

This reads both citation syntaxes and skips fenced code and LaTeX
verbatim, so a `# Step 1` comment in a listing is not a heading. A key
cited above the first heading belongs to no section and is reported on
stderr. `deep-research` writes *planned* rows before the sections exist,
and Phase 7(e) replaces them with what the finished report cites.

## 💡 Why not merge the provenance JSON into the rest of the dossier

`provenance.json` answers a different question for a different reader:

| | `provenance.json` | the dossier's Markdown |
| --- | --- | --- |
| Holds | section -> citekey, and why that source supports that claim | reader, scope, glossary, kept evidence, **rejected candidates and why**, steering |
| Read by | a reviewer auditing one claim; no command reads it | `draft-reviser`, and a person months later |
| Lost if absent | an audit trail for a finished draft | the ability to revise without re-running the whole topic |

It sits inside the dossier so that two drafts named `survey.md` in
different topics do not share one.

## 📚 The corpus fingerprint

`scope.md` records how many parsed citekeys the ledger held when the
draft was written, plus a 12-character digest of that set. Only `parsed`
rows count, since an unparsed entry is not citable (a fingerprint
recorded before 6.160.0 counted every row, so it mismatches once):

```text
- corpus: 501 citekeys, digest `a1b2c3d4e5f6`
```

`dossier status` recomputes it. If it differs, the corpus has moved, and
the command names the citekeys that appear nowhere in the dossier, kept
or rejected. It opens the ledger read-only, with no write lock and no
migration, but waits out a writer's commit rather than report drift
against an empty corpus.

**Drift is not itself a reason to redraft.** A corpus that *grew* is a
reason to re-search only if the change being made touches a sub-theme the
new papers could bear on. A corpus that *lost* a paper the draft cites
leaves a broken citation, which is fixed whether or not anyone asked
([Drift across every
dossier](DRAFT-ITERATION.md#-drift-across-every-dossier)).

`init` writes the fingerprint. Only a
[re-grounding pass](DRAFT-ITERATION.md#-re-grounding-after-the-corpus-moves)
rewrites it, as the record that the draft was brought back into line with
that corpus.

## 🧭 The draft fingerprint (FEATURE-ROADMAP.md's E3)

The draft fingerprint stops a hand edit silently leaving `sections.md`,
`evidence.md` and `math.md` describing a document that no longer exists.
[USER-EDITS.md](USER-EDITS.md) covers handing an edited draft back.
`scope.md` carries a digest of the draft's text, `not recorded` before
the first stamp:

```text
- draft digest: `a1b2c3d4e5f6`
```

`init` does not write it, since a half-written draft would then read as
changed on its first real `status`. Each of the six genre skills, and
`skeleton-expander`, stamps at its finishing step, and `draft-reviser` and
`corpus-reviser` re-stamp after their own edits, always after `draft gate` passes:

```bash
python -m chitragupta.draft dossier stamp content/drafts/<path>
```

The stamp also sets the draft's [stage](#-the-stage-of-a-draft), and it
refuses a skeleton.

`agenda-reviser` may not touch `scope.md`, so its repairs leave the
fingerprint stale on purpose: `CHANGED since last stamp` then signals
that an automated pass touched the draft since a person last confirmed
it.

A changed digest only says *that* the draft moved, so only then does
`status`, with or without `--json`, check five classes:

| Class | What it means |
| --- | --- |
| a citekey cited in the draft with no `evidence.md` block | a hand-added citation, otherwise invisible to drift reporting, which reads the dossier |
| an `evidence.md` block whose citekey is no longer cited | the citation was removed by hand |
| a heading with no row in `sections.md` | the draft's own outline moved |
| a `sections.md` row with no matching heading | the same drift, read the other way |
| a `math.md` row appearing nowhere in the draft or its glossary | a revision reworded or deleted its equation (`render` warns of the same orphan) |

`draft-reviser` offers each finding to you one at a time and acts only on
what you agree to. It never applies a repair unasked, and never blocks the
revision on one going unanswered. A digest never stamped is not drift to
follow up.

The digest is the first 12 characters of a sha256 of the text.

### 🧹 The second row has a command, and a second reader

An uncited `evidence.md` block is removed by a command, not by hand:

```bash
python -m chitragupta.draft dossier prune content/drafts/<slug>.md              # dry run
python -m chitragupta.draft dossier prune content/drafts/<slug>.md --apply
python -m chitragupta.draft dossier prune content/drafts/<slug>.md --citekey sample_dt_factory_2022 --apply
```

It is a dry run by default because it cannot tell a citation you cut from
a candidate transcribed and never cited, and the two want opposite
repairs. It touches `evidence.md` only, never `rejected.md`, and refuses
a citekey with two blocks, one still cited, or one recorded only in
`sections.md`.

A never-stamped dossier gets none of the five classes. `review agenda`
reports the same state **ungated**, as a surfaced `recorded-but-uncited`
item, over `sections.md` as well as `evidence.md`. `status` keeps its
gate because, unconditional, these classes fire on almost any real
dossier, and nobody would read them.

### 🔁 The fingerprint as a retrieval trigger (FEATURE-ROADMAP.md's E4)

A section you edited by hand can drive one extra retrieval round, its
prose standing in for the model's draft in ITER-RETGEN (Shao et al.,
*Findings of EMNLP 2023*,
[RAG.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/RAG.md)).
`draft-reviser` offers this once the staleness findings are settled,
never unasked, and only for a section `outline.md` declares a query for.

```bash
python -m chitragupta.draft retrieve search "<query>" \
    --y-prev "<section's current prose>" --origin reground --log <draft>
```

Exactly two rounds: round 1 is the plain query, round 2 adds the prose
(at most 1500 characters, cut on a word boundary), and the results are
merged by citekey and capped back to `--k`. The prose never becomes draft
content, an `evidence.md` block, or anything persisted.

## 🦴 The stage of a draft

You can ask for a **skeleton** before the prose of a survey, a textbook
chapter or a thesis chapter: the draft file holds the points, you cut and
reorder them, and the full draft is written from what is left
([GENRE.md](GENRE.md#-a-skeleton-first)). The `- stage:` line in
`scope.md` says where the draft is:

| Value | Meaning | Set by |
| --- | --- | --- |
| `skeleton-planned` | A skeleton was asked for and is not written yet | `dossier init --skeleton` |
| `skeleton` | The points are ready for you | `dossier stage <draft> skeleton` |
| `expanding` | Your edits are recorded, and the prose is being written | `dossier stage <draft> expanding` |
| `draft` | A finished draft, written in one go or from a skeleton | `dossier stamp` |
| `revised` | A reviser has finished a pass on it (`retrieval.md` holds a revision marker) | `dossier stamp` |

A dossier with no line works as before. It gets one at its next stamp.
The stage only moves forward. The way back is `dossier rollback` to a
`skeleton` or `skeleton-edited` snapshot, which restores the line too. A
draft that holds prose cannot become a skeleton. Your own edits do not
change the stage; `status` reports those as `CHANGED since last stamp`.

At the first three stages, `draft unit accept` refuses the draft for a
book, and `draft render` says that the draft is not finished while any
point is left to write.
There `dossier stamp` refuses a draft that holds only a title and headings,
or any skeleton marker but `**Your result:**`, and names the lines. Once
neither is so, it records `draft`: if you write the prose yourself instead
of the points, stamp it and carry on.

### What a skeleton looks like

```markdown
## Keeping the twin true

**Point:** Event-driven updates cost less than polling.
They cut transmitted volume by 71 percent against one-second polling [@sample_dt_sync_2023].

**Gap:** No paper costs the fidelity it asks for.
```

- A **point** opens with `**Point:**`, and a supporting sentence with its
  citekeys follows on the next line. It stands on its sources alone: each
  key it cites needs an `evidence.md` block. `(uncited)` ends a sentence
  with no source, which a survey may not use.
- **One-line entries** use the same shape: `**Figure idea:**`,
  `**Table idea:**`, `**Worked example:**`, `**Exercise:**`, `**Gap:**`
  and `**Your result:**`. The last marks where a thesis author's own
  result belongs, and no agent fills it in.
- `**Serves:**` names the objective a textbook section is for.
- `**Not grounded:**` is an outline claim with no source, and
  `**Unused pick:**` a pick that supports no point. Delete the line, or
  turn it into a point. The expansion writes up neither.
- In a thesis chapter's `.tex` file the marker is `\textbf{Point:}`.
- A blank line separates entries. Apart from headings and a textbook
  chapter's Before You Start, nothing else belongs in the file. A marker
  typed another way, such as `- **Point:**` or an indented one, is listed
  for you to correct, not taken for a cut.

To cut an entry, delete its paragraph. To reorder, move it. To add a
point, write one, with or without a source.

### The two snapshots

`dossier points` compares your edited file with what the skill wrote, and
the expansion overwrites that file. So each version is kept as a snapshot,
with its dossier:

| Snapshot | Holds | Taken by |
| --- | --- | --- |
| `skeleton` | The points as the skill wrote them | `dossier stage <draft> skeleton` |
| `skeleton-edited` | The points as you left them | `dossier stage <draft> expanding`, before it asks or records anything, or the webapp's **Expand to a full draft** |

A label already taken gets a number, such as `skeleton-edited-2`. A
snapshot you take yourself is never used for the comparison, whatever you
call it. What you change in the file after `expanding` is neither compared
nor saved again.

`stage expanding` also appends what you cut to `steering.md`, under a
dated heading, so that no later session writes it again:

```markdown
## Cut from the skeleton (2026-12-24)

- Point under Keeping the twin true: Every twin should be real time. (cited sample_dt_overview_2024)
```

It does not go in `rejected.md`, which turns down a *paper*. Here only a
point was dropped. If you put the point back and expand again, its line is
taken out.

When an old point is gone and a new one may be its rewording, in the same
section or like it in another, the command does not guess. It keeps your
version as the snapshot, changes nothing else, lists the pairs and exits 1
until each is settled ([CLI.md](CLI.md#-a-skeleton-of-points-first)). The
answers are kept in `skeleton-settled.json`:

```json
{
  "43b6677e": "cut",
  "bbba14ad": "same"
}
```

**Not measured:** how reliably an agent follows this. No benchmark was run
of whether it stops at the skeleton, reports every ungrounded claim, or
keeps every point when it expands.

## 🧹 Keeping a dossier in step (`dossier upkeep`)

`draft dossier upkeep <draft>` says in one sentence each whether there is
anything to do for five jobs, and writes nothing. The webapp's **Dossier ›
Upkeep** shows the same list.

| Job | What it looks for | What does it |
| --- | --- | --- |
| `corpus` | papers the draft relies on that have left the corpus, and new ones its searches find | you, or `draft-reviser` |
| `renames` | citekeys a sync recorded as renamed | `dossier apply-renames` |
| `unused` | `evidence.md` blocks for papers the draft does not cite | `dossier prune --apply` |
| `wording` | a claim that reads like its own quote, and a block or field that is never read | you |
| `acronyms` | acronyms the draft defines and your acronyms file lacks | `dossier acronyms-suggest --apply` |

## ✅ The draft's steps (`dossier status --steps`)

`draft dossier status <draft> --steps` prints the genre's steps as a
checklist: six stages (scope, evidence, outline, draft, check, output),
each task under its stage with the commands it runs and why it is marked
as it is. The webapp's step menu reads the same payload.

Each genre has one task per thing its skill numbers. A task is:

| State | When |
| --- | --- |
| `done` | a file says so: `scope.md` is present, `evidence.md` holds a block, the gate passes, the stamp matches the draft |
| `pending` | the file that would say so is absent or says otherwise |
| `not_used` | an optional input is absent: no `outline.md`, no filed agenda |
| `unrecorded` | nothing on disk records it (a critique, a reread, a prose check that only prints); it never holds a stage back |
| `unknown` | its source refused, such as the gate with no ledger |

Scope's `reader` task is done when `scope.md` names the reader and what
the draft covers. Outline's `covered` task is done when the draft has a
heading for each `outline.md` section (exact title match), beside the
declared queries having run; an `outline.md` that is empty or declares no
section leaves both `not_used`. Draft's `map` task is done when
`sections.md` has a row for every heading and a heading for every row,
read against the draft whether or not it was stamped; a References
heading added after the map needs no row. The check stage counts the
filed agenda's items, which it reads from `content/review/`, and its
`agenda` task is pending when the draft changed after the agenda was
filed. Output's `references` task is done for a heading titled
References, Bibliography or Works cited, numbered or not, the titles the
gate and the renderer read as one.

The [stage of a draft](#-the-stage-of-a-draft) is a different thing, and
the checklist opens with it. While it is `skeleton-planned`, `skeleton` or
`expanding`, the tasks of writing the sections, the references, the render
and the stamp are `pending`, whatever is on disk.

A stage of the checklist is `not_used` when it holds nothing but `not_used` and
`unrecorded` tasks, and `done` when every task is `done`, `not_used` or
`unrecorded`. The first other stage is `current` and the rest `pending`.

The scope, outline and evidence stages also report `filled`: true when a
person has set a scope field, when an outline section declares a brief, a
claim, queries or picks, or when a section has a pick. A `filled` stage
that is not `done` prints as `[/] N. Label, <state>, filled in, not run
yet`, and the webapp marks it ◐ (✓ done, ○ otherwise), which tells a
prepared draft from an empty one.

`--steps` with `--all` is refused. A `research-paper`, which has no
writer skill, or a `scope.md` with no genre line prints the reason
instead of the stages.

## 🤝 Sharing a draft with a co-author

The dossier holds who wrote each word, so share it together with the
draft: in one git repository, or with `dossier export` and
`dossier restore`. Each person then has their own row in
`review authorship`.

1. **Set your name first**, each in your own `config.toml`. Words recorded
   earlier stay under `person`.

   ```toml
   [author]
   id = "ana"
   ```

2. **Take a snapshot before you share**, unless you wrote in the webapp:
   `chitragupta draft dossier snapshot <draft> --label "to ben"`. Text
   typed in another editor is otherwise credited to whoever records next.
   `dossier export` records such text itself, for a draft that already has
   a record.
3. **Merge the draft as you would any text.** Only the draft can conflict,
   not its `authorship/` folder. The next Save, snapshot or agent run
   records the merge, and every word keeps its author.
4. **Declare text that arrives any other way**, such as a paragraph by
   email. Take a snapshot, so that your own changes are recorded, then paste
   the text in an editor other than the webapp's and declare it at once:

   ```bash
   chitragupta draft dossier declare-author <draft> --author ben --unrecorded
   ```

   A Save in the webapp, a snapshot, an agent run, a rollback, a carry or
   an export records the text as yours, and it can then not be declared.

Use the same chitragupta version. A repository that already tracks the
folder's machine-only files should stop once:

```bash
git rm --cached -r --ignore-unmatch \
  ':(glob)**/authorship/labels.json' ':(glob)**/authorship/head.*' \
  ':(glob)**/authorship/open.json' ':(glob)**/authorship/.lock'
```

The merge rules are in
[AUTHORSHIP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTHORSHIP.md).

## 🔎 Questions across every dossier (`dossier discover`)

`draft dossier discover` reads every dossier at once, for a question that
spans drafts. It writes nothing under any flag, takes no lock, and prints
`--json` for the
[`dossier-explorer`](https://github.com/prasadtalasila/chitragupta/blob/main/.claude/skills/dossier-explorer/SKILL.md)
skill. A pair is one paper in one draft. Filters combine, and a blank
filter means all:

| Filter | Flag | Keeps |
| --- | --- | --- |
| Paper | `--paper VALUE` (a citekey, or title words) or `--title WORDS` | the pairs of that paper |
| Draft | `--draft PATH` (any part of the dossier path) | the pairs of that draft |
| Topic | `--topic LABEL` | the pairs of the topic's member papers |
| Verdict | `--verdict kept`, `rejected`, `cited` or `contested` | pairs a dossier kept, rejected, or a draft cites; `contested` keeps papers kept in one chosen pair and rejected in another |
| Text | a text query | pairs with a dossier row whose claim, reason, query or passage matches |

`--group-by` picks the rows:

| `--group-by` | Rows | `view` |
| --- | --- | --- |
| `paper` | one per paper and draft, with its judgements and the sections that cite it | `paper` |
| `draft` | each key a draft judged or cites, with its verdicts | `draft` |
| `topic` | every topic label, with how many members are used (kept or cited), rejected and unused | `topics`, or `topic` (each member paper) under `--topic` |

With no `--group-by`, a draft alone gives the draft rows, a topic alone
the topic rows, a text query alone the matching dossier rows (`find`),
and anything else the paper rows. `--contested` and `--topics` are
shortcuts for `--verdict contested` and `--group-by topic`.

In the topic layouts, a paper picks which topics are listed and a draft
or a text query narrows the counts, but neither a paper nor a verdict
narrows them: a member counts as unused only when no chosen draft kept,
rejected or cited it. A verdict given with them is noted as not applied
to the counts.

A paper no dossier or draft mentions is refused as not found; title words
or a path that match more than one paper or draft are refused with the
matches. Filters that narrow a known paper, or all of them, to nothing
give no rows, a zero `summary` and a note. `--title` cannot join
`--paper`, and the shortcuts cannot join a conflicting `--verdict` or
`--group-by`.

The payload echoes the question as `filters` and `group_by`, and counts
the whole answer in `summary` before any cut: `drafts`, `papers`,
`kept`, `rejected`, `cited` (pairs) and `citations` (citing paragraphs).
A judgement carries the `file` and `line` of its evidence block or
rejected row, and a citation the `line` its paragraph starts on, which is
not always the line holding the key. A row's `path` is the draft file,
`null` when that file is missing.

A key that left the corpus is shown with `in_ledger: false`, never
dropped. What a dossier could not give (a block with no `claim:`, a
dossier whose draft is gone) is listed under `gaps` and counted on a
final `unparsed: N gaps` line; read it before trusting an answer. The
text prints only the gaps of the drafts in its answer, `--json` all.

`--limit`, 20 by default, bounds every layout but the topic ones; `total`
is the number of rows before it, and `truncated` says when a list was
cut, which the text prints as `showing N of TOTAL`. Long text is cut to
240 characters:

- a citation's `text`, the citing paragraph, in every layout, with no
  mark that it was cut;
- ending in `…`, `relevance`, `claim` and `reason` in the contested view,
  each `reasons` entry in the draft rows, and `body` in a text query.

The paper rows give judgements whole, so `--paper KEY` without `--verdict
contested` shows every claim in full.

`--topic` and `--topics` join the topic sets in `content/topic_set.json`
to the dossiers. The dependency runs one way: `corpus discover` never
reads a dossier
([TOPIC-DISCOVERY.md](TOPIC-DISCOVERY.md#-the-reader-corpus-discover)).
A topic's membership says what the corpus holds, and kept or rejected
says what a writer decided; the verb shows both and never folds them into
one score.

The webapp shows the answers in Corpus › Papers › Usage, in the reader's
**Usage** tab and in a Drafts column of Topics › Table
([EXPLORE.md](web/EXPLORE.md#-where-the-drafts-used-a-paper)).

### Why nothing is stored

Each call parses every dossier and draft into an in-memory SQLite database,
answers, and discards it. A stored index would add a rebuild step, a lock and
a way to go stale, to save time the parse does not cost. On the owner's
project (23 dossiers, 137 topics), measured on 2026-12-10 as the CLI's wall
time over three runs, `--topics` took 0.62 to 0.67 s, `--paper` 0.62 s and
`--contested` 0.61 to 0.62 s. About 0.18 s of each is interpreter start and
import, which a webapp call does not pay. An index would be worth revisiting
at 1 s.
