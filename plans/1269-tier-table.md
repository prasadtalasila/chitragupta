# WA-3: the tier table, every command and mode by what it writes (#1269)

Status: **approved by the owner on 2026-12-01; the canonical tier table
for #1269.** Q1 to Q4 and both follow-ups are answered (D, F). Section G
records how the table fits the approval model the owner decided later
the same day ([docs/APPROVAL-MODEL.md](../docs/APPROVAL-MODEL.md));
where G and an earlier section differ, G holds. Section H records the
owner's later answers of the same day (row 98, write flags, the read
rule, rows 21, 31 and 46, row 97), and holds over both. Written
2026-11-30 at `origin/main` 935025477 (7.4.4). It is #1269's first task,
and it is the data the agent policy reads: the read scope's list (#1335)
and the draft scope's (#1339).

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
5. **Modes a flag selects were open** (#1261 and #1335, 2026-11-28).
   Three options were looked at and none accepted: a read-only entry
   point with a core read-only switch, separate verbs, and a
   per-harness hook that parses each command. This plan's tier table
   came first; Q1 settled it on 2026-12-01 (a scope file and a pre-tool
   hook, C3).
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
| 1 | Read, #1269 | Nothing under the project except the named rebuildable caches (Q2) | `GET` | Yes, one entry per row | Yes |
| 2 | Regenerable output, #1270 | Only files rebuilt from inputs the human owns; losing one costs a re-run, not work. Written where the CLI writes them | `POST`, no confirmation | No | Only the rows bound to its draft (Q4) |
| 3 | Pipeline writer, #1271 | The ledger, parsed text and enrichment artefacts, under the corpus writer lock | `POST` to the job runner (subprocess); destructive options confirmed | No | No: human-only |
| 4 | Authored content, #1272 | What the human authored or signed off: drafts, dossiers, specs, sign-offs, picks; a generated region of an authored file (Q3); plus anything that writes but fits no other tier | `POST` with confirmation | No | The rows #1339 names, `prune --apply` and `apply-renames`, bound to its draft (Q4); `draft references` and `figure sync` bound to its draft (F1) |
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
mode and is kept out by the scope guard (Q1, C3), not by the entry.
**F1** marks the two rows whose draft-session answer was a follow-up
(decided: yes, bound to the draft; section F). Entries are in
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
| 13 | `draft dossier status` (`--all`, `--steps`, `--json`) | 1 | S, D, L, the retrieval index read-only | nothing [m, also with no index: `read_only_index`] | yes | yes | `Bash(python -m chitragupta.draft dossier status:*)` | #1269 |
| 14 | `draft dossier mark-revision` (`--label`) | 4 | D, S | S `versions/NNN/` (manifest and draft copy); a row in S `retrieval.md` [m] | no | yes (#1339), bound | `Bash(python -m chitragupta.draft dossier mark-revision content/drafts/<slug>:*)` | #1272 |
| 15 | `draft dossier apply-renames` (`--json`) | 4 | D, S, L's renames | rewrites renamed citekeys in D and S, appends S `revisions.md` [code: `_renames.py`]; nothing when no rename is recorded [m] | no | yes (Q4), bound | `Bash(python -m chitragupta.draft dossier apply-renames content/drafts/<slug>:*)` | #1272 |
| 16 | `draft dossier snapshot` (`--label`) | 4 | D, S | S `versions/NNN-<label>/` [m] | no | yes (#1339), bound | `Bash(python -m chitragupta.draft dossier snapshot content/drafts/<slug>:*)` | #1272 |
| 17 | `draft dossier versions` (`--json`) | 1 | S `versions/` | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft dossier versions:*)` | #1269 |
| 18 | `draft dossier stamp` | 4 | D, S | S `scope.md`'s digest line [m] | no | yes (#1339), bound | `Bash(python -m chitragupta.draft dossier stamp content/drafts/<slug>:*)` | #1272 |
| 19 | `draft dossier sections` (`--citekeys`) | 1 | D, S | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.draft dossier sections:*)` | #1269 |
| 20 | `draft dossier sections --citekeys --write` | 2 | D | S `sections.md`, derived from D [m] | no, guard | yes (#1339), bound | same entry; in a draft session the guard admits the bound draft only | #1270 |
| 21 | `draft dossier prune` (dry run, `--citekey`) | 1 | D, S | nothing [m] | no: preview of a tier-4 write (rule R3) | yes | `Bash(python -m chitragupta.draft dossier prune content/drafts/<slug>:*)` | no page (R3; E) |
| 22 | `draft dossier prune --apply` | 4 | D, S | rewrites S `evidence.md` without the pruned blocks [code: `_prune.py`] | no, guard | yes (Q4), bound | same entry as the dry run; guard | #1272 |
| 23 | `draft dossier outline` (`--check`) | 1 | S `outline.md` | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft dossier outline:*)` | #1269 |
| 24 | `draft dossier brief` (`--section`, `--check`) | 1 | S, L | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft dossier brief:*)` | #1269 |
| 25 | `draft dossier set-language` | 4 | S | S `scope.md`'s language line [m] | no | no (no skill runs it) | none | #1272 |
| 26 | `draft dossier acronyms-suggest` | 1 | D, the acronym files | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.draft dossier acronyms-suggest:*)` | #1269 |
| 27 | `draft dossier acronyms-suggest --apply` | 4 | D | the project's `[style].acronyms` file, created if absent [code: `_acronyms.py`]; refused while the key is unset | no, guard | no (project-wide file) | same entry; guard | #1272 |
| 28 | `draft dossier check-evidence` (`--score`) | 1 | D, S, P | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft dossier check-evidence:*)` | #1269 |
| 29 | `draft dossier list` | 1 | `content/dossiers/` | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft dossier list:*)` | #1269 |
| 30 | `draft dossier export` (names, `--out`, `--with-rendered`) | 2 | drafts, dossiers (and `rendered/`) | a `.tar.gz`: by default `drafts-<names>-<date>.tar.gz` in the working directory, or at `--out`, **not confined** [m] | no | no | none | #1270 |
| 31 | `draft dossier restore` (dry run) | 1 | the archive | nothing [m] | no: preview of a tier-4 write (R3) | no | none | no page (R3; E) |
| 32 | `draft dossier restore --force` | 4 | the archive | overwrites drafts and dossiers from the archive [m] | no | no | none | #1272, with confirmation |
| 33 | `draft retrieve search` (`--k`, `--chars`, `--unit`, `--collection`, `--y-prev`) | 1 | L, P, the BM25 indexes | cache only: `retrieval_index.json` when stale [m], `retrieval_passage_index.json` with `--unit passage` [m] (Q2) | yes, guard | yes | `Bash(python -m chitragupta.draft retrieve search:*)` | #1261 (paper pane), #1269 |
| 34 | `draft retrieve search --log DRAFT` (`--origin`) | 4 | as search | a row in DRAFT's S `retrieval.md` [m] | no, guard | yes (#1339), bound DRAFT only, by the guard | same entry as search | #1272 |
| 35 | `draft retrieve evidence` (`--citekey`, `--chars`, `--windows`) | 1 | L, P | nothing [m, also with no index] | yes, guard | yes | `Bash(python -m chitragupta.draft retrieve evidence:*)` | #1261, #1269 |
| 36 | `draft retrieve evidence --log DRAFT` | 4 | as evidence | a row in DRAFT's S `retrieval.md` [m] | no, guard | yes (#1339), bound, by the guard | same entry as evidence | #1272 |
| 37 | `draft references` (`--heading`) | 4 (Q3) | D, L | **rewrites D's References section in place** [m, code: `references.py`] | no | yes, D only (F1) | `Bash(python -m chitragupta.draft references content/drafts/<slug>:*)` | #1272, with confirmation |
| 38 | `draft evidence` (`--format`, `--output-dir`) | 2 | D, S, L | N `<stem>.evidence.md`, and `.pdf` with `--format pdf`; confined to `content/` [m] | no | yes (Q4), bound | `Bash(python -m chitragupta.draft evidence content/drafts/<slug>:*)` | #1270 |
| 39 | `draft render` (every `--format`, `--fragment`, `--index-terms`, `--output-dir`) | 2 | D, L, figures | N `<stem>.pdf`/`.docx`/`.tex`/`.md`; `bibliography.bib` with `--fragment`; confined [m] | no | yes (#1339), bound | `Bash(python -m chitragupta.draft render content/drafts/<slug>:*)` | #1270 |
| 40 | `draft style` (`--language`, `--json`) | 1 | D, S `scope.md`, config | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft style:*)` | #1269 |
| 41 | `draft spec init` (`--title`, `--author`) | 4 | the book directory | B `spec.md`, `index.toml`, `copyright.tex`; `content/drafts/<book>/preface.md` [m] | no | no (book track, R5) | none | #1272 |
| 42 | `draft spec show` (`--unit`) | 1 | B | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft spec show:*)` | #1269 |
| 43 | `draft spec sign` (`--by`) | 4 | B | B `signoff.md` [m]: a human sign-off | no | no (#1339: human click) | none | #1272 |
| 44 | `draft spec status` (`--pipeline`, `--all`, `--json`) | 1 | B | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft spec status:*)` | #1269 |
| 45 | `draft spec align` (`--json`) | 1 | B, the book's drafts | nothing [m] | yes | yes | `Bash(python -m chitragupta.draft spec align:*)` | #1269 |
| 46 | `draft spec seed --dry-run` (`--genre`) | 1 | B | nothing [m] | no: preview of a tier-4 write (R3) | no | none | no page (R3; E) |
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
| 59 | `draft diff` (report; `--against`, `--json`) | 2 | D, S `versions/`, L | R `<stem>.diff.md`, `.diff.json` [m] | no | yes (Q4), bound | `Bash(python -m chitragupta.draft diff content/drafts/<slug>:*)` | #1270 |
| 60 | `draft diff --format pdf` (redline) | 2 | as report | as report, plus R `.diff.pdf`, `.diff.tex` and a `.diff/` work tree (16 files) [m] | no | yes (Q4), bound | same entry as report | #1270 |
| 61 | `review provenance` (`--formats`, `--json`) | 2 | D, S, L, P | always files R `.provenance.md` and `.json`, plus `.tex`/`.pdf` per `--formats` [m] | yes, guard: under `read` it prints and files nothing (Q1) | yes (Q4), bound | `Bash(python -m chitragupta.review provenance:*)` | #1270 and #1269 for the unfiled view (Q1) |
| 62 | `review verbatim overlap` (`--n`) | 1 | D, P | cache only: `content/overlap/docs/<key>.fpr` [m] (Q2) | yes | yes | `Bash(python -m chitragupta.review verbatim overlap:*)` | #1269 |
| 63 | `review verbatim scan` (`--min-run`, `--gap`, `--limit`, `--json`) | 1 | D, P, L | cache only: `content/overlap/` (14 files on the sample) [m] (Q2) | yes, guard | yes | `Bash(python -m chitragupta.review verbatim scan:*)` | #1269 |
| 64 | `review verbatim scan --write` (`--formats`) | 2 | as scan | as scan, plus R `.verbatim.md`, `.json`, `.tex`/`.pdf` [m] | no, guard | yes (Q4), bound | same entry as scan; guard | #1270 |
| 65 | `review verbatim recheck --baseline FILE` (`--json`) | 1 | D, FILE, P | cache only [m, cold] | yes | yes | `Bash(python -m chitragupta.review verbatim recheck:*)` | #1269 |
| 66 | `review verbatim locate` | 1 | P | nothing [m, cold] | yes | yes | `Bash(python -m chitragupta.review verbatim locate:*)` | #1269 |
| 67 | `review coverage` (`--query`, `--k`, `--json`) | 1 | D, S, L, P | cache only: `retrieval_index.json` when stale [m] (Q2) | yes, guard | yes | `Bash(python -m chitragupta.review coverage:*)` | #1269 |
| 68 | `review coverage --write` (`--formats`) | 2 | D, S, L, P | R `.coverage.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | yes (Q4), bound | same entry as `review coverage`; guard | #1270 |
| 69 | `review synthesis` (`--unit`, `--json`) | 1 | D, S | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.review synthesis:*)` | #1269 |
| 70 | `review synthesis --write` (`--formats`) | 2 | D, S | R `.synthesis.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | yes (Q4), bound | same entry as `review synthesis`; guard | #1270 |
| 71 | `review figure` (`--json`) | 1 | D's figures | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.review figure:*)` | #1269 |
| 72 | `review figure --write` (`--formats`) | 2 | D's figures | R `.figure.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | yes (Q4), bound | same entry as `review figure`; guard | #1270 |
| 73 | `review uncited` (`--genre`, `--json`) | 1 | D, S | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.review uncited:*)` | #1269 |
| 74 | `review uncited --write` (`--formats`) | 2 | D, S | R `.uncited.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | yes (Q4), bound | same entry as `review uncited`; guard | #1270 |
| 75 | `review quotation` (`--json`) | 1 | D, S, P | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.review quotation:*)` | #1269 |
| 76 | `review quotation --write` (`--formats`) | 2 | D, S, P | R `.quotation.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | yes (Q4), bound | same entry as `review quotation`; guard | #1270 |
| 77 | `review support` (`--json`) | 1 | D, S, P, the entailment model | nothing [m] | yes, guard | yes | `Bash(python -m chitragupta.review support:*)` | #1269 |
| 78 | `review support --write` (`--formats`) | 2 | D, S, P, the entailment model | R `.support.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | yes (Q4), bound | same entry as `review support`; guard | #1270 |
| 79 | `review union` (`--json`) | 1 | the assembled book, B | nothing [code; m: refusal path only] | yes, guard | yes | `Bash(python -m chitragupta.review union:*)` | #1269 |
| 80 | `review union --write` (`--formats`) | 2 | the assembled book, B | R `.union.md`, `.json`, `.tex`/`.pdf` per `--formats` [m] | no, guard | no (R5) | same entry as `review union`; guard | #1270 |
| 81 | `review agenda` (`--formats`, `--json`) | 2 | D, S, the eight aids' filed reports, L, P | always files R `.agenda.md` and `.json`, plus `.tex`/`.pdf` per `--formats` [m] | yes, guard: under `read` it prints and files nothing (Q1) | yes (Q4), bound | `Bash(python -m chitragupta.review agenda:*)` | #1270 and #1269 for the unfiled view (Q1) |
| 82 | `review agenda --baseline FILE` | 2 | as agenda, FILE | re-runs the eight aids with `write=True` [code: `_refresh.py`]: the agenda's and seven aids' R reports (16 files rewritten on the sample) and the overlap cache [m] | no, guard | yes (Q4), bound | same entry as agenda; guard | #1270 |
| 83 | `review agenda --accept ID` | 4 | as agenda | R `<stem>.accepted.json`: a person's judgement [code: `_accept.py`] | no, guard | no (agenda-reviser: "Never run `review agenda --accept`") | same entry as agenda; guard | #1272 |
| 84 | `review digest` (`--formats`, `--json`) | 2 | D, S, P | always files R `.digest.md` and `.json`, plus `.tex`/`.pdf` [m] | yes, guard: under `read` it prints and files nothing (Q1) | yes (Q4), bound | `Bash(python -m chitragupta.review digest:*)` | #1270 and #1269 for the unfiled view (Q1) |
| 85 | `review digest --baseline FILE` | 2 | as digest, FILE | as digest [m] | no, guard | yes (Q4), bound | same entry as digest; guard | #1270 |
| 86 | `enrich` (`--stages`, `--for-draft`, `--target`) | 3 | L, P, `papers/`, the bib, models | `docling/`, `docling_cache.json`, `chroma/`, `topics.json`, `topic_embed_cache.json`, the keywords file, `topic_seeds.json`, `topic_set.json`, `topic_graph.json`, `logs/`, the lock [code: `core/corpus/enrich/`; not run] | no | no (human, #1339) | none | #1271 |
| 87 | `init` (`--force`, `--agent`) | X | the shipped assets | a whole project tree at DIR (775 files) [m]; `--force` overwrites | no | no (#1339) | none | none: CLI only (#1273: no project to serve yet) |
| 88 | `init --dry-run` | X | the shipped assets | nothing [m] | no | no | none | none: CLI only (#1273) |
| 89 | `doctor` | 1 | the OS, the interpreter, config, hooks | nothing [m] | yes | yes | `Bash(python -m chitragupta.doctor:*)` | #1269 |
| 90 | `install` (stage) | X | the interpreter | `pip install` into the running interpreter, or `scripts/install_full_pipeline.sh` (`os-deps` runs `apt-get`) [code: `core/install.py`; not run] | no | no (#1339) | none | none: CLI only (#1273: changes the server's own interpreter) |
| 91 | `figure sync` (paths) | 4 (Q3) | figure `.tex` files | rewrites the house block in each named figure file, default `content/drafts/**/figures/*.tex`; **paths not confined** [code: `_sync.py`; m] | no, guard | yes, D's figures only (F1) | `Bash(python -m chitragupta.figure sync content/drafts/<slug>/figures:*)` | #1272, with confirmation (moved from #1270) |
| 92 | `figure sync --check` | 1 | as sync | nothing [m] | yes, guard: the entry is `figure sync`'s, and the scope guard refuses the bare mode (R4) | yes | `Bash(python -m chitragupta.figure sync:*)` | #1269 |
| 93 | `figure new` (`--layout`) | 4 | the shipped scaffolds | `<figures_dir>/<name>.tex` and `.txt` [m]; **any directory named `figures`** [m] | no | yes (#1339), bound draft's `figures/` | `Bash(python -m chitragupta.figure new content/drafts/<slug>/figures:*)` | #1272 |
| 94 | `figure look` (`--output-dir`) | 2 | the figure | N `figures/<name>.look.json`, `.pdf`, `.png` [m] | no | yes (Q4), bound | `Bash(python -m chitragupta.figure look content/drafts/<slug>/figures:*)` | #1270 |
| 95 | `figure look --draft DRAFT` | 2 | the figure, DRAFT | as look, and re-renders DRAFT's N `.pdf` [m] | no | yes (Q4), bound | same entry as look | #1270 |
| 96 | `figure check` (`--page`, `--width`, `--layout`, `--json`) | 1 | the figure | nothing [m] | yes | yes | `Bash(python -m chitragupta.figure check:*)` | #1269 |
| 97 | `webapp` (`--port`, `--no-browser`) | X | config | `server.json`, its lock and `open.html` (holding the token), each 0600, in the project's private per-user runtime folder outside the project, `$XDG_STATE_HOME/chitragupta/<hash>/` or `~/.local/state/chitragupta/<hash>/` (0700), while it runs; `--json` prints their paths [code: `core/webapp_runtime.py`, `webapp/_launch.py`; moved out of `content/.webapp/` by #1339, H] | no | no | none | none: CLI only (#1273: it is the server) |
| 98 | `draft dossier skeleton` (new, #1272; H) | 4 | D | S `outline.md`: the draft's title and headings only; refused when `outline.md` exists [#1272 plan, B] | no | no: always denied, the `outline.md` generator | none | #1272 |
| 99 | `draft dossier style` (`--check`) | 1 | S `style.md` | nothing: scans `style.md` for wording copied from a listed paper and reports each paper's note as fresh, stale or missing [code: `_style.py::check`; R7] | yes | yes | `Bash(python -m chitragupta.draft dossier style:*)` | #1181 |
| 100 | `draft dossier style --from` | 4 | D, S | S `style.md` measured from the named papers (`## Observed` and skill-found conflicts kept), and `scope.md`'s `- style:` line [code: `_style.py::remeasure`, `record_style`] | no, guard | yes, bound draft | same entry as `--check`; guard | #1181 |
| 101 | `draft style-notes write` | 4 | `content/style-notes/` | `content/style-notes/<citekey>.md`, one paper's style note, beside a fingerprint of its parsed text [code: `style_notes.py::write`] | no | no | none | #1181 |
| 102 | `draft style-notes show` | 1 | `content/style-notes/` | nothing: prints one paper's note and whether it is fresh [code: `style_notes.py`] | yes | yes | `Bash(python -m chitragupta.draft style-notes show:*)` | #1181 |
| 103 | `draft dossier init --style-from` | 4 | D, S | as init, plus S `style.md` and `scope.md`'s `- style:` line, and `scope.md`'s `language:` line when none was declared and the papers read as one dialect (the language fill, as `set-language`); asks every time (R6) [code: `_init_style.py`] | no | no | none | #1181 |

### B1. Counts

- **103 rows**: the 72 leaves of `HELP` and 31 flag-selected modes
  (row 98, `draft dossier skeleton`, added by #1272; H; rows 99 to
  103 added by #1181).
- **By tier**: 43 read, 27 regenerable output, 4 pipeline writer, 25
  authored content (Q3 moved `draft references` and `figure sync`
  here, #1272 added row 98, and #1181 rows 100, 101 and 103), and 4
  excluded (`init`, `init --dry-run`, `install`, `webapp`).
- **Safe for the read-only allowlist: 41 rows, 41 entries** (B3). 17 of
  them share their entry with a write mode and rely on the scope guard
  (Q1): the 13 of the first count, the three always-filing aids
  (`review provenance`, `review agenda`, `review digest`, which file
  nothing under `read`), and `figure sync --check` (R4). The other 24
  have no write mode at all.
- **Draft session**: 70 rows allowed: 40 read rows, the 9 write rows
  #1339 names, 19 that Q4 added, and `draft references` and `figure
  sync` (F1); 28 stay out, row 98 among them.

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
  keeps the write out is the scope guard (Q1).
- **R3. A dry run that previews a tier-4 write stays off the read
  allowlist**: `draft dossier prune`, `draft dossier restore`, `draft
  spec seed --dry-run`. Each reads, but its write is one flag away and
  the read-only agent needs none of them. `prune`'s dry run stays in the
  draft session, where draft-reviser uses it.
- **R4. A read mode that a flag selects** (`figure sync --check`) gets
  no entry of its own: it uses `figure sync`'s, and the scope guard
  refuses the bare mode under `read`. With Q1 decided it joins the read
  allowlist.
- **R5. The book track is outside the draft session.** #1339 binds one
  draft; `draft spec init` and `seed`, `draft registry build` and
  `index`, and `review union --write` work on a whole book. They stay
  human-only, as `spec sign` and `unit accept` already are, until a book
  session is asked for.
- **R6. A row whose only write is a rebuildable cache stays tier 1**,
  as Q2 decided: `retrieval_index.json`, `retrieval_passage_index.json`
  and `content/overlap/`, named and excluded from #1269's no-write
  snapshot test.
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
  the draft session's paths by the scope guard (Q1), not by its entry,
  since the path comes after the verb's words.

### B3. The read-only allowlist (#1335)

Forty-one entries, one per read row, each a single command or mode.
`Read(./content/**)` sits beside them, as #1261 decided. Under Q1's
decision this list is data the pre-tool hook reads while the scope file
says `read`, not a permission list fixed at session start.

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
Bash(python -m chitragupta.figure sync:*)
Bash(python -m chitragupta.review provenance:*)
Bash(python -m chitragupta.review agenda:*)
Bash(python -m chitragupta.review digest:*)
```

Seventeen of them (`corpus discover`, `draft dossier sections`, `draft
dossier acronyms-suggest`, both `draft retrieve` modes, `review verbatim
scan`, the seven aids with `--write`, `figure sync`, and the three
always-filing aids) also admit a write mode. They are safe because the
scope guard refuses the write under `read` (Q1).

### B4. The draft session's allowlist (#1339)

The read entries of B3, plus, for the one bound draft, the write
rows that #1339 names: `draft dossier init` (with or without `--outline`),
`mark-revision`, `snapshot`, `stamp`, `sections --citekeys --write`,
`draft retrieve search --log` and `evidence --log`, `draft render`, and
`figure new`; and the 19 rows Q4 added: `draft evidence`, both `draft
diff` modes, the seven aids' `--write`, the three always-filing aids,
`agenda --baseline` and `digest --baseline`, `figure look` (with and
without `--draft`), `dossier prune --apply` and `apply-renames`.
`draft references` and `figure sync` run bound to the draft (F1).
An entry whose first argument is the draft carries its path, for
example
`Bash(python -m chitragupta.draft render content/drafts/<slug>.md:*)`.
An entry whose draft comes later (`retrieve --log`), or whose output
path is an option (`--output-dir`), relies on the scope guard to bind
it. The hook reads this list, with `<slug>` filled in from the scope
file, while the scope file says `draft:<path>`; the server rewrites the
file when a person opens or closes the draft, and the same agent session
carries on.

### B5. Where the measurement differs from the issues

Approving the table approves these corrections; each is measured.

- **#1269 lists as read-only** `draft references`, `draft evidence`, the
  report mode of `draft diff` and "the eleven `review` aids". `draft
  references` rewrites the draft (tier 4, Q3). `draft evidence` writes a sidecar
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
  outputs. Neither writes anything, so both are tier 1. It also lists
  `figure sync`, which Q3 put in tier 4: it leaves #1270's list for
  #1272's, and #1270's issue text needs updating to match.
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
the pattern Q1's decision builds on: the core reads an environment
variable that the caller's harness sets, not the agent.

### C3. The options

- **A guard in the core, scoped by a file the server owns, with a
  pre-tool hook on the harness side (decided, Q1).** The owner first
  saw a fixed variable, `CHITRAGUPTA_WRITE_SCOPE`, set once in the
  agent's environment; that forces a new agent session whenever the
  mode changes and loses the long-running session #1261 decided on. The
  decided design:
  - **The core.** The agent's environment holds only a path,
    provisionally `CHITRAGUPTA_WRITE_SCOPE_FILE`, naming a file the
    webapp server owns and rewrites: `read`, or `draft:<path>`.
    chitragupta re-reads it on every command. Under `read`, every write
    mode in the table refuses with a typed refusal from
    `core/refusals.py` before it writes, and the three always-filing
    aids print their payload and file nothing. Under `draft:<path>`,
    the rows the draft session holds may write, and only to the bound
    draft's paths (D, S, N, R, its `figures/`); everything else refuses.
    With the variable unset, nothing changes: the CLI behaves as today.
    #1269's in-process `GET` routes pass the same scope to the builder
    as an argument, which gives #1269's "no file under the project
    changes" criterion a mechanism.
  - **The harness.** The per-command check is a pre-tool hook that asks
    the server, or reads the same scope file, for the current mode, and
    admits a command only if it matches that mode's list (B3 for
    `read`, B4 for `draft:<path>`). The one-entry-per-command lists
    become data the hook reads instead of a static permission list
    fixed at session start, so one agent session survives every read to
    draft switch and back. The entries stay one per command and mode,
    so #1335's test still holds. Unlike the rejected per-harness parser
    below, the hook only matches prefixes against the list; the flags
    are left to the core's guard.
  - **Unmeasured.** Whether each harness's hook can do this (Claude
    Code's `PreToolUse`, Codex, OpenCode's plugin), and how fast, is a
    harness fact #1335 must measure on a real session before code relies
    on it (`docs/HARNESS.md`). So is the fact that a command line which
    does not start with an entry, such as
    `CHITRAGUPTA_WRITE_SCOPE_FILE=<other> python -m ...` or `env -u
    ...`, is refused.
  - **Risks.** The scope file must not be writable by the agent: it
    lives outside every path the draft scope allows (not under
    `content/`), with permissions the server sets. A missing,
    unreadable or unparseable scope file means `read`, never
    "anything". An agent that points the variable at a file of its own
    is stopped by the hook (the measured fact above), not by the core.

  **Cost:** a guard at about 22 write selections (the 19 "guard" rows
  plus the three aids' filing) and one in each tier-2 and tier-4
  builder the draft session holds; a census test that runs every row of
  this table under `read` and asserts it refuses or files nothing, using
  the snapshot this plan's harness already takes, and that a missing
  scope file reads as `read`; the server's scope-file writer; and one
  hook per harness. This is the "core read-only switch" #1335 looked at
  on 2026-11-28, chosen by a server-owned file instead of a separate
  entry point, so the agent's commands look exactly like the skills'.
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
- **A per-harness hook that parses each command** (not the decided
  hook, which only reads the mode and matches the lists). **Cost:** three
  implementations (a Claude Code `PreToolUse` hook, Codex approval
  answers, an OpenCode plugin), each re-implementing argparse's
  abbreviations and quoting to agree with the CLI, and each drifting
  when a flag is added.
- **Leave every command with a write mode out of the read tier.**
  **Cost:** the read-only agent loses the 13 commands that share an
  entry with a write mode, among them `draft retrieve search` and
  `evidence` (the paper pane's own commands) and seven review aids.

**Decided: the guard, with a scope file and a pre-tool hook** (Q1). It
was recommended because it is the only option here that holds
against every spelling argparse accepts, because it acts on the parsed
arguments rather than on the command text. It changes neither the CLI's
surface nor any skill, one switch serves #1269's routes and both agent
sessions, and the codebase already does this twice: the gate's
`CHITRAGUPTA_GATE_CALLER`, and the retrieval index's `read_only_index`,
"the same assembly without the write, for callers that must not change
the cache".

## D. The questions and the owner's answers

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

**Decided (owner, 2026-12-01):** a guard inside chitragupta, as Option
A, but scoped by **a scope file plus a pre-tool hook** instead of a
fixed environment variable, which would force a new agent session at
every mode change and lose #1261's long-running session. The agent's
environment holds only a path (`CHITRAGUPTA_WRITE_SCOPE_FILE`) to a
file the webapp server owns and rewrites (`read`, or `draft:<path>`);
chitragupta re-reads it on every command and refuses any write outside
the current scope (the ~22 guard sites). The harness's per-command check
is a pre-tool hook that asks the server, or reads the same file, for the
current mode; the one-entry-per-command lists become data the hook
reads. One agent session survives read to draft switches. Whether each
harness's hook can do this, and how fast, is unmeasured: #1335 measures
it on a real session first. The scope file is not writable by the agent,
and a missing or unreadable one means `read`. Propagated through C3, B2
to B4 and E.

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

**Decided (owner, 2026-12-01):** Option A, as recommended. The three
rebuildable caches (`retrieval_index.json`,
`retrieval_passage_index.json`, `content/overlap/`) are named caches,
excluded by name from #1269's no-write snapshot test. A fourth name
joined them on 2026-12-04 (owner): `content/chroma/`, which chromadb
rewrites whenever a process opens the embedding index, a read
included, as the CLI's own runs do. It is not a rebuildable cache, so
the snapshot excludes it as a library's side effect rather than as a
Q2 cache.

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

**Decided (owner, 2026-12-01):** Option B, tier 4 for both, behind
the confirmation of #1272 (not the recommendation). Rows 37 and 91 moved;
`figure sync` leaves #1270's list and joins #1272's, and #1270's issue
text, which lists `figure sync`, needs updating (B5). Whether the draft
session may still run them was F1: yes, bound to its draft.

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

**Decided (owner, 2026-12-01):** Option A, as recommended. The draft
session may run the regenerable rows bound to its draft (`draft
evidence`, both `draft diff` modes, the aids' filing and `--baseline`,
`figure look`), plus `prune --apply` and `apply-renames`: 19 rows.
`--accept`, `set-language`, `acronyms-suggest --apply`, `restore`,
`export` and the book track stay human-only. The answer named `draft
references` and `figure sync` among the allowed rows before Q3 moved
them to tier 4; F1 then decided that the session may still run them,
bound to its draft, with no approval card.

## E. What each issue takes from this table

- **#1335** takes B3's 41 entries as the data the pre-tool hook reads
  under `read`, the core's scope guard and scope-file reader for the 17
  that share a write mode, the hook itself, and the first harness
  measurement: that each harness's hook can read the mode per command,
  how fast, and that an unlisted command line is refused (Q1, F2). Its
  test asserts that each entry is a tier-1 row here or one of the three
  always-filing aids, which file nothing under `read`.
- **#1339** takes B4 as the hook's data under `draft:<path>`, the
  server's scope-file rewrite when a draft is opened or closed (one
  agent session throughout), Q4's answer and F1's.
- **#1269** builds a `GET` route for each tier-1 row that has a view:
  all but `corpus discover` (R7) and the previews of R3, which need no
  page of their own, plus the unfiled views of the three always-filing
  aids. Its no-write snapshot test excludes Q2's three named caches
  and `content/chroma/` (Q2's decision, 2026-12-04).
- **#1270** takes the 27 tier-2 rows (no longer `figure sync`; its
  issue text needs updating), **#1271** the four tier-3 rows, **#1272**
  the 22 tier-4 rows (now with `draft references` and `figure sync`,
  both behind confirmation, and its own row 98), and **#1273** the four
  excluded rows as its exclusion list and this table as the census's
  expected map.
- **#1332** takes B4 for terminal drafting sessions.

## F. Follow-ups for the owner

- **F1. May the draft session run `draft references` and `figure
  sync`, now tier 4, on its bound draft?** (a) yes, bound to the draft,
  with no approval card: #1272's confirmation belongs to the webapp
  route, and the session already runs tier-4 writes on its draft
  (`stamp`, `prune --apply`, `apply-renames`); (b) yes, but each run
  raises an approval card; (c) no, human-only. Recommended: (a), since
  five drafting skills run `draft references` on every draft and
  figure-drawer runs `figure sync` on every figure, and the session's
  snapshot undoes either.
  **Decided (owner, 2026-12-01):** (a), yes, bound to the draft, with
  no approval card.
- **F2. Does the pre-tool hook read the scope file or ask the server?**
  (a) read the file, (b) ask the server, (c) whichever #1335's
  measurement shows is fast enough on each harness. Recommended: (a) by
  default, so a busy or restarting server cannot stall every command,
  with (b) only where a harness's hook cannot read a file; (c) decides
  if (a) proves too slow.
  **Decided (owner, 2026-12-01):** (a), the hook reads the scope file;
  it asks the server only where a harness's hook cannot read a file.
- **B3's two additions** (the three always-filing aids under `read`,
  and `figure sync --check` under `figure sync`'s entry). **Decided
  (owner, 2026-12-01):** keep both; the read allowlist has 41 entries.

## G. Fitted to the approval model (owner, 2026-12-01)

Later on 2026-12-01 the owner decided the approval model that
[docs/APPROVAL-MODEL.md](../docs/APPROVAL-MODEL.md) describes, and that
this table should be its data. The two fit as follows. Where an earlier
section of this plan says otherwise, this section holds.

- **G1. Three layers, one policy.** Q1's scope file and core guard stay
  exactly as decided, and the hook reads the scope file (F2). On top of
  them, one pure function in `chitragupta/core/`, `decide(command line,
  scope) → allow | deny | ask`, matches each command line against B3
  (under `read`) or B4 (under `draft:<path>`). The webapp answers
  **every** harness approval request with `decide`, and a terminal hook
  calls the same function. `decide` reads flags only to turn *allow*
  into *ask* (H2); the guard handles them.
- **G2. *Ask* is a card, not a refusal.** A command outside the
  scope's list, or missing from this table, is no longer refused. In the
  webapp it raises a card that blocks the Agent pane, waits with no
  timeout, and counts a crash, an error or a closed tab as *deny*. In a
  terminal it raises the harness's own prompt. A card answered *once*
  for a command outside the scope adds a one-shot entry for exactly that
  command to the scope file, which the guard uses up (#1335's plan
  settles the format).
- **G3. The draft session is the draft scope of one agent session.**
  The scope file changes to `draft:<path>` when a person answers a card
  with *for this draft* or chooses a draft in the top bar. B4's rows are
  unchanged.
- **G4. "Human-only" now means "never without a person".** The rows this
  plan keeps human-only (R5's book track, `agenda --accept`,
  `set-language`, `acronyms-suggest --apply`, `restore`, `export`) ask
  through a card every time, and no grant covers them. Tier 3 and the
  excluded rows stay refused whatever is answered, as do writes to
  `.bib`, `papers/`, the ledger, the `outline.md` generator, the scope
  file, and the agent configuration directories.
- **G5. Sign-offs** (`draft spec sign`, `draft unit accept`) are recorded
  by a person's own click in the page (#1272's route, with its
  confirmation), **or** by the agent after a card in the Agent pane,
  whose text states what is recorded. No grant covers a sign-off. This
  replaces decision 8's "sign-offs only from a human action" and the
  sign-off lines of R5 and B4. In the OpenCode terminal the plugin
  refuses sign-offs instead, because its prompt cannot show the
  card's text.
- **G6. Harness facts measured since Q1.** `docs/HARNESS.md`'s section
  "Approval channels and per-call checks" records them. Two change
  Q1's harness side:
  - a Codex hook's *ask* and *allow* are ignored, so in the webapp the
    server's answers to Codex's approval requests carry `decide`;
  - OpenCode's "Allow always" grants `chitragupta *`, so the server
    answers `once` and never `always`.

## H. Changes after approval (owner, 2026-12-01)

The owner's answers to the WA plans' questions, later on 2026-12-01,
change the table in five places. Where an earlier section says
otherwise, this section holds.

- **H1. Row 98, `draft dossier skeleton`** (#1272's plan, B). The
  `outline.md` generator #1272 requires is a leaf of its own: tier 4,
  always denied to the agent (`decide`'s rule 3, the builder's
  `refuse_always`), in neither allowlist, routed by #1272 for a
  person's click. The counts move to 98 rows (69 leaves, 29 modes) and
  22 tier-4 rows; the draft session's 70 rows are unchanged, and 28
  stay out.
- **H2. Write flags ask.** `decide` turns *allow* into *ask* when a
  line on an allowed entry carries a write flag of a row the scope does
  not list, or an abbreviation of one (#1335's plan, E, rule 7). So
  `agenda --accept`, `acronyms-suggest --apply` and `union --write`
  ask, as G4 promises, and under `read` every "guard" row asks. The
  guard stays the last line. No row or entry changes.
- **H3. One read rule.** Decision 4's `Read(./content/**)` widens to
  reads inside `content/`, `.claude/skills/`, `.agents/skills/`,
  `.opencode/skills/` and of `AGENTS.md`, for every harness, with
  reads of the webapp's runtime folder, the scope file and the harness
  homes refused; for Codex, a plain read line (`cat`, `sed -n`, `head`,
  `tail`, `rg`, `grep`, `ls`) inside those roots counts as a read
  (APPROVAL-MODEL.md, "The read rule").
- **H4. Rows 21, 31 and 46 have no page.** The main table said #1269
  for them while E said they need no page; the main table now says "no
  page", as E does (#1269 read-views plan, Q1).
- **H5. Row 97's files leave the project.** `server.json`, its lock and
  `open.html` move out of `content/.webapp/` into a per-user runtime
  folder, `~/.local/state/chitragupta/<hash>/` (#1339's plan, B, as the
  owner decided on 2026-12-03), and the root's
  `opencode.json` and `opencode.jsonc` join G4's always-denied writes
  (#1341's plan, Q1).
