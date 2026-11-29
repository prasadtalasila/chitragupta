# PL-2: move the core into `chitragupta/core/`, grouped by layer (#1281)

Status: **design, for the owner's review.** Written 2026-11-28 on
`origin/main` at 5603ea4a7 (#1285, the import-direction ratchet).
Epic #1278, step 2 of 5: after #1282, before #1279 and #1280.

**Written for** whoever implements #1281, one PR at a time, and for the
owner reviewing those PRs. It says where each of the 142 entries under
`chitragupta/` goes, what breaks silently when a module path changes, in
which order the PRs land, and how each PR proves it changed nothing but
paths.

**Assumed:** the eight decisions listed below, the layout in #1274's
owner comment ("Proposed file layout"), and the ratchet as merged in
`tests/test_import_direction_scan.py`.

**Not covered here:** creating `cli/` (#1279), separating argparse and
`print` from the core (#1280), `frontend/` (#1283), and the
"workbench" to "webapp" rename (#1279).

## Intent

Every module sits directly under `chitragupta/` today. After this issue,
the top level shows the three parts and the public entry points, and
nothing else. Modules move whole, with their argparse and `print` calls
still inside; the ratchet's allowlist keeps tracking them for #1280.
No command changes what it computes, writes, refuses, prints or exits
with, and every PR is a PATCH bump.

## Decisions this plan builds on

Made by the owner on 2026-11-28 and not reopened here:

1. Order: #1282 (merged) -> #1281 -> #1279 -> #1280.
2. Internal imports are rewritten in the same PR as the move. No
   re-export from an old path. Absolute imports only (verified: the
   package has 0 relative imports).
3. Every public `python -m` target keeps working: `chitragupta.corpus`,
   `.draft`, `.review`, `.enrich`, `.figure`, `.sync`, `.doctor`,
   `.init`. A package that moves into `core/` leaves a top-level `.py`
   shim, listed in the ratchet's `SHIMS` and held to its shim rule.
4. Exception to 2: every module path a shipped hook or skill script
   imports keeps importing, without a second module object.
5. Tests mirror the package: `tests/core/<layer>/`, `tests/cli/<layer>/`,
   `tests/webapp/`, `tests/feature-parity/`; the topic app's
   `node --test` files move to `tests/topic_app/`. A test moves in the
   PR that moves its subject.
6. Skill text naming `chitragupta.retrieval` or
   `chitragupta.ledger_refusals` names the CLI command instead, and a
   test that scans `.claude/` enforces it.
7. `config.py`'s three `PACKAGE_ROOT.parent` uses resolve the same paths
   from a checkout and from an installed wheel, shown by tests.
8. PATCH bumps only; 100% line and branch coverage on Linux and Windows;
   `scripts/check_local.sh` green on every PR.

## How this was measured

**Verified by running a script** (all on 5603ea4a7, scripts kept in the
session scratchpad, not committed):

- The import graph: an `ast` walk over all 376 `.py` files under
  `chitragupta/`, collapsing each file to its top-level entry, with
  imports inside functions included and string module names (the
  `importlib` tables) counted as edges. Each entry's destination comes
  from which layers import it, as described in section A.
- The test classification: an `ast` walk over the 322 `.py` files in
  `tests/`, recording what each imports, its subject, and which of its
  `chitragupta.*` strings sit in which call.
- Every count of strings, path lookups and `python -m` targets below,
  by `ast` or `git grep`, with the command's scope stated beside it.
- The ratchet's verdict on each proposed shim: the merged
  `violations()` run on the shim sources with the proposed `LEGACY_CLI`
  and `SHIMS` (section C, "Shims and the ratchet").
- The compatibility alias of Decision 4, and `python -m` on a shim and
  on a submodule of a shim, in a throwaway package.
- The baseline: 11,006 tests collected; a wheel built with
  `uv build --wheel` holds 1,190 entries, one of them a data file inside
  the package (`chitragupta/bib_latex_table.json`).

**Inferred, not run:** the per-PR file counts in section C (computed
from the graph, but no move was performed), whether `--help` stays
byte-identical (it should: `prog_for` reads `sys.argv[0]`'s basename,
which is `review.py` for the shim as it was `__main__.py` for the
package, and neither is a console-script name), and the runtime cost of
the wheel test in CI.

## A. Where every entry goes

### The rule

Layer roots: `corpus.py`, `sync.py` and `enrich/` (corpus), `draft.py`
(draft), `review/` (review), `figure/` (figure), `webapp/`, and the
package-level commands `__main__.py`, `init.py`, `doctor.py`,
`install.py` ("pkg" below). Every other entry takes the layers of the
modules that import it directly. One layer gives that layer's
directory; two or more give shared `core/`. Where #1274's owner comment
names a destination, that destination is pinned before propagation, so
its own imports are placed as the owner's layout implies. "shared" in
the Basis column means "imported by a module that is itself placed in
`core/`".

### Result

| Destination | Entries |
| --- | --- |
| stays at the top level | 7: `__init__.py`, `__main__.py`, `corpus.py`, `draft.py`, `sync.py`, `command_help.py`, `help_format.py` |
| `core/` (shared) | 41, including `doctor.py`, `init.py` and `install.py` |
| `core/corpus/` | 27, including `enrich/`, `discover/`, `pdf_text/` and `bib_latex_table.json` |
| `core/draft/` | 57, including `dossier/`, `spec/`, `unit/`, `registry/`, `render_output/`, `draft_diff/` |
| `core/review/` | 8: `review/` and the seven review-only modules |
| `core/figure/` | 1: `figure/` |
| `webapp/` | 1, unchanged |

Top level afterwards: the 7 that stay, the new shims `review.py`,
`enrich.py`, `figure.py`, `doctor.py`, `init.py` (and `install.py` if
Q3 is accepted), `core/` and `webapp/`. Of the 7, `corpus.py`,
`draft.py` and `sync.py` are the public dispatchers that #1279 turns
into one-line shims, and `__main__.py`, `command_help.py` and
`help_format.py` are what #1279 moves into `cli/`. That is #1281's
first checklist item read with the issue body's own wording ("beside
`corpus.py`, `draft.py` and `sync.py`").

`sync.py` stays whole rather than moving to `core/corpus/`: it is in
`LEGACY_CLI`, it is the module `python -m chitragupta.sync` runs (exit
64), and #1279 already owns splitting its parsing out. Moving it now
would add a shim and a second move of the same file in the next issue,
and buy nothing.

### Where the graph contradicts the owner's layout

The table follows the owner's layout in every case. These pinned
entries are also imported from another layer, so the graph alone would
have put them in shared `core/`:

| Entry | Owner | Also imported by |
| --- | --- | --- |
| `ledger.py` | corpus | 13 draft modules, 2 review, 5 shared |
| `passages.py` | draft | corpus: `enrich/`, `ledger_upsert.py`, `pdf_text/`; review |
| `retrieval.py`, `retrieval_added.py` | draft | corpus: `discover/`; review |
| `citation_gate.py` | draft | corpus: `enrich/`; review; shared |
| `dossier/`, `render_output/` | draft | review, shared (and figure, for `render_output/`) |
| `spec/`, `unit/`, `style_check.py`, `style_exceptions.py` | draft | review |
| `references.py` | draft | shared (`evidence_appendix.py`) |
| `bib_collections.py`, `bib_names.py` | corpus | draft (`dossier/`), shared |
| `review/` | review | draft (`dossier/_archive.py`), figure |
| `figure/` | figure | draft (`render_output/`) |
| `enrich/` | corpus | shared (`overlap_chroma.py`) |
| `install.py` | `cli/` (c1274) | 8 core modules use its install hints; placed in `core/` (Q3) |

Most of these are a later layer reading an earlier one, which the
layout expects. Three run the other way, from corpus into draft:
`passages.py` (imported by `pdf_text/`, `ledger_upsert.py` and
`enrich/`), `retrieval*.py` (by `discover/`) and `citation_gate.py` (by
`enrich/`). The ratchet has no rule between `core/` subpackages, so
nothing fails either way; Q4 asks whether to keep them as the owner
placed them.

### Data files

One data file sits inside the package: `bib_latex_table.json`, read
only by `bib_latex.py:26` as `Path(__file__).with_name(...)`. It moves
beside `bib_latex.py` into `core/corpus/` in the same commit, and
nothing else names it (`git grep`). poetry-core ships every file under
`chitragupta/` (`packages = [{ include = "chitragupta" }]`), so the
wheel picks it up at the new path with no config change; the wheel diff
in section C proves it. `assets/`, `.claude/` and the rest are installed
beside the package, not in it, and do not move.

### The full table

"pkg" is the package-level commands; "shared" is a module placed in
`core/`. Notes name what section B handles for that entry.

| # | Entry | Destination | Basis |
| --- | --- | --- | --- |
| 1 | `__init__.py` | top level | stays (gains the `__getattr__` alias, see Decision 4) |
| 2 | `__main__.py` | top level | stays; #1279 moves the command tree to `cli/main.py` |
| 3 | `_abstract.py` | `core/draft/` | graph: imported by draft |
| 4 | `_atomic_write.py` | `core/` | owner (c1274) |
| 5 | `_braced_keys.py` | `core/draft/` | graph: imported by draft |
| 6 | `_code_regions.py` | `core/` | graph: imported by draft, review |
| 7 | `_json_cache.py` | `core/draft/` | graph: imported by draft |
| 8 | `_markdown_inert.py` | `core/draft/` | graph: imported by draft |
| 9 | `_markdown_inline.py` | `core/draft/` | graph: imported by draft |
| 10 | `_markdown_lines.py` | `core/draft/` | graph: imported by draft |
| 11 | `_markdown_marks.py` | `core/draft/` | graph: imported by draft |
| 12 | `_pandoc_cites.py` | `core/draft/` | graph: imported by draft |
| 13 | `_passage_records.py` | `core/draft/` | graph: imported by draft |
| 14 | `_passage_sidecar.py` | `core/draft/` | graph: imported by draft |
| 15 | `_passage_words.py` | `core/draft/` | graph: imported by draft |
| 16 | `_private_use.py` | `core/` | graph: imported by review, shared |
| 17 | `_reference_cut.py` | `core/draft/` | graph: imported by draft |
| 18 | `_tex_comments.py` | `core/` | graph: imported by draft, figure, review |
| 19 | `_tokens.py` | `core/draft/` | graph: imported by draft |
| 20 | `acronyms.py` | `core/draft/` | graph: imported by draft |
| 21 | `bib_collections.py` | `core/corpus/` | owner (c1274). **Graph contradicts**, also imported by draft: `dossier`; shared: `collection_filter` |
| 22 | `bib_comments.py` | `core/corpus/` | owner (c1274) |
| 23 | `bib_escapes.py` | `core/corpus/` | owner (c1274) |
| 24 | `bib_integrity.py` | `core/corpus/` | owner (c1274) |
| 25 | `bib_latex.py` | `core/corpus/` | owner (c1274). Reads `bib_latex_table.json` beside it |
| 26 | `bib_latex_table.json` | `core/corpus/bib_latex_table.json` | data: read only by `bib_latex.py` via `Path(__file__).with_name(...)`; moves beside it |
| 27 | `bib_names.py` | `core/corpus/` | owner (c1274). **Graph contradicts**, also imported by shared: `references_ieee` |
| 28 | `bib_parse.py` | `core/corpus/` | owner (c1274). `getLogger(__name__)`: pin the name |
| 29 | `bib_reader.py` | `core/corpus/` | owner (c1274) |
| 30 | `bib_tables.py` | `core/corpus/` | owner (c1274) |
| 31 | `chroma_paging.py` | `core/` | graph: imported by corpus, shared |
| 32 | `citation_gate.py` | `core/draft/` | owner (c1274). **Graph contradicts**, also imported by corpus: `enrich`; review: `review`; shared: `evidence_appendix`, `references_section` |
| 33 | `citation_gate_report.py` | `core/draft/` | graph: imported by draft |
| 34 | `citekey_safety.py` | `core/` | graph: imported by corpus, draft, review, shared |
| 35 | `collection_filter.py` | `core/` | graph: imported by corpus, draft |
| 36 | `command_help.py` | top level | stays; #1279 moves it to `cli/` |
| 37 | `config.py` | `core/` | owner (c1274). `PACKAGE_ROOT` from `__file__` |
| 38 | `config_enrich.py` | `core/` | graph: imported by shared |
| 39 | `config_load.py` | `core/` | graph: imported by shared |
| 40 | `config_path.py` | `core/` | graph: imported by figure, shared |
| 41 | `corpus.py` | top level | stays (dispatcher, LEGACY_CLI); #1279 makes it a shim |
| 42 | `dedup.py` | `core/corpus/` | owner (c1274) |
| 43 | `developer_skills.py` | `core/` | graph: imported by pkg. `scripts/release.py:77` loads it by file path |
| 44 | `discover/` | `core/corpus/` | owner (c1274) |
| 45 | `doctor.py` | `core/doctor.py` + shim `doctor.py` | graph: only `__main__` (string); `python -m chitragupta.doctor` in docs/WINDOWS.md:99. c1274 puts it in `cli/` (#1280 splits it) |
| 46 | `dossier/` | `core/draft/` | owner (c1274). **Graph contradicts**, also imported by review: `overlap_embed_scope`, `overlap_segments`, `review`; shared: `evidence_appendix` |
| 47 | `draft.py` | top level | stays (dispatcher, LEGACY_CLI); #1279 makes it a shim |
| 48 | `draft_diff/` | `core/draft/` | owner (c1274) |
| 49 | `draft_figures.py` | `core/draft/` | graph: imported by draft |
| 50 | `enrich/` | `core/corpus/enrich/` + shim `enrich.py` | owner; graph: also imported by shared (`overlap_chroma`) |
| 51 | `entailment.py` | `core/review/` | graph: imported by review |
| 52 | `evidence_appendix.py` | `core/` | graph: imported by draft, review |
| 53 | `figure/` | `core/figure/` + shim `figure.py` | owner; graph: also imported by draft (`render_output`) |
| 54 | `gate_liveness.py` | `core/draft/` | graph: imported by draft |
| 55 | `help_format.py` | top level | stays; #1279 moves it to `cli/` |
| 56 | `hook_launchers.py` | `core/` | graph: imported by draft, shared. Imported by a shipped hook or script: `__getattr__` alias; `__file__` lookup |
| 57 | `import_probe.py` | `core/` | graph: imported by shared |
| 58 | `init.py` | `core/init.py` + shim `init.py` | graph: only `__main__` (string); `python -m chitragupta.init` in bench/bench_skill_harnesses.py:221. c1274: `cli/`. `__file__` lookup |
| 59 | `install.py` | `core/install.py` (+ shim `install.py`, Q3) | graph: imported by corpus, draft, review, pkg (8 core modules use its hints). **Contradicts** c1274's `cli/install.py`. `__file__` lookup |
| 60 | `launcher_configs.py` | `core/` | graph: imported by draft, pkg. Imported by a shipped hook or script: `__getattr__` alias |
| 61 | `ledger.py` | `core/corpus/` | owner (c1274). **Graph contradicts**, also imported by draft: 13 modules; review: `overlap_embed_scope`, `review`; shared: 5 modules |
| 62 | `ledger_bib_fields.py` | `core/corpus/` | graph: imported by corpus |
| 63 | `ledger_citable.py` | `core/` | graph: imported by corpus, draft |
| 64 | `ledger_cli.py` | `core/corpus/` | graph: imported by corpus. LEGACY_CLI: #1279 moves it to `cli/` |
| 65 | `ledger_paths.py` | `core/` | owner (c1274) |
| 66 | `ledger_refusals.py` | `core/corpus/` | graph: imported by corpus |
| 67 | `ledger_tables.py` | `core/` | graph: imported by corpus, draft, shared |
| 68 | `ledger_upsert.py` | `core/corpus/` | graph: imported by corpus |
| 69 | `logging_setup.py` | `core/corpus/` | graph: imported by corpus |
| 70 | `overlap_align.py` | `core/review/` | graph: imported by review |
| 71 | `overlap_chroma.py` | `core/` | graph: imported by corpus, review |
| 72 | `overlap_embed.py` | `core/review/` | graph: imported by review |
| 73 | `overlap_embed_scope.py` | `core/review/` | graph: imported by review |
| 74 | `overlap_index.py` | `core/` | graph: imported by draft, review, shared |
| 75 | `overlap_index_corpus.py` | `core/` | graph: imported by shared |
| 76 | `overlap_index_doc.py` | `core/` | graph: imported by shared |
| 77 | `overlap_index_ledger.py` | `core/` | graph: imported by shared |
| 78 | `overlap_index_query.py` | `core/` | graph: imported by shared |
| 79 | `overlap_segments.py` | `core/review/` | graph: imported by review |
| 80 | `overlap_skipgram.py` | `core/` | graph: imported by draft, review |
| 81 | `overlap_source_text.py` | `core/review/` | graph: imported by review |
| 82 | `page.py` | `core/` | graph: imported by draft, figure |
| 83 | `passage_diff.py` | `core/review/` | graph: imported by review |
| 84 | `passages.py` | `core/draft/` | owner (c1274). **Graph contradicts**, also imported by corpus: `enrich`, `ledger_upsert`, `pdf_text`; review: `overlap_segments`, `review` |
| 85 | `pdf_fonts.py` | `core/` | graph: imported by draft, figure, pkg, review |
| 86 | `pdf_text/` | `core/corpus/` | graph: imported by corpus |
| 87 | `porter_stemmer.py` | `core/` | graph: imported by shared |
| 88 | `progname.py` | `core/` | graph: imported by corpus, draft, figure, pkg, review, shared, webapp |
| 89 | `programs.py` | `core/` | graph: imported by corpus, draft, figure, pkg, review, shared |
| 90 | `quote_spans.py` | `core/` | graph: imported by draft, review |
| 91 | `reference_entries.py` | `core/` | graph: imported by corpus, draft, shared |
| 92 | `references.py` | `core/draft/` | owner (c1274). **Graph contradicts**, also imported by shared: `evidence_appendix` |
| 93 | `references_ieee.py` | `core/` | graph: imported by shared |
| 94 | `references_renumber.py` | `core/draft/` | graph: imported by draft |
| 95 | `references_section.py` | `core/` | graph: imported by draft, review |
| 96 | `registry/` | `core/draft/` | owner (c1274) |
| 97 | `render_output/` | `core/draft/` | owner (c1274). **Graph contradicts**, also imported by figure: `figure`; review: `review`; shared: `evidence_appendix` |
| 98 | `reranker.py` | `core/corpus/` | graph: imported by corpus |
| 99 | `retrieval.py` | `core/draft/` | owner (c1274). **Graph contradicts**, also imported by corpus: `discover`; review: `review` |
| 100 | `retrieval_added.py` | `core/draft/` | owner (c1274). **Graph contradicts**, also imported by corpus: `discover`; review: `review` |
| 101 | `retrieval_cache.py` | `core/draft/` | owner (c1274) |
| 102 | `retrieval_cli.py` | `core/draft/` | owner (c1274). LEGACY_CLI: #1279 moves it to `cli/` |
| 103 | `retrieval_expansion.py` | `core/draft/` | owner (c1274) |
| 104 | `retrieval_iterative.py` | `core/draft/` | owner (c1274) |
| 105 | `retrieval_passages.py` | `core/draft/` | owner (c1274) |
| 106 | `retrieval_passages_cache.py` | `core/draft/` | owner (c1274) |
| 107 | `retrieval_passages_cli.py` | `core/draft/` | owner (c1274). LEGACY_CLI: #1279 moves it to `cli/` |
| 108 | `retrieval_scoring.py` | `core/draft/` | owner (c1274) |
| 109 | `retrieval_spelling.py` | `core/draft/` | owner (c1274) |
| 110 | `retrieval_tables.py` | `core/draft/` | owner (c1274) |
| 111 | `review/` | `core/review/` + shim `review.py` | owner; graph: also imported by draft (`dossier/_archive.py`) and figure |
| 112 | `runlock.py` | `core/` | owner (c1274) |
| 113 | `seed_topics.py` | `core/corpus/` | graph: imported by corpus |
| 114 | `sentences.py` | `core/` | graph: imported by corpus, draft, review |
| 115 | `spec/` | `core/draft/` | owner (c1274). **Graph contradicts**, also imported by review: `review` |
| 116 | `style_acronym_case.py` | `core/draft/` | owner (c1274) |
| 117 | `style_acronym_drift.py` | `core/draft/` | owner (c1274) |
| 118 | `style_bare_citekeys.py` | `core/draft/` | owner (c1274) |
| 119 | `style_check.py` | `core/draft/` | owner (c1274). **Graph contradicts**, also imported by review: `review` |
| 120 | `style_elements.py` | `core/draft/` | owner (c1274) |
| 121 | `style_equations.py` | `core/draft/` | owner (c1274) |
| 122 | `style_exceptions.py` | `core/draft/` | owner (c1274). **Graph contradicts**, also imported by review: `review` |
| 123 | `style_figures.py` | `core/draft/` | owner (c1274) |
| 124 | `style_headings.py` | `core/draft/` | owner (c1274) |
| 125 | `style_language.py` | `core/draft/` | owner (c1274) |
| 126 | `style_latex.py` | `core/draft/` | owner (c1274) |
| 127 | `style_quotes.py` | `core/draft/` | owner (c1274) |
| 128 | `style_report.py` | `core/draft/` | owner (c1274) |
| 129 | `style_rules.py` | `core/draft/` | owner (c1274) |
| 130 | `style_tables.py` | `core/draft/` | owner (c1274) |
| 131 | `style_typeset.py` | `core/draft/` | owner (c1274) |
| 132 | `style_vendored.py` | `core/draft/` | owner (c1274) |
| 133 | `sync.py` | top level | stays (LEGACY_CLI; `python -m chitragupta.sync` refuses with 64); #1279 moves it |
| 134 | `sync_decide.py` | `core/corpus/` | graph: imported by corpus |
| 135 | `sync_pool.py` | `core/corpus/` | graph: imported by corpus |
| 136 | `sync_renames.py` | `core/corpus/` | graph: imported by corpus |
| 137 | `sync_report.py` | `core/corpus/` | graph: imported by corpus |
| 138 | `sync_residue.py` | `core/corpus/` | graph: imported by corpus |
| 139 | `tex_engine.py` | `core/` | graph: imported by draft, figure, review |
| 140 | `tldr.py` | `core/draft/` | owner (c1274) |
| 141 | `unit/` | `core/draft/` | owner (c1274). **Graph contradicts**, also imported by review: `review` |
| 142 | `webapp/` | `webapp/` (unchanged) | - |

## B. Everything that resolves a path or a module name as a string

A rename updates none of these. Each is listed with the PR (section C)
that changes it.

### `__file__` and package-root lookups in `chitragupta/`

| Where | What | Fix, and in which PR |
| --- | --- | --- |
| `config.py:35` | `PACKAGE_ROOT = Path(__file__).resolve().parent` | S6b: `PACKAGE_ROOT = Path(chitragupta.__file__).resolve().parent`, so it still names `chitragupta/` from any depth, and #1279 cannot move it again |
| `config.py:48` | `shipped()` returns `PACKAGE_ROOT.parent.joinpath(...)` | unchanged once `PACKAGE_ROOT` is; pinned by the S1 tests |
| `config.py:80` | `discover_project_root()`'s beside-the-package fallback | as above |
| `config.py:87` | `PROJECT_ROOT = discover_project_root() or PACKAGE_ROOT.parent` | as above |
| `config.py:345-346` | `"chitragupta.config_enrich" in sys.modules` and `importlib.reload(sys.modules[...])` | S6b. **Silent if missed**: the reload stops happening and nothing fails |
| `hook_launchers.py:33` | `Path(__file__).resolve().parent.parent` as the root fallback | S6a: anchor on `chitragupta.__file__` as for `config.py` |
| `install.py:27-31` | `PACKAGE_ROOT`, `SOURCE_ROOT`, then `SCRIPT = SOURCE_ROOT / "scripts" / "install_full_pipeline.sh"` | S6a, same anchor |
| `init.py:27-28` | `PACKAGE_ROOT`, `SOURCE_ROOT` (used at 146, 191, 197, 221, 229, 244, 246, 250) | S6a, same anchor |
| `bib_latex.py:26` | `Path(__file__).with_name("bib_latex_table.json")` | S5: the JSON moves with it, no edit |
| `import_probe.py:57` | `Path(__file__).resolve().is_relative_to(root)` | none: still inside the checkout at any depth |

### Module names as strings in `chitragupta/`

| Where | What | Fix |
| --- | --- | --- |
| `__main__.py:50-53` | `LAYERS`: `chitragupta.corpus`, `.draft`, `.review.__main__`, `.enrich.__main__` | `.review.__main__` and `.enrich.__main__` follow the move (S3, S5); `corpus`, `draft` stay |
| `__main__.py:62-66` | `COMMANDS`: `chitragupta.init`, `.doctor`, `.install`, `.figure.__main__`, `.webapp.__main__` | rewritten to the `core/` paths in S2 and S6a; `webapp` stays |
| `corpus.py:53-56` | `VERBS`: `chitragupta.sync`, `.ledger_cli`, `.seed_topics`, `.discover` | the last three follow S5; `sync` stays |
| 13 `getLogger("chitragupta.…")` literals | `enrich/` (10), `sync.py`, `sync_pool.py:23`, `ledger_upsert.py:27` | **kept**: logger names appear in the log file through `%(name)s` (`logging_setup.py:161`) |
| `bib_parse.py:30` | `logging.getLogger(__name__)` | S5: pin to `"chitragupta.bib_parse"`, or the log line's name changes; `tests/test_bib_parse.py:137` names it too |
| 14 command strings in `review/` | `["python", "-m", "chitragupta.review", …]` | **kept**: public entry point, served by the shim |
| `retrieval.py:256-262` | PEP 562 `__getattr__` importing `retrieval_cli` lazily | an ordinary import statement; the rewriter handles it in S4a |

### Outside `chitragupta/`

| Where | What | Fix |
| --- | --- | --- |
| `.claude/hooks/session_start_hook.py:76` | `from chitragupta import launcher_configs` | S6a: Decision 4's alias keeps old scaffolds working; this file names the new path |
| `scripts/install_full_pipeline.sh:680` | embedded `from chitragupta import hook_launchers` | S6a. **Silent if missed**: stderr goes to `/dev/null` and the function returns 0, so the hook-launcher warning never appears |
| `.github/workflows/ci.yml:149` | `from chitragupta import hook_launchers` | S6a |
| `scripts/release.py:77-78` | loads `chitragupta/developer_skills.py` by file path | S6a |
| `.claude/agents/deep-research-interviewer.md:46`, `docs/CORPUS-SEARCH.md:349` | `python -c "from chitragupta.enrich import embed_index; …"` | S5, see Q5. Breaks once `chitragupta.enrich` is a module |
| `.claude/skills/draft-reviser/SKILL.md:217` and its two harness copies, `.claude/agents/deep-research-writer.md:102`, `.claude/agents/peer-reviewer.md:39` | `chitragupta.enrich.embed_index.search()` named as an alternative | S5, see Q5 |
| five skill descriptions, three copies each; `.claude/agents/deep-research-interviewer.md:82`, `.claude/agents/deep-research-writer.md:129` | `chitragupta.retrieval` / `chitragupta.retrieval.search()` | S4a, Decision 6 |
| `.claude/hooks/citation_gate_hook.py:75`, `session_start_hook.py:95`, `docs/HOOKS.md:433` | comments naming `chitragupta.ledger_refusals.EXIT_UNREADABLE` | S4a: reworded to "the gate's exit 3", so the `.claude/` scan can land there |
| `.claude/hooks/session_start_hook.py:79` | comment naming `chitragupta.launcher_configs` | S4a, reworded for the same reason |
| `tests/webapp/browser_smoke.test.js:54` | spawns Python with `from chitragupta.discover import _app` | S5 |
| `bench/bench_skill_harnesses.py:221` | `"-m", "chitragupta.init"` | none: served by the `init.py` shim |
| `docs/WINDOWS.md:99` | `python -m chitragupta.doctor` | none: served by the `doctor.py` shim |
| 44 of 52 `bench/*.py` | import internal modules (`chitragupta.retrieval`, `.enrich.embed_index`, `.discover._data`, …) | rewritten with the code in each PR; nothing runs them in CI, so a miss fails only on the next bench run |
| `bench/skill_commands.py:55` | `f"chitragupta.{module}"` after `-m` | none: entry points only |

### Configuration and tooling

| File | Finding |
| --- | --- |
| `pyproject.toml:75-76` | console scripts point at `chitragupta.__main__:main`, which stays: no change |
| `pyproject.toml:79` | `packages = [{ include = "chitragupta" }]` takes subpackages: no change |
| `pyproject.toml:149-151` | `testpaths = ["tests"]` collects subdirectories; `pythonpath = ["."]` still needed: no change |
| `pyproject.toml:158-163`, `coveragerc-windows.toml` | `source = ["chitragupta", …]` takes subpackages; `omit = ["*/enrich/__init__.py"]` still matches `core/corpus/enrich/__init__.py` and not the `enrich.py` shim: no change; `tests/test_coverage_configs_agree.py` keeps the two in step |
| `pyproject.toml:183-184` | ruff's `"__init__.py"` per-file ignore is a basename pattern: no change |
| `.pylintrc` | three comments name test files; no path-keyed setting: no change |
| `code-standards-register.toml:45` | `chitragupta/retrieval.py::_windows` (C1 debt): S4a, with `docs/TECHNICAL-DEBT.md`, which `tests/test_technical_debt_scan.py:11` matches against it |
| `scripts/code_standards.py:57-58` | roots are directory names: no change |
| `scripts/check_local.sh:138-140` | pylint and ruff take directories: no change |
| `scripts/check_local.sh:147`, `.github/workflows/ci.yml:215-219` | `tests/webapp/*.test.js`: S1 makes it `tests/topic_app/*.test.js` |
| `package.json` | names no test path (verified): no change, despite Decision 5's mention |
| `sonar-project.properties` | `sonar.exclusions=tests/**`, `sonar.tests=tests`: no change |
| `codecov.yml` | no paths: no change |
| `mkdocs.yml:89-90` | excludes `/chitragupta/` and `/tests/` whole: no change |
| `tests/test_import_direction_scan.py` | `LEGACY_CLI` (19 paths), `ALLOWLIST` (4 rules, 134 paths), and example paths in its own tests: edited in every PR |

### Strings in tests

Counted by `ast` over `tests/*.py`, classified by the call they sit in:

| Kind | Count | Action |
| --- | --- | --- |
| `monkeypatch.setattr("chitragupta.…")` | 16 in 6 files (`conftest.py` 3, `test_evidence_appendix.py` 3, `test_figure_sync.py` 3, `test_registry_index_cli.py` 3, `test_registry_pages.py` 3, `test_registry_symbols.py` 1) | rewritten with their module; a miss fails loudly at the `setattr` |
| `monkeypatch.setitem/delitem(sys.modules, "chitragupta.…")` | 3 in 2 files (`test_hook_modules.py:375-376`, `test_package_entrypoint.py:157`) | rewritten; **a miss passes silently** |
| other module-path strings | 33 in 14 files: `sys.modules` membership checks, import-boundary lists (`test_render_output_math*.py`), `test_layer_imports.py`, `test_help_format.py:67-69` | rewritten; **most pass silently when missed**, see "Guard tests" below |
| strings naming a module that stays (`__main__`, `webapp`, `help_format`, …) | 14 in 5 files | none |
| arguments after `"-m"` | 65 in 13 files | kept: entry points |
| logger names | 4 in 2 files | kept |
| f-strings building a module name | 6: `test_corpus_entrypoint.py:60`, `test_draft_entrypoint.py:70`, `test_package_entrypoint.py:89` (all after `-m`), `test_render_output_errors.py:35`, `test_review_entrypoint.py:75`, `test_review_formats_help.py:28` | each decided by hand and listed in the PR |
| Vale rule names (`chitragupta.DefectMarkers`, `chitragupta.Acronyms`, …) | about 100 | **never touched**: they name a Vale style, not a module; the rewriter only rewrites names its mapping holds |

Path strings: 42 `REPO_ROOT / "chitragupta" / …` chains in 24 test
files, and 196 `"chitragupta/…"` literals in 9 files (182 of them in
the ratchet's own sets).

### Prose

`chitragupta/<module>` paths are named 341 times in 51 `docs/*.md`
files, 571 times across all `.md` outside `plans/`, and 405 times in
comments and docstrings under `chitragupta/`, `scripts/`, `tests/`,
`.claude/hooks/` and `bench/`. Four Mermaid sources name a module
(`grobid-stage`, `ladders-pipeline`, `prompts-single-context`,
`t1-discovery-ladder`) and three of their SVG exports carry the text;
`tests/test_diagrams_in_sync.py` checks the export against the source.
`plans/` and `bench/results/` are history and are not rewritten.

### Behaviour that changes for a non-command

`python -m chitragupta.review.<aid>` and
`python -m chitragupta.enrich.docling_parse` import a module and exit 0
today (`docs/ARCHITECTURE.md:331`, `chitragupta/review/__main__.py:9`,
`tests/test_command_depth_scan.py`). Once `chitragupta.review` and
`chitragupta.enrich` are modules, the same commands exit 1 with
"`__path__` attribute not found" (verified on a prototype). See Q6.

## C. The PR sequence

### The slices

| PR | Moves | Tests moved | Shims | Config and docs touched | Files, roughly |
| --- | --- | --- | --- | --- | --- |
| S1 | nothing in `chitragupta/` | the 27 files of `tests/webapp/` (`node --test` files, case files, fixtures) to `tests/topic_app/`; 6 `test_webapp_*.py` to `tests/webapp/` | none | `ci.yml`, `check_local.sh`, 5 docs, `scripts/webapp_code_standards.js` comments, `code-standards-register.toml` comment | 75 (33 pure renames) |
| S2 | `figure/` -> `core/figure/` | 28 to `tests/core/figure/`, 5 of them on the allowlist | `figure.py` | ratchet sets; `docs/ARCHITECTURE.md` | 90 |
| S3 | `review/` and 7 review-only modules -> `core/review/` | 31 to `tests/core/review/`, 1 to `tests/cli/review/` | `review.py` | ratchet sets and examples; `ARCHITECTURE.md:331`; `test_command_depth_scan.py` messages | 200 |
| S4a | 51 draft modules (retrieval, gate, style, references, markdown helpers) -> `core/draft/` | about 36 | none | skill descriptions (15 lines in 3 trees), 2 agent files, 3 hook comments, `docs/HOOKS.md:433`, the new `.claude/` scan test, C1 register and `TECHNICAL-DEBT.md`, 3 diagrams | 270 |
| S4b | `dossier/`, `spec/`, `unit/`, `registry/`, `render_output/`, `draft_diff/` -> `core/draft/` | about 61 | none | ratchet sets (`_cli` paths in `LEGACY_CLI`) | 290 |
| S5 | 27 corpus entries incl. `enrich/`, `discover/`, `pdf_text/`, `ledger*.py`, `bib_*.py`, `sync_*.py` -> `core/corpus/` | about 54 | `enrich.py` | ratchet rule change 1; `bib_parse` logger; embed_index text (Q5); `browser_smoke.test.js:54`; 1 diagram | 380 |
| S6a | 37 shared modules plus `doctor.py`, `init.py`, `install.py` -> `core/` | about 29 | `doctor.py`, `init.py` (`install.py`, Q3) | ratchet rule change 2; the alias in `__init__.py`; hook, `install_full_pipeline.sh`, `ci.yml:149`, `release.py:77` | 290 |
| S6b | `config.py`, `config_enrich.py`, `config_load.py`, `config_path.py` -> `core/` | 2 | none | `PACKAGE_ROOT`; the top-level listing test; the layout table in `ARCHITECTURE.md` | 280 |

The file counts add the moved files, the moved tests, the Python files
whose imports change (in `chitragupta/`, `tests/`, `bench/`, `scripts/`
and `.claude/hooks/`) and the text files that name a moved path. They
are computed from the graph, not from a performed move, and the text
counts are an upper bound.

### Why this order

- **S1 first, and it moves no code.** It lands every guard that later
  PRs must keep green while the code still sits where it does today:
  the entry-point collector, the package-path tests of Decision 7, the
  alias test of Decision 4, and the flat-scan fixes. A guard written
  after a move can only show what the code does now; written before, it
  pins what it did. It also frees `tests/webapp/` for the Python tests.
- **S2 is the pilot.** `figure/` is the smallest entry that exercises
  every mechanism once: a package move, a shim, a `LEGACY_CLI` path, a
  test moved to `tests/core/`, a new allowlist rule for tests, the move
  script and the proofs. Only 3 modules in `chitragupta/` import it.
- **S3 to S5 move one layer each**, from the layer nothing else depends
  on towards the one everything reads. Each is reviewable as "this
  layer's directory now exists".
- **Draft is split in two** because it is 57 entries and 135 files;
  the six packages are a natural seam.
- **The shared core goes last**, and `config` alone in S6b. By then
  every other module is at its final path, so S6b's diff is one
  uniform edit per importer (`from chitragupta.core import config`)
  plus `PACKAGE_ROOT`, and the S1 package-path tests guard exactly
  that change. Moving `config` first instead would put the largest,
  riskiest edit before the machinery has been used once.

### What each PR contains, beyond the script's output

| PR | Hand edits |
| --- | --- |
| S1 | `tests/__init__.py` and package `__init__.py` files (section D); bare-name test imports; two flat scanners; `CASES_PATH` in 6 tests; three new guard tests; the move script and its tests |
| S2 | `figure.py` shim; `SHIMS`; the ratchet's example assertions; the new `"tests/core imports cli"` allowlist rule |
| S3 | `review.py` shim; `test_review_entrypoint.py:27,75,78` (f-string and paths); `target_layer("chitragupta.review")` examples; the non-command docs (Q6) |
| S4a | skill and hook text; the `.claude/` scan test; register entry; diagrams re-rendered |
| S4b | none expected beyond the script |
| S5 | `enrich.py` shim and shim-rule change 1; `bib_parse` logger name; `test_layer_imports.py:26-32` (its `split(".")[2]` index moves with the depth); the Python embedded in `browser_smoke.test.js:54`; Q5 |
| S6a | `doctor.py`, `init.py` shims and shim-rule change 2; the `__getattr__` alias; the `chitragupta.__file__` anchors; `test_hook_launchers.py`'s expected root; the imports embedded in `install_full_pipeline.sh:680` and `ci.yml:149`; `release.py:77-78` |
| S6b | `PACKAGE_ROOT`; `config.py:345-346`; the checklist test that the top level holds only the listed entries |

### Shims and the ratchet

A shim is a docstring, one import, and the main guard:

```python
"""`python -m chitragupta.review`: the entry point skills and hooks invoke."""

from chitragupta.core.review.__main__ import main

if __name__ == "__main__":
    raise SystemExit(main())
```

Checked with the merged `violations()`, after moving
`chitragupta/review/__main__.py` to `chitragupta/core/review/__main__.py`
inside `LEGACY_CLI`, adding `chitragupta/review.py` to `SHIMS` and
rebuilding `_CLI_MODULES`:

| Shim | Verdict today | Needs |
| --- | --- | --- |
| `review.py` -> `core/review/__main__` | clean | nothing: the target stays in `LEGACY_CLI`, so it is CLI-layer |
| `figure.py` -> `core/figure/__main__` | clean | nothing; `sys.exit(main())` becomes `raise SystemExit(main())`, same exit |
| `enrich.py` -> `core/corpus/enrich/__main__` | "shim does more than delegate" | rule change 1 |
| `doctor.py`, `init.py` -> `core/doctor`, `core/init` | "shim imports outside the cli layer" | rule change 2 |

**Rule change 1: a constant keyword argument.** `python -m
chitragupta.enrich` runs `main(configure_logging=True)`, while
`chitragupta enrich` runs `main()` (`__main__.py:136`). A shim calling
`main()` would stop writing the log file under the module form, which
is a behaviour change. `_delegating_call` today accepts a call with no
arguments at all. The change: accept keywords whose values are
`ast.Constant`, and still reject positional arguments, `**kwargs` and
non-constant values. Verified on the merged code: the relaxed check
passes `main(configure_logging=True)` and still fails `main(1)`,
`main(x=y)` and `main(**kw)`. Why: forwarding a literal flag is still
delegation, and the alternative (a zero-argument wrapper in
`enrich/__main__.py`) adds a function to a module #1279 is about to
move anyway. The planted-violation tests gain the three still-rejected
shapes. `docs/CODE-STANDARDS.md` item 6 says "does more than delegate"
and needs no edit.

**Rule change 2: a named `core/` target, shrinking to empty.**
`doctor.py` and `init.py` are argparse modules on the core allowlist
(they print and import argparse), not `LEGACY_CLI` modules, so their
shims must import `core/`. Add
`SHIM_TARGETS = {"chitragupta/doctor.py": "chitragupta.core.doctor",
"chitragupta/init.py": "chitragupta.core.init"}` and let a shim import
its own listed target (and that module's attributes) besides `cli/`.
Verified: with it, the doctor shim imports nothing outside the allowed
set. Why not list `core/doctor.py` in `LEGACY_CLI` instead: that would
reclassify both modules as CLI, delete their entries from the
`print` and `argparse` allowlists, and take them off #1280's worklist,
which the ratchet must not do. Add a test that `SHIM_TARGETS` holds no
entry whose target is CLI-layer, and a line in
`docs/CODE-STANDARDS.md` item 6: like `ALLOWLIST`, it only shrinks and
is empty when the epic closes (#1279 or #1280 points the two shims at
`cli/`).

Each shim's import line is executed in-process by the S1 entry-point
test (it imports every shim), so coverage stays at 100%; the main guard
is already excluded by `exclude_lines`.

### The alias for shipped hooks (Decision 4)

Every `chitragupta` import a shipped hook, skill script, agent file or
installer has ever run, found by `git log -p --all -- .claude/hooks/
.claude/skills/` and a `git grep` of every non-Python file:

| Import | Shipped in | Covered by |
| --- | --- | --- |
| `from chitragupta import launcher_configs` | `session_start_hook.py`, since #903 | the alias |
| `from chitragupta import hook_launchers` | `session_start_hook.py` from #273 to #903; `install_full_pipeline.sh:680` today; `ci.yml:149` | the alias |
| `from chitragupta.enrich import embed_index` | `.claude/agents/deep-research-interviewer.md:46`, `docs/CORPUS-SEARCH.md:349` | not by the alias: Q5 |
| `from chitragupta import config, context_budget` | an old skill text (added in 6856b74f2) | already broken: `context_budget` no longer exists |

No skill script (`.claude/skills/*/scripts/`, `.agents/`, `.opencode/`,
`.codex/`) imports `chitragupta`; they reach it only through
`python -m chitragupta.<layer>`.

The mechanism, in `chitragupta/__init__.py`:

```python
import importlib

# Hooks scaffolded by an older version import these from the top level,
# and session_start_hook re-raises the ImportError. Kept for good.
_MOVED = {
    "hook_launchers": "chitragupta.core.hook_launchers",
    "launcher_configs": "chitragupta.core.launcher_configs",
}


def __getattr__(name):
    if name in _MOVED:
        return importlib.import_module(_MOVED[name])
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")
```

Verified on a prototype package: `from pkg import launcher_configs`
returns the very object in `sys.modules["pkg.core.launcher_configs"]`,
and no `pkg.launcher_configs` entry is created, so there is one module
object and a `monkeypatch` on it reaches the code. `import
pkg.launcher_configs` still fails, and no shipped file uses that form.
Why this and not the alternatives: a `sys.modules` alias set in
`__init__.py` would import both modules on every `import chitragupta`,
including the hook's bare `-c "import chitragupta"` probe; a
meta-path finder would overwrite the real module's `__spec__` on load;
a top-level `hook_launchers.py` re-export would be a second module and
a shim the ratchet forbids. The alias is lazy, costs nothing until
used, and is two names. The ratchet does not see it (it imports by
string), and it is in `core`, which may import `core`.

### The move script

`scripts/core_move.py` lands in S1 with its tests, and reads one data
file, `scripts/core_move.toml`: section A's table as `old -> new` module
pairs per slice, each test file's destination, and a short list of
hand decisions keyed by `file:line` for strings the script will not
guess. Run as `python scripts/core_move.py <slice>`:

1. `git mv` each entry, creating empty `__init__.py` files for new
   packages (`core/`, `core/<layer>/`, the test directories).
2. Rewrites import statements with `ast` positions and splices text, so
   untouched lines keep their bytes. `from chitragupta import a, b`
   splits into one statement per new parent when `a` and `b` land in
   different packages. The five `import chitragupta.x as y` forms (all
   in tests) are renamed in place.
3. Rewrites string constants and f-string literal parts that equal a
   moved module or start with one plus a dot. It skips the argument
   after `"-m"`, `getLogger(...)` and `logger=` arguments, and refuses
   (exit 1, naming the site) any string that equals a public entry
   point (`chitragupta.review`, `.enrich`, `.figure`, `.doctor`,
   `.init`) unless the decisions file says what it means there.
4. Rewrites `"chitragupta/<old>"` path strings and `REPO_ROOT /
   "chitragupta" / "<old>"` chains in Python, TOML, YAML, shell, JS and
   Markdown, and dotted `chitragupta.<old>` mentions in prose and
   comments except after `-m`, outside `plans/` and `bench/results/`.
   Only names in the mapping are touched, so
   `.opencode/chitragupta/gate.js` and the Vale rule names are left
   alone. Python embedded in shell, YAML or JS strings is not parsed;
   those sites are hand edits, listed per PR above.
5. Moves each test to its destination, rewriting
   `Path(__file__).resolve().parent.parent` to `REPO_ROOT` from
   `tests.conftest` (which already defines it, `conftest.py:345`) and
   sibling test imports to their new `tests.` path.
6. Runs `ruff format` on the Python files it touched. They are already
   formatted (`check_local.sh` checks), so only the edited statements
   change, typically a long `from chitragupta.core.draft… import` that
   now wraps.
7. Prints a report: every edit by category, and every site it refused.

It is deterministic (sorted inputs, no timestamps) and idempotent: a
second run on its own output changes nothing, which is also the check
that no old path is left. A reviewer re-runs it on the PR's base and
compares with the PR's first commit; the hand edits are a second
commit. Squash-merging loses the split on `main`, so the PR description
lists the hand edits. The script is deleted in #1279's last PR (Q9).

### Proving a slice changed nothing but paths

Each PR description carries the output of these, run on base and head:

1. **AST equivalence.** For every Python file the PR changes,
   `ast.dump` of the old file equals that of the new one once module
   names in imports and strings are mapped through the slice's table.
   Files that fail are exactly the hand edits, listed with reasons.
2. **The same tests.** `pytest --collect-only -q` node IDs, with old
   test paths mapped to new ones, are the same set (11,006 on
   5603ea4a7), plus any test the PR adds, listed. Pass, fail and skip
   counts match.
3. **The same CLI.** stdout, stderr and exit code of `chitragupta
   --help`, `cg --help`, `python -m chitragupta --help`, every layer's
   `--help` by both forms, every verb's `--help` from
   `command_help.HELP`, `python -m chitragupta.sync` (exit 64),
   `python -m chitragupta.doctor --help` and `python -m chitragupta.init
   --help`: byte-identical.
4. **The same wheel, renamed.** `uv build --wheel` on base and head;
   map the base file list through the table; the only differences are
   new `__init__.py` files and shims. Today's wheel has 1,190 entries.
5. **The same ratchet.** Every allowlist rule has the same number of
   entries before and after, paths renamed one for one, except the new
   test entries listed in section D.
6. 100% line and branch coverage on Linux and Windows, and
   `scripts/check_local.sh` green.

### Guard tests

A check that asserts something is absent passes when its module name
no longer exists, so a missed rewrite turns it into a test of nothing.
Each PR lists the guard tests whose strings it rewrote and shows, once,
locally, that each still fails on a planted violation (DEVELOPER-AGENTS:
"a guard is tested against the exact shape it was blind to"). The ones
found:

- `test_package_entrypoint.py:146-157`: `'chitragupta.review.__main__'`,
  `.enrich.__main__`, `.figure.__main__` "not in" `sys.modules`, and
  `setitem(sys.modules, "chitragupta.enrich", None)`.
- `test_layer_imports.py:26-45`: the private-`enrich` rule
  (`startswith("chitragupta.enrich.")` and `split(".")[2]`) and the
  `discover` / `references` rule.
- `test_render_output_math.py:295-303`,
  `test_render_output_math_symbols.py:267-271`: import-boundary lists.
- `test_hook_modules.py:375-379`, `test_help_format.py:67-69`,
  `test_seed_topics.py:188`.
- `test_corpus_entrypoint.py:51-59`, `test_draft_entrypoint.py:61-71`,
  `test_review_entrypoint.py:68-80`: "a backing module has no main
  block", by path and by `python -m`.
- `test_import_direction_scan.py`, `test_removed_command_scan.py:17-19`,
  `test_code_standards_scan.py:97-100`, `test_technical_debt_scan.py`.

### New tests, by PR

| PR | Test | Shows |
| --- | --- | --- |
| S1 | `tests/cli/test_python_m_targets.py` | collects every `python -m chitragupta…` in `docs/`, `.claude/`, `.agents/`, `.opencode/`, `.codex/`, `bench/` and the hooks (both the prose form and the `["-m", "chitragupta.x"]` list form), runs each with `--help` and asserts exit 0; a named exclusion list holds the placeholders (`chitragupta.x`, `.a.b`, `.layer.sub`) and the documented non-commands; imports each shim in-process |
| S1 | `tests/core/test_package_paths.py` | `config.shipped()`, `discover_project_root()`'s fallback, `PROJECT_ROOT`, `init.SOURCE_ROOT`, `install.SCRIPT` and `hook_launchers`' fallback from the checkout, and from a wheel built by `uv build --wheel` and installed with `pip install --no-deps --target` into a temporary directory, run in a subprocess from a directory with no `config.toml` (Q8) |
| S1 | `tests/core/test_moved_module_names.py` | `from chitragupta import launcher_configs` and `hook_launchers` resolve; after S6a, to the same objects as their `core/` modules, and `from chitragupta import nothing` still raises `ImportError` |
| S4a | `tests/test_skill_module_names.py` | no file under `.claude/`, `.agents/`, `.opencode/` or `.codex/` names `chitragupta.<x>` where `<x>` is `core` or an entry under `chitragupta/` (read from disk at test time) other than an entry point (`corpus`, `draft`, `review`, `enrich`, `figure`, `sync`, `doctor`, `init`), so `chitragupta.py` in `safe_path.py:37` and the Vale style names pass; Q5's one exemption is named; the scan fails on a planted mention |
| S6b | `tests/core/test_top_level.py` | `chitragupta/` holds exactly the entries section A lists |

## D. Test relocation mechanics

### How pytest finds the moved tests

`rootdir` is the repository (it holds `pyproject.toml`), and
`testpaths = ["tests"]` collects subdirectories already; neither
changes. `tests/conftest.py` stays where it is and applies to every
subdirectory. The move adds no per-layer `conftest.py`: fixtures stay
where they are, and splitting them is not a path change.
`pythonpath = ["."]` stays: it is what makes `chitragupta` (from the
checkout) and `tests` importable.

**`tests/` becomes a package.** S1 adds `tests/__init__.py`, and each
new directory gets an empty `__init__.py` (`tests/core/`,
`tests/core/<layer>/`, `tests/cli/`, `tests/cli/<layer>/`,
`tests/webapp/`). Under pytest's default `prepend` import mode, the
first directory upward without an `__init__.py` is then the repository
root, which is already on `sys.path`, so a test file imports as
`tests.core.draft.test_retrieval`: the same name another test uses to
import it, so there is one module object. Today `tests/conftest.py` is
loaded twice, as `conftest` by pytest and as `tests.conftest` by the
136 files that import helpers from it (verified: two distinct module
objects after a run); the package unifies them.
`--import-mode=importlib` was considered and rejected: a test that
imports another by its `tests.` path would get a second copy of that
module, the very problem Decision 2 avoids for the code.

`tests/feature-parity/` cannot be a package (a hyphen is not an
identifier). No test compares the CLI with the webapp today (verified:
none imports both), so #1281 does not create it; whichever issue adds
the first such test decides between a package-less directory and a
rename.

### Test modules that import each other

- **Bare names, 11 files**, which resolve only because `tests/` is on
  `sys.path` today: `test_annotation_scan.py`,
  `test_import_direction_scan.py` and `test_technical_debt_scan.py`
  (`from test_code_standards_scan import …`); `test_discover_brokerage`,
  `_clusters`, `_compare`, `_groups`, `_hops`, `_path_cli`, `_why`
  (`from test_discover import …`, and `test_enrich_topic_paths`,
  `test_webapp_hypergeometric`); and `test_enrich_docling_crops.py`
  (`import conftest`, then monkeypatches `conftest.FakePdfiumDocument`,
  which works today only because it is pytest's copy). S1 rewrites all
  11 to `tests.` paths.
- **Qualified sibling imports, 32 files** (`from tests.test_discover
  import …`, `tests.test_registry`, `tests.test_review_units`,
  `tests.test_citation_gate_hook`, `tests.test_skill_harness_copies`,
  …): the script rewrites them when either side moves.
- **Helpers stay in `tests/`:** `conftest.py`, `content_guard.py`,
  `ledger_faults.py`, `lock_holder.py`, `skill_text.py`,
  `figure_drawn_fixtures.py`, `unversioned_data_scan.py`, imported by
  136 files as `tests.<helper>`. They sit outside any layer directory,
  so the ratchet does not classify them, and none imports a CLI or
  webapp module.

### Duplicate basenames

None today: all 315 test files share one directory. Moving keeps every
name, so none arises in #1281. With packages, two `test_retrieval.py`
files in `tests/core/draft/` and `tests/cli/draft/` (the shape #1280's
splits produce) are legal.

### Tests that locate files relative to `tests/`

115 test files use `__file__` 128 times. 100 are
`Path(__file__).resolve().parent.parent` (the repository); the script
replaces each, in a file it moves, with `REPO_ROOT` from
`tests.conftest`. The rest are handled by hand:

- `Path(__file__).resolve().parent / "webapp" / "<x>_cases.json"` in
  `test_discover_groups.py:9`, `test_discover_hops.py:11`,
  `test_enrich_topic_brokerage.py:6`, `test_enrich_topic_mcl.py:6`,
  `test_enrich_topic_paths.py:7`, and `REPO_ROOT / "tests" / "webapp"`
  in `test_webapp_hypergeometric.py:8`: S1, to `tests/topic_app/`.
- `Path(<module>.__file__)` lookups in `test_style_check.py`,
  `test_review_agenda.py`, `test_render_output_math*.py`,
  `test_render_output_errors.py` and `test_draft_figures.py` follow
  their module and need nothing. `test_hook_launchers.py` expects
  `Path(hook_launchers.__file__).resolve().parent.parent` to be the
  repository, which is no longer true after S6a: it becomes
  `REPO_ROOT`.
- `tests/fixtures/` is named by path from 8 files
  (`REPO_ROOT / "tests" / "fixtures" / …`) and does not move.

### Scan tests that enumerate `tests/` flat

Two, and both would silently scan fewer files after each move:

- `test_duplicate_helper_scan.py:4,26`: `TESTS.glob("*.py")`, keyed by
  basename.
- `test_subprocess_launch_scan.py:7,149,164`: `TESTS.glob("*.py")` and
  `TESTS / filename`.

S1 changes both to `rglob`, keyed by the path relative to `tests/`, and
adds an assertion that the scan saw a file in a subdirectory. Every
other scanner already uses `rglob` over its root
(`test_code_standards_scan`, `test_coverage_configs_agree`,
`test_bare_launch_scan`, `test_citekey_path`, `test_env_path_list_scan`,
`test_citation_gate_pandoc`, `test_layer_imports`,
`test_install_remedies`, `test_help_format`). Path-keyed entries that
name a test file: `test_removed_command_scan.py:17-19`
(`tests/test_corpus_entrypoint.py` moves) and
`test_code_standards_hook_modules.py:49` (`tests/test_config.py`
moves).

### Where the tests go, and which break their directory's rule

Of 315 test files (plus 7 helpers):

| Destination | Files |
| --- | --- |
| stays in `tests/`: tests of `scripts/`, `.claude/`, skills, docs and packaging (Q7); 65 import nothing from `chitragupta`, and `test_features_doc` and `test_skill_harness_copies` import a module only to read a table | 67 |
| `tests/core/` (shared) | 26 |
| `tests/core/corpus/` | 50 |
| `tests/core/draft/` | 95 |
| `tests/core/review/` | 31 |
| `tests/core/figure/` | 28 |
| `tests/cli/` and `tests/cli/<layer>/`: tests of `__main__`, `corpus.py`, `draft.py`, `sync.py`, `help_format.py` and the `_cli` modules, plus six whose subject is an entry point (`test_cli_help_is_short`, `test_package_entrypoint`, `test_enrich_script`, `test_review_entrypoint`, `test_render_output_cli`, `test_draft_diff_cli`) | 12 |
| `tests/webapp/` | 6 |

`test_webapp_hypergeometric.py` tests a `discover/` function against
the topic app's JavaScript case file and imports nothing from the
webapp, so it goes to `tests/core/corpus/` despite its name.

**248 test files move. 219 move cleanly. 29 would break the
`tests/core/` rule today**, all by importing a CLI-layer module (a
dispatcher, a `__main__`, a `_cli` module or `sync.py`) to drive the
code they test. None breaks the `tests/cli/` or `tests/webapp/` rule.

| Layer | The 29 |
| --- | --- |
| `tests/core/draft/` (10) | `test_dossier_renames`, `test_draft_diff_slow`, `test_draft_figures`, `test_reference_cut`, `test_registry`, `test_render_output_index_terms`, `test_retrieval`, `test_retrieval_expansion`, `test_spec`, `test_unit` |
| `tests/core/corpus/` (6) | `test_bib_collections`, `test_discover`, `test_ledger_readers`, `test_ledger_relocation`, `test_seed_topics`, `test_sync_renames` |
| `tests/core/review/` (6) | `test_feature_workflows`, `test_review_claim_support`, `test_review_digest`, `test_review_quotation`, `test_review_synthesis`, `test_review_uncited` |
| `tests/core/figure/` (5) | `test_figure_check`, `test_figure_look`, `test_figure_look_draft`, `test_figure_new`, `test_figure_sync` |
| `tests/core/` (2) | `test_ledger_tables`, `test_page` |

Each goes onto the ratchet's allowlist under a new rule key,
`"tests/core imports cli"`, in the PR that moves it, and #1280 removes
it when it splits the subject. Splitting them now would mean writing
the core entry points #1280 exists to design. The alternative of
parking them in `tests/cli/` would mis-mirror 29 core subjects and move
each test twice.

## E. Risks and open questions

Each had a recommended answer. Q1 to Q10 were decided on 2026-11-28,
for the owner, before S1: the recommendation as written. Q11 was
decided on 2026-11-29, before S4a.

**Q1. `doctor.py` and `init.py`: move with a shim, or stay until
issue #1279?** The checklist allows only shims at the top level, and
both are full modules. Recommended: move both to `core/` with shims, accepting
rule change 2 (`SHIM_TARGETS`). The alternative is to keep them whole at
the top level like `corpus.py`, which needs no rule change but leaves
two non-shims beside the shims until #1280.
**Decided 2026-11-28**, for the owner: both move with shims, and rule
change 2 is accepted.

**Q2. The `enrich` shim needs a keyword argument.** Recommended: rule
change 1 (constant keywords). The alternative adds a zero-argument
wrapper to `core/corpus/enrich/__main__.py`.
**Decided 2026-11-28**, for the owner: rule change 1.

**Q3. `install.py` goes to `core/`, not `cli/`.** Eight core modules
(`pdf_text/`, `render_output/`, `draft_diff/`, `review/_emit.py`,
`entailment.py`, `overlap_embed_scope.py`, `style_check.py`,
`doctor.py`) import its install hints, so in `cli/` it would make the
core import the CLI. `python -m chitragupta.install` works today (it
has a main guard) though nothing documents it. Recommended: `core/`,
plus a three-line `install.py` shim in `SHIM_TARGETS`, so no working
invocation breaks; #1280 separates the hints from the command.
**Decided 2026-11-28**, for the owner: `core/install.py` with an
`install.py` shim in `SHIM_TARGETS`.

**Q4. Three owner placements run from corpus into draft.**
`passages.py` (imported by `pdf_text/`, `ledger_upsert.py`,
`enrich/`), `retrieval*.py` (by `discover/`) and `citation_gate.py`
(by `enrich/`). Recommended: keep the owner's placement. Nothing
enforces a direction between `core/` subpackages; if the owner wants
one later, `passages.py` is the one to move to shared `core/`.
**Decided 2026-11-28**, for the owner: the owner's placement stands.

**Q5. `embed_index.search()` has no CLI command.** It is named in
`draft-reviser` (three copies), `deep-research-writer` and
`peer-reviewer`, and run as `python -c "from
chitragupta.enrich import embed_index; …"` by
`.claude/agents/deep-research-interviewer.md:46` and
`docs/CORPUS-SEARCH.md:349`. After S5 that line fails with
`ModuleNotFoundError`, and the alias cannot help: `chitragupta.enrich`
becomes the shim module. Old scaffolds keep the old agent file.
Recommended: in S5 rewrite all of them to
`chitragupta.core.corpus.enrich`, give the S4a scan a named exemption
for this one path, and open a follow-up issue for a CLI verb (a new
verb is MINOR, out of scope here). Old scaffolds' agent file then fails
loudly, and the interviewer falls back to the CLI search it already
runs.
**Decided 2026-11-28**, for the owner: as recommended, in S5, with the
follow-up issue for a CLI verb.

**Q6. Non-commands become errors.** `python -m
chitragupta.review.<aid>` and `python -m
chitragupta.enrich.docling_parse` go from "exit 0, does nothing" to
"exit 1, error" (verified). The docs and `test_command_depth_scan.py`
call the old behaviour a trap. Recommended: accept it as a PATCH (no
documented command changes), rewrite the existing no-op tests to the
`core/` paths, and update the three places that describe it.
**Decided 2026-11-28**, for the owner: accepted as a PATCH. `python -m
chitragupta.review.<aid>` and `python -m
chitragupta.enrich.docling_parse` go from a silent exit 0 to an error,
and those forms are documented as doing nothing.

**Q7. 67 repository-level tests stay in `tests/`.** They test
`scripts/`, hooks, skills and docs; 65 import nothing from
`chitragupta`, and the other two import a table to check a document
against. Recommended: leave them where they are; "mirror the
package" has nothing for them to mirror, and the ratchet already
ignores files directly under `tests/`.
**Decided 2026-11-28**, for the owner: they stay in `tests/`.

**Q8. The wheel test needs a build backend.** `uv build` fetches
poetry-core into an isolated environment, which needs the network on a
cold cache; `.venv-full` does not have poetry-core. CI has the network
and `uv`. Recommended: build once per session in a fixture and fail,
not skip, with the command to run when the build cannot happen,
consistent with "zero skips on a complete toolchain". If that is too
strict for offline `check_local.sh` runs, the fallback is to mark it
`slow` and add a CI step that runs it.
**Decided 2026-11-28**, for the owner: build once per session in a
fixture, and fail with the command to run when the build cannot happen.

**Q9. The move script's lifetime.** It lives in `scripts/`, so it is
under the coverage bar and the C1/C2 limits. Recommended: keep it
through #1279, which moves modules again, and delete it in #1279's
last PR.
**Decided 2026-11-28**, for the owner: as recommended.

**Q10. The workbench's node tests.** `tests/webapp/workbench_*.test.js`
(4 files) test the webapp's placeholder page, not the topic app, and
the body of #1279 names them at that path. Recommended: move all 27
files to `tests/topic_app/` in S1, keeping one glob, since the
workbench files are deleted by #1283; update #1279's body to the new
path. The alternative is a third directory for four files due to be deleted.
**Decided 2026-11-28**, for the owner: all 27 files move to
`tests/topic_app/` in S1.

**Q11. Skill descriptions change.** S4a edits five skill descriptions
(the module path becomes `python -m chitragupta.draft retrieve
search`). The longest is 967 characters and grows by about 13, under
`MAX_DESCRIPTION = 1024` in `tests/test_skill_frontmatter.py`.
Recommended: no `skill-bench` run, because only a parenthetical changes
and the trigger words do not; the owner's carry-over rule from #1091
says to bench a skill edit, so this needs the owner's yes.
**Decided 2026-11-29**, for the owner: no `skill-bench` run for S4a's
skill-text edits. The owner said on 2026-11-28 that the skills must
always work and are fixed alongside the code that moves; the edits
replace a module path with the CLI command the skill already runs and
change no step, field name or trigger word. This exempts S4a from the
owner's standing rule to bench a skill edit; the owner may still ask
for a bench.

Risks with no question attached:

- **Silent misses.** A missed rewrite of `config.py:345` (reload),
  `install_full_pipeline.sh:680` (warning) or a negative test assertion
  passes. Mitigated by the idempotent script (a second run finds
  nothing), the AST-equivalence check, and the guard-test list.
- **Diagrams.** Re-rendering four Mermaid exports needs the mermaid
  CLI and a headless browser, which remote sessions lack (the
  `chrome-headless-shell` route in the project notes works).
  `test_diagrams_in_sync.py` fails if the source changes without the
  export.
- **Concurrent work.** Each PR touches 90 to 380 files, so any branch
  open at the same time conflicts on import lines. The epic finishes
  before #1260 starts; merging slices back to back keeps the window
  small, and re-running the script on a rebased branch reproduces its
  part of the diff.
- **Windows.** `prog_for` strips `.exe` and reads the basename, and
  the shims change no path the Windows leg sees differently; the
  Windows coverage run is the check.

## Outcome

**#1281 was closed by PR #1295 (S6b), opened on 2026-11-29.**

Eight PRs, each a PATCH: S1 in #1286 (7.3.3), S2 in #1287 (7.3.4),
S3 in #1288 (7.3.5), S4a in #1289 (7.3.6), S4b in #1290 (7.3.7), S5 in
PR #1291 (7.3.8), S6a in #1294 (7.3.9) and S6b (7.3.11; #1293, merged
meanwhile, took 7.3.10).
The top level of `chitragupta/` now holds `__init__.py`, `__main__.py`,
six shims, the three dispatchers, the two help modules, `core/` and
`webapp/`, which `tests/core/test_top_level.py` pins. `core/` holds 365
Python files; 227 test files sit under `tests/core/`, 10 under
`tests/cli/`, 6 under `tests/webapp/`, and 80 repository-level tests stay
in `tests/` (Q7). Every slice was the script's output alone, verified at 0
differ, plus listed hand edits; every slice kept the test IDs (renamed),
the `--help` output, the ratchet's counts and 100% coverage.

What changed on the way, against the plan as written:

- **The script grew.** It derives module pairs from the moves (S1),
  verifies syntax trees with `--verify <base>` (S3), keeps a split
  import's comments (S4b), protects a module after `-m` split across
  literals (S4b), and skips skill and agent text, the examples'
  `content/` and `assets/webapp/` (S3 to S5). It never parsed Python
  inside strings, shell, YAML or JS; each slice found those by hand.
- **The ratchet changed twice, as planned** (rule change 1 in S5, rule
  change 2 with `SHIM_TARGETS` in S6a), and the Decision 4 alias covers
  exactly `hook_launchers` and `launcher_configs`.
- **Non-commands became errors** (Q6): `python -m` on a moved module's
  old dotted path exits 1, in S2, S3, S4a, S4b and S5.
- **Output keeps old bytes where it named a path**: three printed
  strings and two LaTeX header comments still name paths that no longer
  exist, listed below for #1279 and #1280.
- **Guards went blind or loud on the move**, in every slice from S3: the
  private-enrich rule, the broken-enrich simulation, the Q5 exemption,
  the render-output import boundary, the fake checkout. Each was shown
  red on a planted violation before it was trusted again.

### S1, groundwork (7.3.3)

Landed as planned, with these differences, each the smallest change
that worked:

- **The script derives module pairs from the moves** instead of
  holding them as a second list: a moved `.py` file or package
  directory maps its module name, so the two cannot disagree.
  `core_move.toml` holds slice `s1` only; each later slice adds its
  own table. The script is split into `core_move.py` and
  `core_move_rewrite.py` to stay under C2.
- **The wheel is installed with `uv pip install --no-deps --target`**,
  not `pip install`: a uv-built venv need not carry pip, and CI
  already has uv on both legs.
- **The entry-point guard scans more than section C names**: root
  `*.md` and `scripts/` as well, and always checks Decision 3's eight
  public targets, so `chitragupta.sync` (invoked only under
  `bench/results/`) is held to its exit 64. Its named exceptions are
  three documented non-commands: `chitragupta.citation_gate`
  (`docs/CLI.md`), `chitragupta.enrich.docling_parse`
  (`docs/ARCHITECTURE.md`) and `chitragupta.dossier` (a removed
  command quoted in `bench/RESULTS.md`). No placeholder appears in
  those roots, so none is listed.
- **The alias guard also checks that `faults` is defined in the module
  it gets**, so a re-export shim, which is a second module object,
  fails it as well as a missing name does.
- **The script rewrote comments and docstrings in `chitragupta/`**
  (seven files) and `assets/webapp/` (eleven) that named a moved case
  file. No code under `chitragupta/` moved or changed.
- **93 files rather than about 75**: 33 renames (25 byte-identical),
  11 new files, 49 edited. The difference is those comments, the
  eleven bare-import files and the hand-edited directory mentions.
- **Not done here:** Q10's edit to #1279's body, which names the four
  `workbench_*.test.js` files at their old path; it needs the owner's
  GitHub access.

Proof: every one of the 11,006 test IDs on 5603ea4a7 still exists once
the six renamed files are mapped (166 IDs), and the 49 added are this
PR's new tests. 11,046 passed and 9 skipped, the same 9 as before;
coverage 100% line and branch. The node suite at `tests/topic_app/`
runs the same 316 tests by name, with Chrome present.

### S2, figure (7.3.4)

Landed as planned in five commits: the `s2` table alone, the script's
output alone (`core_move s2: 25 moved, 76 files rewritten`, nothing
refused, a second run `0 moved, 0 files rewritten`), then three hand
commits (shim and ratchet, docs, line wraps) and the bump. Differences,
each the smallest change that worked:

- **`core_move.toml` holds one slice at a time.** The `s2` table
  replaces `s1` rather than sitting beside it, and
  `TestTheRealMapping` pins `s2`'s 25 moves instead. A package moves
  as one `[old_dir, new_dir]` pair; the script maps its module and
  path from that single line and creates `chitragupta/core/__init__.py`.
- **24 tests moved, not 28.** The 28 counted
  `test_figure_drawn`, `test_figure_layout`, `test_figure_stray_width`
  and `test_figure_tips` by name; they import only
  `chitragupta.review.figure_layout`, so they move with `review/` in
  S3 to `tests/core/review/`. The 24 are the 23 `test_figure_*` files
  that import `chitragupta.figure` plus `test_tikz_scaffolds`.
  `test_render_output_figure_style` (subject `render_output/`, S4b),
  `test_package_entrypoint` (`tests/cli/`, with `__main__`) and the two
  `test_skill_figure_*` (Q7) stay. The 5 on the new
  `"tests/core imports cli"` rule are exactly the 5 section D names.
- **Two fixture lookups the script cannot see.**
  `Path(__file__).parent / "fixtures"` in `test_figure_look.py` and
  `Path(__file__).resolve().parent / "fixtures"` in
  `test_figure_twin.py` became `REPO_ROOT / "tests" / "fixtures"` by
  hand. The script only rewrites `.parent.parent`. Before S3, run
  `git grep -n '__file__' -- <the slice's tests>` and fix any
  single-`.parent` lookup in the hand commit.
- **Paths the script does not reach**, found by the docs sweep:
  `.tex` is not in `TEXT_SUFFIXES` (one comment in
  `assets/tikz/exemplars/figure-check.tex`); package-relative paths
  with no `chitragupta/` prefix (`figure/_check.py`) in
  `docs/TECHNICAL-DEBT.md` and two docstrings, now `core/figure/...`;
  and a dotted name equal to an entry point used as a package name in
  a comment (`render_output/_tikz_libraries.py`), which the script
  rightly skips. For S3, grep `` `review/`` and `` `chitragupta.review` ``
  by hand: both forms are far more common there.
- **The script makes prose lines too long.** A `tests/core/figure/`
  path pushed four lines in three docs past markdownlint's 80
  columns; `check_local.sh` failed at markdownlint until they were
  rewrapped (a separate commit). Later slices: run
  `markdownlint-cli2` on the script's output before the full
  `check_local.sh`, and expect a wrap commit.
- **`docs/CODE-STANDARDS.md` item 6** now says how a moved test that
  still imports the CLI joins `"tests/core imports cli"`; it said only
  that the allowlist shrinks.
- **A non-command became an error, as Q6 decided for the others.**
  `python -m chitragupta.figure._check` (and every other submodule)
  imported and exited 0; it now fails because `chitragupta.figure` is a
  module. Nothing documents those forms, so no doc changed.
- **The script has no AST-equality check.** A scratchpad script did
  it: for each changed `.py` file, canonicalise imports to one
  fully-qualified name per alias, map module names and paths in
  strings through the slice (keeping exact entry points), apply the
  `REPO_ROOT` anchor to moved tests only, and compare `ast.dump`. 54
  files were equal; the 6 that differ are the hand edits; 3 are new.
  Worth adding to `core_move.py` as a `--verify <base>` mode before
  S3's 200 files.

Proof, on 5e64d51df and the branch head: all 11,055 test IDs still
exist once the 24 renamed files are mapped (1,180 IDs), less one
renamed test (`test_every_s1_move_has_landed` is now `..._s2_...`).
11,046 passed and 9 skipped on both; coverage 100% line and branch.
84 `--help` invocations (every layer and verb by both forms, `cg`,
`python -m chitragupta`, `sync`'s exit 64, `doctor`, `init`) were
byte-identical, as were real `figure check`, `new`, `sync` and a usage
error by both forms. The wheel went from 1,190 to 1,192 entries: the
same files renamed, plus `chitragupta/core/__init__.py` and the shim.
Every existing allowlist rule kept its entries and count (74, 29, 29,
2); `LEGACY_CLI` kept 19 with one path renamed; `SHIMS` gained the
shim. The planted-violation check: importing
`chitragupta.core.figure.__main__` in `chitragupta/__main__.py`
failed `test_help_does_not_import_any_layer`, and a `print` in
`core/figure/_check.py` plus a core import in the shim failed the
ratchet.

### S3, review (7.3.5)

Landed in seven commits: the `--verify` mode S2 asked for, the `s3`
table alone, the script's output alone (`core_move s3: 43 moved, 177
files rewritten`, nothing refused, a second run on that commit `0
moved, 0 files rewritten`), the shim and guard edits, the docs sweep,
the bump, and this outcome. Differences, each the smallest change that
worked:

- **`core_move.py <slice> --verify <base>`** is S2's scratchpad check
  made permanent. For every changed `.py` file it maps the old file's
  imports, module strings, path strings and `"a" / "b"` path chains
  through the slice, applies the `REPO_ROOT` anchor to moved tests,
  flattens every import to one name per statement, sorts runs of
  consecutive imports, and compares `ast.dump`. Two things the scratch
  script got wrong surfaced on S3: a module moved *into* a moved
  package (`entailment.py` into `core/review/`) must be traced back by
  the longest destination first, and the script's import split reorders
  names (`from chitragupta import config, entailment, ledger` becomes
  two statements), so import order inside a run is not compared. Run on
  the script's own commit it reports 176 equal and 0 differ; on the
  branch, the 11 that differ are exactly the hand edits.
- **34 tests moved to `tests/core/review/`, not 31.** The plan's 31
  plus the four figure-named tests S2 deferred, less
  `test_bib_exporter_shapes`, which the classifier gave to review for
  two lazy `verbatim_check._corpus` imports; every other test in it is
  about `bib_escapes`, `bib_integrity` and `bib_reader`, so it moves
  with corpus in S5. `test_review_entrypoint` went to
  `tests/cli/review/`. The six on `"tests/core imports cli"` are
  exactly the six section D names.
- **Skill and agent text is now in `skip`.** The script rewrote two
  skill reference files (`skills-common/references/digest-copying.md`,
  `figure-drawer/references/figures.md`); skill text changes need the
  owner's decision (S4a), so `.claude/skills/`, `.claude/skills-common/`,
  `.claude/agents/`, `.agents/`, `.opencode/` and `.codex/` were added
  to `skip` and the run repeated. Those two files still name
  `chitragupta/review/_quotation_match.py` and
  `tests/test_tikz_subcaptions.py`; S4a fixes them by hand.
- **Four `"chitragupta.review"` strings needed a `keep` decision**:
  `bench/skill_bench_tasks.py`, `tests/cli/test_python_m_targets.py`,
  `tests/test_cli_help_is_short.py` and the `target_layer` example. The
  last is then edited by hand to expect `"cli"`, since the name is now
  the shim; a re-run on the branch head refuses that hand-added line,
  because decisions are keyed by line and the hand commit moved it.
- **Suffixes and spellings the script does not reach**:
  `config.toml.example` (`.example` is not in `TEXT_SUFFIXES`; the
  three `docs/examples/*/config.toml` copies were rewritten),
  `assets/latex/cg-figure-probe.tex` (`.tex` again), and
  `chitragupta/overlap_embed.report` (a path followed by an attribute).
  Package-relative `review/...` paths, 21 of them in four docs,
  `bench/RESULTS.md` and seven comments or docstrings, became
  `core/review/...` by hand, as S2's lesson said.
- **Q6 as decided.** `python -m chitragupta.review.<aid>` now exits 1
  ("`__path__` attribute not found"); the no-op test runs
  `python -m chitragupta.core.review.<aid>` instead, and
  `docs/ARCHITECTURE.md`, two docstrings and the command-depth scan's
  example say so.

Proof, on e3b425d40 and the branch head: all 11,055 test IDs still exist
once the 35 renamed files are mapped (1,921 IDs), less
`test_every_s2_move_has_landed`, now `..._s3_...`; the two `TestVerify`
tests are new. 11,046 passed and 9 skipped before, 11,048 and 9 after;
coverage 100% line and branch on both. The 84 `--help` invocations were
byte-identical. Each of the eleven aids, run on a throwaway copy of the
sample project (synced, embedded, with a TikZ figure and a stand-in
`book.md` added so `figure` and `union` have something to check) in
text mode, with `--json` and through `chitragupta review`, gave
byte-identical stdout, stderr, exit codes and written reports (33 runs,
111 files) once the version is pinned: the reports carry the version
string, the only difference. The wheel went from 1,192 to 1,193
entries, the shim. Every allowlist rule kept its count (74, 29, 29, 2);
`LEGACY_CLI` kept 19 with one path renamed; `SHIMS` and
`"tests/core imports cli"` gained the shim and the six tests.

Lessons for S4a:

- Run `--verify <base>` after the script's commit and again at the
  head; the first must say 0 differ.
- Decisions keyed by `file:line` go stale once a hand commit moves the
  line; prefer hand edits that do not shift a decided line, or re-run
  only on the script's own commit.
- S4a edits skill text by hand, now that the script skips it; the two
  stale paths above go in the same commit.
- Grep `config.toml.example`, `*.tex` and paths followed by an
  attribute; the script reads none of them.

### S4a, draft modules (7.3.6)

Landed in eight commits: the `s4a` table alone, the script's output
alone (`core_move s4a: 85 moved, 227 files rewritten`, nothing refused,
a second run `0 moved, 0 files rewritten`, `--verify` on that commit
`189 equal, 0 differ`), the hand repairs, the skill and agent text with
the new scan, the docs sweep, the lint repair, the bump, and this
outcome. 278 files: 85 renames (9 byte-identical), 3 new, 190 edited.
Differences, each the smallest change that worked:

- **34 tests moved, not about 36.** Every test whose subject is one of
  the 51 modules: `test_abstract`, `test_acronyms`, the two
  `test_citation_gate*`, `test_draft_figures`, `test_gate_liveness`,
  `test_json_cache`, `test_passages`, `test_reference_cut`,
  `test_references`, the eight `test_retrieval*`, the fourteen
  `test_style_*` except `test_style_check_hook` (a hook, Q7),
  `test_tldr` and `test_tokens`. `test_cached_artefact_corruption`
  tests the enrich caches and moves in S5; `test_code_regions` follows
  `_code_regions.py` in S6a. None went to `tests/cli/draft/`. The four
  on `"tests/core imports cli"` are exactly the four section D names.
- **`skip` now holds the three examples' `content/`.** The first run
  rewrote four committed provenance reports in the sample project and
  a recorded dossier in the OpenCode example, which are pipeline
  output and never edited. The mapping commit was amended and the
  script run again.
- **One printed string was a path.** The provenance report says "see
  chitragupta/passages.py"; the script rewrote it, which changes the
  report and would make the four committed sample reports stale. It
  is kept byte-identical by hand, with a comment saying why. Whether
  to update the pointer and regenerate those reports is for the owner,
  outside a path-only move.
- **A documented non-command became an error, as Q6 decided for the
  others.** `python -m chitragupta.citation_gate` imported and exited 0
  (`docs/CLI.md` warned of it); it now exits 1 with "No module named".
  `docs/CLI.md` and `NOT_COMMANDS` name
  `chitragupta.core.draft.citation_gate`, which still imports and does
  nothing. The same holds for every other moved module run with
  `python -m`.
- **The scan reads every module stem, not only the top level.** As
  section C words it, the test would have passed on the unedited text
  after the move: `retrieval` is no longer an entry under
  `chitragupta/`. It flags `chitragupta.<x>` for any module or package
  name anywhere under `chitragupta/` plus `core`, and
  `chitragupta.<entry point>.<module>`, so Q5's exemption
  (`chitragupta.enrich.embed_index`) is a live name the test checks is
  still used. It was red on the unedited text with 20 sites.
- **The descriptions name the command in backticks**, as each
  description already does for `gate`: `chitragupta.retrieval` grows by
  24 characters, `...search()` by 15. The longest is now 1,008
  (`review-digest`, OpenCode copy), under 1,024; every SKILL.md stays
  under its size cap.
- **`test_skill_retrieval_logging` met the new text.** It required
  `--log` within 220 characters of every `python -m chitragupta.draft
  retrieve search` under `.claude/`. A bare command name closed by a
  backtick takes no query, so it cannot run; the scan now skips that
  shape and still catches any call with a query or a flag.
- **The hook comments name the path, not the dotted module**:
  `` `EXIT_UNREADABLE` in `chitragupta/ledger_refusals.py` ``. The S5
  run rewrites that path, which a rewording to "exit 3" would not need
  but would lose the pointer to the pinned constant.
- **Four stale paths in skill references**, the two S3 left and two
  this move made (`genre-steps.md`, `draft-reviser/references/
  acronyms.md`), were updated by hand. References live only under
  `.claude/`, so there were no copies to keep in step.
- **The script drops a trailing comment when it splits an import.**
  Eighteen bench imports lost `# noqa: E402`; a separate commit puts
  them back. CI lints neither `bench/` nor `tests/`, so nothing failed.
  The REPO_ROOT anchor also left `pathlib.Path` unused in two moved
  tests.
- **Suffixes and spellings the script does not reach**:
  `config.toml.example`, `assets/vale/vale.ini` and
  `assets/vale/VENDORED.sha256` (rewritten with the script's own
  `rewrite_text`); the Python inside strings in `test_tokens` and
  `test_retrieval`; `test_gate_liveness`'s
  `gate_liveness.Path(__file__)...`, which the anchor turned into an
  attribute; `test_style_check`'s single-`.parent` fixture path and
  its `f"chitragupta.{stem}"` module names; and the bare basenames in
  `docs/TECHNICAL-DEBT.md`, now `core/draft/...` as S2 and S3 did.
  `test_draft_entrypoint` now locates each backing module from the
  module its verb dispatches to, so S4b and S6a need no edit there.

Proof, on 19bb1b148 and the branch head: all 11,057 test IDs still
exist once the 34 renamed files are mapped (1,573 IDs), less
`test_every_s3_move_has_landed`, now `..._s4a_...`; the four
`test_skill_module_names` tests and one logging test are new. 11,048
passed and 9 skipped before, 11,053 and 9 after; coverage 100% line and
branch on both. The 88 `--help` invocations (S3's 84 plus `draft
retrieve search` and `evidence` by both forms) were byte-identical. On
a throwaway synced copy of the sample project, `draft gate` (a passing
Markdown draft, a passing LaTeX draft, and the hook's
`preflight_probe_not_a_real_citekey`), `retrieve search` (document and
passage units), `retrieve evidence`, `style` (text and `--json`),
`references` and `evidence`, by both forms, gave byte-identical stdout,
stderr, exit codes and file trees (20 runs, 2,726 file hashes).
`review provenance` on three drafts matched except the report's
version line. The wheel went from 1,193 to 1,194 entries:
`chitragupta/core/draft/__init__.py`. Every allowlist rule kept its
count (74, 29, 29, 2); `LEGACY_CLI` kept 19 with two paths renamed;
`"tests/core imports cli"` went from 11 to 15. At the head `--verify`
reports 11 differ, exactly the hand edits.

Lessons for S4b:

- Keep the `docs/examples/*/content/` skip; grep the run's output for
  any other committed pipeline output before committing it.
- Check that no non-docstring string literal under
  `chitragupta/` changed except module names in imports: a path
  inside a message is output.
- Fix, or expect, the dropped trailing comment on split imports
  (`noqa`), and run `ruff check bench tests` against the base's
  findings, since CI does not.
- `dossier/` and the other packages hold `_cli.py` modules in
  `LEGACY_CLI` and are named by `python -m chitragupta.dossier` in
  `draft.py`'s docstring and `bench/RESULTS.md` (a `NOT_COMMANDS`
  entry): decide those by hand.
- `docs/ARCHITECTURE.md`'s drafting section gains the "code lives in
  `chitragupta/core/draft/`" sentence once the whole layer is there.

### S4b, draft packages (7.3.7)

Landed in ten commits: two script fixes, the `s4b` table alone, the
script's output alone (`core_move s4b: 65 moved, 216 files rewritten`,
nothing refused, a second run `0 moved, 0 files rewritten`, `--verify`
on that commit `209 equal, 0 differ`), the hand repairs, the skill
text, the docs sweep, the bump, a revert the smoke run asked for, and a
third script fix from review. 254 files: 143 renames (84 package files
and 59 tests, 12 byte-identical), 1 new, 110 edited. Differences, each
the smallest change that worked:

- **59 tests moved, not about 61.** 57 to `tests/core/draft/` (every
  `test_dossier*`, `test_draft_diff*`, `test_registry*`,
  `test_render_output*`, `test_spec*`, `test_unit*` and
  `test_acceptance_unit`) and two to `tests/cli/draft/`
  (`test_render_output_cli`, `test_draft_diff_cli`). The six on
  `"tests/core imports cli"` are exactly the six section D names.
  `test_evidence_appendix`, `test_page`, `test_code_regions` and
  `test_tex_comments` import the packages but test shared modules
  (S6a); `test_bib_collections`, `test_ledger_readers` and `test_sync`
  go with corpus (S5).
- **The trailing-comment defect is fixed in the script**, with a test:
  a split import's comment, trailing or inside the parentheses, now
  ends every statement it becomes. One new E402 still appeared: a
  split of an uncommented import after `sys.path.insert` adds a second
  statement ruff flags; it got its `noqa` by hand. `ruff check bench
  tests` otherwise matches the base.
- **A second script defect: a module after `-m` in a split literal.**
  `"... python -m " "chitragupta.dossier sections ..."` in
  `core/review/verbatim_check/_embed.py` (two report reasons) was
  rewritten, because the text pass saw only the second literal;
  `--verify` reported it as the one file that differed. The script now
  protects a module that follows `-m` in the string's value, the run
  was repeated from the mapping commit, and those report strings keep
  their bytes with no hand edit. They still name `python -m
  chitragupta.dossier`, a removed command; rewording a printed message
  is outside a path-only move.
- **No hand-kept string otherwise.** Every other string the run
  changed under `chitragupta/` is a docstring nothing prints; no
  module in the six has a logger, `__name__`, `__file__` or cache key
  derived from its path, and every asset lookup goes through
  `config.shipped()`.
- **Two synthetic ratchet examples were restored**: the
  relative-import resolver's `chitragupta/dossier/model.py`, where the
  deeper path made `..webapp` resolve inside `core/draft/`, and
  `target_layer("chitragupta.draft_diff")`, a lookalike of the `draft`
  dispatcher that the rewrite had made into an ordinary core name.
- **Non-commands, as Q6 decided.** `python -m chitragupta.dossier`
  still exits 1 (now "No module named" instead of "cannot be directly
  executed"); `NOT_COMMANDS` keeps the name, since `bench/RESULTS.md`
  quotes it. `draft.py`'s docstring names
  `python -m chitragupta.core.draft.dossier`.
- **Paths inside LaTeX headers are output.** The docs sweep updated a
  comment in `assets/latex/chitragupta-floats.tex`; `draft render`
  copies that header into every `.tex` it writes, and the smoke run
  caught the changed byte. Both headers were reverted (a TeX comment
  saying why would change the output too). The Lua filters' comments
  never reach output and were updated.
- **Package-relative paths**: 48 mentions (`dossier/_renames.py`,
  `render_output/_figures.py`, ...) in comments, docstrings and five
  docs became `core/draft/...` by hand, as S2 to S4a did. The
  `ladders-mapping` diagram's `render_output/` label is a basename, like
  its `passages.py`, and was left alone, so no export changed. The
  module tree in `DEVELOPER.md` still lists `dossier/` and
  `render_output/` beside `figure/` and `passages.py`; S6b's layout
  edit is the place for it.
- **Skill text**: one stale path, `chitragupta/dossier/`, in
  draft-reviser's SKILL.md (three copies), `no-dossier.md` and
  `genre-steps.md`.

Proof, on 2b929b5b5 and the branch head: all 11,063 test IDs (the base
plus the first script fix's test) still exist once the 59 renamed files
are mapped (1,939 IDs), less `test_every_s4a_move_has_landed`, now
`..._s4b_...`; two more script tests are new, three in all against
main. 11,054 passed and 9 skipped before (with the first fix's test),
11,056 and 9 at the head; coverage 100% line and branch on
both. 148 `--help` invocations (S4a's 88 plus every subverb of
`dossier`, `spec`, `unit` and `registry` by both forms) were
byte-identical. On a throwaway synced copy of the sample project, 38
commands by each form (`dossier status` text and `--json`, `--all`,
`versions`, `sections`, `outline`, `brief`, `list`, `check-evidence`,
`snapshot`, `export`; `spec show` and `status`; `unit status`;
`registry build`, `check`, `index`; `render` to tex, pdf, docx, html and
a fragment; `diff` as report, `--json`, redline and `--against`) gave
byte-identical stdout, stderr, exit codes and file trees (229 output
files, 177 project files), with the date frozen and three kinds of
run-to-run noise normalised (latexdiff's mtime header, a temp CSL path
in docx, the export's compressed size), each shown to differ between two
runs of the base too. No written file carries the version. The wheel
kept its 1,194 entries, renamed. Every allowlist rule kept its count
(74, 29, 29, 2); `LEGACY_CLI` kept 19 with seven paths renamed;
`"tests/core imports cli"` went from 15 to 21. At the head `--verify`
reports 24 differ: 18 docstring-only sweep edits, `draft.py`'s
docstring and five test hand edits.

Lessons for S5:

- Run `--verify <base>` on the script's commit before anything else:
  here it found a script defect, not a hand edit.
- Re-running the script at the head re-applies hand-reverted rewrites
  (`NOT_COMMANDS`, the ratchet examples); re-run only on the script's
  own commit.
- A synthetic example path in a test is not a real path: check what a
  rewritten example still tests (relative-import depth, lookalike
  prefixes).
- An asset that the pipeline copies into its output (LaTeX headers,
  and probably `assets/latex/cg-figure-probe.tex`, which S3 edited) is
  output: do not edit even its comments. Grep the run's assets against
  what `render` and the figure probe inline.
- `bib_parse`'s logger and `browser_smoke.test.js:54` are S5's own
  known items; `enrich/`'s ten literal logger names are kept.

### S5, corpus (7.3.8)

Landed in eleven commits: rule change 1 with its tests, the `s5` table
alone, the script's output alone (`core_move s5: 80 moved, 280 files
rewritten`, nothing refused, a second run `0 moved, 0 files
rewritten`, `--verify` on that commit `252 equal, 0 differ`), the shim
and hand repairs, the skill, agent and docs text (Q5), the docs sweep,
the bump, a lint repair, a review fix, a node-test path, and this
outcome. 331 files: 130 renames (77 package files and 53 tests, 24
byte-identical), 4 new, 197 edited. Differences, each the smallest change that worked:

- **53 tests moved, not about 54.** 48 to `tests/core/corpus/` (every
  `test_bib_*`, `test_discover*`, `test_enrich_*` but the script test,
  `test_ledger`, `_read`, `_readers`, `_relocation`, `test_dedup`,
  `test_logging_setup`, `test_pdf_text*`, `test_seed_topics`,
  `test_sync_renames`, `_residue`, `test_optional_tiers` (three of its
  five classes are discover's), the two S3 and S4a deferred,
  `test_bib_exporter_shapes` and `test_cached_artefact_corruption`, and
  `test_webapp_hypergeometric`) and 5 to `tests/cli/corpus/`
  (`test_corpus_entrypoint`, `test_enrich_script`, `test_ledger_cli`,
  `test_sync`, `test_sync_durability`: their subject is a dispatcher, a
  `__main__`, a `_cli` module or `sync.py`). `test_path_confinement`
  tests `config.confined_path` across three layers and waits for S6b;
  `test_ledger_citable`, `test_ledger_tables`, `test_runlock` and
  `test_overlap_index` follow their shared subjects (S6a). The six on
  `"tests/core imports cli"` are exactly the six section D names.
  `test_draft_entrypoint` and `test_help_format` still sit in `tests/`;
  S6a or #1279 moves them beside `tests/cli/corpus/`.
- **`assets/webapp/` is now in `skip`.** The first run rewrote comments
  in `payload.js`, `absence.js` and `vendor/README.md`, which
  `corpus discover --app` copies into its output (`_app.APP_FILES`).
  The mapping commit was amended and the script run again.
- **The `--verify` count needed decisions it can read.** A decision
  that replaces an entry point string (`test_package_entrypoint.py:157`,
  the broken-enrich simulation) makes `--verify` report the file, since
  it keeps exact entry points. It is `keep` in the table and edited by
  hand, so the script's commit verifies at 0 differ. Two decisions in
  `test_draft_figures.py` are keyed twice, at the line before and after
  the rewrite shifts it, so the idempotence run refuses nothing.
- **One printed string was a path**: `pdf_text/_converter.py`'s refusal
  when Docling returns no `status`, which sync logs and stores in the
  ledger's error column. It keeps `chitragupta/pdf_text/_converter.py`,
  with a comment saying why. `bib_latex_table.json`'s `_source` note
  was rewritten: `_tables()` skips `_` keys, so nothing reads it.
- **Logger names stayed, in code and in prose.** `bib_parse` now names
  its logger `"chitragupta.bib_parse"`, and its test asserts the
  record's name (red on `__name__`). The script also rewrote
  `docs/CONFIG.md`'s list of the names a log line carries; that list
  was restored by hand.
- **Three guards had gone blind or loud, as section B predicted.**
  `test_layer_imports`' private-enrich rule passed on the script's
  output with a planted `from chitragupta.core.corpus.enrich import
  _scope` in `dedup.py` (its `split(".")[2]` read `core`); it now strips
  the package prefix, and exempts `__main__`, which the shim imports.
  `test_package_entrypoint`'s broken-enrich simulation passed with a
  planted lazy enrich import in `__main__.main` until it named
  `chitragupta.core.corpus.enrich`. `browser_smoke.test.js`'s embedded
  import was rewritten by the text pass (it matched the dotted name);
  the old form fails with `ModuleNotFoundError` under Chrome.
- **`config.py:345` was not this slice's.** It reloads
  `chitragupta.config_enrich`, which moves in S6b; the script left it.
- **The Q5 exemption could not be seen by the scan as written.**
  `named_modules` reported any `chitragupta.core.*` as `chitragupta.core`
  and read `from chitragupta.enrich import embed_index` as the entry
  point alone, so the new path failed and the old one passed. The scan
  now matches an exemption by its whole dotted name and reads `from X
  import a, b` as `X.a` and `X.b`; the old path is flagged on the
  unedited text, the new one is exempt, and a second imported name is
  still caught.
- **A non-command became an error, as Q6 decided.** `python -m
  chitragupta.enrich.docling_parse` now exits 1 ("`__path__` attribute
  not found"); `NOT_COMMANDS`, `docs/ARCHITECTURE.md` and the
  command-depth scan name `chitragupta.core.corpus.enrich.docling_parse`,
  and the doc says the shim's submodule spelling exits 1.
- **Paths the script does not reach**: `config.toml.example` and
  `.pylintrc` (`chitragupta/enrich/`), package-relative `enrich/`,
  `discover/` and `pdf_text/` in seven comments or docstrings and two
  docs, the renamed heading's anchor in DEVELOPER-AGENTS.md, and skill
  text in `skip` (`chitragupta/enrich/*` in review-digest's three copies,
  three agents and `genre-steps.md`). `chitragupta/pdf_text.py` and
  `chitragupta/pdf_text.quality_warning` in `config.toml.example`,
  `docs/PDF-PARSER.md` and bench were stale before this slice and were
  left.
- **A path built from `path.join` pieces in a node test**
  (`tests/topic_app/page_template.test.js` reads `_page_template.py`)
  is out of the script's reach; `check_local.sh` failed on ENOENT.
- **A split import moved its `noqa` off the line ruff reads**
  (`bench_topic_converged_stability.py`), and four test strings passed
  100 columns; a lint commit restores `ruff check bench tests` to
  main's findings.

Proof, on 2e2df3a6e and the branch head: all 11,065 test IDs still
exist once the 53 renamed files are mapped (1,747 IDs), less
`test_every_s4b_move_has_landed`, now `..._s5_...`; four ratchet tests
(three parametrised) and one skill-scan test are new. 11,056 passed and
9 skipped before, 11,061 and 9 after; coverage 100% line and branch on
both. 162 `--help` invocations (S4b's 148 plus `enrich --stages <s>
--help` for each of the seven stages by both forms) were byte-identical,
`python -m chitragupta.sync`'s exit 64 and message among them, once
both trees ran from one fixed path. On throwaway copies of the sample
project, 44 commands by each form (`corpus sync` from a clean
`content/`, a no-op sync, a two-worker `sync --reparse`, eight `ledger`
modes, `topics` before and after, all seven enrich stages on CPU with a
two-worker pool, and 21 `discover` modes including `--json`, `--out`,
`--html` and `--app`) left the same project trees (186 files), the same
ledger rows in its four tables, the same Chroma records and the same
`logs/pipeline.log`, with ten kinds of noise normalised, each shown to
differ between two runs of the base. The one difference is a numpy
`RuntimeWarning` on stderr from `topic-graph`, whose location line
prints the moved file's path. The module form writes 48 enrichment
lines to the log and the console form none, before and after. The
wheel went from 1,194 to 1,196 entries: the same files renamed, plus
`core/corpus/__init__.py` and the shim; the table is read from
`core/corpus/` in an installed wheel. Every allowlist rule kept its
count (74, 29, 29, 2); `LEGACY_CLI` kept 19 with two paths renamed;
`SHIMS` gained the shim and `"tests/core imports cli"` went from 21 to
27. At the head `--verify` reports 20 differ, exactly the hand edits
that change a syntax tree.

Lessons for S6a:

- Run `--verify` on the script's commit first; make every decision
  that replaces a string a `keep` plus a hand edit, or it shows there.
- Key a decision at both lines when the rewrite shifts it.
- `assets/webapp/` is in `skip` now; S6a's `hook_launchers` and
  `install` are named by `scripts/install_full_pipeline.sh:680` and
  `ci.yml:149`, which the text pass may rewrite inside a string, as it
  did `browser_smoke.test.js`: check each by running it.
- A scan keyed on `chitragupta.<x>` sees every `core/` path as
  `chitragupta.core`; S6a's alias test and any new exemption need the
  whole dotted name.
- Grep the node tests and shell for paths built from pieces
  (`path.join(..., "chitragupta", "<module>")`); the script reads only
  joined strings and Python's `/` chains.
- Sample-project proofs: copy the code to one fixed path for both base
  and head (render's `--help` prints the CSL path under the checkout),
  run the base twice to find the noise, and compare the ledger and
  Chroma by content.

### S6a, shared modules (7.3.9)

Landed in ten commits: rule change 2 with its tests, the `s6a` table
alone, the script's output alone (`core_move s6a: 62 moved, 249 files
rewritten`, nothing refused once six `keep` decisions were added, a
second run `0 moved, 0 files rewritten`, `--verify` on that commit `242
equal, 0 differ`), the shims, alias and hand repairs, the skill and
plugin paths, a lint repair, the docs sweep, the bump, a docstring
pylint asked for, and this outcome. Differences, each the smallest change that worked:

- **37 modules, not 37 plus three.** Section C's "37 shared modules plus
  `doctor.py`, `init.py`, `install.py`" counts the three twice: section
  A's 41 `core/` entries less the four `config*.py` are 37, the three
  included. `logging_setup.py` went to `core/corpus/` in S5.
- **25 tests moved, not about 29.** 24 to `tests/core/` (every test whose
  subject is one of the 37, `test_citekey_path` and
  `test_developer_skills` among them) and `test_draft_entrypoint` to
  `tests/cli/draft/`, beside `test_corpus_entrypoint`.
  `test_packaging_command_table` and `test_install_remedies` read a
  table or scan text and stay (Q7). The two on `"tests/core imports
  cli"` are exactly section D's two, `test_ledger_tables` and
  `test_page`.
- **`SHIM_TARGETS` as written**, plus `misplaced_shim_targets()`, which
  reports any target outside `core/` (CLI, dispatcher or webapp), and a
  check that every listed shim is in `SHIMS`. Each new test was shown
  red on a weakened rule: the merged shim rule, a target that admits any
  core module, a target that serves every shim, a table check that
  looks only for `cli`, and none at all.
- **`chitragupta.install` is an entry point** in `core_move.toml` and in
  the `python -m` guard's public set, since Q3's shim makes it one.
  `COMMANDS` in `__main__.py` names the three `core/` modules, as it
  does `core.figure.__main__` (`keep` plus a hand edit).
- **The hook keeps the top-level name.** Section B said
  `session_start_hook.py` should name the new path; the script did, and
  S4a's `test_skill_module_names` then flagged `chitragupta.core` in
  hook text. The hook imports `launcher_configs` through the alias,
  which is what the alias is for. The installer probe and the CI
  launcher step name `chitragupta.core.hook_launchers`.
- **The alias needed two test repairs.** `plant_package(checkout=True)`
  replaces the real `__init__.py`, so a planted package had no alias;
  it now appends the real file. `test_hook_modules` deleted the
  submodule attributes from `chitragupta`, which the alias never sets;
  it now deletes them from `chitragupta.core`. pylint requires a
  docstring once `__init__.py` is not empty, so the alias's reason is
  the docstring.
- **The S1 guard covers more than config.** `test_package_paths`
  already probed `init.SOURCE_ROOT`, `install.SCRIPT` and
  `hook_launchers`' fallback; with `Path(__file__)` put back in all
  three, all three fields failed, from the checkout and from the wheel.
- **Kept old bytes:** `verbatim_check/_exact.py`'s `--min-run` refusal
  still says `chitragupta.overlap_index.DEFAULT_N`. Every other changed
  string under `chitragupta/` is a docstring nothing prints;
  `prog_for`, the lock files, the logger names and `_atomic_write`'s
  temp names hold no module path. `assets/latex/chitragupta-lualatex.tex`
  still names `chitragupta/pdf_fonts.py`: render copies that header
  into its output.
- **Other hand reverts and repairs:** `bench_skill_harnesses`' `--source`
  check stays on `chitragupta/init.py`, which every checkout holds; the
  help-index guard's allowed set gains `chitragupta.core`, without which
  its `core.progname` allowance could never pass; three tests lost an
  unused `Path` import to the anchor.
- **Paths the script does not reach:** `.gitignore`, the read-fence Lua
  comment, the OpenCode plugin's `gate.js`, the bare basenames in
  `docs/TECHNICAL-DEBT.md` (two line numbers moved by the added
  imports), and skill text: `chitragupta/developer_skills.py` in
  demo-recorder's and skill-bench's SKILL.md (three copies each) and
  `chitragupta/page.py` in book-assembler's `latex-conventions.md`.
- **`hook_launchers` and `launcher_configs` write nothing**; they read
  launcher configs. The scaffold comparison covers the configs `init`
  writes and `launcher_configs.faults()` over each scaffold.

Proof, on 62365da13 and the branch head: all 11,070 test IDs still
exist once the 25 renamed files are mapped (544 IDs), less
`test_every_s5_move_has_landed`, now `..._s6a_...`; five ratchet tests,
three alias tests and the `install` entry-point case are new. 11,061
passed and 9 skipped before, 11,070 and 9 after; coverage 100% line and
branch on both. 189 invocations (S5's 162 plus `install` and each of
its six stages' `--help`, three refused stages, two usage errors,
`doctor` and an `init` usage error, by both forms) were byte-identical
from one fixed path, and again from one fixed install dir of each
wheel. `chitragupta init` (default, `--agent codex`, `opencode`, all
three, `--dry-run` twice, a second run and `--force`, by both forms,
from a checkout and an installed wheel) printed the same and wrote
trees that differ only in the 24 shipped files this PR edits; with the
base tree and the head's `chitragupta/` the 16 runs are byte-identical.
The session-start hook from v7.3.0 and from 62365da13 ran against the
head package in a scaffolded project and in a checkout with no import
error and the same output as against the base, a planted dead launcher
included. The installer's `report_launcher_faults` (both forms) and
CI's launcher step (both forms, system `python3`) ran against the
head. `release.py` built 1,235 entries from 1,232: the same files
renamed, plus the three shims, developer-only skills still out. A
no-op `corpus sync`, `ledger`, two `draft gate` runs, `review uncited`
(text and `--json`), `figure check` and `doctor`, by both forms, left
the same outputs, project tree, ledger rows and lock with three kinds
of noise normalised, each shown to differ between two base runs; the
report's version line is the one difference after the bump. The wheel
went from 1,196 to 1,199 entries, the shims. Every allowlist rule kept
its count (74, 29, 29, 2); `LEGACY_CLI` kept 19; `SHIMS` went from 3 to
6; `SHIM_TARGETS` is new with 3; `"tests/core imports cli"` went from
27 to 29. At the head `--verify` reports 23 differ and 1 added, exactly
the hand edits.

Lessons for S6b:

- `config` is imported inside strings far more than any S6a module:
  `python -c` probes in tests, hooks and docs. The text pass sees only
  dotted names, so `from chitragupta import config, x` inside a string
  is missed; scan string constants with `ast` before the run.
- `config.py:345-346`'s `"chitragupta.config_enrich"` reload is silent
  if missed: plant a stale value and show the reload still happens.
- Anchor `PACKAGE_ROOT` on `chitragupta.__file__` as `init.py` and
  `install.py` now do; `test_package_paths` bites on all of them.
- A hook or skill must never name `chitragupta.core.*`; if one needs a
  moved module, extend the alias in `__init__.py`, not the hook.
- Prove `init` by swapping only `chitragupta/` into the base tree: the
  docs sweep changes the scaffold's copied text, which says nothing
  about the code.
- Install each wheel into one fixed directory, with a `config.toml`
  beside it, before comparing; otherwise tracebacks carry the path.
- `test_top_level.py` should list the six shims (`review`, `enrich`,
  `figure`, `doctor`, `init`, `install`).

### S6b, config (7.3.11)

Landed in eight commits: the `s6b` table alone, the script's output
alone (`core_move s6b: 6 moved, 286 files rewritten`, nothing refused, a
second run `0 moved, 0 files rewritten`, `--verify` on that commit `274
equal, 0 differ`), the `PACKAGE_ROOT` anchor and hand repairs,
`test_top_level.py`, a sharper skill scan, the docs, the bump, and this
outcome. 298 files: 6 renames, 1 new, 291 edited. Differences, each the
smallest change that worked:

- **Rebased once.** #1293 merged while this branch was open and took
  7.3.10, so the bump is 7.3.11. It names no config module; the script
  run on the rebased mapping commit gave the same tree as the rebased
  script commit, and every proof below was rerun against 98e1dd139.
- **Two tests moved**, as planned: `test_config` and
  `test_path_confinement` to `tests/core/`. Neither imports the CLI.
- **No alias for config.** No shipped hook, skill, agent, installer
  line or CI step has ever imported `config` or a sibling from the top
  level: `git log -p --all -S` over `.claude/hooks/`, `.claude/skills/`,
  `.claude/agents/`, `.claude/skills-common/`, `.agents/`, `.opencode/`,
  `.codex/`, `install_full_pipeline.sh` and `.github/` finds only the
  already-broken `from chitragupta import config, context_budget` skill
  line (6856b74f2) and an installer comment; v7.3.0's hooks import
  `launcher_configs` alone. `test_skill_module_names` now reads `from
  chitragupta import x` as `chitragupta.x`, outside the two aliased
  names, so such an import would fail it; before, it read only dotted
  module paths.
- **`PACKAGE_ROOT` is anchored on `chitragupta.__file__`.** With
  `Path(__file__)` kept, `test_package_paths` failed from the checkout
  and from the wheel (the config refused: it looked for
  `chitragupta/config.toml`) and with `CONFIG_PATH` set
  (`shipped` read `chitragupta/assets/csl`, `PROJECT_ROOT` read
  `chitragupta`). Its probe's embedded `from chitragupta import config`
  became `from chitragupta.core import ...`; its expectations did not
  change.
- **The new anchor showed a fake checkout up.** `plant_package(...,
  checkout=True)` builds a `chitragupta/` whose `__path__` reaches into
  the real one; config now resolves beside that `__init__.py`, where the
  fake checkout had no `config.toml`. The session-start test failed, and
  the citation-gate hook's checkout test passed only because the gate's
  traceback also says "Citation gate FAILED". The fake checkout gets the
  `config.toml` a checkout has, and that test now also requires no
  traceback (red without the copy). No real layout puts `__init__.py`
  and `core/config.py` in different trees.
- **The reload is pinned.** The script rewrote `config.py:345-346` to
  `"chitragupta.core.config_enrich"`; a new test plants a stale
  `config_enrich.EMBED_TOP_K` and shows `importlib.reload(config)`
  refreshes it (red on the old string, `-1 == 7`).
- **Strings the text pass cannot see**: the `from chitragupta import
  config` inside `python -c` strings in `test_config`,
  `test_ledger_relocation`, `test_content_guard` and `test_package_paths`
  (each failed until edited). `test_import_direction_scan.py:622`'s
  synthetic clean-core example still says `from chitragupta import
  config`; it tests that a core import is clean and passes either way.
  No shell, YAML, JS or Markdown file imports config.
- **A guard went blind**: `test_render_output_math`'s import-boundary
  scan expanded only `from chitragupta import x`, so `from
  chitragupta.core import config` read as `chitragupta.core` and its
  "found no chitragupta imports" check failed; it now expands
  `chitragupta.core` too.
- **Every string the script changed in the four modules** is a
  docstring, except the reload's two, which had to change. No printed
  message changed; uncaught config errors print tracebacks whose frames
  name the moved files (and `config.py`'s line numbers move by one, for
  the added import), with the same message, stdout and exit code.
- **`docs/ARCHITECTURE.md` had no layout table**; it now has "Where the
  code lives". `DEVELOPER.md`'s tree follows the moved layout, and
  `docs/CONFIG.md` now names the beside-the-package fallback, which it
  had never documented. Skill and agent text names no config path, so
  none changed. `.gitignore` was out of the script's reach.

Proof, on 98e1dd139 and the branch head: all 11,095 test IDs still exist
once the 2 renamed files are mapped (229 IDs), less
`test_every_s6a_move_has_landed`, now `..._s6b_...`; the reload test,
four `test_top_level` tests and one skill-scan test are new. 11,086
passed and 9 skipped before, 11,092 and 9 after; coverage 100% line and
branch on both. The 189 invocations were byte-identical from one fixed
path, and from one fixed install dir of each wheel. Configuration, by
both forms plus a probe of every config constant, from a checkout and
from the wheel (47 runs each: inside a project, outside one with and
without a `config.toml` beside the package, `CONFIG_PATH` missing,
`CHITRAGUPTA_PROJECT` relative and pointing at an empty directory,
`CONTENT_DIR`, `BIB_FILE` and `EMBED_TOP_K` overrides, bad integer and
boolean overrides, a missing key, two bad values, no `[enrich]`
section, and a confined `--output-dir`): 26 byte-identical, 21 differ
only in traceback frames. `chitragupta init` in 16 variants printed the
same from a checkout and a wheel, and with the base tree and the head's
`chitragupta/` wrote byte-identical trees. A no-op `corpus sync`,
`ledger`, two `draft gate`, two `draft render --format tex`, `review
uncited` (text and `--json`), `figure check` and `doctor`, by both forms,
from a checkout and a wheel, left the same project tree and ledger rows;
the one difference is `uncited --json`'s version field from a checkout.
`config.shipped()` resolves the CSL style, the Vale rules and the Lua
filters from the installed wheel as before. The wheel kept its 1,199
entries, renamed. Every allowlist rule kept its count (74, 29, 29, 2,
29), `LEGACY_CLI` 19, `SHIMS` 6, `SHIM_TARGETS` 3, `config_path.py`'s
`print` entry renamed. At the head `--verify` reports 9 differ and 1
added, exactly the hand edits.

### What is left for #1279 and #1280

- **The allowlist**: `"core calls print"` 74, `"core imports
  argparse"` 29, `"core imports the cli layer"` 29, `"webapp imports the
  cli layer"` 2, `"tests/core imports cli"` 29 (the tests section D
  names). #1280 empties it.
- **`LEGACY_CLI`** (19 paths: `__main__.py`, `command_help.py`,
  `help_format.py`, the three dispatchers, the two `__main__` and nine
  `_cli` modules under `core/`), **`SHIMS`** (6) and **`SHIM_TARGETS`**
  (`doctor`, `init`, `install` into `core/`): #1279 moves the CLI into
  `cli/`, turns `corpus.py`, `draft.py` and `sync.py` into shims, and
  points the shims at `cli/`.
- **Kept old bytes that name a path that no longer exists**: the
  provenance report's "see chitragupta/passages.py"
  (`core/review/_citation_provenance_render.py`), the Docling refusal's
  `chitragupta/pdf_text/_converter.py`
  (`core/corpus/pdf_text/_converter.py`), and the `--min-run` refusal's
  `chitragupta.overlap_index.DEFAULT_N`
  (`core/review/verbatim_check/_exact.py`). Two verbatim-scan reasons in
  `core/review/verbatim_check/_embed.py` name the removed `python -m
  chitragupta.dossier sections` command. `assets/latex/chitragupta-floats.tex`
  and `chitragupta-lualatex.tex` keep comments naming
  `chitragupta/render_output/_floats.py` and `chitragupta/pdf_fonts.py`,
  because render copies those headers into its output. Each is output, so
  each needs the owner's word and, for the provenance reports, regenerated
  sample reports.
- **The move script** stays until #1279's last PR (Q9), with
  `core_move.toml` holding `s6b`.
- **Q10's edit to #1279's body** (from S1) was made on 2026-11-28: it
  names the four `workbench_*.test.js` files at `tests/topic_app/`.
