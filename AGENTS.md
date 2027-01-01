# 🤖 AGENTS.md

The contract for agents (and anyone else) **using this pipeline to
draft content**. A draft here is co-authored: the human curates the
corpus, sets the scope and steers; the agent retrieves, writes grounded
prose, and records the judgement behind it. This file is the agent's
half of that bargain.

> **Changing chitragupta's own code, rather than drafting with it? Read
> `DEVELOPER-AGENTS.md` first; it governs.** (It exists in a git checkout
> only, because `chitragupta init` deliberately does not scaffold it; see
> `CLAUDE.md`'s routing table.) Test policy, the local check suite, environment
> constraints, code standards, and commit/PR/release conventions all
> live there.
>
> [CLAUDE.md](CLAUDE.md) is the one-screen router between the two, for an
> agent that has not yet worked out which task it is on.

[SOUL.md](SOUL.md) explains on one page the reasons behind everything
below. When this file and that one seem to disagree, that one is the
tie-breaker.

Every artefact shape this file names (a dossier, a review report, a
gate-passed draft, a signed spec) exists as a real, committed example
under `docs/examples/sample-project/`, produced by running the real
pipeline over five sample papers.
[docs/examples/README.md](docs/examples/README.md) is the map. When in doubt
about what a file should look like, look there before inventing a shape.

## 🔑 The hard invariant: never fabricate a citekey

Fabricated placeholder references have made it into real papers before.
This pipeline is built to prevent that failure, which is why this is the
one rule that cannot bend. [SOUL.md](SOUL.md) states the
invariant itself. In a conventional retrieval pipeline the model is
*asked* not to invent a reference; here, nothing you generate can reach
a rendered document without passing a check you cannot talk your way
past.

Rule: a citekey may only be used if it appears in `papers/bibliography.bib`
(the source of truth; see below), was picked up into `content/ledger.sqlite`
by `python -m chitragupta.corpus sync`, **and its PDF parsed** (ledger
status `parsed`). An entry with no PDF, such as a web page, is in the
`.bib`, but nothing in the corpus can ground a claim on it: the gate
fails it and retrieval never offers it.

A citation is always a marker: `[@key]`, or `\citep{key}` in a `.tex`
fragment. Citations render in IEEE style, so a paper used as a noun is
still the marker: "In [@key], the authors ..." renders as "In [3], the
authors ...". Never write the key itself in prose or in a code span: it
prints raw, and no reader can resolve it (`draft style` reports it as
`BareCitekey`). A remark about the corpus itself, a duplicate entry for
instance, belongs in the dossier's `revisions.md`, never in the draft.

All six genre skills (`survey-writer`, `thesis-chapter-writer`,
`textbook-chapter-writer`, `tutorial-writer`, `deep-research`,
`review-digest`) must run `python -m chitragupta.draft gate <file>` on
its own output and only present the draft once it exits 0. So must
`book-assembler`, which writes no prose but does write a document: the
LaTeX book it composes is a new file, and this layer has one exit
whatever produced the file. `skeleton-expander` runs it on the full
draft it writes from a skeleton. `skeleton-writer`, which stops at the
points, runs it through `python -m chitragupta.draft dossier stage
<file> skeleton`, which refuses a draft the gate refuses. This is a
gate, not a lint suggestion: treat a `FAIL` the same way you'd treat a
failing test. It binds the two teaching genres too, where citations are
optional: a draft that cites nothing passes trivially, but a draft that
cites anything must pass on merit.

Each harness has its own copy of every skill's `SKILL.md`, naming its
own tools: `.claude/skills/` for Claude Code, `.agents/skills/` for
Codex, and `.opencode/skills/` for OpenCode, where the names carry an
`-opencode` suffix (`survey-writer-opencode`, `draft-reviser-opencode`,
...). Use the copy your harness offers. A skill's reference files exist
once, under `.claude/skills/<name>/references/` and
`.claude/skills-common/references/`, and every copy names them by their
path from the project root: when a step says to read one, read it before
you carry on. [docs/HARNESS.md](docs/HARNESS.md) explains the layout.

A hook (`.claude/hooks/citation_gate_hook.py`) also enforces this
mechanically: any write under `content/drafts/*.md` or `*.tex` runs the
gate automatically and surfaces a blocking `FAIL` naming the offending
citekey(s) if it doesn't pass. The same script runs on every supported
harness: on Claude Code's Write/Edit (`.claude/settings.json`), on
Codex's `apply_patch` (`.codex/hooks.json`, once you have trusted the
project's hooks), and on OpenCode's file tools (its plugin in
`.opencode/`); [docs/HARNESS.md](docs/HARNESS.md) has what each one
enforces. **It fires *after* the write lands**:
the file exists, with the bad citekey in it, until the `FAIL` is fixed.
The block stops the agent continuing as though the draft were sound; it
does not stop the bytes reaching disk, and a draft abandoned at that
point stays wrong on disk. The hook backs up the instruction above and
does not replace it. Still run the gate by hand before calling a draft
done, since the hook only fires on the tool call that wrote the
file, not on demand. A write through a shell command is seen by no hook;
the gate you run by hand warns when a draft changed with no hook checking
it, and `draft render` refuses a draft the gate rejects, in every format.

The gate proves every citekey is *real*. Whether each cited paper
*supports* its sentence is a different question, answered by the review
layer below, advisorily and never as a block.

## 🧼 Start each draft in a clean session

Begin a draft in a fresh session: `/clear` in Claude Code, or a new
conversation in whatever agent you use. A fresh session closes the one
failure the gate above cannot see.

The gate is mechanical and complete for what it measures. A citekey is
in the ledger or it is not, so a **fabricated** one is caught every
time. What it cannot catch is a **real** citekey (present in
`content/ledger.sqlite`, correctly spelled, genuinely parsed from a
genuine PDF) that an earlier task in the same session left sitting in
context, and that then gets cited for a claim it does not support.
Every deterministic check in this pipeline passes that draft. `python
-m chitragupta.draft gate` passes it, the PostToolUse hook passes it,
and `python -m chitragupta.review verbatim scan` is looking for
something else entirely. Nothing anywhere detects it, which is why the
remedy is a procedure and not another check.

Framing travels the same way. A session that spent an hour on one topic
carries its vocabulary, its emphases and its sense of what matters, and
the next draft inherits all three without anyone having chosen them.

Clearing is cheap here by design: it is what `content/dossiers/` is for. The
reader, the scope, the glossary, the kept evidence, the rejected candidates and
the steering already given live on disk, not in the conversation, so a fresh
session picks a draft back up by reading them.
`docs/DRAFT-ITERATION.md` describes that design, and it and this
guidance support each other.

One thing to do before clearing mid-work: **get this session's steering
into `steering.md` first.** `draft-reviser` reads chat steering from
the dossier, so steering that was only ever said dies with the session.

## 📚 The bib file is the source of truth (not this pipeline)

`papers/bibliography.bib` (path configurable via `config.toml`'s `[bib].path` or
the `BIB_FILE` env var; gitignored, per-host data; see docs/CONFIG.md) is a
manual export from your reference manager's BibTeX export feature. No auto-sync
plugin is installed, so it is not continuously auto-synced. Whatever citekey
BibTeX assigns there (e.g. `talasila_composable_2025`, or
`noauthor_digital_nodate` for an item with no discoverable author) is the
citekey everywhere downstream. `chitragupta/core/corpus/bib_reader.py` parses it
and is the only place that reads it; nothing else should ever generate or guess
a citekey.

One constraint follows from that, enforced in `bib_reader.citekey_problem()`:
a citekey is also a **filename stem** (`content/parsed/<citekey>.txt`, its
`.passages.json` sidecar, the enrichment layer's `content/docling/<citekey>.md`),
so it has to be usable as one. A citekey containing a path separator, a
character Windows forbids (a LaTeX escape such as `\"u` or `\_` has a
backslash), or a reserved device name, one that is not Unicode NFC, or one
that differs from another only in letter case is **skipped with a warning
naming it** instead of being sanitised. This project never rewrites a
citekey, so the only fix is to rename it in the reference manager and
re-export. Skipping loses one paper and says so; letting it through would
write outside `content/`.

That rule is why a module needing bibliographic detail reads it back out
of the ledger rather than re-opening the bib file.

Adding or removing a paper is the user's job, not a skill's: change it in
the reference manager, re-export, re-run `python -m chitragupta.corpus sync`.
There is no
watch/auto-export step. Removal is deliberately opt-in: `sync` only
*reports* a citekey that has dropped out of the bib file until it is
re-run with `--remove-stale`, because a short export is more often a
botched one than an intentional deletion. The row is kept, but the key
is not citable while the bib file lacks it: the citation gate fails on it
from that sync on, and a corrected export and another sync make it
citable again with nothing lost. README.md and docs/IMPORT-CORPUS.md
have the full semantics.

## 🏗 The four layers

The numbers below are the order these are introduced, and the order you
meet them: you need a corpus before a draft, and there is nothing to
review until a draft exists. They are not a dependency rank: the
enrichment layer is optional and nothing above it needs it.

- **Layer 1, the corpus layer, deterministic** (`python -m chitragupta.corpus
  sync`):
  bib file
  read -> ledger update -> PDF text extraction -> duplicate-citekey check
  -> stale-citekey report. No LLM calls, no judgment calls, idempotent;
  safe to run unattended. docs/ARCHITECTURE.md has the stage detail.

  The same layer also *reads itself back*: `python -m chitragupta.corpus
  ledger` lists what is synced, and `python -m chitragupta.corpus discover`
  maps what the corpus is about (a topic's papers, its neighbouring
  topics, and the bridges between them) once the enrichment layer has
  built the topic graph. Both are read-only and lock-free, so either is
  a legitimate way for a drafting session to orient itself before any
  draft exists; `docs/TOPIC-DISCOVERY.md` has the workflow, and
  [`discover_digital_twin.txt`](docs/examples/sample-project/content/discover_digital_twin.txt)
  in the sample project is a real transcript of one.
- **Layer 2, the drafting layer, generative** (the `.claude/skills/`): invoked
  on
  demand, reviewed by the user. **Read-only over the corpus layer**: they
  never write to `content/ledger.sqlite`, and they never run `python -m
  chitragupta.corpus sync` or the enrichment layer on the user's behalf. On an empty
  ledger a skill says so and stops instead of regenerating anything,
  except in the two teaching genres, where citations are optional:
  `textbook-chapter-writer` and `tutorial-writer` instead ask the user
  whether to proceed uncited, and wait. Each run writes a **dossier**
  beside its draft
  (`content/dossiers/<the draft's path minus its suffix>/`, Markdown,
  owned by `chitragupta/core/draft/dossier/`) holding the reader, scope,
  glossary, kept evidence, **rejected candidates and why**, and the steering
  the user gave in chat;
  `docs/examples/sample-project/content/dossiers/dt-overview/`
  holds four real ones, exactly as drafting filled them. The dossier
  makes a draft revisable weeks later:
  `draft-reviser` reads the dossier and edits the affected sections
  instead of re-running the genre skill over the whole topic. It does the
  same when the change comes from the corpus instead of from you
  (re-grounding a draft whose cited papers a `sync` removed). If you do
  want the whole corpus re-searched, ask for it and you get
  `corpus-reviser`, which is the same edit discipline over a full
  retrieval pass and still keeps the dossier. And if what you want
  repaired is what a review scan queued, that is `agenda-reviser`: it
  works the agenda's unattended items (short verbatim runs, `prose` findings, `missing-citekey`)
  one at a time, asks you before deciding paraphrase-or-quote on a long
  run, and keeps no repair unless `python -m chitragupta.draft gate`
  passes and the `python -m chitragupta.review agenda --baseline`
  recheck lists it as resolved with no new objective finding. When you
  want an opinion on one section, or new words for one passage to look at
  before any change, `section-feedback` writes them through
  `python -m chitragupta.review feedback` and edits nothing; a rewrite
  you like goes to `draft-reviser`. When you ask whether one kind of reader
  could follow a draft, `reader-read-through` has a separate agent, never
  the conversation that was asked, read it as the reader on a card and
  file what it found; `reader-card-writer` writes the card. When you want
  to settle the points of a survey or a chapter before any prose exists,
  `skeleton-writer` writes them and stops, and `skeleton-expander` writes
  the draft from what you left, in your order and without the points you
  cut. Never
  re-run a genre skill to change an existing draft; see docs/DRAFT-ITERATION.md.
  A **verbatim digest** (`review-digest`) is private study text, a
  survey whose body is the sources' own words, a citation closing every
  copied run, checked by
  `python -m chitragupta.review digest` (docs/VERBATIM-DIGEST.md); it is
  never a source for any other draft, `draft-reviser` is still the way
  to change one, and `agenda-reviser` is never run on one.

  **The human's own prose is a first-class input.** An
  `outline.md` in the dossier can declare, per section, a brief the
  draft must obey but never show, the human's own claims to be grounded,
  and the exact retrieval queries to run verbatim; a hand-written
  section is grounded against the corpus, and any sentence the corpus
  cannot warrant is dropped *and named back to the user*, never silently
  kept. Steering respects the same boundary in reverse: obey it in
  emphasis and selection, but never let it manufacture support the
  corpus does not offer. "The corpus does not contain this" is a
  correct and expected answer, not a failure to route around.

  **Verbatim source wording has one legitimate home, and it is not the
  draft.** The dossier's `evidence.md` records it in a `quote:` field:
  optional, captured only when a quotation is intended, and
  never the residue of retrieval. `python -m chitragupta.draft evidence`
  then renders those spans into an **evidence sidecar** beside the draft's
  render (`content/rendered/<topic>/<name>.evidence.pdf`), attributed and
  in quotation marks. Four of the six genres emit one;
  `tutorial-writer` and `review-digest` do not, and docs/GENRE.md records
  why for each. A
  sidecar is never committed and never shipped (`.gitignore` excludes
  it, and `scripts/release.py` archives only git-tracked paths and the
  built webapp), because
  it carries wording from copyrighted sources. Never add a `quote:` after
  the fact to make one appear (a reviser adds one only when a person asks
  for that quotation), and never copy a span out of one back into body
  prose. One genre is the exception by construction: a verbatim
  digest (`review-digest`) *is* that wording, with a citation closing
  every copied run, the passages it leans on most recorded as `quote:`
  lines, and never a source for any other draft; docs/VERBATIM-DIGEST.md carries
  its rule.

  **A per-citekey TL;DR is a separate, smaller feature for browsing, not
  drafting.** `python -m chitragupta.draft tldr write <citekey>` (summary
  on stdin) caches a one-paragraph summary under `content/tldr/`, keyed
  to a fingerprint of that citekey's parsed text; `tldr show <citekey>`
  reads it back and reports it stale instead of silently describing a
  paper that has since been re-parsed. The tool never generates the
  summary itself (a person or a skill composes it), and
  `python -m chitragupta.corpus ledger` is untouched.

  **You may look at a source paper's figures, and never reproduce
  them.** `python -m chitragupta.draft figures
  <citekey>` lists one paper's figures: caption, page, the exact string
  to cite each by, and the path to a crop of it. It is worth running in
  two situations, both about *your* prose:

  - You are about to write a claim about what a paper's figure shows. Its
    caption is already retrievable as ordinary text; the figure itself is
    not, and a caption routinely says less than the picture. Look before
    you assert.
  - You are drawing a figure of your own. Seeing how the literature
    already draws this is legitimate input to a diagram you then draw
    yourself, in TikZ, as your own work. The `figure-drawer` skill
    carries out the drawing ([docs/FIGURE-DRAWER.md](docs/FIGURE-DRAWER.md)).

  `retrieve search` and `retrieve evidence` print a `figures:` line under
  each result: the cite strings of the figures that text references.
  Copy them into the kept source's `evidence.md` block as
  `- figures (<section>): <cite>`; `draft figures --draft <draft>
  --section "<heading>"` lists a section's later.

  **What it is never for.** Do not put a source image in a draft, do not
  copy a figure's layout stroke for stroke, and do not cite a figure you
  did not look at. A figure's copyright is not the paper's citekey to
  grant, and the `cite` string ("Figure 3 of [@smith2024], p.7") is
  the part that belongs in your prose. This is the same boundary the
  `quote:` field draws for wording, applied to images.

  **The one exception is the verbatim digest.** `review-digest` (and
  `review-digest-opencode`) builds private study text that is the
  sources' own words, and it may place a source figure's crop in the
  digest the same way: copied beside the draft and shown with its cite
  string, a caption of the drafter's own under it (docs/VERBATIM-DIGEST.md).
  That licence stops at the digest. A digest is never a source for any
  other draft, and a copied figure, like a copied sentence, never
  travels from one into a survey or a chapter.

  It lists figures, not every picture: an uncaptioned scrap smaller than
  about 12mm is a publisher logo, not a figure, and is not indexed. If it
  reports **no figure index** for a citekey, the optional enrichment
  layer has not reached that paper. Say so and move on; that is a run
  for the human to make, never one a skill starts.
- **Layer 3, the enrichment layer, optional** (`python -m chitragupta.enrich`):
  Docling, embeddings and topic modelling over the same corpus, ending
  in the topic graph that `corpus discover` reads. It extends
  the *corpus* layer, not the drafting one: nothing in it is
  generative, everything it writes is a corpus artefact, and it takes the
  same write lock as `sync` for that reason. Run by a human, never by a
  skill. It imports nothing from the drafting or review layers, which
  keeps this picture free of a cycle; a per-draft stage wrapping
  either one would reintroduce it.
- **Layer 4, the review layer, advisory** (`python -m chitragupta.review`,
  owned by `chitragupta/core/review/`): thirteen aids that read over a finished
  draft, run by you or by a skill on your behalf. Never a
  gate. By subcommand: `provenance` (does the cited paper say this),
  `verbatim` (how much wording came along from the sources), `coverage`
  (what retrieval surfaced that was never cited), `synthesis` (which
  sections lean on one source), `figure` (do the referenced figures fit
  their boxes), `uncited` (which sentences carry no citation at all),
  `quotation` (is each recorded quote really in its source), `support`
  (does the source entail the claim, by a real NLI model), `union` (does
  an assembled book still carry every citekey its accepted units stand
  on), `digest` (how much of a verbatim digest is not the sources' own
  words), `authorship` (who wrote the text, from the draft's authorship
  journal), `reader` (what an agent found reading the draft as the reader
  on a card), and `agenda`, which runs nothing itself but merges nine
  draft-reading aids' reports, the drafting layer's prose check
  and the dossier's drift report into one ranked, deduplicated worklist.
  Each produces **evidence for a human judgement, never a verdict**:
  every one exits 0 whether it finds something or not, and
  none may block a draft. Don't promote one to a gate;
  [SOUL.md](SOUL.md) has why. The layer **takes no lock**: read-only over
  the corpus, so it keeps working during a `sync`, like `python -m
  chitragupta.corpus ledger` and retrieval. Input is a draft under `content/`;
  output is
  `content/review/`, mirroring the draft's path under `content/drafts/`
  the way `content/rendered/` and `content/dossiers/` do, with
  `chitragupta/core/review/__init__.py` owning that contract;
  `docs/examples/sample-project/content/review/dt-overview/` shows the full
  set for real drafts.

  *Review*, not *verification*: `chitragupta.draft gate` is verification, it lives
  in the drafting layer, and it is that layer's only exit. The gate
  answers a question with one correct answer and may block; these thirteen
  answer questions of judgement and may not.

  **Having one correct answer is necessary for a gate, but not
  sufficient.** What decides whether a check may be one is what it is
  measured against.
  The gate is measured against the ledger, which is ground truth (the
  human's own `.bib` export plus a real parse of a real PDF), and no
  state of the world makes a citekey absent from it legitimately
  present. A check measured against a *recorded preference* (a target
  someone typed, which can be wrong, stale, or deliberately overridden)
  reports and never blocks however mechanical its answer, because blocking on it
  would refuse a correct draft on a bad target. That holds whichever
  layer the check lives in, and it is why DEVELOPER-AGENTS.md bars
  promoting any new check into a gate beside `chitragupta/core/draft/citation_gate.py`.
  docs/ARCHITECTURE.md's "Layer 4" has the argument.

  `verbatim`'s `scan` mode is the whole-draft × whole-corpus one,
  and the complement of the citation gate: the gate proves every citekey
  is real, the scan reports what wording came along with them. It runs
  three detection tiers, and the one that sees a genuine restatement
  needs an optional stack a checkout may not have. A clean run is
  therefore not a clean bill of health, and the scan names any tier that did not
  run. [docs/PLAGIARISM.md](docs/PLAGIARISM.md). Its `recheck` mode compares a
  re-scan against a payload `scan --write` filed earlier, so "is this
  finding gone, and did fixing it break anything else" is arithmetic
  instead of two reports read side by side. Advisory like the rest: it
  exits 0 on a draft that got worse.

## 🔎 Retrieval

`chitragupta/core/corpus/retrieval/` (BM25 over a cached term-frequency index,
stdlib-only, no venv or model download needed) is what the genre skills use by
default. `chitragupta/core/corpus/enrich/embed_index.py`
(sentence-transformers + Chroma) is a working upgrade path with a matching
`search(query, k)` shape, to swap in when BM25 stops being enough. That is a
judgement call, not a corpus-size threshold. docs/RETRIEVAL.md has the caching
mechanics and the choose-between-them guidance.

Retrieval finds a *document*; `chitragupta/core/corpus/passages/` decides which
part of it may be shown. Anything that needs to point at a span of a source
instead of the whole of it (`citation_provenance`, `verbatim_check`, the
enrichment layer) goes through that one ladder instead of re-deriving passages,
so a caller cannot accidentally quote from a rung that isn't quotable. See
docs/LADDERS.md.

Log what you retrieve: `python -m chitragupta.draft retrieve search
"<query>" --log <draft>` appends the call to the dossier's
`retrieval.md`. That log lets the dossier's drift report say, months
later, which *new* papers the draft's own queries would surface today.

## ⚙ Config lives in `config.toml`

Every setting lives in `config.toml` at the repo root, and every one is
overridable by an env var of the same name (e.g.
`BIB_FILE=/other/path.bib python -m chitragupta.corpus sync`). docs/CONFIG.md is
the
reference.

`python -m chitragupta.draft gate` needs no venv: it only reads
`content/ledger.sqlite` through stdlib `sqlite3` and runs with bare
`python`. `python -m chitragupta.corpus sync` does need the venv, and must be run
through the installed one rather than the bare system interpreter.
