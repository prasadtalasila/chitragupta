# 🎭 Genres

Status: **reference.**

Which skill to ask for, and why a skill refused something. You do not
invoke a skill by name: asking for the thing in ordinary words ("write a
survey section on X", "draft a thesis chapter on Y") selects it. In the
webapp, a **Start a draft** card on the Home screen picks the genre
([web/QUICKSTART.md](web/QUICKSTART.md)).

A project has eighteen skills: six write a new draft in one go, two write
it as a skeleton first and then expand it, three change an existing one,
one assembles a book from units the others wrote, and one draws the
figures the others hand it. The last five draft nothing:
`ai-images` makes a picture from a prompt, `dossier-explorer` answers
questions from the dossiers, `section-feedback` comments on one
section of a draft or suggests new words for one passage,
`reader-card-writer` writes a card that says who the reader is, and
`reader-read-through` has a separate agent read a draft as that reader.

Each genre has a start-to-finish tutorial with every command from
`dossier init` to a gated, rendered draft, and an example outline:
[survey](WRITE-A-SURVEY.md),
[thesis chapter](WRITE-A-THESIS-CHAPTER.md),
[textbook chapter](WRITE-A-TEXTBOOK-CHAPTER.md),
[tutorial](WRITE-A-TUTORIAL.md),
[deep-research report](WRITE-A-DEEP-RESEARCH-REPORT.md),
[verbatim digest](VERBATIM-DIGEST.md) and [book](WRITE-A-BOOK.md).

## ⚖ Picking one

**Does the draft already exist in `content/drafts/`?** Then the answer is
`draft-reviser`, whatever the genre; never re-run the skill that wrote
it. When you want the whole corpus re-searched and have said so, that is
`corpus-reviser`. To repair the review agenda's findings ("work the
review agenda"), it is `agenda-reviser`.

**Otherwise: what is the reader doing while they read?**

| The reader is... | Genre | Skill |
| --- | --- | --- |
| entering a field and needs the map of it, and the gaps | organising literature | `survey-writer` |
| an examiner, reading adversarially for the claim that outruns its evidence | arguing toward a research question | `thesis-chapter-writer` |
| a student, studying the topic (reading, not typing) | explaining with worked examples | `textbook-chapter-writer` |
| a learner at a keyboard, following you to a working result | a hands-on lesson | `tutorial-writer` |
| someone who needs several perspectives on the topic reconciled, and where the corpus disagrees with itself | multi-perspective research report | `deep-research` |
| someone studying privately, who wants the papers' own words with a citation on every run | verbatim digest | `review-digest` |

**Want to settle the points before any prose exists?** For a survey, a
thesis chapter or a textbook chapter, ask for a skeleton
([below](#-a-skeleton-first)).

The pair that gets confused is the teaching pair. If the request is
"write something teaching X", ask *will the reader be reading this, or
doing it?* They have opposite rules about explanation, so a wrong guess
produces a document that fails at both.

## 🔭 At a glance

| | Output | Citation density | Subagents | Cost |
| --- | --- | --- | --- | --- |
| `survey-writer` | `content/drafts/<slug>.md` | every claim | one per sub-theme on a broad topic, otherwise none | one run |
| `thesis-chapter-writer` | `content/drafts/<slug>.tex` fragment | every claim | none | one run |
| `textbook-chapter-writer` | `content/drafts/<slug>.md` | sparse: background only | none | one run |
| `tutorial-writer` | `content/drafts/<slug>.md` | closing section only | none | one run, plus running the lesson |
| `deep-research` | `content/drafts/deep-research-<slug>.md` | every claim | 6 interviewers, N writers, 4 reviewers | heaviest by design |
| `review-digest` | `content/drafts/<topic>/<name>.md`, a survey whose body is the sources' own words | every copied run | none | one run, plus `review digest` |
| `skeleton-writer` | `content/drafts/<slug>.md` or `.tex`, holding points and no prose | as its genre's | none | retrieval and scoring in full, without the prose |
| `skeleton-expander` | the full draft, in place of the edited skeleton | as its genre's | none | a second run, which writes the prose |
| `draft-reviser` | edits an existing draft in place | inherits the draft's | none | cheapest path there is |
| `corpus-reviser` | edits an existing draft in place | inherits the draft's | none | a full retrieval pass, by request only |
| `agenda-reviser` | edits an existing draft in place | inherits the draft's | none | one agenda run, then one edit per unattended item |
| `book-assembler` | `content/rendered/<book>/book.tex` | writes none of its own | none | one composition pass over accepted units |
| `figure-drawer` | one `figures/<name>.tex` + `.txt` pair beside a draft | none: no citekey in a figure file | none | one figure, compiled and reviewed |

All six drafting skills, and `skeleton-writer`, also write
`content/dossiers/<draft path minus suffix>/`; `deep-research` and
`thesis-chapter-writer` additionally write a machine-readable
`provenance.json` there, as `skeleton-expander` does for a thesis
chapter.
[TOKENS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOKENS.md)
has what a run costs. Nothing under `content/` is tracked by git; see
[DRAFT-ITERATION.md](DRAFT-ITERATION.md#-backup-and-restore) for backing
up a draft and its dossier.

## ✍ The six drafting genres

Four of the six have a committed, gate-passed sample under a thousand
words, drafted by the real pipeline over the five-paper sample corpus:
[`survey.md`](examples/sample-project/content/drafts/dt-overview/survey.md),
[`staleness-tutorial.md`](examples/sample-project/content/drafts/dt-overview/staleness-tutorial.md),
[`staleness-chapter.md`](examples/sample-project/content/drafts/dt-overview/staleness-chapter.md)
(textbook chapter) and
[`trust-chapter.tex`](examples/sample-project/content/drafts/dt-overview/trust-chapter.tex)
(thesis chapter fragment). Read them as samples of *shape*: the
sources are synthetic.

### 📚 `survey-writer`

A topic-clustered literature survey, background section, related-work
section or "state of the art". It retrieves across two to four
sub-themes, judges every candidate, clusters what survives by theme, and
closes with a comparison table and a gap analysis.

Its job is to organise a field and locate the gaps. It fails by drifting
into a textbook chapter (teaching, when the reader needs the map) or into
an argument (defending one approach). Alternatives are the deliverable,
so they are never collapsed for a cleaner narrative.

### 🎓 `thesis-chapter-writer`

A chapter tied to a specific research question, written for an examiner
reading adversarially. Unlike a survey it takes a position, but every
step of the argument traces to something cited, and it states its
limitations. The argument has to be visible in the section structure: a
chapter that only summarises papers in sequence is a survey with a
chapter heading.

The output is a standalone `.tex` fragment using `\citep`/`\citet`, with
no preamble, meant to be `\input` by your own thesis, plus `.md` and
`.pdf` previews when pandoc and LuaLaTeX are present.

### 📘 `textbook-chapter-writer`

An undergraduate chapter: learning objectives, motivation, worked
examples, exercises. It is the least citation-dense of the six: the
corpus is cited for motivation and background, and the gate still applies
to whatever it cites.

Its discipline is the **curse of knowledge**: the danger is the step that
feels too obvious to state. Terms are defined once at first use, and a
concrete instance comes before the general rule.

### 🛠 `tutorial-writer`

A lesson a learner follows at a keyboard to a working result they can see
([its writing rules](writing-standards/genres/tutorial.md)). Its rule:
**a tutorial that doesn't work is worse than no tutorial**, because a
learner who gets an error concludes that they are the problem.

So the lesson follows one path with no branches, uses a concrete value
wherever a placeholder might go, says what the learner should see after
every step that produces output, and is run end to end before it is
presented. Citations appear only in a closing "Where to go next" section.

### 🔬 `deep-research`

Seven phases and a dozen subagents: perspective discovery, parallel
grounded interviews, contradiction mapping, outline, parallel cited
section writing, synthesis briefing, and a peer-review panel. It adapts
`hadufer/claude-storm`'s implementation of Stanford OVAL's STORM method
to cite only real citekeys from this project's corpus. It alone produces
a **contradiction map** (both sides by citekey), a named blind spot,
findings ranked by corpus support, and a scorecard from four reviewers,
one adversarial.

You choose the depth, `quick`, `standard` (the default) or `deep` ([what
each
runs](WRITE-A-DEEP-RESEARCH-REPORT.md#-step-1-the-question-the-reader-the-depth)).
It is the heaviest skill here and says so before it starts; for a
single-pass survey it points you to `survey-writer`.

### 📋 `review-digest`

A survey written in the sources' words: a survey's reader, scope, theme
sections, comparison table and gap analysis, with a body copied exactly
from parsed PDFs, each copied run closed by its citation, equations
typeset, and the drafter's own sentences few. Its reader is you,
studying. It is never a deliverable and never a source for any other
draft.

It runs `survey-writer`'s workflow, with `chitragupta review digest`,
which reports every sentence no source backs, in place of the verbatim
scan and the critique loop. Never run `agenda-reviser` on a digest.
[VERBATIM-DIGEST.md](VERBATIM-DIGEST.md) has the rest.

## 🦴 A skeleton first

A genre skill goes from retrieval straight to finished prose, so you
find out which points were not worth making only once they are written
out. A **skeleton** stops before the prose. Each paragraph is one point
and one supporting sentence, with its citekeys. You cut and reorder the
points in any editor, or [in the
webapp](web/WRITING-A-DRAFT.md#-if-you-asked-for-a-skeleton-first), then
ask for the full draft. It is a stop for your
review and is not meant to save tokens: retrieval runs in full, and the
expansion is a second session.

It works for a survey, a thesis chapter and a textbook chapter. The other
genres have none, and `init --skeleton` refuses them.

| Step | Ask for | Skill | What it leaves |
| --- | --- | --- | --- |
| 1 | "write a survey skeleton on X" | `skeleton-writer` | the points, at stage `skeleton`; it then stops |
| 2 | nothing: cut, move, reword and add points yourself | none | your version of the file |
| 3 | "expand the skeleton" | `skeleton-expander` | the full draft, gated, rendered and stamped |

- **Your order and your cuts are the plan.** The expander is told to keep
  the order you left, even where it differs from `outline.md`, never to
  write a point you cut, and to name in its report any other point it left
  out. The cuts are recorded in `steering.md`.
- **Your version is kept.** The expansion overwrites the file, so its first
  command saves what you left as the `skeleton-edited` snapshot, before it
  asks you anything.
- **You are asked once** about what the command cannot settle: a new point
  that may be an old one reworded, and a paragraph that is no entry.
- **You can change your mind.** Write the prose yourself instead, and
  `dossier stamp` records it as a draft once no marker is left.
- **A point needs a source**, except where the genre lets it stay
  `(uncited)`. A claim from your outline with none becomes a
  `**Not grounded:**` line, for you to delete or turn into a point.
- **`**Your result:**` lines stay** in a thesis chapter for you to fill in.

Asking for a survey or a chapter in the ordinary way still gives the full
draft in one run. The format, the stages and the snapshots are in
[DOSSIER.md](DOSSIER.md#-the-stage-of-a-draft), and the commands in
[CLI.md](CLI.md#-a-skeleton-of-points-first).

**Not measured.** The two skills were not benchmarked, on any harness. How
reliably an agent stops at the skeleton, reports every claim it could not
ground, or keeps every point is not known, so read what it reports. No
command can check that an outline's claim was covered: no link between a
claim and a point is recorded.

## ✏ Revising: `draft-reviser`

`draft-reviser` changes a draft one of the six, or the expander, already
wrote, including in a session that has never seen it. It reads the
dossier instead of the corpus: `scope.md` and `steering.md` bound the
change, `sections.md` maps it onto line ranges, and `rejected.md` is
consulted before any new retrieval. A request that contradicts the
recorded scope is a scope change, and the skill says so. A draft with no
dossier gets one, with `evidence.md` left empty rather than invented.

It also re-grounds a draft when `dossier status --all` reports that a
sync removed a cited paper, repairing only the sections that carry the
broken citations
([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-re-grounding-after-the-corpus-moves)).

## 🔁 Revising widely: `corpus-reviser`

`corpus-reviser` re-searches every sub-theme the dossier records and
reads the whole draft. It is a separate skill so that the choice is
yours: `draft-reviser` contains no instructions for a wide search, so it
cannot drift into one.

It runs when you ask for a whole-corpus pass in as many words, when an
agreed scope change has invalidated the recorded queries, or when the
draft is re-targeted at a different reader. When unclear, the skills pick
`draft-reviser` and say so. It states the cost before its first search,
honours `rejected.md`, and edits section by section. Neither reviser ever
re-runs the genre skill, which would discard the dossier's state.

## 🩹 Working the agenda: `agenda-reviser`

`agenda-reviser` takes one worklist: `chitragupta review agenda <draft>`,
every review aid's report merged and ranked. Each item's own `unattended`
field says whether the skill may act without asking. Three classes can
qualify: `verbatim-run` at severity `short`, `prose` (where the rule
marks it editable), and `missing-citekey`. A `long` run stops and asks
whether to paraphrase or quote, a choice that is yours. Finishing the
list is not a clean bill of health; see [PLAGIARISM.md](PLAGIARISM.md).

Every repair must pass `chitragupta draft gate` and the
`chitragupta review agenda --baseline` recheck, with the finding gone and
no objective finding added. Two attempts per finding, one pass per
invocation, every attempt logged in `revisions.md`. Only a person starts
it, and a finding it cannot repair is escalated.

## 📕 Assembling a book

`book-assembler` writes no prose. It runs `chitragupta draft book
assemble`, which composes accepted, gate-passed units into one LaTeX book
from the signed outline and the acceptance records, and sends each
finding to whoever owns it: a missing, unaccepted or stale unit goes back
to the genre skill or `draft-reviser`. It stops at the book track's
second human sign-off, without declaring the book finished.
[WRITE-A-BOOK.md](WRITE-A-BOOK.md) describes the track.

## 🖍 Drawing a figure: `figure-drawer`

`figure-drawer` owns *how* a figure is drawn, never *whether* a draft
gets one, and never presents a draft. `survey-writer`, `tutorial-writer`,
`textbook-chapter-writer`, `thesis-chapter-writer` and `draft-reviser`
hand off to it; control then returns to the caller, which gates and
renders. `deep-research` uses no figures. Asked for directly on an
existing draft, it is a revision. **No citekey goes inside a figure
file**, because the gate does not follow `\input`.
[FIGURE-DRAWER.md](FIGURE-DRAWER.md) is the skill's own page.

## 🔑 What all thirteen have in common

`ai-images`, `dossier-explorer`, `section-feedback`, `reader-card-writer`
and `reader-read-through` are outside this list: none writes a draft, so the
rules have nothing to act on. A skill that breaks one has a bug.
`book-assembler` writes nothing of its own and `figure-drawer` presents no
draft, so for them the prose rules, the checks and the stamp belong to the
skill that owns the text. `skeleton-writer` ends before there is prose:
`dossier stage` runs the gate for it, and it runs the verbatim scan, but the
reread, the references, the renders, the prose check and the stamp wait for
`skeleton-expander`.

**One invariant.** No skill fabricates a citekey, or "fixes" a gate
failure by inventing one. It corrects the key or removes the claim.

**The gate is the only exit.** `python -m chitragupta.draft gate` runs on
the skill's own output, and no draft is presented until it reports `OK`.

**The corpus is read-only.** No skill runs `corpus sync` or any `enrich`
stage; they take the write lock and are yours to run. On an empty ledger
the skill says what it checked and stops.

**Every run writes a dossier**, created before the first retrieval call,
because what was rejected falls out of context by the end. A book's
record is instead its signed outline, acceptance records and registries
under `content/specs/<book>/`.

**Fresh prose is checked against its evidence.** The five genre skills
that write in their own words (all but `review-digest`) and
`skeleton-expander` reread the draft against the kept evidence before
gating, and repair up to three places where it claims more than its
source.

**Shared prose standards.** Name the reader, record the dialect as
`scope.md`'s `language:` line, take expansions from the acronym
vocabulary
([CONFIG.md](CONFIG.md#-style----prose-conformance-and-the-acronym-vocabulary)),
define terms once, active voice, no "obviously/simply/just"
([WRITING-STANDARDS.md](WRITING-STANDARDS.md)).

**Rendering never blocks.** A render that fails for a missing binary
prints a one-line warning and the draft is presented anyway.

**The verbatim scan is run, reported, and never a gate.** After the gate
and renders, each skill rebuilds the section map and runs the scan:

```bash
python -m chitragupta.draft dossier sections content/drafts/<path> --citekeys --write
python -m chitragupta.review verbatim scan content/drafts/<path>
```

It reports wording the draft shares with any parsed source, cited or
not. Each skill quotes any `tiers_not_run` reason, since the tier that
sees restatement runs only with enrichment, a synced ledger and the
dossier present, so a clean scan is not a clean bill of health; see
[PLAGIARISM.md](PLAGIARISM.md).

**The prose check is run, reported, and never acted on.** Each skill
runs `python -m chitragupta.draft style content/drafts/<path>` and
reports the findings and the dialect header. It measures only what
WRITING-STANDARDS.md §9 marks decidable, so `dialect: not checked` means
none was recorded. **No genre skill fixes what it finds**; the fix paths
are `draft-reviser`'s copy-edit mode and `agenda-reviser`.

Neither check passes `--write` unless asked, because a filed report can
read as an accusation. [HOOKS.md](HOOKS.md) has the hook that runs the
prose check on each write.

## 🚧 The boundaries, and why they are enforced

Every skill carries a "When to invoke" section that mostly names *other*
skills, because crossing a genre boundary feels helpful at the time.
Neighbouring genres have opposite rules: a tutorial's "one path" would
delete a survey's alternatives, a survey's even-handedness would gut a
thesis chapter's position, and a textbook's digressions stall a
tutorial. This is [WRITING-STANDARDS.md](WRITING-STANDARDS.md) §5
(don't let a document do two jobs).

## 🚫 Genres this project does not have

A skill asked for one of these says so plainly:

| Genre | Reader's state | What happens |
| --- | --- | --- |
| **How-to guide** | already competent, has a specific goal | No skill. Say so, and write it as a short procedure |
| **Reference** | needs a fact, fast | No skill |
| **Research paper** | your own results | No writer skill, but `dossier init --genre research-paper` opens a dossier with a `paper.md`, and the checks know the genre ([DOSSIER.md](DOSSIER.md)) |
