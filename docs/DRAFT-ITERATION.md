# ✍ Iterating on a draft

**Webapp twin:** [Iterating on a draft in the webapp](web/DRAFT-ITERATION.md).

Status: **implemented.**

**If you are here to change a draft you wrote weeks ago, read the
walkthrough in
[WRITING-PROCESS.md](WRITING-PROCESS.md#-phase-3-revise-a-draft)'s
Phase 3 instead of this page.** **Written for** someone changing the
drafting layer or the dossier format: this is the reasoning behind the
command surface that walkthrough uses. **Assumed:**
[ARCHITECTURE.md](ARCHITECTURE.md) for the layers and
[TOKENS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOKENS.md)
for the two cost pools. **Not covered here:** how to *use* a dossier day
to day, which is [CLI.md](CLI.md)'s `dossier` section.

Why drafting costs what it costs, and how a draft is revised weeks later
without re-running the pipeline that produced it.

Related reading:

- [RETRIEVAL.md](RETRIEVAL.md): how the corpus is ranked, and what a
  snippet contains.
- [REJECTION.md](REJECTION.md): why turning a source down is the
  judgment everything here depends on.
- [CITATION-PROVENANCE.md](CITATION-PROVENANCE.md): the review aid that
  answers "does the cited paper actually say this?", a different
  question from anything here.
- [PERFORMANCE.md](PERFORMANCE.md): **measured** costs, including
  [what a drift sweep costs](PERFORMANCE.md#-what-a-drift-sweep-costs).
  A stopwatch number lives there and is cited from here; anything
  derived from file sizes or documented defaults is labelled an estimate.

## ⚖ The asymmetry

`chitragupta/core/draft/citation_gate.py`, `chitragupta/core/draft/references.py`,
`chitragupta/core/draft/render_output/` and
`chitragupta/core/review/citation_provenance.py` are stateless with respect to
*how* a draft was written. Hand any of them last month's `.md` file and
they work.

The drafting layer is the exception. A genre skill produces the draft
and also the judgment behind it: the sub-themes, which of fifteen
retrieved candidates were kept and why the rest were not, who the reader
is, which definition of a contested term was settled, and what the user
asked for in chat. Without a record on disk all of that is lost when the
conversation ends, so "shorten section 3" would cost a full re-run. That
is a structural cost, and everything else here follows from removing it.

## ⚡ Where the tokens go

The accounting lives in
[TOKENS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOKENS.md).
This page depends on one part of it. **Orchestrator-resident** costs are
re-sent on every remaining turn of the run; **subagent one-shot** costs
are paid once, because the context is discarded when the subagent
returns. Four things load the first pool: rejected candidates that stay
resident, fan-out packets held across phases, whole-file rewrites, and
**no revision path at all**. The dossier and `draft-reviser` exist to
remove the fourth, the only structural one: without them, altering a
paragraph would mean running every phase again.

## 🗂 The dossier

The format is in [DOSSIER.md](DOSSIER.md): each file it holds, the
`claim:`/`quote:` contract, how `sections.md` is derived, and the corpus
fingerprint. This page covers what to *do* with a dossier once it exists.

## 🤖 Dispatching from the dossier

`brief` lets a subagent read the dossier in place of the orchestrator
pasting the same text into its prompt. `deep-research` Phase 5 dispatches
one writer per section, and each needs the kept claims its section
stands on. Typed into four prompts by the orchestrator, that is *output*
at 5x a cached input token: an estimated **16k input-token equivalents**
([TOKENS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOKENS.md#-two-worked-examples)
has the weights). Phase 4 instead writes the section to citekey plan into
`sections.md`, and the dispatch prompt carries one line:

```bash
Your evidence: python -m chitragupta.draft dossier brief <draft> --section "2. Failure modes"
```

That is an estimated ~0.8k equivalents for the phase, and the writer's
context is discarded when it returns. Counted on the shipped example
report against the real 501-paper corpus, **15,660 characters of
evidence become 901 characters of dispatch line**
([TOKENS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOKENS.md#-the-dispatch-payload-measured-on-real-material)).

**Addressing by section, not by citekey list.** A citekey list in the
prompt would exist in two places that can disagree; `sections.md` is
where the decision was made. Matching ignores numbering, and **an
ambiguous name matches nothing**: a wrong match hands a writer another
section's evidence and comes back as fluent, correctly cited prose on the
wrong subject, a failure no downstream check catches.

**What it does not do.** It does not reduce what the orchestrator
already carries: packets returned in Phase 2 stay in its context. Letting
each interviewer write its own file would avoid that, at the cost of
**one writer, one record**; that trade is rejected in
[TOKENS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOKENS.md#-the-one-way-to-cut-residency-and-what-it-would-cost),
and the three subagent definitions declare no `Write` tool.

**The second effect.** A run that dispatches from the file cannot skip
transcribing it. `brief` exits 1 when nothing resolves and names every
citekey with no block, and `--check` finds that out before any writer
runs. Nothing in `brief` is `deep-research`-specific.

## 📉 Drift across every dossier

`chitragupta.corpus sync` adds papers and `--remove-stale` drops them,
and every draft written before that moment silently drifts. `status
--all` is the sweep that makes it visible: one report over every dossier
under `content/dossiers/`, always exiting 0, because "some drafts have
drifted" is the normal state of a live corpus. `sync` reads no draft
or dossier: it records the keys it found stale and the renames it
recognised in the ledger
([CLI.md](CLI.md#-when-a-citekey-is-renamed)), points at `status --all`,
and this sweep reports the drafts that cite them, before
`--remove-stale` prunes the rows as well as after.

### ⚖ Two findings, and they are not the same kind of thing

| Finding | What it is | What it costs to ignore |
| --- | --- | --- |
| **Missing**: a cited citekey that has left the ledger, no longer parses, or that the last sync found gone from the bib | a defect | the draft cites a paper the corpus no longer has, or soon will not; the citation gate fails on it once the row is pruned |
| **Renamed**: a cited citekey sync recorded as replaced by another key for the same paper | a mechanical fix | the same as missing; `apply-renames` swaps it without a search |
| **Unresolved collection**: a recorded `--collection` value that no longer names a collection | a scope to re-choose | the queries it scoped are left out of the candidate search |
| **Candidate**: a newly reachable paper the dossier never weighed | a decision | nothing, until the sub-theme it bears on is revised |

They are never collapsed into one "drift" number, because the defect
would hide inside the offers.

**Missing is computed from `evidence.md` and `sections.md`, not from
`rejected.md`.** A paper the draft turned down vanishing is a non-event.
A key the last sync found stale is also missing wherever the draft's own
text cites it, so a citation the dossier never recorded is not lost.
Each missing citekey is reported with the sections that cite it, so the
reviser need not read the draft to find them.

**Candidates are matched against the queries in `retrieval.md`.** Each
recorded query is re-run against the current corpus, and anything in its
top 15 that the dossier never mentioned is a candidate. Fifteen is
`survey-writer`'s own `search(sub_theme, k=15)`, so a paper surfaces if
and only if the original search would have shown it. **Everything in
`rejected.md` is subtracted first**, so declined papers are not
re-judged.

### 💡 The third list, and why it is not drift

"Turned down because the corpus had nothing better" ages differently
from "turned down as off-topic", and only the reason column tells them
apart. So a declined paper the queries still reach is reported as
`reconsider`, with its recorded reason. A citekey both cited and
rejected is treated as cited.

**It deliberately does not count as drift.** A rejection that still
matches its query would otherwise mark every dossier that ever declined
a paper as permanently stale. The terminal prints `reconsider` only
beside a real finding; `--json` always carries it.

### 🔎 Why the new papers are not found with `search()`

Calling `chitragupta.core.draft.retrieval.search(query, k=15)` is ruled out, because
a report must not change what it reports on:

- The ledger is opened read-only through `ledger.read_connection`, never
  through `ledger.connect()`, which creates directories, runs the schema
  and migrations. (It does wait out a writer's commit window; see
  [DOSSIER.md](DOSSIER.md#-the-corpus-fingerprint).)
- `search()` builds its index through `retrieval._load_index`, which
  calls `_save_cache()` whenever a fingerprint has moved, so after a sync
  the scan would rewrite `content/retrieval_index.json` every time.

The pure halves, `_tokenize_item` and `_bm25_scores`, are composed
directly instead: the existing cache is read with `_load_cache()`, stale
entries are tokenized in memory, and nothing is written back. A smoke
test pins `content/ledger.sqlite` and `content/retrieval_index.json` as
byte-identical after a scan. A cold sweep therefore repeats work the
next `search()` will do, which is accepted over a read-only command that
writes. Measured, sweeping 50 dossiers costs 0.19s more than one (about
2.1s cold, 0.2–0.4s warm); see
[PERFORMANCE.md](PERFORMANCE.md#-what-a-drift-sweep-costs).

### 🏷 Unknown is not the same as absent

A dossier on a machine with no readable ledger produces no findings.
Reporting that as "current" would assert the result of a check that
never ran, so the sweep says the result is unknown, and still exits 0.

### ⌨ `--json`, and who it is for

`--all --json` emits the same report as data: per dossier, the recorded
and current fingerprints, `missing` as citekey to citing sections,
`candidates` with title and the queries that surfaced them, and
`reconsider` with the recorded reason. Its consumer is usually a
re-grounding pass, which branches on the contents, not the exit status.

## ✍ Revising a draft

[WRITING-PROCESS.md](WRITING-PROCESS.md#-phase-3-revise-a-draft) has the
same loop as a command table, including how a hand-edited draft is
picked back up. This section gives the reasoning. The `draft-reviser`
skill reads the dossier instead of the corpus:

1. `python -m chitragupta.draft dossier status <draft>`: what is on disk,
   has the corpus moved, and has the *draft* moved since the last
   `dossier stamp` ("The draft fingerprint" in
   [DOSSIER.md](DOSSIER.md))? A changed draft surfaces up to five
   findings, offered one at a time. Then `python -m chitragupta.draft
   dossier mark-revision <draft>`, before any retrieval, so
   `retrieval.md` can tell two same-day revisions' costs apart.
2. Read `scope.md` and `steering.md`. A request that contradicts the
   recorded scope is a scope change, raised with the user.
3. `python -m chitragupta.draft dossier sections <draft> --citekeys --write`:
   heading to line range, with the citekeys under each.
4. Re-search only if the change opens new ground, consulting
   `rejected.md` first.
5. Read and edit *only* the affected sections.
6. Update `evidence.md` / `rejected.md` / `sections.md`, append to
   `revisions.md` and `steering.md`.
7. Re-gate (`python -m chitragupta.draft gate`), rebuild references,
   re-render, then `python -m chitragupta.draft dossier stamp <draft>`
   after the gate passes, so a failing draft is never stamped.

Steps 3 and 5 save output tokens (a scoped edit replaces an estimated
~4.6k-token whole-file rewrite); steps 1, 2 and 4 save input tokens (no
retrieval pass in the common case).

### 📝 The copy-edit pass, and the entry it leaves

A grammar pass, spelling fix, dialect conversion or style rephrasing
edits every section and is still cheap, because it skips retrieval
entirely: a copy-edit that needs a search has stopped being one.

It leaves one `revisions.md` entry naming the convention applied, for
example "converted to en-GB per `scope.md`'s `language:` (-ise, -our,
-re); no claim, citation or section order changed", ending like every
entry with a `Sections:` line (see [Reviewing a
revision](#-reviewing-a-revision)).

**It deliberately carries no evidence delta.** `evidence.md`,
`rejected.md` and `sections.md` describe the draft's relationship to the
corpus, which a wording change does not move; recording a change would
mislead the next revision, which trusts them. The one other file it may
write is `scope.md`'s `language:` line, when the pass settles the
dialect.

### 🔀 Reviewing a revision

Every `mark-revision` keeps a numbered snapshot of the draft, its
figures and its dossier under the dossier's `versions/` (unless neither
the draft nor the dossier changed since a latest snapshot that holds
the dossier), and every reviser ends by running `draft diff` against
it and showing you the result. You can run the same commands yourself:

```bash
python -m chitragupta doctor    # latexdiff is listed; the PDF needs it
python -m chitragupta.draft dossier snapshot content/drafts/dt-overview/survey.md --label "sent to supervisor"
python -m chitragupta.draft dossier versions content/drafts/dt-overview/survey.md
python -m chitragupta.draft diff content/drafts/dt-overview/survey.md --format pdf
python -m chitragupta.draft diff content/drafts/dt-overview/survey.md --against "sent to supervisor" --format pdf
python -m chitragupta.draft diff content/drafts/dt-overview/survey.md --against 2 --format pdf
python -m chitragupta.draft diff content/drafts/dt-overview/survey.md --against old/survey.md --format pdf
```

`snapshot` names a milestone; `versions` lists every snapshot. With no
`--against`, `diff` compares with the latest snapshot; `--against` takes
a label, a number or a file path. Outputs land in
`content/review/<topic>/`: `<stem>.diff.md` and `<stem>.diff.json`, and
with `--format pdf` the redline `<stem>.diff.pdf` (for the draft above,
`content/review/dt-overview/survey.diff.pdf`). With nothing changed the
report says `No changes.`; without latexdiff the report is written and
the command exits 1. [CLI.md](CLI.md#-chitragupta-draft-diff) has every
flag, and [REVIEWER-COPY.md](REVIEWER-COPY.md) shows how each kind of
edit looks in a redline. The diff is a review copy: never gated,
submitted or used as a source.

The webapp takes snapshots of its own, `webapp-bind-*` among them, and
every rollback takes a `before-rollback-*` one; `versions` lists them
like any other, and the next section says what they are for.

Agent runs leave **`agent-run` checkpoints**. A skill takes one when it
opens (`dossier init`, or `mark-revision` when nothing changed since the
latest snapshot) and one when it closes (`draft tokens mark`); the webapp
takes one when each agent turn starts and ends. Each is taken only inside
a harness session, so the same command run by hand starts no run; an end
with nothing changed is skipped. `versions` hides them and counts them;
`--all` lists them, and `--json` always does. They are snapshots like any
other, so `diff --against` and a rollback take them too.

The same moments record who wrote what, in the dossier's `authorship/`
folder, and so do every other snapshot, a Save, a rollback and a carry.
`review authorship` reads that record ([REVIEW.md](REVIEW.md)). A
snapshot you take while a run is open ends it: what the run writes after
that counts as yours. A rollback gives each word back to whoever wrote it.
For a draft older than this record, or a text you pasted in, say who wrote
it with `dossier declare-author` ([CLI.md](CLI.md#-declaring-an-author)).

The report ties each changed section to the `revisions.md` entries that
explain it, and lists under `## Needs a log entry` any section none
does. An entry starts with its date and ends with a `Sections:` line
naming sections by heading text or number; a `.tex` draft's go by title.
A heading containing a comma must be named by number (in a `.tex` draft,
expect it under `## Needs a log entry`):

```text
2026-11-13 -- shortened the background at the supervisor's request;
merged the two synchronisation paragraphs; no citation changed.
Sections: 2. Background, 4.1 Synchronisation
```

### ↩ Rolling back a webapp session

The webapp's agent may write one draft once you bind it, by pressing
**Hand to agent** in the draft's toolbar or answering a card *For this
draft* ([APPROVAL-MODEL.md](APPROVAL-MODEL.md)). The button then becomes
a menu, **Agent writes ▾**. Its **Roll back…** puts that draft back as it
was at the bind: one click undoes everything the agent did to it since.
The menu is on the bound draft's toolbar only, so open that draft first;
the Agent pane's header names it and links to it.

**At the bind.** Before the agent can write, the server takes a
`webapp-bind-<date>-<time>-<hex>` snapshot. Like every snapshot, it
holds the dossier's top-level files (`evidence.md`, `sections.md`,
`steering.md`, `scope.md` and the rest; not `versions/`).
Binding the same draft again in the same conversation reuses it.

**At the rollback.**

1. The present state is saved first, as a `before-rollback-*`
   snapshot with the dossier, so a rollback can itself be undone.
2. The draft, each figure and each dossier file the bind snapshot holds
   are written back, byte for byte.
3. Nothing is deleted. A figure or dossier file created since the bind
   stays on disk, and the conversation lists it under what was left.
4. The draft is gated again, and the gate mark beside its name in the
   Agent pane's header follows.

The agent is not told. The conversation shows a rollback item, and
**Tell the agent** fills the prompt box for you to send. A stale
whole-file `Write` from the agent cannot undo the rollback: Claude Code
refuses to write a file changed since it last read it.

**When it is refused.** The webapp answers with the reason, and changes
nothing, when:

- a turn is running, a card is waiting, or a background subagent (a
  Codex child thread) is still running, since any of them could write
  the draft mid-restore;
- no draft is bound;
- the draft did not exist when you bound it: there is nothing to return
  to, and its own `mark-revision` snapshots are its history;
- the draft has been deleted since: the present state cannot be saved
  first.

**How a rollback differs from a snapshot.**

| | A snapshot (`dossier snapshot`, `mark-revision`) | A rollback |
| --- | --- | --- |
| What it does | Copies the draft and its figures into `versions/`, read only | Writes a saved state back over the live draft |
| Changes the draft | Never | Yes: it is the only thing here that does |
| Holds the dossier | Yes, its top-level files | Restores the dossier's top-level files too |
| Who runs it | You or a skill, from the command line | You: `draft dossier rollback --force`, which asks you every time an agent runs it, or a confirmed click in the webapp |
| Undo | Nothing to undo | The `before-rollback-*` snapshot it takes first |
| Deletes | Nothing | Nothing; files created since the bind are left and listed |

A snapshot is a record you compare against (`draft diff --against`); a
rollback is the one action that uses a record to change the draft.

### 📚 Re-grounding after the corpus moves

Re-grounding is the reviser loop entered from the drift report instead
of a request, with no new machinery. It reads `status <draft> --json`
and refuses to proceed when `corpus_available` is false. A **missing**
citekey is repaired by citing a paper that supports the claim or
dropping the claim, only in the sections named. A **candidate** is
pursued only where it bears on the sub-theme in play, reached with
`evidence` instead of `search`, since the report already holds the
citekey. A **reconsider** entry is shown with its reason and reopened
only if that reason has stopped holding.

Then the fingerprint is re-stamped and the gate runs. The gate decides,
because `missing` comes from the dossier and only `citation_gate` reads
the draft body. Re-grounding promises an empty `missing` list, and
deliberately not an empty `candidates` list: silencing candidates by
writing them into `rejected.md` would turn a title into a permanent
judgment, the same objection that rules out a `triage` stage
([REJECTION.md](REJECTION.md)).

### 🔁 Swapping a renamed citekey

A **renamed** entry needs no search and no judgement: the ledger already
holds the replacement. The full sequence, from a re-import to a pruned
ledger:

```bash
# 1. Corpus layer: read the new bib. The stale line names the new key.
chitragupta corpus sync

# 2. Which drafts cite a renamed or stale key, and the command to run.
chitragupta draft dossier status --all

# 3. Swap every recorded rename in one draft and its dossier.
chitragupta draft dossier apply-renames content/drafts/dt/survey.md

# 4. Only when step 3 printed it: a renamed paper's PDF changed, so its
#    quotes were taken from different text.
chitragupta review quotation content/drafts/dt/survey.md

# 5. The gate decides, then record the new text.
chitragupta draft gate content/drafts/dt/survey.md
chitragupta draft dossier stamp content/drafts/dt/survey.md

# 6. Corpus layer: drop the old rows. The renames outlive them.
chitragupta corpus sync --remove-stale
```

What each step prints, from a real run:

```text
$ chitragupta corpus sync
  stale   lehner_pattern_2023-1 (no longer in bibliography.bib; renamed to lehner_pattern_2023, same PDF)
  ...
    Drafts and dossiers citing these: chitragupta draft dossier status --all

$ chitragupta draft dossier status --all
  dt/survey
    1 citekey(s) renamed; swap them with `chitragupta draft dossier apply-renames content/drafts/dt/survey.md`:
      lehner_pattern_2023-1 -> lehner_pattern_2023 (same PDF)  cited in: 1. Patterns

$ chitragupta draft dossier apply-renames content/drafts/dt/survey.md
renamed lehner_pattern_2023-1 -> lehner_pattern_2023 in 3 file(s)

$ chitragupta draft gate content/drafts/dt/survey.md
OK    content/drafts/dt/survey.md: 2 citation(s), all verified against the ledger.
```

`apply-renames` swaps the key in the draft, `evidence.md`, `sections.md`
and `rejected.md` (so a declined paper stays declined), and appends one
`revisions.md` entry with a `Sections:` line. A rejected key whose new
key the draft cites or `evidence.md` keeps is removed from `rejected.md`
rather than swapped, since it rejected a duplicate of a paper the draft
stands on, and that entry names it. It writes all of them or
none: each file goes to a temporary file first, so a write that fails
midway leaves the draft and its dossier as they were. It never invents the new
key: it follows the recorded chain (`a -> b -> c`) to a key the gate
accepts, and matches a key only where no character a citekey may hold
touches it, so `smith2020.v2` is left alone when `smith2020` is renamed.
A key it cannot swap (a chain that loops, or a replacement that is not
a parsed ledger row) is named on stderr and left for re-grounding to
treat as missing; the rest are still swapped, and it exits 1. Steps 1
and 6 can be one run if you pass `--remove-stale` at step 1: the order
of the rest does not change.

### ⚙ The scoped default, and the way out of it

Steps 3–5 are an economy, and an economy can start reading as a rule
about what the user may ask for. Whether a revision touches one
sub-theme is a judgment about someone else's draft, and
[SOUL.md](../SOUL.md) puts "let a machine outrank a human on a judgment
call" under what this assistant will not do.

So the way out is a second skill, `corpus-reviser`, which re-searches
every sub-theme the dossier records (the queries in `retrieval.md`, or
the headings in `sections.md`) and reads the whole draft. It is invoked
when the user asks for it, when an agreed scope change invalidated the
old queries, or when the draft is re-targeted at a different reader. Its
cost is stated and written into `revisions.md` before the first search
([GENRE.md](GENRE.md#-revising-widely-corpus-reviser)).

**Why a separate skill and not a mode.** A split only enforces anything
if it removes a capability. `draft-reviser` contains no instructions for
a wide search, so following it cannot produce one by drift, which is the
strongest enforcement available for a rule that must not become a gate.
It also makes the expensive path something the user opts into by name.
The same test is why re-grounding is *not* a third skill: its cost is
bounded by the queries already in `retrieval.md`, so splitting it out
would remove no dangerous capability while duplicating the repair loop.

The guardrail that remains is **never re-run the genre skill**, which
discards the dossier and pays to rediscover a worse version of it. A
wide re-search keeps and honours `rejected.md`, the reader and the
glossary, and still edits section by section, because wide *search* does
not imply wide *rewrite*. Nothing enforces any of this: the only
mechanical gate is `citation_gate`, and a token-economy heuristic does
not earn one.

### 🔗 Section anchors

`sections` extracts the outline from the draft itself, so it cannot go
stale and survives hand edits. It skips code first: a `# Step 1` comment
in a fenced block would otherwise read as a heading and cut a code block
in half. Markdown fences (``` and `~~~`) and LaTeX
`verbatim`/`lstlisting`/`minted` environments are both tracked.

## 💾 Backup and restore

`content/dossiers/` is gitignored, like `content/drafts/` and
`content/rendered/`, because `evidence.md` quotes copyrighted sources.
The only committed dossiers are real runs' records: the four samples
under `docs/examples/sample-project/content/dossiers/dt-overview/`, and
one per harness example under `docs/examples/codex/` and
`docs/examples/opencode/`. A dossier assembled for show would be a
reconstruction posing as a record.

What replaces version control is `python -m chitragupta.draft dossier
export` and `restore`. Archive paths are relative to `content/`, so a
bundle restores into a project whose `[content].dir` points elsewhere.
Restore is a dry run unless `--force`, and an unsafe member refuses the
whole archive, because a partial restore looks like it worked. A bundle
carries neither `content/ledger.sqlite` (regenerable by `sync`) nor
`papers/bibliography.bib`, which is your reference manager's and not
this pipeline's to own; on a machine with no corpus the gate cannot
verify anything until `sync` has run.
[MIGRATION.md](MIGRATION.md) has the commands, what a bundle holds, how
restore protects you, and how to move a project.

### 🔀 Snapshot, mark-revision and export compared

Three commands keep a copy of a draft, and they are for different jobs.
A snapshot and `mark-revision` are **undo and compare points inside the
project**; an export is a **backup outside it**.

| | `dossier mark-revision` | `dossier snapshot --label` | The webapp's own snapshots | `dossier export` |
| --- | --- | --- | --- | --- |
| What it is for | Starts a revision pass: a boundary in `retrieval.md` and a version to compare against | A named milestone you choose | A safety copy before the webapp changes something | A backup you can keep elsewhere and restore from |
| Who runs it | A reviser skill, once per pass; you can run it too | You | The webapp, on its own | You |
| When it is taken | Skipped if the draft and the dossier's files (`retrieval.md` aside) are unchanged since the latest snapshot, and it holds the dossier | Always | When you hand a draft to the agent (`webapp-bind-*`), before a Save over bytes it did not write (`webapp-edit-*`), before each authored write (`webapp-<row>-*`), and before a carry or its Undo, from the webapp or `draft carry --apply` (`carry-before-*`, `undo-carry-before-*`) | When you run it |
| The draft file | Yes | Yes | Yes | Yes |
| Figure `.tex` and `.txt` | Those a marker in the draft names, at that moment | Same | Same | Naming a draft: those its markers name. Naming a topic or nothing: every file under `drafts/` |
| Dossier top-level files (`evidence.md`, `rejected.md`, `math.md`, `scope.md`, `provenance.json`, ...) | Yes | Yes | Yes | Yes |
| Dossier subfolders (`versions/`, `carries/`) | No | No | No | Yes: the dossier is walked in full |
| Review reports, `<stem>.accepted.json` included | No | No | No | The `.md` and `.json` files; `--with-rendered` adds the rest of `review/` and `rendered/` |
| Other drafts of the topic | No | No | No | Yes, when you name the topic or nothing |
| Where it lives | The dossier's `versions/`, numbered | The same, with your label | The same | A `.tar.gz` where you put it |
| What you do with it | `draft diff --against`, or roll back to it | Same | Same | `dossier restore`, a dry run unless `--force` |

What follows from the table:

- **A snapshot does not survive losing the project.** It lives in the
  dossier, inside the project. Export before anything that cannot be
  undone from inside it.
- **Every snapshot that holds a dossier can be rolled back to**
  ([Rolling back to any version](#-rolling-back-to-any-version)). A
  version with no dossier copy, as an older release's `snapshot
  --label` and `mark-revision` wrote, is refused; `draft diff` still
  compares against it.
- **A rollback does not bring back review reports.** A snapshot holds
  no `review/` file, so `<stem>.accepted.json` and the reports stay as
  they are; only an export keeps them.
- **Neither keeps** the ledger, `content/parsed/`, `papers/bibliography.bib`,
  `content/specs/`, `content/acronyms.toml`, `content/seed_topics.toml`,
  `content/verbatim_allowlist.toml`, `content/tldr/`,
  `content/style-notes/` or `config.toml`
  ([MIGRATION.md](MIGRATION.md#what-stays-out-of-the-bundle) lists them).
- **An export refuses a symlink.** A bundle holds only files, and
  `restore` refuses an archive with a link in it, so `export` names the
  linked file and writes nothing. Replace the link with the file.

### ⏪ Rolling back to any version

`draft dossier rollback <draft> <version>` puts a draft, the figures it
names and its dossier's top-level files back as a version holds them.
The version is a number, a label or a directory name, as `draft diff
--against` takes it; `dossier versions` lists them.

```bash
chitragupta draft dossier rollback content/drafts/survey.md "sent to supervisor"          # what it would write
chitragupta draft dossier rollback content/drafts/survey.md "sent to supervisor" --force  # write it
```

Without `--force` it is a dry run: it lists every file it would write
and every file made since that it would leave, and writes nothing. With
`--force` it first takes a `before-rollback-<date>-<time>-<hex>`
snapshot of the present state, so the rollback can itself be rolled
back, then writes the files back byte for byte. It deletes nothing. A
version that holds no dossier copy is refused.

`--force` overwrites what you wrote, so the terminal policy asks a
person every time an agent runs it, as for `dossier restore --force`.
In the webapp it is **Backup › Roll back**, whose confirmation lists
each file it overwrites.

## 📦 Carrying a section to another draft

**Webapp twin:** [Carrying a section in the webapp](web/DRAFT-ITERATION.md#-carrying-a-section-to-another-draft).

`draft carry` copies or moves a section, or a run of whole blocks, from
one Markdown draft into another, with what the text depends on: each
citekey's `evidence.md` block byte for byte, figure and image files,
`math.md` rows, glossary terms and the outline entry. A paper the target
had rejected is reopened there, with the earlier reason logged in
`revisions.md`.

```bash
chitragupta draft carry content/drafts/dt-overview/survey.md \
    content/drafts/dt-overview/staleness-chapter.md \
    --section "2. Keeping the twin true" --after "3.2 Definitions"          # what it would do
chitragupta draft carry ... --apply                                         # do it
chitragupta draft carry ... --apply --move                                  # and take it out of the source
```

It is a dry run until `--apply`. The composed drafts are gated in
memory before anything is written, each draft written is snapshotted
first (`carry-before-*`), and a carry record in the target's
`carries/` lists every file it wrote, so the webapp's Undo can put back
exactly those files while they are unchanged. No command undoes a
carry. A carry is all or nothing, even across a crash: a failure before
it commits writes nothing and leaves no record, and after it the carry
stands, with any file it could not yet place finished by the next carry
or Undo on these drafts, or the next webapp start (exit 3 until then).
Only a person applies one: the terminal policy lets an agent run the
dry run, `--move` or not, and asks a person every time for `--apply`.
`--ref "table strategies=leave"` answers one brought block, as the
webapp's ticks do.

[CARRY-TEXT.md](CARRY-TEXT.md) has what travels, file by file, the
choices and their defaults, Undo and the refusals;
[CLI.md](CLI.md#-chitragupta-draft-carry) has every flag.

## 🚫 What this deliberately does not do

**It is not a gate and it takes no lock.** Nothing in
`chitragupta/core/draft/dossier/` blocks a draft or writes to the corpus layer.
A missing, stale or hand-edited dossier degrades the next revision's
efficiency and can never make a draft wrong.

**It does not verify that a dossier matches its draft.** The reviser
rebuilds the section map from the draft instead of trusting the file,
and `chitragupta/core/review/citation_provenance.py` reconciles a draft
against its sources independently.

**It does not itself cut what enters the orchestrator's context.**
Trimming what retrieval returns was built and withdrawn
([REJECTION.md](REJECTION.md)). What works is the subagent boundary: one
subagent per sub-theme on a broad topic, keeping only the kept-evidence
packet. The dossier handles the structural cost by avoiding a re-run.

**It does not measure token counts directly.** `retrieval.md` records
each retrieval call's character payload, enough to compare runs but not
to price a whole draft. The estimates in
[TOKENS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOKENS.md)
remain estimates.
