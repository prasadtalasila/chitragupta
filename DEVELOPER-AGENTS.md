# 🤖 DEVELOPER-AGENTS.md

The contract for coding agents (and anyone else) **working on this
repository itself**, as opposed to using it to draft content. The
drafting half is
[AGENTS.md](https://github.com/prasadtalasila/chitragupta/blob/main/AGENTS.md);
the why behind both is [SOUL.md](SOUL.md). Where the code lives is in
[DEVELOPER.md](DEVELOPER.md#-repository-layout).

[AGENTS.md](https://github.com/prasadtalasila/chitragupta/blob/main/AGENTS.md)'s
citekey invariant binds code here too: no module may generate, guess or
rewrite a citekey, and no new check may be promoted into a gate beside
`chitragupta/core/draft/citation_gate.py`. That includes test fixtures,
doc examples and the committed sample project, because a fabricated
citekey in an example teaches the fabrication this project exists to
prevent.

**Where to look for what:**

- Every change: [Role](#-role), [Behavioural
  rules](#-behavioural-rules-think-before-coding),
  [Code standards](#-code-standards), and the
  [full shipping cycle](#-shipping-a-code-change-the-full-cycle), which
  is the checklist the rest of the file explains.
- Before writing code: [Module boundaries](#-module-boundaries),
  [Environment constraints](#-environment-constraints-on-this-host), and,
  for anything under `chitragupta/core/corpus/enrich/`,
  [the enrichment layer](#-the-enrichment-layer-chitraguptacorecorpusenrich-chitraguptaclienrichpy)
  and [the stage conventions](#-conventions-a-new-stage-has-to-follow).
  For anything under `frontend/`, the webapp's source, [the local
  checks](#-before-claiming-a-task-complete-run-all-local-checks) name
  its CI jobs, and
  [docs/SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md#local-webapp)
  has the controls the page is built to keep.
- Before claiming done: [the local
  checks](#-before-claiming-a-task-complete-run-all-local-checks),
  [the linters](#-the-linters-which-are-enforced), and
  [the OpenCodeReview step](#-reviewing-before-you-push-the-opencodereview-plugin).
- Landing it: [Commit messages](#-commit-messages),
  [Merging](#-merging), [Issues and pull
  requests](#-issues-and-pull-requests), and
  [Versioning and releases](#-versioning-and-releases).

## 🎭 Role

This assistant manages most of the day-to-day development here: implementing
features, writing tests first, running the full local check suite, opening
PRs, watching CI, merging, and cutting releases. Proceed autonomously through
that whole cycle for a routine code change rather than pausing to check in at
each step. Reserve pausing for decisions that are genuinely irreversible
(force-pushes, history rewrites, deleting something not obviously
regenerable) or genuinely ambiguous (a requirement with more than one
reasonable reading and no clear tie-breaker in this file or the code).

## 🤔 Behavioural rules: think before coding

Four rules about *how to work*. What the code should look like is in
[docs/CODE-STANDARDS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/CODE-STANDARDS.md).
They prioritise caution over speed; for a genuinely trivial change, use
judgement.

1. **Think before coding.** State assumptions rather than making silent
   choices. Where a requirement has more than one reasonable reading,
   present the alternatives instead of picking one silently. This is the
   "genuinely ambiguous" case under "Role" above, and it is the one time
   pausing beats proceeding.
2. **Simplicity first.** Write the minimum that solves the stated
   problem. No speculative abstraction for a single call site, no
   unrequested `config.toml` key, no defensive handling for a state that
   cannot occur. Ask whether a reviewer would call it over-engineered; if
   yes, cut it. The same applies to
   [comments and docstrings](#-comments-and-docstrings).
3. **Surgical changes.** Each changed line should trace to the requested
   task. Do not refactor unrelated code, and match the local style of
   whatever you are editing. Remove imports and helpers *your* change
   orphaned; report pre-existing dead code rather than deleting it in the
   same diff. A module already on the size register is a thing to mention
   in the PR, not a licence to rewrite it while passing through: cleanup
   happens in its own PR and against the register
   ([why](https://github.com/prasadtalasila/chitragupta/blob/main/docs/CODE-STANDARDS.md#-the-boy-scout-rule-and-surgical-changes)).
4. **Goal-driven execution.** Turn the task into a verifiable goal before
   starting: "fix the bug" becomes "write a test that reproduces it, then
   make it pass". For a multi-step change, state the plan as steps with
   the check that verifies each.

## 📏 Code standards

[docs/CODE-STANDARDS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/CODE-STANDARDS.md)
is the standard the code itself is held to. Read it before a non-trivial
change. In brief:

- **Workflows are linted at the commit.** `bash
  scripts/install_full_pipeline.sh dev-deps` installs `actionlint` and
  points `core.hooksPath` at `git-hooks/`, so a commit touching
  `.github/workflows/` is checked before it lands; `ci.yml`'s lint job
  runs the same check. The same hook reports a staged figure whose house
  style block is stale, without refusing the commit. `git commit
  --no-verify` bypasses it.
- **Two rules are machine-checked**, by `tests/test_code_standards_scan.py`
  as part of the ordinary `pytest` run: at most **25 statements** per
  function, at most **250 code lines** per module. Both are **ratchets**:
  today's offenders are frozen in a register that may only shrink, so a
  new offender fails and a fixed one must be delisted.
- **Statements, not physical lines**, because a physical-line limit
  would push the comments that must stay onto the same line as code.
- **Cognitive complexity is capped at 25, not SonarQube's default 15**,
  for the same anti-over-splitting reason. Do not split a function merely
  to satisfy an S3776 finding of 25 or below; mark it *Accepted* in
  SonarCloud instead
  ([why](https://github.com/prasadtalasila/chitragupta/blob/main/docs/CODE-STANDARDS.md#-cognitive-complexity-the-bar-is-25-not-sonarqubes-default-15)).
- Everything else in that document (naming, one-thing-per-function, the
  code-smell vocabulary) is a review standard and deliberately has no
  detector. A quality score is not a thing to drive to zero:
  [docs/AUTO-IMPROVEMENT.md](docs/AUTO-IMPROVEMENT.md)'s R3 applies to
  code as written.

### 💬 Comments and docstrings

**Record only critical details in code, and delete everything else.** A
comment or docstring may say what a code fragment, method or class must
keep doing and why a later change would break it: a constraint, a
security property, an ordering, a version pin that is load-bearing.
Write each one in a line or two. Outside tests, docstrings are few, and
most of them record a design constraint; a function whose name and types
say enough has none.

- **Delete** history, rejected alternatives, design essays, issue
  narratives and restatements of what the code already says. Git keeps
  the history, `plans/<issue>-*.md` keeps the design, and the PR
  description keeps the reasoning.
- **Tests carry no docstrings and no full-line comments**, in Python and
  JavaScript alike. Inline comments and lint directives may stay. A test's
  name says what it checks.
- **Keep a docstring that argparse renders** as a noun or verb command's
  help. A `DESCRIPTION` constant or a `help=` string is not a docstring
  and stays regardless.
- Write new code at this density from the start, not as a cleanup pass.
  Before committing, read every `"""`, `#`, `/*` and `//` your diff
  adds and cut whatever is not a binding constraint.

[docs/CODE-STANDARDS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/CODE-STANDARDS.md#-the-comment-rules-record-only-what-binds)
maps the rule onto the clean-code comment rules.

### 🔢 Issue and PR numbers stay out of skills and docs

**Never write an issue or PR number, or a link to one, in a skill, in
`docs/`, in a README, or in a file chitragupta writes into a project.**
Say what was decided or built instead: a reader of the page should not
have to open GitHub to follow it, and a number goes stale when the issue
closes. The reference belongs in the PR description, the commit and
`plans/`.

The only exceptions are the two roadmaps,
[docs/FEATURE-ROADMAP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/FEATURE-ROADMAP.md)
and
[docs/FIGURE-ROADMAP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/FIGURE-ROADMAP.md),
which track open work by its issue.

### 📐 The size ceiling and the fix's shape

**Measure the headroom before you choose the fix's shape, not after.**
The 250-line ceiling is a ratchet, so a module already near it constrains
what may be added to it, and finding that out afterwards costs the fix
twice. Two consequences:

- **A split the fix *forces* belongs in the same PR; a split you
  *chose* does not.** A forced split still traces to the task, because
  without it the task cannot land. Split at a boundary the module already
  had (a section comment, a docstring that names two jobs), say in the PR
  body which of the two kinds it was, and delist the module if the split
  takes it off the register.
- **A binding constraint can move from a docstring into a `#` comment**,
  since docstrings count toward the ceiling and comments do not. The
  standard sanctions this; state it once in the PR body, not per commit.

## 🧩 Module boundaries

**Only `chitragupta/core/corpus/bib_reader.py` parses
`bibliography.bib`.** An IEEE bibliography entry (authors, venue, volume,
pages) is formatted from the ledger's `bib_fields` column, which `sync`
populates through `bib_reader`; `chitragupta/core/draft/references.py` and
the modules under it do not, and must not, parse the bib file. Everything
else treats it as one opaque file: pandoc's `--citeproc` reads it, a book
render copies it, `corpus citations` hashes it. See
[AGENTS.md](https://github.com/prasadtalasila/chitragupta/blob/main/AGENTS.md)
for why `bib_reader` is the sole reader.

What a part *does* and what it *costs to install* are separate axes:
`chitragupta/core/draft/render_output/` is drafting-layer code that needs no
package from the `enrich` extra, which is why it is not in
`chitragupta/core/corpus/enrich/`. Likewise
`chitragupta/core/review/verbatim_check/` sits beside the other review
aids, not in `scripts/`, which holds dev tooling and no layer entry point
at all.

Imports run one way: the CLI and the webapp import the core, and neither
the core nor the webapp imports the CLI. `tests/test_import_direction_scan.py`
enforces that with no allowlist, and
[docs/CODE-STANDARDS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/CODE-STANDARDS.md#-build-order)
lists its rules and the three files exempt from one of them by name.

A command's argparse front end lives in `chitragupta/cli/`: the command
tree in `cli/main.py`, the help index and `ClickParser` in
`cli/command_help.py` and `cli/help_format.py`, and one module per verb
under `cli/<layer>/`, with no `_cli` suffix and no `__main__` block. The
top level of `chitragupta/` holds only shims: `__main__.py` for the
console scripts and `python -m chitragupta`, and one per public
`python -m chitragupta.<name>` form. A new verb's parser goes in
`cli/`, never in a shim or in `core/`.

A core function never prints, exits or writes a standard stream. It
raises a `Refusal` (`core/refusals.py`) when it cannot do its work,
emits an event (`core/events.py`) for a note or a progress line, and
returns its result; `cli/_run.py` prints all three and exits. Every
command but `webapp` is split this way, and `tests/cli/test_census.py`
fails on one that is not.

The CLI and the webapp stay in step both ways. A new verb, or a
flag that changes what a command writes, needs a row in
`core/policy/rows.py`, and then a webapp route with a parity case in
`tests/feature-parity/` or a `NO_ROUTE` entry with its reason; a new
`/api/` route needs a row it serves, or a `WEBAPP_ONLY` entry of kind
`SESSION`, `SUPPORT` or `EDITOR`. `tests/feature-parity/test_parity_census.py`
fails, naming what to add, when either is missing.

## 📂 The committed sample project is pipeline output, not prose

`docs/examples/sample-project/` is the worked example the user documentation
quotes: five synthetic sample papers and every artefact the pipeline
derives from them (drafts, dossiers, review reports, renders, a signed
spec, the topic artefacts). Two rules follow:

- **Regenerate, never hand-edit.** Every committed artefact there was
  produced by actually running the pipeline (`docs/examples/README.md` has
  the map; `docs/examples/sample-project/regenerate.sh` rebuilds the
  uncommitted substrate). A change that alters an artefact's format
  (the dossier grammar, a review report's shape, the topic graph's
  schema) makes the committed samples stale, and the fix is to re-run the
  affected command in that directory and commit its real output. The
  documentation snippets quoting the artefact must move in the same PR
  (the docs sweep in
  [the shipping cycle](#-shipping-a-code-change-the-full-cycle)'s step 4
  covers those). `assets/schemas/` is held to the same rule:
  `python -m scripts.gen_schemas` writes it from the core's types and the
  commands' parsers, and `tests/test_schemas_current.py` fails on a file
  edited by hand or left behind a type or parser change.
- **The citekey invariant holds even here.** The sample citekeys
  (`sample_*`) exist in `docs/examples/sample-project/papers/bibliography.bib`
  and were synced from real (if synthetic) PDFs; a new sample citation
  goes through the same bib-export-then-sync path, never a typed-in key.

The sample project is part of the mkdocs site and of what `chitragupta
init` scaffolds, deliberately: documentation links to its artefacts
(small snippets are quoted inline; anything larger is a hyperlink), and a
fresh project gets a safe playground. The one carve-out is markdownlint:
its negated glob is under
["The linters, which are enforced"](#-the-linters-which-are-enforced).

The harness examples beside it, `docs/examples/codex/` and
`docs/examples/opencode/`, follow the same two rules, with one
difference: their `content/` is what one harness and one local model
did, so it is replaced only by re-running that example's `run.sh`. It
is never edited, and never "corrected" where the model left the
skill's path, because recording what the model did is why the example
exists ([LOCAL-MODELS.md](docs/LOCAL-MODELS.md)).

## 🖥 Environment constraints on this host

`pip install` outside a venv is blocked (PEP 668), regardless of root
access. **This matters for the corpus layer too**: `python -m
chitragupta.corpus sync` needs `bibtexparser`, so it must be run via the
installed venv, not the bare system interpreter. `python -m
chitragupta.draft gate` is the exception (see
[AGENTS.md](https://github.com/prasadtalasila/chitragupta/blob/main/AGENTS.md)).

**Probe for a toolchain; never assume one, in either direction.**
Whether a host has root, TeX Live or Pandoc is one machine's fact, not a
project rule. The durable rule is the probe:

- **When the enrichment layer's dependencies are present:** stages that need them
  (Docling parsing; Pandoc/TeX Live rendering) work directly on the host,
  not only inside `docker/`; there is nothing docker-exclusive about
  any of them.
- **When they're absent:** don't hang, stack-trace, or silently skip without
  saying so. Every `chitragupta/core/corpus/enrich/*` stage probes its own
  prerequisites and reports one of `ok`, `partial`, `skipped` or `error`
  through `chitragupta/cli/enrich.py` rather than assuming the target
  implies availability. Keep any new stage
  consistent with that pattern instead of inventing a new fallback policy.

Install everything with:

```bash
bash scripts/install_full_pipeline.sh              # Python deps only (default) -- what every host needs regardless of OS packages
bash scripts/install_full_pipeline.sh os-deps      # apt-get: TeX Live, Pandoc, poppler-utils, ripgrep, fonts, OpenCV runtime, zip/unzip, the name `python`; then Vale and STIX Two -- needs root, opt-in
bash scripts/install_full_pipeline.sh dev-deps     # pytest and its plugins, actionlint, the git hook -- opt-in, after python-deps
bash scripts/install_full_pipeline.sh all          # os-deps + python-deps
bash scripts/install_full_pipeline.sh cpu-torch    # swap torch to the cpu-only wheel index -- opt-in
bash scripts/install_full_pipeline.sh gpu-torch    # match torch to this host's GPU driver (needs CHITRAGUPTA_PYTHON) -- opt-in
bash scripts/install_full_pipeline.sh vale         # the Vale prose linter alone -- opt-in
bash scripts/install_full_pipeline.sh actionlint   # the workflow linter alone -- opt-in
bash scripts/install_full_pipeline.sh stix-two     # the STIX Two font alone -- opt-in
bash scripts/install_full_pipeline.sh ripgrep      # ripgrep alone, which `chitragupta webapp --agent opencode` needs -- opt-in
bash scripts/install_full_pipeline.sh frontend-deps # nvm, Node (the frontend/.nvmrc major) and both npm manifests -- opt-in
```

This is **the single install script for the host, Docker and CI**:
`docker/Dockerfile` calls it once per stage as separate `RUN` lines, and
`.github/workflows/ci.yml` calls it directly, rather than any of them
having its own apt-get/pip/uv install logic. uv is the lockfile and venv
manager for all three
([docs/PACKAGING.md](docs/PACKAGING.md) covers the pip package). If you
find a dependency-order issue, fix it once in `pyproject.toml`, then run
`uv lock` to update `uv.lock` (see
[docs/UV-MIGRATION.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/UV-MIGRATION.md)),
and every target picks it up. Don't add a second install path.

The invariant that protects is **one place a dependency fact can be
written**. There are **two front doors** onto it:
`install_full_pipeline.sh` for a checkout, Docker and CI, and
`chitragupta install os-deps|enrich|images` for someone who pip-installed,
reaching the *same script's* `os-deps` stage and the *same*
`ensure_gpu_torch` function rather than a reimplementation of either.
`chitragupta install python-deps|dev-deps|all|gpu-torch` refuse by
name instead, each naming the command that replaces it, because accepting
them would run something with a different meaning than the argument
implies.

**The extras are the one declaration of each optional stack**, in
`pyproject.toml`'s `[project.optional-dependencies]` (`enrich`, `images`,
`dev` and `docs`; `webapp` is empty and kept for old install commands):
`pip install 'chitragupta-cli[enrich]'` reads the same list the install
script's `python-deps` stage does, so the two cannot drift. The one thing
pip cannot do that the install script does is match torch to this host's
GPU driver (`ensure_gpu_torch`): a bare `pip install` lands PyPI's default
wheel, and where the driver is too old for its CUDA build, torch runs on
the CPU, silently. `chitragupta install enrich` and `chitragupta install
images` therefore run `ensure_gpu_torch` after pip, and `chitragupta
doctor` names `chitragupta install enrich` when the mismatch remains.

`cpu-torch` is deliberately **not** part of `all`, and is not something
the script infers. It asserts that a GPU is absent *for good*: true of
a hosted CI runner and of a cpu-only container image, not true of a
laptop that might be a workstation next month. `ensure_gpu_torch` is the
probe; this is the assertion, and only a caller knows which it is
entitled to make. It is worth about 4GB: `docker/Dockerfile` measures a
6.2GB GPU-capable venv against 2.0GB cpu-only. `docker/Dockerfile`'s
`TORCH_VARIANT=cpu` and CI's Linux leg both call this one stage rather
than carrying their own copy of the swap.

`docker/Dockerfile` builds the same stack in a container, for hosts with
no root. CI builds its `cpu` variant on every push and PR but never
runs it; [DOCKER-DEVELOPER.md](DOCKER-DEVELOPER.md) has what is verified
by hand.

**Install this checkout editable, or not at all.** `.claude/hooks/`'s
launchers decide which `chitragupta` a hook's child imports by where the
package resolves *without* the working tree on `sys.path`
(`.claude/hooks/safe_path.py`, [docs/HOOKS.md](docs/HOOKS.md)). A checkout
whose venv also carries a non-editable `chitragupta-cli` (`pip install
chitragupta-cli` run inside this checkout's venv, instead of `uv sync` or
`pip install -e .`) reads exactly like an installed project to that
check, so its hooks run the installed copy rather than the working tree,
and a change here silently stops being what the citation gate enforces.
`scripts/install_full_pipeline.sh` and `uv sync` give you the editable
shape; never run `pip install chitragupta-cli` into the same venv
afterwards.

## 🧠 The enrichment layer (`chitragupta/core/corpus/enrich/`, `chitragupta/cli/enrich.py`)

The layer implements seven stages (Docling -> sentence-transformers/Chroma
-> BERTopic -> declared keywords -> seeded topics -> converged topic set ->
topic graph) in one script for both host and Docker. Each stage probes its
own prerequisites (docling importable, an upstream artefact present) and
reports what it found (`ok`/`partial`/`skipped`/`error`) rather than
assuming the target implies availability. Without the `enrich` extra,
every stage that needs a package from it reports `skipped`, naming the
install step, and the run exits 0. Don't "fix" a skip by
hardcoding target-specific behaviour; fix the probe if it's wrong. Which of
the four words changes the run's exit code is
[docs/LADDERS.md](docs/LADDERS.md)'s to state, not this file's. `--target
host|docker` is **informational only** for exactly that reason: the probes
decide, not the flag, so nothing branches on it.

`embed_index.py` and `docling_parse.py` are incremental: a doc whose text
hasn't changed since the last run isn't re-embedded, and a PDF whose `(size,
mtime_ns)` hasn't changed since the last run (`config.DOCLING_CACHE_PATH`)
isn't re-parsed by Docling. `topic_model.py` reuses the cached embeddings
and clusters afresh every run.

That per-document incrementality is what `--for-draft` rests on, so
don't trade it away. The flag narrows the corpus to the citekeys one
draft cites, and a narrow run and a full run can be mixed in either order
without repeating work because the caches are keyed by document and
merged, never rewritten to match the run's own view of the corpus.
`docling` is the only stage it scopes. The other six are refused, because
each writes one whole-corpus artefact with no partial form; allowing any
of them needs the Chroma collection to record its own coverage first.
[docs/LADDERS.md](docs/LADDERS.md#-scoping-a-run-to-one-draft) owns that
reasoning; keep it there rather than restating it.

No stage in this pipeline calls out to an LLM or needs an API key:
Docling, embeddings/Chroma, BERTopic, and the Pandoc/LaTeX render
step are all local. Any LLM-backed synthesis happens only via the
`.claude/skills/` drafting layer, invoked through an agent session rather
than a standalone API call.

`chitragupta/core/corpus/enrich/corpus.py` sources the enrichment corpus from
the ledger and nothing else, so every document it yields is citable and keyed by
its citekey alone. Keep it that way: the enrichment layer must never index a
document a draft would not be allowed to cite. If a paper is worth enriching, it
belongs in the reference manager: catalogue it, re-export, and re-run `python -m
chitragupta.corpus sync`.

## 🤝 Conventions a new stage has to follow

There are three:

- **Anything holding the write lock reports per document.** DESIGN.md's
  concurrency policy requires a serial section to be observably making
  progress, because an unreported one is indistinguishable from a hang: a
  correct run gets read as stuck and killed. `sync`, `docling_parse`
  and `embed_index` all emit `[done/total] <citekey>`, opened *before* the
  slow call so the reader sees the document currently under way rather
  than the last one that finished. Where it goes differs, deliberately:
  - `sync`'s stdout is a documented contract (bibliography order,
    diffable between runs, pinned by tests), so its progress and warnings
    go through `logging` to `logs/pipeline.log` instead.
  - The enrichment stages keep their stdout and *mirror* it into the same
    file via `logging_setup.say()`, which emits a report notice and logs
    one line with `extra={"file_only": True}` so the console handler
    doesn't echo it.
  - A line built across several writes is never a log record, since a
    record would withhold the citekey until the work finished:
    `embed_index` emits the opening half as one event (`embed_reached`,
    which `cli/` prints with no newline) and the outcome as another
    (`embed_done`).
  - `sync`'s and `docling_parse`'s counters are also a typed `progress`
    event, so `--json`'s JSON Lines carry them as fields: `cli/` prints
    `docling_parse`'s line from it, and nothing for `sync`'s, whose line
    stays the log record.
  - A worker process writes through `core/_child_stderr.py`, since no sink
    reaches it. `cli/` flushes every line it prints, so the tail of an
    interrupted run is not lost in a buffer.
- **Classify a failure by cause on the exception, not by matching its
  message.** `pdf_text/` sets `transient` and `timed_out` marks that
  survive the pool's pickling; `sync` reports each cause separately
  because they want opposite fixes (raise the timeout and `--reparse`
  versus fix or remove the PDF). Adding a cause means adding a mark, not
  a string match.
- **Report a partial result as a failure.** Docling's `PARTIAL_SUCCESS`
  returns a document that stops early; writing it would hand the citation
  gate a source that silently ends at page k of n. Check the status and
  raise *before* anything is written, so nothing enters the incremental
  cache.

## 🧪 Development process: agile, test-driven

Work in small, independently-shippable increments. Prefer several small,
reviewable PRs over one large one, and prefer a working, tested slice of a
feature over a complete-but-untested one. Within each increment, follow
test-driven development:

1. Write a failing test that captures the behaviour being added or the bug
   being fixed, and confirm it fails (a test that passes before
   the fix exists isn't testing anything).
2. Write the minimum implementation that makes it pass.
3. Refactor with the test suite green, if the result needs cleaning up.

This applies to bug fixes as much as features. Don't fix something you
can't first demonstrate is broken. Exception: exploratory spikes to
understand a problem before committing to an approach don't need up-front
tests, but the resulting real change does.

**A reported prescription is a hypothesis, not a specification.** An
issue, a review comment or a code report usually names both a symptom
and the fix it thinks closes it, and the two are checked separately: the
failing test reproduces the *symptom*, and only then does the prescribed
fix get to prove it turns that test green. A prescribed fix can fail to
close its own symptom, and only the test shows that; re-reading the issue
does not.

**A guard is tested against the exact shape it was blind to.** For a
check that reports "clean" the failure is silent, so a test asserting it
passes on good input proves nothing. Feed it the real pre-fix artefact
(the actual workflow block, the actual malformed row) and confirm the
test is red before the fix.

### 🧷 Finish the checkout, then baseline the suite

**A `git worktree` is a fresh checkout, and needs the same one-line
setup a fresh clone does:**

```bash
cp config.toml.example config.toml   # gitignored per-host data; a
                                     # checkout of any kind never has it
```

`chitragupta/core/config.py` refuses to import without `config.toml`
rather than falling back silently, so its absence fails tests that have
nothing to do with configuration: `.claude/hooks/`'s launchers, the CSL
resolver, the citation-gate hook.

**A finished checkout on a complete toolchain has no known failures at
all**, which makes any red yours. Without `config.toml`, tests fail across
the suite; without `os-deps`, the tests that shell out to `pdftotext`,
`pandoc` or `lualatex` fail or self-skip. With both, the only skips are
tests of a condition this host is not in (no `actionlint`, another
platform), the two that want a `papers/bibliography.bib` (gitignored
per-host data), and one that needs Python 3.14's Unicode tables.

**So baseline, and expect zero.** Write the counts down before touching
anything, then answer "did I break something?" by diffing pass and fail
counts against that record, and by name where they moved. A baseline is
for the residue you cannot remove: a partial toolchain turns real coverage
into a self-skip, which is why such a host wants `--cov-fail-under=0` (see
below). It is not a licence to carry red that the two setup commands above
would have removed. The same holds for a lint finding your commit did not
make true: name it in the PR rather than fixing it here (the
surgical-changes rule above, and step 4 of the shipping cycle).

Run it from the venv whose pin matches `pyproject.toml`: the
`.venv-full/bin/python` the command below names. A second venv
built against a different pin will disagree with CI in both directions,
which makes its red *and* its green worthless as evidence.

### 🗺 Recording a plan before you build

[docs/FEATURE-ROADMAP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/FEATURE-ROADMAP.md)
holds what would be built and in what order. For an item whose design is
underdetermined, write the plan down in `plans/` **before** the first
test, and link it from the PR.

Most items do not need one: for a mechanical change, the roadmap entry's
files, size and dependencies are the whole plan.
[plans/README.md](https://github.com/prasadtalasila/chitragupta/blob/main/plans/README.md)
has the three tests for when a plan earns its place, the shape to follow,
and the rule that a merged plan records which PR closed it.

`plans/` does not ship: it is in `scripts/release.py`'s
`EXCLUDE_TOP_LEVEL`, like `tests/` and `bench/`. It is linted, though.

## ✅ Before claiming a task complete: run all local checks

Never report a task as done on the strength of a plan or a code read alone.
Before saying so, run, in this repo:

- **The full test suite with coverage**: `.venv-full/bin/python -m pytest
  -n auto --cov --cov-report=term-missing`. `-n auto` (pytest-xdist)
  spreads it over every core: 15 minutes serial became 5 on a 32-core
  host. Bare `--cov` deliberately: what is measured is declared once, by
  `[tool.coverage.run].source` in `pyproject.toml`. This repo maintains
  100% line and branch coverage; a change that drops it needs a test
  added, not a lowered bar. `fail_under = 100` in `pyproject.toml`'s
  `[tool.coverage.report]` makes the run exit non-zero on a drop. It
  assumes the full toolchain: without pandoc/TeX Live/poppler the render
  tests self-skip, so pass `--cov-fail-under=0` on such a host.

  **This local run is the only one that compiles TeX.** CI runs `-m "not
  slow"`, leaving out every test marked `@pytest.mark.slow` (a real
  `lualatex`/`pdflatex` compile, 85% of the suite's time), so a green CI
  says nothing about the figure checks or the PDF render; your local run
  does. Mark a new test `slow` only if it compiles: a mark that leaves any
  other line uncovered fails CI's coverage step.

  **CI's Linux leg holds 100** on one runner; the Windows leg measures no
  coverage. Linux reads `coveragerc-windows.toml`, which excludes the
  lines marked `pragma: no cover-windows`: those only the `slow` tests or
  a TeX, Pandoc or poppler call reach, and Windows-only or POSIX-only code.
  `tests/test_coverage_configs_agree.py` pins the two configs to one
  floor, and this sentence to it.

  **CI's Windows leg runs the suite in slices.** It splits by sorted test
  id over four runners (`CHITRAGUPTA_TEST_SHARD=INDEX/COUNT`, read by
  `tests/shard.py`; the counts are in `ci.yml`'s `test` matrix), and the
  `test (windows-latest)` job passes only when every slice did, so a slice
  that failed or did not run fails it instead of skipping it. A pull
  request's Windows run also leaves out the `windows_redundant` tests
  (`tests/windows_redundant.py`: the feature-parity suites, the wheel
  build, and the webapp, policy, review and TikZ test files that do not name
  Windows); Ubuntu runs the same tests, and a push to `main` runs them
  on Windows too. Name Windows in a file there whose tests can differ on
  it. To run one
  slice locally, set the variable and pass `--cov-fail-under=0`, since a
  slice alone falls short.

  **A pull request's CI run skips the tests `tests/heavy.py` lists**,
  which carry the `heavy` marker: the slowest ones, and slow ones whose
  feature other tests cover, such as a test per webapp read where one
  test makes every read. The 100% floor holds without them. A push to
  `main` and your local run keep them, so a break only they would catch
  surfaces on `main` and not in the PR. When a test enters or leaves the
  list, edit that file; a name that no longer matches only stops being
  skipped.

  **CI's `lint` job runs the feature-parity suites and the source scans**
  (`tests/lint_job.py`, the `lint_job` marker), and Ubuntu's `test` job
  leaves them out: `lint` has the time, and they need neither TeX nor the
  enrich extra. Where a tool is missing on both sides a parity test
  compares two refusals and passes, so one that needs TeX or an enrich
  package belongs in that file's list of exceptions. Your local run and
  Windows keep them all.

  **A test that opens the webapp starts no spare process**
  (`tests/spare_process.py`), since closing the app waits for it. Mark a
  test `real_spare` when that process is what it checks.
- **CI's whole `lint` job, in one command**, with your dev venv active
  so `python`, `pylint` and `ruff` resolve to the pinned ones:

  ```bash
  bash scripts/check_local.sh
  ```

  It runs every step of `ci.yml`'s `lint` job in CI's order and stops at
  the first failure: the version-bump check (skipped when `HEAD` is
  `origin/main`), pylint, `ruff check`, `ruff format --check`,
  shellcheck, actionlint, markdownlint, the OpenCode plugins' node
  tests, and the Vale exemptions check. It leaves out the feature-parity
  suites and the source scans, which your full test run has run. It then
  runs every step of the `frontend` job: `npm ci` in `frontend/`,
  `vue-tsc`, ESLint, vitest at 100% coverage, the Vite build and the
  initial-JS budget (at most 170,000 bytes gzipped, `npm run size`).
  CI's install steps become checks that the tool is installed, with a
  warning when a pip or npm tool's version is not CI's pin (actionlint
  and Vale are pinned inside `install_full_pipeline.sh` instead). `npm
  ci` is the exception and runs as in CI: it writes only
  `frontend/node_modules/`. `tests/test_check_local.py` fails when the
  script and `ci.yml` part, so a step added to either job reaches the
  script in the same change. None of it is optional or CI's job alone:
  `markdownlint` in particular fails on prose that no test touches.

- **The webapp's end-to-end tests**, in `frontend/e2e/`. Each file starts
  its own server and browser through `harness.ts`, with a fake agent on
  the server's `PATH`, and `CODEX_HOME` and the XDG directories in a
  scratch directory. CI's
  `e2e` job runs them in Chrome only, to keep the job short;
  `check_local.sh` runs them in neither browser. **Firefox is therefore
  yours to run**: before you open a pull request that changes `frontend/`
  or `chitragupta/webapp/`, run `npm run e2e:firefox` and say in the PR
  that it passed. Nothing else catches a fault only Firefox shows.
  The tests need a real `rg` on `PATH`
  (`bash scripts/install_full_pipeline.sh ripgrep`), since the
  webapp chooses OpenCode only with one, and Vale
  (`bash scripts/install_full_pipeline.sh vale`), for the Edit view's
  style cards. From `frontend/`:

  ```bash
  npm run build
  npm run e2e:browser            # once: installs the Chrome e2e/chrome-version pins
  CHITRAGUPTA_PYTHON=../.venv-full/bin/python npm run e2e
  npm run e2e:firefox:browser    # once: installs the Firefox e2e/firefox-version pins
  CHITRAGUPTA_PYTHON=../.venv-full/bin/python npm run e2e:firefox
  ```

  Both browsers go into the gitignored `.cache/`. `CHROME_PATH` and
  `FIREFOX_PATH` override them, and a missing build or browser fails the
  run rather than skipping it. The tests run `axe-core` on the page, in
  both themes at 1440 and 375px, and fail on any serious or critical
  violation; `app.test.ts` first proves the check finds a seeded one.
  Safari is checked by hand on a Mac: a change to the shortcut table needs
  that check, with its result and the Safari version in the PR.
  [frontend/e2e/README.md](https://github.com/prasadtalasila/chitragupta/blob/main/frontend/e2e/README.md)
  has the Safari steps, what each file drives, the browser facts the tests
  measure, and the files that skip unless run by hand (`pdf-facts.test.ts`
  and the documentation's screenshots).

  `frontend/src/api/generated/` is built, never committed, and
  gitignored: `node scripts/gen-api.mjs`, from `frontend/`, writes one
  TypeScript types module and one Ajv standalone validator per schema
  under `assets/schemas/`, copies each `<verb>.params.json` to
  `params/<verb>.json`, and deletes what it wrote before. The
  `dev`, `build`, `typecheck`, `lint` and `test` scripts run it first,
  so CI, `check_local.sh` and `scripts/release.py` need no step of their
  own. Run it by hand once in a fresh checkout before an
  editor's TypeScript server or a bare `npx vue-tsc` can resolve the
  imports, and again after `assets/schemas/` changes. It reads
  `assets/schemas/` only, never `chitragupta/`. Never edit a generated
  module: change the core's type, run `python -m scripts.gen_schemas`,
  then the generator.

- `uv lock --check` (uv.lock still matches pyproject.toml).
- At least one real end-to-end smoke test that exercises the actual
  change against real dependencies, not only its mocked unit tests:
  e.g. if you touch a CLI script, run it for real. Unit tests catch
  regressions in logic; smoke tests catch wrong assumptions about how the
  real library behaves.

  **For `chitragupta/core/corpus/enrich/*` this is partly automated.**
  `tests/core/corpus/test_enrich_real_libraries.py` runs on every host
  that has the `enrich` extra installed, CI's included: it drives the real
  `chromadb` through `build_index()`/`search()`, and asks the real
  `sentence_transformers`/`bertopic` classes whether they still accept
  what the fakes accept. It deliberately does **not** construct an
  embedding model or fit a real BERTopic, because that would make every CI
  run depend on a ~420 MB HuggingFace fetch. So the hand-run smoke test
  still stands for anything touching `model.encode()` or the clustering
  itself; the chromadb persistence paths are covered by the suite.

Only once all of the above are green does a task count as complete.

### 🐛 Reading a red `codecov/project` on a branch you believe is 100%

Believe your local run first, and check what Codecov received before you
go looking for the coverage you lost: usually there is none to find.

Only CI's Ubuntu job uploads a report, so a commit has one session.
`codecov.yml`'s `after_n_builds: 1` holds the notification until it is
in, and `tests/test_codecov_upload_gate.py` keeps that number in step with
the upload steps in `ci.yml`: with more uploads than the number says, a
status computed before the last one lands blames the branch. Ask Codecov's
own API rather than the PR page:

```bash
curl -s https://api.codecov.io/api/v2/github/prasadtalasila/repos/chitragupta/commits/<head-sha> \
  | python3 -c 'import json,sys; t=json.load(sys.stdin)["totals"]; print(t["sessions"], t["coverage"])'
```

One session and 100.0 against a status that reported less means the
status is stale, not that coverage was lost. **No session** is a different
problem: the job produced no `coverage.xml` or the upload failed, and the
status sits pending. `fail_ci_if_error: false` means that failure does not
turn the job red, so read the upload step's log.

### 🧹 The linters, which are enforced

`.pylintrc` and `.markdownlint.yaml` come from
[DTaaS](https://github.com/INTO-CPS-Association/DTaaS), the source
[docs/CODE-STANDARDS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/CODE-STANDARDS.md)
takes its standards from; ruff's configuration, in `pyproject.toml`'s
`[tool.ruff]`, was decided here. Run all four before you push
(`scripts/check_local.sh` runs them with the rest of the lint job);
`ci.yml`'s `lint` job runs exactly these, and the paths are part of the
command: a narrower glob is how a tree stops being checked without anyone
deciding it should.

```bash
pylint --rcfile=.pylintrc chitragupta scripts .claude/hooks
ruff check chitragupta scripts .claude/hooks   # config: pyproject.toml's [tool.ruff]
ruff format --check chitragupta scripts tests bench .claude/hooks
markdownlint-cli2 "*.md" "docs/**/*.md" ".claude/**/*.md" ".agents/**/*.md" ".opencode/**/*.md" "plans/**/*.md" "!docs/examples/sample-project" "!docs/examples/*/content" "!.claude/worktrees"   # npm i -g markdownlint-cli2
```

The three negations:

- `docs/examples/sample-project/` and `docs/examples/*/content` are
  pipeline *output*, which may not be hand-edited to become lint-shaped.
  The hand-written `README.md` files beside them stay inside the glob.
- `.claude/worktrees/` holds throwaway checkouts of this same repository,
  which the first two do **not** exclude, since those patterns are
  anchored at the repo root. Without it a local run reports tens of
  thousands of findings, all inside worktrees. In `ci.yml` it is inert,
  and stays so that a contributor and CI run one command.

**Read the linter's own exit code, not a pipeline's.** `pylint … | tail`
reports `tail`'s status, so a real finding passes for a clean run.

**All four are blocking, at a binary zero-messages bar**, never a
`fail-under` score, because
[R3](docs/AUTO-IMPROVEMENT.md#-the-requirements) rules out driving a
number. The tree is at zero for all four, which is this file's own rule
that **a check that has not been made to pass must not ship.**

The configuration decisions that still bind:

- **The enrich extra's imports are in `.pylintrc`'s `ignored-modules`**
  rather than installed in CI: pylint resolves lazy imports too, so a lint
  job that does not download torch would report `import-error` against
  all of them.
- **`line-too-long` (C0301) is on**, and wins over the C2 file-length
  ratchet where the two pull against each other.
- **`MD060` (table cell padding) is on**; `markdownlint-cli2 --fix`
  does that pass, not a person. It counts an escaped pipe (`\|`) as the
  two characters it is in the source, so pad such a cell to its source
  width.
- **ruff's `select` is `["E", "F", "BLE", "RUF100"]`, not ruff's own
  (much broader) default.** `BLE` (blind `except`) is the rule ruff is
  here for; `E`/`F` are the core correctness checks plus line length;
  `RUF100` turns a `# noqa: BLE001` into a checked claim instead
  of a comment nothing reads.
- **`per-file-ignores` covers `__init__.py`'s `F401`** wholesale rather
  than per-line `noqa`s: each re-exports a submodule's public name.
- **ruff's own version is pinned exactly**, because `RUF100`'s verdict on
  a given `except` block depends on undocumented carve-outs, so an
  unpinned bump could redden the job on a rule this project never
  touched.
- **`ruff format`'s roots are wider than either linter's**: `tests/` and
  `bench/` are formatted though neither is linted. Its hanging-indent
  style is accepted as is.
- **`.git-blame-ignore-revs` lists whole-tree reformat commits.** This
  repository squash-merges, so a reformat's SHA on `main` exists only
  after the merge, and its entry lands in a follow-up PR.

`.gitattributes` (`* text=auto eol=lf`) normalises line endings, because
tests here scan this repository's own source and CI's Windows leg must
read byte-identical files.

## 🔍 Reviewing before you push: the OpenCodeReview plugin

**This is a required step in the cycle.** Step 3 of
[Shipping a code change](#-shipping-a-code-change-the-full-cycle) is to run
it on the branch and act on what it finds, before the PR is opened, with
the same standing as the local check suite above it.

[OpenCodeReview](https://github.com/alibaba/open-code-review) is a Claude
Code **plugin**, installed per-host from the `alibaba/open-code-review`
marketplace and enabled in the user's own `settings.json`. It is not a
dependency of this repository, and is not part of CI, so it is the
developing agent that has to invoke it. Nothing else will. If the plugin
is not available on this host, skip it and **say so in the PR's test
plan**, rather than installing it mid-task or letting its absence pass
unmentioned.

It provides two skills:

| Skill | Who reviews | Needs an LLM endpoint |
| --- | --- | --- |
| `/open-code-review:delegate-review` | **You do.** The skill has OCR select the files and resolve the rules, then hands you each diff to review yourself | **No** |
| `/open-code-review:review` | **A separate model call.** The skill drives `ocr review`, which sends each file to a configured endpoint and returns comments | **Yes** |

**Prefer `delegate-review` here, and not only as a fallback**: the agent
doing the reviewing is already carrying
[docs/CODE-STANDARDS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/CODE-STANDARDS.md),
the layer boundaries and the citekey invariant, which a detached CLI call
does not have. `review` additionally needs `OCR_LLM_URL`/`OCR_LLM_TOKEN`/
`OCR_LLM_MODEL`, `~/.opencodereview/config.json`, or
`ANTHROPIC_BASE_URL`/`ANTHROPIC_AUTH_TOKEN`; with none set it exits on
`resolve LLM endpoint` and nothing has been reviewed.

**Say which one ran.** "OCR reviewed the branch" and "I reviewed the
branch against OCR's rules" are different claims, and only one of them is
usually true.

**Say how much of the branch it saw, too.** OCR cannot review Markdown at
all, so on a prose-heavy branch the review covers a fraction of the diff.
Put the count in the test plan.

**Two things about installing it.** `npm i -g
@alibaba-group/open-code-review@1.9.9` puts the binary at `$(npm prefix
-g)/bin/ocr`, which may not be on `PATH`. It is pinned because the
extension list and schema below are facts about this exact release. And
npm's `allow-scripts` default blocks the package's postinstall, which is
survivable (the shipped binary still runs) but prints a warning that
reads like a failed install.

### 🚫 What the plugin does and does not reach

`.opencodereview/rule.json` is what makes it worth running here. OCR's
built-in rule is generic Python review: it would flag things that are
deliberate in this tree, and it does not know the citekey invariant, the
layer boundaries, C1/C2 counted in statements, or the `encoding="utf-8"`
rule. The project file replaces it for `chitragupta/`, `tests/`,
`scripts/`, `bench/` and `.github/`, and excludes `content/` and
`papers/`: the user's drafts and their personal bibliography have no
business being sent to a third-party endpoint.

**It cannot review Markdown, so it cannot review the documents that
govern this project.** OCR opens only extensions it recognises as code
and drops the rest *before* rules are consulted, reporting
`exclude_reason: unsupported_ext`. In v1.9.9, `.py`, `.json`,
`.yml`/`.yaml`, `.sh` and `.toml` are reviewed; `.md`, `.txt`, `.rst` and
`.cfg` are not. So `AGENTS.md`, this file, `docs/CODE-STANDARDS.md` and
every skill in `.claude/` are outside it entirely, and a clean OCR run
says nothing about them.

What *does* cover Markdown: markdownlint, for style and structure
(["The linters, which are enforced"](#-the-linters-which-are-enforced));
the doc-drift tests, such as `tests/test_technical_debt_scan.py` and
`tests/test_docs_pins.py`, for the claims that have a machine-readable
source of truth; and a human reading the diff for everything else, which
is the one check with no detector and stays that way.

Two traps:

- **`ocr rules check <path>` is a rule *lookup*, not a coverage check.**
  It resolves a rule for a file OCR would never open. The command
  that answers "will this file actually be reviewed?" is
  `ocr delegate preview --format json`, whose `excluded_files` carries
  the reason. `tests/test_opencodereview_rules.py` pins both halves
  (that no glob is orphaned, and that no rule targets an extension OCR
  will not open), because an orphaned glob fails *open*: OCR silently
  falls back to its built-in rule and still exits 0.
- **The `ocr` binary may not be on `PATH`.** A user-prefix npm install
  puts it in `~/.npm-global/bin`, so the plugin's own `which ocr`
  prerequisite check reports NOT INSTALLED on a host where it is
  installed. Check that before concluding the tool is absent.

### ⚠ It is an aid, not a gate

Same standing as the review layer ([SOUL.md](SOUL.md)): nothing here
blocks on it, `python -m chitragupta.draft gate` remains the only gate, and a
finding is a claim to agree or disagree with. Judge each against
[docs/CODE-STANDARDS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/CODE-STANDARDS.md)
rather than adopting it because a tool said so. A change made only to
silence a reviewer is the failure mode that document's R3 is about. The
plugin's `review` skill offers to apply fixes autonomously; the
surgical-changes rule above still governs what may land in your diff.

Nothing checks that the rules in `.opencodereview/rule.json` are obeyed,
so a clean run is not evidence of anything beyond what OCR could open.

## 💬 Commit messages

Title line: imperative mood, concise, describes the change's effect (not
"updated files" or "misc fixes"). PRs are squash-merged, and **the PR
title is what lands**: `squash_merge_commit_title` is `PR_TITLE`, so it is
the PR title unconditionally, whatever the branch's commits are called.

**Never add the PR number by hand**, anywhere: not in the PR title, not
in a branch commit, not in a merge subject. GitHub appends it when it
composes the title (e.g. `Fix reconcile drift detection (#42)`), so
writing it in as well is how you get `(#42) (#42)`.

Body: a blank line, then a bulleted list of the specific, concrete changes,
each bullet starting with a present-tense verb (Fix, Add, Remove, Migrate,
Upgrade) and naming what actually changed, not vague summaries. No
preamble paragraph before the bullets. Lines wrap at 72 characters, with
continuation lines indented two spaces. No closing keyword (`Closes #N`):
it closes whichever issue it names when the commit lands, so it belongs
in the PR description. For example (style, not this repo's literal
content):

```text
Fix reconcile drift detection, secret handling, and stale config warnings

- Fix reconcile to detect and reprovision users whose containers are
  gone, refuse `--fix` when Docker is unreachable or `--output-dir`
  differs from cwd.
- Restore secret-file exclusion in build.py, consolidate
  SECRET_FILENAMES, and chmod secret files 0600 unconditionally.
- Warn on stale root `.env` from install/update/generate paths; remove
  dead code no longer reachable after the above.
```

**Co-authors are the one trailer, and only people.** A change built on
someone else's work credits them after the bullets: one blank line, then
one `Co-authored-by: Name <email>` line per person, unwrapped, using
their GitHub noreply address (`ID+login@users.noreply.github.com`)
rather than a personal one. No LLM, AI agent or bot is ever a co-author,
in this body or in a branch commit, and `merge_pr.py` refuses a trailer
that names one. Nothing else may follow the blank line.

**You write the body, in the PR description's `## Commit message`
section**, as one ```` ```text ```` fence holding exactly the text above
minus the title; the template carries the empty fence. That text lands
on `main` byte for byte, or the merge is refused. It is checked twice,
by the same code (`CommitBody` in `scripts/merge_pr.py`, whose docstring
is the grammar):

- **While the PR is open**, by `.github/workflows/commit-message.yml`,
  which re-runs whenever the description is edited. It is meant to be a
  required check (see [the settings](#-what-the-repository-settings-fixed-and-what-they-could-not)
  for its status), so a malformed body is red before review rather than
  at merge.
- **At merge**, by `python scripts/merge_pr.py <N>`; see
  [Merging](#-merging).

Nothing else in the description reaches the commit. The template is a
*review* document, and the body is written for a different reader, so it
is written, not extracted.
[plans/827-commit-message-format.md](https://github.com/prasadtalasila/chitragupta/blob/main/plans/827-commit-message-format.md)
has the reasoning.

## 🔀 Merging

Squash, enforced by configuration rather than by convention:
`allow_merge_commit` and `allow_rebase_merge` are both `false`, so it is
the only method the repository offers. Merge with:

```bash
python scripts/merge_pr.py <N>
```

It reads the body from the PR description's `## Commit message` fence,
checks it against the format in ["Commit messages"](#-commit-messages),
prints it, and calls `gh pr merge <N> --squash --match-head-commit
<head> --body-file -` for you, pinned to the head commit its checks
read, so a push after the check makes the merge fail.
A body that breaks the format is refused with the line number, the rule
and the offending line (shown escaped, so an invisible character is
visible); a description with no such section is refused with the empty
section to paste in. Nothing is stripped, joined or rewritten, and there
is no fallback to the branch's commit subjects. It warns, without
refusing, about a closing keyword inside a code span in the description,
which GitHub ignores. `--dry-run` does everything but merge; `--check`
reads a description on stdin and only checks it, which is what CI runs.

### 🚦 It refuses a merge that would lose the version bump

Immediately before calling `gh pr merge`, it runs `git fetch origin
--tags`, fetches the PR's head commit, and then runs
`scripts/check_version_bump.py --offline`, **the same script `ci.yml`
runs**. If that exits 1, it prints why and **exits 1
without merging**. `--dry-run` reports the same verdict.

**The `git fetch` is what makes it work.** The script reads `origin/main`
and the tag list out of local git, so without a fetch it compares against
whatever this checkout last saw, and the merge or tag that causes a
collision lands *inside* the window being checked.

**This is not a duplicate of the CI check, and step 7 below cannot
replace it.** `ci.yml` checks the merge commit GitHub built at
`pull_request` time, and step 7 is a check a person performs *before*
merging; another PR can merge, or push a tag, after either. Two branches
picking the same version produce a *byte-identical* `version =` line, so
git merges it with no conflict and `mergeable_state` stays `clean`;
nothing else looks.

Three consequences follow:

- **There is no `--force`.** A refusal's remedy is to bump the version,
  which you have to do regardless.
- **Exit 1 blocks whatever caused it**, a base ref that cannot be read
  or a fetch that fails included. A merge is itself a network operation,
  so where this cannot tell, `gh pr merge` was not going to work either.
- **It reads this worktree's `pyproject.toml`**, and refuses when the
  PR's head commit carries another version. Run the command from the
  branch being merged, with every commit pushed.

**It still does not remove the habit of checking after the merge.**
Nothing can close the window *after* `gh pr merge` returns, so re-read
`main`'s version before pushing a tag:

```bash
git fetch origin -q --tags
git show origin/main:pyproject.toml | grep -m1 '^version'   # must be yours
```

**No `--subject`, and no `(#N)`.** GitHub composes the title from the PR
and appends the number itself; `--subject` takes your string verbatim
instead. The script does not offer the flag. Since the PR title becomes
the commit subject, it is held to two of the body's rules: a title with
a control or invisible character, or with a closing keyword, is refused,
`--dry-run` included.

**A merge without the script loses the body.** Without `--body-file`, no
value of `squash_merge_commit_message` produces the documented shape. So
the merge side is enforced by being the one documented command, and the
pull-request side by a check.

### ⚙ What the repository settings fixed, and what they could not

The repository is configured with:

```bash
gh api -X PATCH repos/prasadtalasila/chitragupta \
  -f squash_merge_commit_title=PR_TITLE \
  -F allow_merge_commit=false -F allow_rebase_merge=false
```

`PR_TITLE` settles the title, and disabling the other two methods makes
squash a fact about the repository. **No setting settles the body**:
`squash_merge_commit_message` takes exactly three values (`PR_BODY`,
`COMMIT_MESSAGES`, `BLANK`), and none of them transforms the text. That is
why the author writes it (["Commit messages"](#-commit-messages)).

Two settings complete that, and both need the repository owner. They
are an open action until the owner applies them; until then the body
setting is `PR_BODY` and the `commit-message` check is advisory:

```bash
gh api -X PATCH repos/prasadtalasila/chitragupta \
  -f squash_merge_commit_message=BLANK
```

- **`BLANK` replaces `PR_BODY`.** A merge that bypasses `merge_pr.py`
  (the web UI's button) then lands a title and no body, instead of the
  raw description with its tick-boxes and anything a bullet smuggled in
  (a `Co-authored-by:` trailer, a live `Closes #N`, an escape sequence).
- **`commit-message` becomes a required status check** on `main`, in
  the repository's `main` ruleset (which is disabled today) or in branch
  protection. A required check can be selected only once it has reported
  at least once.

When the owner applies them, replace this paragraph with the fact.

## 🎫 Issues and pull requests

Templates live in `.github/`, where GitHub picks them up automatically;
don't restate their section list here:

- `.github/pull_request_template.md`: auto-populates every new PR.
- `.github/ISSUE_TEMPLATE/bug_report.md` and
  `.github/ISSUE_TEMPLATE/feature_request.md`.

A PR title is held to the same bar as a commit's title line, since it
becomes the commit title on `main`: concise, describes the effect. The
template's **Test plan** section is not a formality: fill it from what you
actually ran (see "Before claiming a task complete" above), not from what
you intended to run.

The template's `## Commit message` fence is the commit body and is the
only part of the description that reaches `main`; the rest is for the
reviewer.

Merge method: squash ([Merging](#-merging)). Each PR becomes exactly one
commit on `main`.

**Dependabot PRs.** `.github/dependabot.yml` opens one grouped PR a
week that bumps the workflows' pinned action SHAs. It arrives
red, as expected: Dependabot neither raises
`pyproject.toml`'s version nor writes a `## Commit message` section,
so `lint`'s version-bump check and the `commit-message` check both fail
on it. Finish it like any other PR. Check out its branch, push a PATCH
bump ("Versioning and releases" below: CI/workflow-only), add the
commit-message fence to the description, and merge it with
`scripts/merge_pr.py`. Dependabot-triggered runs do not get the
repository's Actions secrets, so the SonarQube scan may fail on its first
run too, and no coverage may reach Codecov. Your push re-runs CI as you,
with the secrets, and that run is the one to read. Check the new
`# vX.Y.Z` comments against the action's release notes before merging: a
major-version jump can change behaviour. Dependabot cannot see the `uv==`
pins in the workflows' `run:` lines or `scripts/uv-requirements.txt`;
bump those together, by hand.

## 📦 Versioning and releases

Semantic versioning (`pyproject.toml`'s `[project].version`), bumped
according to the most significant change in the release, not the number
of commits:

- **PATCH** (x.y.Z): bug fixes, documentation-only changes, CI/workflow-only
  changes, test-only additions: nothing that changes what the pipeline
  does or how it's invoked.
- **MINOR** (x.Y.0): new backward-compatible functionality: a new
  script, a new `chitragupta/` module, a new optional config key, a performance
  improvement that doesn't change output shape.
- **MAJOR** (X.0.0): breaking changes: anything that changes an
  existing citekey/output format, removes or renames a `config.toml` key
  without a fallback, changes a CLI's argument shape, or otherwise
  requires an existing user to change how they invoke or configure the
  pipeline.

**Only a MAJOR or MINOR version is released.** A PATCH version is
merged to `main` with its bump and stops there: no tag, no GitHub
Release, no PyPI upload. Its changes reach users with the next MINOR or
MAJOR release, whose notes cover them.

`.github/workflows/release.yml` enforces this. It runs only for a tag
shaped `vX.Y.0`, and its `release` job refuses any other tag; the
`publish-pypi` job runs only after that job has. A `vX.Y.Z` tag pushed by
mistake starts nothing: delete it (`git push origin :refs/tags/vX.Y.Z`).
[docs/PACKAGING.md](docs/PACKAGING.md) has the reasoning.

Every PR still raises the version, a PATCH one included.
`scripts/check_version_bump.py` fails when the version is not above
`main`'s, is already tagged, or is already on PyPI (it only warns when
PyPI cannot be reached). It compares against `main` as well as the tags,
so an untagged PATCH version on `main` is spent like any other. Its
"never been released" warning looks for the `vX.Y.0` tag of `main`'s
version, and stays quiet while `main` sits on a PATCH above a released
MINOR.

Release notes go in the GitHub Release body, not the git tag message.
`.github/RELEASE_TEMPLATE.md` has the shape to follow. GitHub does *not*
pick that file up automatically, so copy from it by hand when drafting a
release.

## 🚢 Shipping a code change: the full cycle

Any change that touches code (not a docs-only change) goes through the
complete cycle, and isn't done until every step below has succeeded,
not merely started:

1. Branch off `main`, commit (see "Commit messages" above), push.
2. Decide the version bump (see "Versioning and releases") and update
   `pyproject.toml` as part of the same branch. `release.yml` verifies
   the pushed tag against `pyproject.toml`'s version, so the
   bump has to land *before* the tag exists, i.e. in this PR, not after.
   A PATCH bump is never tagged, and it lands in the PR all the same.
   A PR that changes a file under `assets/schemas/` lists each changed
   file and its class from
   [CLI.md's table](https://github.com/prasadtalasila/chitragupta/blob/main/docs/CLI.md#-what-counts-as-a-breaking-change)
   under a "Schema changes" line in its description, and the bump is
   the highest class among them. No test checks it; the review does.
3. Run the [OpenCodeReview plugin](#-reviewing-before-you-push-the-opencodereview-plugin)
   over the branch and act on what it finds. Nothing invokes it for you,
   so if this step is skipped it does not happen. Record in the PR's test
   plan which skill ran, or that the plugin was unavailable.
4. **Read the documentation the change touches or makes stale, and fix
   what you find.** OCR does not reach Markdown, so for docs this step
   *is* the review. Run three different searches, not one:
   - **The docs your diff already edited.** Read them for internal
     consistency: a table whose row count no longer matches its own
     prose, a diagram whose exported `.mmd`/`.svg` drifted from the
     fenced block it was rendered from, a cross-reference to a section
     you renamed.
   - **Everywhere else your change made something else false.** A new
     item added to an existing set is the usual trigger: it moves a
     count, a "the other N", an enumerated list, or an ordinal ("the
     Nth aid") in every place that already stated the old total:
     files nowhere in your diff, found only by grepping the repository
     for the specific number or name your change moved. A new review aid,
     for example, moves "the other N" in code docstrings, `docs/CLI.md`,
     `docs/ARCHITECTURE.md`, `docs/FEATURES.md`, `docs/DIAGRAMS.md` and
     its rendered exports. Watch for the opposite mistake too: do not bump
     a count on the assumption that a new item changed what *existing*
     code reads. If the code was not touched, revert the doc rather than
     changing the code to match a claim nobody verified.
   - **What the documentation already decided, which your change may
     have just contradicted.** A rationale for **rejecting** a design is
     the dangerous shape, because it reads as history and is in fact a
     constraint: `docs/DESIGN.md` turns down locking the ledger because
     that "would force a run into one transaction, discarding the
     incremental commit points on a crash", so a fix that batches `sync`'s
     commits contradicts it, and no test would say so. Grep the
     documentation for the **claim** your change touches, not for the
     files in your diff.

   The size of a diff predicts nothing about the size of its sweep: a
   sentence fixed in four places can have three more verbatim copies.

   A doc that was already stale *before* your change touched
   anything (traceable with `git log -1 -L<line>,<line>:<path>` to a
   commit that predates yours) is a real problem worth naming in the
   PR description, but fixing it is not this step's job, by the
   surgical-changes rule above. The line is whether *your* commit is what
   made the sentence false.
5. Open a PR against `main` (see "Issues and pull requests" above).
6. Wait for `.github/workflows/ci.yml` to complete on the PR and confirm
   it's green. If it fails, fix the actual cause (see "Before claiming a
   task complete") and push again; don't merge past a red check.
7. **Check that `main` has not moved since CI last ran.** If it has,
   merge or rebase onto it and **do the whole cycle again from step 2**:
   re-decide the version bump, re-run every local check, and wait for CI
   on the new head. CI builds the *merge* commit for a `pull_request`
   event, so a branch that went green against an older `main` can be
   **green on a state that no longer exists**. The version is the usual
   casualty, because two branches picking the *same* number merge without
   a conflict. `scripts/check_version_bump.py` fails CI on that, but only
   on a run that actually happened.
8. Squash-merge the PR: `python scripts/merge_pr.py <N>` (see "Merging"
   above). It re-checks the version against `main` and the tags at the
   last possible moment and refuses rather than merging a collision,
   which catches the case step 7 cannot: a PR that merges in the seconds
   after your check.
9. **A MAJOR or MINOR version only:** tag `v<version>`, and **read
   `main`'s `pyproject.toml` again first** rather than trusting the
   number you bumped to: a tag pushed on a collided version names
   somebody else's content. **A PATCH version is done at step 8:** push
   no tag and make no release.
10. **A MAJOR or MINOR version only:** confirm
   `.github/workflows/release.yml` completed, the resulting GitHub
   Release has its assets attached (`chitragupta-<version>.zip`,
   `chitragupta-docker-<version>.zip`, and the wheel and sdist), and
   the version is on PyPI. This is the deliverable, not the tag or the
   merge by itself. Write the release notes to cover every PATCH merged
   since the previous release as well.
