# 🛠 Developer guide

This guide covers running the tests, the source layout and known gaps, for
someone changing this repository. The rules a change has to follow are in
[DEVELOPER-AGENTS.md](DEVELOPER-AGENTS.md); using the pipeline starts at
[README.md](README.md).

## 🧭 Table of contents

- [Running tests](#-running-tests)
- [Benchmarking the parser](#-benchmarking-the-parser)
- [Writing a script that drives the enrichment layer](#-writing-a-script-that-drives-the-enrichment-layer)
- [Repository layout](#-repository-layout)
- [Figures and copyright](#-figures-and-copyright)
- [Citation provenance](#-citation-provenance)
- [Open questions and unbuilt features](#-open-questions-and-unbuilt-features)

## 🧪 Running tests

```bash
cp config.toml.example config.toml                      # once per checkout
bash scripts/install_full_pipeline.sh python-deps       # .venv-full/ and the enrich extra
bash scripts/install_full_pipeline.sh dev-deps          # pytest and its plugins, into the same venv

# The full suite with coverage, over every core (pytest-xdist)
.venv-full/bin/python -m pytest -n auto --cov --cov-report=term-missing
```

On a host without pandoc, TeX Live or poppler the render tests skip, so
add `--cov-fail-under=0` rather than lower the 100% bar.
[DEVELOPER-AGENTS.md](DEVELOPER-AGENTS.md#-before-claiming-a-task-complete-run-all-local-checks)
has every other check to run before a change is done, and what CI runs
differently.

A test that runs past `pyproject.toml`'s `timeout` (60 s, pytest-timeout)
fails with its stack. On Windows, where the plugin can only end the whole
worker, `tests/timeouts.py` interrupts the test and skips it, naming it in
the skip reason; one it cannot interrupt still ends the worker. CI gives
its Windows tests 240 s and lists every such skip as a warning.

**The enrichment libraries are faked, with one exception.** docling,
chromadb, bertopic and sentence-transformers are mocked through
`sys.modules`, for fast, deterministic unit tests.
`tests/core/corpus/test_enrich_real_libraries.py` drives the *real*
`chromadb` through `build_index()`/`search()`, and asks the real
`sentence_transformers`/`bertopic` classes whether they still accept the
keywords the fakes accept, so it notices the day the fakes stop being
faithful. It skips what is not importable, and it never downloads an
embedding model.

**A few tests run real binaries end to end**, and skip when `pdftotext`,
`pandoc` or a TeX engine is not on `PATH`:
`tests/core/review/test_feature_workflows.py`, and the `TestRenderReal`
and `TestExtractTextReal` classes.

## ⚡ Benchmarking the parser

`bench/` measures what a full `docling` parse of the bib corpus costs on
a given machine, and what other design choices cost or change. It is kept
out of `tests/` because the parser sweep takes a couple of hours, needs
real PDFs and a GPU, and answers "how long, and what is the bottleneck"
rather than pass or fail. It does not ship.

- [bench/README.md](https://github.com/prasadtalasila/chitragupta/blob/main/bench/README.md)
  covers how to run each script and what each switch measures.
- [bench/RESULTS.md](https://github.com/prasadtalasila/chitragupta/blob/main/bench/RESULTS.md)
  is the dated record, newest last, with raw per-run data in
  `bench/results/`. Read its "Which sections are current" table before
  quoting a number: conclusions that later runs overturned are kept,
  marked, rather than deleted.
- [bench/PARALLELISM-PLAN.md](https://github.com/prasadtalasila/chitragupta/blob/main/bench/PARALLELISM-PLAN.md)
  records what is still unknown, and what to measure before changing it.
- [docs/PERFORMANCE.md](docs/PERFORMANCE.md) says what each setting costs,
  and [docs/PARALLELISM.md](docs/PARALLELISM.md) how the worker pool is
  built on those measurements.

What the code relies on:

1. A `docling` parse is CPU-bound. A GPU alone buys little; turning OCR
   off (`[parser].ocr = false`, the default) buys more, because OCR
   competes for the same CPU the worker pool needs.
2. The pool gives each worker its own GPU rather than letting every
   worker resolve to `cuda:0`, and `worker_ceiling()` clamps its size.
3. About 1% of documents come back with a different quotable passage on
   a re-parse, even with the same configuration
   ([docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#-what-is-reproducible-and-what-is-not)).

## 🧠 Writing a script that drives the enrichment layer

`chitragupta.core.corpus.enrich.docling_parse.parse_corpus` and `python -m
chitragupta.corpus sync` both use
a worker pool when `[parser].workers` is above 1, and every start method
they can pick (`forkserver` or `spawn`; see `[parser].start_method`)
re-imports the calling program's `__main__` in each worker. Any script of
your own that calls them must guard its top level:

```python
if __name__ == "__main__":
    main()
```

Without it, every worker re-runs the script on startup and the pool dies
with `BrokenProcessPool`. The package's own entry points are guarded.

## 📁 Repository layout

[docs/ARCHITECTURE.md](docs/ARCHITECTURE.md#-where-the-code-lives) says
what each part of `chitragupta/` holds; a module's own docstring says what
it does.

```text
README.md                 the user-facing overview and Quickstart
SOUL.md                   one page: why this exists, the one invariant, what it refuses to become
CLAUDE.md                 routes an agent to the file that governs its task
AGENTS.md                 instructions for agents drafting *with* the pipeline
DEVELOPER-AGENTS.md       instructions for agents changing *this repo*
DEVELOPER.md              this file
DOCKER.md                 running the toolchain image and the agent image
DOCKER-DEVELOPER.md       how those two images are built and verified before a release
chitragupta/              the package
  *.py                      shims only: one per `python -m chitragupta.<name>` form, `__main__.py` for
                            the `chitragupta`/`cg` console scripts, and `sync.py`, which refuses with
                            exit 64
  cli/                      every parser and everything that prints: main.py's command tree, one
                            module per verb under corpus/, draft/, review/ (thirteen aids, and the
                            verbs that file no report), figure/, profile/ and config/.
                            command_help.py holds each one-line help, read without importing a layer.
                            cli/corpus/ imports only the verb it was given, so `ledger` never pays for
                            sync's bibtexparser; cli/draft/gate.py and its core import only the
                            standard library, so the gate runs under a bare python3
  core/                     every module behind the entry points, grouped by layer: corpus/ (with the
                            optional enrich/), draft/, review/, figure/, profile/, policy/ and tokens/. What more
                            than one layer reads sits in core/ itself: config.py, runlock.py,
                            overlap/, reference_entries.py
  webapp/                   the loopback-only webapp's server (docs/SECURITY.md)
frontend/                 the webapp's source: a Vue 3 + Vite app, its vitest tests and its end-to-end
                          tests in e2e/; never shipped (docs/PACKAGING.md). src/api/generated/ is
                          written from assets/schemas/ by scripts/gen-api.mjs, and gitignored
scripts/                  dev tooling only; no layer entry point lives here
  install_full_pipeline.sh  the one staged install path for host, Docker and CI
  check_local.sh            CI's lint and frontend jobs, run locally
  check_version_bump.py     fails a version that is not above main's, or is already released
  check_style_exemptions.sh fails when the vendored Vale style stops parsing or its exemptions break
  code_standards.py         the C1/C2 size scan the test and the edit-time hook share
  merge_pr.py, coauthors.py checks a PR's commit body and co-author trailers, and merges the PR
  release.py                bundles release/chitragupta-<version>.zip and the docker zip
  gen_schemas.py            writes assets/schemas/ (`python -m scripts.gen_schemas`)
  generate_unicode_sty.py   writes assets/latex/chitragupta-unicode.sty
  render_diagrams.py        stamps, copies and exports the Mermaid diagrams, in diagram_theme.py's theme
  strip_tikz_load_workarounds.py  removes hand-written TikZ library loading from old figure files
  rc-daemon.sh              keeps a `claude remote-control` session running, set up by
                            rc-daemon.env.example (docs/DEV-ENV.md)
  uv-requirements.txt       the hash-pinned uv the install script uses
tests/                    the pytest suite, mirroring the package: tests/core/<layer>/,
                          tests/cli/<layer>/ and tests/webapp/. tests/feature-parity/ compares the
                          webapp's routes with the CLI; tests/opencode/ holds the plugins' node tests;
                          tests of scripts/, hooks, skills and docs sit in tests/ itself
bench/                    measurement scripts (see "Benchmarking the parser"); corpus.json and
                          sample*.json are generated and gitignored, results/ is committed evidence
plans/                    design plans written before a build; linted, never shipped
docs/                     reference docs, shipped. docs/INDEX.md's tables and mkdocs.yml's nav index them
  DIAGRAMS.md               the workflow drawn fourteen ways (off the site; read on GitHub)
  diagrams/                 every marked Mermaid block under docs/ as standalone files. Exports only:
                            edit the fenced block, run scripts/render_diagrams.py --sync (house theme
                            and the .mmd copy), then re-render, which writes svg/ and pdf/.
                            svg/sources.json records which .mmd each export was rendered from; tests
                            pin that, and every export's width (at most 920px)
  images/                   the demo recording, and the screenshots frontend/e2e/docs-*screenshots.test.ts
                            retake with E2E_DOCS_SHOTS=1: web/ (1408x1296 pixels) and discovery/
                            (1.5x density). figure-drawer/ and reviewer-copy/ hold one picture each
  figure-checks/            one page per `figure check` rule family, with faulty and fixed examples
  writing-standards/        the element and genre files the drafting skills read as rules
  book/                     the step-by-step pages of the book tutorial
  web/                      the webapp's task pages, twins of the terminal ones
  communication-model/      what goes into a draft: a discussion page, the sample reader profiles and the
                            technical repertoire
  examples/                 the committed sample project and harness examples (examples/README.md)
  stylesheets/              mermaid.css, generated by render_diagrams.py --sync
  install-prompt.txt        the prompt a person pastes into a coding agent to install chitragupta
  logo.svg, logo-dark.svg   the README banner, light and dark
assets/                   data files the pipeline reads at runtime, tracked and shipped
  csl/ieee.csl              the CSL style pandoc formats citations with ([render].csl default).
                            Vendored byte-identical to the CSL project's own release (CC BY-SA 3.0),
                            so do not edit it: the one attribute this project needs is injected into a
                            temp copy at render time (assets/csl/README.md has the policy and sha256)
  schemas/                  one JSON Schema per --json document and one parameter spec per command,
                            generated and committed; never edit one (docs/CLI.md)
  webapp/app/               the webapp build from frontend/: gitignored, but shipped in the wheel, the
                            sdist and the release zip
  book/, latex/, pandoc/    a book's front-matter and index templates; TeX support files; Lua filters
  style/, tikz/, vale/      acronym and style settings; figure scaffolds; the vendored Vale style
  profiles/readers/cards/   the six sample reader cards (docs/PROFILES.md)
.claude/skills/           the drafting layer: eighteen skills a user gets (docs/ARCHITECTURE.md),
                          plus demo-recorder, docs-updater and skill-bench, developer-only, which no
                          distribution ships. Each has a SKILL.md and, where it needs one, a references/ folder
.claude/skills-common/    references/ shared by several skills, kept once for all harnesses
.claude/agents/           deep-research's subagents: deep-research-interviewer, deep-research-writer,
                          peer-reviewer
.claude/hooks/            the five hooks .claude/settings.json wires (docs/HOOKS.md): the citation gate,
                          the prose check and the C1/C2 size check on each Write or Edit,
                          session_start_hook.py, and token_hook.py on Stop. draft_target.py,
                          patch_paths.py and safe_path.py are helpers they share
.agents/skills/           Codex's copy of each SKILL.md (references stay in .claude/); .codex/hooks.json
                          runs the same hooks on apply_patch
.opencode/                OpenCode's copy of each SKILL.md (-opencode suffix), its gate and token plugins,
                          and opencode.json's deny list for the unsuffixed names (docs/HARNESS.md)
docker/                   Dockerfile (the toolchain image), Dockerfile.claude, docker-compose.yml,
                          entrypoint.sh, rc-daemon.sh, rc-daemon.env and .env.example (the agent
                          container, cpu/gpu profiles); see DOCKER-DEVELOPER.md
git-hooks/                the pre-commit hook dev-deps points core.hooksPath at
.github/                  the issue and PR templates, RELEASE_TEMPLATE.md (copied by hand),
                          dependabot.yml, actionlint.yaml, and workflows/:
  ci.yml                    on push to main and on PRs: the test suite on Linux and Windows, the hook
                            launchers, the lint and frontend jobs, the webapp's end-to-end tests, a
                            Docker build and SonarQube
  commit-message.yml        checks a PR's squash-commit fence
  docs.yml                  builds the documentation site with `--strict` on every PR, and publishes it
                            on every push to main
  release.yml               on a vX.Y.0 tag: checks it against pyproject.toml, builds the webapp and the
                            zips, then the wheel and sdist; publishes them to a GitHub Release, and
                            the wheel and sdist to PyPI
pyproject.toml            project metadata (distribution chitragupta-cli, import package chitragupta;
                          poetry-core decides the files a wheel carries, docs/PACKAGING.md) and the
                          uv, pytest, coverage and ruff configuration
uv.lock                   resolved dependency versions; run `uv lock` after editing a constraint
code-standards-register.toml  the functions and modules over the C1/C2 limits; it may only shrink
codecov.yml, coveragerc-windows.toml, sonar-project.properties
                          CI's coverage and SonarQube configuration
mkdocs.yml                the documentation site. `docs_dir: .` on purpose, so links between pages work
                          on GitHub and on the site alike; a link to a page in exclude_docs must be a
                          GitHub URL. Built from pyproject.toml's `docs` extra (`uv sync --extra
                          docs`). Read its header before editing
config.toml.example       tracked template for the central config. Copy it to config.toml (gitignored,
                          per-host) before anything imports chitragupta.core.config; see docs/CONFIG.md
LICENSE                   MIT
THIRD-PARTY-NOTICES.md    every shipped file written elsewhere: where it is, upstream, licence and
                          copyright line; tests/test_third_party_notices.py fails on one it misses
licenses/                 the licence texts THIRD-PARTY-NOTICES.md links to
papers/                   gitignored, per-host data: bibliography.bib ([bib].path's default) and the
                          export's attachment folder, which each entry's file field names
content/                  generated, gitignored: the ledger, parsed text, drafts/, dossiers/, rendered/,
                          review/, the indexes and the enrichment layer's outputs
logs/                     gitignored: pipeline.log, rotated at 5 MB x 5 backups. Level from
                          config.toml's [logging]; relocate with the LOGS_DIR env var
```

**A page under `docs/` says what kind it is** in a line near its top,
`Status: **<kind>.**`. A new document picks one of these rather than
inventing another, and gives no date, since git records when a file was
written and revised:

| Kind | The page holds |
| --- | --- |
| tutorial | a lesson a reader follows start to finish |
| how-to | a procedure for a task the reader already has |
| reference | what exists and how to look it up |
| implemented | a built subsystem, described as built |
| reasoning document | why a decision went the way it did |
| measurements | numbers from a real run on a named machine |
| proposal | nothing here is built; the decision is open |

The book tutorial's pages also use *workflow* and *explanation*.
`mkdocs.yml`'s `exclude_docs` keeps proposals, developer-only pages, research
surveys and some reasoning documents out of the site.

## 📐 Figures and copyright

A source paper's figures are a reading aid, never draft content.
[AGENTS.md](https://github.com/prasadtalasila/chitragupta/blob/main/AGENTS.md)
states the rule and the one exception (the
verbatim digest); `python -m chitragupta.draft figures <citekey>` is the
supported way to look at them. Code here must not insert a source
image into `content/drafts/`.

## 📖 Citation provenance

`python -m chitragupta.review provenance` reports what in each cited
source supports the sentence citing it.
[docs/CITATION-PROVENANCE.md](docs/CITATION-PROVENANCE.md) has the design
and its measurements. Two things to keep:

- It is **advisory, not a gate**: matching is lexical, so it cannot tell
  "the source doesn't say this" from "the source says it in words I
  didn't recognise".
- It is a review command, not an enrichment stage. A stage would have the
  enrichment layer importing the review layer, and would make an advisory
  report wait on `sync`'s write lock.

## ❓ Open questions and unbuilt features

Running `sync` on a schedule is supported
([docs/CLI.md](docs/CLI.md#-running-sync-on-a-schedule)), with one blocker
left, and it is not a coding task. With no continuous auto-export,
`bibliography.bib` is a manual snapshot: a scheduled `sync` keeps the
corpus consistent with the bib file but cannot keep the bib file
consistent with your reference manager, and a schedule watching only its
mtime does nothing until a human re-exports. Closing that means either a
Zotero auto-export plugin (outside this repo) or accepting that the export
stays a deliberate human step.

### 🚫 `content/topics.json` has no drafting consumer

`chitragupta/core/corpus/enrich/topic_model.py` writes it. The `converge`
stage, `corpus discover` (for its c-TF-IDF terms) and sync's residue report
read it; no genre skill does. `survey-writer` groups themes by judgement
and says so. That is defensible today: clustering is whole-corpus, so
assignments are not stable between runs, and on a small corpus every
document legitimately lands in the outlier topic. If it is ever wired in,
`survey-writer`'s "Cluster by judgment" step is the seam, gated on the file
existing and on there being non-`-1` assignments, as the existing skills
gate on `content/chroma/`.
