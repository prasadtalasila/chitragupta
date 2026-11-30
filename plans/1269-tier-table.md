# WA-3: the tier table, every command and mode by what it writes (#1269)

Status: **draft for the owner's approval.** Written 2026-11-30 on
`wa-1269-tiers` at `origin/main` 935025477 (7.4.4). It is #1269's first
task, settled while the PL epic runs (#1260, "Order"), and it is the
table #1261's two allowlists read: the read-only one (#1335) and the
draft session's (#1339).

**Written for** the owner, who approves the table and answers Q1 to Q4,
and for whoever builds #1335, #1339 and #1269 to #1273 from it.

**Not covered here:** the routes themselves, thread safety of in-process
calls (#1269's own plan), the payloads (#1275, #1276), the harness
translation of each entry (#1335, #1340, #1341), and the job runner
(#1271).

## Intent

Put every leaf of `chitragupta --help`, and every mode a flag selects
that changes what the leaf writes, into one of #1269's four tiers, by
measuring what it writes rather than reading its help text. For each
row, say what it reads and writes, whether the read-only agent may run
it, whether the draft session may, the allowlist entry it implies, and
which issue gives it a webapp view. Where a single harness entry cannot
tell a read from a write, say so with every case, and recommend one way
to keep the write out.

## Decisions this plan builds on

Made by the owner; not reopened here.

1. **Four tiers** (#1269, 2026-11-28): read (#1269), regenerable output
   (#1270), pipeline writer (#1271), authored content (#1272).
   **Anything that writes but fits no tier cleanly goes to tier 4.** The
   tier decides the issue that builds a row, `GET` or `POST`, whether
   the agent's allowlist may hold it, and whether the page asks for
   confirmation.
2. **Tier 3 holds only `corpus sync` and `enrich`** (#1269, 2026-11-28),
   run as a subprocess by #1271's job runner; every other route calls
   the core in-process (#1274's comment, 2026-11-28; #1270 and #1271
   revised that day).
3. **`draft dossier stamp` and `mark-revision` are tier 4** bookkeeping
   writes (#1269's worked example; #1272).
4. **An explicit allowlist, one entry per read-only command and mode,
   never a layer or group prefix** (#1261 and #1335, 2026-11-28):
   `Bash(python -m chitragupta.corpus ledger:*)`, not
   `Bash(python -m chitragupta.corpus:*)`. File reads are scoped to
   `Read(./content/**)`.
5. **Modes a flag selects are open** (#1261 and #1335, 2026-11-28).
   Three options were looked at and none accepted: a read-only entry
   point with a core read-only switch, separate verbs, and a
   per-harness hook that parses each command. This plan's tier table
   comes first.
6. **A draft session** (#1261 comment and #1339, 2026-11-30): a person
   opens it for one draft; the agent may edit that draft's files and run
   `draft retrieve *`, `draft gate`, `draft render`, the `draft dossier`
   modes `init`, `mark-revision`, `stamp`, `sections --write` and
   `snapshot`, and `figure new`. `corpus sync`, `enrich`, `draft spec
   sign`, `draft unit accept`, `.bib`, `papers/`, uploads and the
   `outline.md` generator stay human-only. Its allowlist is "built from
   #1269's tier table plus that draft's paths", one entry per command.
   #1332 ships the same allowlist for terminal sessions.
7. **The census exclusions** (#1273): `init`, `install` and `webapp`
   cannot apply inside a running webapp.
8. **The one invariant** (SOUL.md): no citekey generated, guessed or
   rewritten; sign-offs only from a human action.

## How this was measured

**Verified by running a script** from this worktree with
`PYTHONPATH=.`; `chitragupta.__file__` printed the worktree's own
`chitragupta/__init__.py`. Scripts and output are in the scratchpad's
`t1269/`, not committed.

- **The leaves.** `tests/cli/_census.py`'s `leaves()`, which walks
  `command_help.HELP` and each caught parser's subparsers: **68
  leaves**, the same 68 as `plans/1280-core-split.md` and
  `plans/1275-structured-results.md`. Every leaf's options, with their
  action types and defaults, were dumped from its parser; that dump is
  where the flag-selected modes below come from.
- **What each command writes.** For each of 144 invocations (every leaf,
  every flag that selects a write, and the cold-cache and
  changed-draft variants), a harness copied the synced sample project
  (`docs/examples/sample-project`, already synced and enriched, in the
  scratchpad's `ex/`) to a fresh directory, ran any set-up steps (a
  snapshot before `draft diff`, an export before `restore`, an edited
  draft), hashed every file under the project, ran
  `python -m chitragupta <argv>` there, and hashed again. Added,
  changed, removed and rewritten-but-identical files are recorded per
  invocation. The first 107 invocations were run twice from fresh copies
  and agreed file for file. Rows marked **[m]** in the table rest on
  this.
- **Writes outside the project.** Nine further invocations pointed each
  output option at a directory outside the project.
- **Argument spelling.** `allow_abbrev` is argparse's default (`True`)
  on every parser checked, and `chitragupta/` never sets it. Three
  write modes were run spelled as abbreviations (`--basel`, `--wri`,
  `--ou`) and one as `--baseline=FILE`.
- **What the skills run.** `grep` over `.claude/skills/*/SKILL.md` and
  its reference files for every write mode in the table (Q4's
  evidence).
- **Code read** for the rows marked **[code]**: the write calls found by
  grepping `chitragupta/core/` for `write_text`, `write_bytes`,
  `open(..., "w"/"a")`, `os.replace`, `tarfile.open(..., "w")`, SQL
  `INSERT`/`UPDATE`/`DELETE` and `mkdir`, followed to the builder that
  calls them.

**Not measured:** `enrich` (minutes, and models), `install` (it changes
the interpreter), `webapp` (a server); `apply-renames` with a recorded
rename, `prune --apply` with an uncited block, `acronyms-suggest
--apply` with `[style].acronyms` set, `registry index` with a real
`.idx`, `draft gate` under `CHITRAGUPTA_GATE_CALLER=hook`, and `review
union` on an assembled book. Those rows come from the code. No harness
session was run, so nothing here is measured about how Claude Code,
Codex or OpenCode match a permission rule; every harness statement below
is marked as unmeasured, and `docs/HARNESS.md` requires measuring it
before code relies on it.

## A. The tiers

| Tier | Name, issue | What it may write | Webapp route | Agent, read-only session (#1335) | Agent, draft session (#1339) |
| --- | --- | --- | --- | --- | --- |
| 1 | Read, #1269 | Nothing under the project. A rebuildable cache is allowed if the owner keeps Q2's default | `GET` | Yes, one entry per row | Yes |
| 2 | Regenerable output, #1270 | Only files rebuilt from inputs the human owns; losing one costs a re-run, not work. Written where the CLI writes them | `POST`, no confirmation | No | Only the rows bound to its draft (Q4) |
| 3 | Pipeline writer, #1271 | The ledger, parsed text and enrichment artefacts, under the corpus writer lock | `POST` to the job runner (subprocess); destructive options confirmed | No | No: human-only |
| 4 | Authored content, #1272 | What the human authored or signed off: drafts, dossiers, specs, sign-offs, picks, uploads; plus anything that writes but fits no other tier | `POST` with confirmation | No | Only the rows #1339 names, bound to its draft (Q4) |
| X | Excluded, #1273 | `init`, `install`, `webapp`: no route | none: CLI only | No | No |

## B. The table

**How to read it.** One row per leaf of `HELP`, plus one row per flag
that changes what the leaf writes. Options that change only what is
printed are listed in brackets on the row they belong to. Abbreviations:
L the ledger (`content/ledger.sqlite`), P parsed text
(`content/parsed/`), TA the topic artefacts (`topic_graph.json`,
`topics.json`, `topic_set.json`), D the draft, S its dossier
(`content/dossiers/<slug>/`), B the book's spec directory
(`content/specs/<book>/`), N the draft's mirror under
`content/rendered/`, R the draft's mirror under `content/review/` plus
its stem. **[m]** measured by the harness; **[code]** read from the
code; "guard" means the row's write mode shares its entry with a read
mode and is kept out by Q1's answer, not by the entry. Entries are in
the module form the skills use, `python -m chitragupta.<layer> <verb>
[<mode>]` (R1); a draft-session entry carries the bound draft's path,
shown as `<slug>`.

| # | Command and mode | Tier | Reads | Writes | Read allowlist (#1335) | Draft session (#1339) | Allowlist entry | Webapp view |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `corpus sync` | 3 | bib, `papers/`, L | L, `logs/pipeline.log`, the lock (`pipeline.lock.db`, `.holder`) [m]; for a new or changed PDF, `parsed/<key>.txt` and `.passages.json` [code: `pdf_text/`] | no | no (human, #1339) | none | #1271 |
| 2 | `corpus sync --reparse` | 3 | as sync | as sync, and every parsed text rewritten [m] | no | no | none | #1271 |
| 3 | `corpus sync --remove-stale` | 3 | as sync | as sync, and deletes ledger rows for keys gone from the bib [m, code] | no | no | none | #1271, with confirmation |
| 4 | `corpus ledger` (every view: default, `--list`, `--status`, `--citekey`, `--collection`, `--collections`) | 1 | L read-only | nothing [m: 4 views] | yes | yes | `Bash(python -m chitragupta.corpus ledger:*)` | #1261 (corpus pane), #1269 |
| 5 | `corpus topics` (and `--topic`) | 1 | `seed_topics.toml`, `topic_seeds.json`, L | nothing [m] | yes | yes | `Bash(python -m chitragupta.corpus topics:*)` | #1269 |
| 6 | `corpus discover` (every view: phrase, `--paper`, `--why`, `--groups`, `--compare`, `--hops`, `--clusters`, `--path`; `--json`) | 1 | TA, L | nothing [m: 3 views] | yes, guard | yes | `Bash(python -m chitragupta.corpus discover:*)` | none yet: the topic view is postponed (#1260, #1277) |
| 7 | `corpus discover --out FILE` | 2 | as discover | the Markdown overview at FILE, **not confined to the project** [m] | no, guard | no | same entry as the row above; refused by the guard | #1270 |
| 8 | `corpus discover --html FILE` | 2 | TA, L | one HTML page at FILE, not confined [m] | no, guard | no | same entry; refused by the guard | none until #1277 |
| 9 | `corpus discover --app DIR` | 2 | TA, L | an app directory (17 files) at DIR, not confined [m] | no, guard | no | same entry; refused by the guard | none until #1277 |
| 10 | `draft gate` | 1 | D (one or more), L | nothing [m]; with `CHITRAGUPTA_GATE_CALLER=hook` set, a digest per draft under `content/.gate-seen/` [code: `gate_liveness.observe`] | yes | yes | `Bash(python -m chitragupta.draft gate:*)` | #1269 |
| 11 | `draft dossier init` (`--genre`) | 4 | D | S: `README.md`, `evidence.md`, `rejected.md`, `retrieval.md`, `revisions.md`, `scope.md`, `sections.md`, `steering.md` [m] | no | yes (#1339), bound draft | `Bash(python -m chitragupta.draft dossier init content/drafts/<slug>:*)` | #1272 |
| 12 | `draft dossier init --outline` | 4 | D | as init, plus `outline.md` [m] | no | yes, bound draft | same entry as init | #1272 |
| 13 | `draft dossier status` (`--all`, `--json`) | 1 | S, D, L, the retrieval index read-only | nothing [m, also with no index: `read_only_index`] | yes | yes | `Bash(python -m chitragupta.draft dossier status:*)` | #1269 |
| 14 | `draft dossier mark-revision` (`--label`) | 4 | D, S | S `versions/NNN/` (manifest and draft copy); a row in S `retrieval.md` [m] | no | yes (#1339), bound | `Bash(python -m chitragupta.draft dossier mark-revision content/drafts/<slug>:*)` | #1272 |
| 15 | `draft dossier apply-renames` (`--json`) | 4 | D, S, L's renames | rewrites renamed citekeys in D and S, appends S `revisions.md` [code: `_renames.py`]; nothing when no rename is recorded [m] | no | **Q4** | Q4 | #1272 |
| 16 | `draft dossier snapshot` (`--label`) | 4 | D, S | S `versions/NNN-<label>/` [m] | no | yes (#1339), bound | `Bash(python -m chitragupta.draft dossier snapshot content/drafts/<slug>:*)` | #1272 |
| 17 | `draft dossier versions` (`--json`) | 1 | S `versions/` | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft dossier versions:*)` | #1269 |
| 18 | `draft dossier stamp` | 4 | D, S | S `scope.md`'s digest line [m] | no | yes (#1339), bound | `Bash(python -m chitragupta.draft dossier stamp content/drafts/<slug>:*)` | #1272 |
| 19 | `draft dossier sections` (`--citekeys`) | 1 | D, S | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.draft dossier sections:*)` | #1269 |
| 20 | `draft dossier sections --citekeys --write` | 2 | D | S `sections.md`, derived from D [m] | no, guard | yes (#1339), bound | same entry; in a draft session the guard admits the bound draft only | #1270 |
| 21 | `draft dossier prune` (dry run, `--citekey`) | 1 | D, S | nothing [m] | no: preview of a tier-4 write (rule R3) | yes | `Bash(python -m chitragupta.draft dossier prune content/drafts/<slug>:*)` | #1269 |
| 22 | `draft dossier prune --apply` | 4 | D, S | rewrites S `evidence.md` without the pruned blocks [code: `_prune.py`] | no, guard | **Q4** | same entry as the dry run; guard | #1272 |
| 23 | `draft dossier outline` (`--check`) | 1 | S `outline.md` | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft dossier outline:*)` | #1269 |
| 24 | `draft dossier brief` (`--section`, `--check`) | 1 | S, L | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft dossier brief:*)` | #1269 |
| 25 | `draft dossier set-language` | 4 | S | S `scope.md`'s language line [m] | no | no (no skill runs it) | none | #1272 |
| 26 | `draft dossier acronyms-suggest` | 1 | D, the acronym files | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.draft dossier acronyms-suggest:*)` | #1269 |
| 27 | `draft dossier acronyms-suggest --apply` | 4 | D | the project's `[style].acronyms` file, created if absent [code: `_acronyms.py`]; refused while the key is unset | no, guard | no (project-wide file) | same entry; guard | #1272 |
| 28 | `draft dossier check-evidence` (`--score`) | 1 | D, S, P | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft dossier check-evidence:*)` | #1269 |
| 29 | `draft dossier list` | 1 | `content/dossiers/` | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft dossier list:*)` | #1269 |
| 30 | `draft dossier export` (names, `--out`, `--with-rendered`) | 2 | drafts, dossiers (and `rendered/`) | a `.tar.gz`: by default `drafts-<names>-<date>.tar.gz` in the working directory, or at `--out`, **not confined** [m] | no | no | none | #1270 |
| 31 | `draft dossier restore` (dry run) | 1 | the archive | nothing [m] | no: preview of a tier-4 write (R3) | no | none | #1269 |
| 32 | `draft dossier restore --force` | 4 | the archive | overwrites drafts and dossiers from the archive [m] | no | no | none | #1272, with confirmation |
| 33 | `draft retrieve search` (`--k`, `--chars`, `--unit`, `--collection`, `--y-prev`) | 1 | L, P, the BM25 indexes | cache only: `retrieval_index.json` when stale [m], `retrieval_passage_index.json` with `--unit passage` [m] (Q2) | yes, guard | yes | `Bash(python -m chitragupta.draft retrieve search:*)` | #1261 (paper pane), #1269 |
| 34 | `draft retrieve search --log DRAFT` (`--origin`) | 4 | as search | a row in DRAFT's S `retrieval.md` [m] | no, guard | yes (#1339), bound DRAFT only, by the guard | same entry as search | #1272 |
| 35 | `draft retrieve evidence` (`--citekey`, `--chars`, `--windows`) | 1 | L, P | nothing [m, also with no index] | yes, guard | yes | `Bash(python -m chitragupta.draft retrieve evidence:*)` | #1261, #1269 |
| 36 | `draft retrieve evidence --log DRAFT` | 4 | as evidence | a row in DRAFT's S `retrieval.md` [m] | no, guard | yes (#1339), bound, by the guard | same entry as evidence | #1272 |
| 37 | `draft references` (`--heading`) | **Q3** | D, L | **rewrites D's References section in place** [m, code: `references.py`] | no | **Q4** | `Bash(python -m chitragupta.draft references content/drafts/<slug>:*)` | Q3 |
| 38 | `draft evidence` (`--format`, `--output-dir`) | 2 | D, S, L | N `<stem>.evidence.md`, and `.pdf` with `--format pdf`; confined to `content/` [m] | no | **Q4** | `Bash(python -m chitragupta.draft evidence content/drafts/<slug>:*)` | #1270 |
| 39 | `draft render` (every `--format`, `--fragment`, `--index-terms`, `--output-dir`) | 2 | D, L, figures | N `<stem>.pdf`/`.docx`/`.tex`/`.md`; `bibliography.bib` with `--fragment`; confined [m] | no | yes (#1339), bound | `Bash(python -m chitragupta.draft render content/drafts/<slug>:*)` | #1270 |
| 40 | `draft style` (`--language`, `--json`) | 1 | D, S `scope.md`, config | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft style:*)` | #1269 |
| 41 | `draft spec init` (`--title`, `--author`) | 4 | the book directory | B `spec.md`, `index.toml`, `copyright.tex`; `content/drafts/<book>/preface.md` [m] | no | no (book track, R5) | none | #1272 |
| 42 | `draft spec show` (`--unit`) | 1 | B | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft spec show:*)` | #1269 |
| 43 | `draft spec sign` (`--by`) | 4 | B | B `signoff.md` [m]: a human sign-off | no | no (#1339: human click) | none | #1272 |
| 44 | `draft spec status` | 1 | B | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft spec status:*)` | #1269 |
| 45 | `draft spec align` (`--json`) | 1 | B, the book's drafts | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft spec align:*)` | #1269 |
| 46 | `draft spec seed --dry-run` (`--genre`) | 1 | B | nothing [m] | no: preview of a tier-4 write (R3) | no | none | #1269 |
| 47 | `draft spec seed` (`--genre`) | 4 | B | one dossier per unit under `content/dossiers/<book>/` (18 files on the sample) [m] | no | no (R5) | none | #1272 |
| 48 | `draft unit contract` (`--source`, `--json`) | 1 | B, the unit's draft | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft unit contract:*)` | #1269 |
| 49 | `draft unit accept` (`--source`) | 4 | B, the unit's draft | B `units/<unit>.json` [m]: a human acceptance | no | no (#1339: human click) | none | #1272 |
| 50 | `draft unit status` (`--json`) | 1 | B | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft unit status:*)` | #1269 |
| 51 | `draft registry build` | 2 | B, accepted units | B `registries/claims.md`, `symbols.md`, `terms.md`, `xrefs.md` [m] | no | no (R5) | none | #1270 |
| 52 | `draft registry build --glossary/--notation/--index PATH` | 2 | as build | also each PATH, **not confined** [m] | no | no (R5) | none | #1270 |
| 53 | `draft registry index --idx IDX` | 2 | IDX, its `index-terms.json` | `.ist`, `.ind`, `.ilg` beside IDX, and IDX rewritten [code: `_index_finish.py`] | no | no (R5) | none | #1270 |
| 54 | `draft registry check` | 1 | B, accepted units | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft registry check:*)` | #1269 |
| 55 | `draft registry excerpt` | 1 | B, the unit | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft registry excerpt:*)` | #1269 |
| 56 | `draft tldr write` | 4 | stdin (the summary), P, L | `content/tldr/<key>.json` [m] | no | no | none | #1272 |
| 57 | `draft tldr show` (`--json`) | 1 | `content/tldr/`, P | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft tldr show:*)` | #1261, #1269 |
| 58 | `draft figures` (`--json`) | 1 | `content/docling/`, L | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft figures:*)` | #1261, #1269 |
| 59 | `draft diff` (report; `--against`, `--json`) | 2 | D, S `versions/`, L | R `<stem>.diff.md`, `.diff.json` [m] | no | **Q4** | `Bash(python -m chitragupta.draft diff content/drafts/<slug>:*)` | #1270 |
| 60 | `draft diff --format pdf` (redline) | 2 | as report | as report, plus R `.diff.pdf`, `.diff.tex` and a `.diff/` work tree (16 files) [m] | no | **Q4** | same entry as report | #1270 |
| 61 | `review provenance` (`--formats`, `--json`) | 2 | D, S, L, P | always files R `.provenance.md` and `.json`, plus `.tex`/`.pdf` per `--formats` [m] | no (Q1: yes under the guard, filing nothing) | **Q4** | `Bash(python -m chitragupta.review provenance:*)` | #1270 (Q1: #1269 for the unfiled view) |
| 62 | `review verbatim overlap` (`--n`) | 1 | D, P | cache only: `content/overlap/docs/<key>.fpr` [m] (Q2) | yes | yes | `Bash(python -m chitragupta.review verbatim overlap:*)` | #1269 |
| 63 | `review verbatim scan` (`--min-run`, `--gap`, `--limit`, `--json`) | 1 | D, P, L | cache only: `content/overlap/` (14 files on the sample) [m] (Q2) | yes, guard | yes | `Bash(python -m chitragupta.review verbatim scan:*)` | #1269 |
| 64 | `review verbatim scan --write` (`--formats`) | 2 | as scan | as scan, plus R `.verbatim.md`, `.json`, `.tex`/`.pdf` [m] | no, guard | **Q4** | same entry as scan; guard | #1270 |
| 65 | `review verbatim recheck --baseline FILE` (`--json`) | 1 | D, FILE, P | cache only [m, cold] | yes | yes | `Bash(python -m chitragupta.review verbatim recheck:*)` | #1269 |
| 66 | `review verbatim locate` | 1 | P | nothing [m, cold] | yes | yes | `Bash(python -m chitragupta.review verbatim locate:*)` | #1269 |
| 67 | `review coverage` (`--query`, `--k`, `--json`) | 1 | D, S, L, P | cache only: `retrieval_index.json` when stale [m] (Q2) | yes, guard | yes | `Bash(python -m chitragupta.review coverage:*)` | #1269 |
| 68 | `review coverage --write` (`--formats`) | 2 | D, S, L, P | R `.coverage.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | **Q4** | same entry as `review coverage`; guard | #1270 |
| 69 | `review synthesis` (`--unit`, `--json`) | 1 | D, S | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.review synthesis:*)` | #1269 |
| 70 | `review synthesis --write` (`--formats`) | 2 | D, S | R `.synthesis.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | **Q4** | same entry as `review synthesis`; guard | #1270 |
| 71 | `review figure` (`--json`) | 1 | D's figures | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.review figure:*)` | #1269 |
| 72 | `review figure --write` (`--formats`) | 2 | D's figures | R `.figure.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | **Q4** | same entry as `review figure`; guard | #1270 |
| 73 | `review uncited` (`--genre`, `--json`) | 1 | D, S | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.review uncited:*)` | #1269 |
| 74 | `review uncited --write` (`--formats`) | 2 | D, S | R `.uncited.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | **Q4** | same entry as `review uncited`; guard | #1270 |
| 75 | `review quotation` (`--json`) | 1 | D, S, P | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.review quotation:*)` | #1269 |
| 76 | `review quotation --write` (`--formats`) | 2 | D, S, P | R `.quotation.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | **Q4** | same entry as `review quotation`; guard | #1270 |
| 77 | `review support` (`--json`) | 1 | D, S, P, the entailment model | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.review support:*)` | #1269 |
| 78 | `review support --write` (`--formats`) | 2 | D, S, P, the entailment model | R `.support.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | **Q4** | same entry as `review support`; guard | #1270 |
| 79 | `review union` (`--json`) | 1 | the assembled book, B | nothing [code; m: refusal path only] | yes, guard | yes | `Bash(python -m chitragupta.review union:*)` | #1269 |
| 80 | `review union --write` (`--formats`) | 2 | the assembled book, B | R `.union.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | no (R5) | same entry as `review union`; guard | #1270 |
| 81 | `review agenda` (`--formats`, `--json`) | 2 | D, S, the eight aids' filed reports, L, P | always files R `.agenda.md` and `.json`, plus `.tex`/`.pdf` per `--formats` [m] | no (Q1: yes under the guard, filing nothing) | **Q4** | `Bash(python -m chitragupta.review agenda:*)` | #1270 (Q1: #1269 for the unfiled view) |
| 82 | `review agenda --baseline FILE` | 2 | as agenda, FILE | re-runs the eight aids with `write=True` [code: `_refresh.py`]: the agenda's and seven aids' R reports (16 files rewritten on the sample) and the overlap cache [m] | no, guard | **Q4** | same entry as agenda; guard | #1270 |
| 83 | `review agenda --accept ID` | 4 | as agenda | R `<stem>.accepted.json`: a person's judgement [code: `_accept.py`] | no, guard | no (agenda-reviser: "Never run `review agenda --accept`") | same entry as agenda; guard | #1272 |
| 84 | `review digest` (`--formats`, `--json`) | 2 | D, S, P | always files R `.digest.md` and `.json`, plus `.tex`/`.pdf` [m] | no (Q1: yes under the guard, filing nothing) | **Q4** | `Bash(python -m chitragupta.review digest:*)` | #1270 (Q1: #1269 for the unfiled view) |
| 85 | `review digest --baseline FILE` | 2 | as digest, FILE | as digest [m] | no, guard | **Q4** | same entry as digest; guard | #1270 |
| 86 | `enrich` (`--stages`, `--for-draft`, `--target`) | 3 | L, P, `papers/`, the bib, models | `docling/`, `docling_cache.json`, `chroma/`, `topics.json`, `topic_embed_cache.json`, the keywords file, `topic_seeds.json`, `topic_set.json`, `topic_graph.json`, `logs/`, the lock [code: `core/corpus/enrich/`; not run] | no | no (human, #1339) | none | #1271 |
| 87 | `init` (`--force`, `--agent`) | X | the shipped assets | a whole project tree at DIR (775 files) [m]; `--force` overwrites | no | no (#1339) | none | none: CLI only (#1273: no project to serve yet) |
| 88 | `init --dry-run` | X | the shipped assets | nothing [m] | no | no | none | none: CLI only (#1273) |
| 89 | `doctor` | 1 | the OS, the interpreter, config, hooks | nothing [m] | yes | yes | `Bash(python -m chitragupta.doctor:*)` | #1269 |
| 90 | `install` (stage) | X | the interpreter | `pip install` into the running interpreter, or `scripts/install_full_pipeline.sh` (`os-deps` runs `apt-get`) [code: `core/install.py`; not run] | no | no (#1339) | none | none: CLI only (#1273: changes the server's own interpreter) |
| 91 | `figure sync` (paths) | **Q3** | figure `.tex` files | rewrites the house block in each named figure file, default `content/drafts/**/figures/*.tex`; **paths not confined** [code: `_sync.py`; m] | no | **Q4** | `Bash(python -m chitragupta.figure sync content/drafts/<slug>/figures:*)` | Q3 |
| 92 | `figure sync --check` | 1 | as sync | nothing [m] | no: the read mode is the flag, so no prefix admits it alone (R4) | yes | same entry as sync | #1269 |
| 93 | `figure new` (`--layout`) | 4 | the shipped scaffolds | `<figures_dir>/<name>.tex` and `.txt` [m]; **any directory named `figures`** [m] | no | yes (#1339), bound draft's `figures/` | `Bash(python -m chitragupta.figure new content/drafts/<slug>/figures:*)` | #1272 |
| 94 | `figure look` (`--output-dir`) | 2 | the figure | N `figures/<name>.look.json`, `.pdf`, `.png` [m] | no | **Q4** | `Bash(python -m chitragupta.figure look content/drafts/<slug>/figures:*)` | #1270 |
| 95 | `figure look --draft DRAFT` | 2 | the figure, DRAFT | as look, and re-renders DRAFT's N `.pdf` [m] | no | **Q4** | same entry as look | #1270 |
| 96 | `figure check` (`--page`, `--width`, `--layout`, `--json`) | 1 | the figure | nothing [m] | yes | yes | `Bash(python -m chitragupta.figure check:*)` | #1269 |
| 97 | `webapp` (`--port`, `--no-browser`) | X | config | `content/.webapp/open.html` (0600) while it runs [code: `webapp/_launch.py`] | no | no | none | none: CLI only (#1273: it is the server) |

### B1. Counts

- **97 rows**: the 68 leaves of `HELP` and 29 flag-selected modes.
- **By tier**: 41 read, 27 regenerable output, 4 pipeline writer, 19
  authored content, 4 excluded (`init`, `init --dry-run`, `install`,
  `webapp`), and 2 whose tier is Q3 (`draft references`, `figure sync`).
- **Safe for the read-only allowlist: 37 rows, 37 entries** (B3). 13 of
  them share their entry with a write mode and are safe only once Q1 is
  answered; the other 24 have no write mode at all. Under Q1's
  recommendation three more become safe (`review provenance`, `review
  agenda`, `review digest`, run without filing), giving 40.
- **Draft session**: 49 rows allowed (every read row it needs plus the 9
  write rows #1339 names), and 21 rows that the skills run but #1339
  does not name (Q4).

### B2. The rules this table settles

Settled here as the plan's default. Each can be overruled with the
table's approval, but none needs a separate decision.

- **R1. One entry form.** Entries use `python -m chitragupta.<layer>
  <verb> [<mode>]`, the form every skill uses (55 `draft dossier`, 23
  `draft gate` and 21 `draft retrieve` invocations in the skills, none
  in the `chitragupta <layer>` form). The `chitragupta`, `cg` and
  `python -m chitragupta <layer>` forms get no entry: each would double
  the list, and an agent that uses one is refused and can retry in the
  listed form.
- **R2. A flag-selected mode never gets its own entry.** It shares its
  command's entry, because a `Bash(...:*)` prefix ends where the
  command's own words end and every flag comes after them (C). What
  keeps the write out is Q1's answer.
- **R3. A dry run that previews a tier-4 write stays off the read
  allowlist**: `draft dossier prune`, `draft dossier restore`, `draft
  spec seed --dry-run`. Each reads, but its write is one flag away and
  the read-only agent needs none of them. `prune`'s dry run stays in the
  draft session, where draft-reviser uses it.
- **R4. A read mode that a flag selects** (`figure sync --check`) gets
  no entry of its own, since the entry would be `figure sync`'s. Under
  Q1's recommendation it can join the read allowlist; the table leaves
  it out until then.
- **R5. The book track is outside the draft session.** #1339 binds one
  draft; `draft spec init` and `seed`, `draft registry build` and
  `index`, and `review union --write` work on a whole book. They stay
  human-only, as `spec sign` and `unit accept` already are, until a book
  session is asked for.
- **R6. A row whose only write is a rebuildable cache stays tier 1**,
  pending Q2.
- **R7. `corpus discover`'s views** stay on the agent's allowlist but
  get no webapp view before #1277, since #1260 postponed the topic view.
  Its `--html` and `--app` exports wait for #1277 too, as #1270 already
  says for `--app`.
- **R8. `draft tldr write` is tier 4.** Its summary comes from stdin and
  cannot be rebuilt by re-running anything, so it fits no other tier
  (decision 1). #1270 calls it "`draft tldr`'s cache"; that line needs
  correcting.
- **R9. A write mode with a path option** (`--out`, `--html`, `--app`,
  `--glossary`, `--notation`, `--index`, `--output-dir`, `export --out`,
  the `figure new` and `figure sync` paths, `retrieve --log`) is bound to
  the draft session's paths by Q1's guard, not by its entry, since the
  path comes after the verb's words.

### B3. The read-only allowlist (#1335)

Thirty-seven entries, one per read row, each a single command or mode.
`Read(./content/**)` sits beside them, as #1261 decided.

```text
Bash(python -m chitragupta.corpus ledger:*)
Bash(python -m chitragupta.corpus topics:*)
Bash(python -m chitragupta.corpus discover:*)
Bash(python -m chitragupta.draft gate:*)
Bash(python -m chitragupta.draft dossier status:*)
Bash(python -m chitragupta.draft dossier versions:*)
Bash(python -m chitragupta.draft dossier sections:*)
Bash(python -m chitragupta.draft dossier outline:*)
Bash(python -m chitragupta.draft dossier brief:*)
Bash(python -m chitragupta.draft dossier acronyms-suggest:*)
Bash(python -m chitragupta.draft dossier check-evidence:*)
Bash(python -m chitragupta.draft dossier list:*)
Bash(python -m chitragupta.draft retrieve search:*)
Bash(python -m chitragupta.draft retrieve evidence:*)
Bash(python -m chitragupta.draft style:*)
Bash(python -m chitragupta.draft spec show:*)
Bash(python -m chitragupta.draft spec status:*)
Bash(python -m chitragupta.draft spec align:*)
Bash(python -m chitragupta.draft unit contract:*)
Bash(python -m chitragupta.draft unit status:*)
Bash(python -m chitragupta.draft registry check:*)
Bash(python -m chitragupta.draft registry excerpt:*)
Bash(python -m chitragupta.draft tldr show:*)
Bash(python -m chitragupta.draft figures:*)
Bash(python -m chitragupta.review verbatim overlap:*)
Bash(python -m chitragupta.review verbatim scan:*)
Bash(python -m chitragupta.review verbatim recheck:*)
Bash(python -m chitragupta.review verbatim locate:*)
Bash(python -m chitragupta.review coverage:*)
Bash(python -m chitragupta.review synthesis:*)
Bash(python -m chitragupta.review figure:*)
Bash(python -m chitragupta.review uncited:*)
Bash(python -m chitragupta.review quotation:*)
Bash(python -m chitragupta.review support:*)
Bash(python -m chitragupta.review union:*)
Bash(python -m chitragupta.doctor:*)
Bash(python -m chitragupta.figure check:*)
```

Thirteen of them (`corpus discover`, `draft dossier sections`, `draft
dossier acronyms-suggest`, both `draft retrieve` modes, `review verbatim
scan`, and the seven aids with `--write`) also admit a write mode. They
are safe only with Q1 answered.

### B4. The draft session's allowlist (#1339)

The read entries of B3, plus, for the one bound draft, the write
rows that #1339 names: `draft dossier init` (with or without `--outline`),
`mark-revision`, `snapshot`, `stamp`, `sections --citekeys --write`,
`draft retrieve search --log` and `evidence --log`, `draft render`, and
`figure new`. An entry whose first argument is the draft carries its
path, for example
`Bash(python -m chitragupta.draft render content/drafts/<slug>.md:*)`.
An entry whose draft comes later (`retrieve --log`), or whose output
path is an option (`--output-dir`), needs Q1's guard to bind it. Q4 asks
which of the other 21 rows the skills run join this list.

### B5. Where the measurement differs from the issues

Approving the table approves these corrections; each is measured.

- **#1269 lists as read-only** `draft references`, `draft evidence`, the
  report mode of `draft diff` and "the eleven `review` aids". `draft
  references` rewrites the draft (Q3). `draft evidence` writes a sidecar
  under `content/rendered/`. `draft diff`'s report mode writes
  `.diff.md` and `.diff.json` under `content/review/`. Three aids
  (`provenance`, `agenda`, `digest`) file their report on every run;
  the other eight only with `--write`.
- **#1335 and #1261 say** "`review agenda` reads, and `review agenda
  --baseline` writes". Both write: the bare run files the agenda, and
  `--baseline` re-runs the eight aids with `write=True` and files every
  report.
- **#1269's worked example** puts `draft dossier sections` in tier 1.
  That holds for the bare and `--citekeys` modes; `--citekeys --write`
  writes `sections.md` (tier 2, and in #1339's list).
  `acronyms-suggest` likewise reads, and its `--apply` writes the
  project's acronym file (tier 4).
- **#1270 lists** `draft figures` and `figure check` as regenerable
  outputs. Neither writes anything, so both are tier 1.
- **#1339 lists** "`draft retrieve *`": R1 and decision 4 make that two
  entries, and their `--log` modes write to a dossier.
- **Output paths are not confined to the project** for `corpus discover
  --out`, `--html` and `--app`, `draft dossier export` (whose default
  also writes into the working directory), `draft registry build
  --glossary`, `--notation` and `--index`, and `figure new` and `figure
  sync` (any directory named `figures`). `draft render`, `draft
  evidence` and the review aids refuse a path outside `content/`. #1270
  already requires each route to confine its paths. For the CLI and the
  agent it is a separate fix, which this plan recommends filing as its
  own issue rather than folding into the tiers.

## C. The flag-selected-mode problem

### C1. Why an entry cannot hold it

A Claude Code entry `Bash(<prefix>:*)` admits any command line that
starts with the prefix (Claude Code's documented prefix rule, not
measured here). The prefix can name the layer, verb and subparser mode,
because those are the first words. A flag that selects a write comes
after them, and after positionals of any length, so no prefix can admit
`review coverage <draft>` and refuse `review coverage <draft> --write`.
A deny rule beside the allow rule could name the flag, but the
measurement found four ways past one:

- **Abbreviations.** argparse accepts any unambiguous prefix of a long
  option, and no parser here turns that off. `review agenda <draft>
  --basel <file>` ran the baseline recheck and rewrote eight reports;
  `review coverage <draft> --wri` filed the report; `corpus discover
  <phrase> --ou <file>` wrote the file.
- **`--flag=value`.** `review agenda <draft> --baseline=<file>` ran the
  recheck.
- **Order.** The flag can sit anywhere after the verb.
- **The inverse case.** `figure sync --check` reads and `figure sync`
  writes. The read is the flag, so a deny rule would have to match the
  absence of `--check`.

### C2. Every case

| Group | Commands | Read mode | Write mode |
| --- | --- | --- | --- |
| A read default, a write flag (15 commands) | `corpus discover`; `draft dossier sections`, `prune`, `acronyms-suggest`, `restore`; `draft retrieve search`, `evidence`; `review verbatim scan`; `review coverage`, `synthesis`, `figure`, `uncited`, `quotation`, `support`, `union` | the bare command | `--out`, `--html`, `--app`; `--citekeys --write`; `--apply`; `--apply`; `--force`; `--log`; `--log`; `--write`; `--write` (seven aids) |
| The read is the flag (3) | `figure sync`, `draft spec seed`, `init` | `--check`, `--dry-run`, `--dry-run` | the bare command |
| No read mode at all (6) | `review provenance`, `review agenda`, `review digest`, `draft diff`, `draft references`, `draft evidence` | none: every run files or rewrites | every run; plus `agenda --baseline` and `--accept`, `digest --baseline`, `diff --format pdf` |
| Selected by the environment (1) | `draft gate` | the bare command | with `CHITRAGUPTA_GATE_CALLER=hook`, a digest under `content/.gate-seen/` |
| Selected by a path option (R9) | `--log`, `--out`, `--html`, `--app`, `--glossary`, `--notation`, `--index`, `--output-dir`, the `figure` paths | -- | where the write lands: only the draft session cares |

`draft gate`'s case is harmless (a digest record), and it already shows
the pattern the recommendation uses: the core reads an environment
variable that the caller's harness sets, not the agent.

### C3. The options

- **A guard in the core, set by the server (recommended).** One
  variable, provisionally `CHITRAGUPTA_WRITE_SCOPE`, read by the core.
  Unset, nothing changes: the CLI behaves as today. Set to `read`, every
  write mode in the table refuses with a typed refusal from
  `core/refusals.py` before it writes, and the three always-filing aids
  print their payload and file nothing. Set to `draft:<path>`, the rows
  the draft session holds may write, and only to the bound draft's
  paths (D, S, N, R, its `figures/`); everything else refuses. The
  server sets it in the agent's process environment and never in its
  own. #1269's in-process `GET` routes pass the same scope to the
  builder as an argument, which gives #1269's "no file under the
  project changes" criterion a mechanism. The entries stay one per
  command and mode, so #1335's test still holds. **Cost:** a guard at
  about 22 write selections (the 19 "guard" rows plus the three aids'
  filing) and one in each tier-2 and tier-4 builder the draft session
  holds; a census test that runs every row of this table under `read`
  and asserts it refuses or files nothing, using the snapshot this
  plan's harness already takes; and a harness fact to measure on each
  harness (`docs/HARNESS.md`): that a command line which does not start
  with an entry, such as `CHITRAGUPTA_WRITE_SCOPE= python -m ...` or
  `env -u ...`, is refused. This is the "core read-only switch" #1335
  looked at on 2026-11-28, chosen by the environment instead of a
  separate entry point, so the agent's commands look exactly like the
  skills'.
- **Separate verbs for every write mode.** `review coverage file`,
  `review agenda recheck`, `draft diff redline` and so on, so each mode
  is a word a prefix can name. **Cost:** about 25 CLI changes, a MAJOR
  release, and every skill that names a flag rewritten (ten skills
  name `--write`, eight name `retrieve --log`). The three
  always-filing aids and `draft references` still need a new read verb,
  and no path is bound for the draft session.
- **Deny rules for the write flags.** **Cost:** defeated by the
  abbreviations and the `=` form measured above unless every parser sets
  `allow_abbrev=False`. Claude Code's matching of a wildcard inside a
  rule is unmeasured, Codex and OpenCode each need their own, and the
  inverse case cannot be expressed.
- **A per-harness hook that parses each command.** **Cost:** three
  implementations (a Claude Code `PreToolUse` hook, Codex approval
  answers, an OpenCode plugin), each re-implementing argparse's
  abbreviations and quoting to agree with the CLI, and each drifting
  when a flag is added.
- **Leave every command with a write mode out of the read tier.**
  **Cost:** the read-only agent loses the 13 commands that share an
  entry with a write mode, among them `draft retrieve search` and
  `evidence` (the paper pane's own commands) and seven review aids.

**Recommendation: the guard.** It is the only option here that holds
against every spelling argparse accepts, because it acts on the parsed
arguments rather than on the command text. It changes neither the CLI's
surface nor any skill, one switch serves #1269's routes and both agent
sessions, and the codebase already does this twice: the gate's
`CHITRAGUPTA_GATE_CALLER`, and the retrieval index's `read_only_index`,
"the same assembly without the write, for callers that must not change
the cache".

## D. Open questions

### Q1. How is a write mode kept out of a read entry?

- **Option A (recommended): a core write-scope guard** set by the server
  in the agent's environment (C3), with one entry per command and mode
  as now. Cost: about 22 guard sites, a census test, and one harness
  fact to measure per harness.
- **Option B: separate verbs** for every write mode. Cost: about 25 CLI
  changes, a MAJOR release, ten skills rewritten.
- **Option C: deny rules** on the write flags. Cost: defeated by
  argparse's abbreviations and `=` form unless every parser sets
  `allow_abbrev=False`, and unexpressible for `figure sync --check`.
- **Option D: drop every command with a write mode** from the read tier.
  Cost: the agent loses 13 commands, including both `retrieve` modes and
  seven aids.

Evidence: `--basel`, `--wri`, `--ou` and `--baseline=FILE` each ran the
write mode (C1); `allow_abbrev` is never set in `chitragupta/`.

### Q2. May a read-tier command write a rebuildable cache?

Five read rows write a cache when it is cold or stale: `draft retrieve
search` (`retrieval_index.json`, and `retrieval_passage_index.json`
with `--unit passage`), `review coverage` (`retrieval_index.json`), and
`review verbatim overlap`, `scan` and `recheck` (`content/overlap/`).

- **Option A (recommended): yes, as named caches.** They stay tier 1,
  and #1269's snapshot test excludes exactly these paths. Cost: the test
  carries an exclusion list, and two in-process routes may build one
  cache at once (both writers already write a uniquely named temporary
  file and `os.replace` it).
- **Option B: no; the guard's `read` scope builds them in memory**, as
  `read_only_index` already does for `dossier status`. Cost: every cold
  read recomputes (5 s for `verbatim scan` on the five-paper sample),
  and the passage and overlap indexes each need a read-only path
  written.

Evidence: the harness saw these files appear on a cold run and nothing
else; `dossier status` and `retrieve evidence` left a missing index
missing.

### Q3. What tier rewrites a generated region of an authored file?

`draft references` replaces the draft's References section, built from
its own citekeys and the ledger. `figure sync` rewrites the house block
inside each figure file.

- **Option A (recommended): tier 2 for both.** The region is rebuilt
  from inputs the human owns, and #1270 already lists `figure sync` as
  regenerable. Cost: tier 2's rule gains "or a generated region of an
  authored file", and a route that rewrites a draft asks no
  confirmation.
- **Option B: tier 4 for both** (decision 1: fits no tier cleanly).
  Cost: both move to #1272 behind a confirmation, though neither changes
  a word the human wrote.

Evidence: `references.py`'s `_apply` writes the whole draft back with
only that section replaced (the harness saw the draft rewritten);
`figure/_sync.py` writes the file back with only the block changed.

### Q4. Which write rows that the skills run may the draft session run?

Issue #1339 names nine write rows. The skills a draft session exists
for also run 21 more (marked Q4 in B): `draft references` (survey-writer,
tutorial-writer, textbook-chapter-writer, draft-reviser, review-digest),
`draft evidence` (deep-research, tutorial-writer), `draft diff` and its
redline (agenda-reviser, corpus-reviser, draft-reviser), the aids'
`--write` and the always-filing `provenance`, `agenda` and `digest` (ten
skills), `agenda --baseline` and `digest --baseline` (agenda-reviser,
review-digest), `dossier prune --apply` and `apply-renames`
(draft-reviser, agenda-reviser), and `figure sync` and `figure look`
(figure-drawer).

- **Option A (recommended): add the regenerable rows bound to the draft,
  and `prune --apply` and `apply-renames`.** The regenerable rows are
  `draft references`, `draft evidence`, both `draft diff` modes, every
  aid's filing and `--baseline`, and `figure sync` and `figure look` on
  the draft's own `figures/`. The two dossier writes stay inside the
  draft and its dossier, and the session's snapshot undoes them. Keep
  `agenda --accept`, `set-language`, `acronyms-suggest --apply`,
  `restore`, `export` and the book track human-only. Cost: the session
  holds two tier-4 writes #1339 did not name, and `apply-renames`
  changes citekeys in the draft (only to the keys sync recorded from the
  human's `.bib`, and the gate runs after it).
- **Option B: add only the regenerable rows.** Cost: draft-reviser and
  agenda-reviser stop at an approval card for every prune and rename.
- **Option C: keep #1339's nine.** Cost: every report a skill files and
  every `draft references` run becomes an approval card, so
  agenda-reviser cannot run one R4 cycle unattended.

Evidence: the skill grep in "How this was measured"; agenda-reviser
already says "Never run `review agenda --accept`".

## E. What each issue takes from this table

- **#1335** takes B3's 37 entries and Q1's answer for the 13 that share
  a write mode. Its test asserts that each entry is a tier-1 row here.
- **#1339** takes B4, Q1's `draft:` scope and Q4's answer.
- **#1269** builds a `GET` route for each tier-1 row that has a view:
  all but `corpus discover` (R7) and the previews of R3, which need no
  page of their own.
- **#1270** takes the tier-2 rows, **#1271** the four tier-3 rows,
  **#1272** the tier-4 rows, and **#1273** the four excluded rows as its
  exclusion list and this table as the census's expected map.
- **#1332** takes B4 for terminal drafting sessions.
