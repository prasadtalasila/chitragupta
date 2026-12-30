# ✍ Iterating on a draft

**Webapp twin:** [Iterating on a draft in the webapp](web/DRAFT-ITERATION.md).

Status: **implemented.**

How a draft is revised weeks later without re-running the pipeline that
produced it, and why the commands work as they do. **To change a draft
now, follow the walkthrough in
[WRITING-PROCESS.md](WRITING-PROCESS.md#-phase-3-revise-a-draft);** to
edit it yourself, [USER-EDITS.md](USER-EDITS.md). Every flag is in
[CLI.md](CLI.md#-chitragupta-draft-dossier).

## ⚖ The asymmetry

The citation gate, `draft references`, `render` and `review provenance`
do not care *how* a draft was written. Hand them last month's `.md` file
and they work.

The drafting layer is the exception. A genre skill produces the draft
and also the judgment behind it: the sub-themes, which of fifteen
retrieved candidates were kept and why the rest were not, who the reader
is, which definition of a contested term was settled, and what the user
asked for in chat. Without a record on disk all of that is lost when the
conversation ends, and "shorten section 3" would cost a full re-run. The
dossier is that record, and everything here works from it.

## ⚡ Where the tokens go

Context an orchestrator holds is re-sent on every remaining turn of the
run; a subagent's is paid for once, because it is discarded when the
subagent returns
([TOKENS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOKENS.md)
has the accounting). Four things swell the first: rejected candidates
that stay resident, fan-out packets held across phases, whole-file
rewrites, and **no revision path at all**. The dossier and
`draft-reviser` exist to remove the fourth.

## 🗂 The dossier

[DOSSIER.md](DOSSIER.md) has the format: each file, the `claim:`/`quote:`
contract, how `sections.md` is derived, and the two fingerprints. This
page covers what to *do* with one.

## 🤖 Dispatching from the dossier

`dossier brief` lets a subagent read the dossier, so the orchestrator
does not paste the same text into its prompt. `deep-research` Phase 4
writes the section to citekey plan into `sections.md`, and Phase 5
dispatches one writer per section with one line:

```bash
Your evidence: python -m chitragupta.draft dossier brief <draft> --section "2. Failure modes"
```

Pasted into the prompts, the evidence would be *output*, at 5x a cached
input token: an estimated 16k input-token equivalents for the phase,
against ~0.8k this way. Counted on the shipped example report against the
real 501-paper corpus, **15,660 characters of evidence become 901
characters of dispatch line**
([TOKENS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOKENS.md#-the-dispatch-payload-measured-on-real-material)).

- **It is addressed by section, not by a citekey list**, which would
  exist in two places that can disagree. Matching ignores numbering, and
  **an ambiguous name matches nothing**: a wrong match comes back as
  fluent, correctly cited prose on the wrong subject, which no later
  check catches.
- **It cannot be skipped quietly.** `brief` exits 1 when nothing resolves
  and names every citekey with no block; `--check` finds that out before
  any writer runs.
- **It does not shrink what the orchestrator already carries.** Packets
  returned in Phase 2 stay in its context. Letting each interviewer write
  its own file would avoid that at the cost of **one writer, one
  record**, a trade rejected in
  [TOKENS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOKENS.md#-the-one-way-to-cut-residency-and-what-it-would-cost);
  the three subagent definitions declare no `Write` tool.

Nothing in `brief` is specific to `deep-research`.

## 📉 Drift across every dossier

A sync adds papers and `--remove-stale` drops them, and every draft
written before that moment silently drifts. `draft dossier status --all`
is one report over every dossier, always exiting 0, because "some drafts
have drifted" is the normal state of a live corpus. `sync` reads no draft
or dossier: it records the keys it found stale and the renames it
recognised in the ledger ([CLI.md](CLI.md#-when-a-citekey-is-renamed)).
This sweep reports the drafts that cite them, before `--remove-stale`
prunes the rows as well as after. The citation gate already fails on a
stale key while its row is kept: if the export was cut short, export
again and sync, and the key is citable again with nothing lost.

### ⚖ Two findings, and they are not the same kind of thing

Defects and decisions are never collapsed into one "drift" number,
because the defects would hide inside the offers.

| Finding | What it is | What it costs to ignore |
| --- | --- | --- |
| **Missing**: a cited citekey that has left the ledger, no longer parses, or that the last sync found gone from the bib | a defect | the draft cites a paper the corpus no longer has, or soon will not; the citation gate fails on it, from the sync that found it gone and not only once the row is pruned |
| **Renamed**: a cited citekey sync recorded as replaced by another key for the same paper | a mechanical fix | the same as missing; [`apply-renames`](#-swapping-a-renamed-citekey) swaps it without a search |
| **Unresolved collection**: a recorded `--collection` value that no longer names a collection, where `scope.md`'s does not either | a scope to re-choose | the queries it scoped are left out of the candidate search |
| **Candidate**: a newly reachable paper the dossier never weighed | a decision | nothing, until the sub-theme it bears on is revised |

**Missing is computed from `evidence.md` and `sections.md`, not from
`rejected.md`**: a paper the draft turned down vanishing is a non-event.
A key the last sync found stale is also missing wherever the draft's own
text cites it. Each missing citekey is reported with the sections that
cite it.

**Candidates are matched against the queries in `retrieval.md`.** Each
recorded query is re-run against the current corpus, and anything in its
top 15 that the dossier never mentioned is a candidate. Fifteen is
`survey-writer`'s own `--k 15`, so a paper surfaces if and only if the
original search would have shown it. Everything in `rejected.md` is
subtracted first, so declined papers are not re-judged.

### 💡 The third list, and why it is not drift

A declined paper the queries still reach is reported as `reconsider`,
with its recorded reason, because only the reason tells "the corpus had
nothing better" from "off-topic". **It does not count as drift**: every
dossier that ever declined a paper would otherwise read as permanently
stale. The terminal prints it only beside a real finding; `--json` always
carries it. A citekey both cited and rejected is treated as cited.

### 🔎 Why the new papers are not found with `search()`

A report must not change what it reports on. `retrieve search` saves its
index cache, so after a sync the sweep would rewrite
`content/retrieval_index.json` every time. The sweep ranks the same way
but reads the cache, tokenizes stale entries in memory and writes nothing
back, and it opens the ledger read-only. A test pins
`content/ledger.sqlite` and `content/retrieval_index.json` as
byte-identical after a scan. Repeating work the next search will do is
the price; [PERFORMANCE.md](PERFORMANCE.md#-what-a-drift-sweep-costs)
has it, measured.

### 🏷 Unknown is not the same as absent

With no readable ledger the sweep says the result is unknown, not
"current", and still exits 0.

### ⌨ `--json`, and who it is for

`--all --json` gives, per dossier, the recorded and current
fingerprints, `missing` as citekey to citing sections, `renamed`,
`candidates` with title and the queries that surfaced them, and
`reconsider` with the recorded reason. Its reader is usually a
re-grounding pass, which branches on the contents, not the exit status.

## ✍ Revising a draft

`draft-reviser` reads the dossier instead of the corpus:

1. `dossier status <draft>`: what is on disk, has the corpus moved, and
   has the *draft* moved since the last `dossier stamp`? A changed draft
   surfaces findings, offered one at a time
   ([USER-EDITS.md](USER-EDITS.md)). Then `scope.md` and `steering.md`,
   and `dossier mark-revision <draft>` before any retrieval or edit, so
   that `retrieval.md` can tell two same-day revisions' costs apart and
   there is a version to compare with.
2. Check the request against the recorded scope. One that contradicts it
   is a scope change, raised with you.
3. `dossier sections <draft>`: heading to line range.
4. Re-search only if the change opens new ground, consulting
   `rejected.md` first.
5. Read and edit *only* the affected sections.
6. Write back whatever changed: `evidence.md`, `rejected.md`,
   `sections.md`, `math.md`, and an entry in `revisions.md` and
   `steering.md`.
7. Gate, rebuild references, re-render, and `dossier stamp <draft>` after
   the gate passes, so a failing draft is never stamped.

It ends with the prose check, the verbatim scan and `draft diff`, none of
which blocks. Steps 3 and 5 save output tokens (a scoped edit replaces an
estimated ~4.6k-token whole-file rewrite); steps 1, 2 and 4 save input
tokens (no retrieval pass in the common case).

### 📝 The copy-edit pass, and the entry it leaves

A grammar pass, spelling fix, dialect conversion or style rephrasing
edits every section and is still cheap, because it skips retrieval
entirely: a copy-edit that needs a search has stopped being one.

It leaves one `revisions.md` entry naming the convention applied, for
example "converted to en-GB per `scope.md`'s `language:` (-ise, -our,
-re); no claim, citation or section order changed", ending like every
entry with a `Sections:` line (see [Reviewing a
revision](#-reviewing-a-revision)).

**It carries no evidence delta.** `evidence.md`, `rejected.md` and
`sections.md` describe the draft's relationship to the corpus, which a
wording change does not move; recording a change would mislead the next
revision, which trusts them. It may write two other files: `scope.md`'s
`language:` line, when the pass settles the dialect, and `math.md`, whose
rows are keyed on exact text a rewording can change.

### 🔀 Reviewing a revision

Every `mark-revision` keeps a numbered snapshot (unless nothing changed
since the latest), and every reviser ends by running `draft diff` against
it and showing you the result. You can run the same commands:

```bash
python -m chitragupta.draft dossier versions content/drafts/dt-overview/survey.md
python -m chitragupta.draft diff content/drafts/dt-overview/survey.md --format pdf
```

[REVIEWER-COPY.md](REVIEWER-COPY.md) has how to name a snapshot, choose
what to compare with, and read the report and the redline. The diff is a
review copy: never gated, submitted or used as a source.

**The `Sections:` line.** The report ties each changed section to the
`revisions.md` entries that explain it, and lists under `## Needs a log
entry` any section none does. An entry starts with its date and ends with
a `Sections:` line naming sections by heading text or number; a `.tex`
draft's go by title. A heading containing a comma must be named by number
(in a `.tex` draft, expect it under `## Needs a log entry`):

```text
2026-11-13 -- shortened the background at the supervisor's request;
merged the two synchronisation paragraphs; no citation changed.
Sections: 2. Background, 4.1 Synchronisation
```

**When a skill finishes**, its last command (`draft tokens mark`) keeps
one snapshot, `skill-<name>-*`, unless nothing changed since the latest.
So you can still go back to a first draft after editing it in your own
editor. A webapp turn keeps none. To go back past a turn, roll back to an
earlier snapshot, or take one yourself with `dossier snapshot --label`
when you like a result.

**A skeleton keeps two snapshots**, `skeleton` as the skill wrote the
points and `skeleton-edited` as you left them. Rolling back to either puts
the draft at that stage again
([DOSSIER.md](DOSSIER.md#the-two-snapshots)).

**`agent-run` snapshots from an older release** are listed until the next
agent run on that draft. That run first records who wrote what in them,
then deletes them, and says how many. To keep one, `dossier export` the
draft before you run an agent on it.

**Who wrote what.** The start and end of a skill or a webapp turn, every
snapshot, a Save, a rollback, a carry and its Undo add to the record in
the dossier's `authorship/` folder, which `review authorship` reads
([REVIEW.md](REVIEW.md)). A run whose start was not recorded counts as
yours, and a snapshot you take while a run is open ends it: what the run
writes after that counts as yours. A rollback gives each word back to
whoever wrote it. For a draft older than this record, or a text you
pasted in, say who wrote it with `dossier declare-author`
([CLI.md](CLI.md#-declaring-an-author)).

### ↩ Rolling back a webapp session

The webapp's agent may write one draft once you bind it, by pressing
**Hand to agent** in the draft's toolbar or answering a card *For this
draft* ([APPROVAL-MODEL.md](APPROVAL-MODEL.md)). The button then becomes
a menu, **Agent writes ▾**, on the bound draft's toolbar only. Its
**Roll back…** undoes everything the agent did to that draft since the
bind.

While the draft is bound, the webapp shows it, its skeleton and the four
dossier files a person may edit in Read only, in every tab. **Take back**
gives Edit back
([web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md#-while-the-agent-holds-the-draft)).

**At the bind**, before the agent can write, the server takes a
`webapp-bind-<date>-<time>-<hex>` snapshot of the draft, its figures and
the dossier's top-level files. Binding the same draft again in the same
conversation reuses it.

**At the rollback**, the present state is saved first as a
`before-rollback-*` snapshot, so a rollback can itself be undone. The
draft, each figure and each dossier file the bind snapshot holds are then
written back, byte for byte. Nothing is deleted: a file created since the
bind stays on disk, and the conversation lists it. The draft is gated
again, and the gate mark in the Agent pane's header follows.

The agent is not told. The conversation shows a rollback item, and
**Tell the agent** fills the prompt box for you to send. A stale
whole-file `Write` from the agent cannot undo the rollback: Claude Code
refuses to write a file changed since it last read it.

**It is refused**, with the reason and nothing changed, when:

- a turn is running, a card is waiting, or a background subagent (a
  Codex child thread) is still running, since any of them could write
  the draft mid-restore;
- no draft is bound;
- the draft did not exist when you bound it: there is nothing to return
  to, and its own `mark-revision` snapshots are its history;
- the draft has been deleted since: the present state cannot be saved
  first;
- a carry, Undo or rollback is still writing one of its files, or left
  one unfinished that cannot be finished.

### 📚 Re-grounding after the corpus moves

Re-grounding is the reviser loop entered from the drift report instead
of a request. It reads `status <draft> --json` and stops when
`corpus_available` is false. A **renamed** key is swapped first, and an
**unresolved collection** re-chosen with you before any search. A
**missing** citekey is repaired by citing a paper that supports the claim
or dropping the claim, only in the sections named. A **candidate** is
pursued only where it bears on the sub-theme in play, with `retrieve
evidence` instead of `search`, since the report already holds the
citekey. A **reconsider** entry is shown with its reason and reopened
only if that reason has stopped holding.

Then the gate runs, and once it passes the corpus fingerprint is
re-stamped. The gate decides, because `missing` comes from the dossier
and only the gate reads the draft body. Re-grounding promises an empty
`missing` list, and not an empty `candidates` list: silencing candidates
by writing them into `rejected.md` would turn a title into a permanent
judgment ([REJECTION.md](REJECTION.md)).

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

Steps 1 and 6 can be one run if you pass `--remove-stale` at step 1. What
steps 2 and 3 print, from a real run:

```text
$ chitragupta draft dossier status --all
  dt/survey
    1 citekey(s) renamed; swap them with `chitragupta draft dossier apply-renames content/drafts/dt/survey.md`:
      lehner_pattern_2023-1 -> lehner_pattern_2023 (same PDF)  cited in: 1. Patterns

$ chitragupta draft dossier apply-renames content/drafts/dt/survey.md
renamed lehner_pattern_2023-1 -> lehner_pattern_2023 in 3 file(s)
```

`apply-renames` swaps the key in the draft, `evidence.md`, `sections.md`
and `rejected.md` (so a declined paper stays declined), and appends one
`revisions.md` entry with a `Sections:` line.

- A rejected key whose new key the draft cites or `evidence.md` keeps is
  removed from `rejected.md` instead of swapped, since it rejected a
  duplicate of a paper the draft stands on, and the entry names it.
- It writes all the files or none: a write that fails midway leaves the
  draft and its dossier as they were.
- It never invents the new key: it follows the recorded chain
  (`a -> b -> c`) to a key the gate accepts, and matches a key only as a
  whole, so `smith2020.v2` is left alone when `smith2020` is renamed.
- A key it cannot swap (a chain that loops, or a replacement that is not
  a parsed ledger row) is named on stderr and left for re-grounding to
  treat as missing. The rest are still swapped, and it exits 1.

### ⚙ The scoped default, and the way out of it

Steps 3 to 5 are an economy, not a rule about what you may ask for: how
wide a revision should be is your judgment. The way out is a second
skill, `corpus-reviser`, which re-searches every
sub-theme the dossier records (the queries in `retrieval.md`, or the
headings in `sections.md`) and reads the whole draft. It is invoked when
you ask for it, when an agreed scope change invalidated the old queries,
or when the draft is re-targeted at a different reader. Its cost is
stated and written into `revisions.md` before the first search
([GENRE.md](GENRE.md#-revising-widely-corpus-reviser)).

**Why a separate skill and not a mode.** `draft-reviser` contains no
instructions for a wide search, so following it cannot produce one by
drift, which is the strongest enforcement available for a rule that must
not become a gate. It also makes the expensive path something you opt
into by name. Re-grounding is *not* a third skill, because its cost is
already bounded by the queries in `retrieval.md`.

The guardrail that remains is **never re-run the genre skill**, which
discards the dossier and pays to rediscover a worse version of it. A
wide re-search honours `rejected.md`, the reader and the glossary, and
still edits section by section. Nothing enforces any of this: a
token-economy heuristic does not earn a gate.

### 🔗 Section anchors

`dossier sections` extracts the outline from the draft itself, so it
cannot go stale and survives hand edits. It skips Markdown fences (```
and `~~~`) and LaTeX `verbatim`, `lstlisting` and `minted` environments,
so a `# Step 1` comment in a code block is not a heading.

## 💾 Backup and restore

`content/dossiers/` is gitignored, like `content/drafts/` and
`content/rendered/`, because `evidence.md` quotes copyrighted sources.
The only committed ones are real runs' records, under `docs/examples/`.

`draft dossier export` and `restore` replace version control. Restore is
a dry run unless `--force`, and an unsafe member refuses the whole
archive, because a partial restore looks like it worked. A bundle carries
no ledger and no bibliography, so on a machine with no corpus the gate
cannot verify anything until `sync` has run. [MIGRATION.md](MIGRATION.md)
has the commands, what a bundle holds, and how to move a project.

### 🔀 Snapshot, mark-revision and export compared

A snapshot and `mark-revision` are **undo and compare points inside the
project**; an export is a **backup outside it**. The last column is a
whole draft's export. `dossier export <draft> --at <version>` instead backs
up what one snapshot holds, with the authorship record up to it
([MIGRATION.md](MIGRATION.md#one-version-alone)).

| | `dossier mark-revision` | `dossier snapshot --label` | Automatic snapshots | `dossier export` |
| --- | --- | --- | --- | --- |
| What it is for | Starts a revision pass: a boundary in `retrieval.md` and a version to compare against | A named milestone you choose. With `--new-revision` it starts a revision pass too | A safety copy before something is overwritten, or a skill's result | A backup you can keep elsewhere and restore from |
| Who runs it | A reviser skill, once per pass; you can run it too | You | The webapp, a carry, a rollback or a finished skill, on its own | You |
| When it is taken | Skipped if the draft, its figures and the dossier's files (`retrieval.md` aside) are unchanged since the latest snapshot, and it holds the dossier | Skipped in the same case, but only when that latest snapshot is one you named and no agent's run is open on the draft. It then names that snapshot, and `--new-revision` still starts the pass | Always, but a skill's is skipped as `mark-revision`'s is | When you run it |
| Figure `.tex` and `.txt` | Those a marker in the draft names, at that moment | Same | Same | Naming a draft: those its markers name. Naming a topic or nothing: every file under `drafts/` |
| Dossier top-level files | Yes | Yes | Yes | Yes |
| Dossier subfolders (`versions/`, `carries/`, `authorship/`) | No | No | No | Yes |
| Review reports, `<stem>.accepted.json` included | No | No | No | The `.md` and `.json` files; `--with-rendered` adds the rest of `review/` and `rendered/` |
| Other drafts of the topic | No | No | No | Yes, when you name the topic or nothing |
| Where it lives | The dossier's `versions/`, numbered | The same, with your label | The same | A `.tar.gz` where you put it |
| What you do with it | `draft diff --against`, or roll back to it | Same | Same | `dossier restore`, a dry run unless `--force` |

The automatic ones, by label:

| Label | Taken before |
| --- | --- |
| `webapp-bind-*` | the agent may write the draft you handed it |
| `webapp-edit-*` | a Save, of the draft or a dossier file, over bytes the webapp did not write |
| `webapp-<command>-*` | a write you confirmed in the webapp, by its command, such as `webapp-apply-renames-*`; an older snapshot may carry a number instead |
| `before-rollback-*` | a rollback |
| `carry-before-*`, `undo-carry-before-*` | a carry or its Undo, in each draft it writes |
| `cli-style-fix-*` | `draft style fix` |

One is taken after instead of before: `skill-<name>-*`, when a skill
finishes.

What follows:

- **A snapshot does not survive losing the project.** Export before
  anything that cannot be undone from inside it.
- **Every snapshot that holds a dossier can be rolled back to.** One
  without, as an older release wrote, is refused; `draft diff` still
  compares against it.
- **A rollback does not bring back review reports.** `<stem>.accepted.json`
  and the reports stay as they are; only an export keeps them.
- **Neither keeps** the ledger, the parsed text, the bibliography, specs,
  acronyms, seed topics, the allowlist, TL;DRs, style notes, style
  preferences or `config.toml` ([MIGRATION.md](MIGRATION.md#what-stays-out-of-the-bundle)
  lists them all).
- **An export refuses a symlink**, naming the file, and writes nothing,
  since `restore` refuses an archive with a link in it.

### ⏪ Rolling back to any version

`draft dossier rollback <draft> <version>` puts a draft, the figures it
names and its dossier's top-level files back as a version holds them.
The version is a number, a label or a directory name; `dossier versions`
lists them.

```bash
chitragupta draft dossier rollback content/drafts/survey.md "sent to supervisor"          # what it would write
chitragupta draft dossier rollback content/drafts/survey.md "sent to supervisor" --force  # write it
```

Without `--force` it lists every file it would write and every file made
since that it would leave, and writes nothing. With `--force` it works as
[in the webapp](#-rolling-back-a-webapp-session): a
`before-rollback-<date>-<time>-<hex>` snapshot first, then every file
back byte for byte, and nothing deleted. The files are written as one
journal transaction, like a carry: a rollback killed part way through is
finished or undone whole by the next carry, Undo or rollback on the
draft, or the next webapp start, and never leaves the draft at one
version and its dossier at another. A rollback first finishes such a
journal left on its own files. It refuses a version that holds no
dossier copy, and any version while a carry, Undo or rollback is still
writing one of the files, or left one it cannot finish.

`--force` overwrites what you wrote, so the terminal policy asks a
person every time an agent runs it, as for `dossier restore --force`.
In the webapp it is **Roll back…** on **Backup › Versions**, whose
confirmation lists each file it overwrites.

### 🔁 Rollback and restore compared

A rollback undoes changes to one draft inside the project. A restore
unpacks a backup file into the project.

| | `dossier rollback` | `dossier restore` |
| --- | --- | --- |
| Reads | A snapshot in the dossier's `versions/` | A `.tar.gz` that `dossier export` made |
| Writes | One draft, its figures and its dossier's top-level files | Everything in the archive: one draft or many, whole dossiers, review reports |
| Safety copy of what it overwrites | A `before-rollback-*` snapshot, always | Every file it would overwrite with other bytes goes first into one new backup file, `drafts-before-restore-<date>.tar.gz`, except renders. The webapp also takes a snapshot of each draft that has a dossier, and leaves out of the file what that snapshot holds: the draft, the figures its text names and the dossier's top-level files |
| Who wrote each word | Goes back to what it was at that version | What the authorship entries give, the archive's being added to the project's. A text neither knows counts its new words as the restorer's |
| After the project is lost | No help: the snapshots are lost with it | Works, if the archive is kept elsewhere |

Both are a dry run unless `--force`, and neither deletes a file made
since. A rollback refuses a version taken of another file of the draft's
name, such as `survey.md`'s for `survey.tex`: roll back the file it was
taken of, or carry the text across. `draft style restore` is unrelated:
it brings back a style finding you dismissed.

## 📦 Carrying a section to another draft

**Webapp twin:** [Carrying a section in the webapp](web/DRAFT-ITERATION.md#-carrying-a-section-to-another-draft).

`draft carry` copies or moves a section, or a run of whole blocks, from
one Markdown draft into another, with the evidence, figures, `math.md`
rows, glossary terms and outline entry the text depends on.

```bash
chitragupta draft carry content/drafts/dt-overview/survey.md \
    content/drafts/dt-overview/staleness-chapter.md \
    --section "2. Keeping the twin true" --after "3.2 Definitions"          # what it would do
chitragupta draft carry ... --apply                                         # do it
chitragupta draft carry ... --apply --move                                  # and take it out of the source
```

It is a dry run until `--apply`, is gated before anything is written,
snapshots each draft it writes, and is all or nothing. Only a person
applies one; only the webapp undoes one. [CARRY-TEXT.md](CARRY-TEXT.md)
has what travels, file by file, the choices and their defaults, Undo and
the refusals.

## 🚫 What this deliberately does not do

- **It is not a gate and it takes no lock.** Nothing here blocks a draft
  or writes to the corpus layer. A missing, stale or hand-edited dossier
  makes the next revision less efficient and can never make a draft
  wrong.
- **It does not verify that a dossier matches its draft.** The reviser
  rebuilds the section map from the draft instead of trusting the file.
- **It does not itself cut what enters the orchestrator's context.**
  Trimming what retrieval returns was built and withdrawn
  ([REJECTION.md](REJECTION.md)). What works is one subagent per
  sub-theme on a broad topic, keeping only the kept-evidence packet.
- **It does not measure tokens.** `retrieval.md` records each retrieval
  call's character payload, enough to compare runs but not to price a
  draft; `draft tokens show` reads what each session spent
  ([CLI.md](CLI.md#-chitragupta-draft-tokens)).
