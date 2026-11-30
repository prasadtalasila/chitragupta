# PL-4: separate each command's core from argparse and `print` (#1280)

Status: **in progress.** Written 2026-11-29 on `origin/main` at
0f988008b (#1300, #1279's S2). Its open questions were decided, and its
claims checked against e0ea3fc25 (#1307, #1279's S6), on 2026-11-29
before S0: section F, and "Corrections after #1279" below. Epic #1278,
step 4 of 5: after #1279, and the step that closes the epic.

**Written for** whoever implements #1280, one PR at a time, and for the
owner reviewing those PRs. It says what every command's core function
takes and returns, what each of the 74 printing modules becomes, how a
refusal, a verdict and a progress line each leave the core, in which
order the PRs land, and how each PR proves that no output changed.

**Assumed:** the ten decisions below; `plans/1281-core-move.md` and
`plans/1279-cli.md`, whose Outcomes and lessons this plan builds on;
the layout #1279 **ends** with (its section A table and Outcome: S3 to
S6 not yet merged when this was written); #1274's owner comment
("Proposed file layout"); the ratchet in
`tests/test_import_direction_scan.py`.

**Not covered here:** the shared envelope fields (`verb`, `command`,
`version` on every payload), `--json` on the 43 commands that lack it,
JSON Lines for `corpus sync` and `enrich` (all #1275); generating JSON
Schema and TypeScript from the payloads (#1276); fixing the thread-safety
findings in B10 (#1269 decides how in-process calls run); `frontend/`.

## Intent

Every command and mode in `command_help.HELP` gets a core function that
takes typed arguments and returns a payload declared as a `TypedDict`,
never prints, never exits and never touches argparse. Each
`cli/<layer>/<verb>.py` parses, calls it, prints `render_text(payload)`
(or the JSON it already prints) and exits. A refusal is an exception
raised in the core; a verdict is a value in the payload. Text output is
byte-identical throughout; the JSON of the 24 `--json` commands keeps
every field and may only gain some. When the last PR lands, every
ratchet allowlist is empty and the epic closes.

## Decisions this plan builds on

Made by the owner and not reopened here:

1. One core function `build_<verb>(...)` per command: typed arguments
   in, result out, no `print`, `sys.exit` or `argparse`. The
   `cli/<layer>/<verb>.py` module keeps `build_parser()` and `main()`.
2. The payload is a `typing.TypedDict` beside its builder; standard
   library only in the core.
3. For the 24 `--json` commands the payload **is** today's JSON
   document. Where the text shows something the JSON lacks, the JSON
   gains a field. The text stays byte-identical.
4. A refusal is a typed exception; `cli/` maps it to today's exit code
   and the webapp to an HTTP status, from one definition. A verdict is
   returned, and one core function `exit_code(payload)` gives the code.
5. Progress leaves the core as events through an `on_event` callback
   (`corpus sync`, `enrich`); `cli/` renders each to today's line.
6. The worklist is all 74 printing modules; the plan classifies each.
7. Tests split alongside, into `tests/core/<layer>/` and
   `tests/cli/<layer>/`, assertions unchanged; the 29 "tests/core
   imports cli" entries leave as their subjects split.
8. The envelope, new `--json` flags and JSON Lines are #1275's.
9. At the end: every allowlist and `SHIM_TARGETS` empty, the lazy
   `main` re-exports gone, no `core/` module imports `argparse`, calls
   `print` or `sys.exit`, coverage 100% line and branch on Linux and
   Windows.
10. Every PR carries a PATCH bump, J included, and the closing PR,
    S14, carries the series' one MINOR bump and is followed by a
    release (owner, 2026-11-29; section D).

## How this was measured

**Verified by running a script** (on 0f988008b, from the worktree with
`PYTHONPATH=.`, scripts kept in an untracked folder, not committed):

- **The help tree's leaves.** Patching `ArgumentParser.print_help`,
  calling `chitragupta.__main__.main([*path, "--help"])` for every path
  in `HELP`, and walking each caught parser's subparsers: **68 leaves**,
  67 commands and modes plus `webapp`, matching #1275's census of 67;
  **24 accept `--json`**. `draft gate` is hand-rolled and has no parser.
- **The allowlists today:** "core calls print" 74, "core imports
  argparse" 29 (every one of them also prints), "core imports the cli
  layer" 28, "webapp imports the cli layer" 2, "tests/core imports cli"
  29; `LEGACY_CLI` 6, `SHIMS` 9, `SHIM_TARGETS` 3. At #1279's end
  (e0ea3fc25): the four rules at 74, 29, 28 and 29, "webapp imports the
  cli layer" gone (S5), `LEGACY_CLI` gone (S6), `SHIMS` 10 with the
  `__main__.py` shim, `SHIM_TARGETS` 3.
- **Every `print` and `logging_setup.say` call** in `core/` and `cli/`,
  with its function, stream and `end=` (630 lines of output): the
  source of section A's "text is made of" column and the
  classification in A3.
- **Every non-zero `return <code>`** in command code with its enclosing
  `except` clause or `if` test: 125 sites, the refusal inventory in B2.
- **Module-level state in `core/`**: `global` writes,
  `functools.cache`/`lru_cache`, module-level containers, reads of
  `sys.argv`, `sys.stdout`, `sys.stdin` and `os.environ`, `signal`
  calls: section B10.
- **The 29 "tests/core imports cli" files**: the CLI names each
  imports. **Calls to a core package's lazy `main`** in `tests/core/`:
  25 files, 18 of them not on the allowlist (224 call sites by regex).
  **67 `tests/core/` files call some `.main(`**: the test-split
  surface.
- The five kept-old-bytes strings and the LaTeX header comments, and the
  four committed sample provenance reports that carry one of them.

**Inferred, not run:** the payload contents in A1 for modules read only
through their `print` calls (marked "confirm" where the slice must
check); per-PR file counts; that `render_text` for every review aid can
be fed from its payload without reading the result object (true for the
three read in full: agenda, provenance, digest).

### Corrections after #1279

Issue #1279 finished after this plan was written. Checked against
e0ea3fc25 on 2026-11-29, before S0, each corrected where it stands:

- **No `main` in `core/` can install the sink.** `doctor`, `init` and
  `install` keep their `main` in `core/` until S13, and a core module
  may not import `cli/_run.py`. `chitragupta doctor` (and `init`,
  `install`) gets the sink from `cli/main.py`; `python -m
  chitragupta.doctor` (and the other two) runs with none until S13
  points their shims at `cli/` (B4, S0's row in D).
- **`prog_for_command`** (#1279 S5, `core/progname.py`) reads
  `sys.argv[0]` as `prog_for` does; B9 and B10 name both.
- **`EXIT_COMMAND_REMOVED`** is `cli/corpus/sync.py`'s, not a core
  `sync` module's (B2).
- **The harness** grew past `s1/` and `s2/`: #1279's last slices left it
  in the scratchpad's `c3/`, `c5/` and `c6/`, and the invocation set is
  380, not 235 (C).
- **The standard-stream rule's offenders** are eight, measured in S0,
  not `_annotate.py` alone (S0's row in D).

## A. The inventory

### A1. Commands

"Logic" is where the command's code sits at the end of #1279. "One
value" means text and JSON are already rendered from one object;
"side by side" means two computations. Exit codes: **R** a refusal,
**V** a verdict, with what produces it.

| # | Command | Logic (end of #1279) | `--json` | Text is made of | Exit codes | Text and JSON | Payload must hold |
| --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `corpus sync` | `cli/corpus/sync.py::run`, `sync_decide`, `sync_report`, `sync_residue`, `bib_reader` (via `bib_integrity`, `bib_tables`), `sync_pool`, `logging_setup` | no | progress lines on stdout while running; `logger` WARNING/ERROR and `[k/N]` INFO on stderr; a summary tail | V 1 parse failure, V 3 bib integrity (`_exit_code`); R 2 lock held, R 1 `PruneRefused` (stderr) | -- | B8 |
| 2 | `corpus ledger` | `cli/corpus/ledger.py` | no | one of five views: counts summary, one item, item list and count, collection lines, empty or no-ledger instruction | V 1 unknown `--citekey` (stdout); R 2 collection (stderr); R 3 unreadable (stderr); no ledger is exit 0 on stdout | -- | B7 |
| 3 | `corpus topics` | `core/corpus/seed_topics.py` | no | `report()` text, or a hint naming `prog_for('enrich')` | V 1 no report, unknown `--topic` (stdout) | -- | seed-topics path, `--topic`, the report data (`topics`, `unmatched`, `n_docs`) or none |
| 4 | `corpus discover` | `core/corpus/discover/` | yes | a view's prose, rendered from its `data`; a `note:` line (text only) | R 1 missing artefact, no match, write failure; R 2 flags that do not compose (14 sites) | one value, except `note` | each view's `data` as today, plus `note` |
| 5 | `draft gate` | `core/draft/citation_gate.py`, `citation_gate_report.py`, `gate_liveness.py` | no | per file an `OK`/`FAIL` block (stdout); empty-ledger WARNING and liveness notes (stderr) | V 1 unresolved key or path outside `content/`; R 2 no argument; R 3 unreadable ledger; missing file: traceback (#1302) | -- | per file: path, verdict, citation count, unknown keys with line and reason, the outside-content message; the ledger problem |
| 6 | `draft dossier init` | `dossier/_create.py` | no | `Dossier:` line, created files, no-ledger note | R 1 `DossierError` | -- | dossier path, complete or created names, fingerprint recorded |
| 7 | `draft dossier status` | `dossier/_status.py`, `_drift_report.py` | yes | single: files, versions summary, retrieval, outline, drift, fingerprint; `--all`: drift summary | text: V 1 no dossier (stdout), R 2 neither or both arguments; `--json`: 0 always | **side by side**: text from `status()`, JSON from `drift()` | F Q3 |
| 8 | `draft dossier mark-revision` | `dossier/_retrieval.py` | no | one line; `[warning] ... no snapshot taken` (stderr) | R 1 `DossierError` | -- | path, label, snapshot problem |
| 9 | `draft dossier apply-renames` | `dossier/_renames.py` | yes | `renamed` lines, `[refused]` (stderr), re-check note | V 1 any refused | one value | `applied`, `refused` as today |
| 10 | `draft dossier snapshot` | `dossier/_versions.py` | no | one line | R 1 no draft | -- | snapshot name, draft |
| 11 | `draft dossier versions` | `dossier/_versions.py` | yes | one line per snapshot | 0 | one value | a **list** of snapshot entries (F Q4) |
| 12 | `draft dossier stamp` | `dossier/_draft_fingerprint.py` | no | one line | R 1 no draft, no dossier (both on **stdout**) | -- | draft, digest |
| 13 | `draft dossier sections` | `dossier/_sections.py` | no | span table and hint; `--citekeys` table | R 1 no draft, `--write` without `--citekeys`, no headings, no dossier | -- | spans, lines, depth, titles; per-section citekeys; unattributed keys |
| 14 | `draft dossier prune` | `dossier/_prune.py` | no | per-key lines, dry-run hint | R 1 no draft (stdout); V 1 a refused key | -- | per key a message; applied or dry run |
| 15 | `draft dossier outline` | `dossier/_outline.py` | no | sections (stdout); problems and the count line (stderr) | R 1 no `outline.md`; V 1 problems | -- | path, sections (brief, claims, queries), problems |
| 16 | `draft dossier brief` | `dossier/_brief.py` | no | header lines (**stderr**), blocks (stdout), gap warnings (stderr) | R 1 no arguments, no dossier, unknown section; V 1 nothing resolved | -- | label, asked count, blocks, missing keys, section |
| 17 | `draft dossier set-language` | `dossier/_language.py` | no | one line | R 1 (stderr) | -- | language, scope |
| 18 | `draft dossier acronyms-suggest` | `dossier/_acronyms.py` | no | suggestions or written entries, case reminder | 0 (refusal text on stdout, confirm) | -- | suggested or written entries, target path |
| 19 | `draft dossier check-evidence` | `dossier/_evidence_check.py` | no | `[warn]` lines (stdout) | R 1 no dossier (stdout) | -- | repeated blocks, repeated fields, reworded claims with scores |
| 20 | `draft dossier list` | `dossier/__init__.py::_cmd_list` | no | names and a count | 0 | -- | dossiers directory, names with markers |
| 21 | `draft dossier export` | `dossier/_archive.py` | no | archive path, size, restore hint | R 1 `DossierError` (stderr) | -- | archive path, file count, size |
| 22 | `draft dossier restore` | `dossier/_archive.py` | no | plan summary, dry-run hint | R 1 no archive, `DossierError`, `TarError` | -- | archive, performed, new and overwritten paths |
| 23 | `draft retrieve search` | `cli/draft/retrieve.py`, `_retrieve_passages.py`, `retrieval*`, `retrieval_added`, `retrieval_cache`, `collection_filter` | no | ranked results, judge hint, count line, `Logged to` (stdout); notes (stderr) | R 1 no ledger, `--y-prev` with passages, no outcome; R 2 collection | -- | query, unit, results (citekey, score, title, snippet or passage), chars, log path or log error; notes as events |
| 24 | `draft retrieve evidence` | `cli/draft/retrieve.py` | no | passages | R 1 | -- | citekey, passages |
| 25 | `draft references` | `core/draft/references.py` | no | the draft with its References section applied | R 1 `KeyError`, outside `content/`, no ledger | -- | the rendered Markdown (the text is the object) |
| 26 | `draft evidence` | `core/evidence_appendix.py` | no | written path, or "no quoted evidence" | R 1 four sites | -- | input, written path or none |
| 27 | `draft render` | `cli/draft/render.py`, `render_output/` | no | output path (stdout); renderer notes (stderr); refusals `[error]`/`[missing-binary]` on **stdout** | R 1 | -- | output path, format, look lines |
| 28 | `draft style` | `core/draft/style_check.py` | yes | `report(payload)` lines, `WARNING:` lines | R 2 `ValueError` | one value | as today |
| 29 | `draft spec init` | `cli/draft/spec.py` | no | `Wrote` line and the skeleton's lines | R 1 exists, `SpecError` | -- | path, lines |
| 30 | `draft spec show` | `cli/draft/spec.py` | no | the tree, or one unit | R 1 unknown unit, problems | -- | title, author, units, or one unit |
| 31 | `draft spec sign` | `cli/draft/spec.py` | no | breakdown, digest, moved chapters | R 1 problems | -- | breakdown counts, digest, path, moved and gone chapters |
| 32 | `draft spec status` | `cli/draft/spec.py` | no | breakdown and sign-off state | V 1 not signed, changed | -- | title, breakdown, recorded and current digest |
| 33 | `draft spec align` | `spec/_align.py` | yes | header `spec: title`, chapters | V 1 findings; R 1 problems | one value, but the header | report as today, plus `spec` and `title` |
| 34 | `draft spec seed` | `spec/_seed.py` | no | per chapter lines | R 1 not signed, problems | -- | chapters with verbs and titles |
| 35 | `draft unit contract` | `cli/draft/unit.py` | yes | the contract | R 1 | one value (`sort_keys`) | as today |
| 36 | `draft unit accept` | `cli/draft/unit.py` | no | two lines | R 1 `_refuse` | -- | unit, digest, path |
| 37 | `draft unit status` | `cli/draft/unit.py` | yes | rows, count, orphans | V 1 not all accepted | one value (`sort_keys`) | as today |
| 38 | `draft registry build` | `cli/draft/registry.py` | no | `Wrote` lines, coverage | R 1 problems, missing binary, conversion | -- | written paths, coverage, problems |
| 39 | `draft registry index` | `cli/draft/_registry_index.py` | no | summary; problems (stderr) | R 1 | -- | entries, sources, problems, warnings |
| 40 | `draft registry check` | `cli/draft/registry.py` | no | findings | 0 | -- | coverage, findings |
| 41 | `draft registry excerpt` | `cli/draft/registry.py` | no | Markdown excerpt | R 1 | -- | terms, symbols, anchors |
| 42 | `draft tldr write` | `core/draft/tldr.py` (reads **stdin**) | no | `wrote` line | R 1 `TldrError` | -- | path; the summary is an argument |
| 43 | `draft tldr show` | `core/draft/tldr.py` | yes | description | R 1 | one value (`sort_keys`) | as today |
| 44 | `draft figures` | `core/draft/draft_figures.py` | yes | figure records or the reason | R 1 two sites | one value | as today |
| 45 | `draft diff` | `cli/draft/diff.py` | yes | the report; redline PDF path (stdout, or stderr under `--json`) | R 1 `_FAILURES` | one value, but the PDF path | as today, plus `redline` |
| 46 | `review provenance` | `core/review/citation_provenance.py` | yes | the written-files summary | R 1 missing draft or outside `content/` | **side by side** | the aid payload, plus `written` |
| 47 | `review verbatim overlap` | `verbatim_check/_overlap.py` | no | runs found | 0 | -- | citekey, n, runs |
| 48 | `review verbatim scan` | `verbatim_check/_scan_cmd.py` | yes | `format_scan`; summary under `--write` | R 1, R 2 `--min-run` | side by side | as today, plus `written` |
| 49 | `review verbatim recheck` | `verbatim_check/_recheck.py` | yes | `format_recheck` (reads the loaded baseline too) | R 2 bad baseline | side by side | as today; confirm what of the baseline the text shows |
| 50 | `review verbatim locate` | `verbatim_check/_overlap.py` | no | page count, phrase hits | 0 | -- | citekey, pages, hits |
| 51 | `review coverage` | `citation_coverage.py` | yes | `format_report`; summary under `--write` | R 1 | side by side (`_emit.emit`) | as today, plus `written`; confirm |
| 52 | `review synthesis` | `synthesis.py` | yes | as 51 | R 1 | side by side | as 51 |
| 53 | `review figure` | `figure_layout/__init__.py` | yes | as 51 | R 1 | side by side | as 51 |
| 54 | `review uncited` | `uncited_prose.py` | yes | as 51 | R 1 | side by side | as 51 |
| 55 | `review quotation` | `quotation.py` | yes | as 51 | R 1 | side by side | as 51 |
| 56 | `review agenda` | `agenda/` | yes | written summary; `--baseline`: `format_recheck` and summary; `--accept` messages | R 1, R 2 baseline, R 2 not acceptable | side by side | B6 |
| 57 | `review support` | `claim_support.py` | yes | as 51; "support: not run" (stderr) | R 1 | side by side | as 51 |
| 58 | `review union` | `citekey_union.py` | yes | as 51 | R 1 | side by side | as 51 |
| 59 | `review digest` | `verbatim_digest.py` | yes | written summary; `--baseline`: `format_recheck` | R 1, R 2 | side by side | as today, plus `written` |
| 60 | `enrich` | `cli/enrich.py`, the stage modules, `_scope.py`, `embed_index.py`, the `docling_*` modules | no | `Target`/`Corpus` lines, `=== stage ===`, per-document progress (partial lines), `[status]` results, summary | V 1 a stage errored; R 2 lock, R 1 no ledger (both on **stdout**); scope refusals | -- | stage results, summary; events for the rest |
| 61 | `init` | `core/init.py` | no | one line per file | R 1 scaffold refusals | -- | the report lines |
| 62 | `doctor` | `core/doctor.py` | no | one line per check | 0 | -- | checks (tag, message) |
| 63 | `install` | `core/install.py` | no | `About to run` line, then the child's own output (inherited file descriptors) | R 1 refused stage, no bash; the child's code | -- | stage, command; the child's return code |
| 64 | `figure sync` | `cli/figure/sync.py` (after #1279 S4) | no | per-file actions, counts | V 1 `--check` and a stale file; R 2 house block | -- | outcomes (action, path, detail) |
| 65 | `figure new` | `cli/figure/new.py` | no | `created` lines | R 2 | -- | created figure and twin, or the missing twin |
| 66 | `figure look` | `cli/figure/look.py` | no | look lines, page lines, notes | R 2 five sites | -- | looks, pages, notes |
| 67 | `figure check` | `cli/figure/check.py` | yes | path, page row, findings | R 2 unreadable, missing binary; 0 otherwise | one value (from `result`) | as today; confirm `path` |
| 68 | `webapp` | `cli/webapp.py`, `webapp/serve.py` | no | the URL line; a server | as #1279 left it | -- | **not a payload command**: it serves until stopped |

### A2. Where the text shows what the JSON lacks

Each is a field the JSON gains (decision 3), always appended at the end
of the object it extends, so the old document is an unchanged prefix:

| Command | Text shows | Field added | Evidence |
| --- | --- | --- | --- |
| `review provenance`, `agenda`, `digest` (bare mode) | the written-files summary is the whole text | `written: {format: path}` | `_emit.announce`: text is `print_written` alone |
| the eight `--write` aids and `verbatim scan --write` | the summary after the report | `written` | `_emit.emit`, `_scan_cmd.cmd_scan` |
| `review agenda --accept` | `accepted \`id\` [class]: summary` lines | `accepted_now: list[str]` | `_accept.apply` |
| `draft dossier status <draft>` | files, versions, retrieval, outline, fingerprint | the status fields, in `.dossiers[0]` | `_status._cmd_status`: two functions (Q3) |
| `draft spec align` | `spec_path: title` | `spec`, `title` | `_align._cmd_align` |
| `draft diff --format pdf` | the redline PDF's path | `redline` | `cli/draft/diff.py::_diff` |
| `corpus discover <phrase>` (topic view) | `note: ...` | `note` (the search view has it already) | `discover/__init__._run` |

To confirm in their slices, each by the purity check in section C
(the text must render from the JSON-round-tripped payload): the seven
`format_report` aids, `verbatim recheck` (its text reads the loaded
baseline), `figure check` (its first line is a path).

Past cases of drift (#580, #587, #594, #331, `c1275.md`) were all
refusals or write notes printed into a JSON stdout, or a name spelled
two ways. All four are fixed on `main`; B2's refusal path and B5's
"one constant per status name" keep them fixed.

### A3. The 74 modules, classified

Classes, from decision 6:

- **C, command**: holds a command's logic and its text. Splits into a
  `build_*` in the core and `render_text` in `cli/`.
- **P, progress**: prints stdout lines while `sync` or `enrich` runs.
  Becomes events.
- **D, diagnostic**: a note or warning on stderr from library code that
  several commands reach. Becomes a `Notice` event (B4), rendered by
  `cli/` on the stream it uses today.
- **F, refusal helper**: prints a refusal and returns a code. Raises.
- **X, process-level**: runs in a signal handler or a child process,
  where no caller's callback can be reached (F Q6).

| Module | Serves | Class | What happens to its output |
| --- | --- | --- | --- |
| `core/collection_filter.py` | `retrieve search` | F | `resolve_args` raises `UsageRefused` |
| `core/config_path.py` | sync, every path read from the ledger | D | `confined_path`'s WARNING, a note |
| `core/corpus/bib_integrity.py` | sync | P | three stdout WARNINGs, report notices |
| `core/corpus/bib_tables.py` | sync | P | four stdout WARNINGs, report notices |
| `core/corpus/discover/__init__.py` | discover | C | build and refusals |
| `core/corpus/discover/_export.py` | discover `--html`, `--app` | C | write failure raises |
| `core/corpus/discover/_views.py` | discover | C | `emit` goes; 14 usage refusals raise |
| `core/corpus/enrich/_scope.py` | enrich `--for-draft` | P, F | scope lines are events; refusals raise |
| `core/corpus/enrich/embed_index.py` | enrich | P | partial-line progress events |
| `core/corpus/logging_setup.py` | sync, enrich | P | `say()` emits and logs; the print is `cli/`'s |
| `core/corpus/pdf_text/_interrupt.py` | sync, enrich | X | SIGINT runs in the main thread: an event (B4) |
| `core/corpus/pdf_text/_worker.py` | sync | X | child process: F Q6 |
| `core/corpus/seed_topics.py` | topics | C | |
| `core/corpus/sync_decide.py` | sync | P | `no-pdf`, `pruned`, `stale`, refusal-to-prune lines |
| `core/corpus/sync_report.py` | sync | P, C | preflight are events; the tail is `render_text` |
| `core/corpus/sync_residue.py` | sync | P | the residue block, one event |
| `core/doctor.py` | doctor | C | |
| `core/draft/acronyms.py` | retrieve, style, dossier | D | the once-per-path note (B10) |
| `core/draft/citation_gate.py` | gate | C | |
| `core/draft/citation_gate_report.py` | gate | C | moves to `cli/` as the renderer |
| `core/draft/dossier/__init__.py` | dossier `list` | C | plus the lazy `main` |
| `core/draft/dossier/_acronyms.py` | `acronyms-suggest` | C | |
| `core/draft/dossier/_archive.py` | `export`, `restore` | C | |
| `core/draft/dossier/_brief.py` | `brief` | C | stderr headers and warnings are rendered by `cli/` |
| `core/draft/dossier/_create.py` | `init` | C | |
| `core/draft/dossier/_draft_fingerprint.py` | `stamp` | C | |
| `core/draft/dossier/_drift_report.py` | `status --all` | C | moves to `cli/` as the renderer |
| `core/draft/dossier/_evidence_check.py` | `check-evidence` | C | |
| `core/draft/dossier/_language.py` | `set-language` | C | |
| `core/draft/dossier/_outline.py` | `outline` | C | |
| `core/draft/dossier/_prune.py` | `prune` | C | |
| `core/draft/dossier/_renames.py` | `apply-renames` | C | |
| `core/draft/dossier/_retrieval.py` | `mark-revision` | C | its `[warning]` is a payload field |
| `core/draft/dossier/_sections.py` | `sections` | C | |
| `core/draft/dossier/_status.py` | `status` | C | |
| `core/draft/dossier/_versions.py` | `snapshot`, `versions` | C | |
| `core/draft/draft_figures.py` | `figures` | C | |
| `core/draft/gate_liveness.py` | gate | D | two stderr notes |
| `core/draft/references.py` | references | C | |
| `core/draft/render_output/__init__.py` | render and everything that renders | D | `[prefix] warning`; plus the lazy `main` |
| `core/draft/render_output/_floats.py` | same | D | `[floats]`, `[float-page]` |
| `core/draft/render_output/_pandoc.py` | same | D | `[pandoc] line` |
| `core/draft/render_output/_substitution.py` | same | D | `[math]` |
| `core/draft/render_output/_tex_preview.py` | same | D | `[preamble]` |
| `core/draft/render_output/_tikz_libraries.py` | same | D | `[tikz-libraries]` |
| `core/draft/render_output/_unicode.py` | same | D | `[unicode]` |
| `core/draft/retrieval_added.py` | retrieve, discover | D | `announce` emits; `describe` stays |
| `core/draft/retrieval_cache.py` | retrieve | D | `note_missing_parsed` (B10: a global) |
| `core/draft/spec/_align.py` | `spec align` | C | |
| `core/draft/spec/_read.py` | spec, unit, registry | F | `report_problems` raises `SpecProblems` |
| `core/draft/spec/_seed.py` | `spec seed` | C | |
| `core/draft/style_check.py` | style | C | |
| `core/draft/tldr.py` | tldr | C | stdin is read by `cli/` |
| `core/evidence_appendix.py` | evidence | C | plus the private-use note (D) |
| `core/init.py` | init | C | |
| `core/install.py` | install | C | `remedy()` stays in the core |
| `core/review/__init__.py` | every aid | C, D | `print_written` moves to `cli/`; skipped-format warnings are notes |
| `core/review/_emit.py` | every aid | C | splits: filing to the core, printing to `cli/review/_emit.py` |
| `core/review/agenda/__init__.py` | agenda | C | |
| `core/review/agenda/_accept.py` | agenda `--accept` | C, F | messages are events; `NotAcceptable` raises |
| `core/review/agenda/_refresh.py` | agenda `--baseline` | D, F | `ledger_refusal` raises; `[warn]` a note; no more `main(argv)` calls |
| `core/review/citation_coverage.py` | coverage | C | |
| `core/review/citation_provenance.py` | provenance | C | |
| `core/review/citekey_union.py` | union | C | |
| `core/review/claim_support.py` | support | C | "support: not run" a note |
| `core/review/figure_layout/__init__.py` | review figure | C | |
| `core/review/quotation.py` | quotation | C | |
| `core/review/synthesis.py` | synthesis | C | |
| `core/review/uncited_prose.py` | uncited | C | |
| `core/review/verbatim_check/__init__.py` | verbatim | C | |
| `core/review/verbatim_check/_overlap.py` | `overlap`, `locate` | C | |
| `core/review/verbatim_check/_recheck.py` | `recheck` | C | |
| `core/review/verbatim_check/_scan_cmd.py` | `scan` | C | |
| `core/review/verbatim_digest.py` | digest | C | |

**Counts**, by the first class listed: C 49, P 8, D 13, F 2, X 2
(74). Every module that imports
`argparse` is a C. No module is "not a command at all" except the two
X modules; the D modules serve commands but are not one.

### A4. Command code the allowlists do not see

The ratchet counts `print` calls by module, so it misses these, and
this issue must split them all the same:

- **Indirect printers**, through `logging_setup.say()`:
  `enrich/_docling_cache.py`, `_docling_crops.py`, `_docling_figures.py`,
  `_docling_pool.py`, `docling_parse.py`. They become events when `say`
  does (D, S4).
- **Logic in `cli/`**, moved there whole by #1279: `cli/corpus/sync.py`
  (`run`, which #1279 named), `cli/corpus/ledger.py`,
  `cli/draft/retrieve.py`, `_retrieve_passages.py`, `render.py`,
  `spec.py`, `unit.py`, `registry.py`, `_registry_index.py`, `diff.py`,
  `cli/enrich.py`, and the four `cli/figure/` verbs. `plans/1279-cli.md`
  said #1280's worklist did not include figure; decision 1 makes it
  include every command, so it does (S12).
- **Terminal formatters in the core** that print nothing themselves:
  `_citation_coverage_render.format_report` and its six siblings,
  `agenda/_recheck.format_recheck`, `verbatim_check/_recheck.format_recheck`,
  `_scan_cmd.format_scan`, `_digest_recheck.format_recheck`,
  `seed_topics.report`. Each becomes a function of the payload (B9).

## B. The design

### B1. Where things live

| What | Where | Imports |
| --- | --- | --- |
| `Refusal` and its subclasses | `core/refusals.py` (new); existing exceptions such as `ledger.NoLedger` gain it as a base | standard library |
| `Event`, `Notice`, `OnEvent`, `emit`, `sink` | `core/events.py` (new) | standard library |
| verdict functions and `exit_code(verb, payload)` | each command's module, plus the table in `core/verdicts.py` (new) | lazy, by module name |
| `build_<verb>` and `<Verb>Payload` | beside today's logic, in the core module that holds it | core only |
| Markdown, `.tex`, `.pdf`, `.json` reports a command files | core (unchanged: `core/review/_<aid>_render.py`) | core |
| `build_parser`, `main`, `render_text` | `cli/<layer>/<verb>.py` | core |
| the shared runner (parse, call, print, exit, refusal) | `cli/_run.py` (new) | core |
| the aid filing and the written-files summary | `core/review/__init__.py` (filing), `cli/review/_emit.py` (printing, `--formats`) | |

### B2. Refusals

A refusal means the command could not do its work: nothing it was
asked for exists on stdout. **The exit code is decided where it is
decided today**: each class carries the code most of its sites use,
a site that uses another code today passes it when it raises, and the
webapp reads only the class's HTTP status.

```python
# chitragupta/core/refusals.py
from typing import ClassVar


class Refusal(Exception):
    """The command could not do its work. Never a verdict."""

    exit_code: int = 1
    http_status: ClassVar[int] = 422

    def __init__(self, message: str, *, exit_code: int | None = None) -> None:
        super().__init__(message)
        if exit_code is not None:
            self.exit_code = exit_code


class NotFound(Refusal):          # 1, 404: a named draft, dossier, file
    http_status = 404

class OutsideProject(Refusal):    # 1, 403: config.OutsideContentDir
    http_status = 403

class UsageRefused(Refusal):      # 2, 400: flags that do not combine
    exit_code = 2
    http_status = 400

class Conflict(Refusal):          # 1, 409: exists already, not signed
    http_status = 409

class ToolMissing(Refusal):       # 1, 503: pandoc, LuaLaTeX, bash
    http_status = 503

class WriterBusy(Refusal):        # 2, 409: runlock.AlreadyRunning
    exit_code = 2
    http_status = 409

class CommandRemoved(Refusal):    # 64, 410: python -m chitragupta.sync
    exit_code = 64
    http_status = 410
```

Existing exceptions keep their names and their current base, and gain
a second, so every `except` that catches them today still does:
`NoLedger(Refusal, RuntimeError)` (1, 409), `StaleLedger` and
`UnreadableLedger` under it (1, 503 for the second),
`AlreadyRunning(WriterBusy, RuntimeError)`,
`OutsideContentDir(OutsideProject, RuntimeError)`,
`PruneRefused(Conflict, RuntimeError)`, render's and style's
`MissingBinary(ToolMissing, RuntimeError)`, `ConversionError`,
`DossierError` (and `RenamesRefused` under it), `VersionError`,
`SpecError`, `UnitError`, `TldrError`, `SeedTopicsError`,
`ScaffoldSourceMissing`, `ScaffoldTargetUnsafe`, `NotAcceptable`,
`figure._new.Refused`, `FigureIndexError` and `_data.MissingArtefact`,
each under the class its message describes. Two do **not** become
refusals: `pdf_text.MissingBinary` (a `BackendUnavailable`, counted per
document inside a sync that carries on) and `RenamesRefused`'s partial
result, which `apply-renames` turns into a verdict. A refusal raised as
a built-in today (`FileNotFoundError` from `require_reviewable`, the
`ValueError`s of `style`, `verbatim` and the baselines) is converted at
the builder's own `except`, `raise NotFound(str(exc)) from exc`, since a
built-in cannot take a base. `ledger.EXIT_UNREADABLE`,
`runlock.EXIT_ALREADY_RUNNING` and `cli/corpus/sync.py`'s
`EXIT_COMMAND_REMOVED` stay as names, equal to the codes, because hooks
restate them.

S0 chose the class each message describes: `DossierError`,
`VersionError`, `ConversionError`, `TldrError`, `SeedTopicsError` and
the two `Scaffold*` are plain `Refusal`s; `SpecError` and
`FigureIndexError` are `OutsideProject`; `UnitError` is `Conflict`;
`NotAcceptable` is `UsageRefused`; `MissingArtefact` is `NotFound`;
`figure._new.Refused` is a `Refusal` whose class sets `exit_code = 2`,
since every one of its sites exits 2. `NoLedger` and `UnreadableLedger`
have their own `__init__`, so each takes `exit_code` and passes it on.
`RenamesRefused` is a `Refusal` by inheritance from `DossierError`;
S8b's builder catches it, as `_cmd_apply_renames` does today, so it
never reaches the runner. `tests/core/test_refusals.py` pins each.

**The sites** (125 non-zero returns, from the scan), by class:

| Class | Sites today | Code | Overrides |
| --- | --- | --- | --- |
| `NotFound` | the 11 review aids' `require_reviewable` (`FileNotFoundError`); dossier `brief`, `stamp` (two), `check-evidence`, `outline`, `prune`, `sections` (three), `snapshot`, `restore`; `draft figures` `KeyError`; `references`, `evidence` `KeyError`; spec unknown unit; discover `MissingArtefact`, no topic match (four), paper in no topic, no partition, no path matrices; `corpus ledger` none (its unknown key is a verdict); figure verbs' unreadable file (`OSError`) | 1 | figure: 2 at all its sites |
| `OutsideProject` | the review aids (same `except`), `references`, `evidence`, `set-language`, figure `look` | 1 | figure: 2 |
| `UsageRefused` | discover's 14 flag-combination sites; `dossier status` neither or both; `gate` no argument; `style` `ValueError`; agenda and digest bad baseline; `--accept` not acceptable; verbatim `ValueError`; `--collection` unknown or ambiguous | 2 | 1 at four sites today: discover `--origins` `ValueError`, `sections --write` without `--citekeys`, `brief` with no key or section, `retrieve --y-prev` with `--unit passage` |
| `NoLedger` family | draft dispatcher, review dispatcher, `references`, `retrieve`, agenda `--baseline`, enrich | 1 | gate and `corpus ledger`: 3, raised where they catch it by name today |
| `Conflict` | `spec init` exists, `spec seed` not signed, `PruneRefused`, `unit accept` refusals, spec problems (`report_problems`), registry problems | 1 | |
| `ToolMissing` | `evidence`, registry pages and index, `render`, figure `check`, `look` | 1 | figure: 2 |
| `WriterBusy` | sync, enrich | 2 | |
| `CommandRemoved` | `python -m chitragupta.sync` | 64 | |
| `Refusal` (other) | `install`'s five; `init` scaffold; `tldr`; `diff` `_FAILURES`; registry conversion; `render` with no output; `figure new`; house block; enrich scope | 1 | figure: 2 |

**Where a refusal is printed is `cli/`'s, per command**, because the
same exception is printed differently by different commands today:
`[error] {exc}` on stderr (draft and review dispatchers,
`references`), bare on stderr (`retrieve`, the aids), indented by
two spaces on stderr (`sync`) or on **stdout** (`enrich`), `[error]`
and `[missing-binary]` on **stdout** (`render`), and after
`figure <verb>:` on stderr. Each `cli/` verb module declares a table,
read by the runner:

```python
# chitragupta/cli/draft/render.py
REFUSALS = {ToolMissing: ("[missing-binary] ", "stdout"), Refusal: ("[error] ", "stdout")}
```

The default is `("", "stderr")`. The message is the bare text; a
prefix that names the command (`figure check:`) is `cli/`'s too.

**Tests.** `tests/core/test_refusals.py` pins each class's
`exit_code` and `http_status` from a literal table, and fails on a
class missing from it. `tests/cli/test_refusal_codes.py` is the table
the issue asks for: one row per site above, the invocation that reaches
it, and its exit code, stream and first line, harvested from the
existing tests that reach each site (C), so it states today's codes
rather than new ones.

### B3. Verdicts

A verdict is returned: the payload carries the facts, and a pure
function turns them into the code. Commands with a verdict today:
`corpus sync` (1, 3), `corpus ledger --citekey` (1), `corpus topics`
(1), `draft gate` (1), `dossier apply-renames` (1), `prune` (1),
`outline` (1), `brief` (1), `spec status` (1), `spec align` (1),
`unit status` (1), `figure sync --check` (1), `enrich` (1), and
`dossier status` (1, text only; F Q3). Every other command exits 0 when
it returns.

```python
# chitragupta/core/verdicts.py
VERDICTS = {  # HELP path -> "module:function"; imported only for that verb
    "corpus sync": "chitragupta.core.corpus.sync:sync_verdict",
    "draft gate": "chitragupta.core.draft.citation_gate:gate_verdict",
    # ... one row per command above
}

def exit_code(verb: str, payload: Mapping) -> int:
    """The code `cli/` exits with and the webapp shows; 0 without a verdict."""
```

One function, as decision 4 says, keyed by the HELP path because a
`TypedDict` is a plain dict at runtime and carries no type to dispatch
on; when #1275 adds `verb` to every payload, the first argument can go.
A census test fails when a command returns a non-zero code without a
row. F Q9 has the alternative.

### B4. Events

```python
# chitragupta/core/events.py
from collections.abc import Mapping
from contextlib import contextmanager
from contextvars import ContextVar
from typing import Callable, Literal, TypedDict


class Notice(TypedDict):
    kind: Literal["notice"]
    channel: Literal["report", "note"]   # stdout today, stderr today
    text: str                            # exactly the line printed today


Event = Mapping[str, object]             # every event is a TypedDict with `kind`
OnEvent = Callable[[Event], None]


def ignore(_event: Event) -> None:
    pass


_SINK: ContextVar[OnEvent] = ContextVar("chitragupta_event_sink", default=ignore)


def emit(event: Event) -> None:
    _SINK.get()(event)


@contextmanager
def sink(on_event: OnEvent):
    token = _SINK.set(on_event)
    try:
        yield
    finally:
        _SINK.reset(token)
```

- **Why a context variable and not a parameter threaded through.** A
  diagnostic is raised forty calls down (`render_output._pandoc`, under
  `review.write`, under an aid). A context variable reaches it without
  changing forty signatures, and it is per thread and per task, so two
  webapp requests never see each other's sink. The builders that decision
  5 names take `on_event` as a parameter and install it with `sink()`.
- **No sink means no output.** The core never prints, so an event with
  no sink is dropped. Every `cli/` entry point installs one; S0 adds it
  to `cli/main.py`, each layer dispatcher and the top-level `main`s in
  `cli/` (`enrich`, `figure`, `webapp`), so a converted diagnostic is
  never lost from a command not yet split. `doctor`, `init` and
  `install` get it from `cli/main.py` alone: their `main` is in `core/`
  until S13, so `python -m chitragupta.doctor` and the other two run
  with no sink until then, and a slice that converts a diagnostic they
  reach (`config_path`'s, in S3) checks that form. Each installs it after
  its parse, importing `cli/_run.py` there, so no `--help` loads more. A
  test that calls a core function directly and wants its notes passes
  a collector.
- **Rendering is `cli/`'s**: `cli/_run.py::render_event(event, *,
  as_json)` writes `text` to stdout for `report` and stderr for `note`,
  flushed, and dispatches the typed events of sync and enrich to their
  renderers. The `--json` mode moves a `report` notice to stderr where
  a command does so today (the `--accept` messages, B6).
- **Worker threads.** `ContextVar` values do not follow into a
  `ThreadPoolExecutor` thread. Every emit site found runs on the main
  thread (sync's commit callback, docling's `_drain`); a test pins it.
- **Logging stays logging.** `logger.warning` lines go to stderr
  through `logging_setup`'s console handler and to `logs/pipeline.log`;
  they are not prints and do not change. `say()` becomes "emit a report
  notice, and log the record file-only", its print moving to the
  renderer.

### B5. Payloads

- **Names.** `build_` plus the HELP path, hyphens to underscores, with
  the layer dropped for `corpus`, `draft` and `review` (their verbs are
  unique across the three) and kept for `figure` (whose `sync` would
  collide with `corpus sync`): `build_sync`, `build_ledger`,
  `build_dossier_status`, `build_dossier_set_language`,
  `build_retrieve_search`, `build_verbatim_scan`, `build_agenda`,
  `build_figure_check`, `build_doctor`. The payload type is the same
  name in CamelCase plus `Payload`: `DossierStatusPayload`. A verb with
  modes has one builder per mode; `draft dossier` has 17. One existing
  name collides: `agenda.build_agenda` (the `Agenda` dataclass) is
  renamed `collect_agenda` in S2c. A census test checks every leaf of
  `HELP` against the rule.
- **Values are JSON types.** `str`, `int`, `float`, `bool`, `None`,
  lists and `TypedDict`s. A path is the string printed today (absolute
  where today's text is absolute: `corpus ledger` prints
  `config.LEDGER_PATH` whole, so its payload does). No `Path`, set,
  tuple, dataclass or `Counter` crosses the boundary; a set that text
  iterates becomes a list in the order the text iterates it.
- **One constant per status name**, defined in the core and used by
  the payload and the renderer, so #331's singular and plural cannot
  return.
- **Text as a value**, only where the text is the object: a Markdown
  report or excerpt (`references`, `registry excerpt`, `brief` blocks).
  Elsewhere a field is data; where a slice keeps pre-rendered lines
  (`ledger --collections` from `bib_collections.report`, doctor's
  checks), it says so in the PR and F Q11 records it.
- **What a write returns** is what it wrote, never the content:
  `written: dict[str, str]` (format to path) for the review aids,
  `output` for `render`, `archive` for `export`, `path` for one file.
- **Inputs the payload records.** The review aids' `command` field
  names `--json` and `--write` when they were passed, so their builders
  take `record_json: bool` and `write: bool`. Canonicalising `command`
  changes output and is #1275's.
- **`exit_code` reads the payload only**, and `render_text` reads the
  payload only (section C proves the second).

### B6. Worked example 1: `review agenda`, a review aid with `--json`

Today `agenda.run(args)` builds the `Agenda`, files `.md` and `.json`,
then prints through `_emit.announce` or `_print_recheck`; the `.json`
it files and the document `--json` prints are the same dict,
`_render.agenda_payload(...)`.

```python
# chitragupta/core/review/agenda/__init__.py
class AgendaReport(TypedDict):         # today's .json and --json, field for field
    notice: str
    aid: Literal["agenda"]
    draft: str
    command: str
    version: str
    sources: AgendaSources             # _sources_dict()
    pass_bound: int
    objective_class_count: int
    items: list[AgendaItem]            # _item_dict()
    stale_spans: list[StaleSpan]
    accepted: list[AcceptedRecord]


class AgendaPayload(AgendaReport):     # what build_agenda returns
    written: dict[str, str]            # added: md, tex, pdf, json -> path
    accepted_now: list[str]            # added: the --accept messages


class AgendaRecheckPayload(TypedDict):        # recheck_payload(), field for field
    notice: str
    aid: Literal["agenda"]
    draft: str
    command: str
    version: str
    baseline: str
    objective_before: int
    objective_after: int
    objective_delta: int
    objective_new: int
    resolved: list[AgendaItem]
    persisting: list[AgendaItem]
    new: list[AgendaItem]
    accepted: list[AgendaItem]
    not_refreshed: list[str]
    refresh_errors: dict[str, str]
    written: dict[str, str]            # added


def build_agenda(
    draft: Path,
    *,
    accept: Sequence[str] = (),
    formats: Sequence[str] = ("md", "tex", "pdf"),
    record_json: bool = False,
    on_event: OnEvent = ignore,
) -> AgendaPayload: ...


def build_agenda_recheck(
    draft: Path,
    baseline: Path,
    *,
    accept: Sequence[str] = (),
    formats: Sequence[str] = ("md", "tex", "pdf"),
    record_json: bool = False,
    on_event: OnEvent = ignore,
) -> AgendaRecheckPayload: ...
```

- **Two builders for one verb.** `--baseline` selects a different
  shape, so it has its own builder, named for the verb and the flag's
  meaning; `cli/review/agenda.py` lists both in `BUILDS`, which the
  census and #1276's generator read (E).
- **Order kept.** The draft is checked (`NotFound`, `OutsideProject`:
  1), then the baseline (`UsageRefused`: 2), then the ledger (`NoLedger`:
  1), then `--accept` (`NotAcceptable`, a `UsageRefused`: 2), then the
  refresh, then filing: today's sequence, each step a raise.
- **The filed `.json` stays byte-identical**: `review.write_json` files
  the `AgendaReport` part, without `written` or `accepted_now` (F Q5).
- **`--accept` messages are events** (`AcceptedNotice`, emitted before
  the refresh), because today they reach stdout, or stderr under
  `--json`, before any refresh warning; `accepted_now` repeats them in
  the payload for the webapp.
- **The refresh stops calling `main(argv)`.** `_refresh.refresh_aids`
  calls the eight aids' builders with `write=True, formats=("md",)` and
  no longer wraps them in `contextlib.redirect_stdout`, which swaps
  `sys.stdout` for every thread (B10). An aid's `Refusal` counts as "not
  refreshed" with no error entry, exactly as its non-zero return does
  today; only other exceptions reach `refresh_errors` (F, risks).
- **`_emit`'s two callables become one payload and one renderer.**
  `_emit.emit(draft, aid, args, text=..., command=..., payload=...,
  markdown=...)` builds the text and the payload side by side. After:

```python
# chitragupta/core/review/__init__.py: filing, no printing
def file_report(draft, aid, payload, markdown, formats) -> dict[str, str]:
    """Write .md (+ renders) and .json; return {format: path}."""

# chitragupta/cli/review/_emit.py: printing, argparse
def add_formats(parser): ...           # FORMATS_HELP moves here
def formats(args) -> list[str]: ...
def print_written(written, stream): ...  # was review.print_written
```

  and each aid's `cli/` module does `payload = build_<aid>(...)`, then
  prints `json.dumps(payload, indent=2)` or `render_text(payload)`, and
  `print_written(payload["written"], stream)` on stderr or stdout as
  today. The core's `_emit.py` is deleted when the last aid moves (S2c).

```python
# chitragupta/cli/review/agenda.py
def render_text(payload: AgendaPayload) -> str:
    """Bare mode: the written-files summary alone; the --accept lines
    already left as events, before the refresh."""
    return written_lines(payload["written"])


def render_recheck(payload: AgendaRecheckPayload) -> str:
    """--baseline: today's format_recheck, from the payload's groups,
    counts and refresh failures, then the written-files summary."""
```

  `main()` picks the builder by `--baseline`, prints
  `json.dumps(payload, indent=2)` under `--json` (with the summary on
  stderr) or the renderer's text, and exits 0: the agenda has no
  verdict.

### B7. Worked example 2: `corpus ledger`, no `--json` today

```python
# chitragupta/core/corpus/ledger_view.py   (the logic of cli/corpus/ledger.py)
STATUSES = ("parsed", "no_pdf", "discovered", "parse_failed")


class LedgerFailures(TypedDict):
    deterministic: int
    transient: int


class LedgerSummary(TypedDict):
    view: Literal["summary"]
    ledger: str                 # str(config.LEDGER_PATH), as printed
    bib_file: str               # config.BIB_FILE_PATH.name
    total: int                  # every row, whatever its status
    counts: dict[str, int]      # each of STATUSES, 0 when absent
    failures: LedgerFailures    # zeros on a ledger that predates failure_kind


class LedgerRow(TypedDict):
    citekey: str
    status: str
    failure_kind: str | None
    item_type: str | None
    year: str | int | None
    doi: str | None
    pdf_path: str | None
    parsed_path: str | None
    parse_error: str | None
    last_synced: str | None


class LedgerItem(TypedDict):
    view: Literal["item"]
    citekey: str
    row: LedgerRow | None       # None: "<key> is not in the ledger."


class LedgerItems(TypedDict):
    view: Literal["items"]
    status: str | None
    collection: str | None      # the resolved slug the empty message names
    rows: list[LedgerRow]


class LedgerCollections(TypedDict):
    view: Literal["collections"]
    lines: list[str]            # bib_collections.report(): F Q11


class LedgerAbsent(TypedDict):
    view: Literal["no_ledger"]
    message: str                # NoLedger's own text


LedgerPayload = LedgerSummary | LedgerItem | LedgerItems | LedgerCollections | LedgerAbsent


def build_ledger(
    *,
    citekey: str | None = None,
    status: str | None = None,
    collection: str | None = None,
    list_all: bool = False,
    collections: bool = False,
) -> LedgerPayload:
    """Raises UnreadableLedger(exit_code=3) and UsageRefused (an unknown or
    ambiguous collection, exit 2). No ledger is a view, not a refusal."""


def ledger_verdict(payload: LedgerPayload) -> int:
    return 1 if payload["view"] == "item" and payload["row"] is None else 0
```

- `view` is a discriminator the payload needs because one command has
  five shapes. #1275's illustrative `corpus ledger --json` has no
  `view`; this plan adds it while nothing prints the payload, so it
  costs no output change. #1275 should show it.
- `render_text` keeps `_STATUS_LABELS` (presentation) and prints only
  a non-zero status, the falsy-field rule of `_print_item`, the
  "empty" sentence for `total == 0`, and the attention paragraph.
- The `no_ledger` view prints its message on stdout and exits 0, as
  today: the session-start hook reads non-zero as "will not start".
- The second `sqlite3.Error` catch (a damaged page found mid-read)
  becomes the same `UnreadableLedger(..., exit_code=3)` raise.

### B8. Worked example 3: `corpus sync`, a long-running writer

```python
# chitragupta/core/corpus/sync.py   (cli/corpus/sync.py's run, moved)
class BibReading(TypedDict):
    kind: Literal["bib_reading"]
    path: str


class BibFound(TypedDict):
    kind: Literal["bib_found"]
    count: int


class DocParsing(TypedDict):
    kind: Literal["parsing"]
    count: int
    workers: int


class DocParsed(TypedDict):
    kind: Literal["parsed"]
    citekey: str


class DocListed(TypedDict):            # no-pdf, stale, pruned
    kind: Literal["no_pdf", "stale", "pruned"]
    citekey: str
    detail: str


class Interrupted(TypedDict):          # pdf_text/_interrupt, in the handler
    kind: Literal["interrupted"]
    detail: str


SyncEvent = Notice | BibReading | BibFound | DocParsing | DocParsed | DocListed | Interrupted


class SyncPayload(TypedDict):
    bib_file: str
    found: int
    parsed: int
    failed: int
    skipped: int
    no_pdf: int
    backend_unavailable: int
    total_pages: int
    parse_elapsed: float
    workers: int
    low_quality: list[str]
    timed_out: list[str]
    no_pdf_reasons: dict[str, int]
    bib_problems: dict[str, list[str]]
    failures: LedgerFailures
    stale_count: int
    stale_label: str
    remove_stale: bool
    suspicious: bool
    ledger: str
    parsed_dir: str


def build_sync(
    *,
    remove_stale: bool = False,
    reparse: bool = False,
    on_event: OnEvent = ignore,
    configure_logging: bool = False,
) -> SyncPayload:
    with runlock.pipeline_lock():          # raises AlreadyRunning, a WriterBusy (2)
        if configure_logging:              # inside the lock, as today
            logging_setup.configure()
        with events.sink(on_event):
            return _run(remove_stale, reparse)   # may raise PruneRefused (1)


def sync_verdict(payload: SyncPayload) -> int:   # _exit_code, on the payload
```

- **The lock moves into the builder**, so any caller is serialised;
  `configure_logging` keeps `enrich`'s existing shape
  (`main(configure_logging)`) and today's order (lock, then the log
  file). The webapp runs sync as a subprocess (#1271), so it never
  passes `True` in-process.
- **The refusal.** `runlock.pipeline_lock().__enter__` already raises
  `AlreadyRunning` with the message printed today; it gains the
  `WriterBusy` base and nothing else. `cli/corpus/sync.py` declares
  `REFUSALS = {Refusal: ("  ", "stderr")}`; `cli/enrich.py` declares
  stdout, as today.
- **Events, in the order printed today.** `bib_reading`, `bib_found`,
  the bib read's WARNINGs (report notices from `bib_integrity`,
  `bib_tables`), preflight warnings, the parser-unavailable WARNING,
  `no_pdf` lines, `parsing`, `parsed` (in bib order, after the pool, as
  today), then `stale`/`pruned`, the refusal to prune, `SUSPICIOUS` and
  the residue block (report notices). The `[k/N]` progress stays a
  `logger.info` on stderr (B4).
- **The tail is `render_text(payload)`**: the summary line
  (`sync_report._summary_line`, now a function of the payload, which
  the core also calls to log it file-only), the timeout and low-quality
  warnings, the no-PDF breakdown, the "Review the N stale" hint, the
  `Ledger:` and `Parsed text:` lines. All print after the work today.
- **The tally becomes the payload**, so `sync_verdict` reads the same
  counters `_exit_code` reads: `failed`, `backend_unavailable`,
  `failures.deterministic` for 1; `suspicious`, a lost-PDF reason in
  `no_pdf_reasons`, `bib_problems` for 3.
- `cli/corpus/sync.py` keeps a `run(remove_stale, reparse)` with today's
  signature that installs the renderer and prints the tail, so the
  tests that call `sync.run(...)` and read `capsys` keep their
  assertions; they move to `tests/cli/corpus/`.

### B9. Where `render_text` lives

The owner's layout in #1274 shows `core/review/_<aid>_render.py` holding
Markdown, and decision 1 puts `render_text` in `cli/`. Both hold, read
from the code:

- **A file a command writes is the command's work.** The aid's `.md`
  (and its `.tex`/`.pdf` renders) and `.json` are artefacts the next
  run reads (`agenda` reads the `.json`; a person reads the `.md`), and
  `review.write` files them whatever the output mode. Their renderers
  (`render_markdown`, `*_payload`) stay in the core.
- **What reaches the terminal is presentation.** `format_report`,
  `format_recheck`, `format_scan`, `citation_gate_report.report`,
  `_drift_report`, `seed_topics.report` and `print_written` move to
  `cli/`, rewritten as functions of the payload.
- **A helper both use stays in the core**, and `cli/` imports it, which
  the ratchet allows. `render_text` may call core functions that are
  pure functions of their arguments; it may not read a file, the
  ledger, `config` paths, the clock or the environment. `prog_for` and
  `prog_for_command` (both read `sys.argv[0]`) are allowed in
  `render_text`, since that is
  where the program's name belongs: `corpus topics`'s hint names
  `prog_for('enrich')` today from inside the core, which B10 counts as
  argv-dependent core output and which the split moves to `cli/`.

### B10. Safe to call from a server thread

**Rules every `build_*` keeps:** no `sys.argv` (`prog_for` and
`prog_for_command` are `cli/`'s),
no `sys.stdout`, `sys.stderr` or `sys.stdin` (`tldr write`'s summary
is read by `cli/` and passed in), no `os.chdir`, no signal handler
outside the main thread (`_interrupt` already skips it there), no
logging configuration (the writers' `configure_logging` is `False` for
in-process callers), events through the context-variable sink, and no
new module-level mutable state.

**What the check found** (issue #1269 asks for the check, not the fix;
none of these is fixed here):

| Finding | Where | Effect on a server |
| --- | --- | --- |
| Project paths computed once at import | `config.PROJECT_ROOT`, `CONFIG_PATH`, every `*_PATH`/`*_DIR`; `config_load._toml` (a `global`) | safe for one project per process if nothing reassigns them; tests monkeypatch them, a server must not |
| A count left in a module global between two calls | `retrieval_cache._MISSING_PARSED` (written by `_load_index`, read by `note_missing_parsed`) | one request's note shows another's count |
| In-memory memos of JSON files, saved back | `retrieval_cache._CACHE`, `retrieval_passages_cache._CACHE` (`MemoisedJson`), `_READ_ONLY_MEMO` | unsynchronised load and save of the same file |
| Unlocked memo dicts | `retrieval_spelling._MEMO`, `discover/_resolve._FAILED`, `overlap_source_text._PAGES` | check-then-set races; values deterministic, so mostly benign |
| "Note once per process" | `acronyms._NOTED` | the webapp's second request never gets the note the CLI prints every run: a parity difference |
| Cached heavyweight handles | `_index_reader._handles` (a Chroma client and an embedding model, `lru_cache`), `reranker.load_reranker` | shared across threads; their libraries' thread safety is unestablished |
| Pure caches | `bib_latex._tables`, `_unicode.font_header_path`, `figure_layout._tips.house_styles` | safe |
| Process-wide stream swap | `pdf_text/_annotate.py` replaces `sys.stdout`/`sys.stderr` during a parse (under its own lock) | every thread's output is wrapped; writers only, and the webapp runs them as subprocesses |
| Process-wide stream redirect | `agenda/_refresh.py` wraps aid `main()` calls in `redirect_stdout` | swallows other threads' stdout; **removed by S2c** |
| `sys.argv` in output | `seed_topics.report` (`prog_for`) | **moved to `cli/` by S1** |
| Environment read per call | `gate_liveness` (`GATE_CALLER_ENV`), `tex_engine`, `programs`, `import_probe`, `pdf_text/_gpu` | the server's environment, not a hook's: by design |
| SQLite | `ledger.reading()`/`read_connection()` open per call; `runlock` per instance | safe: no shared connection |
| Signal handling | `_interrupt` | main thread only, already guarded |
| Worker processes | `_docling_pool._WORKER_CONVERTER`, `_worker._WORKER_DEVICE`, `_converter._DOCLING_CONVERTER` | per child process; writers only |

## C. Proving byte-identical output, per PR

**Reused**, from #1281 and #1279 (scripts in the scratchpad's `s1/`,
`s2/`, `c3/`, `c5/` and `c6/`):

1. **The same parsers**: `parser_dump.py` over every `HELP` path by the
   console form and every layer by the module form. A split moves no
   parser line, so the dump is byte-identical on every slice.
2. **The same CLI**: the invocation set (380 at #1279's S6: every `--help`,
   `cg`, `python -m chitragupta`, `sync`'s 64, `doctor`, `init`,
   `install`, bad flags, missing arguments), from one fixed checkout
   path and from one fixed install of each wheel, stdout, stderr and
   exit code compared.
3. **The same project**: `sample.py` runs per layer on copies of the
   sample project, by both forms, from a checkout and a wheel;
   `compare.py` checks outputs, the project tree, ledger rows and Chroma
   records, with each normalisation shown to differ between two base
   runs.
4. **The same tests**: node IDs mapped through moves; pass and skip
   counts; the ratchet's counts; `tests/cli/test_help_imports.py`'s
   import set (a split must not make `--help` or `draft gate` heavier);
   100% line and branch on Linux and Windows; `check_local.sh` green.

**New for a split**, numbered on from the reused four, since the
PRs cite them as C5 to C9:

<!-- markdownlint-disable MD029 -->

5. **A trace of every command the test suite runs.** A throwaway pytest
   plugin (`-p trace_commands`, not committed) wraps each command's
   `main` (base: the core or `cli/` module holding it; head: the `cli/`
   module, mapped by HELP path), tees `sys.stdout` and `sys.stderr`
   while it runs, and writes one JSON line per call: test node ID, verb,
   argv, stdout bytes, stderr bytes, return code. Base and head traces
   must be identical, keyed by mapped node ID. The existing tests already
   build every fixture project that reaches a branch, so their inputs are
   the input matrix, with no replay outside pytest.
6. **Every branch of every `render_text` is reached**: 100% branch
   coverage of the new `cli/` renderers under the full suite, read from
   the coverage report for the slice's files. With 5, that is every
   rendering branch reached and unchanged.
7. **JSON, field by field.** For each `--json` invocation in 2, 3 and
   5, parse base and head; delete the keys the PR lists as added; the
   rest must be byte-identical when re-serialised with the command's
   own options (`indent=2` everywhere; `sort_keys=True` for `spec
   align`, `unit contract`, `unit status`, `tldr show`;
   `ensure_ascii=False` for `diff`), and the head's raw bytes must equal
   the base's with only the added lines inserted at the ends of their
   objects. Until the PR that prints them (D, "J"), split PRs list no
   added keys at all.
8. **`render_text` takes the payload and nothing else.** A helper in
   `tests/cli/_purity.py`, used by every split command's tests:
   `render_text(json.loads(json.dumps(payload)))` must equal
   `render_text(payload)`, run with `builtins.open`, `sqlite3.connect`,
   `subprocess.run`, `Path.read_text` and `time.time` patched to raise,
   the working directory changed to an empty folder and every
   `config.*_PATH`/`*_DIR` pointed at it. A census test walks `HELP`
   and checks each split command's `render_text` has one parameter
   annotated with its builder's return type.
9. **Merged streams**, for the commands that write both (A1: `gate`,
   `brief`, `outline`, `retrieve`, `render`, `diff`, the aids under
   `--write`, `sync`, `enrich`, `figure look`): the invocations of 2 and
   3 once more with stderr into the same pipe as stdout, compared as
   one stream, after two base runs agree. It proves the events and
   notices kept their interleaving, which separate captures cannot see.

<!-- markdownlint-enable MD029 -->

Each PR description carries 1 to 9, as #1279's did, plus the list of
allowlist entries it removed.

## D. The PR sequence

### The slices

Starts after #1279's S6 merges. Every slice removes the allowlist
entries listed and adds none; "print", "argparse", "cli layer" and
"tests" name the four allowlist rules.

| PR | Modules split | Commands | Allowlist entries removed | Tests split or moved | Files, roughly |
| --- | --- | --- | --- | --- | --- |
| S0 groundwork | none | none | none | adds `test_refusals`, the census and purity helpers | 25 |
| S1 corpus readers (pilot) | `cli/corpus/ledger.py`, `seed_topics.py` | `ledger`, `topics` | print, argparse, cli layer: `seed_topics`; tests: `test_seed_topics` | `test_ledger_cli` split; `test_seed_topics` | 15 |
| S2a review, first four | `citation_provenance`, `citation_coverage`, `synthesis`, `uncited_prose`; new `cli/review/_emit.py` | 4 aids | print, argparse, cli layer: those 4; tests: `test_review_synthesis`, `test_review_uncited` | the four aids' tests | 35 |
| S2b review, the rest | `quotation`, `claim_support`, `citekey_union`, `figure_layout`, `verbatim_check/{__init__,_overlap,_recheck,_scan_cmd}`, `verbatim_digest` | 9 aids and modes | print: those 9; argparse, cli layer: the 6 packages; tests: `test_review_quotation`, `_claim_support`, `_digest` | their tests | 50 |
| S2c agenda | `agenda/{__init__,_accept,_refresh}`, `review/__init__`, `review/_emit`, `_registry` | `agenda` | print: those 5; argparse: `agenda`, `_emit`; cli layer: `agenda`, `_registry` | agenda tests | 30 |
| S3 sync | `cli/corpus/sync.py::run`, `sync_decide`, `sync_report`, `sync_residue`, `bib_integrity`, `bib_tables`, `config_path`, `logging_setup`, `pdf_text/_interrupt`, `_worker` | `sync` | print: those 9; tests: `test_ledger_relocation`, `test_sync_renames`, `test_feature_workflows`, `test_ledger_tables` | `test_sync*` | 35 |
| S4 enrich | `cli/enrich.py`'s logic, `_scope`, `embed_index`, the five `docling_*` | `enrich` | print: `_scope`, `embed_index` | `test_enrich_script`, stage tests that read stdout | 25 |
| S5 discover | `discover/{__init__,_export,_views}` | `discover` | print: 3; argparse, cli layer: `discover`; tests: `test_discover` | `test_discover` | 20 |
| S6 small draft verbs | `citation_gate`, `citation_gate_report`, `gate_liveness`, `references`, `evidence_appendix`, `style_check`, `tldr`, `draft_figures`, `acronyms` | `gate`, `references`, `evidence`, `style`, `tldr` (2), `figures` | print: those 9; cli layer: `draft_figures`, `evidence_appendix`, `references`, `style_check`, `tldr`; tests: `test_draft_figures` | their tests | 40 |
| G #1302 | `citation_gate` | `gate` | none | one new test | 5 |
| S7 retrieve | `cli/draft/retrieve.py`, `_retrieve_passages.py`, `retrieval_added`, `retrieval_cache`, `collection_filter`; the lazy `main` in `retrieval.py` | `retrieve search`, `evidence` | print: 3; cli layer: `retrieval`; tests: `test_bib_collections`, `test_ledger_readers`, `test_reference_cut`, `test_retrieval`, `test_retrieval_expansion` | and `test_retrieval_passages` | 30 |
| S8a dossier reads | `_status`, `_drift_report`, `_versions`, `_sections`, `_outline`, `_brief`, `_evidence_check`, `_acronyms` | `status`, `versions`, `snapshot`, `sections`, `outline`, `brief`, `check-evidence`, `acronyms-suggest` | print: those 8; argparse: `_status`, `_versions`, `_sections`, `_outline`, `_brief`, `_evidence_check` | `test_dossier` (part), `test_dossier_outline`, `test_dossier_versions` | 40 |
| S8b dossier writes | `dossier/__init__`, `_create`, `_retrieval`, `_renames`, `_draft_fingerprint`, `_prune`, `_language`, `_archive`; the lazy `main` | `init`, `mark-revision`, `apply-renames`, `stamp`, `prune`, `set-language`, `export`, `restore`, `list` | print: those 8; argparse: `__init__`, `_create`, `_retrieval`, `_draft_fingerprint`, `_prune`, `_archive`; cli layer: `dossier/__init__`; tests: `test_dossier_renames` | `test_dossier` (rest), `test_dossier_paper` | 40 |
| S9 render | `cli/draft/render.py`'s logic, `render_output/{__init__,_floats,_pandoc,_substitution,_tex_preview,_tikz_libraries,_unicode}`; the lazy `main` | `render` | print: those 7; cli layer: `render_output/__init__`; tests: `test_render_output_index_terms`, `test_page` | `test_render_output*` | 30 |
| S10 spec, unit, registry | `cli/draft/{spec,unit,registry,_registry_index}.py`'s logic, `spec/{_align,_read,_seed}`; three lazy `main`s | 14 modes | print: those 3; cli layer: `spec`, `unit`, `registry`; tests: `test_registry`, `test_spec`, `test_unit` | and the ten lazy-`main` callers | 55 |
| S11 diff | `cli/draft/diff.py`'s logic | `diff` | tests: `test_draft_diff_slow` | `test_draft_diff_cli` | 10 |
| S12 figure | `cli/figure/{sync,new,look,check}.py`'s logic | 4 verbs | tests: the five figure tests | them | 20 |
| S13 top level | `doctor`, `init`, `install` | 3 | print, argparse, cli layer: those 3; `SHIM_TARGETS` emptied | `test_doctor`, `test_init`, `test_install` | 20 |
| J JSON fields | `cli/` printers only | the A2 commands | none | the JSON tests gain the fields | 15 |
| K kept-old-bytes | strings and headers | see below | none | sample reports regenerated | 15 |
| S14 close | the ratchet | all | `ALLOWLIST` removed | -- | 10 |

Counts check, by slice in table order: print 1, 4, 9, 5, 9, 2, 3, 9, 3,
8, 8, 7, 3, 3 (74); argparse 1, 4, 6, 2, 1, 6, 6, 3 (29); cli layer 1,
4, 6, 2, 1, 5, 1, 1, 1, 3, 3 (28); tests 1, 2, 3, 4, 1, 1, 5, 1, 2, 3,
1, 5 (29).

### Why this order

- **S0 first, with nothing split**: the hierarchy, the event sink, the
  runner, the verdict table and the tests' helpers, plus the existing
  exceptions gaining their bases. It changes no behaviour, so the
  machinery is reviewed alone, and it installs the notice sink in every
  `cli/` entry point before any module emits.
- **S1 is the pilot**, as corpus was for #1279: two small readers with
  no `--json`, one verdict (`--citekey`), refusals at 2 and 3, a
  no-ledger view at 0, and an argv-dependent string moving out.
- **The review layer next (S2a to S2c)**: it has the shared emitter, the
  largest share of side-by-side text and JSON, and 18 of the 74
  modules. S2a builds `cli/review/_emit.py` beside the old one, so the
  unsplit aids keep working; S2c deletes the old one and can call the
  aids' builders from `_refresh`, which needs S2a and S2b.
- **S3 before S4**: `say()` becomes an event in S3, and S0 has already
  installed the renderer in `cli/enrich.py`, so enrich prints the same
  until S4 splits it.
- **S6 before G, G before S7**: #1302 is fixed on a gate that already
  raises refusals, in a PR whose only change is that fix.
- **Each lazy `main` goes in the slice that splits the tests that call
  it** (S7, S8b, S9, S10), so no test is left pointing at nothing.
- **J after every split**: field additions are output changes, kept out
  of the behaviour-preserving PRs (F Q2).
- **S13 near the end**: `install.remedy()` is imported by eight core
  modules for their hints, and the split must leave it in the core.

### What each slice does beyond moving code

| PR | Particular work | Risk |
| --- | --- | --- |
| S0 | `core/refusals.py`, `core/events.py`, `core/verdicts.py`, `cli/_run.py`; bases on 22 existing exceptions (19 directly, `StaleLedger`, `UnreadableLedger` and `RenamesRefused` through their parent); the sink in `cli/main.py`, the four layer dispatchers and `cli/`'s top-level mains (`enrich`, `figure`, `webapp`); the census of `HELP` leaves with a shrinking set of unsplit commands; a new ratchet rule "core writes to a standard stream" (`sys.stdout`, `sys.stderr`, `.write` on either, assigning them, redirecting them) with an allowlist of today's eight offenders: `logging_setup` and `pdf_text/_annotate` (S3), `render_output/_gate` (S6 or S9, with the gate's report), `verbatim_check/_scan_cmd` (S2b), `review/_emit`, `agenda/__init__`, `agenda/_accept` and `agenda/_refresh` (S2c) | a base class changes `isinstance` answers: grep every `except` that catches `RuntimeError`, `ValueError` or `Exception` near a command (the agenda refresh is one) |
| S1 | `view` discriminator; `prog_for` out of the core | `--collection`'s slug lookup happens before the empty message |
| S2a | the new emitter; `record_json`, `write` arguments; `written` built but not printed (J prints it) | a payload built on the plain-text path costs a version read (F) |
| S2b | `verbatim scan`'s fast path; `recheck`'s text from the baseline | `corpus_key()` imports `embed_index` |
| S2c | `collect_agenda` rename; `_refresh` calls builders; `_registry` to `cli/review/` with a core `aids` table | refusals inside the refresh (F) |
| S3 | events; the lock in the builder; `say()`; `_interrupt` emits; F Q6 for `_worker` | pool order; prints before `PruneRefused` |
| S4 | partial-line events (`embed_index`'s `end=""`); scope refusals on stdout | the docling pool's `[k/N]` on stdout arrives in completion order |
| S6 | `gate` per-file results; `tldr write` stdin to `cli/`; `_format_arg` from `cli/draft/render.py` to the core (evidence imports it) | `draft gate` must stay on a bare interpreter: its `cli/` module and builder import only the standard library (`test_gate_adds_only_the_stdlib_help_modules`) |
| G | #1302: see "Output-changing PRs" | an exit code hooks read |
| S7 | notes as events; `_MISSING_PARSED` returned, not read back (the one state fix the split needs, because the note now leaves through the payload) | `retrieve`'s stdout is a contract genre skills parse |
| S8a, S8b | 17 builders; `cli/draft/dossier.py` is 279 lines already, so renderers go in `cli/draft/_dossier_<group>.py` helpers (C2: 250) | `test_dossier.py`'s 104 `main` calls split across two PRs |
| S9 | every renderer note becomes a notice; the aids, `evidence`, registry pages and `figure look` all reach them | Windows `pragma` markers travel with their lines |
| S10 | `report_problems` raises `SpecProblems` carrying the list; three lazy `main`s | ten more test files |
| S12 | four builders in `core/figure/`; refusal code 2 at every site | the `look` pragmas |
| S13 | the three shims point at `cli/doctor.py`, `cli/init.py`, `cli/install.py`; `SHIM_TARGETS` empty; `install`'s plan and run split so the "About to run" line prints before the child starts | `install`'s child output is inherited, never captured |

### Output-changing PRs

Each is its own PR, labelled in its title, with before and after in its
description.

- **G, #1302** (PATCH: a traceback becomes a refusal, a bug fix). A
  draft path inside `content/` that does not exist: today a traceback
  and exit 1. Recommended (F Q7): `draft gate` checks every argument
  exists before reading the ledger and, if any does not, prints one
  line per missing path on stderr (`gate: no such file: <path>`) and
  exits **2**, checking nothing. `docs/CLI.md`'s gate exit-code block
  gains the case; the citation-gate and session-start hooks already
  treat 2 as "not a verdict".
- **J, the fields of A2** (PATCH bump; the functionality that makes
  the series' release a MINOR, see below). Removes the per-command
  `NOT_YET_PRINTED` tuples the split PRs used to keep added fields off
  stdout, so the fields print. The PR lists every field, its command
  and its type, and C7 shows each JSON document is the old one with
  lines inserted.
- **K, kept old bytes** (PATCH: wrong text corrected). One commit per
  change, so each can be dropped alone:

  | Where | Before | After |
  | --- | --- | --- |
  | provenance report, `_citation_provenance_render.py:125` | `(see chitragupta/passages.py)` | `(see chitragupta/core/draft/passages.py)`, and the four committed sample `.provenance.md` reports regenerated (32 lines) |
  | Docling refusal, `pdf_text/_converter.py:121` (stored in the ledger's `parse_error`) | `chitragupta/pdf_text/_converter.py` | `chitragupta/core/corpus/pdf_text/_converter.py` |
  | `--min-run` refusal, `verbatim_check/_exact.py:38` | `chitragupta.overlap_index.DEFAULT_N` | `chitragupta.core.overlap_index.DEFAULT_N` |
  | two verbatim-scan reasons, `verbatim_check/_embed.py:88,163` | `python -m chitragupta.dossier sections <draft> --citekeys --write` (a command that does not exist) | `python -m chitragupta.draft dossier sections <draft> --citekeys --write` |
  | `assets/latex/chitragupta-floats.tex:55`, copied into every rendered `.tex` | `chitragupta/render_output/_floats.py` | its path after S9 |
  | `assets/latex/chitragupta-lualatex.tex:17,20-21` | `render_output/_cli.py`, `chitragupta/pdf_fonts.py`, `tests/test_render_output_fonts.py` | the paths after S9 |

  Recommended: all of them. The two verbatim reasons tell a user to run
  a removed command, which is a bug; the others are wrong paths in text
  a person reads to find the code. The cost is the four regenerated
  sample reports and one comment line in every newly rendered `.tex`.
  K goes after S9 (the last slice touching those files) and before S14.

**The bump for J.** DEVELOPER-AGENTS.md's versioning rules:

> - **MINOR** (x.Y.0): new backward-compatible functionality: a new
>   script, a new `chitragupta/` module, a new optional config key, a
>   performance improvement that doesn't change output shape.
> - **MAJOR** (X.0.0): breaking changes: anything that changes an
>   existing citekey/output format, ...

A field appended to a JSON document changes the output's shape without
breaking a reader, and #1276's rule (owner, 2026-11-28) is that adding
an optional field is not MAJOR. So J is new backward-compatible
functionality, which makes the series a **MINOR** release. The new
modules of S0 and the splits add no functionality, by the precedent
of #1281 and #1279 (Decision 8 there): a module created by moving code
is not a feature.

**Decided (owner, 2026-11-29): fix versions throughout, one MINOR
release at the end.** The owner's rule is that an issue has one MINOR
bump however many PRs it makes. Every PR in this plan, J included, takes the
next PATCH version and is merged with no tag. The closing PR, S14,
takes the next MINOR version (`x.Y.0`) and is followed by the tag, the
GitHub Release and the PyPI upload. This fits the rule that a version
is "bumped according to the most significant change in the release,
not the number of commits", and that a PATCH version is merged and
never released: J's fields reach users with S14's release, whose notes
cover them. PRs #1293 and #1296 are the precedent for a feature
landing under a PATCH number ahead of the release that announces it.
The cost: between J and S14, `main` prints the new fields under a
PATCH number.

### The closing PR, S14

- **The MINOR bump and the release** (owner, 2026-11-29). S14 sets the
  version to the next `x.Y.0`. After it merges: read `main`'s
  `pyproject.toml` again, tag `v<version>`, confirm `release.yml`
  completed, and confirm the GitHub Release carries its assets and the
  version is on PyPI (DEVELOPER-AGENTS.md, "Shipping a code change",
  steps 9 and 10). The release notes cover every PATCH merged since
  v7.3.0: the PL epic (#1282, #1281, #1279, #1280), the front-end
  toolchain (#1283) and the fields J printed.

- `ALLOWLIST`, `_fixed_offenders` and their two tests go, as
  `LEGACY_CLI` went in #1279 (its Q8): an empty set that may only
  shrink is dead weight. The rules stay, now hard: no `argparse`, no
  `print`, no `sys.exit`, no CLI import and no standard-stream write in
  `core/` (the last with F Q6's named exemption, if the owner keeps it);
  each rule shown red on a planted file once.
- The census of unsplit commands is empty and removed; the census of
  `render_text` signatures and builder names stays.
- `SHIM_TARGETS` is empty (S13) and removed with its tests.
- The lazy `main` re-exports are gone (S7 to S10); a test asserts no
  core package defines `main` or a module `__getattr__` that returns one.
- Verified: the issue's checklist item by item; #1278's success
  criteria, by running C2 and C3 from the epic's base (5603ea4a7, the
  ratchet) to the head, with the named exceptions only: the `webapp`
  wording, the J fields, G and K, and traceback frames; coverage 100%
  line and branch on Linux and Windows; `docs/CLI.md`,
  `docs/ARCHITECTURE.md` ("Where the code lives") and
  `docs/CODE-STANDARDS.md`'s build-order section describe the end state.
- `plans/1280-core-split.md` records the outcome, and the epic's last
  checklist box is ticked by the owner.

## E. What #1275 and #1276 inherit

- **Payloads that exist but are not printed** after #1280 (43, the
  commands without `--json`): `corpus sync`, `ledger`, `topics`;
  `draft gate`, `references`, `evidence`, `render`, `retrieve search`,
  `retrieve evidence`; `draft dossier init`, `mark-revision`,
  `snapshot`, `stamp`, `sections`, `prune`, `outline`, `brief`,
  `set-language`, `acronyms-suggest`, `check-evidence`, `list`,
  `export`, `restore`; `draft spec init`, `show`, `sign`, `status`,
  `seed`; `draft unit accept`; `draft registry build`, `index`, `check`,
  `excerpt`; `draft tldr write`; `review verbatim overlap`, `locate`;
  `figure sync`, `new`, `look`; `enrich`, `doctor`, `init`, `install`.
  #1275 adds `--json` to each by printing what the builder returns.
- **The envelope attaches in one place, and it is #1275's to say
  where.** `review.envelope()` already writes `command` and `version`
  for the aids. This plan first had `cli/_run.py` attach a core
  `envelope(verb, command)` when printing JSON. #1275's own plan
  (`plans/1275-structured-results.md`, on branch `pl-1275-plan`)
  attaches it in the core builder instead, by a decorator, because a
  webapp route and the filed reports need it as well as the terminal.
  So nothing in #1280 may assume `cli/_run.py` owns the payload's final
  shape: the runner prints what the builder returned, and S0's runner
  does exactly that (noted 2026-11-29). Two shapes will not take an
  envelope without wrapping: `dossier versions` (a top-level array) and
  `corpus ledger`'s union (fine: each member is an object). F Q4.
- **JSON Lines** for `sync` and `enrich` is `cli/_run.py` writing each
  event as one line instead of rendering it; the events are already
  `TypedDict`s with `kind`.
- **What `scripts/gen_schemas.py` reads**: walk `HELP`; for each leaf,
  import its `cli/` module and read `BUILD` (or `BUILDS[mode]`); the
  builder's return annotation, by `typing.get_type_hints`, is the
  payload type; the event union is the `on_event` parameter's
  annotation. Unions (`LedgerPayload`, agenda's two builders) become
  `anyOf`. Everything it needs is declared by #1280; nothing in the core
  imports pydantic.
- **What counts as breaking**, for #1276's check: every field present on
  `main` at the end of #1280 is the baseline, including those J added.

## F. Risks and open questions

Each with a recommended answer and its evidence. Q2 was decided by the
owner and the rest for the owner, on 2026-11-29, before S0.

**Q1. Where a refusal's exit code is decided.** Same-cause refusals
exit differently by command today: a missing figure file exits 2, a
missing draft for an aid 1; an unreadable ledger exits 3 from `gate`
and `ledger` and 1 from every other draft and review verb, through the
dispatchers' `except NoLedger`; four usage refusals exit 1, not 2. A
class-to-code table alone cannot hold that. Recommended: the code is on
the instance, defaulting from the class, and the about 20 sites in B2's
"Overrides" column pass the code they have today; the HTTP status is
the class's alone. Alternative: a `(verb, class) -> code` table in
`core/refusals.py`, which keeps codes out of raise sites but needs a
verb at the raise site's caller.
**Decided 2026-11-29**, for the owner: as recommended. The code is on
the exception, defaulting from its class, and the sites that exit
otherwise today pass their code when they raise; every code stays what
it is. The HTTP status is the class's alone.

**Q2. JSON fields: their own PR, or in each split.** Recommended: the
split PRs build the added fields into the payload (the text renders
from them) but keep them off stdout with a per-command
`NOT_YET_PRINTED`, and one PR, J, prints them all: every split stays a
PATCH that changes no byte, and the only MINOR is one reviewable list.
Alternative: each split that adds a field is MINOR (S2a, S2b, S2c, S5,
S8a, S10, S11).
**Decided 2026-11-29** by the owner: as recommended. Split PRs build
the added fields and keep them off stdout; J prints them, with a PATCH
bump; S14 carries the issue's one MINOR bump and the release (D).

**Q3. `dossier status <draft>`: text and JSON are two computations.**
The text comes from `status()` (files, versions, retrieval, outline,
drift, fingerprint); `--json` prints `{"dossiers": [drift(...)]}`, the
`--all` shape; and the text exits 1 for a missing dossier where JSON
exits 0 "either way" (`docs/CLI.md`). Recommended: one builder for the
single-draft mode whose payload is the `--all` shape with the status
fields appended to `.dossiers[0]` (J prints them; `draft-reviser` reads
`.dossiers[0]`, whose existing keys do not move), and the exit-code
difference kept as a named exception in `cli/draft/dossier.py`
(`0 if as_json else exit_code(...)`), pinned by a test. Unifying the
codes changes an exit code and is not #1280's.
**Decided 2026-11-29**, for the owner: as recommended. The status
fields go into `.dossiers[0]`, and the mode-dependent exit code (1 as
text, 0 under `--json`) stays, as a named exception with its own test.

**Q4. `dossier versions --json` is a top-level array.** Its payload is
`list[VersionEntry]`, and #1275's envelope cannot be added to it without
wrapping, which is a MAJOR change under #1276's rule. Recommended: keep
the array here and tell #1275, which must choose between an exception
and a MAJOR bump.
**Decided 2026-11-29**, for the owner: as recommended. `dossier
versions --json` stays a top-level array; #1275 decides its envelope.

**Q5. The filed review `.json` and the printed payload.** `written`
cannot be in the `.json` it lists without changing every filed report
and baseline. Recommended: the filed document stays exactly as today;
the printed payload is it plus `written` (and `accepted_now`), appended
at the end.
**Decided 2026-11-29**, for the owner: as recommended. The aids' filed
`.json` stays byte-identical; only the printed payload gains `written`.

**Q6. Output from a child process.** `pdf_text/_worker._demote_to_cpu`
prints a stderr warning inside a parse worker, which no callback in the
parent can reach; routing it back through the result would move the
line in stderr relative to the `[k/N]` log lines. `_interrupt` runs in
the main thread and becomes an event. Recommended: `_worker` writes
through one named helper (`core/_child_stderr.py`), the "standard
stream" rule exempts that file by name for good, and S14 records it.
Alternative: route it through the result and accept the reordering.
**Decided 2026-11-29**, for the owner: as recommended. The worker's
stderr warning stays, written through one named helper that the
standard-stream rule exempts by name.

**Q7. #1302's exit code.** Recommended **2**: `docs/CLI.md` gives 3
only to "the ledger could not be read", and a path that names no file
is bad usage, argparse's 2. Checked up front, so the run checks
nothing, as a refusal must.
**Decided 2026-11-29**, for the owner: as recommended. In slice G a
missing draft file exits 2, checked before anything else.

**Q8. The kept-old-bytes strings.** Recommended: fix all, in K, as
listed in D. Alternative: fix only the two verbatim reasons (a wrong
instruction) and leave the path mentions, which mislead no user.
**Decided 2026-11-29**, for the owner: as recommended. Every
kept-old-bytes string is corrected, in slice K.

**Q9. One `exit_code` function.** Decision 4 names one; a `TypedDict`
carries no runtime type, so B3 keys it by HELP path. Alternative: one
`exit_code` per command module, called by its `cli/` module and its
webapp route, simpler to read but with no single place a census can
check.
**Decided 2026-11-29**, for the owner: as recommended. One
`exit_code` function, keyed by the help-tree path.

**Q10. Inputs that only shape the `command` field.** `--json` and
`--write` appear in the aids' recorded `command`, so their builders take
`record_json` and `write`. Recommended: keep them, documented as
recording the invocation; #1275's canonical `command` removes
`record_json`.
**Decided 2026-11-29**, for the owner: as recommended. The builders
take `record_json` and `write` until #1275 makes `command` canonical.

**Q11. Pre-rendered lines in a payload.** `ledger --collections`
(`bib_collections.report`), `doctor`, `init` and `install` build lines,
not data. Recommended: structured fields where the renderer is a plain
projection (doctor's `[tag] message` splits cleanly; confirm in S13),
lines kept and listed where the producer is shared with another output
(`bib_collections.report`), for #1276 to revisit.
**Decided 2026-11-29**, for the owner: as recommended. Pre-rendered
lines are allowed in a payload where the text is the object, and each
is listed in the PR that keeps it.

Risks with no question attached:

- **Interleaving across streams.** `brief` writes headers to stderr
  and blocks to stdout; `outline` its count to stderr; `gate`, `retrieve`,
  `render`, the aids under `--write`, `diff --format pdf`, `sync` and
  `enrich` both. Anything printed before the command's last stdout write
  and interleaved with the other stream leaves as an event; anything
  printed after the work is the payload's tail. C9 checks it.
- **Order from a worker pool.** `sync`'s `[k/N]` log lines arrive in
  completion order (already normalised by `compare.py`); its `parsed`
  lines print in bib order after the pool, which the payload keeps;
  `enrich`'s docling `[k/N]` say lines are stdout and arrive in
  completion order: events keep arrival order, so the same
  normalisation applies.
- **Commands that print before they fail.** `sync` streams, then may
  raise `PruneRefused`; `discover --out` prints the view, then fails to
  write (exit 1); `render` and the aids print notes, then a format
  fails. Streamed output already left as events; `discover`'s case is a
  payload field (`out_error`) with a verdict of 1, since the view is
  the answer and only the extra file failed.
- **Refusals on stdout**: `render`, `enrich`, `dossier stamp`, `prune`,
  `check-evidence`, `status`. Each keeps its stream through its
  `REFUSALS` table; moving them to stderr is #1275's.
- **The plain-text path gets slower.** `_emit.emit` and `verbatim
  scan` skip building the payload when neither `--json` nor `--write`
  is given; a payload built always adds a `pyproject.toml` read and
  `overlap_chroma.corpus_key()` (which imports `embed_index`, "costs
  nothing", per its docstring). Measured per slice with the `--help`
  import-set test and a timing of the sample runs.
- **`isinstance` changes from new bases.** `NoLedger` becoming a
  `Refusal` changes nothing it was; a catch-all `except Exception` that
  used to see a return code now sees a raise: the agenda refresh must
  catch `Refusal` as "not refreshed, no error", or `refresh_errors` and
  its stderr `[warn]` lines change.
- **Floats, sets and order.** A float rendered with a format spec
  survives a JSON round trip; text that iterates a set depends on
  `PYTHONHASHSEED` today (the harness pins 0), and its payload must hold
  the iteration order as a list.
- **Note-once state.** `acronyms._NOTED` makes the note per process; the
  split keeps it (B10), so a test that calls two builders in one
  process sees what it sees today.
- **C1 and C2.** New builders and renderers must stay under 25
  statements a function and 250 code lines a module; the dossier, spec
  and registry renderers need helper modules in `cli/draft/`.
- **Volume of test moves.** 67 `tests/core/` files call some `main`;
  each slice lists the test IDs it moved or split, mapped, as #1279 did.
- **Concurrent work.** Any open branch touching a split module conflicts;
  a split is hand work, so a rebase redoes it, and the trace (C5) is
  rerun on the rebased head.

## Outcome

### S0, groundwork (7.3.21)

Landed in ten commits: section F's decisions and the corrections after
issue #1279, the refusals with their bases, the event sink and its
installation, the verdict table, the runner, the standard-stream rule,
the census and purity helpers, the docs, the bump, and this outcome. No
command is split; no allowlist entry was removed, none was added to the
four existing rules, and the new rule starts with eight. Differences
from the plan, each the smallest change that worked:

- **Bases on 22 exceptions, not 20**: 19 directly and three by
  inheritance (`StaleLedger`, `UnreadableLedger`, `RenamesRefused`).
  The class each takes is in B2. `figure._new.Refused` sets
  `exit_code = 2` on its class, since all its sites exit 2. `NoLedger`
  and `UnreadableLedger` take `exit_code` in their own `__init__`.
- **Why no handler changed.** `tests/core/test_refusals.py` checks, per
  class, that its MRO without the `core/refusals.py` classes is exactly
  its MRO before, so `isinstance` and `except` give the same answer for
  every class that existed; and the only code naming a
  `core/refusals.py` class is the runner, which no command calls yet.
  The webapp's `_guards.Refusal` is an unrelated class of the same name.
- **The sink is imported past each parse**, in every entry point, so
  `chitragupta --help` loads the nine modules it did. A verb's
  `--help`, and a console-form layer's, now loads `cli._run`,
  `core.events`, `core.refusals`, `core.verdicts` and `contextvars`,
  because it passes through a dispatcher's sink; the module form of a
  layer's `--help` adds only `core.refusals`, which the ledger's
  refusals import.
- **The sink reaches the webapp's request handlers.** `cli/webapp.py`
  runs the server inside it, and asyncio tasks and Starlette's thread
  pool copy the context, so a note a route's core call emits prints on
  the server's terminal, as its `print` does today. #1269 decides
  whether a route installs its own.
- **`render_event` refuses an event kind it has no renderer for**, so a
  slice that emits a typed event before adding its renderer fails
  loudly rather than dropping the line.
- **The standard-stream rule** flags any `sys.stdout`/`sys.stderr` (and
  dunder) reference outside `print`'s `file=`, a `from sys import`, and
  `contextlib.redirect_stdout`/`redirect_stderr`. Eight offenders, each
  a real one: `logging_setup` (a `StreamHandler(sys.stderr)`),
  `pdf_text/_annotate` (assigns both), `render_output/_gate` and
  `agenda/_refresh` (redirect stdout), `review/_emit`,
  `agenda/__init__`, `agenda/_accept` and `verbatim_check/_scan_cmd`
  (pass a stream). `test_clean_core_is_not_a_violation` lost its
  `sys.stdout.write`, which the rule no longer calls clean.
- **The census** keys a leaf's verb module off the dispatchers' tables
  (`cli/main.py`'s `CHOICES`, `corpus.VERBS`, `draft.VERBS`, the review
  `AIDS`, `cli/figure/<verb>.py`), reads `BUILD` with `render_text`, or
  `BUILDS` with `RENDERS` keyed alike (by mode for a mode, by the flag's
  meaning for agenda's two builders), and exempts `webapp` as `SERVES`.
  The payload-name check of B5 is not built: a union payload
  (`LedgerPayload`) has no runtime name; the census compares
  `render_text`'s annotation with the builder's return annotation
  instead.
- **The purity helper** also refuses `Path.open` and `Path.read_bytes`,
  and raises a `BaseException`, so a renderer's `except Exception`
  cannot hide a reach past its payload.

Proof, on dea351c9f and 034804907: 11,119 test IDs before and 11,252
after, none removed, 133 added; 11,110 passed and 9 skipped before,
11,243 and 9 after, 100% line and branch on both; for `-m "not slow"`
with `coveragerc-windows.toml`, 10,705 and 10,838, 100% on both. The
parser dump (149 paths) is byte-identical. The 380 invocations are
byte-identical from one checkout path and from one install of each
wheel, except `draft gate` on a missing file, whose traceback (#1302)
moves two line numbers, and `--version`. On copies of the sample
project, 92 commands by both forms from a checkout and a wheel (refusals
with no ledger, a clean and a no-op sync, six `ledger` modes, `topics`,
the gate passing, on the probe key, outside `content/` and on a missing
file, `references`, `retrieve`, `style`, seven dossier reads, `render`
to tex with and without `pandoc` on `PATH`, `figure check` and `look`,
`doctor`, the eleven aids as text, `--json` and filed, the seven enrich
stages on CPU, `sync` and `enrich` against a held lock, four commands on
an unreadable ledger, `python -m chitragupta.sync`) left the same
outputs, project tree, ledger rows and log, with the same named noise
two base runs show, the version string and that traceback. The wheel
gains the four new modules (1,210 to 1,214). Allowlists 74, 29, 28, 29
unchanged; the new rule 8.

Lessons for S1:

- `tests/cli/test_census.py`'s `NOT_YET_SPLIT` loses `corpus ledger`
  and `corpus topics`; the census then checks `build_ledger` and
  `build_topics` and their `render_text` annotations.
- `VERDICTS` gains `"corpus ledger"` and `"corpus topics"`;
  `test_verdicts.py` pins the table literally, so it changes with them.
- `UnreadableLedger(..., exit_code=3)` is ready for `corpus ledger`.
- The runner prints `render_text`'s string as is: return the text with
  its trailing newline.
- `tests/cli/_purity.py`'s `assert_renders_from_its_payload` is the C8
  check; call it from each split command's tests.
- The sample harness is `s0/smoke/` (`runall.sh`, `sample0.py`,
  `compare.py`), the CLI harness `s0/cap.sh`.

### S1, corpus readers (7.3.22)

Landed in six commits: `corpus ledger` split, `corpus topics` split,
the module maps, the bump, one conftest fixture the two halves of the
ledger tests share, and this outcome. `core/corpus/ledger_view.py` holds B7's
payload as written; `core/corpus/seed_topics.py` keeps `load` and
`load_report` and gains `build_topics`; `cli/corpus/ledger.py` and the
new `cli/corpus/topics.py` hold the parsers and `render_text`. Both
verbs are in `VERDICTS` and out of `NOT_YET_SPLIT`. Differences from
the plan, each the smallest change that worked:

- **`corpus topics` does not end in `cli/_run.run`.** A malformed
  `topic_seeds.json` raises `SeedTopicsError`, a `Refusal` since S0, and
  the runner would print it as one stderr line where today it is a
  traceback (exit 1 either way). Its `main` builds, writes
  `render_text` and returns `exit_code(...)` itself, so the traceback
  stays; making it a refusal is an output change for its own PR.
- **`UnreadableLedger` from `read_connection` is re-raised with
  `exit_code = 3` set on the instance**; the mid-read `sqlite3.Error`
  raises a new `UnreadableLedger(..., exit_code=3)` as B7 says.
- **The topics payload**, which B7 does not spell out: `seed_topics`
  (the path the hint names), `topic` (as given), `recorded`, `known`
  (every recorded phrase, for the unknown-topic line), `topics` (the
  shown ones, each with `considered` resolved), `n_docs`, `unmatched`.
  `prog_for('enrich')` is read in `render_text`.
- **`ROW_FIELDS`** joins `STATUSES` in the core, so the renderer prints
  an item's fields in a fixed order rather than the payload's key order.
- **One edge no longer prints before it refuses.** A summary whose
  `failure_counts` query hits damage the count query missed printed the
  header and counts, then the refusal; now stdout is empty. No test or
  harness run reaches it.
- **`test_seed_topics` is split, not moved whole**: `load`,
  `load_report` and the new builder tests stay in `tests/core/`; the
  report, `main` and dispatch tests move to
  `tests/cli/corpus/test_topics.py`.
- **`BUILD = build_<verb>` needs `# pylint: disable=invalid-name`**:
  pylint names a module-level alias of a function a variable.
- **`tests/test_duplicate_helper_scan.py`** refused the ledger fixture
  copied into both test files; it is `ledger_corpus` in
  `tests/conftest.py`.
- **`--help` loads one module more**: `corpus ledger --help` loads
  `core.corpus.ledger_view` (the census needs `BUILD` and the payload
  type at module level), and `corpus topics --help` loads
  `cli.corpus.topics`. `chitragupta --help` is unchanged.

Proof, on 2e4ea338a and 60816c7b3: 11,252 test IDs before and 11,303
after; 25 removed, every one a move (18 topics tests to
`tests/cli/corpus/test_topics.py`, four ledger tests to
`tests/core/corpus/test_ledger_view.py`, two parameter IDs
`[seed_topics]` to `[topics]`, and `test_verdicts`' empty-table test
renamed for its literal pin), and 51 new. 11,243 passed and 9 skipped
before, 11,294 and 9 after, 100% line and branch on both; for
`-m "not slow"` with `coveragerc-windows.toml`, 10,838 and 10,889, 100%
on both. The parser dump (149 paths) is byte-identical. The 380
invocations plus 14 new ones (`ledger` in five modes and `topics` in
two, by both forms, with no ledger and no report) are byte-identical
from one checkout path; from one install of each wheel, all but the six
`--version` forms. C5: the suite's 35 calls of the two `main`s, keyed
by mapped node ID, are identical in stdout, stderr and return code,
after the noise two base runs show (`tmp_path`, `last_synced`, which
test the census's module fixture runs under); four base calls came
from the tests that moved to the core and now call `build_ledger`. On
copies of the sample project, 50 commands by both forms from a checkout
and a wheel (`ledger` in 15 flag combinations on a synced ledger and
with none, deterministic and transient failures, a stale, an empty and
an unreadable ledger; `topics` with the report, `--topic` known,
unknown, padded and empty, no report, `{}`, no topics and a malformed
report) left the same outputs, tree and ledger rows, with the noise two
base runs show plus the malformed report's traceback, which gains the
`cli/corpus/topics.py` frame and keeps its last line. The wheel gains
two modules (1,214 to 1,216). Allowlists 74, 29, 28, 29 become 73, 28,
27, 28; the standard-stream rule stays 8. `check_local.sh` is green.

Lessons for S2a:

- Put a fixture both halves of a split test file need in
  `tests/conftest.py` from the start; the duplicate-helper scan fails
  the copy.
- Decide, per command, what happens to a `Refusal` subclass that today
  escapes as a traceback: the runner would turn it into a line.
- Each split module's `BUILD` (or `BUILDS`/`RENDERS`) line needs the
  pylint `invalid-name` directive.
- The harnesses are in the scratchpad's `s1/`: `cap.sh` (with the 14
  added invocations), `smoke/sample1.py` (a sample run focused on the
  slice's commands), and `trace/` (C5: `trace_commands.py`, a pytest
  plugin whose `TARGETS` names each slice's `main` modules, and
  `compare_trace.py`). Base and head run side by side from detached
  worktrees in the scratchpad.
- The local `main` branch can lag `origin/main`; branch from the
  merged commit.

### S2a, review aids, first four (7.3.23)

Landed in five commits: the review layer's show-then-file helpers and
the new `cli/review/_emit.py`, the four aids split, the module maps, the
bump, and an encoding fix to the new tests, plus this outcome.
`build_provenance`, `build_coverage`, `build_synthesis` and
`build_uncited` sit beside each aid's logic in `core/review/`; each
returns today's JSON document as a `TypedDict` (`ProvenanceReport` and
so on, opening with `review.Envelope`) with `written` appended
(`ProvenancePayload`). `cli/review/provenance.py`, `coverage.py`,
`synthesis.py` and `uncited.py` hold the parsers, `main`, `run` and
`render_text`; the three `format_report` functions left the core.
`VERDICTS` is unchanged: an aid exits 0 whatever it finds. Differences
from the plan, each the smallest change that worked:

- **The report leaves the core as an event, `review_report`**, emitted
  where the command prints it today (`review.show`). For `coverage`,
  `synthesis` and `uncited` that is before the filing, so under
  `--write` a filing note (`WARNING: skipped tex`, the private-use note,
  a renderer's line) still follows the report on a terminal; a builder
  that returned first and let `cli/` print after would have moved those
  notes above the report. For `provenance` it is after the filing, as
  `_emit.announce` printed. `cli/review/_emit.run` prints the report (or
  its JSON) when the event arrives, then the written-files summary from
  the payload. The plan's B6 renderer shape therefore splits in two per
  aid: `render_report` (the report part, what the event carries) and
  `render_text`, which is `render_report` plus the summary and is what
  the census and the purity check read. Under `--json` the event carries
  the report without `written`, so J needs no `NOT_YET_PRINTED`: it
  prints the payload after the build instead, which moves the filing
  notes above the JSON on a merged stream (stdout is the JSON alone, so
  no reader parses the difference).
- **No `on_event` parameter on the four builders.** B6 gives
  `build_agenda` one defaulting to `ignore`; installed by the builder,
  that default would shadow the sink `cli/` installs around the call. The
  builders emit through whatever sink is installed, and a webapp caller
  with none drops the event.
- **The refusal is scoped to the draft check.** `review.reviewable`
  raises a missing draft as `NotFound` and lets `OutsideContentDir`
  through; the builders call it, and so does `cli/review/_emit.run`
  before the build, catching only that call's `Refusal`. Everything
  else leaves as before: `NoLedger` reaches the dispatcher's `[error]`
  line (and escapes an aid's `main()`, which `agenda --baseline`'s
  refresh catches as an error, as today), and an `OutsideContentDir`
  from the report directory (a symlinked topic directory) is still a
  traceback. Routing the build through `cli/_run.run` would have turned
  both into one-line refusals.
- **`_registry` maps the four aids to their `cli/` modules**, so the
  dispatcher, `agenda --baseline`'s refresh and the census reach the
  split ones. `_registry` is already on the cli-layer allowlist; no entry
  was added. Since `_registry` now imports `cli/review/`'s modules, the
  dispatcher imports `_registry` as a module and serves `AIDS` through a
  module `__getattr__` (the S2b aids' tests read `review_main.AIDS`);
  S2c, which moves `_registry` into `cli/review/`, can drop it.
- **`FORMATS_HELP` stays in `core/review/_emit.py`**, imported by the new
  emitter, so the help string has one copy until S2c deletes the old
  emitter; `add_formats` and `formats` are defined anew in
  `cli/review/_emit.py`, beside the old ones the unsplit aids still use.
- **`citation_provenance.write_report` stays**: the builder files
  through it (md and renders, then the payload, then the `.json`, in
  today's order), and `test_feature_workflows` calls it.
- **`test_feature_workflows`' two `citation_coverage.main` calls became
  `build_coverage(..., write=True)`**, not a `cli/` import: the test
  checks which files land, and S3 removes it from the tests allowlist.
- **`test_review_agenda` reads provenance's parser through
  `_registry.AIDS`** rather than importing `cli/` (which would add an
  allowlist entry), one line.
- **`test_review_formats_help` is split**: the six unsplit aids stay;
  the four split ones are `tests/cli/review/test_formats_help.py`.
- **`--help` loads more**: `review --help` and every review aid's
  `--help` load the four `cli/review/` aid modules and `_emit`; the
  module form adds `cli._run`, `core.events` and `core.verdicts`. Draft
  and figure `--help` by the module form load `core.events`, which
  `core/review/__init__.py` now imports. `chitragupta --help` is
  unchanged.

Proof, on 5abcb67bb and bdc2b83ad (the CLI harness on e8545880d, whose
`chitragupta/` is the same): 11,303 test IDs before and 11,340 after; 67
removed, every one a move (63 to `tests/cli/review/`, four parameter IDs
`[citation_provenance]` and the like to `[provenance]` in
`test_formats_help`), and 37 new. 11,294 passed and 9 skipped before,
11,331 and 9 after, 100% line and branch on both; for `-m "not slow"`
with `coveragerc-windows.toml`, 10,889 and 10,926, 100% on both. The
parser dump (149 paths) is byte-identical. The 394 invocations plus 112
new ones (`synthesis` and `uncited` as text, `--json`, filed and both, on
the checkout's four drafts; `provenance` and `coverage` with no ledger;
the four refusals for a missing and an outside draft, with and without
`--json`; bad `--unit`, `--genre`, `--k`, a missing `--query`) are
byte-identical from one checkout path, except the `version` field of the
32 JSON documents, and from one install of each wheel, except the six
`--version` forms. C5: the suite's 110 base calls of the four aids'
`main` and `run`, keyed by mapped node ID, are identical in stdout,
stderr and return code, after the noise two base runs show (`tmp_path`
and its per-test sequence number) plus the version string and the
checkout path in a pandoc filter error; two base calls came from
`test_feature_workflows`, which now calls the builder, and four head
calls from new tests. On copies of the sample project, 109 commands by
both forms from a checkout and a wheel (the refusals before and after a
sync, the aids on four drafts as text, `--json`, filed and both, flag
variants, default formats, and runs with stderr merged into stdout under
`PYTHONUNBUFFERED=1`, with and without `pandoc` on `PATH`, so a skipped
render's warnings sit between the report and the summary) left
byte-identical stdout and stderr after the version string, and the same
tree and ledger rows, with the noise two base runs show. The wheel gains
five modules (1,216 to 1,221). Allowlists 73, 28, 27, 28 become 69, 24,
23, 26; the standard-stream rule stays 8. `check_local.sh` is green.

Lessons for S2b:

- Reuse `cli/review/_emit.run` and `review.show`/`show_then_file`; an
  aid that prints its text before filing shows before it files.
- Add each split aid to `_registry` as its `cli/` module; nothing else
  in the dispatcher changes.
- A builder's draft check is `review.reviewable`; let the emitter catch
  that call's refusal alone, so other `Refusal`s keep today's output.
- `verbatim scan` writes its summary through a stream argument
  (`_scan_cmd`, the standard-stream rule's offender) and `recheck` reads
  a baseline: both need their own look at what prints before the filing.
- The harnesses are in the scratchpad's `s2a/`: `cap.sh` (`helps.py`
  with the 112 added invocations), `smoke/sample2a.py` (with merged-stream
  and no-`pandoc` runs) and `trace/` (`TARGETS` names each aid's core and
  `cli/` module; it wraps `main` and `run`, keeps the outermost call, and
  `compare_trace.py` normalises the per-test `tmp_path` number).

### S2b, review aids, the rest (7.3.24)

Landed in seven commits: the emitter's three new arguments, the nine
aids and modes split, the module maps, the bump, a review pass (two
comments, test encodings), a doc rewrap, and this outcome.
`build_quotation`, `build_support`, `build_union`, `build_figure`,
`build_digest` with `build_digest_recheck`, and `build_verbatim_scan`,
`_recheck`, `_overlap` and `_locate` sit beside each aid's logic in
`core/review/`; `cli/review/quotation.py`, `support.py`, `union.py`,
`figure.py`, `digest.py` and `verbatim.py` (with `_verbatim_render.py`)
hold the parsers, `main`, `run` and the text. `digest` and `verbatim`
declare `BUILDS`/`RENDERS` (digest keyed `digest`/`recheck`, verbatim by
mode). `VERDICTS` is unchanged. Differences from the plan, each the
smallest change that worked:

- **`cli/review/_emit.run` gained three arguments.** `what` names the
  missing file (`union`'s "No such assembled document"); `refusals` is
  a table of `Refusal` classes the builder may raise and how each
  prints, caught only while no report has shown, so a refusal raised
  during filing (an `OutsideContentDir` from the report directory)
  stays a traceback as before; `not_yet_printed` keeps added keys off
  `--json`'s stdout.
- **Refusals that were prints.** `support`'s "not run" (no enrich
  stack, or the model will not load) is `ToolMissing(reason,
  exit_code=0)`, printed `support: not run -- <reason>` on stderr by the
  cli table. `union` pointed at one of its units is
  `UsageRefused(..., exit_code=1)`; its `SpecError` (`OutsideProject`)
  and `UnitError` (`Conflict`) are caught by class. `verbatim scan` and
  `recheck` convert the `ValueError` of `scan_findings` and
  `load_baseline` to `UsageRefused` (2), as B2 says; `digest`'s bad
  baseline likewise. No new `Refusal` subclass, so `test_refusals`'
  table is unchanged.
- **Two added fields, kept off stdout and the filed `.json`**, because
  today's text reads what the JSON does not carry: the scan's
  `allowlist` (the allowlist file's name, printed beside the suppressed
  count, which B9 forbids `render_text` to read from `config`), and the
  figure report's `geometry_skipped` (the host's reason, one per run)
  and `finding_figure` (each finding's index into `figures`, since a
  draft can name one figure twice). Each module's `NOT_YET_PRINTED`
  tuple names them for J. The event carries them (`FigureShown`,
  `VerbatimScanShown`); `review.file_report` files the report without.
- **`verbatim scan`'s fast path is gone.** The plain path used to skip
  building the payload; it now builds it, which costs one
  `review.version()` read and `overlap_chroma.corpus_key()` (4 ms
  measured: `embed_index` imports no heavy library at module level).
  `test_the_text_path_builds_no_payload`, which pinned the skip, became
  `tests/cli/review/test_verbatim.py::TestTheTextPath::test_it_prints_the_text_and_never_the_json`.
- **`recheck`'s text from the payload.** `format_recheck` read the
  baseline dict; the payload already carries `baseline` (the path as
  typed), `min_run` and `gap`, so the renderer needs nothing else.
  `recheck` files nothing, so it has no `written` and does not go
  through `_emit.run`; `overlap`, `locate` and `recheck` print through a
  small `_show` in `cli/review/verbatim.py` that catches `UsageRefused`
  alone (`cli/_run.run` would also swallow `NoLedger`, which the
  dispatcher prints with its `[error]` prefix). `overlap` and `locate`
  had no JSON; their payloads are new (`VerbatimOverlapPayload` keeps
  the 25 runs the text shows).
- **The risk did not bite**: `corpus_key()` imports `embed_index`,
  whose imports are the core's own and `logging_setup`, with no effect
  at import; `--help` does not reach it.
- **Shared Markdown and text.** `quotation`'s body and `figure`'s
  per-figure lines were one function of the internal report, used by
  both the filed Markdown and stdout. They now read the payload
  (`_quotation_render.body`, `figure_layout.figure_lines`), in the core,
  and `cli/` calls them, as B9 allows; the filed Markdown is unchanged
  byte for byte. `support`'s and `union`'s text, which no Markdown
  shared, moved to `cli/` whole.
- **`digest` records `--formats` as typed** (`record_formats`), since
  its filed `command` carries the raw string (`md, tex`).
- **`_scan_cmd` leaves the standard-stream rule** (8 to 7): its
  `stream=` argument went with the print.
- **Tests.** The 143 moved tests keep their class and name under
  `tests/cli/review/test_<aid>.py`. Tests that called
  `vc.cmd_scan`, `cmd_recheck`, `cmd_overlap` and `cmd_locate` directly
  call the cli through same-named helpers in `test_verbatim.py`; since
  the builders refuse a draft outside `content/` (the old `cmd_*` did
  not check), their drafts moved from `tmp_path/draft.md` to
  `content/draft.md`. Refusal and payload tests stayed in the core and
  call the builders (`UsageRefused` for `ValueError`). `fixture_repo`
  and `figure_shown` went to `tests/conftest.py`. `bench/bench_overlap.py`
  times the cli's `main`.
- **`--help` loads more**: `review --help` and each aid's `--help` load
  the seven new `cli/review/` modules; `figure --help` loads one module
  fewer. `chitragupta --help` is unchanged.

Kept as before, not turned into refusal lines: `NoLedger` escaping an
aid's `main()` called directly (the agenda refresh's error entry), and
an `OutsideContentDir` from the report directory during filing, a
traceback for every aid. One theoretical change: a `ValueError` raised
while `verbatim scan --write` files (none can be today) was exit 2 and
is now a traceback, since only `scan_findings`' raise is converted.

Proof, on dd56de752 and c3393822c (the plan commit and a doc rewrap
change no code): 11,340 test IDs before and 11,403 after; 149 removed,
143 moves to `tests/cli/review/` and six renames (five
`test_formats_help` parameter IDs, `[citekey_union]` to `[union]` and
the like, and the fast-path test above), and 63 new. 11,331 passed and
9 skipped before, 11,394 and 9 after, 100% line and branch on both; for
`-m "not slow"` with `coveragerc-windows.toml`, 10,926 and 10,989, 100%
on both. The parser dump (149 paths) is byte-identical. The 506
invocations plus 294 new ones (the five aids as text, `--json`, filed
and both on the checkout's four drafts, `digest` with a raw
`--formats`, `verbatim scan` with `--limit`, `--min-run 4` and a bad
`--gap`, `recheck`, `overlap` and `locate` with bad arguments and
baselines, every aid's refusals for a missing and an outside draft)
are byte-identical from one checkout path except the `version` field
of 80 JSON documents and the `--version` forms, and from one install
of each wheel except the six `--version` forms. C5: the suite's 98
base calls of the six aids' `main` and `run`, keyed by mapped node ID,
match in stdout, stderr and return code (75 keys identical, none
differ; seven calls came from tests that now call the builder), after
the noise two base runs show (`tmp_path`, the checkout path in a
pandoc error) and the version string; of the 121 base calls of
`cmd_scan`, `cmd_recheck`, `cmd_overlap` and `cmd_locate`, 64 print the
same as the head's `main` call in the mapped test (the draft path's
`content/` read away), 56 are in tests that now call the builder, and
one is the renamed fast-path test. On copies of the sample project, 226
commands by both forms from a checkout and a wheel (every refusal before
and after a sync; the five aids and `verbatim scan` on four drafts, the
figured draft and the twin-basics book as text, `--json`, filed and
both; `digest` with raw `--formats` and against its own baseline;
`recheck` against a full and a `--limit` baseline; `overlap`,
`locate`, default formats; 18 runs with stderr merged into stdout under
`PYTHONUNBUFFERED=1`, and 20 with no `pandoc` on `PATH`, half of
them merged) left byte-identical stdout and stderr after the version
string, and the same tree and ledger rows, with the noise two base runs
show. `support` scored nothing there (page-level sources); its "not
run" line, forced by shadowing `sentence_transformers`, prints the same
bytes and exit 0 by both, as text, `--json` and filed. The wheel gains
seven modules (1,221 to 1,228). Allowlists 69, 24, 23, 26 become 60,
18, 17, 23; the standard-stream rule 8 becomes 7. `check_local.sh` is
green.

Lessons for S2c:

- `_emit.run`'s `refusals` table and its before-the-report rule are
  what `agenda`'s `--baseline` (2) and `--accept` (2) need; the old
  core `_emit.py` now serves `agenda` alone, with `read_baseline` and
  `recheck_command` still imported by `_digest_recheck`, so move those
  two to the core module that keeps them before deleting it.
- `_refresh` can call the eight aids' builders now: `build_support`
  raises `ToolMissing` with exit code 0 where `main` printed "not run",
  which the refresh must count as "not refreshed, no error"; the others
  raise only what they raised before, and `verbatim`'s refresh argv is
  `build_verbatim_scan(..., write=True, formats=("md",))`.
- The registry now imports ten `cli/review/` modules and `agenda`'s core
  module; moving it to `cli/review/` drops the dispatcher's
  `__getattr__`.
- A builder that checks `review.reviewable` refuses drafts the old
  internal functions accepted; tests that built drafts in `tmp_path`
  need them under `content/`.
- The harnesses are in the scratchpad's `s2b/`: `cap.sh` (`helps.py`
  with the 294 added invocations, `cmp_help.py`), `smoke/sample2b.py`,
  `trace/` (`TARGETS` and `ENTRIES` cover `cmd_*`; `compare_trace.py`
  pairs them with the head's `main`), `idmap.py` for the node-ID map,
  and `mover.py`, which moves test methods between files by pattern.

### S2c, agenda (7.3.25)

Landed in six commits: the review spine's baseline helpers and filing
notes, `review agenda` split, the module maps, the bump, a review pass
(the refused-refresh print, test encodings), and this outcome.
`build_agenda` and `build_agenda_recheck` sit in
`core/review/agenda/__init__.py` beside `collect_agenda` (the renamed
`Agenda` collector); each returns today's filed report or comparison as
a `TypedDict` with `written` (and `accepted_now` for the worklist), and
shows it after the filing, as provenance does. `cli/review/agenda.py`
holds the parser, `main`, `run` and the recheck text, with `BUILDS` and
`RENDERS` keyed `agenda`/`recheck`. The registry is
`cli/review/_registry.py`, the dispatcher imports its `AIDS` with no
module `__getattr__`, `FORMATS_HELP` is in `cli/review/_emit.py`, and
`core/review/_emit.py` and `review.print_written` are gone (the cli
emitter's `written_lines` already prints the summary). `VERDICTS` is
unchanged. Differences from the plan, each the smallest change that
worked:

- **Not every `Refusal` in the refresh is "not refreshed, no error".**
  Before the split, an aid's `main` turned only some refusals into a
  return code: its draft check and its own `REFUSALS` table (support's
  `ToolMissing`, verbatim's `UsageRefused`); any other `Refusal`
  (`NoLedger` mid-run, an `OutsideContentDir` while filing) escaped
  `main` and became an error entry with its `[warn]` line. Catching
  every `Refusal` would have dropped those entries, so the core table
  `core/review/_aids.py` names, beside each aid's builder (a
  `module:function` path, imported when called), the one refusal its
  command exits on (`NOT_RUN`); only that one is "not refreshed, no
  error". A test pins that each `NOT_RUN` class is in that aid's cli
  `REFUSALS`, on stderr.
- **The refused aid's line still prints, from `cli/`.** Today the
  refresh's `support: not run -- <reason>` (and verbatim's bare line)
  reach stderr from the aid's `main`. The refresh now emits a typed
  event, `agenda_aid_not_run` (aid, text); `cli/review/agenda.py`
  rebuilds the refusal and prints it through `print_refusal` with that
  aid's table, so the prefix stays the aid's. `cli/review/_emit.run`
  gained `renderers`, a table of event kinds it hands to a function
  rather than to `render_event`.
- **The refresh discards what an aid would print on stdout through the
  sink, not `redirect_stdout`.** It wraps the caller's sink
  (`events.current()`, new) in one that drops `review_report` events and
  report notices and passes notes on, so a filing note or a refused
  aid's line keeps its place on stderr and the B10 finding is gone.
- **`review.write`'s notes are events.** The plan listed
  `review/__init__.py` among the five to stop printing; its private-use
  note and skipped-format warnings now leave as note events, which
  every printing caller's sink writes to stderr flushed, as the print
  did. `read_baseline` and `recheck_command` moved there from the old
  emitter, since digest's recheck reads them too.
- **`--accept`'s messages are plain report notices**, not a typed
  `AcceptedNotice`: `render_event` already moves a report notice to
  stderr under `--json`, which is exactly where they go today.
  `AgendaRecheckPayload` has no `accepted_now`, as B6 lists it.
- **No `on_event` parameter**, as in S2a.
- **Refusals by class, in today's order.** The draft check is
  `_emit.run`'s (`reviewable`, the same message `require_reviewable`
  gave); a bad baseline is `UsageRefused` (2); the missing ledger is the
  `NoLedger` `read_connection` raises, printed with the cli table's
  `[error]` prefix so a direct `main()` call prints as it did (the
  dispatcher's catch would print the same); an unacceptable id is
  `NotAcceptable`.
  `format_recheck` became `render_recheck_report`, a function of the
  payload (`objective_delta` and `objective_new` replace its arithmetic),
  and the comparison is `_recheck.recheck`.
- **Tests.** The 49 tests that drive `main`, `run`, the parser or the
  text moved to `tests/cli/review/test_agenda.py` with their class and
  name; the rest stay in `tests/core/review/test_review_agenda.py`, with
  `build_agenda` read as `collect_agenda`. The refresh tests stub the
  aids' builders (`AidStub`, `aid_stubs` and `patch_aid_builder` in
  `tests/conftest.py`, with `agenda_item_dict`); a stub's non-zero
  `returncode` now raises that aid's `NOT_RUN` refusal. The agenda-reviser
  e2e test calls the builders. `test_review_emit.py` and the core
  `test_review_formats_help.py` went with the old emitter: one test
  moved to `test_review.py::TestFileReport`, two to
  `tests/cli/review/test_formats_help.py`, one to the cli `test_emit`'s
  `formats` test, and ten were deleted with `emit`, `announce` and
  `print_written`.
- **The standard-stream rule loses all four** of S2c's offenders
  (`review/_emit`, `agenda/__init__`, `_accept`, `_refresh`): 7 to 3.
- **`--help` loads one module more**: `review --help` and each aid's
  load `cli.review.agenda`, `cli.review._registry` and
  `core.review._aids` instead of `core.review._emit` and
  `core.review._registry`. `chitragupta --help` is unchanged.

Kept as before, or changed only where nothing reaches today: an
`OutsideContentDir` from the report directory during filing is a
traceback for the agenda as for every aid. A draft deleted between the
agenda's check and an aid's refresh was that aid's refusal line and "not
refreshed"; it is now an error entry with a `[warn]` line. A `NOT_RUN`
refusal raised after an aid's report had shown was an error; it is now
"not refreshed". A `NoLedger` raised after the up-front check, from a
direct `main()` call, was a traceback and is now the `[error]` line.
None of the three can happen today.

Proof, on d956c76c0 and c2a0adc52 (the plan commit changes no code):
11,403 test IDs before and 11,422 after; 63 removed, 49 moves to
`tests/cli/review/test_agenda.py`, four renames (above) and ten deleted
with their functions, and 29 new. 11,394 passed and 9 skipped before,
11,413 and 9 after, 100% line and branch on both; for `-m "not slow"`
with `coveragerc-windows.toml`, 10,989 and 11,008, 100% on both. The
parser dump (149 paths) is byte-identical. The 800 invocations plus 76
new ones (`agenda` on the checkout's four drafts as text, `--json`,
`--formats md`, a raw `--formats`, an unknown `--accept`; `--baseline`
bad, missing and with no ledger; the refusals for a missing and an
outside draft) are byte-identical from one checkout path except the
`version` field of the JSON documents and the `--version` forms (96),
and from one install of each wheel except the six `--version` forms.
C5: the suite's 97 base calls of the agenda's `main` and `run` and of
`refresh_aids` called directly, keyed by mapped node ID, against 92
head calls: 68 keys identical; two differ only by the line a stub's
refusal now prints where the old stub returned 1 silently; 16 base calls
came from the e2e test that now calls the builders; and the nine direct
`refresh_aids` calls that warned return the same and emit their
`[warn]` line as an event instead of printing it. Normalised: `tmp_path`,
each checkout's path in a pandoc filter error, the version string. On
copies of the sample project, 104 commands by both forms from a checkout
and a wheel (every refusal before and after a sync; the agenda on four
drafts as text, `--json` and at each format set; `--baseline` with
nothing changed, after accepting, after an edit that adds an item and
one that removes it, with a malformed verbatim allowlist (verbatim
refused), with a review path made a directory (quotation raises), with
`sentence_transformers` shadowed (support not run), and on the `.tex`
draft; `--accept` as text, `--json` and under `--baseline`; 16 runs with
stderr merged into stdout under `PYTHONUNBUFFERED=1` and 10 with no
`pandoc` on `PATH`) left stdout, stderr and exit codes byte-identical
after the version string, without sorting any stream's lines, and every
file each command wrote the same, the 55 `.agenda.json` files among
them (the checkout's PDFs by their text, since their bytes carry the
version), with the noise two base runs show (the overlap index's stat
keys, `retrieval_index.json`). The wheel gains three modules and loses
two (1,228 to 1,229). Allowlists 60, 18, 17, 23 become 55, 16, 15, 23;
the standard-stream rule 7 becomes 3. `check_local.sh` is green.

Lessons for S3:

- `events.current()` lets a builder wrap the caller's sink (filter or
  forward) instead of swapping a stream; S3's `say()` and `_interrupt`
  can emit into whatever sink `cli/corpus/sync.py` installs.
- A refusal that a nested command printed and returned on, inside a run
  that carries on, is an event carrying what `cli/` needs to print it
  as that command would; decide per call site which refusals are
  "carry on" and which still escape.
- The standard-stream rule is now three: `logging_setup` and
  `pdf_text/_annotate` (S3) and `render_output/_gate` (S6 or S9).
- Builder stubs for tests that drive a caller of builders belong in
  `tests/conftest.py` (`AidStub`, `patch_aid_builder`), patched on the
  module the caller resolves them from.
- The harnesses are in the scratchpad's `s2c/`: `cap.sh` (`helps.py`
  with the 76 added invocations, `cmp_help.py`), `smoke/sample2c.py`
  (file edits, a malformed allowlist, a blocked report path and a
  shadowed model as steps; `strict.py` compares streams without
  sorting), `trace/` (`TARGETS` on the agenda and `refresh_aids`) and
  `idmap.py`.

### S3, sync (7.3.26)

Landed in six commits: the `events.report`/`events.note` helpers,
`corpus sync` split, comments and docs pointed at the run's new module,
the bump, a review pass (two comments), and this outcome.
`build_sync` and `sync_verdict` sit in the new `core/corpus/sync.py`
with B8's typed events and `SyncPayload`; `cli/corpus/sync.py` keeps
`main`, `run`, `refuse_direct_invocation`, a `render_event` for sync's
event kinds and `render_text` for the tail. `corpus sync` is in
`VERDICTS` and out of `NOT_YET_SPLIT`. Differences from the plan, each
the smallest change that worked:

- **`build_sync` installs `on_event`**, as B8 and decision 5 say, unlike
  the S2a to S2c builders: its default, `ignore`, drops every event, so a
  core caller that wants the lines passes a collector. The notices of
  nested modules (`bib_integrity`, `bib_tables`, `config_path`,
  `sync_residue`) reach that sink too; `cli/corpus/sync.py`'s renderer
  prints sync's kinds and hands anything else to `cli/_run.render_event`.
- **`run()` now takes the lock**, since the lock moved into the builder;
  it still raises `PruneRefused`, as before, and `main` prints that and
  `AlreadyRunning` as `"  {exc}"` on stderr. Every other exception stays
  a traceback; the frames now pass through `build_sync` and `_run`.
- **Two payload fields B8 does not list**: `parser` and
  `document_timeout`, which the summary and the timeout warning print
  and `render_text` may not read from `config`. `bib_problems` is
  `dict[str, int]` (what `bib_reader.listed` reads), not lists.
  `sync_report.summary_line(payload)` stays in the core, which logs it
  file-only before `cli/` prints it; the per-cause warnings, the no-PDF
  breakdown and `_MAX_NAMED_TIMEOUTS` moved to `cli/`.
- **`interrupted` is rendered by `cli/_run.render_event`**, not by sync's
  renderer alone: the Ctrl+C guard is shared with enrich, whose sink is
  still the plain notices one until S4, and a raise inside the signal
  handler would have skipped the exit. The handler emits inside
  `try`/`finally`, so the workers are terminated and the process exits
  whatever the sink does.
- **`say()` is a report notice plus its file-only record.** Enrich
  prints the same through `cli/enrich.py`'s sink; core tests that read
  enrich's stdout now collect events (`emitted` and `reported` in
  `tests/conftest.py`).
- **`_worker` writes through `core/_child_stderr.py`** (F Q6), which
  looks `sys.stderr` up per call, so the parse annotation still prefixes
  the line. `tests/test_import_direction_scan.py` exempts that one path
  from the standard-stream rule (`CHILD_STDERR`), with a test, and
  `docs/CODE-STANDARDS.md` says so. In a serial docling parse the same
  helper runs in the main process, writing what the print wrote.
- **The standard-stream rule stays at three.** `logging_setup` still
  hands `sys.stderr` to its console handler (B4: logging stays logging)
  and `pdf_text/_annotate` still wraps the streams around a third-party
  parse; neither split removed that use.
- **`config_path.confined_path`'s refusal is a note.** `doctor`, `init`
  and `install` never reach it (nor `logging_setup` or the bib modules),
  and `python -m chitragupta.doctor` prints the same bytes; a bench or
  script calling the core directly with no sink now loses the line, as
  it loses `say()`'s.
- **Tests.** `test_sync`'s pool, decision and watchdog classes moved to
  `tests/core/corpus/test_sync.py` beside new builder and verdict tests;
  the four renames tests that read stdout moved to
  `tests/cli/corpus/test_sync_renames.py`; `pdf_ref`,
  `fake_extract_text_factory`, `renames_bib`, `renamed_corpus`,
  `synced` and `sync_payload` are in `tests/conftest.py`. Two `say()`
  tests were renamed for what they now check.

Kept as before: no bib file (`FileNotFoundError`), an unreadable ledger
(`sqlite3.DatabaseError`) and a Ctrl+C during a serial parse are
tracebacks; only their frames changed. No other `Refusal` reached
`main` in any test or harness run.

Proof, on bb6d51a9a and b981e49bf: 11,422 test IDs before and 11,456
after; 31 removed, 29 moves (25 to `tests/core/corpus/test_sync.py`,
four to `tests/cli/corpus/test_sync_renames.py`) and two renames, and 34
new. 11,413 passed and 9 skipped before, 11,447 and 9 after, 100% line
and branch on both; for `-m "not slow"` with `coveragerc-windows.toml`,
11,008 and 11,042, 100% on both. The parser dump (149 paths) is
byte-identical. The 876 invocations plus 12 new ones (`corpus sync` with
each flag combination and two usage errors, by both forms) are
byte-identical from one checkout path except the `version` field and
`--version` (96), and from one install of each wheel except the six
`--version` forms, but for the eight real syncs, whose no-bib traceback
gains frames and keeps every other line. C5: the suite's 169 base calls
of sync's `main` and `run` against 143 head calls: 100 keys identical;
four differ only by a renames fixture's first sync, which now builds in
the core; two are the entrypoint tests that now stub `build_sync`; 11
base keys came from tests that now call the builder. On copies of the
sample project, 184 commands (46 by each form from a checkout and a
wheel: no bib file, a held lock, a clean, a no-op and a `--reparse`
sync, no `pdftotext`, four workers, an interrupt, timeouts, a rename,
a lossy read refusing to prune, a prune, an empty bib, `SUSPICIOUS` and
the `PruneRefused`, an unreadable ledger, `python -m chitragupta.sync`,
the seven enrich stages and enrich against a held lock, 15 of each 46
with stderr merged into stdout under `PYTHONUNBUFFERED=1`) left the same
stdout, stderr, exit codes, log lines, project tree, ledger rows and
Chroma records, without sorting any stream, with the noise two base runs
show (timestamps, pids, the parse rate, the `[k/N]` completion order)
and the two tracebacks' frames. The wheel gains two modules (1,229 to
1,231). Allowlists 55, 16, 15, 23 become 46, 16, 15, 19; the
standard-stream rule stays 3. `check_local.sh` is green.

Lessons for S4:

- `say()` already emits; S4's builder can install its renderer as
  `on_event` the way `build_sync` does, and enrich's core tests already
  collect events.
- `interrupted` renders in `cli/_run.render_event`; enrich's renderer
  must keep handing unknown kinds there.
- `embed_index`'s `end=""` prints are the partial-line events B4 names;
  they still print, and the stage tests read them from `capsys`.
- The harnesses are in the scratchpad's `s3/`: `cap.sh` (`helps.py`
  with the 12 sync invocations), `smoke/sample3.py` (a slow fake
  `pdftotext` for the interrupt and the timeouts; `strict.py` compares
  without sorting, `tbstrip.py` collapses traceback frames), `trace/`
  (`TARGETS` on `cli.corpus.sync`) and `idmap.py`.

### S4, enrich (7.3.27)

Landed in seven commits: `Interrupted` moved to `core/events.py` with
`logging_setup.log_only`, `enrich` split, the docs pointed at the run's
new module, the bump, a review pass (test encodings), `--help`'s import
set, and this outcome. `build_enrich` and `enrich_verdict` sit in the
new `core/corpus/enrich/run.py` with `STAGE_ORDER`, the typed events
`stage` and `stage_result`, and `EnrichPayload` (`target`, `for_draft`,
`bib_file`, `corpus`, `enriched`, `stages` as name, status and detail,
`errored`); `cli/enrich.py` keeps the parser, `main`, a `render_event`
for enrich's event kinds and `render_text` for the summary. `enrich` is
in `VERDICTS` and out of `NOT_YET_SPLIT`. Differences from the plan,
each the smallest change that worked:

- **The five `docling_*` modules needed no change.** They print only
  through `say()`, which S3 already made a report notice; the pool's
  `[k/N]` lines are emitted from `_drain` on the main thread, and still
  arrive in completion order.
- **The partial line is two typed events**, `embed_reached` (position,
  total, citekey; `cli/` writes it with no newline and flushes) and
  `embed_done` (outcome and chunk count; `cli/` ends the line), rather
  than a generic notice with an `end`. An interrupted embed still
  leaves the opened line and then the report notice that starts with
  `\n`, as the bare prints did.
- **The scope refusals are a new class, `ScopeRefused(Refusal)`, exit
  3** (`EXIT_BAD_SCOPE`), not B2's "Refusal (other), 1": 3 is the code
  they exit with today. `resolve_scope` raises it before the lock for
  the refused stages, an unreadable or non-UTF-8 draft and an uncited
  one; `scope_corpus` raises it inside the lock for an empty scope,
  after the `Target`/`Corpus` lines, and writes the `say()` record it
  wrote before through `log_only` first. `cli/enrich.py` prints it, like
  `AlreadyRunning` and `NoLedger`, as `"  {exc}"` on stdout, catching
  only those three; `tests/core/test_refusals.py` pins the new class.
- **`Interrupted` moved to `core/events.py`**, since the pools' Ctrl+C
  guard serves both writers and importing `core/corpus/sync.py` from
  enrich for a type would have loaded sync's modules for `enrich
  --help`; `sync.py` imports it from there.
- **`logging_setup.log_only`** is `say()`'s log half: the `=== stage
  ===` and `[status]` records and the summary are logged file-only by
  the core, exactly as `say()` logged them, while `cli/` prints them
  from the events and the payload.
- **A stage's detail is held as what `json.dumps(detail, default=str)`
  prints**, round-tripped once in the core, so the payload is JSON and
  the `[status]` block and log record are the same bytes. The one
  shape this would change, a stage whose whole detail is a non-JSON
  object that `default=str` turns into a string (it would print
  unquoted), is returned by no stage.
- **The stage functions receive a `SimpleNamespace`** with `target`,
  `stages` and `for_draft` in place of the parsed `Namespace`; none
  reads it, and the tests' `lambda d, a:` stubs keep working.
- **`cli/enrich.py` imports `cli/_run.py` and `core/verdicts.py` past
  the parse**, so the four enrich `--help` forms load one module more
  than before (`core.corpus.enrich.run`) instead of three.
- **Tests.** The stage-wrapper and `draft_citekeys` classes of
  `test_enrich_script` moved to `tests/core/corpus/test_enrich_run.py`
  beside new builder, scope and verdict tests; the classes that drive
  `main` and read stdout stay in `tests/cli/test_enrich_script.py`, now
  patching the core's corpus and `STAGE_FUNCS`, with new
  `render_event`/`render_text` tests and the purity check. The five
  `embed_index` reporting tests that read `capsys` collect events
  instead. `enrich_payload`, `stub_enrich_corpus`, `stub_enrich_stage`,
  `enrich_corpus_of_three`, `recorded_enrich_stages` and `cited_draft`
  are in `tests/conftest.py`.

Kept as before: a Ctrl+C during the embed stage is the "interrupted
after k/N" line and then a `KeyboardInterrupt` traceback, whose frames
now pass through `build_enrich`, `_run` and `_run_stage`; the no-bib
`corpus sync` traceback moves five lines in `core/corpus/sync.py`. No
other `Refusal` reached enrich's `main` in any test or harness run.
`chitragupta enrich` (the console form) still never configures the log
file, as before. The unknown-stage `WARNING` was an unflushed print and
is now flushed by the renderer; only a merged stream without
`PYTHONUNBUFFERED` could tell, and nothing writes to stderr between it
and the next flushed line.

Proof, on 8637cd8f9 and 930506d9e (the plan commit changes no code):
11,456 test IDs before and 11,479 after; 19 removed, all moved to
`tests/core/corpus/test_enrich_run.py` with their class and name, and
23 new. 11,447 passed and 9 skipped before, 11,470 and 9 after, 100%
line and branch on both; for `-m "not slow"` with
`coveragerc-windows.toml`, 11,042 and 11,065, 100% on both. The parser
dump (149 paths) is byte-identical. The 888 invocations plus 20 new ones
(`enrich` by both forms with no ledger, an unknown stage, a padded
`--stages`, `--target docker`, the scope refusals singular and plural,
a missing draft, an uncited file, a bare `--for-draft` and one with an
unknown stage) are byte-identical from one checkout path except the
`version` field and `--version` (96) and from one install of each wheel
except the six `--version` forms, but for the eight real syncs, whose
no-bib traceback moves line numbers in `core/corpus/sync.py`. C5: the
suite's 29 calls of enrich's `main` are identical keyed by mapped node
ID. On copies of the sample project, 184 commands by each side (46 by
each form from a checkout and a wheel: no ledger, a sync, the seven
stages on CPU one by one, `--stages` subsets with an unknown name and a
padded list, all seven at once, `--for-draft` bare, refused singular
and plural, on a missing, a Latin-1, an uncited, a partly unknown and
a wholly unknown draft, a held lock, an unreadable ledger, a Ctrl+C
during embed by both stream modes and during a four-worker docling
pool; 14 of each 46 with stderr merged into stdout under
`PYTHONUNBUFFERED=1`) left the same stdout, stderr, exit codes, log
lines, project tree, ledger rows and Chroma records, without sorting
any stream, with the noise two base runs show (timestamps, the pool's
completion order and its leaked-semaphore names) and the embed
interrupt's traceback frames. S3's sync smoke, rerun from this
scratchpad, is identical after the same normalisations.
`python -m chitragupta.doctor`, `.init` and `.install` print the same
(doctor after each checkout's own path). The wheel gains one module
(1,231 to 1,232). Allowlists 46, 16, 15, 19 become 44, 16, 15, 19; the
standard-stream rule stays 3. `check_local.sh` is green.

Lessons for S5:

- A refusal printed after a run has started to print is a raise like
  any other: the events already left, and the core writes the log
  record the old `say()` wrote before raising.
- A run started from a background shell inherits SIGINT ignored; a
  harness that interrupts a command with no handler of its own (embed,
  unlike the parse pools) must restore `SIG_DFL` in the child.
- `discover` has no long-running part; its three print modules are C,
  so S5 is S1's pattern (a payload and `render_text`), with
  `discover`'s `note` built into the payload and kept off its JSON by
  `NOT_YET_PRINTED` until J (F Q2).
- The harnesses are in the scratchpad's `s4/`: `cap.sh` (`helps.py`
  with the 20 enrich invocations), `smoke/sample4.py` (scratch drafts,
  hidden parse outputs with a slow fake `pdftotext` for the embed
  interrupt, `strict.py`, `compare.py`), `smoke3/` (S3's sync smoke),
  `trace/` (`TARGETS` on `cli.enrich`) and `idmap.py`.

### S5, discover (7.3.28)

Landed in five commits: `corpus discover` split, the docs pointed at its
cli module, the bump, a review pass (one comment), and this outcome.
`build_discover` and `discover_verdict` sit in
`core/corpus/discover/__init__.py` with one payload `TypedDict` per view
(`DiscoverPayload` is their union); `_views.py` and `_export.py` raise
where they printed. `cli/corpus/discover.py` holds the parser (moved
verbatim), `main` and `render_text`, and the dispatcher's `VERBS` points
at it. `corpus discover` is in `VERDICTS` and out of `NOT_YET_SPLIT`.
Differences from the plan, each the smallest change that worked:

- **The note and the view leave as events**, `discover_note` and
  `discover_shown`, emitted where they printed; S1's pattern alone
  (print the payload after the build) would have moved lines. A `note:`
  line precedes stderr output inside the build: the spelling announce
  `retrieval_added` still prints (S7's), the `No topic matched` refusal
  of the search view and of `--why`/`--path`/`--compare`, and the bad
  `--hops` refusal. And `--out` writes after the view, so a failure in
  the snippets still follows it. `cli/` prints a note on stdout unless
  `--json`, prints the view (text, or JSON without the
  `NOT_YET_PRINTED` keys) when it arrives, and forwards any other event
  to the caller's sink, which is the dispatcher's, as before. `render_text`
  renders the view alone; the note's text is printed from its event.
- **A `view` discriminator** opens every payload, as `corpus ledger`'s
  does: one command, eleven shapes. It is in `NOT_YET_PRINTED` with
  `out_error`; the topic view's `note` is kept off separately, since the
  search view's `note` was already printed. J has to decide whether
  `view` is printed or stays internal; A2 lists only `note`.
- **Only the topic view's payload gains `note`**, as A2 says. The hops,
  `--why`, `--path` and `--compare` views print notes too (the hops view
  the resolution's, the others each part once); those reach the terminal
  as events and are in no payload. J may add them.
- **`--out`'s failure is `out_error`**, with `discover_verdict` 1, as F's
  risk list says; the `--html`/`--app` write failures are a new
  `ExportFailed(Refusal)` in `_export.py` (1, 422), so that `cli/` catches
  exactly discover's own refusals: `NotFound` (`MissingArtefact`, no
  match, a paper in no topic, no hierarchy, partition or path matrices),
  `UsageRefused` (2, or 1 for `--origins`, the same topic twice and fewer
  than two distinct) and `ExportFailed`. No other `NotFound` or
  `UsageRefused` is raised anywhere `build_discover` reaches.
  `tests/core/test_refusals.py` pins the new class.
- **The renderers stay in the core.** `_render.render_*`,
  `_absence.render`, `_groups.render_groups`, `_hops.render_hops`,
  `_clusters.render_clusters`, `_paths.render_path` and
  `_compare.render_compare` are pure functions of their data, and
  `render_text` calls them, as B9 allows; moving them would touch seven
  modules the slice does not list.
- **The builder takes the phrase as its words**, not joined: the own-view
  checks read `phrase` as a list, and `""` as a word is truthy there.
- **Tests: 13 files, not one.** `test_discover` was the only file on
  the tests allowlist, but twelve more `tests/core/` files drove the
  core `main`. Every test that calls `main` (110 IDs) moved to
  `tests/cli/corpus/` with its class and name, into a file of the same
  name (`test_discover_path_cli.py` whole, by `git mv`); the helpers stay
  where they were and the cli files import them, as `tests/cli/review/`
  does. `test_optional_tiers`' `topics` fixture, `PHRASE` and `_place`
  moved with the tests that alone use them. New: builder, verdict,
  refusal and event tests in the core; render purity and "the text is
  what `main` prints" for each of the eleven views, the JSON's kept-off
  keys and the sink's forwarding in `tests/cli/corpus/test_discover.py`.
- **`--help` loads one module more**: `corpus discover --help`, by both
  forms, loads `cli.corpus.discover`; every other import set is
  unchanged.

Kept as before: a malformed `seed_topics.toml` or `keywords.toml`
(`SeedTopicsError`) and a missing ledger in the paper-search fallback
(`NoLedger`) are tracebacks, whose frames now pass through
`cli/corpus/discover.py` and `build_discover`; an exception while the
`--out` snippets are chosen still follows the printed view. No output
changed.

Proof, on aa44eba35 and 2c0e1b81f: 11,479 test IDs before and 11,526
after; 110 removed, all moves to `tests/cli/corpus/` with their class
and name, and 47 new. 11,470 passed and 9 skipped before, 11,517 and 9
after, 100% line and branch on both; for `-m "not slow"` with
`coveragerc-windows.toml`, 11,065 and 11,112, 100% on both. The parser
dump (149 paths) is byte-identical. The 908 invocations plus 64 new ones
(`corpus discover` by both forms with no topic artefacts: every view
flag, `--json`, the exports and `--out`, `--origins` bad, empty and
valid, and argparse's usage errors) are byte-identical from one checkout
path except the `version` field and `--version` (96), and from one
install of each wheel except the six `--version` forms. C5: the suite's
116 base calls of discover's `main`, keyed by mapped node ID, are
identical; 17 head calls come from new tests. On copies of the sample
project, 105 commands by each form from a checkout and a wheel (before
and after a sync; every view as text and `--json`; every refusal; the
exports to a writable and an unwritable path; `--out` written and
failing; `--k`; with `sentence_transformers` shadowed so the
degradation notes print, with spelling correction on so a note, the
announce and the view interleave; 22 of each 105 with stderr merged
into stdout under `PYTHONUNBUFFERED=1`) left byte-identical stdout,
stderr and exit codes, without sorting any stream, and the same 44
written files (the page, the app, the overviews), with the noise two
base runs show (`retrieval_index.json`'s stat keys, sync's
timestamps). `python -m chitragupta.doctor`, `.install` and `.init`
print the same. The wheel gains one module (1,232 to 1,233). Allowlists
44, 16, 15, 19 become 41, 15, 14, 18; the standard-stream rule stays 3.
`check_local.sh` is green.

Lessons for S6:

- A note printed before stderr output inside the build, or a view
  printed before more work, leaves as a typed event where it printed;
  the payload still carries it if A2 says the JSON gains it.
- Catch only the refusals the command itself raises: an `except
  Refusal` in `cli/` would turn a nested `NoLedger` or `SeedTopicsError`
  traceback into a line. A write failure that needs its own class gets
  one, pinned in `test_refusals`.
- Grep `tests/core/` for every caller of the command's `main`, not only
  the allowlisted file: each one moves to `tests/cli/`.
- The harnesses are in the scratchpad's `s5/`: `cap.sh` (`helps.py`
  with the 64 discover invocations), `smoke/sample5.py` (a shadowed
  `sentence_transformers` and an `ENV` step; `extra` runs the spelling
  interleave; `strict.py`, `files_cmp.py`), `trace/` (`TARGETS` on both
  discover modules) and `idmap.py`.

### S6, small draft verbs (7.3.29)

Landed in seven commits: the runner's `catch` and `not_yet_printed`,
the seven commands split, the docs pointed at their cli modules, the
bump, a review pass (fixture citekeys), a format fix, and this outcome.
`build_gate` and `gate_verdict` sit in `core/draft/citation_gate.py`,
`build_references` in `references.py`, `build_evidence` in
`core/evidence_appendix.py`, `build_style` in `style_check.py`,
`build_tldr_write` and `build_tldr_show` in `tldr.py`, and
`build_figures` in `draft_figures.py`; `cli/draft/gate.py`,
`references.py`, `evidence.py`, `style.py`, `tldr.py` (with `BUILDS`
and `RENDERS` keyed `write`/`show`) and `figures.py` hold the parsers,
`main` and the text, and the dispatcher's `VERBS` points at them.
`draft gate` is in `VERDICTS`; the seven leaves are out of
`NOT_YET_SPLIT`. Differences from the plan, each the smallest change
that worked:

- **`citation_gate_report` stays in the core**, as a pure formatter,
  `format_file(GateFile) -> str`, not a `cli/` renderer: the render
  pre-gate (`render_output/_gate.py`) needs the same words as a
  refusal message, and B9 keeps a helper both use in the core. That
  pre-gate now formats instead of redirecting stdout, so it leaves the
  standard-stream rule here (3 to 2), not in S9. `cli/draft/unit.py`
  writes the same text through the formatter.
- **Each file's gate result leaves as a typed event** (`gate_checked`,
  carrying the `GateFile`) as it is checked; `cli/draft/gate.py` writes
  it on stdout when it arrives and hands every other event to
  `render_event`. So `gate good.md missing.md` still prints the first
  file's line before #1302's traceback. `render_text` joins the files
  of the payload; it is what `main` prints, which a test checks.
- **The gate's parse stays hand-written in `cli/`**: no argument prints
  `USAGE` on stderr and exits 2 from `main`, as argparse would, rather
  than raising `UsageRefused` (B2 listed it). The unreadable ledger is
  `StaleLedger` or `UnreadableLedger` with `exit_code = 3` set (an
  `sqlite3.Error` is wrapped as `UnreadableLedger`), printed after the
  "could not read the ledger" prefix; no ledger stays a payload
  `problem` and a note, never a refusal. `cli/draft/gate.py` imports
  only the standard library and the stdlib-only core.
- **`_format_arg` stays in `cli/draft/render.py`**: it raises
  `argparse.ArgumentTypeError`, whose message argparse prints verbatim,
  so moving it to the core would add a "core imports argparse" entry or
  change the message. Evidence's parser moved to `cli/`, which imports
  it from `render.py`, so nothing in the core reaches `cli/` any more.
- **`cli/_run.run` gained `catch` and `not_yet_printed`**, so each
  command catches only its own refusals (references: `NotFound`,
  `OutsideContentDir`, `NoLedger`; evidence: `NotFound`,
  `OutsideContentDir`, render's `MissingBinary`, the new
  `PandocFailed`; style: `UsageRefused`; tldr: `TldrError`; figures:
  `NotFound`, `FigureIndexError`) and tldr keeps a field off `--json`.
- **Built-in exceptions become refusals at the builder's `except`,
  keeping their text**: a `KeyError` becomes `NotFound(str(exc))` for
  references and figures (the quotes `[error] {exc}` printed stay) and
  `NotFound(exc.args[0])` for evidence (which printed the bare
  message); style's `ValueError` is `UsageRefused(str(exc))`, exit 2;
  evidence's `CalledProcessError` is `PandocFailed("pandoc failed:
  ...")`, a new `Refusal` pinned in `test_refusals`.
- **`tldr show`'s payload carries `requested`**, the citekey asked for,
  kept off `--json` by `NOT_YET_PRINTED`: the text named the argument,
  not the stored sidecar's `citekey`, and the two differ for a
  hand-edited sidecar or a case-folding filesystem. J decides whether it
  prints. `tldr write` reads stdin in `cli/` before the builder opens
  the ledger, as before.
- **`draft figures` writes its text as it renders**
  (`sys.stdout.writelines` over a generator `render_text` joins), so an
  index record with no `cite` still leaves the lines before it, then
  the `KeyError` traceback, as the prints did.
- **Notes as events**: the acronym note, the two liveness warnings, the
  gate's empty-ledger `WARNING` and evidence's private-use note. Each
  CLI path already has a sink; `doctor`, `init` and `install` reach
  none of them. Two core tests that called retrieve and dossier `main`
  directly now wrap them in `notices()`, the dispatcher's sink.
- **`--help` loads six modules more** for `draft` and `figure` (the six
  new cli modules, through the dispatcher), and one fewer for `review`
  (`style_report`) and `enrich` (`citation_gate_report`).
- **Tests**: every test that drove these commands' `main` (70 IDs)
  moved to `tests/cli/` with its class and name, into files of the same
  name (`tests/cli/draft/test_citation_gate.py`, `test_references.py`,
  `test_style_check.py`, `test_tldr.py`, `test_draft_figures.py`,
  `tests/cli/test_evidence_appendix.py`,
  `tests/cli/corpus/test_ledger_readers.py`); the workflow tests that
  used the gate's exit code call `gated()` (the builder and verdict),
  in `tests/conftest.py` with `survey_draft`, `figured_paper` and
  `hot_ledger`. `test_draft_entrypoint`'s backing-module parameters
  renamed (8 IDs).

Kept as before, each a traceback whose frames now pass through the cli
module and the builder: the gate, references and evidence on a missing
file (`FileNotFoundError`, #1302's case for the gate; G changes only
the gate's), the gate on a directory (`IsADirectoryError`), and
`figures` on an index record with no `cite` (`KeyError`, after the lines
before it). No `Refusal` escapes as a traceback in any test or harness
run. No output changed.

Proof, on b9bb23ea4 and fe4a7a0b5 (the later commits touch tests and
this plan): 11,526 test IDs before and 11,588 after; 78 removed, 70
moves to `tests/cli/` with their class and name and eight parameter
renames, and 62 new. 11,517 passed and 9 skipped before, 11,579 and 9
after, 100% line and branch on both; for `-m "not slow"` with
`coveragerc-windows.toml`, 11,112 and 11,174, 100% on both. The parser
dump (149 paths) is byte-identical. The 972 invocations plus 114 new
ones (the seven commands by both forms with no ledger: each mode,
`--json`, the refusals, usage errors, the gate on one and four drafts,
outside `content/`, on a missing file, a directory and `-h`, `tldr
write` from stdin) are, from one checkout path, byte-identical but for
the version string (96) and 12 that differ only in traceback frames
(the missing files and the directory); from one install of each wheel,
all but the six `--version` forms and 38 traceback-frame-only
differences (the wheel's root holds no drafts). The gate under
`/usr/bin/python3 -S` with an empty environment prints the same on
seven cases, frames aside. C5: the suite's 88 base calls of the seven
commands against 89 head calls: 70 keys identical, 16 base keys from
the workflow tests that now call the builder, 19 head keys from new
tests. On copies of the sample project, 114 commands by each form from
a checkout and a wheel, three runs each (before and after a sync; the
gate passing, failing, on the probe key, outside `content/`, on missing
files, with a harness configured and as the hook; references and
evidence including `--format tex` and `pdf`; style with a malformed
acronym file, a broken `style_exceptions.toml` and no `vale`; tldr
write, show, stale and refused; figures with no index, an empty, a
good, a malformed and an escaping index; an unreadable and a stale
ledger; 15 of each 114 with stderr merged under `PYTHONUNBUFFERED=1`)
left identical stdout, stderr and exit codes without sorting any
stream, after collapsing traceback frames, and the same 17 written
files; two base runs agree. `python -m chitragupta.doctor`, `.install`
and `.init --bogus` print the same. The wheel gains six modules (1,233
to 1,239). Allowlists 41, 15, 14, 18 become 32, 15, 9, 17; the
standard-stream rule 3 becomes 2. `check_local.sh` is green.

Lessons for G and S7:

- G changes one thing: `build_gate` checks every argument exists before
  `gate_liveness.observe` and the ledger read, and raises a refusal
  (exit 2, `gate: no such file: <path>` per path) that
  `cli/draft/gate.py` adds to its `except` and `REFUSALS`. Each file's
  result leaves as an event, so the check must run before the loop for
  nothing to print before the refusal;
  `TestMain::test_a_missing_file_leaves_the_lines_before_it_and_raises`
  and `TestBuildGate::test_a_missing_file_raises_after_the_files_before_it`
  pin today's behaviour and are the tests G rewrites. References and
  evidence on a missing file stay tracebacks after G.
- `cli/_run.run(..., catch=...)` is the way to catch only a command's
  own refusals; `not_yet_printed` keeps added keys off `--json` for any
  split command using the runner.
- The acronym note is an event now, so S7's `retrieve` tests that call
  `cli/draft/retrieve.py`'s `main` directly see it only under a sink;
  `test_retrieval_expansion` wraps them in `notices()` until S7 splits
  `retrieve`.
- `tests/core/corpus/test_ledger_readers.py` keeps its dispatcher
  calls (`draft.main(["tldr", ...])` and `["gate", ...]`); S7 takes the
  file off the tests allowlist.
- The harnesses are in the scratchpad's `s6/`: `cap.sh` (`helps.py`
  with the 114 invocations, `cmp_help.py`, `tbcmp.py` for
  traceback-frame-only differences), `smoke/sample6.py` (`STDIN`,
  `APPEND`, `RM`, `NOPATH`, `BREAK`, `STALE` steps; `strict.py`,
  `files_cmp.py`), `trace/` (`TARGETS` on the seven commands' core and
  cli modules; `Tee.writelines`, which figures needs) and `idmap.py`.

### G, #1302 (7.3.30)

Landed in eight commits: the fix with its tests, the hook, the docs,
the bump, a comment cut, an in-process hook test, a format fix and this
outcome.
`build_gate` now calls `_require_files(paths)` first, before
`gate_liveness.observe` and the ledger read. A path that does not exist
raises `NotFound`, reused with `exit_code=2` per instance (no new
class, so `test_refusals` is unchanged), whose message is one
`gate: no such file: <path>` line per missing path, in argument order,
each path as given. `cli/draft/gate.py` adds `NotFound` to its `except`
and to `REFUSALS` (no prefix, stderr). Nothing prints on stdout and no
file is checked. Choices the plan left open:

- **A missing path outside `content/` is refused as missing**, exit 2,
  not reported as an outside-`content/` `FAIL` with exit 1 as before.
  The existence check runs on every argument before anything else, as
  Q7 decided, so one rule covers both. An existing path outside
  `content/` is still a per-document `FAIL`, exit 1, unchanged.
- **A missing path wins over an unreadable or stale ledger**: exit 2,
  not 3, since the ledger is never opened.
- **`NotFound` with exit 2, not `UsageRefused`**: the webapp's answer
  for a draft that is not there is 404, not 400; the exit code is the
  CLI's (Q7: argparse's 2 for a path that names no file).
- **The citation-gate hook did not treat 2 as "not a verdict"**, which
  the plan assumed: any exit but 0 and 3 reached "Citation gate
  FAILED ... Fix the offending citekey(s)". It now blocks exit 2 as
  `GATE_REFUSED_ITS_ARGUMENTS`, with the gate's own line, without
  running the import probe; `docs/HOOKS.md` says so. The case is
  reachable: an `apply_patch` that moves a draft (`Update File: a.md`,
  `Move to: b.md`) hands the hook the old path too, which no longer
  exists. The hook still blocks that write, as it did before with a
  traceback; whether it should skip a moved-from path is a separate
  issue. The session-start hook already reports any non-zero exit
  without the fabricated key as "could not run its self-test", so it
  is unchanged.
- **The `--help` text is unchanged** ("2 = bad usage" already covers
  it); `docs/CLI.md`'s exit-code block and a paragraph after it carry
  the case.
- Two ledger-refusal tests in `tests/core/draft/test_citation_gate.py`
  gated `"draft.md"`, a path that never existed; they now write the
  draft first, keeping what they test.

Proof, on ca0989a25 against 83c8d6c45: 11,588 test IDs before and
11,596 after (the two named tests rewritten as ten). 11,579 passed and
9 skipped before, 11,587 and 9 after, 100% line and branch on both;
for `-m "not slow"` with `coveragerc-windows.toml`, 11,174 and 11,182,
100% on both. The nine new or rewritten gate tests and the in-process
hook test were red before the fix. Eighteen gate cases by `python -m
chitragupta.draft gate` and by `python -m chitragupta draft gate` on a
synced copy of the sample project, and eleven under `/usr/bin/python3
-S` with an empty environment: passing, the probe key, outside
`content/`, no arguments, `--help`, `-h` first, an unreadable and a
stale ledger are byte-identical; the gate on a directory differs only
in traceback line numbers; every case with a missing path changed, and
only those. S6's sample-project harness (`smoke/sample6.py`, copied to
the scratchpad's `g/` with 12 gate invocations added), from a checkout
and a wheel by both forms, two base runs and one head run: of 126
commands, exactly the 16 gate invocations naming a missing path differ
(exit 1 or 3 becomes 2, the traceback or the ledger refusal becomes the
one-line refusal, and the lines before it on stdout are gone);
`references`, `evidence` and `style` on a missing file are unchanged,
as are the 17 written files. `check_local.sh` is green and `uv lock
--check` passes.

Lessons for S7:

- A refusal raised before the per-file loop is the only way a
  streaming builder can refuse with nothing on stdout; check inputs
  before the first event.
- "The hooks already treat exit N as not a verdict" needs a test that
  runs the hook on exit N; here it was false for the citation-gate
  hook, and only a hook test showed it.
- References and evidence on a missing file are still tracebacks; a
  later slice can reuse this shape (`NotFound`, one line per path).

### topics refusal (7.3.31)

Landed in four commits: the fix with its tests, the docs, the bump and
this outcome. `cli/corpus/topics.py`'s `main` now ends in
`cli/_run.run(..., catch=(SeedTopicsError,))`, importing the runner
after parsing as `corpus ledger` does, so `--help` loads nothing new.
A `topic_seeds.json` that is not valid JSON prints the refusal's
message, `<path> is not valid JSON: <reason>`, as one stderr line, with
nothing on stdout, and exits **1**: `SeedTopicsError` keeps `Refusal`'s
class default, which is the code the traceback already exited with and
the code `docs/CLI.md` lists for topics' other failures, so no script
reading the exit code sees a change. `docs/CLI.md` gains the case. Only
`SeedTopicsError` is caught; a test pins that any other `Refusal` still
escapes. `load_report` raises it only for a JSON decode error, so the
shapes tested are a truncated, an empty and a non-JSON file. The other
callers are unchanged: `enrich`'s seed-topics stage and `corpus
discover` call `load`, the converge stage calls `load_report`, each
directly, and the webapp imports none of them. A report whose top
level is valid JSON but not an object, and one that is not UTF-8, were
tracebacks too; `load_report` now raises `SeedTopicsError` for both,
so they take the same one line.

Proof, on the branch against 2cd970184: 11,592 passed and 9 skipped
(11,587 at G, plus the five new tests), 100% line and branch; for
`-m "not slow"` with `coveragerc-windows.toml`, 11,187 and 9, 100%. The
four new malformed-report tests were red before the fix. A new harness
(`sample_topics.py` and `runall.sh` in the scratchpad's `topics/`,
after S1's) runs 27 `corpus topics` invocations on a copy of the sample
project, from a checkout and a wheel, by `python -m chitragupta.corpus`
and by the console form: the report, `--topic` known, unknown, padded and
empty, `--help`, then no report, `{}`, no topics and the three
malformed files, each bare and with two `--topic` values. Two base runs
are identical. Against them the head run differs in exactly the nine
malformed invocations per root and form, and only on stderr (a 32- to
36-line traceback becomes its last line's message); stdout stays empty
and the exit code stays 1. `check_local.sh` is green and `uv lock
--check` passes.

### S7, retrieve (7.3.32)

Landed in five commits: the split with its tests, the docs, the bump, a
review pass (fixture encodings) and this outcome. `build_retrieve_search`
and `build_retrieve_evidence` sit in a new `core/draft/retrieve.py`, with
`evidence()`, `EVIDENCE_CHARS` and `EVIDENCE_WINDOWS` moved there from
`cli/draft/retrieve.py`; the cli module keeps the parser, `main`, `BUILDS`
and `RENDERS` keyed `search`/`evidence`, and absorbs
`_retrieve_passages.py`, which is gone. The lazy `main` in `retrieval.py`
is gone. Both leaves are out of `NOT_YET_SPLIT`. Differences from the
plan, each the smallest change that worked:

- **No verdict, so `VERDICTS` and its pin are unchanged.** Every non-zero
  exit of `retrieve` is a refusal; `main` ends in `exit_code(...)`, which
  returns 0 with no row.
- **What was shown leaves as a `retrieve_shown` event before `--log`
  writes**, carrying the payload with `logged` and `log_error` unset;
  `cli/` writes it when it arrives, and the log line (`Logged to` on
  stdout, `[not logged]` on stderr) after the build returns. So a log
  write that raises, or a broken pipe while printing, behaves as before:
  the results first, and no row for results that were never shown. The
  stdout text is written line by line, as the prints were.
- **`_MISSING_PARSED` is returned.** `retrieval_cache._load_index` returns
  `(index, missing_parsed)`; a new `retrieval.rank()` returns
  `Ranking(results, missing_parsed)` and `search()` is `rank().results`,
  so its public shape is unchanged; `search_iterative` returns
  `Iterative(results, truncated, missing_parsed)` (its tests unpack three).
  `note_missing_parsed` is gone; the note's text is `cli/`'s, printed on
  stderr from the payload between the `--y-prev` cut line and the hits,
  where it printed.
- **Notes as events**: the short-terms note and `retrieval_added.announce`'s
  acronym and spelling notes. `corpus discover` also reaches `announce`;
  its cli module forwards the note to the dispatcher's sink, so the three
  discover tests that call its `main` directly now wrap it in `notices()`.
- **Refusals.** `collection_filter.resolve(collection)` replaces
  `resolve_args` and `REFUSED`, raising `UsageRefused` (2) with
  `refusal()`'s lines, as `ledger_view` already did. `--y-prev` with
  `--unit passage` is a new `YPrevRefused(UsageRefused)` whose class sets
  exit 1, since its one site exits 1 and it alone takes the `[error]`
  prefix; `test_refusals` pins it (1, 400). An unknown or unparsed
  citekey is `NotFound(str(KeyError))`, keeping the quotes `[error] {exc}`
  printed. `main` catches only `NoLedger`, `UsageRefused` and `NotFound`.
  The builder asks the ledger first, as `main` did, so the bare `NoLedger`
  line is unchanged; a `NoLedger` raised by a later read in the same
  build, reachable only if the ledger disappears mid-call, now prints bare
  rather than through the dispatcher's `[error]`.
- **`--help` loads one module more** for `draft` and `figure`
  (`core.draft.retrieve`; `_retrieve_passages` was lazy). The third-party
  set and the gate's bare-interpreter test are unchanged.
- **Tests: 65 IDs moved, one replaced.** Every test that drove retrieve's
  `main` moved to `tests/cli/draft/` (`test_retrieval.py`,
  `test_retrieval_passages.py`, `test_retrieval_expansion.py`) with its
  class and name. Taking `test_ledger_readers` and `test_bib_collections`
  off the tests allowlist meant moving every cli caller in them, not only
  retrieve's: the dispatcher, `corpus ledger`, `enrich` and `review`
  tests (14) went to `tests/cli/corpus/test_ledger_readers.py`, and
  `TestTheLedgerCLI` whole with retrieve's three to
  `tests/cli/corpus/test_bib_collections.py`. The core half of
  `test_retrieval_expansion`'s consumer test keeps its
  `dossier-status-all` case with the `emitted` collector instead of
  `notices()`, which was its only cli import. The fixtures both halves use
  (`acronym_corpus`, `typo_corpus`, `spelling_on`, `vocabulary_corpus`,
  `malformed_acronyms`, `collection_corpus`, `stale_ledger`,
  `twin_patterns`, `drafts_survey`) are in `tests/conftest.py`.
  `test_retrieval_cache::test_it_leaves_the_missing_parsed_count_alone`
  tested the global and is replaced by
  `test_the_saving_load_returns_its_missing_parsed_count`. New: builder,
  event-order and refusal tests in `tests/core/draft/test_retrieve.py`;
  render purity for both modes, "stdout is what the payload renders",
  merged-stream order and the escaping refusal in
  `tests/cli/draft/test_retrieve.py`.

Kept as before: no `retrieve` case was a traceback in any test or harness
run, and none is now. No output changed.

Proof, on 2365e006f and ae2cb65d8: 11,604 test IDs before and 11,643
after; 66 removed, 65 moves to `tests/cli/` with their class and name and
one replaced, and 40 new. 11,595 passed and 9 skipped before, 11,634 and
9 after, 100% line and branch on both; for `-m "not slow"` with
`coveragerc-windows.toml`, 11,190 and 11,229, 100% on both. The parser
dump (149 paths) is byte-identical. The 1,086 invocations plus 42 new ones
(`retrieve search` and `evidence` by both forms with no ledger: every
flag, `--unit passage` with `--y-prev`, a collection, `--log` and
`--origin`, and argparse's usage errors) are byte-identical from one
checkout path but for the version string (96), and from one install of
each wheel but for the six `--version` forms. C5, with `TARGETS` on
retrieve's core and cli modules and the mains its moved tests reach: all
330 base keys (332 calls) are identical after ISO timestamps are
normalised; 31 head-only calls are 14 from new tests and 17 census help
walks attributed to a second xdist worker's module fixture. On copies of
the sample project with `cg-collections` added to two entries, 86
commands by each form from a checkout and a wheel (before and after a
sync; every flag of both modes; acronym and spelling notes; the passage
unit with and without a sidecar; `--y-prev` short, long and empty;
collections known, unknown and old-syntax; `--log` into a dossier and
outside `content/drafts/`; a missing parsed file; a malformed acronym
file; an unreadable, an empty and a stale ledger; 15 of each 86 with
stderr merged under `PYTHONUNBUFFERED=1`) left identical stdout, stderr
and exit codes without sorting any stream, and the same 17 written files
(eight `retrieval.md` logs among them) but for the index caches' stat
keys, which two base runs show too. Three merged runs without
`PYTHONUNBUFFERED` are identical as well. The wheel keeps 1,239 files
(one module in, one out). Allowlists 32, 15, 9, 17 become 29, 15, 8, 12;
the standard-stream rule stays 2. `check_local.sh` is green and `uv lock
--check` passes.

Lessons for S8a:

- A command that writes after it prints (here `--log`) emits what it
  printed as an event before the write; the payload's tail fields
  (`logged`, `log_error`) are printed from the returned payload.
- A count or flag a module kept between two calls is returned through a
  new function beside the public one (`rank` beside `search`) when the
  public return type is a contract.
- Taking a test file off the tests allowlist moves every cli caller in
  it, whatever command it drives; grep each file's imports, not only the
  slice's commands.
- A shared core function that starts emitting (`announce`) reaches other
  split commands that forward to an outer sink; their direct-`main`
  tests need `notices()`.
- The harnesses are in the scratchpad's `s7/`: `cap.sh` (`helps.py` with
  the 42 retrieve invocations), `smoke/sample7.py` (a bib with
  `cg-collections`, a passage sidecar `FILE` step, `RM` of a parsed
  file), `trace/` (`TARGETS` on retrieve and the moved tests' mains,
  ISO timestamps normalised) and `idmap.py` (`tests/core/` to
  `tests/cli/`).

### S8a, dossier reads (7.3.33)

Landed in five commits: the split with its tests, the docs, the bump, a
review pass (fixture encodings) and this outcome. `build_dossier_status`
sits in `_status.py`, `build_dossier_versions` and `build_dossier_snapshot`
in `_versions.py`, and `build_dossier_sections`, `_outline`, `_brief`,
`_check_evidence` and `_acronyms_suggest` beside the logic each calls.
`_drift_report.py` and the eight `_cmd_*` handlers are gone. The text is in
seven new `cli/draft/_dossier_*.py` modules (`_reads` holds `BUILDS`,
`RENDERS`, the refusal tables and the runner; `_status`, `_drift`,
`_sections`, `_versions` and `_evidence` the renderers; `_lines` the
`(stream, text)` writer); `cli/draft/dossier.py` re-exports `BUILDS` and
`RENDERS` and sends the eight commands there, every other one through its
`_cmd_*` as before. Status, outline and brief are in `VERDICTS`; the eight
leaves are out of `NOT_YET_SPLIT`. Differences from the plan, each the
smallest change that worked:

- **`status`'s builder computes what each mode always computed (F Q3,
  narrowed).** Text reads `status()`; `--json` and `--all` read `drift()`.
  Computing both in one mode would run reads that mode never ran (the
  draft's text and math findings under `--json`; the retrieval replay,
  with its acronym notes, under text), so `as_json` picks the computation
  and `.dossiers[0]` holds the drift dict under `--json` and the status
  entry in text. J, which prints the status fields, has to add the status
  computation to the `--json` mode and decide that cost. The payload's
  `view` (`drift`, `status`, `no_dossier`), `requested`, `ledger` and
  `dossiers_dir` stay off `--json` through `NOT_YET_PRINTED`. The
  mode-dependent exit code is in `cli/draft/_dossier_reads.py`, not
  `cli/draft/dossier.py`, which C2 left no room in: `--json` returns 0
  before the verdict is read; `TestTheExitCode` pins it.
- **`versions`' payload is an object, its `--json` the bare array (F Q4).**
  The text names the draft when there are no snapshots, so the payload is
  `{"draft_name", "versions": [...]}` and `--json` prints `versions` alone,
  byte for byte. `build_dossier_versions(as_json=...)` keeps one more
  difference: a version directory that resolves outside `content/` raised
  `ValueError` under `--json` only, and still does; text never read that
  path and still does not raise.
- **`acronyms-suggest --apply` with no `[style].acronyms` is a payload
  field, `refused`, not a refusal**, since it exits 0 on stdout
  (#1275's A1 row 18 asked #1280 to confirm). `NoUserAcronymsFile` stays a
  plain `RuntimeError`.
- **Refusals**, each in a per-command table that is also its catch tuple:
  `status` neither/both is `UsageRefused` (2, `[error]`); `snapshot`'s
  missing draft is `NotFound` (`[error]`); `sections`' missing draft, no
  headings under `--citekeys` and no dossier for `--write` are `NotFound`
  (bare), `--write` without `--citekeys` `UsageRefused(exit_code=1)`;
  `outline`'s missing file and `brief`'s missing dossier and unknown
  section are `NotFound` (bare; the unknown section's lines are one
  message), `brief` with no key or section `UsageRefused(exit_code=1)`;
  `check-evidence`'s missing dossier is `NotFound` on **stdout**.
  `DossierError` (and `VersionError` for `versions` and `snapshot`) print
  `[error]` on stderr as the dossier dispatcher did. A refusal outside a
  command's table escapes; a test pins it.
- **Output is written one `(stream, text)` pair per old `print`**, not
  through `cli/_run.run`, because `brief`, `outline` and `sections
  --citekeys` interleave stderr and stdout after the build. `render_<verb>`
  is the stdout half. `_dossier_lines.write` and the `--json` path reuse
  `cli/_run.py`'s `stream` and `printed`, made public for them,
  imported after the parse so `--help` loads nothing more.
- **`status_lines` stays in the core** as a pure formatter of `Staleness`
  (B9): the renderer rebuilds a `Staleness` from the payload's
  `fingerprint` dict and calls it, so `_draft_fingerprint` (S8b's) and its
  `TestStatusLines` are untouched. `Drift.clean` reads a new
  `_drift.is_clean`, which the `--all` renderer calls on the dicts.
  `versions_summary` returns data, rendered in `cli/`.
- **`cli/draft/dossier.py` gained `build_parser`**: the dispatch line put
  `main` at 26 statements.
- **No events were added**: none of the eight printed before a write it
  could fail (`snapshot`, `sections --write` and `acronyms-suggest
  --apply` print after writing), and the notes they reach (the acronym
  note through `drift`) were events already.
- **`--help` loads six modules more** for `draft` (seven new cli modules,
  `_drift_report` gone); the third-party set is unchanged.
- **Tests: 91 IDs moved, none replaced.** Every test that drove these
  commands' `main` (90 functions, one parametrised twice) moved to
  `tests/cli/draft/test_dossier.py`, `test_dossier_outline.py` and
  `test_dossier_versions.py` with its class and name, calling the cli
  module's `main`; three mixed tests moved whole with their S8b calls
  (`init` then `status` and `sections`; `outline --check` after
  `init --outline`; `stamp` then `status`), and
  `TestDriftCollectionScoping::test_an_unresolvable_recorded_collection_is_reported_not_clean`,
  which called `_drift_report`. The helpers both halves use
  (`dossier_draft`, `outline_draft`, `grounded`, `doubled_evidence`,
  `versioned_draft`, `seed_corpus`, `seed_ledger_citekeys`,
  `write_glossary`, `fill_dossier`, `drift_payload` and the evidence-block
  constants) are in `tests/conftest.py`; each file's `draft` fixture
  returns `dossier_draft` (or `outline_draft`). The two core workflow
  callers (`test_retrieval_expansion`'s `dossier-status-all` case and
  `test_feature_workflows`' JSON test) call `build_dossier_status`; the two
  `test_dossier_renames` tests that called `_drift_report` render through
  `render_status` (that file is on the tests allowlist until S8b). New: 41
  builder test IDs in `tests/core/draft/test_dossier_reads.py`; 46 render
  purity, stdout-is-the-payload, exit-code, merged-stream and refusal
  tests in `tests/cli/draft/test_dossier_reads.py`.

Kept as before: no case of the eight was a traceback in any test or
harness run, and none is now. No output changed.

Proof, on df144e897 and 6e1e90b25: 11,643 test IDs before and 11,730
after; 91 removed, all moved to `tests/cli/` with their class and name,
and 87 new. 11,634 passed and 9 skipped before, 11,721 and 9 after, 100%
line and branch on both; for `-m "not slow"` with
`coveragerc-windows.toml`, 11,229 and 11,316, 100% on both. The parser
dump (149 paths) is byte-identical. The 1,128 invocations plus 98 new ones
(the eight commands by both forms with no dossier and no ledger: each
mode and flag, `--json`, a draft outside `content/drafts/`, a missing
draft, a directory, neither or both of `status`'s arguments, usage
errors) are byte-identical from one checkout path but for the version
string (96), and from one install of each wheel but for the six
`--version` forms. C5, with `TARGETS` on `cli/draft/dossier.py`'s `main`
(which the core's lazy `main` and the dispatcher reach): 136 base calls
against 163 head calls; 132 keys identical, two base keys from the core
tests that now call the builder, 29 head keys from new tests, and one
key differing in `export`'s archive size (4.0 or 4.1 KiB), which twelve
base runs of that one test show 10 to 2. On copies of the sample project,
139 commands by each form from a checkout and a wheel (before and after a
sync; every read on four drafts, a `.tex` draft and a draft with no
dossier; an outline, a malformed outline and a duplicated evidence block
with a repeated `claim:`; snapshots named, duplicate, all digits, no
letters and non-ASCII; `versions` after a `mark-revision` and on a corrupt
manifest; `sections --citekeys --write` with and without a dossier;
`stamp` then a hand edit; `acronyms-suggest --apply` twice; a malformed
acronym file; an unreadable and a stale ledger; 13 of each 139 with
stderr merged under `PYTHONUNBUFFERED=1`) left identical stdout, stderr
and exit codes without sorting any stream, and the same 13 written files
(snapshot `taken_at` normalised), with two base runs agreeing. The wheel
gains six files (1,239 to 1,245). Allowlists 29, 15, 8, 12 become 21, 9,
8, 12; the standard-stream rule stays 2. `check_local.sh` is green and
`uv lock --check` passes.

Lessons for S8b:

- What `tests/core/draft/test_dossier.py` still drives through `main`,
  and S8b moves: `TestInit::test_digest_is_a_genre_init_records`;
  `TestCli::test_list_with_nothing_to_list`,
  `test_export_then_restore_round_trip`,
  `test_export_with_nothing_to_export_exits_nonzero`,
  `test_restore_of_a_missing_archive_exits_nonzero`,
  `test_init_on_a_draft_outside_drafts_reports_the_rule`;
  `TestRevisionMarker::test_cli_mark_revision_writes_a_row`;
  `TestInitCLI` (4); `TestListCLIOutput` (1); `TestRestoreCLIOutput` (4);
  `TestPruneCli` (5); `TestStampCLI::test_missing_dossier_is_refused_not_crashed`
  and `test_a_missing_draft_is_reported_distinctly_from_a_missing_dossier`.
  That is 23 tests and 26 calls. Beyond it: `test_dossier_paper` (`init`),
  `test_style_check`'s two `set-language` calls, and
  `test_dossier_renames` (`apply-renames`, and the two `render_status`
  calls this slice added), whose allowlist entry S8b removes.
- Add S8b's leaves to `_dossier_reads.BUILDS` (or a sibling table) so the
  dispatch line in `dossier.py` disappears with the last `_cmd_*`; then
  the lazy `main` in `dossier/__init__.py` and the dispatcher's
  `except (DossierError, VersionError)` go too.
- `stamp` and `prune` print refusals on stdout; give them a stdout style
  in their table, as `check-evidence` has.
- `mark-revision` prints `[warning]` for an unreadable snapshot from the
  core (`test_a_corrupt_snapshot_warns_but_still_marks_the_revision`):
  that one becomes an event before the write.
- The harnesses are in the scratchpad's `s8a/`: `cap.sh` (`helps.py` with
  the 98 dossier invocations), `smoke/sample8a.py` (dossier `READS`,
  `APPEND` of a duplicated block, a corrupt manifest via `FILE`),
  `trace/` (`TARGETS` on the dossier cli `main`, ISO timestamps
  normalised) and `idmap.py`.

### S8b, dossier writes (7.3.34)

Landed in five commits: the split with its tests, the docs, the bump, a
review pass (fixture encodings) and this outcome. `build_dossier_init`
sits in `_create.py`, `build_dossier_mark_revision` in `_retrieval.py`,
`build_dossier_apply_renames` in `_renames.py`, `build_dossier_stamp` in
`_draft_fingerprint.py`, `build_dossier_prune` in `_prune.py`,
`build_dossier_set_language` in `_language.py`, `build_dossier_list` in
the package's `__init__.py`, and `build_dossier_export` and
`build_dossier_restore` in `_archive.py`. The nine `_cmd_*` handlers, the
lazy `main` in `dossier/__init__.py` and the dispatcher's `except
(DossierError, VersionError)` are gone; `cli/draft/dossier.py` holds the
parser and a one-line `main`. Apply-renames and prune are in `VERDICTS`;
the nine leaves are out of `NOT_YET_SPLIT`, so every `draft dossier` leaf
is split. Differences from the plan, each the smallest change that
worked:

- **One runner for all seventeen subcommands, `cli/draft/_dossier_run.py`**,
  replacing S8a's `run_read`. The writes' tables are in a sibling of
  `_dossier_reads.py`, `_dossier_writes.py` (`BUILDS`, `RENDERS`, `LINES`,
  `ARGS`, `REFUSALS`, `NOT_YET_PRINTED`); the runner merges `BUILDS` and
  `RENDERS` for the census and looks up a command's group for the rest.
  S8a's `_ARGS` and `_LINES` became `ARGS` and `LINES`, since another
  module now reads them (two lines of `test_dossier_reads` follow). The
  text is in `_dossier_scope.py` (init, mark-revision, stamp,
  set-language), `_dossier_archive.py` (list, export, restore) and
  `_dossier_citekeys.py` (apply-renames, prune), one `(stream, text)`
  pair per old `print`, since apply-renames interleaves its `[refused]`
  lines on stderr with stdout.
- **Refusals**, each in its command's table and catch tuple: `stamp`'s
  missing draft and missing dossier and `prune`'s missing draft are
  `NotFound` on **stdout**; `restore`'s missing archive is `NotFound`,
  bare on stderr; a `TarError` from `restore` becomes
  `DossierError(str(exc))`, which prints the `[error] {exc}` it always
  did. `set-language`'s `ValueError` (a bad tag, or a `scope.md` that is
  not UTF-8) is a plain `Refusal` (#1275's `refused 1`) and its
  `FileNotFoundError` a `NotFound`; its table maps `Refusal` to two
  spaces on stderr and `DossierError` to `[error]`, which the MRO lookup
  picks first, so it catches every refusal it can raise and no other.
  `DossierError` everywhere else prints `[error]` on stderr as the
  dispatcher did; `list` catches nothing. `VersionError` was not
  reachable from any of the nine (mark-revision catches it), so no table
  names it.
- **`mark-revision`'s `[warning]` for an unreadable snapshot is a note
  event**, emitted before the marker row is written; under a merged
  stream it still precedes the stdout line.
  `test_a_corrupt_snapshot_warns_but_still_marks_the_revision` collects
  it with `emitted` instead of `capsys`.
- **Payloads.** `apply-renames` carries `draft`, the argument as given,
  which the quote re-check line names; `NOT_YET_PRINTED` keeps it off
  `--json`, which stays `{"applied", "refused"}` byte for byte. It is
  the slice's only added field. `prune`'s `results` is the citekey ->
  outcome map, with `REMOVED` and `WOULD_REMOVE` as named constants the
  builder and the verdict share. `export` carries `archive`, `count` and
  `size` (bytes); `restore` carries every new and overwritten path
  relative to the project, where the text printed only the first ten
  overwritten. `init` reads `known_citekeys()` after writing whether or
  not it created anything (the handler read it only when it had); the
  extra read changes no output. `list` carries `dossiers_dir` (the empty
  message's absolute path) and `relpath` (the count line's).
- **Tests: 33 IDs moved, none replaced.** The 23 tests and 26 calls S8a
  listed, `test_dossier_paper`'s `init` test, `test_style_check`'s two
  `set-language` tests, and seven from `test_dossier_renames` (its four
  `TestCli` tests, the partial-apply CLI test and the two `render_status`
  tests S8a added), each to the file of the same name under
  `tests/cli/draft/` with its class and name, merged into the existing
  class where one of that name was already there. `prune_fixture`,
  `PRUNE_EVIDENCE`, `paper_draft`, `renames_draft` and `seed_renames` are
  in `tests/conftest.py`. New: 28 builder IDs in
  `tests/core/draft/test_dossier_writes.py`; 36 render purity,
  stdout-is-the-payload, JSON, exit-code, merged-stream and refusal IDs in
  `tests/cli/draft/test_dossier_writes.py`.
- **`--help` loads five modules more** for `draft` and `figure` (the five
  new cli modules); the third-party set is unchanged.

Kept as before: `apply-renames` on a draft with no dossier directory,
when a rename applies, rewrites the draft and then raises
`FileNotFoundError` writing `revisions.md` (a traceback, base and head,
frames aside); this is a bug for its own issue, not this slice's. No
`Refusal` escapes as a traceback in any test or harness run. No output
changed.

Proof, on 3a770b04e and fc4e05eaa (the later commits touch tests and this
plan): 11,730 test IDs before and 11,794 after; 33 removed, all moved to
`tests/cli/` with their class and name, and 64 new. 11,721 passed and 9
skipped before, 11,785 and 9 after, 100% line and branch on both; for
`-m "not slow"` with `coveragerc-windows.toml`, 11,316 and 11,380, 100% on
both. The parser dump (149 paths) is byte-identical. The 1,226
invocations plus 94 new ones (the nine commands by both forms in each
root with no ledger: `init` new, complete, with `--outline`, as a
research paper and outside `content/drafts/`; `list` empty and with an
orphan; `mark-revision` with and without labels and on a missing draft;
`stamp`, `prune` and `set-language` on a draft, a missing draft, a draft
with no dossier and one outside; `apply-renames` without a ledger and
with `--json`; `export` to `/dev/null`, to a file, with names, with
`--with-rendered` and with nothing to export; `restore` dry, forced, of
a missing archive and of a file that is not one; usage errors) are
byte-identical from one checkout path but for the version string (96),
and from one install of each wheel but for the six `--version` forms.
C5, with `TARGETS` on `cli/draft/dossier.py`'s `main` only (head's module
also binds the runner's `run`, which the base's did not): 163 base calls
against 192 head calls; 160 keys identical, 30 head keys from new tests,
one base key from a census help walk attributed to another xdist
worker, and one key differing in `export`'s archive size (4.0 or 4.1
KiB), S8a's known flake. On copies of the sample project, 95 commands by
each form from a checkout and a wheel (before and after a sync; every
write on the survey, a chapter, the `.tex` chapter, a probe draft, a
draft with no dossier, a missing draft and `notes.md`; a corrupt
snapshot manifest; an orphaned evidence block pruned dry, by name and
with `--apply`; `scope.md` with no language line, with no genre line and
not UTF-8; renames recorded between two of the sample's own citekeys,
one applied with a changed PDF and a cycle refused, alone and together;
seven archives exported, with and without names, `--with-rendered` and
the default name; restores dry, forced, of a missing file, a directory, a
non-tarball, a member escaping the root, a symlink member, a foreign
root and an archive of new files only; an unreadable and a stale
ledger; 12 of each 95 with stderr merged under `PYTHONUNBUFFERED=1`) left
identical stdout, stderr and exit codes without sorting any stream, after
normalising the archive size line's KiB (two base runs differ there,
the member mtimes being each run's), and the same 109 written files,
the seven archives compared member by member (name, type, mode, size,
bytes); two base runs agree. The wheel gains five files (1,245 to
1,250). Allowlists 21, 9, 8, 12 become 13, 3, 7, 11; the standard-stream
rule stays 2. `check_local.sh` is green and `uv lock --check` passes.

Lessons for S9:

- A dispatcher whose subcommands split across slices ends with one
  runner over per-group tables; a test that monkeypatches a group's
  `ARGS` still reaches the runner, since it looks the group up per call.
- A refusal that a handler printed for a broad built-in (`ValueError`
  here, which also covers a decode error) converts at the builder's own
  `except` with the same text; check what else that built-in covers
  before narrowing it.
- The trace plugin wraps every `ENTRIES` name a target module binds; a
  cli module that imports a runner under a traced name needs `ENTRIES`
  narrowed, or the head records each call twice.
- An archive is compared by member, not by its gzip bytes: member mtimes
  are each run's, and the printed KiB can move by 0.1 between two base
  runs.
- The harnesses are in the scratchpad's `s8b/`: `cap.sh` (`helps.py` with
  the 94 dossier write invocations), `smoke/sample8b.py` (`SUB` and `SQL`
  steps, in-memory hostile archives), `smoke/files_cmp.py` (archives by
  member), `trace/` (`ENTRIES` narrowed to `main`) and `idmap.py`.

### S10, spec, unit, registry (7.3.35)

Landed in five commits: the split with its tests, the docs, the bump, a
review pass (the shared runner) and this outcome. The
builders are `build_spec_{init,show,sign,status}` in a new
`core/draft/spec/_commands.py` (with the skeleton in `_template.py`),
`build_spec_align` and `build_spec_seed` beside their logic,
`build_unit_{contract,accept,status}` in `core/draft/unit/_commands.py`,
`build_registry_{build,check,excerpt}` in
`core/draft/registry/_commands.py` and `build_registry_index` in
`_index_command.py`; the registries' Markdown moved to `_markdown.py`.
`cli/draft/spec.py`, `unit.py` and `registry.py` hold the parsers, `main`,
`BUILDS`, `RENDERS` and a `MODES` table; `_spec_lines.py` and
`_registry_lines.py` the text; `_book_run.py` the `Mode` they share.
`cli/draft/_registry_index.py` and the three lazy `main`s are gone. Spec
status, spec align, unit status and registry build are in `VERDICTS`; the
thirteen leaves are out of `NOT_YET_SPLIT`. Differences from the plan,
each the smallest change that worked:

- **Thirteen leaves, not fourteen modes.** The census walks six `spec`,
  three `unit` and four `registry` leaves; the plan's count is one high.
- **`report_problems` raises `SpecProblems(Conflict)`**, carrying the
  problems list; its message is the `[spec]` lines and the count, printed
  bare on stderr. `read_parsed` is `read_spec` plus that check, so the five
  builders that refused a bad outline call one function.
- **`registry build` has a verdict** (B3 did not list it): `--index`
  refusing its table printed the problems and carried on to the pages, so
  that case is a payload field (`index.problems`), exit 1, not a refusal.
  The pages' blocking bullets and `registry index`'s problems are one
  `RegistryProblems(Conflict)`; `OSError` and `CalledProcessError` from the
  conversion become `ConversionError(str(exc))` at the builder's `except`,
  printed after `[conversion] pandoc could not convert the glossary:` (or
  `the index:`). `test_refusals` pins both new classes (1, 409).
- **Refusal classes.** `spec init` on an existing outline and `spec seed`
  on an unsigned one raise `Conflict`; `spec show --unit` with no such unit
  `NotFound`; every `unit accept` refusal is the `UnitError` it printed
  through (#1275's A1 calls those `refused`; the code stays 1). `NoLedger`
  is caught by no mode: the draft dispatcher prints it after `[error]`, as
  before. A refusal outside a mode's table escapes; a test pins it.
- **What printed before a write leaves as a typed event, rendered in
  `cli/`**: `spec init`'s `Wrote` line before the scaffold is copied,
  `sign`'s two lines before the year is stamped, `unit accept`'s gate
  result (the gate's own `gate_checked` event) before its refusal or its
  record, and `registry build`'s registries, `--index` result and each
  page as it is written; `registry index`'s `index.toml` warnings before
  the report. `RENDERS` render the whole stdout from the payload, which
  tests check against `main`'s.
- **`cli/_run.run` and `notices()` gained `progress`**, a map from a
  command's own event kinds to a printer; any other event still reaches
  `render_event`. The book track's modes run through it (no new runner),
  writing the tail as one stdout string: every tail is stdout only.
- **Pre-rendered lines in a payload (F Q11)**: `spec init`'s
  `scaffolded` and `sign`'s `stamped`, from `_scaffold`, which returns the
  lines. `spec align`'s `spec` and `title` stay off `--json`.
- **`--help` loads eight modules more** for `draft` and `figure` (nine new,
  `_registry_index` gone); the third-party set is unchanged, and `spec`,
  `unit` and `registry` print the same under `/usr/bin/python3 -S` with an
  empty environment on eight cases.
- **Tests: 134 IDs moved, none replaced.** Every test that drove these
  commands' `main` moved to `tests/cli/draft/` with its class and name
  (`test_spec_seed`, `test_unit_binds` and `test_registry_index_book`
  whole). Setup that only signed or accepted calls the builder instead:
  `signed_book`, `accept_unit` (was `test_registry.accept`), `sign_off`
  and two fixtures. The helpers both halves use (`SPEC_OUTLINE`,
  `SPEC_TWO_CHAPTERS`, `edit_one_chapter`, `write_spec`, `ALIGN_SPEC`,
  `UNIT_SPEC`, `write_unit_draft`, `MATTER_OUTLINE`, `matter_book`,
  `FRESH_OUTLINE`, `make_spec_book`, `fresh_book`, `REGISTRY_SPEC`,
  `MODEL_UNIT`, `MODEL_GLOSSARY`, `accept_unit` and its two writers) are in
  `tests/conftest.py`. New: 33 builder tests in
  `tests/core/draft/test_book_builders.py`; 48 render-purity,
  stdout-is-the-payload, `--json`, merged-stream and refusal tests in
  `tests/cli/draft/test_book_split.py`; one index test and one runner test.

Kept as before: no case of the thirteen was a traceback in any test or
harness run, and none is now. No output changed.

Proof, on 3a770b04e and 0d0cab701: 11,730 test IDs before and 11,813
after; 134 removed, all moved to `tests/cli/` with their class and name,
and 83 new. 11,721 passed and 9 skipped before, 11,804 and 9 after, 100%
line and branch on both; for `-m "not slow"` with
`coveragerc-windows.toml`, 11,316 and 11,399, 100% on both. The parser
dump (149 paths) is byte-identical. The 1,226 invocations plus 108 new
ones (the thirteen modes by both forms with no ledger: a book walked from
`init` through `sign`, `seed`, `accept` and `registry build` with every
flag, `--json`, a broken outline, an unknown unit, outside `content/`,
usage errors) are byte-identical from one checkout path but for the
version string (96) and four that differ only in traceback frames
(`references` and `evidence` on a missing file, whose frames pass
through `cli/_run.py`, whose line numbers moved), and from one install of
each wheel but for the six `--version` forms and 24 such frame-only
differences. C5, with `TARGETS` on the three cli `main`s: 447 base calls
against 270 head calls; 200 keys identical, none differing; the 232 base
keys are all setup `spec sign` and `unit accept` calls now made through
the builders, and the 56 head keys come from new tests. On copies of the
sample project (its `twin-basics` book), 102 commands by each form from a
checkout and a wheel (before and after a sync; every mode and flag;
accept refused and accepted, an unknown source; glossary, notation and
index pages through a real pandoc, a refused `index.toml`, no pandoc on
`PATH`; `registry index` refused; seed, re-seed and dry run; a spec edit
and a draft edit; a new book from `init` to a stamped sign-off; a broken
outline; outside `content/drafts/`; an unreadable and a stale ledger; 14
of each 102 with stderr merged under `PYTHONUNBUFFERED=1`) left
identical stdout, stderr and exit codes without sorting any stream, but
for the sync's pages/s, which two base runs show too, and the same 48
written files. The wheel gains eight files (1,245 to 1,253). Allowlists
21, 9, 8, 12 become 18, 9, 5, 9; the standard-stream rule stays 2.
`check_local.sh` is green and `uv lock --check` passes.

Lessons for S11:

- `cli/_run.run(..., progress={kind: printer})` prints a command's own
  typed events as they arrive; use it rather than a hand-written sink.
- Read each "R" in A1 against what the command does next: a failure the
  command prints and then carries on from is a verdict, not a refusal
  (`registry build --index`).
- A test helper that called `main` only to set state up (sign, accept)
  can call the builder and stay in `tests/core/`; C5 then shows its calls
  as base-only keys, which is expected.
- Editing `cli/_run.py` moves the line numbers in any traceback that
  passes through it; the harnesses' frame-collapsing comparison covers it.
- The harnesses are in the scratchpad's `s10/`: `cap.sh` (`helps.py` with
  the 108 book-track invocations), `smoke/sample10.py` (the sample
  project's `twin-basics` book, `FILE` for a glossary and an
  `index.toml`), `trace/` (`TARGETS` on the three cli `main`s), `bare/`
  and `idmap.py`.

### S13, doctor, init, install (7.3.36)

Landed in six commits: the split with its tests, the docs, the bump, a
test keyed by command name, a docstring reworded, and this outcome.
`build_doctor`, `build_init` and `build_install` sit in `core/doctor.py`,
`core/init.py` and `core/install.py`; `cli/doctor.py`, `cli/init.py`
and `cli/install.py` hold the parsers, `main` and the text, and the three
`python -m` shims and `cli/main.py`'s `COMMANDS` point there, so
`python -m chitragupta.doctor` (and `.init`, `.install`) now run inside
a sink like every other entry point. `SHIM_TARGETS` is empty;
`install.remedy()` and `enrich_remedy()` stay in the core for the eight
modules that cite them. `install` is in `VERDICTS`; the three leaves are
out of `NOT_YET_SPLIT`. Differences from the plan, each the smallest
change that worked:

- **Doctor's checks are `tag` and `message`** (F Q11 confirmed): every
  check line is `[tag] message` with no `]` in the tag, so
  `build_doctor(root)` splits each helper's line once (`_split`) and
  `render_text` joins them back. The helpers still return their lines,
  so the 39 core tests that read them are unchanged. `cli/` reads `Path.cwd()` and
  passes it as `root`.
- **Init's payload keeps the report lines** (`report: list[str]`), as
  A1 says: `scaffold()` returns them and the 41 core tests read them.
  F Q11's rule lists it: #1275 adds no `--json` to `init`.
- **Install's plan is the child's argv, not a plan object.**
  `plan_install(stage)` returns the command and raises the new
  `InstallRefused(Refusal)` (1, 422; `test_refusals` pins it) for the
  five refusals, before any child starts. `build_install` emits
  `install_starting` (stage, command) through its `on_event`, as
  `build_sync` does, then runs the child itself: the bare-launch scan
  (`tests/test_bare_launch_scan.py`) must follow `subprocess.run`'s argv
  back to a literal list whose first element is resolved, which it
  cannot through a plan passed to a separate run function. The child
  inherits the streams; nothing is captured.
- **`cli/install.py` has its own `render_event`**: "About to run (needs
  root):" and the space-joined argv for `os-deps`, "About to run:" and
  the `shlex`-joined argv for `enrich`, nothing for `gpu-torch`, written
  with `print` and **not flushed**, as before. So in a pipe without
  `PYTHONUNBUFFERED`, the line still lands after the child's output, at
  exit, before and after; under `PYTHONUNBUFFERED=1` or on a terminal it
  comes first. Flushing it would change a merged stream's bytes, which
  is an output change for its own PR. Other kinds go to
  `cli/_run.render_event`.
- **The install verdict is the child's return code**
  (`install_verdict`), so `main` returns what it returned before,
  negative codes included; `render_text` returns `""`.
- **`"core imports argparse"` is an empty `frozenset()`** in `ALLOWLIST`
  rather than a deleted key, and `SHIM_TARGETS` is `{}`; S14 removes both
  with their tests.
- **No converted diagnostic reaches the three commands.** With a
  recording sink, `init` (new, again, forced, refused), `doctor` in an
  initialised project and `install` (refused and with a fake child) emit
  only `install_starting`; the module forms print the same bytes as
  before, which they would not if a dropped note now printed.
- **`--help` import sets**: each form loads its new cli module;
  `doctor --help` no longer loads `shlex` (the core install module
  imported it); `python -m chitragupta.install --help` adds
  `core.events`, `core.refusals` and `contextvars`, which the core
  module now imports. Third-party sets unchanged (none).
- **Tests**: 35 IDs moved to `tests/cli/test_doctor.py`,
  `test_init.py` and `test_install.py` with their class and name (6, 11,
  18), and `test_entry_point_sinks`' doctor parameter renamed for the
  new module. `webapp_build_project`, `codex_launcher`,
  `make_init_source`, `make_agent_trees`, `init_source` and `RecordedRun`
  are in `tests/conftest.py`; each half binds what it reads
  (`project = staticmethod(webapp_build_project)`, a `source` fixture
  returning `init_source`), so no test body changed. New: builder,
  split, plan, child and verdict tests in the core; render purity,
  stdout-is-the-payload, exact refusal lines, an escaping foreign
  `Refusal`, "About to run" before the child and the module-form sink
  test in `tests/cli/`.

Kept as before: `doctor` (any form) with a `config.toml` that does not
parse, or a `CONFIG_PATH` naming no file, is a traceback at import
(`tomllib.TOMLDecodeError`; the config loader's error), whose frames now
pass through `cli/doctor.py`. Neither is a `Refusal`. No `Refusal`
escapes as a traceback in any test or harness run. No output changed.

Proof, on 8a5943776 and a39d7b7e2 (the plan commit changes no code; the
CLI harness and the trace ran on 8d78dbbc7, whose `chitragupta/` differs
only in two docstrings): 11,794 test IDs before and 11,844 after; 36
removed, 35 moves to `tests/cli/` with their class and name and one
parameter rename, and 50 new. 11,785 passed and 9 skipped before, 11,835
and 9 after, 100% line and branch on both; for `-m "not slow"` with
`coveragerc-windows.toml`, 11,380 and 11,430, 100% on both. The parser
dump (149 paths) is byte-identical. The 1,320 invocations are
byte-identical from one checkout path but for the version string (96),
and from one install of each wheel but for the six `--version` forms;
two base runs agree. A new harness ran 45 cases by each of six forms
(`python -m chitragupta X` and `python -m chitragupta.X` from a
checkout; the `chitragupta` and `cg` scripts, `python -m chitragupta X`
and `python -m chitragupta.X` from a wheel), 546 runs, all in scratch
directories: `init` new with two agents, again, `--force --dry-run` and
`--force` over an edited project, into an empty, a non-empty and a
nonexistent directory, `.` by default, over a copy of the sample
project, a shadowing `chitragupta.py` and `chitragupta/`, bad flags;
`doctor` in an initialised project, outside one, in the sample project
before and after `init`, with dead launchers and a broken OpenCode
config, with a broken `config.toml` in the cwd and by `CONFIG_PATH`, a
`CONFIG_PATH` naming no file, a `PATH` holding no programs; `install` of
every stage with a fake `bash`, `apt-get` and `pip` exiting 0 and 3,
without `apt-get`, without `bash`, the refused stages and usage errors;
23 of the 45 also with stderr merged, with and without
`PYTHONUNBUFFERED=1`, 91 runs a form. 492 are byte-identical, 24 differ
only in the version string (the wheel's `install enrich` names it) and
30 only in traceback frames (the broken-config cases), with the same
exit codes; the scaffolded trees (35,190 entries, file modes and bytes)
are identical but for the 36 copies of `docs/ARCHITECTURE.md`, which
carry this PR's doc edit; two base runs agree in every byte and every
file. C5, with `TARGETS` on the three commands' core and cli modules:
all 39 base calls are identical keyed by mapped node ID; 18 head-only
calls come from new tests. The wheel gains three modules (1,250 to
1,253). Allowlists 13, 3, 7, 11 become 10, 0, 4, 11; the standard-stream
rule stays 2; `SHIM_TARGETS` 3 becomes 0. `check_local.sh` is green and
`uv lock --check` passes.

Lessons for S14:

- Remove `SHIM_TARGETS`, `misplaced_shim_targets`, the shim rule's
  `target` branch in `violations` and their five tests
  (`test_a_shim_importing_its_listed_core_target_only_delegates`,
  `..._a_core_module_that_is_not_its_target_...`,
  `test_a_listed_target_does_not_reach_another_shim`,
  `test_no_shim_target_is_outside_core`,
  `test_a_shim_target_in_the_cli_layer_is_reported`), and the two
  sentences about it in `docs/CODE-STANDARDS.md`; every shim now imports
  only `cli/`.
- `ALLOWLIST` holds an empty `"core imports argparse"`; it goes with the
  rest.
- A builder that launches a child must keep the `subprocess.run` call
  where `tests/test_bare_launch_scan.py` can follow its argv; split the
  plan as a function returning the argv list.
- The harnesses are in the scratchpad's `s13/`: `cap.sh` (`helps.py`
  unchanged), `pkg13.py` (the three commands by six forms with fake
  `bash`, `apt-get` and `pip`, scaffolds compared by tree),
  `pkgcmp.py`, `imports13.py`, `evrec/rec.py` (the recording sink),
  `trace/` (`TARGETS` on the three commands) and `idmap.py`.

### S9, render (7.3.37)

Landed in four commits: the split with its tests, the module map, the
bump and this outcome. `build_render` and `render_draft` sit in a new
`core/draft/render.py` with `RenderPayload` (`output`, `format`,
`looks`) and the two repair hints; `cli/draft/render.py` keeps the
parser, `main`, `_rendered` (which `figure look --draft` imports) and
`render_text`. The lazy `main` in `render_output/__init__.py` is gone.
`draft render` is out of `NOT_YET_SPLIT`. Differences from the plan,
each the smallest change that worked:

- **The builder is `core/draft/render.py`, not a module of
  `render_output/`**: `test_render_output_errors` holds every `raise`
  in that package to `RENDER_FAILURES`, which the review aids, evidence
  and diff catch, and the builder raises a refusal those callers must
  not see. `render()` itself is unchanged and raises what it raised.
- **No verdict, so `VERDICTS` and its pin are unchanged**, as for S7:
  every non-zero exit of `render` is a refusal or argparse's 2.
- **Refusals.** The four `RENDER_FAILURES` that are not refusals (the
  gate's `UngatedDraft`, `MathMappingError`, `CalledProcessError` with
  its three hints, a mid-render `MissingCitekey`) are raised at
  `render_draft`'s `except` as a new `RenderRefused(Refusal)` (1, 422)
  carrying the text `[error]` printed; `test_refusals` pins it. `main`
  ends in `cli/_run.run` catching exactly render's own refusals
  (`MissingBinary`, `ConversionError`, `OutsideContentDir`, `NoLedger`,
  `RenderRefused`) and prints them on **stdout** after
  `[missing-binary]` (`ToolMissing`) or `[error]` (`Refusal`) and a
  space. The `pragma: no cover-windows` on the `CalledProcessError`
  clause moved with it.
- **Every renderer note is a note event**, one `events.note` per old
  `print(..., file=sys.stderr)` in the seven modules, so nothing that
  reaches them needed a change: `draft render` and `evidence` print
  them through the runner's sink, `diff`, `figure look --draft` and the
  review aids' filing through their dispatchers' sinks, and the agenda
  refresh's filter passes notes on. Registry pages reach none of them
  (`markdown_to_latex` never printed). `_floats.print_report` became
  `note_float_pages`. `doctor`, `init` and `install` reach none.
- **The `[figure-look]` lines leave as notes from the builder** and are
  kept in the payload as `looks`, the lines as printed (F Q11), which
  #1275's A1 row asks for; `render_text` prints the path alone.
- **Tests: 21 IDs moved, none replaced.** Every `tests/core/` caller
  of render's `main` (the lazy one and `cli/draft/render.py`'s) moved
  to `tests/cli/` with its class and name, into files of the same name:
  `test_render_output.py`, `_errors.py`, `_index_terms.py`, `_paths.py`,
  `tests/cli/test_page.py`, `tests/cli/corpus/test_ledger_readers.py`
  (merged into its existing class) and a new
  `tests/cli/figure/test_figure_look_draft.py`. Its fixtures
  (`looked_draft`, `look_tools`, `Poppler`, `fake_look`, `rendered`)
  and the new tests' `plain_draft` are in `tests/conftest.py`. The core
  tests that read a note from `capsys` collect it with `emitted`,
  including the "says nothing" ones, which would otherwise pass on an
  empty stderr for the wrong reason. New: 15 builder tests in
  `tests/core/draft/test_render.py`; 14 render-purity,
  stdout-is-the-payload, merged-stream and refusal tests in
  `tests/cli/draft/test_render.py`.
- **`--help` loads one module more** for `draft` and `figure`
  (`core.draft.render`); the third-party set is unchanged.

Kept as before: `render`, by both forms, on a draft that does not exist
is a `FileNotFoundError` traceback whose frames now pass through
`cli/_run.py` and the builder; no `Refusal` escapes as a traceback in
any test or harness run. No output changed.

Proof, on cd6f7a4a4 and d95066125 (the CLI and sample harnesses ran on
55ee51d6e, whose `chitragupta/` differs from the head by one docstring
word): 11,877 test IDs before and 11,906 after; 21 removed, all moved
to `tests/cli/` with their class and name, and 29 new. 11,868 passed
and 9 skipped before, 11,897 and 9 after, the TeX tests included, 100%
line and branch on both; for `-m "not slow"` with
`coveragerc-windows.toml`, 11,463 and 11,492, 100% on both. The parser
dump (149 paths) is byte-identical. The 1,334 invocations plus 95 new
ones (`render` by both forms with no ledger: md, tex, pdf and docx,
`--fragment`, every look flag, a missing `--csl`, `--output-dir` inside
and outside `content/`, notes from a table, a quantity, a figure, a
fragment's floats, libraries and Unicode, a broken figure, a
character no font has, a `.tex` with and without its preamble, a math
mapping error, a float page, a missing image, a cited draft, a missing
draft, usage errors, five with no `pandoc` or TeX on `PATH` and seven
with stderr merged under `PYTHONUNBUFFERED=1`) are byte-identical from
one checkout path but for the version string (96) and the missing
draft's traceback frames (2), and from one install of each wheel but
for the six `--version` forms and four such frame-only differences;
the 20 files they wrote are identical. C5, with `TARGETS` on the
`main`s of render, evidence, diff and the draft, review and figure
dispatchers: 209 base and 217 head calls, 209 keys identical (three
after the checkout path in a fixture argument is read away), none
differing, eight head-only keys from new tests. On copies of the
sample project, 77 commands by each form from a checkout and a wheel,
three runs (before and after a sync; `render` in every format and flag
on the survey, the figured draft, the thesis `.tex` and new drafts for
each note and refusal; `evidence` to tex and pdf; `provenance`,
`coverage`, `synthesis` and `agenda` filing tex and pdf; `figure look
--draft` on a good and a broken figure; `registry build` with a
glossary page; `diff --format pdf`; nine with no `pandoc` or TeX on
`PATH`; an unreadable and a stale ledger; 15 merged) left identical
stdout, stderr and exit codes without sorting any stream, and the same
81 written files, the 15 PDFs by their text, with the noise two base
runs show (`docx` zip times, `latexdiff` file dates and its log).
`python -m chitragupta.doctor`, `.install` and `.init --bogus` print
the same. The wheel gains one file (1,258 to 1,259). Allowlists 10, 3,
4, 8 become 3, 3, 3, 6; the standard-stream rule stays 2 (S6 already
took `render_output/_gate` off it). `check_local.sh` is green and `uv
lock --check` passes.

Lessons for S11 and S12:

- `cli/draft/diff.py` and `cli/figure/look.py` already print render's
  notes through their dispatchers' sinks; a test that calls their
  `main` or `_look_in_draft` directly and reads a note needs
  `notices()` or `emitted`.
- `figure look --draft` imports `_rendered` and `_build_parser` from
  `cli/draft/render.py`; S12 can call `render_draft` and catch
  `cli/draft/render.CATCH` itself, or keep the import.
- `diff` catches `RENDER_FAILURES` around `render()`; that tuple is
  still render's contract with every caller that degrades, so keep a
  new refusal raised outside `render_output/`, or teach the package
  scan about it.
- The test mover appends a class even when the destination file has
  one of that name, and the second silently shadows the first: eight
  tests vanished until the ID map showed them. Check the head's ID list
  for removals the map cannot explain before trusting a green run.
- The harnesses are in the scratchpad's `s9/`: `cap.sh` (`helps.py`
  with the 95 render invocations; it keeps each root's written files),
  `smoke/sample9.py` (render, evidence, the aids, `figure look`,
  registry and diff on the sample project; `pdfcmp.py` compares written
  files with PDFs by text), `trace/` (`TARGETS` on render and the mains
  that reach its notes) and `idmap.py`.

### S11, diff (7.3.38)

Landed in four commits: the split with its tests, the bump, a test
fix-up (the duplicate-helper scan) and this outcome. `build_diff` and
`DiffPayload` (the filed `.diff.json` document plus `redline`) sit in a
new `core/draft/draft_diff/_command.py` with `DiffRefused`;
`cli/draft/diff.py` keeps the parser, `main`, two event printers and
`render_text`. `draft diff` is out of `NOT_YET_SPLIT`. Differences from
the plan, each the smallest change that worked:

- **Both lines of output are events.** The report prints before the
  redline work, so a failed redline leaves it on stdout above the
  `[error]` line: the builder emits `diff_report` (the filed document)
  once `.diff.md` and `.diff.json` are written, and `diff_redline` (the
  PDF's path) once the redline is made. `main` prints both through
  `cli/_run.run(..., progress=...)` with an empty tail, as `registry
  build` does; `render_text` renders the whole text-mode stdout (the
  Markdown, then the path) from the payload, which tests check against
  `main`'s. The runner's own `--json` printing is not used, since the
  document must print before the redline exists; the runner keeps
  `as_json=False`, so notes behave as under the old dispatcher sink.
- **`redline` is in the payload and on no stdout** (A2's field, for J).
- **The Markdown is a function of the JSON document**:
  `_report.markdown(document)`, with `to_markdown(report)` now
  `markdown(to_json(report))`, so `render_text` reads the payload alone
  and the filed `.diff.md` is unchanged; `_compare._LOGGED_KINDS` became
  `LOGGED_KINDS` for it. The payload types are `TypedDict`s in
  `_report.py`.
- **Refusals.** `_Refused(ValueError)` became `DiffRefused(Refusal)`
  (1, 422; `test_refusals` pins it), and the four failures of the
  redline step that are not refusals (`UngatedDraft`,
  `MathMappingError`, `RedlineFailed`, `CalledProcessError`) are raised
  as it at the builder's `except`, carrying the text `[error]` printed.
  `VersionError`, `DossierError`, `OutsideContentDir` and render's
  `MissingBinary` stay themselves. `main` catches exactly those five and
  prints them on stderr after `[error]` and a space; `NoLedger` is still the draft
  dispatcher's to print, and a refusal diff does not raise escapes (a
  test pins both). No verdict, so `VERDICTS` and its pin are unchanged.
- **Tests: 5 IDs moved, none replaced.** `test_draft_diff_slow` moved
  to `tests/cli/draft/` whole; `test_draft_diff_cli` was already there.
  The helpers both halves use (`DIFF_OLD`, `DIFF_NEW`, `diff_draft`,
  `diff_review_dir`, `seed_diff_keys`, `snapshotted_draft`,
  `fake_tex_render`, the `redlined` fixture) are in `tests/conftest.py`;
  `refusing` and `failing` are imported from render's tests. New: 15
  builder tests in `tests/core/draft/test_draft_diff_build.py`; 18
  render-purity, stdout-is-the-payload, `--json`, merged-stream and
  refusal tests in `tests/cli/draft/test_draft_diff_split.py`.
- **`--help` loads one module more** for `draft` and `figure`
  (`draft_diff._command`); the third-party set is unchanged.

Kept as before: no case of `diff` was a traceback in any test or
harness run, and none is now. No output changed.

Proof, on cfcdd7b0b and 15d4f67f2 (the CLI and sample harnesses ran on
b75e6a739, whose `chitragupta/` is the head's): 11,906 test IDs before
and 11,939 after; 5 removed, all moved to `tests/cli/` with their name,
and 33 new. 11,897 passed and 9 skipped before, 11,930 and 9 after, the
TeX tests included, 100% line and branch on both; for `-m "not slow"`
with `coveragerc-windows.toml`, 11,492 and 11,525, 100% on both. The
parser dump (149 paths) is byte-identical. The 1,429 invocations plus
105 new ones (`diff` by both forms with no ledger: md, `--json` and
pdf; `--against` by number, label, file and an unknown ref; an
unchanged draft, a `.tex`, a redrawn figure, a hand-edited draft with a
revision log; a math mapping error after the report; no snapshot, a
cited draft with no ledger, a format mismatch, outside `content/drafts/`
and a missing draft; usage errors; eight with no pandoc, TeX or
latexdiff on `PATH` and 18 with stderr merged under
`PYTHONUNBUFFERED=1`) are byte-identical from one checkout path but for
the version string (96), and from one install of each wheel but for the
six `--version` forms; two base runs agree everywhere. The 99 files they
leave are identical, PDFs by their text, but for nine latexdiff and
LuaLaTeX `.tex` and `.log` files, which two base runs show too (the
files' dates, the fonts' memory count). C5, with `TARGETS` on diff's
and the draft dispatcher's `main`: 55 base and 70 head calls, 55 keys
identical, none differing, 15 head-only keys from new tests. On copies
of the sample project, 56 commands by each form from a checkout and a
wheel, three runs (before and after a sync; `diff` in each format on
the survey, a chapter dropping a citation after `mark-revision`, the
`.tex` chapter, the figured draft with a redrawn figure, the probe, a
math mapping error; `--against` by number, label, file and a bad one;
no pandoc or TeX on `PATH`; an unreadable and a stale ledger; usage
errors; 10 merged) left identical stdout, stderr and exit codes without
sorting any stream, and the same written files, the eight PDFs by their
text, but for the same latexdiff dates and LuaLaTeX logs. The wheel
gains one file (1,259 to 1,260). Allowlists 3, 3, 3, 6 become 3, 3, 3,
5; the standard-stream rule stays 2. `check_local.sh` is green and `uv
lock --check` passes.

Lessons for J and S14:

- **J and `diff --json`:** the document prints before the redline
  exists, and a test holds stdout byte-equal to the filed
  `.diff.json`. Printing `redline` means printing the document after
  the redline work, which loses it on a failed redline and breaks that
  equality unless the filed document gains the field too; J decides,
  and the payload already carries the value.
- **A command whose output leaves as events** passes `run` an empty
  tail and keeps `render_text` as the whole text-mode stdout (`registry
  build`, `diff`); S14's census of `render_text` signatures holds for
  both, but a reader of `main` alone sees no `render_text` call.
- `tests/test_duplicate_helper_scan.py` fails a helper copied between
  test modules (`refusing`, `failing`, a fixture): import it or move it
  to `tests/conftest.py` from the start.
- The harnesses are in the scratchpad's `s11/`: `cap.sh` (`helps.py`
  with the 105 diff invocations; it keeps `review/s11`), `filescmp.py`,
  `smoke/sample11.py` (with a `SUB` step), `smoke/pdfcmp11.py` (written
  files against two base runs, file sets included), `trace/` and

### S12, figure (7.3.39)

Landed in six commits: the split with its tests, the docs, the bump, a
review pass (the runner's `print_refusal`), `--draft` through render's
parser, and this outcome. `build_figure_sync`, `build_figure_new` and
`build_figure_check` sit in a new `core/figure/_commands.py` with the
figure refusals and `figure_sync_verdict`; `build_figure_look` in
`core/figure/_look_command.py`. Each `cli/figure/<verb>.py` keeps its
parser, declares `BUILD` and `render_text`, and runs through
`cli/_run.run`; the dispatcher only parses and picks the verb from
`VERBS`. `figure sync` is in `VERDICTS`; the four leaves are out of
`NOT_YET_SPLIT`. Differences from the plan, each the smallest change
that worked:

- **Five refusal classes, every one exit 2**, so each verb catches only
  its own: `FigureUnreadable(NotFound)` (2, 404),
  `FigureHomeless(OutsideProject)` (2, 403),
  `FigureToolMissing(ToolMissing)` (2, 503), `BrokenInstall` (2, 422:
  the house block, a scaffold `new` cannot read) and `LookUnwritable`
  (2, 422: `look`'s late `OSError` or `OutsideContentDir`).
  `_new.Refused` keeps its class code. `test_refusals` pins the five.
  Each prints after its `figure <verb>:` prefix on stderr, as before.
- **`figure check`'s text is rendered from its JSON payload.**
  `_check_report.report_text(payload)` replaces the walk over the
  result objects, and `format_text(result)` is now
  `report_text(payload(result))`, so its tests are unchanged. A2's
  "confirm `path`" holds: the first line is the payload's `figure`. The
  JSON gains nothing.
- **`figure look --draft` calls `render_draft` itself.** Render's
  caught refusals moved to the core as `core/draft/render.REFUSED`
  (`cli/draft/render.CATCH` is it), and `cli/draft/render.py::_rendered`
  is gone with its two tests, now `look`'s own. Three typed events
  leave the builder before the look is built, each printed by
  `progress`: `figure_look_rendering` (just before the render),
  `figure_look_render_refused` (render's `[error]` or
  `[missing-binary]` line on stdout, through `print_refusal` and
  render's `REFUSALS`) and `figure_look_rendered` (`wrote <pdf>`, before
  a look that can still refuse). The `[figure-look]` lines are note
  events, kept in the payload as `notes` (F Q11).
- **`--draft` still passes through `draft render`'s parser.** The base
  built render's argv from the path, so `--draft=--help` printed
  render's help and exited 0 and `--draft=-x.md` exited 2 with render's
  usage error, both after the figure checks and before anything was
  written. The first harness run caught the builder treating them as
  paths; `figure_look_rendering`'s printer now runs that parser, so they
  end as before. Tests pin both.
- **`render_text` is what `figure look` itself prints**: `wrote <pdf>`,
  the look's lines, the page line, the note. A refused render's line is
  render's, an event, and not in the payload. `main` prints the part
  after the events (`_tail`); tests check both against `main`'s stdout.
- **The look and page lines are pure functions of dicts in the core**
  (`_look.look_lines`, `_look_draft.page_text`), with `lines` and
  `page_line` kept as wrappers, since their tests read them.
- **`docs/TECHNICAL-DEBT.md`'s R20 is paid and deleted**, and R16 loses
  `_look_in_draft` (fourteen functions to thirteen).
- **`--help` loads two modules more** for `figure` (the two builders);
  `draft --help` is unchanged and the third-party set is unchanged.
- **Tests: 60 IDs moved, two replaced.** Every class that drove a
  figure verb's `main` moved to `tests/cli/figure/` with its class and
  name, into files of the same name: `test_figure_check.py`
  (`TestCli`, `TestPage`, `TestLayoutFlag`), `test_figure_look.py`
  (`TestCli`), `test_figure_new.py` (`TestCli`, `TestABrokenInstall`),
  `test_figure_sync.py` (`TestCli`) and `TestLookDraftCli` into S9's
  `test_figure_look_draft.py`, whose class names it does not share.
  Patch targets moved with the code (`_commands`, `_look_command`).
  The helpers both halves use (`FIGURE_CHECK_FIXTURES`, `ONE_PICTURE`,
  `ONE_TWIN`, `NARROW_FIGURE`, `FIGURE_PICTURE`, `TIKZ_SCAFFOLDS`,
  `needs_poppler`, `png_bytes`, `write_figure`, `measured_figure`,
  `FakeTeX`, `fake_tex`, `look_flow`, `house`, `with_twin`,
  `without_twin`, and `refusing`, which S9's render tests shared too)
  are in `tests/conftest.py`. The census's "declaring `BUILD`" test
  deletes `check.BUILD` first, and the entry-point sink test patches
  `VERBS`. New: 24 builder tests in
  `tests/core/figure/test_figure_builders.py`; 31 render-purity,
  stdout-is-the-payload, `--json`, merged-stream, `--draft` parse and
  refusal tests in `tests/cli/figure/test_figure_split.py`.

Kept as before: no figure case was a traceback in any test or harness
run, and none is now. No output changed.

Proof, on cfcdd7b0b and ac15c0ffb: 11,906 test IDs before and 11,959
after; 62 removed, 60 moved to `tests/cli/` with their class and name
and two replaced, and 55 new; no removal the map cannot explain.
11,897 passed and 9 skipped before, 11,950 and 9 after, the TeX tests
included, 100% line and branch on both; for `-m "not slow"` with
`coveragerc-windows.toml`, 11,492 and 11,545, 100% on both. The parser
dump (149 paths) is byte-identical. The 1,429 invocations plus 129 new
ones (`figure sync`, `new`, `check` and `look` by both forms on real
TeX: sync `--check` before and after stamping, a malformed region, no
picture, non-UTF-8, a directory with no figures; `new` with and
without a shipped twin, an existing name, a bad name, a directory not
named `figures`, an unknown layout, a missing parent; `check` with
every flag and `--json`, a figure that does not compile, a wide one
with allows, unreadable, a directory; `look` alone, current, failed,
wide, unreadable, outside `content/drafts/` with and without
`--output-dir`, `--output-dir` outside `content/`, `--draft` on a
marked, an unmarked, a refused, a cited and a missing draft, with
`--output-dir`, `--draft=--help` and `--draft=-x.md`; 14 with no TeX,
no poppler or no pandoc on `PATH`; 18 with stderr merged under
`PYTHONUNBUFFERED=1`) are byte-identical from one checkout path but for
the version string (96) and `render` on a missing draft (2, traceback
frames only, as `cli/draft/render.py`'s lines moved), and from one
install of each wheel but for the six `--version` forms and four such
frame-only differences; the 58 and 46 files they wrote are identical,
the look PDFs once their creation dates and `/ID` are read away. C5,
with `TARGETS` on the figure dispatcher and render's `main`: 106 base
and 123 head calls, 106 keys identical (after the checkout path in the
fixture arguments is read away), none differing, 17 head-only keys
from new tests. On copies of the sample project, 64 commands by each
form from a checkout and a wheel, three runs (sync, new, check and
look before and after a corpus sync, `look --draft` on the figured,
an unmarked, the probe and a missing draft, a broken figure and draft,
a non-UTF-8 figure, a figure outside the drafts, usage errors, six with
an empty `PATH`, 10 merged) left identical stdout, stderr and exit
codes without sorting any stream, and the same 36 written files, the
PDFs by their text. The wheel gains two files (1,259 to 1,261).
Allowlists 3, 3, 3, 6 become 3, 3, 3, 1; the standard-stream rule stays
2. `check_local.sh` is green and `uv lock --check` passes.

Lessons for J and S14:

- J's printed fields for the `figure` verbs: none. `figure check
  --json` is today's document, and `sync`, `new` and `look` have no
  `--json` until #1275.
- A builder that replaces a call into another command's `cli/` must
  check what that command's parser did to its argv; here `--draft` was
  re-parsed, which only a harness invocation with a leading `-` showed.
- A shared helper moved to `tests/conftest.py` must keep its body
  unique across `tests/`: `test_duplicate_helper_scan` fails on a second
  copy, as it did on `refusing`.
- The harnesses are in the scratchpad's `s12/`: `cap.sh` (`helps.py`
  with the 129 figure invocations and three `PATH`s missing one tool;
  `pdfnorm.py` reads PDF dates and `/ID` away), `smoke/sample12.py`,
  `trace/` (`TARGETS` on the figure dispatcher and render) and
  `idmap.py`.

### K, kept old bytes corrected (7.3.40)

Landed in eight commits: the bump (first, so the regenerated sample
reports carry the version they ship in), one commit per row of K's
table, each with the test that pins its new text, and this outcome.
Each correction also drops the comment that kept the pre-move path.

| Where | Before | After |
| --- | --- | --- |
| provenance report | `(see chitragupta/passages.py)` | `(see chitragupta/core/draft/passages.py)` |
| Docling status refusal | `chitragupta/pdf_text/_converter.py` | `chitragupta/core/corpus/pdf_text/_converter.py` |
| `--min-run` refusal | `chitragupta.overlap_index.DEFAULT_N` | `chitragupta.core.overlap_index.DEFAULT_N` |
| two verbatim-scan reasons | `python -m chitragupta.dossier sections ...` | `python -m chitragupta.draft dossier sections ...` |
| `chitragupta-floats.tex` | `chitragupta/render_output/_floats.py` | `chitragupta/core/draft/render_output/_floats.py` |
| `chitragupta-lualatex.tex` | `render_output/_cli.py`, `chitragupta/pdf_fonts.py`, `tests/test_render_output_fonts.py` | `chitragupta/core/draft/render.py`, `chitragupta/core/pdf_fonts.py`, `tests/core/draft/test_render_output_fonts.py` |

Differences from the plan, each the smallest change that worked:

- **The sample reports moved by 40 lines, not 32.** `review
  provenance`, run on a synced copy of the sample project, rewrote the
  32 lines and each report's version line, `6.166.1` to `7.3.40`, in
  the four `.provenance.md` files and their `.provenance.json`
  siblings. Nothing else in them changed; the agenda reports that read
  them were not regenerated and still say 6.166.1.
- **`render_output/_cli.py` became `chitragupta/core/draft/render.py`**:
  after S9 the message the header's wording serves is matched by
  `_UNICODE_ERROR_RE` in the builder, not the cli renderer.
- **The two header comments were rewrapped** to keep the files' lines
  short: the floats sentence goes from two lines to three, the fonts
  paragraph from four to five. A standalone `.tex` render therefore
  differs in two comment lines replaced by three.

Proof, on 7.3.40: 11,982 passed and 9 skipped, the TeX tests included,
100% line and branch; for `-m "not slow"` with
`coveragerc-windows.toml`, 11,577 and 9, 100%. Two test IDs are new
(the floats and fonts header tests); the other four changes add
assertions to existing tests. Each new assertion was run against the
base's source or asset and fails there. Runs from the checkout, before
and after: the Docling refusal, the `--min-run` refusal (exit 2 both)
and the two verbatim reasons print only the corrected path or command;
`python -m chitragupta.draft dossier sections <draft> --citekeys
--write` exits 0 on the sample survey. On copies of the synced sample
project, `draft render` of the four drafts to tex and pdf, a `.tex`
`--fragment`, and a probe draft with `CO₂` as a fragment and a pdf:
identical stdout, stderr and exit codes; the four standalone `.tex`
files differ from the base only in the floats comment, the copied
`chitragupta-lualatex.tex` only in its two comments, and every PDF's
text is identical (its bytes differ between two base runs too).
`check_local.sh` is green and `uv lock --check` passes.

Left as they are: the old strings in `plans/` (1065, 1091, 1125, 1279,
1281, 627, 651, 769, 812, 966, 996, 1052, 1120, a4, book layout,
code-review-2026-09, e1, outline-driven drafting), which record what
the code was when each plan was written. No other code, test, doc,
skill or asset named any of the six.

### J, the fields of A2 (7.3.41)

Landed in eight commits: one per command group (the review aids,
`spec align`, `discover`, `dossier status`), a comment on `tldr show`'s
hidden key, the bump, a format fix to the tests, and this outcome.
Every `--json` document J touches is the old one with keys appended at
the end of an object (C7); text, filed files, exit codes and stderr are
unchanged. Fields printed:

| Command | Key | Type |
| --- | --- | --- |
| every filing review aid (`provenance`, `coverage`, `synthesis`, `uncited`, `support`, `union`, `quotation`, `figure`, `digest` and its `--baseline`, `agenda` and its `--baseline`, `verbatim scan`) | `written` | `{format: path}`, `{}` when nothing was filed |
| `review agenda` (the worklist, not `--baseline`) | `accepted_now` | `list[str]`, the `--accept` messages as the text prints them |
| `draft dossier status <draft> --json` | `.dossiers[0]`: `sections`, `files`, `versions`, `retrieval_calls`, `retrieval_chars`, `revisions`, `outline`, `fingerprint` | int, list of objects, object or null, int, int, list of objects, object or null, object or null |
| `draft spec align --json` | `spec`, `title` | str, str (sorted after `findings`) |
| `corpus discover <phrase> --json`, topic view | `note` | str, when the resolution degraded |

Kept hidden, each for the reason given: `dossier status`'s `view`,
`requested`, `ledger` and `dossiers_dir` (renderer aids; top-level keys
before `dossiers`, so printing them would not append); `discover`'s
`view` (it leads the payload; #1275's P2 adds it, its Q9) and
`out_error` (on stderr, with exit 1); `review figure`'s
`geometry_skipped` and `finding_figure`, and `verbatim scan`'s
`allowlist` (what the text reads; never in the document or the filed
`.json`); `tldr show`'s `requested` and `apply-renames`' `draft` (the
argument as typed, which the text names; not in A2); and the
`unconsidered` list of `status()`, whose name the drift report already
uses for its count. **`draft diff`'s `redline` is printed by neither
stdout nor the filed `.diff.json`** (S11's lesson): printing it means
printing the document after the redline work, which loses the report
from stdout when the redline fails, and filing it means rewriting
`.diff.json` after the PDF exists. The path stays on stderr under
`--json`, and `--json` stdout stays byte-equal to the filed document.
Differences from the plan, each the smallest change that worked:

- **The review aids print the payload after the build under `--json`**,
  as S2a's note foresaw: `written` exists only once the filing is done.
  `cli/review/_emit.run` no longer prints at the `review_report` event
  under `--json`; it prints the built payload (less the hidden keys) and
  then the written-files summary on stderr. On a merged stream a filing
  note (`WARNING: skipped tex`) now precedes the document; stdout alone
  is the document, as before. If the build fails after the report was
  shown, the shown report prints before the exception leaves, so a
  failed filing still leaves today's document on stdout.
- **`dossier status <draft> --json` computes both.** The builder runs
  `drift()` as before, then `status()`, and appends `STATUS_FIELDS`, the
  eight `StatusEntry` keys the drift lacks; keys both hold keep the
  drift's value. `status()` reads the dossier files, the draft, the
  retrieval log and a second ledger list; it emits no event of its own
  (a test pins that the `--json` mode's events are the drift's plus the
  text mode's). The exit code (0 under `--json`) and `--all` are
  unchanged.
- **The filed `.json` siblings do not gain `written`**: the filed report
  is the next run's baseline and names no file of its own. `docs/CLI.md`
  owns the claim; the verbatim section no longer says stdout and the
  filed file are the same bytes.
- **Empty tuples removed**: `_align.NOT_YET_PRINTED`, the `Mode` field
  `not_yet_printed` in `cli/draft/_book_run.py`, and
  `discover.NOT_YET_PRINTED_TOPIC`. The other tuples keep their names
  and hold only keys J left out.

Proof, on 7e54f2a02 and the head: 12,042 test IDs before and 12,055 after;
11 removed, every one renamed with the field it now asserts (two by the
class `TestTheAddedFieldsStayOffJson` becoming `TestTheJsonFields`),
and 24 new, each confirmed failing on the base where it asserts a new
field. 12,033 passed and 9 skipped before, 12,046 and 9 after, 100% line
and branch on both; for `-m "not slow"` with `coveragerc-windows.toml`,
11,628 and 11,641, 100% on both. The parser dump is
byte-identical, as are the import set, the ratchet counts and the wheel's
file list (1,265 files). The CLI harness of S12 (1,558 invocations, no
new ones needed: the review aids' `--json` on the checkout's drafts,
`dossier status <draft> --json`, `spec align --json` were already in it)
from one checkout path: 1,456 stdouts byte-identical and 102 `--json`
documents with keys added, C7 holding for every one (80 `written`, 16
`written` and `accepted_now`, 4 the eight status fields, 2 `spec` and
`title`); every stderr and exit code identical after the version string.
From an install of each wheel (no drafts there): 1,552 identical, 6 with
keys added (the status and `spec align` documents). On copies of the
sample project, 99 commands by both forms from a checkout and a wheel,
two base runs and the head (every filing aid with and without `--write`
and `--json`, `agenda` with a real `--accept` and `--baseline`,
`spec align`, `discover` degraded to its note, `dossier status` on five
drafts, a dossier directory, a missing draft, after a `mark-revision`,
a snapshot and an edit, and with a garbage ledger, `diff --format pdf
--json`, `tldr show`, `apply-renames`, an empty `PATH`, 8 merged): 46
stdouts identical and 47 documents with keys added, C7 holding for all;
stderr and exit codes identical; the 199 project files identical, PDFs
by their text; of the merged runs, only `synthesis --json --write` with
no `pandoc` on `PATH` differs in order (its two `WARNING: skipped`
notes now precede the document), the rest by the added lines alone.
C7 is `j/c7.py`: both documents parse, every base key is at its old
place with an equal value, head minus the added keys re-serialises to
the base bytes under the command's options, and a line diff is
insertions only (with the comma the line before gains).

Lessons for S14:

- The release notes owe the reader the field table above, and that the
  review aids' JSON now prints after the filing on a merged stream.
- What J left for the owner: `redline`; `accepted_now` as messages
  rather than ids, and absent from the `--baseline` comparison; the
  `status()` `unconsidered` list; `written: {}` versus omitting the key
  when nothing was filed; the hops, `--why`, `--path` and `--compare`
  notes S5 said J may add (not added: not in A2).
- The harnesses are in the scratchpad's `j/`: `cap.sh` and `helps.py`
  (S12's, unchanged), `c7.py`, `cmp_j.py` (stdout, stderr and rc per
  invocation, C7 on any differing stdout, the sync rate normalised as
  two base runs differ there), `smoke/sample_j.py` (with an `ACCEPT`
  step that accepts the first acceptable agenda item) and
  `smoke/compare.py` for the project tree.

### S14, close (7.4.0)

Landed in six commits: the hard rules with `SHIM_TARGETS` removed,
the census, the docs, the bump, one shared file list for the scan and
its reach test, and this outcome. Removed, each with its tests:
`ALLOWLIST`, `_new_offenders` and `_fixed_offenders` (three tests, the
ratchet's two and its unit test); `SHIM_TARGETS`,
`misplaced_shim_targets`, the shim rule's `target` branch and the
`with_target` fixture (five tests); `NOT_YET_SPLIT` with
`_census.unaccounted` and `stale` (four tests). Added:
`test_no_module_breaks_an_import_direction_rule` (any violation fails),
one planted-file test per rule (14, every rule including the five core
ones), a clean planted tree, a planted stream write at each exempt path
that still fails the print rule, `test_every_leaf_but_the_server_is_split`
(the census's hard form: only `webapp`, `SERVES`, is unsplit) and
`test_no_core_module_defines_or_lazily_returns_main` with its helpers'
tests. The lazy `main` re-exports were already gone: no core module
binds `main`, and the only module `__getattr__` in the core,
`chitragupta/__init__.py`, returns the two hook modules and refuses
`main`; S2c had dropped `cli/review/__init__.py`'s.

Differences from the plan, each the smallest change that worked:

- **Two more files are exempt from the standard-stream rule by name.**
  The plan expected S3 to clear `core/corpus/logging_setup.py` and
  `core/corpus/pdf_text/_annotate.py`; S3 kept both (its Outcome), and
  they were the ratchet's last entries. Each is now a named exemption
  exactly as `CHILD_STDERR` is: `LOGGING_SETUP` (it hands `sys.stderr`
  to the console `logging.StreamHandler`; B4 keeps logging as logging)
  and `PARSER_STREAMS` (it wraps the real streams while a third-party
  parser runs, to prefix that parser's output with the citekey), each
  with a test that it is exempt from that rule alone and a one-line
  reason in `docs/CODE-STANDARDS.md`. Behaviour is unchanged.
- **`tree_violations` takes a root**, so a rule is shown red on a file
  planted in a temporary tree, and the scan and its reach test share
  one file list (`scanned`).
- **The census keeps a hard test** rather than none: every leaf but
  `webapp` is split.
- `docs/CLI.md` needed no change (it describes commands, and J, G, K
  and the topics refusal updated it); `DEVELOPER.md` does not describe
  the ratchet. `DEVELOPER-AGENTS.md` did, and now says the rules have no
  allowlist.

The issue's checklist, verified:

| #1280 item | Verdict | Evidence |
| --- | --- | --- |
| No module outside `cli/` imports `argparse`, calls `sys.exit` or prints in a command path | met, with `webapp/serve.py` | the hard scan is green on the tree and red on planted files; outside `cli/`, only `webapp/serve.py` prints (its URL line and refusals): `webapp` serves until stopped and is no payload command (A1, row 68); the shims `raise SystemExit(main())` |
| Each refusal is a typed exception, with a table test of exit codes | met | `tests/core/test_refusals.py` pins all 44 `Refusal` classes to an exit code and HTTP status |
| Every `build_<verb>()` returns a `TypedDict` payload; text is `render_text(payload)`, byte-identical | met | the census: 68 leaves, 67 split, 69 builder/renderer pairs, each `render_text` typed as its builder's return; every return is a `TypedDict` or, for `corpus ledger` and `corpus discover`, a union of them; byte-identity per slice (C2 to C9) and epic-wide below |
| Every existing `--json` field keeps name, type and place; added fields listed | met | C7 holds on every changed document, epic-wide; J's table lists them. A2's `redline` is not printed (J's Outcome) |
| Existing CLI tests pass unmodified but for import paths and locations | met, per slice | each slice's ID map; S14 removes only the scaffolding tests listed above |
| Line and branch coverage 100% | met | below |
| No citekey generated, guessed or rewritten; no new gate | met | S14 touches tests, docs and the version only |

| #1278 criterion | Verdict | Evidence |
| --- | --- | --- |
| All sub-issues closed | not yet | #1282, #1281 and #1279 are closed; #1280 closes with this PR; #1283 (the front end) is still open |
| Every `python -m chitragupta.<layer> <verb>` that worked before works after, same output and exit code, but for the exceptions | met with the named exceptions, and two more | see C2 and C3 below: every difference is the `webapp` wording, J, G, K, the topics refusal or traceback frames, except `doctor`'s added webapp-build line (#1296, #1283) and the comments of the topic app `corpus discover --app` copies (#1286, #1299) |
| The import-direction test passes, and a test proves it fails on a violation | met | 14 planted-file tests, and the hard test red on the real tree with a planted core module |
| Coverage 100% | met | below |
| No new gate; no citekey generated | met | as above |

C2 and C3 over the epic, from 5603ea4a7 (7.3.2) to the head, with the
version strings normalised:

- **C2, S12's 1,558 invocations from one checkout path**: 1,391
  identical; 167 differ, every one in a named class: 102 J documents
  (C7 holds: 80 `written`, 16 `written` and `accepted_now`, 4 the
  status fields, 2 `spec` and `title`), 24 `webapp` (the wording, and
  `python -m chitragupta webapp` naming itself since #1306), 8 G, 8 K,
  16 traceback frames, 3 the undocumented `python -m
  chitragupta.core.*` forms #1279's Q4 retired, 4 `doctor`'s
  webapp-build check (#1296), and 2 `dossier sections README.md`, whose
  input file differs between the commits. **From an install of each
  wheel**: 1,477 identical; 81 differ, in the same classes (6 J, 14
  `webapp`, 16 G, 36 traceback frames, 3 retired forms, 4 `doctor`, 2
  README).
- **C3, the seventeen slice sample scripts** (S0's to J's) by both forms
  from a checkout and a wheel: 68 runs, 6,416 invocations, 5,134
  identical after `compare.py --norm --frames`. The rest, each in one
  named class: J (788, of them 76 merged-stream documents printed after
  the filing and 108 with K's files too), K (16 in stdout or stderr, 288
  in written files: the rewrapped header comments, and the `.log`,
  `.aux` and TeX-error line numbers the extra comment line shifts; 12
  where a TeX error's line number moved), G (68), the topics refusal
  (4), traceback frames (44), a warning's location line naming the
  module's new path (20), `doctor`'s webapp-build line (4), the topic
  app's comments (8), and run-to-run noise that two runs of one commit
  show as well: an interrupt's landing point (12), pandoc's temporary
  CSL path in a `.docx` (8), a dossier archive's compressed size (2),
  and a LuaLaTeX `.log` listed as rewritten in one run only (8). Ledger
  rows and Chroma records are identical in all 68 runs.

Proof, on f2ce15148 and the head: 12,057 test IDs before and 12,077
after; 12 removed (the scaffolding above) and 32 new. 12,048 passed and
9 skipped before, 12,068 and 9 after, 100% line and branch on both; for
`-m "not slow"` with `coveragerc-windows.toml`, 11,643 and 11,663, 100%
on both. The parser dump and the `--help` import set are identical; the
wheel's 1,265 files are the same but for the `dist-info` directory's
version. The ratchet's tree, base to head: `core writes to a standard
stream` held `logging_setup` and `_annotate` and now holds nothing. The
CLI harness of S12 (1,558 invocations): from one checkout path 1,462
byte-identical and 96 differing only in the version string, from an
install of each wheel 1,552 and 6; no other difference.
`check_local.sh` is green and `uv lock --check` passes.

Lessons for the release:

- The release notes owe the reader J's field table, the review aids'
  JSON printing after the filing on a merged stream, and the two
  refusals that replaced tracebacks.
- #1283 is still open, so the epic's first box stays unticked until it
  closes.
- The harnesses are in the scratchpad's `s14/`: `cap.sh` and `helps.py`
  (S12's), `ec2.sh`, `classify_epic.py` (C2 classes),
  `c3/run.sh` with every slice's sample script and `c3/cmp_c3.py` (C3
  classes, per invocation and per written file).

### install flush (7.4.1, with #1283 PR 4)

Output-changing, decided by the owner after S13. Opened as #1330 for
7.3.41, which J took; bundled into #1283's PR 4 at the owner's request,
as one commit (the fix with its test), with PR 4's bump.
`cli/install.py`'s `render_event` prints the "About to run" line with
`flush=True`, so it reaches a block-buffered stdout before the child
starts; the core still touches no stream, and the child's output is
still inherited. `docs/CLI.md` does not describe the line, so it is
unchanged. The new test runs `python -m chitragupta install os-deps`
and `python -m chitragupta.install os-deps` as real subprocesses with
stdout piped, `PYTHONUNBUFFERED` unset and a fake `bash` and `apt-get`
on `PATH`, exiting 0 and 3, and asserts the line comes first; it was
red before the fix and skips on Windows, where the fakes (POSIX shell
scripts) cannot run.

Proof on #1330's branch, from 602a3532f: 11,980 passed and 9 skipped
before, 11,984 and 9 after, 100% line and branch on both, and a harness
of 120 `install` runs (`os-deps`, `gpu-torch` and `enrich`, five forms,
four stdout modes) in which only the piped and merged runs without
`PYTHONUNBUFFERED` of `os-deps` and `enrich` changed, the line moving
from last to first. On PR 4's branch, `python -m chitragupta install
os-deps` with a fake `bash` exiting 3 and stdout to a file printed the
line after the child's two lines before the commit and before them
after it, with exit 3 and empty stderr both times.
