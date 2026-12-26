# 🧾 Technical debt: what is owed, and what only looks like it

Status: **reference.**

[CODE-STANDARDS.md](CODE-STANDARDS.md) says what the code must look like.
This document says where it currently doesn't and, just as important,
where it looks like it doesn't but is right. Nothing here is enforced.
The one part of this project's debt that *is* enforced, the C1/C2
ratchet, lives in `code-standards-register.toml` and
`tests/test_code_standards_scan.py`, and is [pointed
at](#-tier-1-the-debt-the-ratchet-already-holds), never restated.

**Written for** someone deciding what to take next, and for the agent that
picks this repository up cold and needs to know which surprising thing is
a bug and which is a decision. It assumes `DEVELOPER-AGENTS.md` for the
process around a change.

**Not covered here:** anything about drafts ([AGENTS.md](../AGENTS.md)),
prose standards ([WRITING-STANDARDS.md](WRITING-STANDARDS.md)), or
features not yet built ([FEATURE-ROADMAP.md](FEATURE-ROADMAP.md)). A
thing that was never built is not a debt.

## 🧭 Table of contents

- [How something gets on this list](#-how-something-gets-on-this-list)
- [Tier 1: the debt the ratchet already holds](#-tier-1-the-debt-the-ratchet-already-holds)
- [Tier 2: refactoring opportunities](#-tier-2-refactoring-opportunities)
- [Tier 5: continuous integration and the linters](#-tier-5-continuous-integration-and-the-linters)
- [Where the citation gate and pandoc differ](#-where-the-citation-gate-and-pandoc-differ)
- [What is not debt](#-what-is-not-debt)
- [What to take first](#-what-to-take-first)

## 📋 How something gets on this list

An item must meet all three conditions:

1. **It is a cost already incurred**, not a feature not yet written. "A
   module is 1,600 code lines" qualifies. "There is no citation graph"
   does not; that belongs on a roadmap, and confusing the two turns a
   debt register into a wish list.
2. **It names a file, a count, or a call site.** "The code could be
   cleaner" is a score, and
   [R3](AUTO-IMPROVEMENT.md#-the-requirements) rules out driving a score
   to zero.
3. **Someone would be worse off if it were left.** A stylistic
   disagreement is not debt.

It comes **off** the list the way it went on: in its own pull request,
against this file. Coming off means the section is deleted, not marked
done and kept. The pull request that closed an item is the record of why
it was owed and what paying it cost.

**The debt on this list is not a gate.** `python -m chitragupta.draft gate`
is the only gate in the project ([SOUL.md](../SOUL.md)). Nothing here goes
red because an item is unpaid.

`tests/test_technical_debt_scan.py` checks something else: whether this
document *describes the C1/C2 register correctly*. A wrong sentence about
the register is a factual error in prose, and it is the one class of claim
here with a machine-readable source of truth. Leaving an entry open
forever is fine; saying it is on a register it left is not.

## 🧱 Tier 1: the debt the ratchet already holds

`code-standards-register.toml` freezes **2 functions** over C1 (25
statements) and **0 modules** over C2 (250 code lines), each with its
current size recorded beside it, which
`test_every_registered_offender_records_its_current_count` keeps honest.
`tests/test_code_standards_scan.py` reads that file and is what fails a
build.

**That register is the authority, and this section does not copy it.** A
debt stated in two places will eventually be stated two different ways,
and only one of the two is checked on every run. So this tier holds no
subsections.

## 🔧 Tier 2: refactoring opportunities

Measured on 2026-12-24 at 9.43.0 over `chitragupta/` and `scripts/` (not
`tests/` or `bench/`, for the reasons in [What is not debt](#-what-is-not-debt);
R15 is the one exception, since it duplicates config rather than test
setup).
Each item is copies or sizes counted by an AST walk, not a judgement of
style. Each one also costs something already: a fix that lands in one
copy and not the other, or an edit that must split code before it can
change it. None is on the C1/C2 register, and none is a gate. Paying one
deletes its entry, in the PR that pays it.

### Logic that exists in more than one place

- **R1.** **Six temp-file-then-`os.replace` writers.** `_atomic_write.write_atomically`
  is the shared one, which 24 modules import.
  The others are `core/draft/_json_cache.py:65`,
  `core/overlap_index_doc.py:91` and `:99` (`_atomic_write_json`,
  `_atomic_write_bytes`), `core/corpus/enrich/doc_vectors.py:43`
  and `core/draft/registry/_pages.py:211`. They differ in cleanup on failure, and
  `doc_vectors.py` uses a fixed `.json.tmp` name, so two concurrent
  writers share one temp file. *Refactor:* route the other five through
  `write_atomically`. (The `retrieval_cache`/`_docling_cache` pair is a
  decision, under What is not debt.)
- **R2.** **`core/overlap_index_doc.py` and `core/overlap_skipgram.py`
  share two function bodies, identical down to the AST:**
  `fingerprint_document`
  (`:166`/`:168`) and `_save_doc_cache` (`:136`/`:139`). A third pair,
  `postings_for_gram` (`core/overlap_index_query.py:22`/`core/overlap_skipgram.py:245`),
  has since drifted apart.
  *Refactor:* one implementation, parameterised by the fingerprint type.
- **R3.** **`_area(box)` is defined four times:** `core/figure/_advisory.py:204`,
  `core/figure/_connectors.py:156`, `core/figure/_contrast.py:161` and
  `core/review/figure_layout/_geometry.py:93`, in two identical pairs.
  *Refactor:* one function in `_geometry`, where `contains` and
  `intersects` already live.
- **R4.** **The finding-id convention is implemented eight times:**
  `finding_id` in `citation_coverage.py`, `synthesis.py`,
  `uncited_prose.py`, `_citation_provenance_render.py`,
  `_claim_support_render.py`, `_citekey_union_render.py`,
  `_quotation_render.py` and `verbatim_check/_shared.py`. In all,
  `hexdigest()[:12]` appears in 11 modules. The agenda's dedup and
  `--accept` rely on every copy agreeing. *Refactor:* one `review._ids.finding_id(*parts)`.
- **R5.** **Each aid renders its report its own way.** `render_markdown` is
  defined in 11 modules, `_finding_lines` in 6,
  `_summary` in 4 and `_how_to_read` in 3, all under `chitragupta/core/review/`.
  `review.header` is the only part they share. *Refactor:* a report
  skeleton (header, how-to-read, summary, findings) that each aid fills.
- **R7.** **`_grouped` is identical** in `core/draft/registry/_pages.py:26` and
  `core/draft/registry/_terms.py:46`. *Refactor:* keep one, in `core/draft/registry/__init__.py`.
- **R8.** **The caption modules repeat one interface.** `core/draft/render_output/_equation_captions.py`,
  `_figure_captions.py` and `_tables.py` each define `references` and
  `warnings`, and the `references` of `_equation_captions.py:57` and
  `_tables.py:57` are identical. *Refactor:* one caption-kind table
  driving the three.
- **R9.** **The same `drifted` property is defined twice,** on
  `core/draft/dossier/_drift.py:103` and `core/draft/dossier/_status.py:77`.
  *Refactor:* a shared mixin, or a function both call.
- **R10.** **Two TikZ node-declaration scanners.**
  `core/review/figure_layout/_scan.py::declaration` (12 branches) and
  `core/figure/_focal.py::declaration` (12 branches) walk the same grammar:
  nested options, the first parenthesised group not introduced by `at`, and
  the label brace. They return different tuples. A spelling one learns, the
  other misses, which has already caused one fault. *Refactor:* one scanner
  returning `(options, name, label, end)`.
- **R11.** **Three ways to read the version.** `core/version.py:9` and
  `core/install.py:95` ask the installed metadata, while
  `core/envelope.py`'s `version()` reads this checkout's `pyproject.toml`
  first. Under an editable install of another checkout, `--version` and
  the report headers name different versions.
  *Refactor:* one reader, in `core/version.py`.
- **R12.** **Two subprocess wrappers in `scripts/`:**
  `check_version_bump.py:176` (`_git`) and `merge_pr.py:187` (`_gh`); a
  third, `relock.py`'s `_run`, went with that script in the move to uv.
  Each re-derives "decode UTF-8, not the locale", and `merge_pr`
  documents this by pointing at `check_version_bump`. *Refactor:* one
  `scripts/_proc.py`.
- **R13.** **Four functions called `sidecar_path`.** Two are citekey-keyed
  paths, `core/draft/_passage_sidecar.py:11` and `core/draft/tldr.py:25`, the second
  re-implementing the first's naming "the same way". The other two,
  `core/evidence_appendix.py:96` and
  `core/draft/render_output/_index_terms.py:10`, are different things
  under the same name.
  *Refactor:* one citekey-sidecar helper, and rename the other two.
- **R14.** **Four enrich stages hand-build the same result dict.** `run_stage`
  in `core/corpus/enrich/keyword_extract.py`, `topic_converge.py`,
  `topic_graph.py` and `topic_seeding.py` each spell out `{"status", "detail"}`.
  The placement was forced when the stages lived in
  `core/corpus/enrich/__main__.py` at the C2 ceiling. They have since moved to
  `core/corpus/enrich/stages.py` (60 code lines), so nothing still forces it.
  *Refactor:* a `StageResult` constructor, with every stage's shaping in
  `stages.py`.
- **R15.** **`tests/conftest.py`'s `isolated_config` restates config's paths
  by hand:** 28 entries, `CONTENT_DIR` and the 27 paths derived from it in
  `core/config.py` and `core/config_enrich.py`, "diffable by eye". A path added
  to config and missed there leaves a test writing to the real
  `content/`. *Refactor:* have config expose its derived-path table,
  and build both from it.

### Size at or near the limit

- **R16.** **Fifteen functions at exactly 25 statements**, so the next edit to
  any of them must split it first. They are
  `cli/draft/_dossier_status.py::dossier_status_lines`,
  `cli/draft/dossier.py::build_parser`,
  `core/corpus/discover/_render.py::render_topic`,
  `core/corpus/enrich/_docling_pool.py::_drain`,
  `core/corpus/enrich/topic_converge.py::run_topic_converge`,
  `core/corpus/pdf_text/_converter.py::_docling_converter`,
  `core/draft/carry/closure.py::_cited`,
  `core/draft/passages.py::source_passages`,
  `core/draft/render_output/__init__.py::render`,
  `core/draft/render_output/_pandoc.py::_pandoc_command`,
  `core/draft/spec/__init__.py::parse`,
  `webapp/agent/session.py::Session.__init__` and `Session._event`,
  `scripts/check_version_bump.py::main` and
  `scripts/release.py::build_release`. A further 123 sit at 20 to 24.
- **R17.** **No module is at the 250-line limit, but 83 sit between
  200 and 249,** the largest `core/draft/render_output/_pandoc.py` (249),
  `scripts/generate_unicode_sty.py`, `core/draft/dossier/_versions.py`
  and `core/draft/dossier/_steps.py` (248 each),
  `core/corpus/ledger_view.py` (246) and `code_standards.py` (243).
  `webapp/agent/codex.py` (228) and `webapp/agent/opencode.py` (238) were
  split below the limit at boundaries they already had. The cost is
  already visible: R14's scattered code, and `tests/conftest.py`'s table,
  which exists to dodge C1.
- **R18.** **`core/draft/render_output/__init__.py` is the hub of the render
  path:** 214 code lines, `render` at 25 statements and 14 parameters, and 47
  private names imported from its own siblings. *Refactor:* a
  `RenderRequest` value passed down, so `render` sequences steps and
  does not thread arguments.

### Signatures that thread state

- **R21.** **`core/draft/render_output/_pandoc.py::_pandoc_command` takes 17 parameters.**
  *Refactor:* the same `RenderRequest` as R18.
- **R22.** **The exact tier's three functions take 11, 11 and 8 parameters:**
  `verbatim_check/_exact.py`'s `_exact_finding:110`,
  `_exact_findings_from_groups:66` and `_exact_tier_findings:17`.
  *Refactor:* a scan-context object built once per scan.
- **R23.** **The embedding tier's three take 9, 9 and 8:**
  `verbatim_check/_embed.py`'s `_embed_tier_findings:18`,
  `_findings_within:54` and `_embed_finding:214`. *Refactor:* the same
  context object as R22.
- **R24.** **`verbatim_check/_scan_cmd.py`'s `scan_payload` (8) and
  `build_verbatim_scan` (10), and `_scan_render.render_scan_markdown`
  (7),** pass the same findings, limits and command trio from hand to
  hand. *Refactor:* one scan result value.
- **R25.** **`core/draft/dossier/_retrieval.py::log_retrieval` takes 10
  parameters,** one per column of the row it writes. *Refactor:* pass the row.
- **R26.** **`core/figure/_check.py::apply` takes 7, and
  `cli/review/_emit.py::run` takes 8,** on every aid's output path.
  *Refactor:* `run` takes an aid-output value, so adding an option means
  changing one type, not every aid's caller.

### Private names used as public API

- **R27.** **232 distinct `_`-prefixed names are imported across module
  boundaries.** The leaders are `core/draft/render_output/__init__.py` (47),
  `core/overlap_index.py` (26) and `core/review/verbatim_check/__init__.py`
  (18). A leading underscore no longer tells a reader what is safe to
  change. *Refactor:* promote the cross-module
  ones, or re-export them through each package's `__init__`.
- **R28.** **`chitragupta.cli.review._emit` is imported by 13
  modules**: it is the review layer's printing API under a private name.
  *Refactor:* make it `cli/review/emit.py`.
- **R29.** **`render_output._figures` has two de-facto-public helpers.**
  `_resolve_sibling` and `_figure_refs` are imported by 9 and 7
  modules. *Refactor:* name them as the package's API.
- **R30.** **`verbatim_check._shared._line_at` and `_masking._DraftWord` are each
  imported by 5 sibling modules.** *Refactor:* the same promotion,
  inside the package.

### Complex single functions

- **R31.** **The functions with the most branches:**
  `scripts/generate_unicode_sty.py::_styled` (14),
  `core/hook_launchers.py::faults` (12), `core/review/agenda/_render.py::_aid_note`
  (11), `core/draft/_passage_records.py::passage_records` (11) and
  `core/corpus/discover/_render.py::render_topic` (11, and at 25 statements).
  *Refactor:* table-driven dispatch where the branches are cases, as
  `_aid_note`'s are.
- **R32.** **`core/draft/_markdown_inert.py` holds two of them:**
  `_Container._block` (20 statements, 12 branches) and `_list_item`
  (9 branches), in a 233-line module whose block-opener patterns already moved to
  `_markdown_openers.py`. It is the code every gate run uses to tell
  prose from code and comments. *Refactor:* split the block scanner from
  the inline one.

## 🧱 Tier 5: continuous integration and the linters

Tiers 3 and 4 are empty. The numbers here are kept because `.pylintrc`,
`ci.yml` and `pyproject.toml` cite these subsections by number.

`ci.yml`'s `lint` job enforces four tools, each at a binary
zero-findings bar, never a `fail-under` score, because
[R3](AUTO-IMPROVEMENT.md#-the-requirements) rules out driving a number:

- `pylint --rcfile=.pylintrc chitragupta scripts .claude/hooks`
- `ruff check chitragupta scripts .claude/hooks`
- `ruff format --check chitragupta scripts tests bench .claude/hooks`
- `markdownlint-cli2` over the repository's own prose (root `*.md`,
  `docs/`, `.claude/`, `.agents/`, `.opencode/` and `plans/`)

The configuration files are the authority for what each tool checks:
`.pylintrc`'s `disable=` list carries the reason beside each disabled
category, and `pyproject.toml`'s `[tool.ruff]` carries the ruff
selection. `bench/` stays outside the linters by its own standing
decision; `bench/README.md` has the reasoning.

**One gap is open.** `pylint`'s `duplicate-code` is in `.pylintrc`'s
`disable=` list, and no other tool re-implements it for `chitragupta/`
or `scripts/`. A new duplicated block there is caught by nothing.
`tests/test_duplicate_helper_scan.py` covers module-level helpers in
`tests/` only.

### 📊 5.1 `pylint`: a measured baseline

Measured with the `.pylintrc` this project inherits from DTaaS, before
adoption: **9.50/10, 235 messages across `chitragupta/` and `scripts/`.**
Disabling the categories this repository decided against left **44 real
findings**:

| Category | Count | Disposition |
| --- | --- | --- |
| `line-too-long` (>100) | 31 | Real. Fixed by wrapping |
| `unspecified-encoding` | 7 | Fixed with the rest of the locale-codec sites; pylint saw only the `open()` calls |
| `invalid-name` | 2 | `pipeline_lock`, `interrupt_guard`: deliberate lowercase context managers; in `good-names` |
| Miscellaneous | 4 | `unused-import`, `trailing-newlines`, `use-maxsplit-arg`, `consider-using-with` |

The disabled categories are decisions, each reasoned in `.pylintrc`:
`import-outside-toplevel` (the lazy-import pattern that keeps tier-1
modules stdlib-only at import time), the docstring checks (this project
requires *why*-comments, not a docstring on every small helper),
`too-many-*` (C1/C2 already measure size, more strictly),
`broad-exception-caught` (each site carries a stated cause, checked by
ruff's `BLE001` instead) and `duplicate-code` (the open gap above).

The enrich group's third-party imports are in `ignored-modules`: they are
lazy imports that pylint still resolves statically, so a lint job that
does not install torch would otherwise report `import-error` at each.

### 📊 5.2 `markdownlint`: a measured baseline

The baseline over the repository's prose, before adoption:

| Rule | Count | Note |
| --- | --- | --- |
| `MD060/table-column-style` | 827 | Table cell padding, 89% of the total; `markdownlint-cli2 --fix` applies it |
| `MD013/line-length` | 37 | Low; prose here is wrapped short |
| `MD040/fenced-code-language` | 30 | Real: fenced blocks with no language tag |
| Everything else | 33 | Blank lines around headings and lists, trailing newlines, emphasis style |

`MD060`'s width arithmetic counts an escaped pipe (`\|`) as the two
characters it is in the source, not the one it renders as. Pad a table
cell that contains one to its source width.

Per-file exceptions are inline directives at the site that needs one.
An `overrides:` block in `.markdownlint.yaml` is inert: it is a
markdownlint-cli2 feature read only from `.markdownlint-cli2.yaml`.

### 📊 5.4 `ruff`: a measured baseline

`pyproject.toml`'s `[tool.ruff.lint]` selects `["E", "F", "BLE",
"RUF100"]`, deliberately narrower than ruff's own catalogue. `BLE` makes
a blind `except` a finding; `RUF100` makes a `# noqa: BLE001` a checked
claim instead of a comment nothing reads, so the suppression list and
the code cannot disagree. `E501` enforces line length.

Baseline for that selection, with no `per-file-ignores`: **60 findings
across `chitragupta/` and `scripts/`.**

| Rule | Count | Disposition |
| --- | --- | --- |
| `F401` unused-import | 41 | All in `__init__.py` re-exports; `per-file-ignores` |
| `E402` module-import-not-at-top | 11 | The same `__init__.py` files, importing late on purpose to dodge a circular import; `per-file-ignores` |
| `F821` undefined-name | 4 | A missing `array` import in `chitragupta/core/overlap_skipgram.py`; fixed |
| `BLE001` blind-except | 2 | Narrowed to the one exception actually raised; fixed |
| `E501` line-too-long | 1 | A table row inside an f-string template, which pylint's checker does not see; fixed |
| `RUF100` unused-noqa | 1 | A marker on an `except` that re-raises, which `BLE001` exempts; removed |

The `per-file-ignores` entry is `"__init__.py" = ["F401", "E402"]`,
because the pattern is identical at every site.

`ruff`'s pin is exact. `RUF100`'s verdict on an `except` block depends on
carve-outs such as the re-raise one above, which are narrower than
`BLE001` looks. An unpinned bump could move that verdict and turn
`ci.yml` red on a rule this project never touched.

`ruff format` uses a fixed hanging indent, never alignment to the opening
paren. `.git-blame-ignore-revs` lists the whole-tree reformat commit so
`git blame` skips it; `scripts/release.py` excludes that file from the
release archive, because it means something only against this
repository's history.

### 🎲 Tests that failed once and were not reproduced

Each failed on CI and passed on a re-run, and neither slowed routes,
20× CPU throttling nor repeated runs made it fail again. Each wait
named here now says what the page showed when it ran out
(`saying` in `frontend/e2e/page-checks.ts`), which adds no listener to
the page: 8 dispatched end-to-end runs with it passed in both browsers.

| Test | Seen | What its next failure will say |
| --- | --- | --- |
| `skeleton.test.ts`, the wait for the Revise form | 3 times | The Revise button's state, the toolbar's row and menu, open dialogs, the stage |
| `verbatim.test.ts`, the cited card after the "cited" chip | once | Every Verbatim card's state, the status dot, the messages |
| `explorer.test.ts`, the details at 1024 px | once | The detail title, the tabs, the selected row, the width |
| `authored.test.ts`, the "Filed under" toast | once | The toast's text and the console's last lines |

Two failures came from the runners, not the tests:

- **The Ubuntu test job** was cut off once while a slow apt mirror
  delivered TeX Live; its limit is now 40 minutes, from 71 runs whose
  longest took 28.9.
- **The end-to-end job** was cut off once at 15 minutes with Firefox
  still running; its limit is now 25, from 94 runs whose longest took
  15.0.

`tests/test_content_guard.py`'s end-to-end tests run a nested pytest,
3.9 s alone. They passed their 60 s limit everywhere except one local
run at a load average of 75.

## 🔍 Where the citation gate and pandoc differ

The gate reads a Markdown draft as pandoc 3.7, the bundled and CI
version, reads it, through several readings of its blocks
(`chitragupta/core/draft/_markdown_readings.py`). Every reading after the
first only adds citations, so where the gate and pandoc might differ the
gate reports the key. A key the gate reports and pandoc does not cite
fails a sound draft; a key pandoc cites that the gate does not see could
pass a fabricated one. No change trades the second for fewer of the
first.

Two shapes are known misses. Each is a strict `xfail` in
`RECORDED_MISSES` in `tests/core/draft/test_citation_gate_pandoc.py`,
which fails the day it is fixed:

| Shape | Why it stays |
| --- | --- |
| A line indented to column 13, after a blank line, under a list nested in a definition that is itself nested in a numbered list item | Pandoc 3.1 to 3.7 read the line as a paragraph and 3.15 as nothing. A rule for that column is not narrow enough to add without a miss elsewhere |
| A code span opened on a heading's line that closes on a later line, followed by an underline | Pandoc makes the heading end at the later underline. Only fuzzed text has the shape, and a reading for it would cost every draft with an open span above an underline one more pass |

Decisions that look like gaps:

- **Pandoc 3.15** gets a reading only where it costs at most about 2%
  more over-reported documents. Two are kept: a definition's lazy line
  ending at a list marker, and an example marker nested in a list after
  an example list read as a citation. The fuzz corpora still hold
  documents that 3.15 alone cites (259 of 29,000).
- **An empty part in a LaTeX key list** (`\cite{KEY, }`,
  `\cite{KEY,,KEY}`) is not reported. Pandoc never cites it: in Markdown
  the second is not read as LaTeX at all, and the first cites only `KEY`.
  Biblatex skips it, and the LaTeX kernel and natbib print `?` with a
  warning, so no reference can be invented through it. Reporting it
  would add a zero-width place to every reader of the gate's places.
  An empty group, `\cite{}`, is reported, as the empty key.
- **`[`, `]` and `(` in a citekey** stay accepted by
  `core/citekey_safety.py` and the bib reader, so the gate reports `]`
  and `(` as possible keys (`\cite]`, `\citeauthor (see`). Refusing them
  at `sync` would drop a ledger row an existing project may hold.
- **Cost.** The worst case measured, a 100,000-line draft that fires
  every extra reading, took 17.4 s against the hook's 20 s limit
  ([HOOKS.md](HOOKS.md)); real drafts fire none of the extra readings.

## 🚫 What is not debt

This is the other half of this document's job. Every item below looks like a
finding to a reviewer applying a checklist, and every one is a decision
with its reasoning attached. Changing any of them makes the codebase
worse.

| Looks like | Actually |
| --- | --- |
| Very long comments; `.github/workflows/ci.yml` roughly half prose | Debt, paid down deliberately. [The comment rules](CODE-STANDARDS.md#-the-comment-rules-record-only-what-binds) keep only constraints that still bind; the rest is trimmed when a change touches it or in a dedicated PR, never as a drive-by |
| Long developer documents (`DEVELOPER-AGENTS.md`, this directory) | Length is not the defect. Shorten by turning a late-firing rule into a command or a check, never by deleting rationale. A word budget is a continuous score, which [R3](AUTO-IMPROVEMENT.md#-the-requirements) rules out |
| `con.execute(f"PRAGMA user_version = {target}")` (`chitragupta/core/corpus/ledger.py:87`) | Not SQL injection. `PRAGMA` does not accept `?` binding, and `target` is `len(_MIGRATIONS)`, this module's own constant. The comment above it says exactly that |
| `_load_cache`/`_save_cache` duplicated in `core/draft/retrieval_cache.py` and `core/corpus/enrich/_docling_cache.py` | Different requirements, and each docstring names them: retrieval needs a per-writer-unique temp name for concurrent subagents and a per-process memo on the index file's `(path, size, mtime_ns)`, because its payload is 14 MB and is read many times per run. Docling's is neither, and says why |
| 54 broad `except Exception` handlers in `chitragupta`/`scripts` (3 more in `bench/`) | Each re-raises, logs its traceback, or carries a `# noqa: BLE001` marker that `ruff` reads. See [5.4](#-54-ruff-a-measured-baseline) |
| `--target host\|docker` accepted but never branched on | Deliberate: the probes decide, the flag is informational. Removing it is a CLI break for no gain |
| C2 permits a registered module to grow | [Deliberate](CODE-STANDARDS.md#-what-a-ratchet-is-and-the-debt-register). Pinning each to today's size fails on every ordinary edit and gets the rule turned off |
| No timestamp in any review report | A product rule: two runs over unchanged input produce byte-identical output, so reports diff across revisions |
| Tests duplicate setup instead of DRYing it | [Adopted position](CODE-STANDARDS.md#-tests): a test that reads top to bottom is worth more than a DRY one |
| `tests/core/corpus/test_pdf_text.py` at over 2,000 code lines | C2 does not cover tests, for a stated reason: a test module's length tracks the surface of the module under test |
| Tests duplicating setup, several asserts in one test, 2,000-line test modules, five tests with no assert | All four are checked positions, not drift; see `.opencodereview/rule.json`'s `tests` entry. The assert-free five are documented "does not raise" tests |
| `class TestRealConfigToml` in `tests/core/test_config.py` asserting against the real `config.toml` | Deliberate and named in its own docstring: it is a sanity check on the constants as actually computed. Unlike the two cases `tests/test_unversioned_data_scan.py` guards against, it does not claim to be testing a *default*, which is why it is that scan's one registered exception rather than a fixed test |
| `bench/repro_check.py` has no test module | It self-checks instead. `self_check()` runs from `main()` on every invocation, with assertions proving the detector can see a difference before a zero from it is believed. It is a deliberate answer to `bench/` sitting outside coverage, stated in its own docstring |
| `bench/` outside C1/C2, coverage, the release archive and the linters | A decision, not arrears; `bench/README.md`'s self-check section has the reasoning for each of the four |

## 🎯 What to take first

Ordered by what breaks if it is left, not by size.

1. **Duplicate code in `chitragupta/` and `scripts/` goes undetected.**
   See [Tier 5](#-tier-5-continuous-integration-and-the-linters). The
   cost is a fix landing in one copy and not the other. Any detector
   added must be binary, like the others.
2. **The C1/C2 register.** Each entry is taken in its own pull request,
   largest first; the register says which.
3. **From Tier 2, the copies that already disagree or can collide:**
   R1 (`doc_vectors.py`'s fixed temp
   name), R11 (the version readers) and R4 (the finding ids the
   agenda deduplicates on). Then R10, whose next TikZ spelling would
   otherwise be taught to one scanner only.
