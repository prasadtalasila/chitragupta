# Genre steps: what every drafting genre does the same way

Read a section of this file when the step that sent you here cites it;
each section opens with when it applies. Paths here are from the project
root. The commands themselves are in the step, never here: this file
holds what they are for and how to judge what they return.

## 1. The corpus is read-only

Read this once, before the first retrieval of a run.

What the run reads, and never regenerates:

- `content/ledger.sqlite`: per-citekey status, written by the corpus
  sync.
- `papers/bibliography.bib` (gitignored, one per host): the source of
  truth for citekeys and their metadata. The sync reads it; nothing
  regenerates it.
- `content/parsed/<citekey>.txt`: the text extracted from each PDF.
- `chitragupta/core/corpus/retrieval/`, behind the retrieval commands the step
  names. A search returns a citekey, a title, a score and a
  500-character snippet per candidate; the evidence command reads more
  of one document when a snippet is not enough to judge it.

Every retrieval call logs to the draft, which records the call's size in
the dossier's `retrieval.md`. That is what makes the cost of a run
measurable instead of estimated, so no call goes unlogged.

The ranker is keyword overlap, not embeddings, unless
`chitragupta/core/corpus/enrich/embed_index.py` has been built for this corpus.
A high score means the query's words are in the document, not that the document
supports your claim. That is why every candidate is judged before it counts
(§5).

**Read-only means read-only.** The corpus sync and every
`chitragupta/core/corpus/enrich/*` build stage belong to the corpus layer: both
take the pipeline's write lock, and either can run for tens of minutes (a first
full-corpus parse, or building the embedding index). They are the user's to run,
not yours. If a semantic index would help and none exists, say so and use the
keyword search; do not build one.

**An empty ledger stops the run.** If the ledger reports no items, or
none with status `parsed`, say so plainly, naming what you checked and
what you found, and stop there. Do not draft around it, do not sync, and
do not cite.

In a genre where citing is optional, an empty ledger does not stop the
run: say so before you start, since the draft will carry no citations,
and ask whether to proceed uncited or to sync first. Wait for the
answer.

## 2. What the dossier is for

Read this before opening the dossier, and again whenever you wonder
whether something is worth recording.

The draft is only half of what a run produces. The other half is the
judgment behind it: the reader, the scope, the glossary, which
candidates were kept and **which were turned down and why**. It belongs
on disk, not in the conversation. Without it the next revision has to
re-retrieve and re-score the whole topic to change one paragraph.

`chitragupta/core/draft/dossier/` owns that state, in Markdown, one
directory per draft at
`content/dossiers/<the draft's path, minus its suffix>/`. Create it before
you search and fill it in as you go, not at the end,
when what you rejected has already fallen out of your context.
`docs/DRAFT-ITERATION.md` is the full design.

**The section map is derived, never written by hand.** `sections.md`
joins each heading's line range to the citekeys cited inside it, so a
later revision can tell which section owns a citation without reading
the draft. It is regenerated from the draft, so a problem it reports is
fixed in the draft, not in the table.

**Steering belongs there too.** When the user shapes a draft in chat
("don't lead with tooling", "shorter", "drop the adoption angle"), the
instruction is invisible in the prose and has nowhere else to live. A
revision that does not know about it will undo it, so it goes into
`steering.md`, dated.

A draft that cites nothing still gets a dossier and a section map: the
reader, the scope, the glossary and the rejected candidates are what a
revision needs, whether or not a single citation exists.

**The argument fields are the author's, filled before you start.**
`scope.md`'s header ships five empty bullets: `problem.condition:` and
`problem.consequence:` (the problem, as a condition and what it costs),
`question:` (the research question), `key_terms:` (the claim's four or
five terms) and `objections:` (each `- objection -> Section`). The
author runs `dossier init` before calling a drafting skill and fills
them then. Your own `dossier init` creates only missing files, so it
leaves them as written, and still works when no dossier exists. Read
them right after that call, in a genre whose step says to. Skip each
empty one; a dossier created before these bullets existed has none,
which reads as all empty. **Never write, fill or reword one**: if one
would help, say so to the user. Where they are filled, the opening
frames the problem from `problem.condition:` and
`problem.consequence:`, the draft states `question:` before its
objectives, and each `objections:` entry is answered in the section it
names. The prose check reads `key_terms:` itself.

## 3. Opening the dossier

Read this before creating the dossier: it covers everything the creation
step decides, so it can be followed on its own.

**Name the reader and the scope first.** Settle who the draft is for and
what it will and won't cover, and write the scope statement into the
draft's opening, including what is deliberately excluded, so a reader
can tell an omission from an oversight (`docs/WRITING-STANDARDS.md` §1
and §3).

**Settle the slug with the user before creating anything.** It is a
path under `content/drafts/`, and it may contain directories. A draft
for the `books/software-engineering` book is
`content/drafts/books/software-engineering/<genre>.<ext>`; a topic that
will hold more than one genre wants `content/drafts/<topic>/<genre>.<ext>`,
so they sit together. A flat `content/drafts/<slug>.<ext>` is the
default when neither applies. Ask rather than guess: the dossier
(`content/dossiers/<slug>/`) and every render
(`content/rendered/<the draft's own directory>/`) mirror whatever you
pick, so moving the draft later means moving both. A draft that may
gain a figure wants a topic directory from the start, because figures
under a flat draft land in `content/drafts/figures/`, shared with every
other flat draft.

**Fill in `scope.md` while you decide it**: **Reader**, **Covers**,
**Does not cover** and **Glossary**. Leave a `###` part that stands under
`## Reader` as it is: the author marked its words as ones the reader knows,
so use them without explaining them.

**Settle the dialect in the same breath** and write it to `scope.md`'s
`language:` line, which ships unset. A draft for an IEEE submission is
`en-US`, and one for a European funder is usually `en-GB`. A draft whose
dialect nobody chose silently gets the model's own
(`docs/WRITING-STANDARDS.md` §8).

**Read the acronym vocabulary**: the vendored floor at
`assets/style/acronyms.toml`, plus the user's own file if
`[style].acronyms` in `config.toml` points at one. Use its recorded
expansion at an acronym's first use rather than inventing one.

**Creating the dossier stamps the corpus fingerprint**, which is what
lets a later revision tell whether the ledger has moved since.

**Once the dossier is open, look for a `- card:` line in `scope.md`'s
header.** If there is one, read
`.claude/skills-common/references/writing-for-a-card.md` now, and follow it
while you plan and write. If there is none, go on without that file. A verbatim
digest keeps its papers' words, so it does not use the card.

## 4. Following an `outline.md`

Read this when the dossier has an `outline.md` and it passes its check.

A human writes `outline.md` by hand, when the dossier is created or
later. Per section it holds a heading, a `brief:`, a `claim:` and/or declared
`queries:`; any one of them is enough.

**Know the five words.** Each is a different kind of thing:

| | What it is | Written by | In the draft |
| --- | --- | --- | --- |
| Brief | An instruction about a section: what to cover, stress or leave out | The author | Never. It is obeyed, not quoted |
| Claim | Something the author wants the section to say. It is not evidence | The author | Reworded, and only with a source found for it |
| Query | Words to search the corpus with | The author | Never. Only what it finds can be used |
| Pick | A passage the author chose as evidence | The author | As support for something the draft says, citing its paper |
| Point | One thing a skeleton says the draft will say, with what supports it | The skill, then the author | It becomes the prose |

The `claim:` line of an `evidence.md` block is not the outline's
`claim:`. It says what a source establishes, in your words, and prose may
be drafted from it; the outline's says what the author wants said, and
needs a source first. No link from a claim to a point or a sentence is
recorded anywhere, and claims have no ids, so do not make one up.

**Obey a `brief:`; never print or quote it.** It decides what its section
covers, what it stresses and what it leaves out. It is no evidence: a
sentence that a brief asks for still needs its source like any other. If
the corpus cannot support what it asks for, say so in your summary.

**Run each section's declared queries verbatim**, in place of breaking
the topic into sub-themes yourself, logged with origin `declared`. Score
and record what they return exactly as §5 describes. A section whose
declared queries come up thin still gets §6's reformulation, logged with
origin `extended` instead. That distinction is what lets the dossier's
status report answer "did this draft follow its outline?" from
`retrieval.md` afterwards, so log it honestly rather than as `declared`.

**A `claim:` section is content to ground, not steer from.** The human's
prose there is rewritten, not preserved: find a citekey supporting each
assertion (the section's declared queries first, then the assertion's
own wording if those don't cover it, logged `extended`), write the
grounded sentence into the draft with its citation, and **drop, don't
ship, any sentence you can't ground**. Name what you dropped in your
final summary to the user. The uncited-claims review is the backstop
that catches anything that slips through regardless.

In a genre where citing is optional, a `claim:` block is a steer: write
toward it, and cite only where the evidence supports a sentence.

**A `picks:` entry is evidence the person chose.** Each line names a
citekey, a page and a span the person picked from the parsed paper. For
each, record a block in `evidence.md` whose `quote:` is that span
verbatim, and write its `claim:` yourself; it needs no search to find it.
Never write `outline.md`: picks are the person's.

## 5. Judging a candidate and recording it

Read this before you record your first `evidence.md` block.

**Score every candidate yourself before it counts as evidence.** Read
the full snippet (500 characters, sized so you have enough to judge and
not just a title) and decide: does this actually support a claim about
the sub-theme, or did it only share vocabulary with the query? Keep only
the ones that pass. This is the discipline PaperQA2 calls "gather
evidence" (retrieve, then judge relevance, *then* write); the difference
here is that you judge inline rather than through a second API call.

**Read more of a document only to be more careful about something you
are about to cite**, never as a routine second pass over everything.
`docs/REJECTION.md` explains why the reverse, a cheap screen used to
reject faster, was tried and withdrawn: a wrong rejection is invisible,
unrecoverable, and then entrenched in `rejected.md`, which later
revisions are told to trust.

**Record both outcomes before you draft prose**, while the passages are
still in front of you:

- What survives goes into `evidence.md`: one ``## `citekey` `` block
  with a `relevance:` line (why it supports the claim), a `claim:` line
  (what the source establishes, in your own words) and, only when a
  quotation is genuinely warranted, a `quote:` line (the verbatim span,
  bare: no quotation marks, no page). A source with several passages
  worth quoting gets one `quote:` line each, in the one block.
  `claim:` is the only field you may draft prose from later; `quote:` is
  usable in the draft solely inside quotation marks with an attribution.
  Write `claim:` from what you now understand the source to say, not by
  lightly editing the passage still on screen: the two produce different
  sentences, and only the first is yours.
- When the `retrieve search` or `retrieve evidence` result you kept a
  source from shows a `figures:` line naming a cite string, add one
  `figures (<section>):` line to that block: the
  section's heading in the brackets, then the cite strings exactly as
  printed, separated by semicolons. For example `- figures (Estimation as
  Predict and Correct): Figure 14 of [@<citekey>], p.24`. Leave out
  `none referenced`, `not indexed` and `unresolved:`. Every draft
  records them, whether or not it draws a figure: a figure drawn or
  placed later is chosen by them. A paper
  kept for two sections gets one line per section.
- What doesn't goes into `rejected.md`: one table row per candidate,
  with the citekey, the query that surfaced it, and a few words on why
  it was turned down ("shares vocabulary only", "wrong domain",
  "superseded by X").

**Adding a `quote:` after the draft exists.** A quote is captured when
the evidence is judged, with one exception: a reviser may add a `quote:`
line to a kept source's block when a person asked for that quotation, in
chat or by answering "quotation" to a long verbatim run. Copy the span
from the source passage, never from memory or the draft:

```bash
python -m chitragupta.draft retrieve evidence "<the passage's words>" --citekey <key> --log <draft>
```

Then run `python -m chitragupta.review quotation <draft>`: keep the line
only if it is `found`, or `unverifiable` and you say so; otherwise
remove it. Log the addition in `revisions.md`. If the source has no
block in `evidence.md` yet, an agenda repair adds nothing and reports
it; a revision records a whole block, `relevance:` and `claim:`
included, as the bullets above say. Never add one on your own judgement
or to make the evidence sidecar appear.

The rejected list is the more valuable of the two and the easier to
skip. It is what stops the next revision retrieving and re-judging the
same twelve papers you just turned down, the single most expensive piece
of repeated work in this pipeline.

**The evidence self-check gives three kinds of warning.** `N blocks under
one citekey` means `evidence.md` has more than one block for that paper
and only the first is ever read: merge them. `N claim: lines` (or
`relevance:`) means one block repeats a field only read once: merge
those lines. A reword warning, a
`claim:` that reads like its own `quote:` with the words moved, means
re-read whether that claim is really your own reading of the source. It
is not a cue to keep rewording until the warning stops.

## 6. Thin results and disagreement

Read this when a sub-theme comes back with little or nothing, or when
two kept sources disagree.

**A single query wording is not the ceiling.** If scoring leaves you
with little or nothing for a sub-theme, try synonyms, broader or
narrower terms, or an adjacent concept, and search again. Do this a few
times before concluding that thin coverage is real rather than a wording
problem. Only after genuine attempts report a sub-theme as thin, and
then say so explicitly, in the draft and to the user, rather than
padding it with uncited claims.

**Check for disagreement across sources before writing.** If two kept
pieces of evidence conflict on a claim, don't silently pick one side:
note the disagreement in the draft, saying which source says what.
Silently resolving a real contradiction is a worse failure than leaving
it visible.

## 7. Stamping and handing over

Read this at the last step, before you stamp the draft: it covers the
stamp and the hand-over, so it can be followed on its own.

**Stamp only when the text is final.** The stamp records the draft's own
fingerprint, the baseline a later hand edit is compared against when the
dossier's status is read. Nothing edits the draft's text after it, so it
is the last thing before presenting.

**Then present**: the draft, a one-paragraph summary of thin-coverage
areas and any unresolved cross-source disagreement, and the render
outcome (the paths of the files that rendered, or the warning a render
printed).

**Hand it over.** Tell the user where the dossier is, and that a change
to this draft goes through the revision skill the step names, not
another run of the genre skill: a revision reads the dossier, where a
fresh run would re-retrieve and re-judge everything and discard the
rejected list. `content/drafts/` and `content/dossiers/` are gitignored,
so the export the step names is how a draft and its working state get
backed up.

## 8. The arc

Read this at the outline step, before drafting, in a genre whose step
writes an arc; and again at the reread.

**Write the argument's shape into `scope.md` before drafting**, as a
`## Arc` section placed directly before `## Glossary`, so the glossary
stays the file's last section. Four labelled paragraphs, a few
sentences each:

```markdown
## Arc

**Opening.** The context the reader already accepts.

**Challenge.** What that context leaves out: the problem, as a
condition and what it costs, and the question it raises.

**Action.** What the draft does about it, section by section.

**Resolution.** The answer, sharper than the opening's claim, why it
matters, and the concrete next question.
```

Where the argument fields are filled (§2), the Opening and Challenge
come from `problem.condition:`, `problem.consequence:` and `question:`,
and the Action names the section that answers each `objections:` entry.
The arc is yours and the argument fields are the author's: write the
one, never the other. Insert the section without touching the header
bullets or the glossary.

**The reread checks the arc against the draft.** Read the Opening,
Challenge and Resolution alone, without the Action: together they
should carry every key point of the draft, and the draft's opening and
ending should say what they say. A key point that only the Action or
the body holds means the opening or the ending is missing it; fix the
draft, or the arc where it misdescribes a sound draft.
