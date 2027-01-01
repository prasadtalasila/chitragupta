# ⌨ Command reference

Status: **reference.** Every command this repository provides, every
flag it accepts, and which interpreter each one needs.
[README.md](../README.md)'s Quickstart comes first;
[ARCHITECTURE.md](ARCHITECTURE.md) and [DESIGN.md](DESIGN.md) say why it
is built this way.

## 🔧 Installing

**On Windows or WSL2, read [WINDOWS.md](WINDOWS.md) first.** Native
Windows needs a POSIX shell and three OS binaries installed by hand, and
WSL2 has one filesystem-layout trap. Everything else on this page
applies unchanged.

There are two install paths. Both land in a venv named `.venv-full`:

```bash
mkdir my-project && cd my-project
python3 -m venv .venv-full && source .venv-full/bin/activate
pip install chitragupta-cli
chitragupta init
```

or, from a git checkout (for working on the pipeline itself; see
`DEVELOPER-AGENTS.md`):

```bash
git clone https://github.com/prasadtalasila/chitragupta && cd chitragupta
bash scripts/install_full_pipeline.sh all
source .venv-full/bin/activate
```

A venv keeps `pip install` clear of Debian/Ubuntu's PEP 668
`externally-managed-environment` error. Activate it in the shell you
launch your coding agent from, so that the hooks can import
`chitragupta` ([HOOKS.md](HOOKS.md#-the-launcher-contract)).

The base `pip install chitragupta-cli` covers everything except the
enrichment layer and image generation. `chitragupta install <stage>`
adds each optional feature:

```bash
chitragupta install enrich     # tier 3: docling, embeddings, topic clustering
chitragupta install images     # the ai-images skill
chitragupta install os-deps    # OS packages; Debian/Ubuntu + root. `chitragupta doctor`
                               # reports what is missing on any other host

# The pip equivalents, without the step that matches torch to the GPU driver:
pip install 'chitragupta-cli[enrich]'
pip install 'chitragupta-cli[dev]'      # the test suite's tools; only useful in a checkout
```

[`chitragupta install`](#-chitragupta-install) has every stage,
[PACKAGING.md](PACKAGING.md) the command-surface table, and
[NAME.md](NAME.md) why the distribution is `chitragupta-cli` while the
command is `chitragupta` (`cg` for short).

## ⚖ Which interpreter

Three tiers. `python` means your Python 3 interpreter; `python3` is
equally correct, except in `.claude/settings.json`, which launches the
hooks as `python` ([HOOKS.md](HOOKS.md#-the-launcher-contract)).

| Tier | Interpreter | Commands |
| --- | --- | --- |
| 1 | **`python`**: stdlib only, no venv | `chitragupta.draft` (all twenty-one commands), `chitragupta.review` (all nineteen; `support` needs the `enrich` extra and exits 0 with a notice without it), `chitragupta.figure`, `chitragupta doctor`, `chitragupta.corpus ledger`, `topics`, `citations` and `discover` (its semantic rung upgrades itself when tier 3 is installed) |
| 2 | **`.venv-full/bin/python`**: venv with the base install | `chitragupta.corpus sync` (`bibtexparser`), `chitragupta webapp` (`fastapi`, `uvicorn`) |
| 3 | **`.venv-full/bin/python`**: venv with the `enrich` extra | `chitragupta.enrich`; the embedding search (`embed_index.search()`) that `deep-research`'s agents and `draft-reviser` may use |

Tier 1 is deliberate. The chain that enforces the one rule
(`chitragupta.draft gate` -> `chitragupta.draft references` ->
`chitragupta.draft render`) imports nothing outside the standard
library, so a broken, missing or wrong-Python virtual environment
cannot block it
([ARCHITECTURE.md](ARCHITECTURE.md#-which-interpreter-and-why)).
`draft render` shells out to `pandoc` and LuaLaTeX, and
`review verbatim` to `pdftotext`; those are OS packages.

A `pip install`ed project has one environment, so only the `enrich`
extra matters there. An installed project has no `chitragupta/` beside
it, so `python -m chitragupta.draft gate` needs the venv's `bin/` on
`PATH`. Without it, `citation_gate_hook.py` reports an environment
fault, distinct from a bad citekey.

The most likely first error is the wrong interpreter:
`ModuleNotFoundError: No module named 'bibtexparser'` means you ran
`python -m chitragupta.corpus sync` instead of `.venv-full/bin/python -m
chitragupta.corpus sync`.

## 🧩 What the commands share

The command sections below leave out what this section says, and name
only what differs.

**Flags.**

| Flag | Which commands | What it does |
| --- | --- | --- |
| `-h`, `--help` | all | Show help and exit 0, in any directory, with or without a `config.toml`. Where a default comes from the config, help shows the shipped one |
| `--json` | all but `init` and `install` | Print the result as one JSON document. `corpus sync`, `enrich` and `draft book assemble` print [JSON Lines](#-json-lines-corpus-sync-and-enrich). [Structured output](#-structured-output---json) has the fields every document carries |
| `--write` | the review aids that print by default | Also file the report under `content/review/`, mirroring the draft's path: `content/review/<topic>/<stem>.<aid>.md`, its renders and its `.json` |
| `--formats FORMATS` | the review aids that file a report | The renders filed beside the Markdown report, comma-separated; default `md,tex,pdf`. The `.md` and `.json` are always filed. `tex` needs `pandoc`, `pdf` also LuaLaTeX |

`chitragupta`, `corpus`, `draft`, `review` and `review verbatim` with
nothing after them print their usage and exit 0; the other groups, such
as `draft dossier`, exit 2.

**The draft argument.** `<draft>` is a path to a Markdown or LaTeX file
under `content/`; a command that reads or writes a dossier needs it
under `content/drafts/`. A path that resolves outside is refused.

**The review aids.** All are advisory: they exit 0 whatever they find,
and none is a gate. `provenance`, `agenda` and `digest` file their
report on every run and have no `--write`; `verbatim overlap`, `recheck`
and `locate` file nothing; the rest print, and file under `--write`. The
Markdown report opens by saying it is not a verdict and names the
command that made it ([REVIEW.md](REVIEW.md#-what-every-report-looks-like)).

**Exit codes.** A command section lists a code only where it means more
than this:

| Exit | Meaning |
| --- | --- |
| `0` | It did what was asked, or a review aid ran, findings or not |
| `1` | It refused, and wrote nothing: a missing draft or dossier, a path outside `content/`, no ledger, or a ledger that needs a sync |
| `2` | Bad usage: an unknown flag, flags that do not combine, a value of the wrong shape; or another run holds the lock |
| `3` | SQLite will not read the ledger: `corpus ledger`, `corpus citations`, `draft gate` and `draft retrieve`. Any other command that needs it exits 1. `corpus sync`, `enrich` and `draft carry` give `3` their own meaning |
| `130` | You stopped it with Ctrl+C |
| `141` | The program reading its output, such as `head`, closed the pipe; nothing is printed |

**A problem with your files or your machine is a message, not a
traceback.** It names the file and what to do, and the command exits
**1**: a draft that is not UTF-8 text, a file you may not read or write,
a full disk, a folder where a file is needed, a damaged ledger. `draft gate`
exits **3** for these, because it checked nothing. A traceback is
therefore a bug: please report it.

**Before `chitragupta init`, with no `config.toml`**, only `--help`,
`--version`, `init`, `install` and `doctor` run. Any other command says
on stderr how to get a project, with no traceback, and exits **2**;
`draft gate` exits **3**, because it checked nothing and a hook that
runs it must block rather than pass. The advice is `chitragupta init` or
`CHITRAGUPTA_PROJECT` for an installed package, and `cp
config.toml.example config.toml` for a git checkout.
[CONFIG.md](CONFIG.md#-how-configuration-is-loaded) says where the file
is looked for.

**A config value a setting refuses**, or a `config.toml` that is not
valid TOML, stops any command that reads the configuration, `doctor`
and a layer's `--help` included, with one line on stderr naming the key
(or the file), and no traceback. It exits **1**, or **3** from `draft gate`,
which checked nothing, and the webapp does not start
([CONFIG.md](CONFIG.md#-how-values-are-parsed)).

## 🚀 The full first run, step by step

The commands a first run uses, in order.
[Every command and flag](#-every-command-and-flag) is the exhaustive
reference.

### ⌨ As the `chitragupta` command

With `.venv-full/bin/activate` sourced (see [Installing](#-installing)):

```bash
# 1. Install, and get a project directory -- see Installing above.

# 2. Export your library to BibTeX at papers/bibliography.bib (gitignored,
#    so no install path populates it). ZOTERO.md has Zotero specifics.
mkdir -p papers && cp /path/to/your/exported-library.bib papers/bibliography.bib

# 3. Your config: `chitragupta init` created it, and in a git checkout
#    the install script did. See CONFIG.md.

# 4. Sync the corpus. Needs the venv; only one sync (or enrichment run)
#    can write at a time -- a second one exits 2 at once.
chitragupta corpus sync

# 5. Inspect what it found. Read-only, takes no lock, needs no venv.
chitragupta corpus ledger
# chitragupta corpus ledger --status parse_failed
# chitragupta corpus ledger --citekey talasila_composable_2025

# 5b. Optional: name your topics in content/seed_topics.toml and see
#     which papers match each.
# chitragupta enrich --stages seed-topics
chitragupta corpus topics

# 6. Optional: the enrichment layer. Nothing below needs it --
#    RETRIEVAL.md says which stage is worth your time.
chitragupta enrich --stages docling,embed

# 7. Search the corpus the way a skill does. Read-only.
chitragupta draft retrieve search "digital twin composability" --k 15
chitragupta draft retrieve evidence "calibration" --citekey talasila_composable_2025

# 8. In your coding agent (Claude Code, Codex or OpenCode), ask for a draft, e.g.:
#    "write a survey section on digital twin composability"
#    "draft a thesis chapter on runtime verification for autonomous robots"
# The matching skill runs its own gate -> references -> render chain and
# writes a dossier beside the draft. LLM-AGENTS.md has each agent's setup.

# 9. Re-run that chain by hand (no venv needed). `render` runs the gate
#    first and refuses a draft citing a key the ledger does not hold.
chitragupta draft gate content/drafts/<slug>.md
chitragupta draft references content/drafts/<slug>.md
chitragupta draft render content/drafts/<slug>.md --format pdf

# 10. Read and maintain the draft's dossier.
chitragupta draft dossier list
chitragupta draft dossier status content/drafts/<slug>.md --steps   # the genre's steps as a checklist
chitragupta draft dossier status --all                              # after a sync
chitragupta draft dossier export <slug>

# 11. Check the draft against its sources. Review aids, not gates.
chitragupta review provenance content/drafts/<slug>.md     # what in each source supports the claim citing it
chitragupta review verbatim scan content/drafts/<slug>.md  # wording shared with any parsed source, cited or not
chitragupta review quotation content/drafts/<slug>.md      # is each quoted span really in that source?
chitragupta review agenda content/drafts/<slug>.md         # merges the draft-level aids into one worklist
chitragupta review activity --stale                        # which drafts changed since they were reviewed?
```

Two commands are for working *on* this repository, so only their
checkout form exists:

```bash
bash scripts/install_full_pipeline.sh dev-deps   # pytest, pytest-cov, actionlint and the git hooks
python -m pytest                                 # the suite itself

python3 scripts/release.py                       # bundles release/chitragupta-<version>.zip
```

### 🐍 As the module form (`python -m chitragupta.<layer>`)

Every command above is also `python -m chitragupta.<layer> <verb>`, for
example `python -m chitragupta.draft gate content/drafts/<slug>.md`.
Hooks and skills invoke this form, so don't change what one of them
invokes; use either by hand. Skills spell it `python -P -m ...`, which
keeps the working directory off `sys.path`; the approval policy reads
the two as one command
([APPROVAL-MODEL.md](APPROVAL-MODEL.md#decide-and-the-tier-table)).

### 📦 Checkout and `pip install` side by side

A checkout and an installed package run the same commands. Where a
checkout copies `config.toml.example` and runs
`scripts/install_full_pipeline.sh`, an installed package runs
`chitragupta init`, `chitragupta install` and `chitragupta doctor`
([PACKAGING.md](PACKAGING.md) has the command table). The two are told
apart by a `pyproject.toml` beside the package, which a wheel never
carries.

## 🧱 Structured output (`--json`)

A command that takes `--json` prints one JSON document on stdout,
`indent=2`, and nothing else; notes and the lines text mode prints as a
write lands go to stderr. The files a command writes are the same with
or without it.

**The fields of every document are in its
[schema](#-schemas)**, `assets/schemas/<verb>.schema.json`, with their
types. The command sections below explain only the fields whose name does
not say what they hold. Every document carries an envelope:

| Key | What it holds |
| --- | --- |
| `verb` | the command's path in the help tree, such as `review agenda` or `review verbatim scan`; it names the document's shape |
| `command` | the invocation that reproduces it (see below) |
| `version` | the chitragupta version that ran: this checkout's `pyproject.toml` when run from a checkout, the installed distribution's otherwise, `unknown` when neither can be read |
| `notes` | every line the run writes to stderr as a note (a skipped render, a private-use character set aside), verbatim and in order; `[]` when there are none. Log records are not notes |

`command` is canonical: the same arguments give the same string,
however they were typed. It is `python -m chitragupta.<layer> <verb>`,
the positionals as given, the options in the order `--help` lists them,
then `--json`, always. An option at its default is left out, and so is a
flag that is off. Values are quoted for a POSIX shell. These are never
in it, since they do not change the report that run files: `--line`,
`review agenda`'s `--accept` and `--unaccept`, and `review coverage`'s
`--reject`, `--reason` and `--unreject`. The report filed by an agenda
or digest `--baseline` run names the run that regenerates it, without
`--baseline`. A review aid's Markdown report shows the same string on
its `- Command:` line.

A review aid's document opens with `notice`, `aid`, `verb`, `draft`,
`command` and `version`, then the aid's findings, and ends with `notes`.
What `--json` prints is the document the aid files as its `.json`
sibling, plus this run's own keys: `written`, the `{format: path}` of
every file this run filed (`{}` when it filed none), and the keys a
`--line`, `--accept`, `--reject` or their opposites add. The filed
`.json` never carries those. No aid's document carries the time of its
run, so two runs over unchanged inputs print the same bytes.

Every other document opens with `verb`, `command` and `version`, and
ends with `notes`. Four are printed with their keys sorted: `draft spec
align`, `draft unit contract`, `draft unit status` and `draft tldr
show`. A document with several shapes says which in `view`:

| Command | `view` |
| --- | --- |
| `corpus discover` | `list`, `topic`, `search`, `paper`, `why`, `groups`, `hops`, `clusters`, `path`, `compare` or `around` |
| `corpus ledger` | `summary`, `item`, `items`, `found`, `collections` or `no_ledger` |
| `corpus citations` | `network`, `fields`, `paper` or `no_network` |
| `review agenda`, `review digest` | `report`, or `recheck` for a `--baseline` comparison. Their filed `.json` is always a `report` |

A command that writes a file prints what it wrote, never the file's
content. `draft evidence`'s `path` is `null` when nothing is quoted, and
`figure look --draft`'s `render_refused` holds the render's refusal, so
a reader of the document alone sees why `pdf` is `null`.

### 🚫 A refusal under `--json`

When a command refuses under `--json` (a missing draft, no ledger yet,
flags that do not combine), stdout carries a refusal document. Stderr
carries the sentence text mode prints, and the exit code is the same:

```json
{
  "verb": "review agenda",
  "command": "python -m chitragupta.review agenda content/drafts/nope.md --json",
  "version": "9.34.0",
  "refusal": {
    "reason": "not_found",
    "message": "No such draft: content/drafts/nope.md",
    "exit_code": 1
  },
  "notes": []
}
```

Only a refusal document has a `refusal` key, so that key tells it from a
result. A review aid's refusal has no `notice`, `aid` or `draft`.
`reason` is one of:

| `reason` | When |
| --- | --- |
| `refused`, `not_found`, `outside_project`, `usage`, `conflict`, `tool_missing`, `writer_busy`, `command_removed` | as named |
| `no_ledger`, `stale_ledger`, `unreadable_ledger` | no ledger; one that needs a sync to migrate; one SQLite will not read |
| `write_scope` | the webapp agent's scope does not cover the write ([APPROVAL-MODEL.md](APPROVAL-MODEL.md)) |
| `not_written` | a multi-file write failed before anything was written |
| `record_unreadable` | `review agenda --accept` or `--unaccept` found the draft's acceptance record unreadable and would not rewrite it |

These are not refusals:

- **A command line argparse cannot read** (a missing argument, an
  unknown flag): the usage on stderr, exit 2, nothing on stdout.
- **A verdict**, such as findings or a failed check: the document, with
  the verdict's exit code. `draft dossier status <draft>` with no
  dossier is one (exit 1), and so is `draft carry --apply` that
  committed with a file still to be placed (exit 3).
- **A failure after the document has printed**: `draft diff --format
  pdf`'s failed redline, or a review aid's failed filing, leaves that
  document as the only one, the sentence on stderr.
- **A failed `discover --out` write**: the view's `out_error`, exit 1.
- **An uncaught exception**, which is a bug: a traceback on stderr, exit
  1, nothing on stdout.

`review support` without the `enrich` extra is a refusal that exits 0:
under `--json` it prints a `tool_missing` document.

### 📡 JSON Lines: `corpus sync` and `enrich`

`corpus sync --json`, `enrich --json` and
[`draft book assemble --json`](#-chitragupta-draft-book) run for minutes,
so they print one JSON object per line on stdout while they work, each
flushed. Every line opens with `kind`:

| Line | When | Fields after `kind` |
| --- | --- | --- |
| `start` | first, before the write lock is taken | `verb`, `command`, `version` |
| an event | while the run works | the event's own fields (below) |
| `result` | last, when the run finished | the `--json` document |
| `refusal` | last, when the run refused | [a refusal document](#-a-refusal-under---json)'s |
| `interrupted` | last, on Ctrl+C or SIGINT, or Ctrl-Break on Windows | `detail` |
| `error` | last, on an uncaught exception | `message` (`Type: text`); the traceback follows on stderr |

Exactly one of the last four ends the stream; read lines until one
arrives. The exit code is text mode's, and 130 after `interrupted`.
SIGKILL ends the process with no last line, and so does SIGTERM, except
that `draft book assemble` treats it as Ctrl+C.
The refusals of `sync` are `writer_busy` (exit 2), `conflict` (the prune
refused for a bib file that read as empty) and `refused` (no bib file,
or a file or ledger it cannot use); `enrich` adds `no_ledger` and
`refused` for a `--for-draft` scope (exit 3).

The events of `corpus sync`:

| `kind` | Fields | Text mode's line |
| --- | --- | --- |
| `notice` | `channel` (`report` or `note`), `text` | `text`, verbatim |
| `bib_reading` | `path` | `Reading bibliography from ...` |
| `bib_found` | `count` | `found N bibliographic item(s)` |
| `parsing` | `count`, `workers` | `parsing N document(s) with W workers` |
| `progress` | `done`, `total`, `citekey`, `outcome` (`parsed`, `failed` or `backend_unavailable`) | none on stdout; the `[k/N]` line on stderr |
| `parsed`, `no_pdf`, `stale`, `pruned` | `citekey`, and `detail` but for `parsed` | one per document |

The events of `enrich`: `notice`, `stage` (`name`) as a stage starts,
`progress` (`stage`, `done`, `total`, `item`) for each of `docling`'s
`[k/N]` lines, `embed_reached` (`position`, `total`, `citekey`) and
`embed_done` (`outcome`, `chunks`) for each document `embed` reaches,
and `stage_result` (`name`, `status`, `detail`) as a stage ends. The
events of `draft book assemble` are its `notice`s and one
`assemble_step` (`step`) each time a step starts and each time it ends.

`progress` lines arrive in the order documents finish, which differs
from run to run under a pool; `parsed` lines follow in the bib file's
order. Key by `citekey`, never by position. Everything else but the
result's `parse_elapsed` is the same for two runs over unchanged inputs.
A `notice` is not repeated on stderr, which keeps the log records it has
in text mode. On a Windows console a line may end `\r\n`.

```console
$ chitragupta corpus sync --json
{"kind": "start", "verb": "corpus sync", "command": "python -m chitragupta.corpus sync --json", "version": "9.34.0"}
{"kind": "bib_reading", "path": "/home/you/thesis/papers/bibliography.bib"}
{"kind": "bib_found", "count": 5}
{"kind": "parsing", "count": 5, "workers": 2}
{"kind": "progress", "done": 1, "total": 5, "citekey": "...", "outcome": "parsed"}
...
{"kind": "result", "verb": "corpus sync", "command": "python -m chitragupta.corpus sync --json", "version": "9.34.0", "bib_file": "/home/you/thesis/papers/bibliography.bib", "found": 5, "parsed": 5, ..., "notes": []}
```

### 📐 Schemas

Every document has a JSON Schema (draft 2020-12) under
`assets/schemas/`, shipped in the wheel and generated from the types
the core declares for it. The path is the `verb` with each space a
slash: `assets/schemas/corpus/ledger.schema.json`,
`assets/schemas/draft/dossier/status.schema.json`. The files that belong
to no verb are:

- `refusal.schema.json`, the [refusal document](#-a-refusal-under---json);
- the files under `api/`, each the body of a webapp route no command
  prints. A route that answers with a command's document has that
  command's schema;
- the files under `webapp/`: one event of the agent stream, one line of
  a job, and the read and write views the webapp's forms are built from.

`init` and `install` print no document and have no schema.

Beside each schema sits a parameter spec, `<verb>.params.json`, `init`
and `install` included, generated from the command's parser: each
positional and option with its flag, kind, choices, default and help. An
option whose default comes from `config.toml` records
`"default_from": "config"` instead of a value. The webapp draws a
command's form from it.

What one schema describes:

- **The document `--json` prints**, envelope included, its properties in
  the order the document prints its keys (the four sorted documents
  aside). `verb` is a `const`, and `required` lists every key the
  document always has.
- **Every shape a command prints.** Where there are several, the root is
  an `anyOf` of them, and each shape's `view` is a `const`.
- **One line**, for the JSON Lines commands: an `anyOf` of the `start`
  line, each event and the four last lines, each with its `kind` a
  `const`. Validate a stream line by line.
- **A success only.** Validate a document with a `refusal` key against
  `refusal.schema.json`.

Every object is closed (`additionalProperties: false`) and every field
is typed. `$id` is `urn:chitragupta:schema:` and the path without its
suffix, and carries no version: a document's `version` says which
release printed it, and that release's wheel holds the schemas it
matches. A field whose `description` says it holds lines for a person is
text, not data: its wording may change in any release.

```bash
chitragupta corpus ledger --json > ledger.json
python -c "import json, jsonschema; jsonschema.validate(json.load(open('ledger.json')), json.load(open('assets/schemas/corpus/ledger.schema.json')))"
```

The CLI validates nothing at run time. The test suite does: every
document and every stream line a command prints during the tests is
validated against its file (`tests/document_schemas.py`), and a review
aid's filed `.json` against its verb's file less the keys only a run
prints. The webapp's page validates every body it fetches, with
validators built from the same release as the server.

#### ⚖ What counts as a breaking change

A schema changes when a document's shape does, and the version bump
follows the change's class. Every addition is a fix release, so a
reader ignores a property, a `view`, a status or an event `kind` it
does not know rather than refusing the document:

| Change | Class |
| --- | --- |
| A property removed or renamed | MAJOR |
| A property's type changed, widened (`str` to `str \| None`) or moved under another key | MAJOR |
| A required property made optional | MAJOR |
| A property added, required or optional | PATCH |
| A type narrowed (`str \| None` to `str`, `str` to a `Literal`) | MINOR |
| A `Literal` value or union member added (a new `view`, status, event `kind`) | PATCH |
| A `description` or a `$defs` name changed | PATCH |
| A pre-rendered text field's wording | not a schema change |
| A new command's file | MINOR |

A release's version is the highest class among all its changes.

## 🌐 Where each command lives in the webapp

Each command and mode, with its route in the webapp or the reason it has
none. A test renders this table from the parity census in
`tests/feature-parity/`, and fails when the two differ. The page's
buttons and the routes they post are listed in
`frontend/src/workspace/catalogue.ts` (a draft's steps),
`frontend/src/corpus/views.ts` (the Corpus screen),
`frontend/src/book/rows.ts` and `frontend/src/actions/actions.ts` (the
Book screen).

| Command | What it writes | In the webapp |
| --- | --- | --- |
| `corpus sync` | the corpus, as a job | `POST /api/corpus/sync` |
| `corpus sync --reparse` | the corpus, as a job | `POST /api/corpus/sync` |
| `corpus sync --remove-stale` | the corpus, as a job | `POST /api/corpus/sync` |
| `corpus ledger` | nothing | `GET /api/corpus/ledger` |
| `corpus topics` | nothing | `GET /api/corpus/topics` |
| `corpus discover` | nothing | `GET /api/corpus/discover` |
| `corpus discover --out` | a regenerable output | `POST /api/corpus/discover/out` |
| `draft gate` | nothing | `GET /api/draft/gate` |
| `draft dossier init` | authored content, after a confirmation | `POST /api/draft/dossier/init`, `POST /api/draft/dossier/figure-conventions` |
| `draft dossier init --outline` | authored content, after a confirmation | `POST /api/draft/dossier/init/outline` |
| `draft dossier status` | nothing | `GET /api/draft/dossier/status` |
| `draft dossier mark-revision` | authored content, after a confirmation | `POST /api/draft/dossier/mark-revision` |
| `draft dossier apply-renames` | authored content, after a confirmation | `POST /api/draft/dossier/apply-renames` |
| `draft dossier snapshot` | authored content, after a confirmation | `POST /api/draft/dossier/snapshot` |
| `draft dossier versions` | nothing | `GET /api/draft/dossier/versions` |
| `draft dossier stamp` | authored content, after a confirmation | `POST /api/draft/dossier/stamp` |
| `draft dossier sections` | nothing | `GET /api/draft/dossier/sections` |
| `draft dossier sections --write` | a regenerable output | `POST /api/draft/dossier/sections/write` |
| `draft dossier prune` | nothing | shown as the confirmation of `draft dossier prune --apply` |
| `draft dossier prune --apply` | authored content, after a confirmation | `POST /api/draft/dossier/prune/apply` |
| `draft dossier outline` | nothing | `GET /api/draft/dossier/outline` |
| `draft dossier brief` | nothing | `GET /api/draft/dossier/brief` |
| `draft dossier set-language` | authored content, after a confirmation | `POST /api/draft/dossier/set-language` |
| `draft dossier acronyms-suggest` | nothing | `GET /api/draft/dossier/acronyms-suggest` |
| `draft dossier acronyms-suggest --apply` | authored content, after a confirmation | `POST /api/draft/dossier/acronyms-suggest/apply` |
| `draft dossier check-evidence` | nothing | `GET /api/draft/dossier/check-evidence` |
| `draft dossier list` | nothing | `GET /api/draft/dossier/list` |
| `draft dossier export` | a regenerable output | `POST /api/draft/dossier/export` |
| `draft dossier restore` | nothing | shown as the confirmation of `draft dossier restore --force` |
| `draft dossier restore --force` | authored content, after a confirmation | `POST /api/draft/dossier/restore/force` |
| `draft retrieve search` | nothing | `GET /api/draft/retrieve/search` |
| `draft retrieve search --log` | authored content, after a confirmation | `POST /api/draft/retrieve/search/log` |
| `draft retrieve evidence` | nothing | `GET /api/draft/retrieve/evidence` |
| `draft retrieve evidence --log` | authored content, after a confirmation | `POST /api/draft/retrieve/evidence/log` |
| `draft references` | authored content, after a confirmation | `POST /api/draft/references` |
| `draft evidence` | a regenerable output | `POST /api/draft/evidence` |
| `draft render` | a regenerable output | `POST /api/draft/render` |
| `draft style` | nothing | `GET /api/draft/style` |
| `draft spec init` | authored content, after a confirmation | `POST /api/draft/spec/init` |
| `draft spec show` | nothing | `GET /api/draft/spec/show` |
| `draft spec sign` | authored content, after a confirmation | `POST /api/draft/spec/sign` |
| `draft spec status` | nothing | `GET /api/draft/spec/status` |
| `draft spec align` | nothing | `GET /api/draft/spec/align` |
| `draft spec seed --dry-run` | nothing | shown as the confirmation of `draft spec seed` |
| `draft spec seed` | authored content, after a confirmation | `POST /api/draft/spec/seed` |
| `draft unit contract` | nothing | `GET /api/draft/unit/contract` |
| `draft unit accept` | authored content, after a confirmation | `POST /api/draft/unit/accept` |
| `draft unit status` | nothing | `GET /api/draft/unit/status` |
| `draft registry build` | a regenerable output | `POST /api/draft/registry/build` |
| `draft registry build --glossary --notation --index --solutions` | a regenerable output | `POST /api/draft/registry/build/back-matter` |
| `draft registry index` | a regenerable output | `POST /api/draft/registry/index` |
| `draft registry check` | nothing | `GET /api/draft/registry/check` |
| `draft registry excerpt` | nothing | `GET /api/draft/registry/excerpt` |
| `draft tldr write` | authored content, after a confirmation | `POST /api/draft/tldr/write` |
| `draft tldr show` | nothing | `GET /api/draft/tldr/show` |
| `draft figures` | nothing | `GET /api/draft/figures` |
| `draft diff` | a regenerable output | `POST /api/draft/diff` |
| `draft diff --format` | a regenerable output | `POST /api/draft/diff/redline` |
| `review provenance` | a regenerable output | `GET /api/review/provenance`, `POST /api/review/provenance`, `POST /api/review/provenance/recheck` |
| `review verbatim overlap` | nothing | `GET /api/review/verbatim/overlap` |
| `review verbatim scan` | nothing | `GET /api/review/verbatim/scan` |
| `review verbatim scan --write` | a regenerable output | `POST /api/review/verbatim/scan/write`, `POST /api/review/verbatim/refile` |
| `review verbatim recheck` | nothing | `GET /api/review/verbatim/recheck` |
| `review verbatim locate` | nothing | `GET /api/review/verbatim/locate` |
| `review coverage` | nothing | `GET /api/review/coverage` |
| `review coverage --write` | a regenerable output | `POST /api/review/coverage/write` |
| `review synthesis` | nothing | `GET /api/review/synthesis` |
| `review synthesis --write` | a regenerable output | `POST /api/review/synthesis/write` |
| `review figure` | nothing | `GET /api/review/figure` |
| `review figure --write` | a regenerable output | `POST /api/review/figure/write` |
| `review uncited` | nothing | `GET /api/review/uncited` |
| `review uncited --write` | a regenerable output | `POST /api/review/uncited/write`, `POST /api/review/uncited/refile` |
| `review quotation` | nothing | `GET /api/review/quotation` |
| `review quotation --write` | a regenerable output | `POST /api/review/quotation/write` |
| `review support` | nothing | `GET /api/review/support` |
| `review support --write` | a regenerable output | `POST /api/review/support/write` |
| `review union` | nothing | `GET /api/review/union` |
| `review union --write` | a regenerable output | `POST /api/review/union/write` |
| `review agenda` | a regenerable output | `GET /api/review/agenda`, `POST /api/review/agenda` |
| `review agenda --baseline` | a regenerable output | `POST /api/review/agenda/baseline` |
| `review agenda --accept` | authored content, after a confirmation | `POST /api/review/agenda/accept` |
| `review digest` | a regenerable output | `GET /api/review/digest`, `POST /api/review/digest` |
| `review digest --baseline` | a regenerable output | `POST /api/review/digest/baseline` |
| `enrich` | the corpus, as a job | `POST /api/enrich` |
| `init` | -- | CLI only: it scaffolds a project, and the server refuses to start outside a project, so there is none yet |
| `init --dry-run` | -- | CLI only: its dry run shows a scaffold, and the server refuses to start outside a project, so there is none yet |
| `doctor` | nothing | `GET /api/doctor` |
| `install` | -- | CLI only: it changes the interpreter the server itself runs in |
| `figure sync` | authored content, after a confirmation | `POST /api/figure/sync/write` |
| `figure sync --check` | nothing | `GET /api/figure/sync/check` |
| `figure new` | authored content, after a confirmation | `POST /api/figure/new` |
| `figure look` | a regenerable output | `POST /api/figure/look` |
| `figure look --draft` | a regenerable output | `POST /api/figure/look/draft` |
| `figure check` | nothing | `GET /api/figure/check` |
| `webapp` | -- | CLI only: it starts the webapp, which is already running |
| `draft dossier skeleton` | authored content, after a confirmation | `POST /api/draft/dossier/skeleton` |
| `draft dossier style` | nothing | `GET /api/draft/dossier/style` |
| `draft dossier style --from` | authored content, after a confirmation | `POST /api/draft/dossier/style/from` |
| `draft style-notes write` | authored content, after a confirmation | `POST /api/draft/style-notes/write` |
| `draft style-notes show` | nothing | `GET /api/draft/style-notes/show` |
| `draft dossier init --style-from` | authored content, after a confirmation | `POST /api/draft/dossier/init/style` |
| `draft paper` | nothing | `GET /api/paper`, `GET /api/draft/paper` |
| `draft dossier pick` | nothing | `GET /api/draft/dossier/pick-targets` |
| `draft dossier pick --apply` | authored content, after a confirmation | `POST /api/draft/dossier/pick` |
| `draft dossier discover` | nothing | `GET /api/draft/dossier/discover` |
| `review activity` | nothing | `GET /api/review/activity` |
| `draft tokens mark` | authored content, after a confirmation | agent only: a harness session runs it, and the webapp marks its own agent runs at each turn end |
| `draft tokens show` | nothing | `GET /api/draft/tokens/show` |
| `draft dossier rollback` | nothing | shown as the confirmation of `draft dossier rollback --force` |
| `draft dossier rollback --force` | authored content, after a confirmation | `POST /api/draft/dossier/rollback/force` |
| `draft dossier init --title` | authored content, after a confirmation | `POST /api/draft/dossier/init/draft` |
| `draft dossier init --style-like` | authored content, after a confirmation | sent as `style_like` in the route of `draft dossier init --title` |
| `draft style fix` | authored content, after a confirmation | `POST /api/draft/style/fix` |
| `draft style dismiss` | authored content, after a confirmation | `POST /api/draft/style/dismiss` |
| `draft style restore` | authored content, after a confirmation | `POST /api/draft/style/restore` |
| `draft carry` | nothing | `POST /api/draft/carry/plan` |
| `draft carry --apply` | authored content, after a confirmation | `POST /api/draft/carry/apply` |
| `draft carry --apply --move` | authored content, after a confirmation | `POST /api/draft/carry/apply` |
| `review authorship` | nothing | `GET /api/review/authorship` |
| `review authorship --write` | a regenerable output | `POST /api/review/authorship/write` |
| `review agenda --unaccept` | authored content, after a confirmation | `POST /api/review/agenda/unaccept` |
| `review sources` | nothing | `GET /api/review/sources` |
| `review candidates` | nothing | `GET /api/review/candidates` |
| `review coverage --reject` | authored content, after a confirmation | `POST /api/review/coverage/reject` |
| `review coverage --unreject` | authored content, after a confirmation | `POST /api/review/coverage/unreject` |
| `review uncited-cards` | nothing | `GET /api/review/uncited-cards` |
| `draft carry --apply --add-to-spec` | authored content, after a confirmation | `POST /api/draft/carry/apply` |
| `draft spec write` | authored content, after a confirmation | `POST /api/draft/spec/write` |
| `draft unit accept-many` | authored content, after a confirmation | `POST /api/draft/unit/accept-many` |
| `draft book assemble` | a regenerable output | `POST /api/draft/book/assemble` |
| `draft book status` | nothing | `GET /api/draft/book/status` |
| `corpus citations` | nothing | `GET /api/corpus/citations` |
| `review verbatim-cards` | nothing | `GET /api/review/verbatim-cards` |
| `review feedback` | authored content, after a confirmation | agent only: an agent hands its comments over, and the page shows what the command printed |
| `draft dossier declare-author` | authored content, after a confirmation | `POST /api/draft/dossier/declare-author` |
| `draft query run` | nothing | `GET /api/draft/query/run` |
| `draft query run --save` | authored content, after a confirmation | `POST /api/draft/query/save` |
| `draft query list` | nothing | `GET /api/draft/query/list` |
| `draft query show` | nothing | `GET /api/draft/query/show` |
| `draft query summary` | authored content, after a confirmation | `POST /api/draft/query/save` |
| `draft query delete` | authored content, after a confirmation | `POST /api/draft/query/delete` |
| `draft query send` | nothing | shown as the confirmation of `draft query send --apply` |
| `draft query send --apply` | authored content, after a confirmation | `POST /api/draft/query/send` |
| `draft actions list` | nothing | `GET /api/draft/actions/list` |
| `draft actions save` | authored content, at once | `POST /api/draft/actions/save` |
| `draft actions delete` | authored content, at once | `POST /api/draft/actions/delete` |
| `draft preferences list` | nothing | `GET /api/draft/preferences/list` |
| `draft preferences accept` | authored content, at once | `POST /api/draft/preferences/accept` |
| `draft preferences decline` | authored content, at once | `POST /api/draft/preferences/decline` |
| `draft preferences remove` | authored content, at once | `POST /api/draft/preferences/remove` |
| `draft dossier points` | nothing | `GET /api/draft/dossier/points` |
| `draft dossier points --settle` | authored content, after a confirmation | `POST /api/draft/dossier/points/settle` |
| `draft dossier stage` | authored content, after a confirmation | `POST /api/draft/dossier/stage` |
| `draft dossier init --skeleton` | authored content, after a confirmation | `POST /api/draft/dossier/init/skeleton` |
| `draft dossier rename-heading` | nothing | shown as the confirmation of `draft dossier rename-heading --apply` |
| `draft dossier rename-heading --apply` | authored content, after a confirmation | `POST /api/draft/dossier/rename-heading/apply` |
| `draft dossier drop-pick` | nothing | shown as the confirmation of `draft dossier drop-pick --apply` |
| `draft dossier drop-pick --apply` | authored content, after a confirmation | `POST /api/draft/dossier/drop-pick/apply` |
| `draft dossier backups` | nothing | `GET /api/draft/dossier/backups` |
| `review results` | nothing | `GET /api/review/results` |
| `figure list` | nothing | `GET /api/figure/list` |
| `draft dossier upkeep` | nothing | `GET /api/draft/dossier/upkeep` |
| `corpus pdf` | nothing | `GET /api/corpus/pdf` |
| `config list` | nothing | setup mode only: `webapp --setup` shows every setting; the webapp does not |
| `config get` | nothing | setup mode only: `webapp --setup` shows every setting; the webapp does not |
| `config set` | -- | CLI only: configuration is changed only by setup mode or a terminal |
| `config wizard` | -- | CLI only: configuration is changed only by setup mode or a terminal |
| `profile card list` | nothing | `GET /api/profile/card/list` |
| `profile card show` | nothing | `GET /api/profile/card/show` |
| `profile card check` | nothing | `GET /api/profile/card/check` |
| `profile card copy` | authored content, after a confirmation | `POST /api/profile/card/copy` |
| `profile card delete` | authored content, after a confirmation | `POST /api/profile/card/delete` |
| `review reader` | a regenerable output | `GET /api/review/reader`, `GET /api/review/reader/brief` |
| `review reader --knows --forgets` | authored content, after a confirmation | `POST /api/review/reader/knows`, `POST /api/review/reader/forgets` |
| `draft dossier set-card` | authored content, after a confirmation | `POST /api/draft/dossier/set-card` |
| `profile technique list` | nothing | not yet: the webapp has no page for author profiles yet (#1723) |
| `profile technique show` | nothing | not yet: the webapp has no page for author profiles yet (#1723) |
| `profile author list` | nothing | not yet: the webapp has no page for author profiles yet (#1723) |
| `profile author show` | nothing | not yet: the webapp has no page for author profiles yet (#1723) |
| `profile author check` | nothing | not yet: the webapp has no page for author profiles yet (#1723) |
| `profile author card` | nothing | not yet: the webapp has no page for author profiles yet (#1723) |
| `profile author copy` | authored content, after a confirmation | not yet: the webapp has no page for author profiles yet (#1723) |
| `profile author delete` | authored content, after a confirmation | not yet: the webapp has no page for author profiles yet (#1723) |

## ⌨ Every command and flag

A **default** is the value used when the flag is omitted.
[What the commands share](#-what-the-commands-share) covers `--help`,
`--json`, the draft argument, the review aids' `--write` and
`--formats`, and the exit codes, which the sections below leave out.
Examples use the console script with `.venv-full` activated;
`python -m chitragupta.<layer> <verb>` reaches the same command.
`chitragupta --help` lists every layer and verb.

Three commands set a project up rather than work in one: `init`,
`doctor` and `install`. [PACKAGING.md](PACKAGING.md) has the design
behind them.

### 🏗 `chitragupta init`

Scaffolds a project directory: `config.toml` (from
`config.toml.example`), `papers/`,
`content/{drafts,dossiers,specs,review,rendered}/`,
`content/acronyms.toml`, `assets/`, the prose docs, and every harness's
folders (`.claude/`, `.codex/`, `.agents/`, `.opencode/`) with
chitragupta's hooks and terminal policy in each harness's config
([LLM-AGENTS.md](LLM-AGENTS.md)). A harness config that already exists
gets them only if you say yes when asked, on a terminal: the shipped
hook entries it does not already name, the citation gate's among them,
after your own entries, and the policy, in one write. Exits `1`,
writing nothing, when the installation lacks a file to scaffold or the
target already holds a name that would shadow the installed package.

| Flag | Default | What it does |
| --- | --- | --- |
| `[DIR]` | `.` | Where to write the project |
| `--force` | off | Overwrite existing files, named one by one |
| `--dry-run` | off | Print the tree that would be written; write nothing |

### ⚙ `chitragupta config`

**Webapp twin:** [Set up a project in the browser](web/SETUP.md).

Reads and changes `config.toml`. These commands load no configuration, so
they run when the file is missing or holds a bad value.

| Command | What it does |
| --- | --- |
| `config list` | Every setting, its value and its default; `--json` |
| `config get KEY` | One setting and what it does; `--json` |
| `config set KEY VALUE [KEY VALUE ...]` | Checks every pair, shows the changes, asks, and saves all or none; `--yes` skips the question and is needed without a terminal |
| `config wizard` | Asks the five common settings; Enter keeps a value |

`KEY` is `table.key`, such as `parser.backend`. A save keeps only the values
that differ from the default, so comments and unknown keys are dropped. All
four refuse when `CONFIG_PATH` is set; `set` and `wizard` also refuse while the
webapp is running. A coding agent may run `list` and `get` only.

### 🩺 `chitragupta doctor`

Probes and reports: OS binaries, the optional `pdflatex` and `ripgrep`,
the enrich extra, torch against the GPU driver (`[gpu-mismatch]`: torch
cannot see the GPU, or cannot load a library it needs), a competing
distribution, the hook launchers and a launcher config that registers
no citation-gate hook, the terminal policy each harness's
config carries, the security log and any hook failure it records,
OpenCode's skill copies, the PDF fonts, and whether the webapp is built
(and, in a checkout, older than `frontend/src/`, its generated API
types aside). Installs nothing and always exits `0`. Without a project
it runs the same checks, with one `[project]` line in place of the
approval-log check.

### 🔧 `chitragupta install`

Installs one optional feature. Takes one stage name, and exits with the
first failing step's code.

| Stage | What it does |
| --- | --- |
| `os-deps` | Runs the install script's `os-deps` stage (needs root). Refused where there is no `apt-get` or bash |
| `enrich` | Installs the `enrich` extra, pinned to the running version so that asking for an extra cannot upgrade the tool underneath the command, then reinstalls torch from a wheel index matching the GPU driver when the default wheel would run CPU-only. On Windows, or without bash, the GPU step is skipped with a note |
| `images` | The same two steps for the `images` extra |
| `all`, `dev-deps`, `python-deps`, `gpu-torch` | Refused by name; prints the command that reaches them instead (exit `1`) |

In a git checkout whose environment has no `chitragupta-cli`
distribution, `enrich` and `images` are refused, naming the checkout's
own command.

`install`, like `init` and `webapp`, is a person's to run: the terminal
policy refuses it to an agent ([LLM-AGENTS.md](LLM-AGENTS.md)).

### 🌐 `chitragupta webapp`

Serves the webapp on `127.0.0.1` only and opens your browser at a URL
that carries a one-run token. There is no way to bind another address:
from another machine, use an SSH tunnel
(`ssh -L PORT:127.0.0.1:PORT HOST`). It needs nothing beyond the base
install or, in a checkout, a build ([PACKAGING.md](PACKAGING.md#-what-carries-the-webapp));
[web/QUICKSTART.md](web/QUICKSTART.md) walks through a first session.

| Flag | Default | What it does |
| --- | --- | --- |
| `--port PORT` | a free port the OS picks | Serve on this port (1-65535) |
| `--no-browser` | off | Print the URL; do not open a browser |
| `--agent claude\|codex\|opencode` | the one harness the project is set up for | The agent harness the webapp runs. A project `chitragupta init` made is set up for all three, so it needs this flag. Codex needs 0.173.0 or later, OpenCode 1.19.6 or later with ripgrep; a harness that is missing or too old exits 2 |
| `--setup` | off | Serve only the [setup page](web/SETUP.md), which edits `config.toml`: no agent and no other route. It stops after a save |
| `--reconfigure` | off | With `--setup`, change a project that was saved this way before, or that has a ledger |
| `--json` | off | Print the paths of the project's private runtime folder and its files, and whether a server is `running` there, on which `port` and `url` (never with the token), and exit without serving. Takes none of the other flags |

### 🔄 `chitragupta corpus sync`

Bibliography -> ledger -> parsed text. **Needs the venv.** Takes the
write lock, so only one run at a time; a second run exits **2** rather
than waiting.

| Flag | Default | What it does |
| --- | --- | --- |
| `--reparse` | off | Re-extract every PDF, ignoring the ledger's record of what is already parsed. For when output is recorded as fine but you have reason to doubt it. With the parse backend unavailable it re-extracts nothing, keeps every parsed text, and exits `1` |
| `--remove-stale` | off (report only) | Delete ledger rows for citekeys no longer in the bib file. Without it they are only *reported*, and their rows are kept; `draft gate` fails on them either way |

**Exit codes.** The exit code is all an unattended caller has:

| Exit | Meaning |
| --- | --- |
| `0` | Clean |
| `1` | This host could not produce documents it was asked for: a parse failure in this run, a deterministic one left by a previous run (not retried, so it stays nonzero until you deal with it), or the parse backend being unavailable. The remedy is on this machine |
| `2` | Another run holds the lock |
| `3` | Everything asked for was parsed, but the bibliography promises something that is not there: the bib file yielded no references against a non-empty ledger, a PDF it points at is missing or unreadable, two entries share one citekey, the BibTeX parser dropped an entry (usually unbalanced braces), or a citekey was skipped because it cannot be a filename. The remedy is in the bib file or on the disk it points at |

`1` wins over `3` when both hold. After a dropped entry or unusable
citekey, `--remove-stale` deletes nothing and prints `Refusing to prune:
...`, since the run read less than the bib file holds. A shared citekey
is named in a `WARNING` and *none* of its entries is synced, because the
pipeline does not guess which paper the key means. An entry type outside
BibTeX's standard list (`@software`, `@online` and the rest of
biblatex's) is ignored silently.

Three of the summary's `no-PDF breakdown` reasons set the exit code, and
no flag suppresses them:

| `no-PDF breakdown` reason | Exit | What to do |
| --- | --- | --- |
| `PDF path no longer exists on disk` | **3** | Fix the path, or drop the `file` field |
| `PDF is on disk but could not be read` | **3** | Check the file's permissions, the mount and the disk; the path is right |
| `PDF path resolves outside the bib file's own directory` | **3** | Move the PDF beside the `.bib`, point `[bib] path` at the tree it is really in, or drop the `file` field (see below) |
| `no file field in bib entry` | 0 | Nothing: an item with no attachment saved |
| `non-PDF attachment only` | 0 | Typically an HTML snapshot saved instead of the PDF. Retrieval cannot see it |
| `malformed file field` | 0 | The `file` field is not of the `Desc:path:mimetype` shape |

#### 📎 Why an attachment has to live beside the bib file

A `.bib` export is data someone else's tool wrote, and its `file` field
may name any file on the host. Without a limit, `/etc/passwd` or
`~/.ssh/id_rsa` could be parsed into `content/parsed/` and quoted into
a draft. So an attachment is accepted only where it *resolves* inside
the directory the `.bib` lives in (`papers/` by default, or wherever
`[bib] path` points); the refusal names the path on stderr. Symlinking
the whole of `papers/` elsewhere is fine; symlinking a subdirectory of
it (to a Zotero storage directory, say) is refused.

The same rule applies on the way out. A ledger row whose `parsed_path`
does not resolve inside `content/parsed/` reads as having no parsed
text, and the next `corpus sync` re-parses it. Both path columns are
stored relative, so moving a project or its `content/` directory
re-parses nothing ([MIGRATION.md](MIGRATION.md)).

### 🧾 What else still references a citekey you are about to remove

Whenever a run has stale citekeys to report, `sync` names what else in
the corpus and enrichment layers still points at each one:

| Artefact | Where it lives | Counted as |
| --- | --- | --- |
| overlap index | `content/overlap/docs/<citekey>.fpr` and `.skipgram.fpr`, plus the citekey list in `index.json` and `skipgram_index.json` | files, each named |
| topic graph | `content/topic_graph.json`'s `edges_overlap`, `edges_withheld` and `edges_semantic` | edges |
| topic membership | `content/topic_set.json`'s `topics[].members[].citekey` and `uncovered`, plus `content/topics.json`'s `assignments` and `memberships` | memberships, per file |
| chroma vectors | the chunk collection under `content/chroma/` | vectors |

```text
  stale   smith_example_2024 (no longer in bibliography.bib)
  Checking what else still references the 1 stale citekey(s) ...
    smith_example_2024: still referenced by 2 artefact class(es)
      overlap index    2 file(s): .../content/overlap/docs/smith_example_2024.fpr, ...
      topic graph      3 edge(s): .../content/topic_graph.json
    Reported, not repaired -- nothing above is touched by this run.
    Drafts and dossiers citing these: chitragupta draft dossier status --all
Review the 1 stale item(s) above, then re-run with --remove-stale ...
```

The scan only reports; `--remove-stale` removes only the ledger row.
Sync does not read drafts or dossiers: it records the stale keys in the
ledger, and `chitragupta draft dossier status --all` lists every draft
citing one, as `missing` or `renamed`, before the prune as well as after
it. That is the list to act on; topic hits expire at the next enrichment
run. A class that could not be scanned (no `content/chroma/`, no
`enrich` extra, a truncated file) gets a `NOTE:` line rather than a
silent zero.

`chitragupta draft gate` fails on a stale key from this sync on, before
any prune, and `sync` says so in a note on stderr. `draft retrieve search`
and the webapp's Query page stop offering the key, and `draft retrieve
evidence` refuses it. If the export was cut short, export again and
re-run `sync`: the rows were kept, so the keys are citable again and
nothing is lost.

### 🔁 When a citekey is renamed

A key that leaves the bib while the same paper arrives under another key
is a **rename**, not a removal plus an addition. `sync` recognises one in
two ways:

| Source | When it applies |
| --- | --- |
| The importer's `@comment{cg-renames v1 ...}` block (`old<TAB>new` rows) | the new key is in the bib, directly or through a chain of rows (`a -> b`, `b -> c`); the two PDFs may differ. A chain that loops or ends outside the bib falls back to the row below |
| A matching `pdf_hash` | exactly one key still in the bib has the stale key's PDF, byte for byte, and that key is new to the ledger this sync |

A PDF that several keys share, or that a key already in the ledger had
before this sync (a book and its chapter, one of them deleted), is
reported as `same PDF as a, b`, never guessed to be a rename. So are two
stale keys whose one PDF a single new key now has (two chapters replaced
by their book): one key cannot stand for two works. The stale
line names the new key:

```text
  stale   lehner_pattern_2023-1 (no longer in bibliography.bib; renamed to lehner_pattern_2023, same PDF)
```

`sync` writes two tables to the ledger: `renames`, each `old -> new`,
recorded **before** `--remove-stale` can prune the old row, and
`stale_citekeys`, every key the last whole read of the bib no longer
has. Nothing is recorded from a read that lost entries. The drafting
layer reads both to report and swap the keys
([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-swapping-a-renamed-citekey)).

### ♻ When `sync` re-parses a document it already parsed

A PDF whose bytes haven't changed is not re-parsed. The one exception:
a `parsed` document whose passage sidecar is missing or unreadable is
parsed again, once, so a `.txt` or sidecar deleted or damaged by hand is
restored. An *empty* sidecar is what a parse that found no prose writes,
and does not trigger a re-parse. `--reparse` forces all of them now
([PERFORMANCE.md](PERFORMANCE.md) has the cost). A PDF whose bytes
changed also loses its enrichment sidecar,
`content/docling/<citekey>.passages.json`, until `enrich` runs again;
an unchanged one keeps it, under `--reparse` too.

### 🗄 `chitragupta corpus ledger`

Read-only view of the corpus layer. **Takes no lock**, so it works while
a sync is running. With no flags it prints a summary.

| Flag | Default | What it does |
| --- | --- | --- |
| `--list` | off | List every item |
| `--status STATUS` | -- | List only items with this status: `parsed`, `no_pdf`, `discovered`, `parse_failed` |
| `--citekey CITEKEY` | -- | Show one item in full. Exits 1 when the ledger does not hold it |
| `--collections` | off | List every collection, with its slug path, display path, paper count and parsed count, each counting the papers beneath it, and stop |
| `--collection PATH` | -- | List only items in this collection or one beneath it: a slug path or a `/` display path. One that names no collection, or several, exits 2 with the choices |
| `--find TEXT` | -- | List only items where every word of TEXT is in the field `--in` names, ignoring case and braces |
| `--in FIELD` | `all` | What `--find` searches: `citekey`, `author` (one author's name), `title`, or `all`, where each word may match any of the three |
| `--author NAME` | -- | List only this author's items, by the exact "Given Family" name a row's `authors` holds |
| `--sort COLUMN` | `match` with `--find`, else `citekey` | Order the list by `match`, `citekey`, `title`, `authors`, `year` or `status`; ties fall to the citekey and a missing value sorts last |
| `--desc` | off | Reverse the order |
| `--grouped` | off | With `--find`: the matching citekeys, authors and titles as three groups, each counted and ranked by match. `--author` narrows the rows first; `--sort` and `--desc` exit `2` |
| `--limit N` | 5 | With `--grouped`: show at most N of each group |

```bash
chitragupta corpus ledger --status parse_failed
chitragupta corpus ledger --collection digital-twin
chitragupta corpus ledger --find "digital twin" --in title --sort year --desc
```

`--find`, `--author` and `--sort` combine with `--status` and
`--collection`, which narrow the rows first. `match` ranks a citekey
equal to the query first, then one starting with it, then a title
holding the whole query, then an author's name holding it. Collections
come from a bib written by chitragupta-importer
([ZOTERO.md](ZOTERO.md#-keeping-your-collections-optional)); without
them `--collections` says so.

Exits `0` with no ledger yet, or one that needs a sync to migrate it,
printing the instruction (under `--json`, the `no_ledger` view).

### 🏷 `chitragupta corpus topics`

Read-only view of which papers matched each of your seed topics, as
`chitragupta enrich --stages seed-topics` recorded it. **Takes no lock
and needs no venv.** With no flags it prints every topic, then the
papers that matched none.
[CONFIG.md](CONFIG.md#-seed-topics-organising-the-corpus-by-phrases-you-wrote)
has how to write the phrases.

| Flag | Default | What it does |
| --- | --- | --- |
| `--topic PHRASE` | -- | Show only this seed topic's papers |

Exits `1` when no report has been written yet, when it is not valid JSON
(a truncated write, say), or when `--topic` names a phrase it does not
hold.

### 🕸 `chitragupta corpus discover`

Resolve a phrase to a topic the corpus has, list a topic's papers and
linked topics, or invert the question with `--paper`. **Takes no lock.**
The relations come from `content/topic_graph.json`, written by
`chitragupta enrich --stages topic-graph`.
[TOPIC-DISCOVERY.md](TOPIC-DISCOVERY.md) explains each relation and the
resolution ladder; [EXPLORE-CLI.md](EXPLORE-CLI.md) walks the views.

| Flag | Default | What it does |
| --- | --- | --- |
| `PHRASE ...` | -- | A topic to look up: a known label, a near-miss, or any free phrase. Omitted, every topic is listed |
| `--paper CITEKEY` | -- | Show this paper's topics. Exits `1` for a citekey in no topic |
| `--groups N` | -- | Cut the stored merge tree into as close to N groups as it allows, N at least 1 |
| `--compare TOPIC TOPIC ...` | -- | Compare two to six topics: shared citekeys, bridge papers, and the edges among them. Exits `2` past six, `1` when the phrases resolve to fewer than two topics |
| `--clusters` | -- | The stored MCL partitions of both edge families and where they disagree |
| `--inflation X` | `2.0` | Which stored inflation `--clusters` reads (1.2 to 4.0 by 0.1) |
| `--path TOPIC TOPIC` | -- | The strongest chain between two topics over one family, each hop with its evidence. Requires `--family`; "no path" exits `0` |
| `--family F` | -- | `overlap` or `semantic`, never one fused weight. Required by `--path`; optional on `--hops` and `--around` |
| `--why TOPIC TOPIC` | -- | Why there is no overlap edge between two topics, with the stored threshold |
| `--hops N` | -- | With a phrase: the topic's neighbourhood as rings by hop distance. `N` is a positive count or `all` |
| `--around TOPIC [TOPIC ...]` | -- | These topics, by their exact labels in any case, then the topics linked to them: nearest first, then those sharing most papers. A label the graph lacks is named at the end, with exit `0` |
| `--steps N` | `1` | With `--around`: how many links away to go, a positive count or `all` |
| `--limit N` | all | With `--around`: show N topics, counting the ones you named, which are never left out |
| `--min-papers N` | `1` | Only topics with at least N papers. Composes with every view but `--path` (exit `2`); a topic named with `--around` always stays |
| `--origins LIST` | every class | Only topics of these origins: `seed`, `keyword`, `corroborated`, `emergent`. **`seed` and `keyword` each include the corroborated topics**, so `corroborated` alone asks for that intersection. Composes with every view but `--path` (exit `2`); a topic named with `--around` always stays. An unknown class exits `1` |
| `--out FILE` | -- | Also write the topic view as a Markdown overview: papers, linked topics, and verbatim member-paper snippets |
| `--k N` | `5` | Results to show when falling back to paper search. With `[retrieval].spelling_correction` on, that search notes any correction on stderr |

```bash
chitragupta corpus discover "digital twin" --out overview.md
chitragupta corpus discover --paper kritzinger_digital_2018
chitragupta corpus discover --compare "digital twin" "physical twin" "application"
chitragupta corpus discover --path "digital twin" "devops" --family overlap
chitragupta corpus discover --around "digital twin" "devops" --steps 2 --limit 30
```

One view per call: a phrase, `--paper`, `--groups`, `--compare`,
`--clusters`, `--path`, `--around` and `--why` each exit `2` beside
another. So do `--hops` without a phrase, `--family` without `--hops`,
`--path` or `--around`, `--steps` or `--limit` without `--around`, `--out`
without a phrase, and `--k`, `--limit` or `--min-papers` below 1.

Exits `1` when the graph artefact is missing, cannot be read whole, or
predates what the view needs (naming the stage to run), when a view
other than the list, a topic or `--paper` finds the graph stale against
`topic_set.json`, when a phrase resolves nowhere and even the
paper-search fallback finds nothing, when two names resolve to one
topic, and when an `--out` target cannot be written. The write failure
comes after the view has printed, so check the exit status.

When the resolution degraded (a model that would not load, a reranker
skipped), the text opens with a `note:` line; under `--json` the topic
view and the paper-search fallback carry it as `note`.

### 📑 `chitragupta corpus citations`

Show the papers your corpus cites and the papers that cite it.
**Takes no lock, needs no venv and no network connection.** It reads
`citation-network.gexf`, an optional file of at most 64 MB beside your
bibliography that `chitragupta-importer` writes
([ZOTERO.md](ZOTERO.md#-building-the-citation-network-optional)). Without
the file it prints how to build one and exits `0`.
[web/EXPLORE.md](web/EXPLORE.md#-citations-what-your-corpus-cites-and-what-cites-it)
shows the same network in the webapp.

| Flag | Default | What it does |
| --- | --- | --- |
| `--filter NAME:VALUE` | -- | Show only papers whose attribute has this value. Repeatable; the grammar is below |
| `--find TEXT` | -- | Show only papers that hold every word of `TEXT` in their ID, name, title or other text |
| `--missing` | off | Papers outside your corpus, most linked to it first. Leaves out one that may be your own under another record |
| `--influential` | off | Your corpus papers, most cited first |
| `--fields` | off | List what this network can be filtered and sorted by, and stop |
| `--paper ID` | -- | Show one paper in full, by its citekey or OpenAlex ID: its values, what it cites and what cites it |
| `--sort NAME` | most corpus links first | Order by `name` or by any attribute `--fields` lists. Unknown values come last |
| `--desc` | off | With `--sort`: highest first |
| `--around ID` | -- | Show only this paper and the papers it cites or that cite it. Repeatable: with two, everything linked to either. The papers you name come first, then the most linked |
| `--direction D` | `both` | With `--around`: `cited-by` for the papers that cite it, `cites` for the ones it cites |
| `--min-cited-by N` | `1` | With `--around`: of the papers that cite it, those with at least N links in the network |
| `--min-cites N` | `1` | With `--around`: the same for the papers it cites |
| `--limit N` | all | With `--around`: show N papers, counting the ones you named, which are never left out |

```console
$ chitragupta corpus citations --missing
W1000000001  Holm 2017     external  4
W1000000004  Krogh 2026    external  4
W1000000002  Iversen 2019  external  3
W1000000003  Juul 2018     external  3  retracted
W1000000005  Lund 2025     external  3

5 of 11 papers.
```

That is the sample project with a small network of made-up outside
papers. Each line gives a paper's ID, name, kind and number of links to
corpus papers, then the value it is sorted by when that is something
else. A paper of kind `external` is outside your corpus: it has an
OpenAlex ID and no citekey, so a draft cannot cite it. A corpus paper
marked `not in ledger` cannot be cited either, until a sync records it.

**The filters are not a fixed list.** The core deduces them from the
attributes of the papers in the network, so an attribute that a later
importer adds is a filter at once. `--fields` prints the names and
values yours has, with at most the eight most frequent values of each;
`--json` lists them all:

```console
$ chitragupta corpus citations --fields
corpus_links  range  0..4  (11 of 11 papers)
kind  choice  external 6, corpus 5  (11 of 11 papers)
retracted  boolean  (10 of 11 papers)
doi  text  (6 of 11 papers)
```

The second column says which values a filter takes:

| Kind | `VALUE` | Keeps a paper whose value is |
| --- | --- | --- |
| `range` | `10..`, `..20`, `10..20` or `10` | in the range, both ends included |
| `boolean` | `true`, `false`, `yes` or `no` | that |
| `choice` | `review` | equal, ignoring case. A paper with several values needs one of them |
| `text` | `twin` | text that contains it, ignoring case |
| any | `known` or `unknown` | there, or missing |

Repeating a name means *or*; different names mean *and*:

```bash
chitragupta corpus citations --filter work_type:review --filter work_type:article
chitragupta corpus citations --missing --filter year:2020.. --filter retracted:no
```

A value the network does not have is unknown, never zero. A filter hides
the papers it cannot judge, and the last line counts them: `9 of 11
papers. 1 hidden: cited_by_count unknown.`

A filter never hides a paper you name with `--around`:

```console
$ chitragupta corpus citations --around sample_dt_sync_2023 --direction cites
sample_dt_sync_2023      sample_dt_sync_2023      corpus    2
sample_std_interop_2021  sample_std_interop_2021  corpus    3
W1000000001              Holm 2017                external  4
W1000000002              Iversen 2019             external  3
W1000000003              Juul 2018                external  3  retracted

5 of 5 papers around sample_dt_sync_2023.
```

`--paper` gives a paper with no year an estimated one, between the newest
paper it cites and the first that cites it, and says which two.

`--missing` and `--influential` set filters and a sort of their own, and
combine with `--filter`, `--find` and `--sort`. `--paper` and `--fields`
each print their own answer and ignore the other options. When your
bibliography has changed since the network was built, the output opens
with a line that says so and gives the command that rebuilds it.

Exits `0` when no paper matches. Exits `1` when the file is there but
cannot be used, with the reason on stderr, and when `--paper` names a
paper the network does not hold. Exits `2` on a filter, sort or preset
the network lacks the attribute for, on a value of the wrong kind, and
on `--missing` with `--influential`, on `--around` with either of them,
`--paper` or `--fields`, and on its four options without it. With no
ledger yet, corpus papers show without their titles and DOIs.

### 📎 `chitragupta corpus pdf`

Print where one synced paper's PDF is, so you can open it in another
program. **Takes no lock and needs no venv.** The webapp's reader shows
the same file under **PDF**.

| Command | Does | Exit |
| --- | --- | --- |
| `<citekey>` | print the PDF's full path, or why there is none to show | 1 if the citekey isn't in the ledger; 2 for a citekey that is not a safe name |

A second line says so when the PDF changed since the last sync: its
pages may then not match the parsed text until the next one. With
`--json`, `path` is null when `reason` says why, `changed` is true or
false, and `stamp` stays the same while the file is untouched.

### ✅ `chitragupta draft gate`

The hard gate: fails if a draft cites a citekey the ledger doesn't hold
as a parsed source. A key with no ledger row fails as `not found in
ledger`; one whose PDF never parsed (`no_pdf`, `discovered`,
`parse_failed`) fails naming its status; one the last sync found gone
from the bib file fails as `no longer in the bib file`, with status
`stale` in `--json`, though its row is kept until `corpus sync
--remove-stale`. That line says what to do: export again and sync if the
export was cut short, or run `draft dossier apply-renames` if the paper
has a new key. `draft render`'s pre-gate, `draft unit accept` and the
webapp's dossier steps give each key the same reason. Every argument but
`--json`, which may come anywhere, is a file to check.

In a `.tex` draft a citation command is read as TeX reads it. A command
with no `{...}` group cites the next token, so `\cite a` is checked as the
key `a`, and only a biblatex multicite such as `\cites` takes
parenthesised notes. A first note wrapped in a whole brace group, as in
`\citep[{[p.~3]}]{KEY}`, is read both ways, since biblatex keeps the
braces and the kernel and natbib drop them and read on; a key only one
reading finds is reported on the command's line.

```bash
chitragupta draft gate content/drafts/survey.md
chitragupta draft gate content/drafts/*.md      # several at once
```

| Exit | Meaning |
| --- | --- |
| `0` | Every citation verified |
| `1` | At least one unresolved citekey, or a file outside `content/`: a `FAIL` for that document, and the rest are still checked |
| `2` | No files given, or a path that names no file (missing, or a directory) |
| `3` | **Never a verdict.** A draft or a setting could not be read, or the ledger is there but could not be read (an interrupted write's journal, another process holding the lock, a damaged file, or one needing a sync to migrate), or there is no project |

**A path that names no file is not a verdict either.** Every path is
checked before the ledger is read. If any is missing or a directory, the
gate prints `gate: no such file: <path>` or `gate: is a directory:
<path>` on stderr for each, checks nothing, and exits 2. `references`,
`evidence` and `render` refuse their draft path the same way, each under
its own name.

On exit 3 the gate prints nothing on stdout and says on stderr what to
do. It never repairs: `chitragupta corpus sync` rolls back an
interrupted write when it opens the ledger. A *missing* ledger is
different: a cited key fails with exit 1 and a citation-free draft
passes.

**Check the spelling in any script or CI step that runs this.**
`chitragupta/core/draft/citation_gate.py` has no `__main__` block
([ARCHITECTURE.md](ARCHITECTURE.md#-which-interpreter-and-why)), so
`python -m chitragupta.core.draft.citation_gate <draft>` imports the module and
exits **0** with empty stdout: a **silent, unconditional pass** on a draft
nothing checked. `chitragupta draft` with no arguments prints the layer's usage,
the fastest way to confirm a spelling.

### 📚 `chitragupta draft references`

Append or replace a `References` section built from a Markdown draft's
own cited citekeys. Entries are IEEE-style, numbered by first appearance
(the order citeproc numbers in, so this list and the PDF agree on
`[1]`), and each ends with its citekey in a code span:

```text
[1] J. Doe and R. Roe, "A Paper," *IEEE Trans. Testing*, vol. 3, pp. 1–9, 2024. `doe_paper_2024`
```

| Flag | Default | What it does |
| --- | --- | --- |
| `--heading HEADING` | `References` | Heading text, e.g. `"6. References"` to match a draft's own numbered headings. A blank one, or one with a line break or control character, exits 2 |

The section is found by a `#` heading or a setext one (a title underlined
with `===` or `---`), and ends at the next heading of either kind, so an
appendix after it is kept. Closing hashes and attributes are kept, such as
the `{-}` of `References {-}`. When a draft has several reference sections,
only the first is replaced. A key cited only inside the section being
replaced is left out of the new list. The draft keeps its own line endings,
and nothing is written if it changed while the command ran. A name the bib
file braces whole, such as `{World Health Organization}`, is one author and
prints as written, never as initials. `and` separates names in any case. A
draft that cites nothing outside its reference section is left as it is,
with a line that says so. A `.tex` draft exits 2 and is not changed: the
document that inputs it owns its bibliography. A cited key the ledger does
not hold exits 1. A ledger row with no `bib_fields`, from a very old sync,
gives title and year only until the next `corpus sync`.

### 🧾 `chitragupta draft evidence`

Render the **evidence sidecar** beside a draft: each cited source, and the
verbatim spans its dossier marked quotable, grouped by the section that
leans on them. `content/drafts/dt/survey.md` produces
`content/rendered/dt/survey.evidence.{md,tex,pdf}`; the Markdown is always
written, and left untouched when its text is unchanged. A sidecar is
**never committed** (`.gitignore` excludes
`content/rendered/**/*.evidence.*`), because it carries verbatim wording
from copyrighted sources.

It prints only `quote:` fields, never `claim:` or a legacy `support:`
([DOSSIER.md](DOSSIER.md)). It reads the draft's own citations, both
`[@citekey]` and `\citep{...}`, so it cannot introduce a citekey, and
the gate blanks the ones it prints. With no dossier or no `quote:` it
prints `no quoted evidence recorded` and exits **0**. A render that
fails, an unknown `--format` included, prints one `[error]` line on
stderr and exits 1; the Markdown sidecar is already written.

| Flag | Default | What it does |
| --- | --- | --- |
| `--format FORMAT` | `md` | Output format, passed to `render` for anything but `md`. Exactly one; a comma-separated list exits 2 |
| `--output-dir DIR` | mirrored | Write here instead of `content/rendered/<mirrored path>`; confined to `content/` |

### 🗂 `chitragupta draft dossier`

The working state behind a draft: create it, inspect it, back it up,
restore it. `content/drafts/dt/survey.md` gets
`content/dossiers/dt/survey/`. [DOSSIER.md](DOSSIER.md) describes every
file in it and [DRAFT-ITERATION.md](DRAFT-ITERATION.md) the design.
Stdlib only, never a gate: it takes no lock and opens the ledger
read-only.

| Subcommand | What it does |
| --- | --- |
| `init <draft> --genre G` | Create the dossier's files. Only adds missing ones, so it is safe to re-run. Refused, writing nothing, when the dossier's `- draft:` line names another file of the same stem (`a.md` beside `a.tex`) |
| `status <draft>` | What each file holds, the section count, and whether the corpus moved since; with an `outline.md`, which declared queries ran, returned nothing (`no evidence`) or were never issued. **Exits 1** when the draft has no dossier, printing the `init` command. With no readable ledger it leaves the drift check out |
| `status <draft> --steps` | The genre's steps as a checklist, and the draft's stage where it has one ([DOSSIER.md](DOSSIER.md#-the-drafts-steps-dossier-status---steps)) |
| `status --all` | Corpus drift over every dossier: broken citations, renamed citekeys, recorded collections that no longer resolve, and new candidates ([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-drift-across-every-dossier)). Always exits 0, because drift is the normal state of a live corpus |
| `sections <draft>` | Heading -> line range, for editing one section instead of the file. `--json` also gives what `sections.md` holds, as `recorded`; when that file cannot be read, a note says why and the headings still print |
| `sections <draft> --citekeys [--write]` | The `sections.md` table derived from the draft: each heading with the citekeys cited under it. `--write` replaces the dossier's `sections.md` |
| `outline <draft> [--check]` | Read and validate `outline.md` (sections are `##`-or-deeper headings). **Exits 1** if there's no `outline.md`, or a section declares nothing (no `brief:`, `claim:`, `queries:` or `picks:`) |
| `skeleton <draft>` | Write `outline.md` from the draft's title and headings, with no brief, claim or query. Never replaces an existing `outline.md`. Not a [skeleton of points](#-a-skeleton-of-points-first) |
| `points <draft>` | A [skeleton](#-a-skeleton-of-points-first)'s points, and what the author kept, moved, cut and added since it was written. Read-only without `--settle` |
| `stage <draft> skeleton` | Check a skeleton's points, run the citation gate, keep a `skeleton` snapshot and record the stage. **Exits 1**, writing nothing, for a draft with no point, a point without support, a paragraph that is no entry, a citekey the gate refuses, or a draft already at `skeleton` or later |
| `stage <draft> expanding` | Keep a `skeleton-edited` snapshot, record the author's cuts in `steering.md` and record the stage, before any prose is written. **Exits 1**, keeping only the snapshot and listing the questions, while a possible rewording or a paragraph that is no entry is unsettled. Run again at `expanding`, it prints what was recorded, changes neither the draft nor the recorded cuts, and starts a [token run](#-chitragupta-draft-tokens) unless this session already has one open for this draft |
| `rename-heading <draft> --from OLD --to NEW [--apply]` | Give one `outline.md` section the heading the draft has now, and its `figures (OLD):` lines in `evidence.md` with it. Never writes the draft. **Dry run unless `--apply`**. **Exits 1** when the draft has no heading `NEW`, or the outline lacks `OLD`, holds it twice, or already has `NEW` |
| `drop-pick <draft> --heading H --citekey K --digest D [--apply]` | Remove one pick's line from section `H` of `outline.md`, and its `picks:` label when nothing is left under it. Never writes the draft. **Dry run unless `--apply`**. **Exits 1** when the section has no such pick or holds it twice, **2** for a digest of the wrong shape |
| `mark-revision <draft> [--label TEXT]` | Record a revision boundary in `retrieval.md`, so `status` totals retrieval cost per revision, and snapshot the draft (skipped when nothing changed since the latest snapshot) |
| `apply-renames <draft>` | Swap every citekey sync recorded as renamed for its replacement, in the draft, `evidence.md`, `sections.md` and `rejected.md`, and log it in `revisions.md`. Writes every file or none. A key whose renames form a cycle, or whose replacement is not citable, is left and named, and the command **exits 1** ([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-swapping-a-renamed-citekey)) |
| `snapshot <draft> --label TEXT [--new-revision]` | Keep the draft, its figures and its dossier's top-level files as a named version (`002-sent-to-supervisor`) for `draft diff --against` and `rollback`. Skipped when the latest snapshot is one you named, it holds the dossier, the draft, those figures and those files (`retrieval.md` aside) are the same in it, and no agent's run is open on the draft: the command then names that version, which keeps its own label, and exits 0; `taken` in `--json` is false. `--new-revision` also records the revision boundary that `mark-revision` records, under the label you give, whether or not a version is taken. If only that row cannot be written, a version just taken is kept, and the message gives the `mark-revision` command that adds the row |
| `versions <draft>` | Every snapshot, newest first: number, time, who took it, its label, and `(no dossier)` for one that cannot be rolled back to |
| `rollback <draft> <version> [--force]` | Put the draft, its figures and its dossier's top-level files back as a version holds them, after a `before-rollback-*` snapshot of the present state. **Dry run unless `--force`**. Refuses a version with no dossier copy, or one taken of another file (`survey.md`'s for `survey.tex`) |
| `declare-author <draft> --author WHO` | Say who wrote the text that nothing recorded. Writes to the dossier's `authorship/` folder and never to the draft. Only a person can run it ([Declaring an author](#-declaring-an-author)) |
| `stamp <draft>` | Record the draft's text digest in `scope.md`, so `status` reports `CHANGED since last stamp` after a hand edit. Run after `gate` passes, never before. Also sets the draft's [stage](DOSSIER.md#-the-stage-of-a-draft) to `draft`, or `revised` after a revision. **Exits 1** at `skeleton-planned`, `skeleton` or `expanding` while a skeleton marker is left or the draft holds only a title and headings |
| `set-language <draft> <language>` | Record the draft's dialect (a BCP-47 tag: `en-GB`, `en-US`, `en-IN`) in `scope.md` for `draft style` |
| `set-card <draft> <card>`, `set-card <draft> --none` | Record in `scope.md` the [reader card](PROFILES.md#-write-a-draft-for-a-card) the draft is written for, or take it off. An agent is asked first, every time. **Exits 1** for a card that does not exist, or a draft with no `scope.md`; **2** for a card with problems |
| `acronyms-suggest <draft> [--apply]` | Acronyms this draft defines that aren't in `[style].acronyms` yet. `--apply` writes them to your acronyms file, and is refused if `[style].acronyms` is unset, rather than writing into the vendored `assets/style/acronyms.toml`, or if the file would not then parse as TOML. A definition wrapped over two lines is written on one. A draft path that names no file exits 2 |
| `brief <draft> [citekey ...]` | The kept-evidence blocks for a section or citekeys, for a subagent to read ([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-dispatching-from-the-dossier)). **Exits 1 if nothing resolves** |
| `check-evidence <draft>` | Advisory: a citekey with **more than one block** (readers get only the first), a block that repeats `claim:`, `relevance:` or `support:` (only the first is read), and a `claim:` that reads like one of its block's `quote:` lines with the words moved |
| `discover [query]` | Read-only, across every dossier: which drafts kept, rejected or cited a paper. With no argument it lists every (draft, paper) pair ([DOSSIER.md](DOSSIER.md#-questions-across-every-dossier-dossier-discover)) |
| `prune <draft> [--citekey KEY] [--apply]` | List the `evidence.md` blocks for citekeys the draft no longer cites; with `--apply`, remove them, from `evidence.md` only. **Exits 1** if a named citekey was refused (still cited, unrecorded, `sections.md`-only, or with more than one block) |
| `upkeep <draft> [--job JOB]` | What there is to do to keep the dossier in step, one sentence for each of five jobs: `corpus`, `renames`, `unused`, `wording` and `acronyms`. `--job` runs one of them and lists each thing it found. Writes nothing: each job's own command does |
| `list` | Every dossier on this machine |
| `export [<name> ...]` | Bundle drafts, dossiers and the filed `.md` and `.json` reviews to a `.tar.gz`, all of them when no name is given ([MIGRATION.md](MIGRATION.md)) |
| `export <name> --at REF` | Bundle one version of one draft: its draft, figures and dossier files as that snapshot holds them ([what it holds](MIGRATION.md#one-version-alone)) |
| `backups [<draft>]` | The `drafts-*.tar.gz` files in the project directory, newest first: name, when it was made, size, and what it holds. With a draft, only those that hold it or its dossier. A damaged or unsafe file is listed with the reason. Reads names only and extracts nothing |
| `restore <archive> [--force]` | Unpack a bundle. **Dry run unless `--force`**. Each file it would overwrite with other bytes is saved first, renders excepted, in a new `drafts-before-restore-<date>.tar.gz`; `saved` in `--json` names it ([what restore does](MIGRATION.md#how-restore-protects-you)) |
| `style <draft> --from SPEC [--from SPEC ...]` | Measure the example papers the `SPEC`s name into `style.md`: five features, one row each. Re-running rewrites the measured rows and keeps `## Observed`, the skill's conflicts and any `low`/`high` you edited. **Exits 1**, writing nothing, for an unknown, unsafe or unparsed citekey, or when Vale is missing |
| `style <draft> --check` | Scan `style.md` for 8-word runs copied from the listed papers, and report each paper's `style-notes` entry as fresh, stale or missing. Read-only. **Exits 1** when a line under Conflicts cannot be read, listing each with its line number; otherwise 0 |
| `pick [<draft>]` | Where a pick can go: `outline.md`'s sections with their pick counts (or, with no outline yet, the sections its skeleton would hold), and the draft files that have no dossier. With the four pick options, also the line the pick would add. Writes nothing |
| `pick <draft> --heading H --citekey K --passage N --digest D --apply` | File that passage of `K` under section `H` of `outline.md`, as one line in its `picks:`; a repeated pick adds nothing. With no outline yet, a person's first pick writes it from the draft's headings; an agent's is refused. **Exits 2** for a missing option, a digest of the wrong shape, or a whole page; **1** for an index past the last passage or a paper whose text changed since the digest was read |

`SPEC` is `collection "<name>"` or a comma-separated citekey list. Repeat
`--from`, or `init`'s `--style-from`, to mix collections and single papers:
a paper named twice is measured once. A collection or paper that cannot be
used is named before anything is measured, and an unknown collection exits
2.

| Flag | Applies to | What it does |
| --- | --- | --- |
| `--genre GENRE` | `init` | Required: `survey`, `thesis-chapter`, `textbook-chapter`, `tutorial`, `deep-research`, `digest`, `research-paper` (which also gets a `paper.md`) |
| `--outline` | `init` | Also create `outline.md` |
| `--style-from SPEC` | `init` | Repeatable. Learn the writing style from example papers: writes `style.md` unless one exists, adds a `- style:` line to `scope.md`, and fills an unset `language:` from the papers' dialect. Refused for the `digest` genre |
| `--style-like DRAFT` | `init` | Learn the style from the papers another draft's `style.md` was learnt from. Needs `--title`; not with `--style-from` |
| `--figure-conventions` | `init` | Opt in to figure conventions, safe on an existing dossier: writes `figure-conventions.md` unless one exists and a line in `scope.md`. Only for `survey`, `thesis-chapter` and `textbook-chapter`, as `scope.md` or else `--genre` names it ([FIGURE-DRAWER.md](FIGURE-DRAWER.md)) |
| `--title TITLE` | `init` | Also write the draft file, headed by this title, and the dossier, all or nothing: an existing draft or dossier is refused. An empty title exits 2 |
| `--topic TOPIC` | `init` | With `--title`, else exit 2: record the topic in `steering.md` |
| `--prepare FILE.json` | `init` | With `--title`, else exit 2: `{"scope": {...}, "sections": [...]}` that fills `scope.md` (`reader`, `covers`, `does_not_cover`, `language`, `card`, a [reader card](PROFILES.md)'s name, `condition`, `consequence`, `question`, `key_terms`, `objections` as `[objection, section]` pairs) and writes `outline.md` from sections of `heading`, `brief`, `claims`, `queries`. An unknown key, or a value `init` would refuse, exits 2; `"language": ""` means settle it later |
| `--skeleton` | `init` | Plan a [skeleton](#-a-skeleton-of-points-first): records `- stage: skeleton-planned`. Only for `survey`, `thesis-chapter` and `textbook-chapter`, as `scope.md` or else `--genre` names it. Works on an existing dossier while its draft is missing or holds only a title and headings; otherwise exits 1 |
| `--settle ID same`, `--settle ID cut` | `points` | Record the author's answer about one possible rewording, in `skeleton-settled.json`: the same point, or the old one was cut. Repeatable. Only at stage `skeleton` |
| `--label TEXT` | `mark-revision`, `snapshot` | A name. Optional on `mark-revision`, which otherwise numbers it (`revision 1`, ...). Required on `snapshot`: holding a Latin letter, accented or not, or two groups of digits such as `2026-12`, and unique within the draft. A number alone is refused |
| `--new-revision` | `snapshot` | Also start a new revision pass in `retrieval.md`, even when nothing changed and no version is taken. Refused, before any version is taken, while an unfinished carry, Undo or rollback still has that file to write |
| `--job JOB` | `upkeep` | `corpus`, `renames`, `unused`, `wording` or `acronyms`: only this job, with its findings. Only `--job corpus` runs the draft's recorded searches |
| `--check` | `outline`, `brief` | Report shape problems, or what resolves, without printing the content |
| `--section NAME` | `brief` | Take the citekeys from that `sections.md` row, matched without numbering; an ambiguous name matches nothing |
| `--score` | `check-evidence` | Also print each warning's overlap score. Off by default, so there is nothing to reword against |
| `--paper VALUE`, `--title WORDS`, `--draft PATH`, `--topic LABEL`, `--verdict V` | `discover` | Filters, which combine: a citekey or title words; title words; part of a draft's dossier path; a topic's members; `kept`, `rejected`, `cited` or `contested`. An unknown paper or draft exits 1 |
| `--group-by G` | `discover` | One row per `paper`, `draft` or `topic` |
| `--contested`, `--topics` | `discover` | Short for `--verdict contested` and `--group-by topic` |
| `--limit N` | `discover` | At most N rows, 20 by default; the topic rows ignore it. `total` counts the rows before the cut |
| `--author WHO` | `declare-author` | Required: `agents`, or the name of the person who wrote it, such as `ana`: lowercase letters, digits and hyphens |
| `--at SNAPSHOT` | `declare-author` | Only up to this snapshot: its number, label or folder name. Not with `--unrecorded` |
| `--unrecorded` | `declare-author` | Only the change that is not recorded yet |
| `--citekey KEY` | `prune` | Only this citekey. Repeatable |
| `--out FILE` | `export` | Archive path, written even over an existing file. The default is `drafts-<name>-<date>.tar.gz`, or `drafts-<name>-v001-<date>.tar.gz` with `--at`, and gains `-2`, `-3` and so on while a file has that name |
| `--at REF` | `export` | Only this version of the one draft named: its number, label or folder name. Not with `--with-rendered`. No name, several names or a topic folder exits 2 |
| `--with-rendered` | `export` | Include `content/rendered/` and the non-Markdown review renders (large) |
| `--heading H`, `--citekey K`, `--passage N`, `--digest D` | `pick` | The outline section, the paper, and the passage's index and digest (at least the first 8 hex digits) as `draft paper` prints them. All four or none |
| `--heading H`, `--citekey K`, `--digest D` | `drop-pick` | The outline section, the paper, and the pick's 12-digit digest as `dossier outline --json` gives it. All required |
| `--from OLD`, `--to NEW` | `rename-heading` | The heading in `outline.md`, and the draft's. Both required |

```bash
chitragupta draft dossier init content/drafts/survey.md --genre survey --outline
chitragupta draft dossier sections content/drafts/survey.md --citekeys --write
chitragupta draft dossier brief content/drafts/survey.md --section "2. Failure modes" --check
chitragupta draft dossier export digital-twins-for-software-engineers --with-rendered
chitragupta draft dossier export survey --at "sent to supervisor"
chitragupta draft dossier backups content/drafts/survey.md
chitragupta draft dossier restore drafts-all-2026-08-06.tar.gz --force
chitragupta draft dossier rollback content/drafts/survey.md "sent to supervisor" --force
```

**What a bundle holds.** `drafts/`, `dossiers/`, the `.md` and `.json`
files under `review/`, the figures a named draft's markers name, and the
`content/tokens.jsonl` lines naming its drafts. It does **not** hold
`content/ledger.sqlite` (regenerate it with `corpus sync`) or
`papers/bibliography.bib`, nor the authorship files that belong to one
machine. Export refuses a symlinked file, naming it.

Restore reads the whole archive before it writes the first file, and
refuses all of it, in one sentence, when it is cut off or damaged, when an
entry is a link or device node, escapes the extraction directory or sits
outside those directories, or when a file here is in the way of a folder
or the other way round. It also stops at more than 1,000,000 files, a name
over 4,096 characters or a path more than 256 folders deep. There is no
limit on the unpacked size. The copy of what it would overwrite is made
after those checks, and if that fails nothing is restored. `backups` stops
at 200,000 files and 2 GB unpacked, and says that `restore` takes larger
ones.

`restore` appends the token lines and the authorship entries this
project lacks, never overwriting either
([DOSSIER.md](DOSSIER.md#-sharing-a-draft-with-a-co-author)). A restored
text that the record knows is recorded as a return to it, so its words keep
their authors. One it does not know counts its new words as yours
([MIGRATION.md](MIGRATION.md#how-restore-protects-you)). `restore
--force` is refused while an unfinished carry, Undo or rollback still has
a file it would write to place; the refusal names the journal, and the
next carry, Undo or rollback on the draft, or the next webapp start,
finishes it. `rollback --force` finishes such a journal on its own files
first, and is refused only while one is still writing or cannot be
finished. Every other command that writes a draft or its dossier's files,
such as `stamp`, `stage`, `sections --write`, `prune --apply`,
`apply-renames`, `mark-revision` and `draft references`, is refused the
same way.

**A file you edit by hand while a command rewrites it** is not
overwritten. The commands that read a dossier file, change it and write
it back (`pick --apply`, `drop-pick --apply`, `rename-heading --apply`,
`draft query send --apply`, `set-language`, `set-card`, `stage`, `stamp`,
`prune --apply`, `apply-renames`, and the revision log a webapp Save
writes) compare the file just before they replace it. When it changed
in the meantime, nothing is written, and the command exits 1, or answers
409 in the webapp, naming the file and saying to run it again. A command
that writes several files checks them all before it writes the first.
In the webapp, the snapshot taken before such a write stays.

**Who took a version** is `mark-revision`, `manual`, `skill-` and the
skill that finished, or the kind of write it was taken before:
`before-rollback`, `carry-before`, `undo-carry-before`, `cli-style-fix`,
or `webapp-` and the kind of write. `agent-run` is one an older release
took ([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-reviewing-a-revision)).

Under `--json`:

- `sections`, `outline` and `brief` write nothing on stderr: the
  warnings text mode writes there are in the document.
- `status <draft>` prints one entry in `dossiers`: the drift report
  `--all` gives each dossier, then what the text shows. `unconsidered`
  is a count there and a list of citekeys in the text. `versions`,
  `fingerprint`, `outline` and `picks` are `null` when there is no draft
  or no `outline.md` to read them from, and `unfinished_carries` holds
  the id of each carry, Undo or rollback left unfinished. `stage` is the draft's
  stage or `null`, and `heading_mismatches` lists each `outline.md`
  heading the draft lacks, with its likeliest new one.
- `stage` that stops for the author's answers is a verdict: the
  document, with the questions under `points`, and exit 1.
- `status --all` gives each entry a `clean`, true when the text would
  say "no drift" (`reconsider` alone leaves it clean).

#### 🦴 A skeleton of points first

A skeleton holds a survey's, textbook chapter's or thesis chapter's
points and no prose: one point a paragraph, with a supporting sentence
and its citekeys. You cut and reorder them, then ask for the full draft.
The `skeleton-writer` and `skeleton-expander` skills run these commands
([GENRE.md](GENRE.md#-a-skeleton-first)); the stages and the format are in
[DOSSIER.md](DOSSIER.md#-the-stage-of-a-draft).

```bash
chitragupta draft dossier init content/drafts/dt/trust.md --genre survey --skeleton
chitragupta draft dossier stage content/drafts/dt/trust.md skeleton     # once its points are written
chitragupta draft dossier points content/drafts/dt/trust.md             # after you have edited it
chitragupta draft dossier stage content/drafts/dt/trust.md expanding    # before any prose is written
```

`points` compares the draft with the newest `skeleton` snapshot:

| Class | When |
| --- | --- |
| Kept | The same text in the same order in its section, also when the whole section moved or was renamed |
| Moved | The same text in another section, or in another order |
| Reworded, or cut? | A section lost an entry and gained one, so the new one may be the old one reworded |
| Cut | An entry with no match, in a section that gained none |
| New | An entry with no match, in a section that lost none |

Here the author of a skeleton over the sample corpus moved the last
section to the front and renamed it, reworded one point and deleted
another:

```text
$ chitragupta draft dossier points content/drafts/dt-overview/trust-skeleton.md
content/drafts/dt-overview/trust-skeleton.md: 5 entries
Compared with 001-skeleton.

Kept: 3
  line 5  Granting authority: Point: Authority is granted station by station.
  line 8  Granting authority: Gap: No paper costs the fidelity it asks for.
  line 12  Keeping the twin true: Point: Event-driven updates cost less than polling.

Reworded, or cut? 2
  bbba14ad  was  Keeping the twin true: Point: A stale twin must say that it is stale.
            now  Keeping the twin true: Point: A twin that is stale has to say so on every read.
  43b6677e  was  Keeping the twin true: Point: Every twin should be real time.
            now  Keeping the twin true: Point: A twin that is stale has to say so on every read.
  Settle each with --settle <id> same, or --settle <id> cut.

Outline headings the draft does not have: 1
  Earning authority -- now Granting authority? To rename it in the outline:
    python -m chitragupta.draft dossier rename-heading content/drafts/dt-overview/trust-skeleton.md --from 'Earning authority' --to 'Granting authority' --apply

No longer cited, so `dossier prune` can remove their evidence.md blocks:
  sample_dt_overview_2024
```

It also lists a paragraph that is neither a point nor a one-line entry, an
entry kept or moved whose supporting sentence or citekeys changed, a point
without support, each `**Not grounded:**` line under "Claims without a
source", each `**Unused pick:**` line under "Picks not used", and a textbook
objective that no section or exercise names. `**Serves:**` lines are neither
listed nor counted. Two texts are compared after folding case, spacing and markup.
Likeness orders the pairs it asks about, and decides whether to ask about two
in different sections; it never decides a cut.

An answer applies until either text changes. Once the draft holds prose,
`points` reads the author's skeleton from the `skeleton-edited` snapshot.

**No link between a point and an outline's claim is recorded**, so no
command can say that a claim was left out.

#### 📣 Declaring an author

`declare-author` is for text whose author chitragupta did not see: a
draft a skill wrote before 9.30.0, or a co-author's paragraph you pasted
in.

| Command | What it gives to the named author |
| --- | --- |
| `declare-author <draft> --author agents` | Every word whose author was not recorded |
| `declare-author <draft> --author agents --at 003` | The same, in that snapshot and earlier ones |
| `declare-author <draft> --author ben --unrecorded` | Only the change that is not recorded yet |

```text
$ chitragupta draft dossier declare-author content/drafts/dt/survey.md --author agents
Declared agents the author of 734 units of content/drafts/dt/survey.md.
```

A unit is a word, an equation, a code block or a figure. Text recorded as
somebody's own never changes author. To correct a declaration, run the
same form again with another author; with `--unrecorded` this works only
until the draft changes again.

**Use `--unrecorded` before anything else records the change**: a Save, a
snapshot, an agent run, a rollback, a carry or an export records it, and
it can then not be declared.

It refuses, and writes nothing, when:

- nothing is left to declare, or the text already has that author;
- without `--unrecorded`, the draft has a record and also a change
  nothing has recorded. Declare that change first, or take a snapshot to
  record it as yours;
- without `--unrecorded`, an agent run is open and has changed the draft;
- another command is recording the draft, or an unfinished carry, Undo or rollback
  still has its record to place;
- the draft has no dossier, or the snapshot is not one of its versions;
- the author is not a valid name, or `--at` and `--unrecorded` are given
  together. These two **exit 2**, every other refusal **1**.

An agent is always refused, in the webapp and in a terminal session with
the policy's hooks ([APPROVAL-MODEL.md](APPROVAL-MODEL.md#the-always-denied-list)).
Under `--json`, `units` is how many change author and `steps` how many
journal entries it speaks for.
[AUTHORSHIP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTHORSHIP.md#-declared-steps)
has the rules and the limits.

### 🔎 `chitragupta draft retrieve`

BM25 retrieval over the synced corpus. Read-only, takes no lock, needs no
venv. [RETRIEVAL.md](RETRIEVAL.md) has the ranking details.

| Subcommand | What it does |
| --- | --- |
| `search "<query>"` | Rank the corpus and return a snippet per candidate |
| `evidence "<query>" --citekey KEY` | The passages of that one document that bear on the query (`--windows`, 2 by default) |

`evidence` is a lookup, not a stage: use it when a `search` snippet is
not enough to judge a source.

| Flag | Applies to | Default | What it does |
| --- | --- | --- | --- |
| `--k N` | `search` | 5 | How many candidates to rank |
| `--unit document\|passage` | `search` | `document` | What a result is: `passage` ranks paragraphs and returns the scoring paragraph with its page. Scores are not comparable across units |
| `--collection PATH` | `search` | -- | Rank only inside this collection or one beneath it: a slug path or a `/` display path (see `ledger --collections`). An unknown or ambiguous one exits 2. Scoring stays corpus-wide; only the candidate set narrows |
| `--chars N` | all | 600 / 500 | Window size (evidence / search) |
| `--citekey KEY` | `evidence` | required | Which document to read. One the ledger lacks, or whose PDF never parsed, exits 1 |
| `--windows N` | `evidence` | 2 | How many passages to return |
| `--log DRAFT` | all | -- | Record the call, its collection and its payload size in DRAFT's dossier `retrieval.md`. When neither DRAFT nor its dossier exists, nothing is logged and `[not logged]` says why, so a mistyped path makes no dossier |
| `--origin declared\|extended\|reground` | all | -- | With `--log`: whether this query came from `outline.md` verbatim, extended a section that came up thin, or re-ran a section's query with `--y-prev` after a hand edit |
| `--section HEADING` | `search` | -- | With `--log`: the draft heading this query was run for, so [`review candidates`](#-chitragupta-review-candidates) can show what it found beside that section |
| `--y-prev TEXT` | `search` | -- | Append this text (bounded to 1500 characters) to the query for a second retrieval round, merged with the first and capped back to `--k` ([DOSSIER.md](DOSSIER.md#-the-fingerprint-as-a-retrieval-trigger-feature-roadmapmds-e4)). Not with `--unit passage` (exit 1). The text is never spelling-corrected |

```bash
chitragupta draft retrieve search "digital twin architecture" --k 15 \
    --log content/drafts/survey.md --section "2. Architectures"
chitragupta draft retrieve evidence "digital twin architecture" \
    --citekey ferko_architecting_2022 --log content/drafts/survey.md
```

Under each search hit and each evidence window, a `figures:` line names
the source figures that text references (`Fig. 3`, `Figs. 5 and 6`,
`Figures 2-4`, `FIGURE 7`, `Fig. 4(b)`, `Fig. 14.3`), as the cite strings
of `draft figures`: `figures: Figure 3 of [@<citekey>], p.7`. A passage hit adds
those of the next paragraph, marked `(next paragraph)`. A number no
caption carries follows as `unresolved:`; the line reads `none
referenced`, or `not indexed (run enrich --stages docling)` when the
paper has no figure index. The skills copy it into `evidence.md`
([DOSSIER.md](DOSSIER.md#-evidencemds-claimquote-contract-a2)).

A `--log` path outside `content/drafts/`, or a filesystem error while
writing it, is reported on stderr and skipped; it never fails the
search. An empty result is not an error. A single-character query word
never ranks, so either subcommand warns, naming it; two-character words
(`AI`, `5G`) do rank
([RETRIEVAL.md](RETRIEVAL.md#-where-the-token-length-floor-came-from)).

Words added to the query before ranking are noted on stderr, and `--log`
records them in the `expanded` column: an acronym's expansion
(`dt -> digital twin`) and, with `[retrieval].spelling_correction` on, a
spelling correction (`strucutral ~> structural`)
([RETRIEVAL.md](RETRIEVAL.md#-a-misspelled-query-word-can-reach-its-corpus-spelling)).

### 📄 `chitragupta draft render`

Render a Pandoc-Markdown or LaTeX draft. Needs `pandoc` (and, for PDF,
LuaLaTeX with `texlive-luatex` and the fonts `os-deps` installs) on
`PATH`, but no Python package from the enrich group. `chitragupta doctor`
says whether each font is there. [RENDERING-FLOW.md](RENDERING-FLOW.md)
explains what happens inside a render: citation resolution, the
References section citeproc replaces, fonts, mathematics, and figure,
table and equation numbering.

Citations render IEEE-style (`[1]`, and `[3]–[6]` for a consecutive
run) via `assets/csl/ieee.csl`, under the draft's own References
heading. The draft file itself is never modified. A skeleton renders too,
with a `[skeleton]` line saying that the draft is not finished; an
expansion renders without it once no point is left to write.

**Where the output lands.** Every format is written mirroring the
draft's path under `content/drafts/` into `content/rendered/`:

```text
content/drafts/dt-for-engineers/survey.md
   -> content/rendered/dt-for-engineers/survey.{md,tex,pdf,docx}
```

An input under `content/` but outside `content/drafts/` lands flat.

**Both reading and writing are confined to `content/`.** A draft
outside it is refused by name, and so is a configured or symlinked
output directory that resolves off-tree, or a figure symlink landing
outside the draft's directory. A `pdf` render runs LuaLaTeX without
shell escape and behind a read fence, which needs a `TMPDIR` with no
dot-directory in its path; a `.bib` field's raw TeX is printed, never
run, and a `references:` block in the draft's own metadata is ignored
with a note (the `md` output leaves it and any `bibliography:` key
out). A render whose citation pandoc cannot find in the `.bib` is
refused, and so is one pandoc has not finished in 1800 seconds. Lua in
the draft's own TeX or figures is not fenced:
[SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md)
has what this does and does not cover.

| Flag | Default | What it does |
| --- | --- | --- |
| `--format FORMAT` | `pdf` | Output format: `pdf`, `tex`, `docx`, `md`, `html`, or another extension pandoc writes. One it does not know is refused, and so is a value that is not one to sixteen lower-case letters and digits (`PDF`, `x.pdf`, `a/b`), since it becomes the output file's suffix. Exactly one; a comma-separated list exits 2. A review aid's plural `--formats` is the one that takes a list |
| `--documentclass CLASS` | `article` | LaTeX documentclass |
| `--fontsize SIZE` | `12pt` | LaTeX font size |
| `--papersize SIZE` | `a4` | LaTeX paper size, **without** the `paper` suffix pandoc appends itself, so `a4`, `letter` |
| `--margin MARGIN` | `1in` | Page margin, passed to the `geometry` package |
| `--csl PATH` | `assets/csl/ieee.csl` | CSL style for citations and the bibliography. A relative path is looked for under the current directory first, then the project directory, then the shipped assets |
| `--no-collapse-citations` | off | Render a run as `[3], [4], [5], [6]` instead of `[3]–[6]`, i.e. leave the style exactly as it is on disk |
| `--fragment` | off | Emit an `\input`-able LaTeX fragment (no preamble) whose top heading is a chapter, for assembling a book; see [below](#-assembling-a-book---fragment-and---output-dir) |
| `--output-dir DIR` | mirrored | Write here instead of `content/rendered/<mirrored path>`, a `pdf`'s figure looks included; confined to `content/` |
| `--index-terms PATH` | off | With `--fragment` only: place the book index's entries from the term table `registry build --index` wrote, and write `<unit>.index.json` beside the fragment; see [the index](book/BOOK-INDEX.md) |
| `--omit-solutions` | off | With `--fragment --format tex` only: leave out a textbook chapter's `### Solutions and hints`, for a book whose policy prints them in the back matter or not at all; see [exercises and solutions](book/SOLUTIONS.md) |

```bash
chitragupta draft render content/drafts/survey.md
chitragupta draft render content/drafts/survey.md --format md   # numbered Markdown, no pandoc needed
chitragupta draft render content/drafts/thesis.md \
    --documentclass report --fontsize 11pt --papersize letter --margin 1.5in
```

A refusal (a draft the gate fails, a missing binary, a pandoc or LaTeX
error) exits 1, with its `[error]` or `[missing-binary]` line on stdout,
or on stderr under `--json`.

**`--format md` on a Markdown draft** needs no `pandoc`: it writes a
`.md` with the PDF's IEEE numbers and reference list, dropping raw
LaTeX. A `.tex` input still goes through pandoc.

**Unicode reaches the output as written**; no NFKC fold is applied,
because it would turn `m²` into `m2`. A `pdf` render uses LuaLaTeX with
STIX Two and a fallback font chain; there is no pdflatex option. A
`tex` or `--fragment` output gets `chitragupta-unicode.sty` beside it
when needed, for a template that compiles with pdflatex. A character no
font has fails the `pdf` build by name; write it as LaTeX, or add a
`\DeclareUnicodeCharacter{<hex>}{...}` line to
`content/unicode-extra.tex`
([RENDERING-FLOW.md](RENDERING-FLOW.md#-the-pdf-engine-and-its-fonts)).

**Floats.** Standalone renders include
`assets/latex/chitragupta-floats.tex` (`\floatpagefraction` 0.8), so a
half-page figure stays on a text page; a `--fragment` with a figure gets
the file copied beside it. A figure still alone on a page is reported as a
`[float-page]` note.

**Check yourself boxes.** A `::: {.check}` div is drawn as a box from
`assets/latex/chitragupta-check.tex` in `tex`/`latex`/`pdf` output; a
`--fragment` with one gets the file copied beside it and a `[check]`
note. Other formats keep the div as written.

**Figure looks.** After a `pdf` render, every figure gets the pictures
[`figure look`](#-chitragupta-figure-look) writes, under `figures/`
beside the PDF, reported as `[figure-look]` notes; they never fail the
render.

#### 📕 Assembling a book: `--fragment` and `--output-dir`

```bash
chitragupta draft render content/drafts/<book>/<unit>.md \
    --format tex --fragment
```

`--fragment` emits an `\input`-able fragment: no preamble, the top
heading becomes a `\chapter` (minus any `Chapter 1:` prefix, since the
`book` class numbers chapters), code unhighlighted, and citations left
as `\citep{...}` with the corpus `.bib` beside it, so one source has
one number across the book
([RENDERING-FLOW.md](RENDERING-FLOW.md#-three-rewrites-only-a-fragment-gets)).

A unit already lands in `content/rendered/<book>/`, where `book.tex`
is composed, so `--output-dir` is only for output that belongs
elsewhere under `content/`. [`draft book assemble`](#-chitragupta-draft-book)
renders every chapter this way for you.

### 🎨 `chitragupta draft style`

Report where a draft's prose departs from
[WRITING-STANDARDS.md](WRITING-STANDARDS.md): Vale's prose rules, the
recorded dialect, acronym drift, and checks computed in plain Python
(listed in `chitragupta/core/draft/style/_rules.py`'s `PYTHON_CHECKS`).
Takes one or more drafts. **A review aid: it exits 0 whatever it
finds**, and nothing blocks on it. A draft that is not UTF-8 text stops
the run with exit 1, before anything is reported. A path that names no
file, or a directory, is refused with exit 2 before any draft is
checked, as `draft gate` refuses one. A malformed
`content/style/style_exceptions.toml` or
`content/style/preferences.json` is refused with exit 2, since reading
it as empty would report again what you set aside.

The rules computed in Python, and what each reports
([WRITING-STANDARDS.md](WRITING-STANDARDS.md#-9-what-is-checked-mechanically-and-what-is-not)
maps every rule, Vale's included, to its standard):

| Rule | What it means |
| --- | --- |
| `chitragupta.TableNoCaption`, `TableNoId`, `TableDuplicateId`, `TableMalformedId`, `TableUnreferenced`, `TableUnknownRef`, `TableRefOutsideSection` | A table with no caption, no `<!-- table: <id> -->`, a duplicate or malformed id, no reference, a `tableref` to nothing, or references only from another section (§13) |
| `chitragupta.FigureNoCaption`, `FigureDuplicateId`, `FigureMalformedId`, `FigureUnreferenced`, `FigureUnknownRef`, `FigureRefOutsideSection` | The same contract for `<!-- figure: -->` markers and `figureref`s (§10) |
| `chitragupta.EquationOrphanMarker`, `EquationDuplicateId`, `EquationMalformedId`, `EquationUnreferenced`, `EquationUnknownRef`, `EquationRefOutsideSection` | The same for an equation opted in with `<!-- equation: id -->`; an orphan marker has no `<!-- math -->` block below it (§12) |
| `chitragupta.TexMathDelimiter` | A Markdown draft writes math as `\(…\)` or `\[…\]`, which pandoc prints as plain text; write `$…$` or `$$…$$` instead. `review` inside a quotation (§12) |
| `chitragupta.TableNumberAbsent`, `CaptionInterprets` | `review`. A sentence that discusses a table and states a number found nowhere in it; a table or figure caption that interprets the result instead of describing it (§13) |
| `chitragupta.KeyTermsAbsent` | `review`. A section that uses none of the key terms `scope.md` lists |
| `chitragupta.SectionNoCheck` | `review`. A textbook section where a `## Glossary` term first appears that closes with no Check yourself block (`::: {.check}`) |
| `chitragupta.ResearchNarrative`, `CitationAsSubject`, `WeakEnding` | `review`. A "First I searched, then I read" narrative; a paragraph whose sentences keep opening with a citation as their subject; a draft whose last section closes on a gesture instead of a concrete next question (§4, §7, §11) |
| `chitragupta.AcronymCase` | `review`. An acronym's expansion written in a different case from `content/acronyms.toml`. A capital at a sentence, line or heading start is accepted |
| `chitragupta.AcronymRepeat` | `review`. An acronym expanded a second time, as in "digital twin (DT)" twice. One finding per acronym; an expansion inside a quotation is not counted as the repeat (§2) |
| `chitragupta.BareCitekey` | A ledger citekey a reader would see printed raw. A parsed key in prose without its `@` may be repaired unattended to `[@key]`; a key set as code, inside a quotation or with no parsed PDF is `review`, and one such occurrence makes the whole finding `review` (§16). The marker lines of a skeleton are skipped until its prose is written |
| `chitragupta.BareUrl` | A URL printed raw where a `[text](https://…)` link would read better. A code span that is *only* a URL counts; one holding a command that contains a URL does not, nor does a URL inside a quotation or an HTML comment |
| `chitragupta.WideCodeLine` | `review`. A code line wider than the page. In a Markdown draft the render wraps it; in a `.tex` fragment it runs into the margin |
| `chitragupta.ChapterSelfNumbered` | A `.tex` unit's `\chapter{}` states its own number or appendix letter (`Chapter 1: …`), so the book prints it twice. A Markdown unit's `--fragment` render drops the prefix |
| `profile.HeadingCase`, `profile.WePerParagraph` | With a `style.md` only: a heading not in the case measured from the example papers, and a paragraph with more "we" than their `high` (`review`) |

`review` marks a finding only a person decides. Terms in
`content/style/style_exceptions.toml` are never reported by a prose rule other
than `Acronyms`. Findings group per rule and matched words, with a
count. §14's third rule (a breakable form for a very long token) is
**not** checked: TeX hyphenates long English words correctly, so there
is no overflow to prevent.

What your [style preferences](#-chitragupta-draft-preferences) leave out is
counted at the end of the report, as in `4 findings not shown: your
preferences`, so a clean report is never mistaken for a clean draft. The
`--json` document carries the number as `silenced`. `review agenda` and
`draft book assemble`'s style step say it too.

Each group line ends with the group's id, and beneath it each place it
occurs, as a line number and an occurrence id (`line 12  3fa9c21.a7b2`).
An occurrence id hashes the sentence it sits in, so an edit elsewhere
keeps it and an edit to that sentence changes it. `--json` also gives
where the sentence is, as `sentence`: lines from 1, columns from 0. Three
verbs act on an id, named as the first word; a refusal exits 2:

| Verb | What it does |
| --- | --- |
| `fix <draft> <id> [--with TEXT]` | Applies the fix the finding offers (a replacement, or removing the words). A group id fixes each occurrence not dismissed; a `review` group is refused, listing its occurrence ids to fix one at a time. Where several replacements are offered, `--with` picks one, or the occurrence is skipped and named. It refuses an id with no fix, an id no longer found, and any edit that touches a citation. It takes a snapshot first when the draft has a dossier, writes the draft once, then runs the gate and prints each changed line before and after. With a dossier, each place it changed is also a row in `style-fixed.md`, which `draft preferences` counts |
| `dismiss <draft> <occurrence-id> [--reason TEXT] [--language TAG]` | Sets one occurrence aside in the dossier's `style-dismissed.md`, which the draft must have. The listing then leaves it out and the group line says `(1 dismissed)`. A dismissal lapses when its sentence is edited. `--language` finds an id that `draft style --language` listed. Only a check in that language lists such a dismissal |
| `restore <draft> <occurrence-id>` | Removes the dismissal |

| Flag | Default | What it does |
| --- | --- | --- |
| `--dismissed` | off | List only the dismissed occurrences, with their reason and date, and mark one whose sentence has since changed as "no longer in the draft". `--json` carries every occurrence and dismissal either way |
| `--language TAG` | see below | Check against this dialect for this run only |

It cannot be made a gate, not even behind a flag: it measures against
a `language:` line someone typed, which can be wrong
([ARCHITECTURE.md](ARCHITECTURE.md)'s "Layer 4"). The dialect is
declared, never inferred. The report names which source it used, the
first of `--language`, the `language:` line in the dossier's `scope.md`,
and `[style].language` in `config.toml`. With none set, **no dialect
rules run**, and the command measures the draft both ways and proposes
one, which it never writes ([HOUSE-STYLE.md](HOUSE-STYLE.md)):

```text
dialect: not checked -- no `language:` in scope.md and no [style].language
it reads as en-GB (en-GB: 0, en-US: 13). To record that:
  chitragupta draft dossier set-language content/drafts/<path> en-GB
```

**Vale's findings need the `vale` binary on `PATH`** (`chitragupta
install os-deps`); without it the header says so and the Python checks
still run. `assets/vale/README.md` lists what the vendored rules
deliberately leave out.

### 🎯 `chitragupta draft spec`

The outline a book is generated from, and the human sign-off on it
([WRITE-A-BOOK.md](WRITE-A-BOOK.md)). Stdlib only. The outline is
`content/specs/<book>/spec.md`, mirroring the book's directory under
`content/drafts/`.

```bash
chitragupta draft spec init content/drafts/<book> --title "<title>" --author "<name>"
chitragupta draft spec show content/drafts/<book> --unit sec-1
chitragupta draft spec sign content/drafts/<book> --by "<name>"
chitragupta draft spec status content/drafts/<book> --pipeline
chitragupta draft spec write content/drafts/<book> --base <digest> < spec.md
```

| Command | Does | Exit |
| --- | --- | --- |
| `init <book> [--title T] [--author A]` | write an outline skeleton with front and back matter, a preface template (`content/drafts/<book>/preface.md`), a copyright page template (`content/specs/<book>/copyright.tex`) and the index's exceptions (`content/specs/<book>/index.toml`). The title defaults to the directory's name; `--author` writes the outline's `- author:` line. Never overwrites the three templates | 1 if a spec is already there |
| `show <book>` | the outline as a tree, or `--unit <id>` for one unit's slice; `--text` prints `spec.md`'s text instead, with its problems when it does not parse and what changed since the text that was signed | 1 on an unknown unit or a spec that does not parse (`--text` prints one that does not); 2 for `--text` with `--unit` |
| `sign <book> [--by NAME]` | record that a human approved this outline, by whole-file digest and one per chapter, and keep the text it signed as `spec.signed.md`; and, while `copyright.tex` still holds its `<year>` placeholder, write the current year over it | 1 on a spec that does not parse |
| `status <book>` | what the outline holds, whether it is signed off, which chapters moved, and which chapters sit in a part whose id, heading or brief changed since the text that was signed | 1 when unsigned or changed since sign-off |
| `status <book> --pipeline` | the book's five stops: spec, both sign-offs, chapters and assembly | 0 |
| `status --all` | every book a spec describes; not with a book path or `--pipeline` | 0 |
| `align <book>` | whether each authored chapter still matches the sections the outline declares | 1 on any finding, or on a chapter file symlinked out of its book |
| `seed <book> --genre G [--dry-run]` | write each chapter's declared sections into its dossier `outline.md`, as bare headings, creating the dossier with genre `G` where there is none | 1 on an unsigned or unparseable outline, or on a chapter file symlinked out of its book |
| `write <book> [--base DIGEST]` | replace `spec.md` with the text on stdin; never signs, so a signed outline reads `changed` afterwards. `--base` is the digest the text was read at | 1 on text that does not parse (nothing is written), on a `--base` that is no longer `spec.md`'s, or on a book with no spec |

Four heading levels: `#` the book, `##` a part, `###` a chapter, `####`
a section, each with an explicit `{#id}`, because a derived id changes
when a heading is reworded. The reserved part and generated-page ids
are in [front matter](book/FRONT-MATTER.md),
[appendices](book/APPENDICES.md), [back matter](book/BACK-MATTER.md)
and [the index](book/BOOK-INDEX.md).

`status`'s exit code is **not a gate**: it reads back a record of a
person's decision and refuses no write
([the book design notes](book/DESIGN-NOTES.md#-what-statuss-exit-code-is-and-is-not)).

`status --pipeline --json` holds the `spec status` and `unit status`
documents whole, as `spec` and `units` (`null` when the outline does not
parse), then the five `stops` and `current`, the first not yet done.
`assemble` is `blocked` until the outline is signed and every unit
accepted, then `ready`, `assembled` or `stale` by
`content/rendered/<book>/book.tex`'s age against each unit and its
acceptance record. `signoff_2` is always `unrecorded`, since no command
records it.

### 🧱 `chitragupta draft unit`

One unit's generation contract, and the record of its acceptance
([WRITE-A-BOOK.md](WRITE-A-BOOK.md)). A unit is usually a chapter. Reads
the outline `spec` owns; writes only
`content/specs/<book>/units/<id>.json`.

| Command | Does | Exit |
| --- | --- | --- |
| `contract <book> <unit-id> [--source CITEKEY]...` | the inputs one unit is generated from, and their digest | 1 on an unknown unit, a part/chapter, or a spec that does not parse |
| `accept <book> <unit-id> [--source CITEKEY]...` | record a generated unit, once the citation gate passes on it | 1 if the unit's own chapter is unsigned or misaligned, or its part changed since the outline was signed, the draft is missing or is a skeleton whose prose is not finished (stage `skeleton-planned`, `skeleton` or `expanding`), a `--source` has no parsed row in the ledger, or the gate refuses it |
| `accept-many <book> <unit-id>...` | `accept` for each unit named, on its own record and digest, keeping the sources already recorded with it. A unit that is refused is reported and left as it was while the others go on; a refusal for the ledger stops the rest | 1 when any unit was refused |
| `status <book>` | where every unit stands, and what its dossier says about the same prose; then any acceptance record whose unit has left the outline, deleting nothing | 1 while any unit is not accepted and current; orphaned records do not count |

`--source` is repeatable and part of the input digest, which covers the
inputs only, never the unit's prose. `accept` **invokes the citation
gate, it does not replace it**: nothing here is a second gate.
`accept-many` is a person's: the approval policy denies it to an agent,
which accepts one unit at a time.

`status --json` also gives `chapters`, each with a `state`: `accepted`
when every unit is, `stale` when any is, `unwritten` when every unit is,
`drafted` otherwise.

### 📇 `chitragupta draft registry`

Terminology, claims and cross-references over a book's **accepted**
units ([WRITE-A-BOOK.md](WRITE-A-BOOK.md)), written under
`content/specs/<book>/registries/`.

| Command | Does | Exit |
| --- | --- | --- |
| `build <book>` | rebuild `terms.md`, `symbols.md`, `claims.md`, `xrefs.md` from accepted units | 1 if the book has no readable outline |
| `build <book> --glossary PATH --notation PATH` | also write the book's Glossary (from the units' `scope.md` glossaries) and List of Symbols (from each unit's `math.md` `## Symbols` table) as LaTeX; either flag alone will do | 1, writing no page, if a glossary bullet cannot be printed, a symbol's glossary link or `see` pointer resolves to nothing, a symbol would print as code, a symbol row's meaning is undefined, or pandoc is missing |
| `build <book> --solutions PATH` | also write the book's back-matter Solutions page as LaTeX, one `\input` of each chapter's `<unit>.solutions.tex` ([SOLUTIONS.md](book/SOLUTIONS.md)); with no chapter's solutions to show, remove last run's page instead | 1, writing no page, if a solutions subsection cites |
| `build <book> --index PATH` | also write the index's term table, `index-terms.json`, from the glossaries and `content/specs/<book>/index.toml` | 1, writing no table, if `index.toml` is malformed or names a term, chapter or target that does not exist, or if two terms share an abbreviation that no `[see]` line points at one of them |
| `check <book>` | what the registries disagree on | **0 whatever it finds** |
| `excerpt <book> <unit-id>` | what one unit's generation should be told the rest of the book settled | 1 only if the book has no readable outline |
| `index <book> --idx PATH` | after the book's third `lualatex` pass: turn `book.idx` into `book.ind` through `upmendex`, and write `index.md` and `index.json` beside the other registries, each finding with the `index.toml` line that fixes it | 1, writing neither, on a stale build (a chapter rendered without, or against an older, term table), a `book.idx` older than the table or a sidecar, a missing `upmendex` or pandoc, or an `upmendex` failure |

**`check` is a review aid**: it reports a machine's reading of prose,
not a human's decision, and no flag makes it block
([the book design notes](book/DESIGN-NOTES.md#-why-registry-check-exits-0-when-the-two-status-commands-do-not)).
Every report names the units it skipped. Contradiction between claims is
**not** detected, only duplication, because a machine can decide that.

### 🏗 `chitragupta draft book`

What is built from a signed outline and its accepted units
([the assembly tutorial](book/ASSEMBLE.md)).

```bash
chitragupta draft book assemble content/drafts/<book> [--author NAME] [--no-pdf] [--style] [--verbatim]
chitragupta draft book status   content/drafts/<book>
```

`assemble` runs ten steps in order and writes under
`content/rendered/<book>/` and `content/specs/<book>/registries/`. It
writes no prose, edits no chapter, signs nothing and accepts nothing.
A step marked *stops* ends the run when it fails; the others report and
the run goes on.

| Step | Does | Rule |
| --- | --- | --- |
| 1 `units` | the outline is signed, every chapter is accepted and the book has an author (the outline's `- author:` line, or `--author` for this build only) | stops |
| 2 `registry` | `registry check`, every finding printed | reports |
| 3 `back_matter` | `registry build` with the glossary, symbols, index terms and solutions pages the outline has | stops |
| 4 `fragments` | each chapter as a fragment beside `book.tex`; a table, figure or equation id two chapters use stops the run, and so does a chapter that is no longer accepted once it is converted, whose fragment is then removed | stops |
| 5 `compose` | `book.tex` and `book.md` from the outline, and `preamble.tex` and `copyright.tex` copied from the outline's folder when it has them | stops |
| 6 `gate` | `draft gate` on `book.tex` | stops |
| 7 `pdf` | `lualatex`, `bibtexu` (not for a book that cites nothing), `lualatex` twice, then with an index `registry index` and one more pass; a citation that did not reach the bibliography stops the run | stops |
| 8 `split` | one PDF per chapter, appendix and preface under `pdf/`, cut from `book.pdf` by the pages its markers recorded | reports |
| 9 `formats` | each chapter's Markdown and Word under `formats/`, by the standalone render with the chapter's own reference list; a chapter whose inputs are those of the last assembly is left as it is. The inputs are its text, its figures and local images, its math mapping, the ledger rows of the sources it cites, and the size and time of `bibliography.bib` and the CSL style | reports |
| 10 `scans` | with `--style` and `--verbatim`, the style check and the verbatim scan on each chapter | reports |

A missing tool is said in a plain line: no `lualatex` or `bibtexu` skips
step 7 (and so step 8) and leaves `book.tex` built, `--no-pdf` skips
both on purpose, and no `pdfseparate` or `pdfunite` skips step 8. A
missing `pandoc` stops step 3 or 4. Each chapter's fragment gets its
label and its sections' ([ASSEMBLE.md](book/ASSEMBLE.md)), and a page
marker after its `\chapter`. A chapter drafted as `.tex` whose `\chapter`
spans lines, or that has no `\chapter`, gets no marker and no label of
its own, is reported, and has no PDF of its own.

| Exit | Meaning |
| --- | --- |
| `0` | Every step ran to the end; a *reports* step may still have reported |
| `1` | Step 1 blocked the run, a *stops* step failed, or the outline is missing or does not parse |
| `2` | Another assembly of this book is running |
| `130` | Stopped by Ctrl+C, SIGTERM or the webapp's Stop |

The approval policy asks an agent every time. After each step the run
writes `content/rendered/<book>/assemble-status.json`, whole: its
`state` is `running`, `done`, `blocked` (step 1), `failed` (a later
*stops* step) or `interrupted`, and its other fields hold each step, what
stopped the run and which Book stage fixes it, and every file built,
relative to that folder.

`status` prints that file and changes nothing. It exits 0 whatever the
run did; under `--json` its `assembly` is `null` when no assembly has
run.

### 🔭 `chitragupta draft tldr`

A one-paragraph summary per citekey. `write` never generates one: it
stores what a person or skill passes on stdin under
`content/tldr/<citekey>.json`, keyed to a fingerprint of the current
parsed text, and `show` reports it **stale** after a re-parse. With
none written, `show` falls back to the authors' own abstract from the
passage sidecar. [TLDR.md](TLDR.md) has the design and measurements.

```bash
echo "This paper proposes ..." | chitragupta draft tldr write smith2024
chitragupta draft tldr show smith2024
```

| Command | Does | Exit |
| --- | --- | --- |
| `write <citekey>` | store stdin as `<citekey>`'s summary | 1 if the citekey isn't in the ledger, has no parsed text yet, or stdin is empty |
| `show <citekey>` | print the best available summary, its `source`, and whether it's stale | 0; nothing recorded is not an error |

| `source` | Meaning |
| --- | --- |
| `human` | somebody wrote a TL;DR; `stale` reports it against the current parse |
| `abstract` | nobody did, so the authors' own abstract stands in; never stale |
| `none` | nobody did, and this paper has no abstract ("abstract not available") |
| `unknown` | nobody did, and there is no passage sidecar, so nothing can tell; a re-parse with `[parser].backend = "docling"` fixes it |

### ✍ `chitragupta draft style-notes`

What one example paper's prose does, in the drafting skill's own words,
per citekey. Like `tldr`, `write` stores stdin under
`content/style/citekeys/<citekey>.md` beside a fingerprint of the current
parsed text.

| Command | Does | Exit |
| --- | --- | --- |
| `write <citekey>` | store stdin as `<citekey>`'s note | 1 if the citekey is unsafe, not in the ledger, unparsed, the note is empty, or it copies an 8-word run of that paper |
| `show <citekey>` | print the note and its `state`: `fresh`, `stale` or `missing` | 0 |

### 🖼 `chitragupta draft figures`

One paper's figures: caption, page, the exact string to cite each by,
and the path to the crop, so a drafting session can look at a figure
while grounding a claim about it.

```bash
chitragupta draft figures smith2024
chitragupta draft figures --draft content/drafts/survey.md --section "2. Layers"
```

| Command | Does | Exit |
| --- | --- | --- |
| `<citekey>` | list that paper's figures | 1 if the citekey isn't in the ledger, or its figure index names an image outside `content/docling/` |
| `--draft DRAFT --section "<heading>"` | list the figures the section's kept evidence names in `figures (<heading>):` lines, across papers, and as `unmatched:` any cite no index record carries | 0, an unknown section included |

**Consider, never replicate.** Having a paper in your library grants no
right to reproduce its figures; the `cite` string is what belongs in a
draft.

`no figures recorded in its docling parse` means the paper has none.
`no figure index for <citekey> …` means the docling stage has not run
for it; run `chitragupta enrich --stages docling`, with
`[enrich].docling_images` on.
[CONFIG.md](CONFIG.md#-docling_images) says what the index excludes.

With `--json`, `<citekey>` also gives each figure's `before`: the
position, from 0, of the `draft paper` passage it comes before, or the
passage count when it comes after the last. The webapp's reader shows
the figure there.

### 📄 `chitragupta draft paper`

One synced paper's passages in reading order, as the webapp's paper
pane shows them, so a terminal can choose a passage to pick.

| Command | Does | Exit |
| --- | --- | --- |
| `<citekey>` | list that paper's passages | 1 if the citekey isn't in the ledger; 2 for a citekey that is not a safe name |
| `<citekey> --passage DIGEST [--context N]` | print the passage whose digest starts with `DIGEST` (8 to 64 hex digits) and `N` passages either side (default 0), in full, the matched one marked `*` | as above, and 2 when the paper was re-parsed and no longer holds that passage, or for a digest or `N` of the wrong shape |
| `<citekey> --page N` | print the passages of page `N` in full. Not with `--passage` | as above, and 2 when the paper has no passage on that page. A paper with no passages at all says why |
| `<citekey> --page N --at X,Y [--at X,Y …] [--words TEXT]` | print the one passage at those places on page `N` of the PDF, in points from the page's bottom-left corner. `TEXT` finds it when no passage was parsed at that place. The webapp asks this for text you select in a PDF | as above, and 2 for a place of the wrong shape, or `--at` without `--page`. No single passage there is an answer, exit 0 |

Each line holds the passage's index, its page and label, the first eight
digits of the SHA-256 of its text, and its opening words. The index and
the digits are what `draft dossier pick` names a passage by, and
`review provenance --line` prints the `--passage` command for each
citation it shows, or `--page` for one matched only to a whole page. A
whole page read from the PDF has no digest and says `not quotable`: only
a passage from a structural parse can be picked. A paper with no passages
prints the reason instead.

With `--passage`, `--json` adds `focus`, the matched passage's index in
the whole paper, and `first`, the index of the first passage printed.
With `--page` it adds `first` alone. `box` comes with `focus`: the
passage's left, top, right and bottom on its page, or null when the
parse recorded none. With `--at` it adds `selection`: `one`, `several`
or `none`, and the passages are empty unless it is `one`.

### ❓ `chitragupta draft query`

**Webapp twin:** [Query your papers in the webapp](web/QUERY.md).

What the corpus says about a subject, before there is a draft: ranked
papers with their best passages, and the queries you keep.

| Command | Does | Exit |
| --- | --- | --- |
| `run <text> [--k N]` | rank papers by keywords (BM25) and print up to three passages of each, numbered. `--k` counts papers (default 10) | 1 without a ledger; 2 for a `--k` below 1 |
| `run <text> --semantic` | rank by meaning with the embedding index, reranked when `[enrich].rerank` is on. Needs the `enrich` extra and the `embed` stage | 1 when either is missing: it never falls back to keywords |
| `run <text> --collection NAME` | search only that collection and the ones beneath it, with or without `--semantic`. A slug path or a display path, as `corpus ledger --collections` lists them | 2 when it names no collection, or several |
| `run <text> --prompt [--words N]` | also print the prompt that asks an agent for a summary of these passages, of at most `N` words: 50 to 600, 200 without it | 2 for an `N` outside that range, or `--words` without `--prompt` |
| `run <text> --save` | also keep the query and its results in `content/queries/`, and print its id | as `run` |
| `list [--find TEXT]` | the saved queries, newest first, with whether the corpus changed since | 0 |
| `show <id> [--copy]` | one saved query as it was saved; `--copy` prints it as plain text, each passage quoted and cited | 1 if it is gone or damaged; 2 for a string that is no id |
| `summary <id> [--words N]` | file a summary, read from standard input, with a saved query, and check it: over `N` words (200 without it), or a citekey its passages do not have, is reported and still kept | as `show` |
| `delete <id>` | delete one, its summary included. A damaged file can be deleted too | as `show` |
| `send <id> --draft D --heading H [--passages N…]` | print the lines that would go under that section's `queries:` and `picks:`. `N` are the numbers `show` prints; without them the query goes alone | 1 for a changed paper, or a heading that is absent or there twice; 2 for a passage that cannot be picked |
| `send … --apply` | write those lines to `outline.md` in one write. It only adds lines, and never the summary | as `send` |

A passage has the number and page the webapp's reader and `draft dossier
pick` give it. A paper parsed without passages shows windows of its text
instead, with `p.?`: those cannot be sent.

An agent may run the reading forms. `--save`, `summary`, `delete` and
`send --apply` ask you every time.

### 🪄 `chitragupta draft actions`

**Webapp twin:** [Rewriting words you
select](web/DRAFT-ITERATION.md#-rewriting-words-you-select).

The named instructions you run on selected text. Three are built in:
`tighten`, `clarify` and `ground` (shown as "Add citation"; its earlier
name, "Ground it", still works). The rest are yours. The command keeps the
instructions; the webapp's bar and the `section-feedback` skill use them.

| Command | Does | Exit |
| --- | --- | --- |
| `list` | print each action with its instruction: the built-in ones, then yours | 0 |
| `save <name> --instruction "TEXT"` | save an action, or change the one of that name, built-in ones included. Case and extra spaces in a name do not count | 2 for a name over 24 characters or on two lines, the name `own`, an instruction over 500 characters, a control or invisible character, or a 21st saved action |
| `delete <name>` | delete one of yours, or give a built-in one its first wording back | 1 when no saved or changed action has that name |

```bash
chitragupta draft actions save "Lead with the result" --instruction "Put the finding first."
```

They belong to the project and are kept in
`content/style/actions.json`, which holds only what differs from the
built-in ones. Each command exits 1 when
that file is damaged or a later version wrote it, and changes nothing.
Changing `ground` changes its wording, never what it may cite.

An agent may run `list`. `save` and `delete` ask you every time. In the
webapp your click is the confirmation.

**`--json`**: the shared envelope plus `actions`, the whole list after the
change. Each has `id`, `label`, `instruction`, `built_in` and `changed`,
which is true for a built-in action whose wording you replaced.

### 🧭 `chitragupta draft preferences`

**Webapp twin:** [the question above the Style
cards](web/DRAFT-ITERATION.md#style).

The style preferences learnt from your own choices. When you dismiss the
same `draft style` finding, or apply the same fix, at least 5 times across
at least 2 drafts, it is proposed. None applies until you accept it, and
one you accept covers every draft of the project.

| Command | Does | Exit |
| --- | --- | --- |
| `list` | print the proposals, then the preferences in force, each with its id | 0 |
| `accept <id>` | Yes: put a proposal in force | 1 when there is no such proposal |
| `decline <id>` | Not now: hide a proposal until 5 more such choices are made | 1 when there is no such proposal |
| `remove <id>` | take back a preference. The same choices do not propose it again until 5 more are made | 1 when there is no such preference |

```text
$ chitragupta draft preferences list
Proposals
pc49fcfa  You fixed “make a decision” → “decide” 5 times in 2 drafts. Tell the skills to write “decide”?

Preferences
p7adf710  Not reported: “very”
```

There are two kinds:

- **From dismissals:** the word is no longer reported by that rule, in
  `draft style`, the Style cards, the review agenda or the book's style
  step. The report says how many findings it left out. Where no one word
  accounts for the dismissals, the whole rule is proposed.
- **From fixes:** the skills are told which words to write or leave out
  before they draft or revise, and so is the agent that rewrites selected
  words in the webapp.

**What is counted.** Dismissals and fixes, in the terminal or the webapp,
that a person made, in drafts that still exist. One an agent made is
recorded as the agent's and never counted, and `draft style fix` and
`dismiss` say so. A choice whose words are longer than 200 characters is not
counted either. Dismissing a word and fixing it cancel each other out. Each
draft's choices are in its dossier's `style-dismissed.md` and
`style-fixed.md` ([DOSSIER.md](DOSSIER.md)), and are counted again at each
run.

**The writing standards still win.** Only a rule that leaves the decision
to a person can be silenced, and never one about evidence, a citation or
how a number is reported
([WRITING-STANDARDS.md](WRITING-STANDARDS.md#-9-what-is-checked-mechanically-and-what-is-not)).

The preferences are in `content/style/preferences.json`, which these
commands write; do not edit it by hand. When it is damaged, or a later
version wrote it, each command exits 1 and changes nothing. A silence in it
for a rule that cannot be silenced has no effect, and `list` says so.

An agent may run `list`. `accept`, `decline` and `remove` ask you every
time. In the webapp your click is the confirmation.

**`--json`**: the shared envelope plus `proposals` and `preferences`. A
proposal has the sentences shown for it (`says`, `asks`, `done`), its
`places`, and `count`, which is the choices less the opposite ones and so
can be lower than the number of places. A preference has `applies`, which
is false for one with no effect.

### 🪪 `chitragupta profile card`

Reader cards: who a draft is written for, and what that reader already knows
([PROFILES.md](PROFILES.md)). Six samples ship with the package and are
read-only. Your own live in `content/profiles/readers/cards/<name>.md`, one
file each, and a card of yours hides a sample of the same name. A name is
lower-case letters, digits and single hyphens, at most 40 characters. No card
is called `draft-reader`, which stands for the reader a draft's own `scope.md`
describes, or has a name Windows keeps for itself, such as `con` or `aux`.

| Command | Does | Exit |
| --- | --- | --- |
| `list` | every card, the samples and yours, with its reader and its problems; a note names each file whose name no card can have | 0 |
| `show <name>` | the card's text | 1 when there is no such card |
| `check <name>` | each problem in the card, with its line | 1 when there is one |
| `copy <name> <new-name>` | copy a card, a sample too, under a name no card has | 1 when the name is taken |
| `delete <name>` | delete one of your cards | 2 for a sample |

```text
$ chitragupta profile card copy ece-me my-ece-me
Copied to my-ece-me: /home/you/thesis/content/profiles/readers/cards/my-ece-me.md
$ chitragupta profile card check my-ece-me
The card my-ece-me has no problems.
```

`copy` and `delete` are a person's to run: an agent is asked
first, every time. A write goes to a real file inside `content/` and never
through a symlink. A card with problems can still be listed, shown and
mended, but nothing uses it until `check` passes. The `reader-card-writer`
skill writes one from your description.

### 🖋 `chitragupta profile author`

Author profiles: named ways of writing, each a choice of techniques from the
catalogue ([AUTHOR-PROFILES.md](AUTHOR-PROFILES.md)). Five samples ship with the
package and are read-only. Your own live in
`content/profiles/writing/<name>.toml`, and one of yours hides a sample of the
same name. Names follow the rule for reader cards, and none is called
`techniques`.

| Command | Does | Exit |
| --- | --- | --- |
| `list` | every profile, with its idea, the genres it suits and its problems | 0 |
| `show <name>` | the profile's text | 1 when there is no such profile |
| `check <name>` | each problem, with the key or id it is about | 1 when there is one |
| `card <name> --genre <genre>` | what the profile asks for in one genre, as a drafting agent reads it | 2 when it does not suit the genre, or has a problem |
| `copy <name> <new-name>` | copy a profile, a sample too, under a name no profile has | 1 when the name is taken |
| `delete <name>` | delete one of your profiles | 2 for a sample |

`copy` and `delete` are a person's to run: an agent is asked first, every time.
A card is printed and never stored.

| Option | Default | Meaning |
| --- | --- | --- |
| `--genre GENRE` | required | `survey`, `thesis-chapter`, `textbook-chapter`, `tutorial` or `deep-research` |
| `--json` | off | Machine-readable output |

### 🧰 `chitragupta profile technique`

The catalogue that a profile chooses from.

| Command | Does |
| --- | --- |
| `list` | the id and name of each technique and shape that a profile can choose |
| `show <id>` | one technique, shape or mistake in full, with its check and the genres that demand or forbid it |

| Option | Default | Meaning |
| --- | --- | --- |
| `--family FAMILY` | every one | One family, such as `WE`; `X` is your own techniques |
| `--genre GENRE` | every one | Leave out what this genre forbids |
| `--json` | off | Machine-readable output |

### 🔀 `chitragupta draft diff`

What changed in a draft since a snapshot of it. The output is a review
copy: never gated, never a deliverable, never a source.
[DRAFT-ITERATION.md](DRAFT-ITERATION.md#-reviewing-a-revision) has how
to use it.

```bash
chitragupta draft diff content/drafts/survey.md --against "sent to supervisor" --format pdf
```

| Flag | Default | What it does |
| --- | --- | --- |
| `--against REF` | the latest snapshot | A snapshot number (`2`, `002`), a snapshot label, its directory name (`002-sent-to-supervisor`), or a path. A path wins when it exists as a file; a file with no `figures/` beside it leaves the figures uncompared. In an agent's webapp session the file must be one of the bound draft's own ([APPROVAL-MODEL.md](APPROVAL-MODEL.md#the-scope-guard-inside-the-core)) |
| `--format md\|pdf` | `md` | `md` writes the change report; `pdf` also writes a redline, built with latexdiff from both versions rendered with their citations deferred |

A section starts at a `##` (or deeper) heading or one underlined with
`---` in Markdown, and at a `\chapter`, `\section` or `\subsection` in
LaTeX. The report lists sections added, removed, moved or changed (each with
the `revisions.md` entries naming it), citekeys added and dropped,
figures changed, and any changed section no log entry explains. A
changed References section is listed as `regenerated`; text after the
reference list, such as an appendix under a `#` heading, is compared as
prose, so a change there lists the section as changed. Prose is compared
word by word, so re-wrapping is no change; a line in a code block or a
verbatim environment is compared whole, so re-indenting it is one (trailing
spaces are not). It is written to
`content/review/<topic>/<stem>.diff.{md,json}` before any PDF work;
`pdf` adds `<stem>.diff.tex` and `<stem>.diff.pdf`. A baseline citation
that is no longer citable becomes `(citation withdrawn)` in the
redline.

Exits `0` when the report is written, `No changes.` included (no PDF
then, and an older redline is removed). Exits `1` with:

- no snapshot yet, an unknown `--against`, a `.md` draft against a
  `.tex` baseline, or a draft outside `content/drafts/`;
- no ledger, when either version cites a key;
- `--format pdf` without latexdiff, LuaLaTeX or bibtexu, a side the gate
  refuses, or a redline that does not compile after one retry. The
  report is already written.

### 🔢 `chitragupta draft tokens`

What each Claude Code, Codex or OpenCode session spent, and on which
draft. `mark` is a skill's last step; `show` is what you run.

```bash
chitragupta draft tokens show                        # per draft, the default
chitragupta draft tokens show --draft content/drafts/survey.md --by skill
chitragupta draft tokens mark content/drafts/survey.md --skill draft-reviser
```

| Command | Does | Exit |
| --- | --- | --- |
| `mark <draft> [--skill NAME]` | append the running total of the session that runs it to `content/tokens.jsonl`, naming the draft and the skill | **0** whether or not a line was written; 1 for a draft that does not exist, or one outside the webapp agent's bound draft |
| `show [--draft DRAFT] [--by draft\|skill\|harness\|session]` | read the log back, grouped by `--by` (default `draft`); `--draft` keeps only what was spent on that draft, named as the log names it or as a path | **always 0**; an empty or missing log prints `No token usage recorded.` |

`mark` finds its session from the environment, innermost harness first:
`CODEX_THREAD_ID`, then `OPENCODE=1`, then `CLAUDE_CODE_SESSION_ID`.
It reads the total from the harness's own log, so a model cannot type a
wrong number. Outside any session, or when that log cannot be read, it
writes no line and prints a note saying why. Run inside one Claude Code
subagent, one Codex subagent thread or one OpenCode child session, it
also records that subagent's own total (below), under the session that
launched it. It also records the end of
the run for `review authorship`, and keeps a snapshot of what it wrote
([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-reviewing-a-revision)). Each
harness's end-of-turn hook writes a `checkpoint` line the same way
([HARNESS.md](HARNESS.md#-the-end-of-turn-token-hook)).

A skill's first command, inside a harness session, writes a `start`
line the same way: `dossier init`, `dossier mark-revision`,
`book assemble` (naming the book's `book.tex`), and `dossier stage` when
it saves the author's skeleton or resumes an expansion with
`dossier stage <draft> expanding`. A start that repeats the caller's open
one, for the same draft with no mark in between, is not written. A start
line that cannot be read or written is a note, never a failure of the
command.

In the webapp's agent pane these commands write no `start` line, because
the webapp writes one itself as each turn begins, before the agent gets
the prompt. It names the draft bound then, or none, so a turn on a draft
is not charged for earlier turns that had no draft. A turn on the draft
the previous turn marked writes none: what a background subagent spent
between the two stays with that draft. When a start line fails, the
webapp logs a warning and still sends the prompt.

**The log.** `content/tokens.jsonl` is append-only, one JSON object per
line, each written by a single append so two sessions never interleave:

```json
{"v":1,"ts":"2026-12-11T14:05:17Z","kind":"mark","harness":"claude-code","session":"b8ee2fd3-…","model":"claude-sonnet-5-5","effort":"high","draft":"dt-overview/staleness-chapter.md","skill":"draft-reviser","usage":{"fresh":14,"cache_read":206715,"cache_write":32557,"output":1635,"reasoning":null,"cost_usd":null}}
```

| Field | Holds |
| --- | --- |
| `kind` | `mark` (a skill ran `mark`, or the webapp marked an agent-pane turn, with `skill` null), `start` (a skill started a run on `draft`, or the webapp started an agent-pane turn, with `skill` null) or `checkpoint` (an end-of-turn hook); a checkpoint's `draft` and `skill` are null |
| `harness` | `claude-code`, `codex` or `opencode` |
| `effort` | the effort level the harness logged for the session's last main-agent reply (OpenCode's `variant`), else null |
| `draft` | the draft's path relative to the drafts folder, or its project-relative path for a file outside it (book-assembler's `content/rendered/<book>/book.tex`); null on a checkpoint, and on the `start` of a webapp turn with no draft bound |
| `usage` | the session's **running total** so far, subagents included: `fresh` (uncached input), `cache_read`, `cache_write`, `output`, and `reasoning` and `cost_usd` where the harness reports them, else null. Only OpenCode reports `cost_usd` |
| `agent` | on a `mark` or `start`, the subagent (Claude Code), subagent thread (Codex) or child session (OpenCode) running the command, else null: the line is the whole session's. A line written before this field existed has none, and is the whole session's too |
| `own` | that subagent's running total, its own nested subagents included, in `usage`'s fields; null when `agent` is |
| `subagents` | true when `usage` holds every subagent's spend; false on a Codex line that could not count them all (below). A Codex line written before this field existed is read as false, any other as true |

It never holds prompt or response text. It sits outside every dossier,
so a rollback never rewinds it; `dossier export` and `restore` carry the
lines that name the exported drafts. `show` skips, and counts, a line it
cannot read: a torn write, a `model`, `draft`, `skill` or `agent` that
is neither text nor null, or an `own` that is not a total. `restore`
refuses the whole archive over a `model`, `draft`, `skill` or `agent`
that is neither.

**How `show` attributes a session.** It walks each session's running
totals in time order. Input is `fresh + cache_read + cache_write`;
total is input plus output.

When in doubt, `show` counts rather than drops: a figure may include
work that was not the draft's, but never leaves out a subagent the
skill launched.

- **A mark** takes what the session spent since the session began, its
  previous mark, or a `start` line, whichever came last.
- **A `start` line** leaves what came before it to no draft: it is
  `unattributed`, session work not tied to a draft. Its own `draft`, named
  or null, makes no difference.
- **A mark by the main agent is the whole session's**, so every subagent
  a skill launches (deep-research's interviewers and writers,
  survey-writer's retrieval subagents) counts toward its draft for the
  time between its start line and its mark.
- **A mark from inside one subagent** takes only what that subagent
  added since its own previous line, or since it began, with every
  subagent it launched in turn, at any depth. The same amount comes out
  of the session's other figures, latest first, so nothing is counted
  twice and the `all` row stays the session's total.
- **A launched subagent with its own mark** is charged to the draft it
  marked: if that is the launcher's draft, the draft gets it once; if it
  is another draft, that draft gets it and the launcher's figure does
  not.
- **A mark whose caller is unclear** is the whole session's, so it can
  only overstate: no subagent is running a command that names the
  draft, two unrelated ones are, a subagent's record of who launched it
  cannot be read, or its transcript changed while it was read.
- **After the session's last mark**, its draft keeps what the session
  spent up to the next end-of-turn checkpoint; anything later is
  `unattributed`. An earlier mark has no such tail: when the session marks a
  draft again, the same one or another, the closing reply after the
  earlier mark goes to no draft, or to the later mark's draft if no
  `start` line came between.
  A session that never marked is `unattributed`.

A `*` after a total means it includes what the same session did before
the run started: a mark with no start line or earlier mark before it in
its session. A log written before start lines existed has a `*` on the
first mark of every session; the text and the webapp say so under the
table. The first turn of a new webapp conversation can have a `*` too: it
gets no `start` line when the session has no name or no log yet as it
begins. Its figure is right all the same, since nothing came before it.

**A subagent still running at its launcher's mark.** What it spent up
to the mark is in the figure. After a main agent's mark, the draft keeps
its spend up to the end of that turn, as above; later spend goes to the
session's next mark or `unattributed`. After a subagent's mark, it goes
to that subagent's next mark if it marks the draft again, and otherwise
to `unattributed`. One subagent starts a survey at 10
tokens, spends 40 and launches a helper that spends 25, then marks:
the draft gets 65. The helper spends 15 more and the main agent's turn
ends. The draft still shows `≥ 65` and those 15 are `unattributed`; if
the subagent marks the draft again, they move to it, and it shows
`≥ 80`.

**By harness.** Claude Code: as above, read from the session's
transcript and each subagent's own, which name their launcher. OpenCode:
the figure is the session's whole tree, child sessions included; a mark
from one child counts that child's subtree. The child case was tried on
a test database, not a live OpenCode run. Codex: each subagent thread
has its own log, and its launcher's total leaves it out. The figure adds
the root thread and every thread whose log names that root as its
session; a mark from one subagent thread counts that thread's subtree.
This was checked against the logs of a local model, not a signed-in run.

A `†` after a total (`subagents_unknown` in the JSON) means the row has a
mark from a Codex session whose subagent threads were not all counted:
the line is older than the `subagents` field, the log is too old to name
its session, the root thread's log is gone, or a subagent thread's log is
missing, damaged or could not be read. What they spent may be missing, and the
text and the webapp say so under the table.

**An existing log's figures can go down.** Earlier releases gave a
session's last draft everything the session spent after its mark. Take
one session that marked `survey.md` at 1,000,000 tokens, ended that turn
at 1,040,000, and spent two more hours on other work, to 3,000,000.
Earlier, `survey.md` was charged 3,000,000. Now it is charged 1,040,000,
with a `*`, and 1,960,000 is `unattributed`. The `all` row is the same.
A Codex figure can go up instead: earlier releases logged a subagent
thread under its own id, so the next mark of a Codex session that spans
the upgrade can charge its earlier subagents a second time.

A `≥` before a total is a lower bound: no hook closed the session after
its last mark, or the row holds a subagent's figure, which stops at its
mark, so a call or two are missing. A `start` line right after the last
mark drops the `≥` if nothing was spent between the two. In the JSON,
`irregular` marks a session whose running total went down between two of
its lines; that step counts as 0. `--by session` lists the sessions
newest first, every other grouping the largest total first.
Nothing shows money; `cost_usd` stays in the log.

### 📦 `chitragupta draft carry`

Copy or move a section, or a run of whole blocks, from one Markdown
draft into another, with each citekey's evidence block, its figure and
image files, `math.md` rows, glossary terms and outline entry. A dry run
unless `--apply`. [CARRY-TEXT.md](CARRY-TEXT.md) has what travels, file
by file, each choice and refusal, and a worked report.

```bash
chitragupta draft carry content/drafts/dt-overview/survey.md \
    content/drafts/dt-overview/staleness-chapter.md \
    --section "2. Keeping the twin true" --after "3.2 Definitions"
chitragupta draft carry <source> <target> --blocks 20-43 --end --apply
```

| Flag | Default | What it does |
| --- | --- | --- |
| `--section HEADING` | -- | The section under this heading, with its subsections, named as the draft writes it, with or without a trailing `{#id}` (a leading `#` run is ignored when no heading is titled with it). One of `--section` and `--blocks` is required |
| `--blocks A-B` | -- | Lines A to B of the source, widened outwards to whole blocks |
| `--after HEADING` | -- | After this section of the target, its subsections included |
| `--before HEADING` | -- | Before this heading of the target |
| `--end` | on, when neither of the two above is given | At the end of the target. At most one of `--after`, `--before` and `--end` |
| `--move` | off | Also take the text out of the source, prune its orphaned evidence blocks and `math.md` rows, and drop its `outline.md` entry |
| `--add-to-spec` | off | When the target is a book chapter the outline describes by section, also declare the sections the carry brings that the outline lacks. The chapter's approval then no longer holds (the carry never signs), and Undo restores the outline |
| `--apply` | off | Carry it: refuse if anything the plan read has changed, snapshot each draft written (`carry-before-*`), write, and leave the record in the target's `carries/`. Only the webapp's Undo rolls it back |
| `--on-clash rename\|reuse\|omit` | `rename` | A figure or image file the target already holds with other bytes |
| `--on-ref bring\|cut\|leave` | `bring` | A figure, table or equation the selection cites from outside it |
| `--on-left-ref keep\|cut\|refuse` | `keep` | On a move, a selected block text staying in the source still cites |
| `--on-duplicate-figure drop\|keep` | `drop` | A selected figure the target already shows |
| `--on-math-conflict target\|skip` | `target` | A span the target's `math.md` maps differently |
| `--ref BLOCK=ANSWER` | -- | One brought block's own `--on-ref` answer, the block named as the report's choices name it, for example `--ref "table strategies=leave"`. Repeatable. A block the selection does not cite from outside it, or two answers for one block, exits 2 |

The approval model lets an agent run the dry run and asks a person
every time for `--apply`: a carry writes two drafts and an agent's grant
names one.

| Situation | Exit |
| --- | --- |
| Planned (dry run) or carried | 0 |
| A refusal, with nothing written ([CARRY-TEXT.md](CARRY-TEXT.md#-when-a-carry-is-refused) lists them all) | 1 |
| Bad usage | 2 |
| Carried, but files still to be placed; the next carry, Undo or rollback on these drafts, or the next webapp start, places them. A `[warning]` line on stderr names them | 3 |

The `--json` payload carries the report, plus `text` (the carried text
as it lands), `writes`, `choices`, and for a draft that belongs to a book
a `books` list. `expect` and `plan_digest` fingerprint what the plan
read and would write; the webapp sends them back on apply, to refuse a
carry that changed. `unplaced` lists each file a carry committed but
could not yet place, `overwritten` each file it placed over an edit made
after its commit (also a `[warning]` on stderr), and `unfinished`, on a
dry run, the carries and Undos left unfinished on either draft.

### 🗓 `chitragupta review activity`

One row per draft: last change, workflow step, gate, open agenda items, and
each filed review report, marked stale when the draft changed since, or for a
`reader` report its card or an earlier chapter. Not an aid: it files nothing
and takes no lock.
[REVIEW.md](REVIEW.md#-activity-across-every-draft-review-activity) says what
each column means.

| Flag | Default | What it does |
| --- | --- | --- |
| `--since YYYY-MM-DD` | -- | Only drafts changed on or after that day |
| `--draft NAME` | -- | Only drafts whose dossier path contains this |
| `--stale` | off | Only drafts with a stale review report |
| `--limit N` | 50 | At most this many rows, newest change first; `total` in `--json` counts every row that matched |

### 📋 `chitragupta review results`

What every check of one draft last found: one sentence for each filed
report, with its age. Not an aid: it reads the reports on file, runs
nothing and files nothing. The webapp's Checks and Figures pages show the
same sentences.

```text
$ chitragupta review results content/drafts/dt-overview/survey.md
Checks of content/drafts/dt-overview/survey.md, from the reports on disk. Nothing was run.

  provenance: 20 citations checked. (filed 2026-12-27)
  uncited: 8 of 23 sentences cite nothing. (filed 2026-12-27, older than the draft)
  ...
  authorship: Not run yet.

Each report is evidence for you to weigh, never a verdict.
```

| Flag | Default | What it does |
| --- | --- | --- |
| `--aid AID` | -- | Also list this check's findings, each with its line, section and citekey. A check this draft does not have exits 2, naming those it has |

It lists `provenance`, `support`, `quotation`, `coverage`, `verbatim`,
`uncited`, `synthesis`, `authorship` and `reader`. It adds `figure` for a
draft with figures, `digest` in a digest, and `union` for a book's
assembled `book.tex` or `book.md`. A report that none of these made is listed under
"Also filed". The agenda is not in the list, since it merges the others.

Each sentence counts what the report holds and says what it did not look
at. A report an older release filed, or one that is damaged, says so in
place of a count. Under `--json`, `slow` marks a check that takes long,
`needs` says why one cannot run as it is, such as a coverage check with no
search recorded, and `chosen` says that the report was filed with options a
run with the defaults would not repeat. `files` leaves out a PDF or LaTeX
render older than its report.

`reader` counts each card's findings as they stand now: one whose words
left the draft is not counted, and one that is dismissed, or whose term
its reader knows, counts as settled and is not listed. One that names a
paper the ledger does not hold is not shown, and the sentence says how
many. The date is when its oldest part was read, `read` under `--json`,
beside `modified`, the file's own time. It is stale when any part is.

### 🔖 `chitragupta review sources`

Every citation's Source card, read from the filed `provenance` and
`support` reports and the agenda's acceptance record: the cards the
webapp's Edit and Read views draw beside each cited sentence. Not an aid: it
runs no aid and files nothing. With no provenance report filed it says
`provenance report: missing` and every card's `state` is `unchecked`.
[REVIEW.md](REVIEW.md#-the-evidence-beside-each-sentence-review-sources)
says what a card holds and what each state means.

```bash
chitragupta review sources content/drafts/survey.md
```

Under `--json`, `provenance_report` and `support_report` are `missing`,
`current` or `stale`, and `recheck_running` and `support_running` are
always `false`: only the webapp knows whether it is running one.

`sentences` lists each citing sentence once, in document order, whatever
the report's state: its `span`, and its `citekeys`, each with `card`, the
`key` of its card, and `places`, where the sentence writes it. A place is
a `line`, counted from 1, and `from_col` to `to_col`, counted from 0 in
characters, with `to_col` just past the end. A Markdown place includes
the `@`; a LaTeX one is the bare key. `card` and the places let a tool
open the evidence from the citekey, as the webapp does. A key in
backticks or in the reference list has no place.

### 🧭 `chitragupta review candidates`

Each section's Coverage card, read from the filed `coverage` report, the
draft's current citations and its dossier's `rejected.md`: the cards the
webapp's Edit and Read views draw beside each `##` heading. Not an aid:
it runs no search and files nothing, so it answers at once even where
`review coverage` takes half a minute. With no coverage report filed it
prints no cards and says `coverage report: missing`.

```bash
chitragupta review candidates content/drafts/survey.md
```

Each recorded query is placed at one section: the heading
`draft retrieve search --section` logged for it, else the `outline.md`
section declaring it, else a heading equal to it (section numbers set
aside), else the section whose text it fits best by BM25 when that
score beats the runner-up by 1.2 times. A query that fits none goes to
a **Whole draft** card. A paper the draft cites anywhere, or that
`rejected.md` names in any form (backticked, `@key`, or bare when the
ledger holds the key), is never "to judge".

The report is `stale` when the ledger changed after it was filed, a
recorded query is not in it, or it does not say which query found each
candidate.

### 🗺 `chitragupta review agenda`

One ranked, deduplicated worklist merged across the other nine aids'
`.json`, `chitragupta.draft style --json`'s prose findings, and the
dossier's drift report. In its bare form it **reads, never runs, an
aid**: an aid's `.json` that does not exist yet is named as absent in the
header. Each item carries a `class`, a section anchor, and whether it is
`unattended` (safe for an automated pass) or surfaced for a person.
[AGENDA.md](AGENDA.md) walks through an agenda file section by section,
its JSON sibling included, and [AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md)
has the item classes.

| Flag | Default | What it does |
| --- | --- | --- |
| `--accept ID` | unset | Record this item id as considered and accepted, keeping it off the worklist while the finding's identity is unchanged: an edit to the span raises a new id. Repeatable. Only `claim-support`, `reader-correction`, `reader-wording`, `uncited-claim`, `unsupported-claim` and `verbatim-run` may be accepted; every other class exits 2. Files only the `.md` and `.json`, and removes the agenda's earlier `.tex` and `.pdf`, with a note: the bare run renders them again |
| `--unaccept ID` | unset | Remove this id from the acceptance record, so the agenda raises the item again. Repeatable. An id neither the record nor this run's `--accept` holds exits 2, and nothing is written, `--accept` included. Files as `--accept` does |
| `--baseline PATH` | unset | Re-run eight of the nine aids, all but `reader`, at `--formats md`, rebuild, and report `resolved`/`persisting`/`new`/`accepted` against the agenda `.json` at `PATH`, with the objective count before and after. **The one mode that runs another aid**, so it costs seconds rather than milliseconds. With no ledger it exits 1 having changed nothing; a bad baseline exits 2 |

```bash
chitragupta review agenda content/drafts/survey.md --formats md
chitragupta review agenda content/drafts/survey.md --accept 3f2a91c40b7e
chitragupta review agenda content/drafts/survey.md \
    --baseline content/review/survey.agenda.json --json
```

`--accept` stores identities only, in
`content/review/<topic>/<stem>.accepted.json`. Under `--json` the
worklist adds `accepted_now` and `unaccepted_now`, one string per id, as
text mode words it.

### 📐 `chitragupta review figure`

What a draft's TikZ figures' own geometry says about them. It reads
the same geometry as [`figure check`](#-chitragupta-figure-check) over
every figure the draft references, and keeps its own report.
[figure-checks/README.md](figure-checks/README.md) has the rules and
how to read a report. Without `tikz.sty` it still runs the static
checks and says the geometry was skipped; a figure that does not
compile is a finding on that figure.

#### 📏 It measures; it never places

**Nothing here computes where a node should go.** TikZ does the layout,
and this reads back the boxes TikZ decided. Fix a finding by changing
what you asked TikZ for (a `sibling distance`, a `row sep`), not by
nudging a coordinate until the number moves; when a finding and your
own eyes disagree, the eyes win ([TIKZ-STYLE.md](TIKZ-STYLE.md)). A
picture that names no nodes reports `nothing-measurable` rather than a
clean result, so name the nodes you draw. The edge list is recovered
from the source; confirming it against the prose is the author's job.

### 📊 `chitragupta review coverage`

How much of what retrieval surfaced made it into a draft's citations.
The report records its queries, since a coverage figure means nothing
without knowing 62% *of what*.

| Flag | Default | What it does |
| --- | --- | --- |
| `--query QUERY` | the recorded queries | A retrieval query to check coverage against. Repeatable. Without one, the distinct queries the draft's `retrieval.md` recorded; a draft with none is refused, since coverage never makes one up |
| `--k K` | `5` | Top-k results per query. Below 1 is refused with exit 2, since it would rank nothing or a truncated list |
| `--section HEADING` | -- | Print a section's Coverage card from the filed report: its uncited candidates (rank, citekey, the query that found it) and what `rejected.md` already turned down there. Two sections with the same heading are all printed |
| `--reject CITEKEY` | -- | Record in the dossier's `rejected.md` that this candidate was considered and left out. The draft is not changed. If `rejected.md` changes while the command runs (an edit saved by hand), nothing is written and the command exits 1, naming the file: run it again |
| `--reason TEXT` | none | With `--reject`: why. Given for a key only the cards rejected, it replaces that row's reason |
| `--unreject CITEKEY` | -- | Remove the `rejected.md` row `--reject` wrote for this key. A row written by hand is left alone. A file changed while it runs is refused, as for `--reject` |

```bash
chitragupta review coverage content/drafts/survey.md \
    --query "digital twin composability" --query "runtime verification"
```

`--section`, `--reject` and `--unreject` run no search. They read the
filed `<stem>.coverage.json` and refuse when there is none, or when it
does not say which query found each candidate: run `review coverage
<draft> --write` first. An agent is asked about every `--reject` and
`--unreject`. A rejection row ends with a `<!-- coverage-card YYYY-MM-DD
-->` marker, which is how `--unreject` finds it.

With `[retrieval].spelling_correction` on, both reports list what each
corrected query had added, under `corrections`.

### 📖 `chitragupta review provenance`

Reports what in each cited source supports the claim citing it, quoting
a real passage, worst match first
([CITATION-PROVENANCE.md](CITATION-PROVENANCE.md)).

| Flag | Default | What it does |
| --- | --- | --- |
| `--line N` | unset | After the run, also print the [Source card](#-chitragupta-review-sources) of each citation in the paragraph (block) that holds line `N`, each with the `draft paper` command that shows its source. `no citation on line N` when it cites nothing |
| `--recheck` | off | Score the sentences the filed report has no finding for, and any whose filed passage the paper no longer holds, reuse the rest, and file the report again in the formats it already has (`--formats` is not read). The webapp runs it after each save |

A card's `check` state is a rank, not a cutoff: the `[review]
check_count` lowest entailment scores among the draft's well-worded
citations. A support score that does not say which passage it scored has
`passage_known` false and is left out of that rank.

### 🔬 `chitragupta review support`

Does the cited source entail the claim citing it? Scored with an NLI
entailment model rather than [`provenance`](#-chitragupta-review-provenance)'s
lexical overlap, and ranked rather than banded. Needs the `enrich`
extra; without it, it prints a notice on stderr and still exits 0.

`scored` counts findings; `unscoreable` counts citekeys with no passage
to score against, either because no passage has readable text or because
every readable one is a section heading, which asserts nothing.

### 🧾 `chitragupta review union`

Does an assembled book still carry every citekey its accepted units
stand on? The one aid that reads a **book**: its argument is the
assembled document, e.g. `content/rendered/<book>/book.tex`. A *dropped*
finding is an accepted unit the assembly never includes; an *appeared*
finding is a citekey in an included file no unit owns. It refuses a path
in no book and a path that is one of the book's own units.

```bash
chitragupta review union content/rendered/twins/book.tex
```

**Read `appeared_determinable` before trusting an empty `appeared`**:
while any unit is unwritten, unaccepted or edited since acceptance, that
direction is withheld and the field is `false`. `includes_unresolved`
lists includes that could not be opened, so a report with entries there
covers less than it appears to.

### 🖋 `chitragupta review authorship`

Who wrote the words, displayed equations, code blocks and figures of a
draft: one row for each person, one for all agents. A person reads it,
and no agenda, baseline or loop acts on it. It reads the record in the
dossier's `authorship/` folder and writes nothing there. A change is an
agent's only when its run's start and end were both recorded; every
other change, unknown origin included, counts as the person's until its
author is [declared](#-declaring-an-author). Citekeys, comments and
inline code are not counted; mathematics between `$` signs is one word.
[AUTHORSHIP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTHORSHIP.md)
has the rules.

```text
$ chitragupta review authorship content/drafts/dt-overview/survey.md
Authorship for content/drafts/dt-overview/survey.md
author   words  equations  code  figures  written  kept  share
person     734          0     0        0      734   734    98%
agents      16          0     1        0       17    17     2%
Units written and kept, not contribution: a word, a displayed equation, ...
```

Each person who set `[author].id` has a row, yours first; words recorded
with no name set are in a row named `person`. `written` is how many
units each ever wrote, `kept` how many are in the draft now, and `share`
is `kept` over every unit in the draft. While an agent run is open, a
note says that what changed since it started counts as the person's
until it ends. Declared units count in their author's row, and one line
under the table says how many there are: `Declared, not recorded: 40 of
ben's units, 1200 of agents'.` `tint` in the JSON is what the webapp's
Read view colours.
A journal written by a newer version, or a damaged one, exits 1.

It replaced `review retention`, whose filed `<stem>.retention.*` reports
stay where they are.

### 🪪 `chitragupta review reader`

What an agent found reading a draft as the reader on a card. The command
starts no model and never changes the draft: it checks what the agent
hands over, files it, and shows how the filed report stands now. The
`reader-read-through` skill has a separate agent do the reading
([PROFILES.md](PROFILES.md)).

| Flag | Default | What it does |
| --- | --- | --- |
| `<draft>` | required | The draft |
| `--card NAME` | unset | The reader card, as `profile card list` prints it, or `draft-reader` for the reader that the draft's own `scope.md` describes under `## Reader`. With a `reader.json` waiting in the draft's dossier, the file is checked, filed and deleted; with none, the filed report is printed |
| `--brief` | off | Print the card with the terms the book's earlier chapters define in their glossaries, the words marked as known and the mark of the draft's text, and file nothing |
| `--knows FINDING_ID` | unset | Keep the finding's term in the draft's `scope.md` as one that `--card`'s reader knows |
| `--forgets WORD` | unset | Take a word off that list again, written as `scope.md` has it: `"broker (in another sense)"` for that bullet. Given a finding's id, take back what was marked on that finding |
| `--formats FORMATS` | `md,tex,pdf` | Formats to render beside the Markdown report |
| `--json` | off | Machine-readable output |

```json
{"card": "my-ece-me",
 "section": null,
 "as_read": "3fa85f64a1b2",
 "findings": [
   {"kind": "wording", "term": "broker", "quote": "The exact sentence.",
    "rule": "Explain at first use.", "why": "New to this reader.",
    "fix": "a message broker, a program that relays messages"}],
 "glossary": [
   {"term": "event log", "unit": "ch-one", "sentence": "The exact sentence.",
    "definition": "a record of each change, in order"}]}
```

`card` is optional: a file written for another card than `--card` is
refused (exit 2) and left where it is. `section` is a heading's title, or
`null` for the whole draft; `line` gives the heading meant when two share
a title. `as_read` is optional: the mark of the draft's text that `--brief`
printed, so that the report is stale when the draft was edited while it was
read. `kind` is `wording` or `correction`. `"sense": "other"` on a wording
finding says that the reader knows the `term`, and that it means something
else here. A finding is left out, with
the reason, when its quote is not in the draft exactly once, when it names
a citekey the ledger does not hold, when its `why`, `fix`, `rule` or `term`
is longer than 2000 characters, or when it says the same as one before it.
When every finding given is left out, the command exits 2 with the
reasons, files nothing and changes no report; an empty list is a clean
reading and is filed. A read keeps its first 20 wording findings and 200
corrections. A `glossary` line
suggests a term that an earlier chapter explains and its own glossary
lacks; the line goes once the glossary has the term.

A read replaces what the report held for that card, or for that card in
that section and its subsections, and leaves the other cards' findings.
Two cards that find one error give it one id. A finding whose sentence
changed is not shown, one that names a paper no longer in the ledger is
hidden until the paper is back, one whose term the card now lists under
*Use freely* is settled, and one you dismissed stays settled while its
sentence does.

**Known words.** `--knows` and `--forgets` write the draft's `scope.md`
([the format](DOSSIER.md#what-the-reader-knows)) and answer with the report
as it stands. They are a person's to run: an agent is asked first, every time.
They are refused when `scope.md` is missing, is a symlink, has no `## Reader`
heading, or changes while the command runs, and with `--formats`,
which belongs to a reading. A wording finding is settled when
its whole term is on the draft's list for that card, or on the list of a
chapter before it in the book's outline, which is read each time. One with
`"sense": "other"` is settled only when the draft's own list holds its
sentence as another sense, never by the card's *Use freely*. A finding settled
in any of these ways stays in the report when a later reading does not find it
again.

In `--json`, `settled` gives for each settled finding `how` (`known` or
`dismissed`) and, for a known one, `by`: `draft`, `chapter`, with that
chapter's `title` and `draft`, or `card`. `--brief` has the words under
`known`. After `--knows` or `--forgets` the `view` is `marked`, and `marked`
names the word and whether anything `changed`. After a hand-over, `found`
counts its findings, and `replaced` the open ones it took the place of and did
not find again.

### 🧩 `chitragupta review synthesis`

How many sources each unit of a draft rests on, at the unit its genre
binds at ([WRITING-STANDARDS.md](WRITING-STANDARDS.md) §11). The unit
comes from the genre in the dossier's `scope.md`, and is a paragraph for
a draft with none:

| Genre | Unit |
| --- | --- |
| `survey`, `thesis-chapter`, `deep-research`, `research-paper`, `digest` | paragraph |
| `textbook-chapter` | section: its paragraphs are free to be single-source, its *consecutive* paragraphs are not free to be the same single source |
| `tutorial` | document: the body carries no citations by design, so the floor is on the lesson's derivation |

| Flag | Default | What it does |
| --- | --- | --- |
| `--unit {paragraph,section,document}` | from `scope.md` | Measure at this unit instead. For a draft with no dossier, or to look at one deliberately at another scale |

The report gives **spread** (distinct citekeys per unit) and, for a
section, the **longest run of paragraphs on one citekey**. It counts
and does not judge: no threshold, nothing acts on it unattended. A
marker directly above a unit (no blank line) declares it deliberately
single-source:

```markdown
<!-- single-source: Foo2019 is the only paper in the corpus covering X -->
```

```latex
% single-source: Foo2019 is the only paper in the corpus covering X
```

### 🔍 `chitragupta review uncited`

Which sentences of a draft carry **no citation at all**. It reads only
the draft. Headings, captions, references, comments and code are
excluded; table *rows* are not, since a citekey in backticks is not a
citation.

| Genre | Uncited prose is | Findings |
| --- | --- | --- |
| `survey`, `thesis-chapter`, `deep-research` | exceptional | one per uncited sentence |
| `textbook-chapter`, `tutorial`, `research-paper`, `digest` | ordinary: most prose is original by design, per [WRITING-STANDARDS.md](WRITING-STANDARDS.md) §11 | none. The counts are still reported |
| not recorded in `scope.md` | exceptional | raised, and the report says the genre was not recorded |

| Flag | Default | What it does |
| --- | --- | --- |
| `--genre GENRE` | from `scope.md` | Read the draft under this genre instead, one of the seven above. For a draft with no dossier, or to read one strictly on purpose |
| `--line N` | unset | Also print the [cards](#-chitragupta-review-uncited-cards) of the paragraph that holds line `N` |

Nothing repairs these findings for you: the fix for an uncited claim is
evidence, and rewording one would make it look supported without making
it supported. A finding's `id` is the agenda's id for the sentence.

### 🪧 `chitragupta review uncited-cards`

Every uncited sentence's card, as the webapp's Edit and Read views draw
them, sentences in a paragraph that cites nothing first. Not an aid: it
runs the uncited check on the saved draft in process and files nothing.
[REVIEW.md](REVIEW.md#-the-uncited-sentences-beside-the-text-review-uncited-cards)
says what a card holds and what each state means.

```bash
chitragupta review uncited-cards content/drafts/survey.md
```

| Flag | Default | What it does |
| --- | --- | --- |
| `--genre GENRE` | the genre the filed report was given, else from `scope.md` | Read the draft under this genre, one of the seven [`review uncited`](#-chitragupta-review-uncited) names |

`note` says why there are no cards in a genre where uncited prose is
ordinary, else is `null`. `search` is `null` when the sentence is too
long to search. `refile_running` is always `false`: only the webapp
knows.

### 📖 `chitragupta review quotation`

Does each **quoted span** in a draft's dossier, and each prose quotation
of four or more words in a sentence that cites, appear in the source it
is attributed to? A misattributed quotation is the one part of the
fabricated-citekey failure class
[`chitragupta draft gate`](#-chitragupta-draft-gate) cannot see,
because the citekey *is* real. It checks exactly the `quote:` fields
[`draft evidence`](#-chitragupta-draft-evidence) would print, never a
legacy `support:` block. A block with several quotes has each checked
on its own, and the report names it as `quote N of M`.

| Outcome | Means | A finding? |
| --- | --- | --- |
| found | The span is in the source. The report gives the page and the tier that matched | no |
| absent | It is not, and the source *was* readable in reading order. Carries the page its distinctive words concentrate on, so you can tell a fabrication from an edited quotation | **yes** |
| not checkable | The source has no reading-ordered passages, only `pdftotext -layout` text, whose column splicing makes a correct quotation non-contiguous | no |

Matching is exact over a normalised `[a-z0-9]` stream, with elided
fragments required **in order**; there is no similarity score. An
elided piece under eight letters, such as `not` in `not ... shown`,
must appear as whole words in that order too. The
report's `- Universe:` line is `no-dossier`, `no-quotes` or `checked`,
and `- Prose universe:` is `no-prose-quotes`, `digest` or `checked`; only
`checked` means a quote was looked at.
[REVIEW.md](REVIEW.md#-the-thirteen-aids) says which prose quotations
count.

In the JSON, `quotes_total` counts quotes, not sources, `index` is a
quote's place among its block's `quote:` lines and `of` their count, an
identical repeat counted once, and `tier` is `exact`, `exact-pair`,
`elided` or `elided-pair`.

### 📋 `chitragupta review digest`

How much of a **verbatim digest** is not the sources' own words, and
what every such sentence is. [VERBATIM-DIGEST.md](VERBATIM-DIGEST.md)
explains digests, the report's fractions and classes, page notes, and
the repair loop. It uses [`review quotation`](#-chitragupta-review-quotation)'s
matcher, so it needs the Docling sidecars `chitragupta enrich --stages
docling` writes; a source without one is reported as not checkable.
Given a draft that is not a digest, it simply reports most of its prose
as not copied. Its finding classes are `unsupported-text`,
`copy-mismatch`, `dangling-reference`, `repeated-text` and
`unquoted-text`.

| Flag | Default | What it does |
| --- | --- | --- |
| `--baseline PATH` | -- | Compare this run against a previously filed `<stem>.digest.json`: resolved, persisting and new items, counts and fractions before and after, and whether unsupported text fell. The filed `.json` is always the bare report |

```bash
chitragupta review digest content/drafts/<topic>/notes.md \
    --baseline content/review/<topic>/notes.digest.json
```

### 📋 `chitragupta review verbatim`

Verbatim overlap with one cited source, a whole-draft x whole-corpus
scan, a re-scan against a recorded one, and page location for a
phrase. Stdlib-only; `locate` uses `pdftotext` when present and falls
back to `content/parsed/` (page-level) without it.

[PLAGIARISM.md](PLAGIARISM.md) covers what each tier catches and
misses, severity buckets, cost, every field of a finding, repair, and
[how the tiers were chosen](PLAGIARISM.md#-how-the-tiers-were-chosen).

| Subcommand | Arguments | What it does |
| --- | --- | --- |
| `overlap` | `<draft> <citekey> [--n N]` | Longest verbatim word-n-gram runs shared between the draft's paragraphs citing `<citekey>` and that source's parsed text. `--n` defaults to `8` |
| `scan` | `<draft> [flags below]` | Slides the whole draft across the whole corpus index, catching reuse `overlap` cannot: an uncited source, or prose that cites nothing |
| `recheck` | `<draft> --baseline PATH` | Re-scans the draft and compares it against a payload `scan --write` filed earlier, at that payload's `--min-run` and `--gap`, reporting each finding as resolved, persisting or new plus the change in the objective count |
| `locate` | `<citekey> "<phrase>" [more...]` | Which PDF page each phrase (or its distinctive words) appears on |

| `scan` flag | Default | What it does |
| --- | --- | --- |
| `--min-run N` | `8` | The reporting length floor in words. Below the index's own n-gram size (8) exits 2 |
| `--gap N` | `1` | Tolerate that many non-matching words inside a run |
| `--limit N` | all | How many findings to report |
| `--line N` | unset | Also print the [cards](#-chitragupta-review-verbatim-cards) of each flagged passage in the block holding line `N`; a review digest has none, and prints the reason |
| `--lexical` | off | With `--write` only: re-run only the exact and skip-gram tiers and file the report again, keeping the filed restatements whose words are still in the draft and that no allowlist phrase now covers. If `--limit` may have cut restatements from the filed scan, the report says so and is refused as a `recheck` baseline, as that scan was. It takes its floor and formats from the filed report, so `--min-run`, `--gap`, `--limit` or `--formats` with it exits 2 |

```bash
chitragupta review verbatim overlap content/drafts/survey.md talasila_composable_2025 --n 12
chitragupta review verbatim scan content/drafts/survey.md --min-run 12 --gap 2 --limit 10
chitragupta review verbatim recheck content/drafts/survey.md --baseline baseline.json
chitragupta review verbatim locate talasila_composable_2025 "a digital twin is"
```

**A clean scan is not a clean bill of health.** The exact tier cannot
see a substituted word, the skip-gram tier cannot see restatement, and
the embedding tier runs only where the enrichment layer, the Docling
sidecars and the draft's dossier are all present. Read a clean run as
"nothing found by the tiers that ran"; every form of the output names
any tier that did not run or skipped a cited source, and why
(`tiers_not_run` in `--json`), the exact and skip-gram tiers included
when parsed text is missing or much of the draft is in a script written
without spaces (Chinese, Japanese, Thai, Lao, Khmer, Myanmar). With
no ledger `scan` and `recheck` refuse and exit 1. Both paraphrase tiers
are advisory only; treat skip-gram findings with *more* scrutiny than exact ones.

**Editing from the JSON.** `line`, `char_start`, `char_end` and
`draft_text` index the draft as written, from the first matched word to
the last, a trailing period excluded, so `draft_text` can be used as an
`Edit` `old_string`. `start` is a word offset into the normalised word
stream. `id` is a digest of `(citekey, page, fragment)`, not of
position, so it survives the repair of another finding.

**A scan replaces the report it files**, `--lexical` and the webapp's
**Run verbatim...** and Accept included, and `recheck` reads the filed
report as its baseline. Copy it before you use it that way:
`cp content/review/<topic>/<stem>.verbatim.json baseline.json`. A
`--lexical` report says in `tiers_not_run` that tier 3 did not run on
this text.

**`recheck`** exits 0 even for a draft that got worse, and has no
`--write`. Its objective count is the `long` and `short` buckets,
excluding a quoted-and-cited run and every `embedding` finding. Read
`new` as well as the delta: one finding resolved and another introduced
leaves the delta at 0. It exits 2, naming the remedy, on a baseline it
cannot compare against: another aid's payload, one written under
`--limit`, one missing a field, one from a different `major.minor`
release, one filed for another draft (by file name), or one that is not
JSON. A baseline finding whose source has no parsed text now is left out
of both sides with a warning, never counted as resolved. The
`agenda-reviser` skill
([GENRE.md](GENRE.md#-working-the-agenda-agenda-reviser)) is the
intended caller.

**The disk cache.** The first `scan` builds a corpus-wide index under
`content/overlap/` (about 27s over a 497-document corpus); later scans
over an unchanged corpus are sub-second, and a changed document is
re-fingerprinted alone. Delete the directory and the next run rebuilds
it. A release that reads words differently, or a Python with newer
Unicode tables, rebuilds it once on the next scan or Verbatim cards
read, with the note `rebuilding the overlap index once`. Stopping that
scan keeps every document finished so far, and the next one goes on
from there. `scan` also honours a per-host, gitignored
`content/verbatim_allowlist.toml`
([PLAGIARISM.md](PLAGIARISM.md#-the-boilerplate-allowlist)).

`locate` numbers pages by form feeds. Under `docling`, a page with no
extracted text shifts the numbering after it; where the two disagree,
believe `chitragupta review provenance`.

### 🪧 `chitragupta review verbatim-cards`

Every flagged passage's card, as the webapp's Edit and Read views draw
them, in draft order. Not an aid: it runs the scan's exact and skip-gram
tiers on the saved draft in process, adds the filed report's
restatements whose words are still in the draft, and files nothing. It
never runs the embedding tier.
[REVIEW.md](REVIEW.md#-the-flagged-passages-beside-the-text-review-verbatim-cards)
says what a card shows and offers, and
[PLAGIARISM.md](PLAGIARISM.md#-verbatim-cards) how findings become
cards.

```bash
chitragupta review verbatim-cards content/drafts/survey.md
```

The text form prints each card's line, state, kind and paper, the
draft's words, the source's words, what Quote it would put in the draft
(or why it cannot), and its accept command. A card whose ids the filed
report lacks first prints the `review verbatim scan <draft> --write
--lexical` command to run. An accepted card prints its `--unaccept`
command instead. When the exact and skip-gram tiers could not read a
source, because its text is missing from `content/parsed/`, the run
says so in a note per tier, worded as `scan` words it; the webapp shows
the same notes on the cards.

In the JSON, `restatements` says how current the restated cards are:
`run_at` and `seconds` of the last full scan, `changed`, that run's
restatements whose words are no longer in the draft, and `not_run`, why
the tier did not run, so that no restatements never reads as "checked".
A card's `cites_source` is true when its paragraph cites any paper the
passage matches, `cites_shown` when it cites the paper shown. `source`
is `null` on a copied card, whose words are the draft's. `note` says why
a review digest has no cards.

### 💬 `chitragupta review feedback`

Checks and prints an agent's comments on one section of a draft. Not an
aid: it files nothing and keeps nothing. The `section-feedback` skill
writes the comments and runs it; the webapp shows what it printed beside
the text
([REVIEW.md](REVIEW.md#-feedback-on-one-section-review-feedback)).

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit, with the handoff file's shape |
| `<draft>` | required | The draft |
| `--ground` | off | Let a rewrite also cite the papers the draft's `evidence.md` keeps |
| `--json` | off | Print the comments as JSON, which the webapp reads |

```bash
chitragupta review feedback content/drafts/survey.md
chitragupta review feedback content/drafts/survey.md --json
chitragupta review feedback content/drafts/survey.md --ground --json
```

It reads `feedback.json` in the draft's dossier, and deletes it whatever
comes of it:

```json
{"section": "2. Keeping the twin true",
 "comments": [
   {"kind": "question", "quote": "The exact sentence.", "text": "Why?"}]}
```

`section` is a heading's title, with its subsections, or `null` for the
text above the first section. A Markdown title, `#` or underlined with
`===`, is no section; a heading underlined with `---` is one. When
two headings share a title, `line` gives the one meant. `kind` is
`question`, `note` or `rewrite`, and a rewrite's `text` is what goes in
the quote's place. At most 20 comments, each quote and text at most 2,000
characters, and 12,000 bytes printed.

A comment is left out, with the reason, when its quote is not in the
draft exactly once, is outside the section, or is not words of one
paragraph or list item; and when it names a citekey that is not a parsed
paper in the ledger. A rewrite is also left out when it cites a paper
the section does not cite (with `--ground`, one the kept evidence does
not hold either), changes nothing, holds LaTeX structure, leaves a LaTeX
brace without its pair, or would start a heading, list, table or code
block. A rewrite that drops a citation or adds a number is printed with
a warning.

**`--json`**: the shared envelope plus `section`, `section_line`,
`fingerprint` (the draft text the comments were checked against),
`comments`, `dropped` (each comment left out, and why), `ground` (whether
`--ground` was given) and `run` (the agent run that wrote them, or `null`
outside a session). Each comment has `id`, `kind`, `line`, `span`, `quote`
(as the draft spells it), `text` and `warnings`. The id is the same for the
same comment.

### 🗂 `chitragupta figure list`

Lists a draft's TikZ figures in the draft's order: each file, the line that
places it, and whether its house style block is up to date. It also lists
a figure file the draft does not name, a name with no file, and whether
the draft uses figure conventions. It compiles nothing and writes nothing.

```text
$ chitragupta figure list content/drafts/dt-overview/survey.md
Figures of content/drafts/dt-overview/survey.md:
  content/drafts/dt-overview/figures/flow.tex  (line 104)
      The house style is up to date.
  content/drafts/dt-overview/figures/loop.tex  (not in the draft)
      The house style is up to date.
  figures/lost  (line 106): it has no .tex file
Figure conventions: This draft does not use them.
```

Under `--json`, `look` is the picture [`figure look`](#-chitragupta-figure-look)
made, or `null` when there is none of the figure as it is now.

### 🎨 `chitragupta figure sync`

Keeps the house figure-style block
([TIKZ-STYLE.md](TIKZ-STYLE.md#-the-house-figure-style)) current inside
every figure file. Each figure file carries its own copy between two
marker comments, so it compiles under `\usepackage{tikz}` alone.

```bash
chitragupta figure sync                       # every content/drafts/**/figures/*.tex
chitragupta figure sync content/drafts/twin   # a directory: every figures/*.tex beneath it
chitragupta figure sync --check assets/tikz/*.tex   # files as named; report only
```

A directory contributes only the `*.tex` files directly inside a
`figures/` directory beneath it, so a draft's own `.tex` is never
stamped. A file named on the command line is taken as given.

| What it finds | What it does |
| --- | --- |
| no block | stamps one above the first `\usetikzlibrary` or `tikzpicture` line (`stamped`) |
| a block this project released earlier | replaces it with the installed one (`refreshed`) |
| the installed block | nothing (`current`) |
| a block that matches no release: edited, or stamped by a newer chitragupta | leaves it alone and prints the diff (`modified`) |
| markers unpaired or repeated | leaves it alone (`malformed`) |
| no picture to stamp above, a symlink, not UTF-8, read-only or unwritable | reports it and carries on (`no-picture`, `skipped`) |

Everything outside the markers is left byte for byte.

It exits **0** whatever it found. With `--check` it writes nothing, and
exits **1** if any file is not current. It exits **2** when the installed
block or its version register cannot be read (`chitragupta doctor`).

`chitragupta draft render` reports a stale or missing block as a
`[figure]` warning naming this command, and renders anyway. In a
developer checkout, `git-hooks/pre-commit` runs `--check` on staged
figure files without blocking the commit ([HOOKS.md](HOOKS.md)).

### 🔎 `chitragupta figure check`

Reports every rule one figure file breaks, by rule id, and every
deliberate exception the file records. One compile, in the render's
fonts at 12pt with the figure's TikZ libraries loaded. The
`figure-drawer` skill runs this as its geometry step.
[figure-checks/README.md](figure-checks/README.md) has every rule, the
`% cg-allow:` form, and how to read the report.

```bash
chitragupta figure check content/drafts/rag/figures/flow.tex
```

| Flag | Default | What it does |
| --- | --- | --- |
| `--page article\|book` | `book` for a figure under a book's drafts directory (one with a `content/specs/<book>/spec.md`), else `article` | The page to check against. `article` is `draft render`'s page, 453pt by 700.5pt; `book` is `book-assembler`'s, 437.5pt by 685pt. Its text width is `size-width`'s target, and its text height is what `size-height` reports a share of. The report's second line names the page and why it was chosen |
| `--width PT` | the page's text width | Target text width in pt for `size-width`, overriding the page's alone: the height stays the page's |
| `--layout NAME` | the figure's `% cg-layout:` line | Read the advisory size reports against this layout's reference ranges, one of the names [`figure new`](#-chitragupta-figure-new) takes |

It exits **0** after any run, whatever it found; it is an aid. It exits
**2** on a path that is not a readable file, or with no `lualatex` or
`tikz.sty` on the host. It then checks nothing rather than report the
source-only rules, whose silence would read as a clean figure
(`chitragupta doctor`).

### 🌱 `chitragupta figure new`

Starts a figure from a layout's scaffold in `assets/tikz/`: copies it
to `<figures-dir>/<name>.tex`, copies the layout's ASCII twin to
`<name>.txt`, and runs [`figure sync`](#-chitragupta-figure-sync) on the
copy. The `figure-drawer` skill starts every figure with it.

```bash
chitragupta figure new content/drafts/rag/figures flow --layout zoned-spine
```

| Argument | What it is |
| --- | --- |
| `<figures-dir>` | A directory named `figures`, the name `figure sync`'s walk and the render's markers look in. Created if its parent exists |
| `<name>` | The figure's file stem: no path, no suffix |
| `--layout ID` | A scaffold whose own `% cg-layout:` line names its file stem: `branching-tree`, `comparison`, `control-loop`, `hub-and-spoke-network`, `layered-stack`, `map`, `pipeline`, `sequence`, `state-machine`, `timeline` or `zoned-spine` |

It never overwrites. An existing `<name>.tex` or `<name>.txt`, or a
symlink at either, is refused with exit **2** and nothing is written, as
are a name with a path in it, a directory not named `figures`, an
unknown layout, and an installed scaffold or house block that cannot be
read (`chitragupta doctor`).

### 👁 `chitragupta figure look`

Shows one figure as it will print, alone on its page in the render's
fonts (the page `figure check` picks), for the defects no rule
measures: a badly wrapped label, an arrow through a zone title. It
writes:

| File | What it is |
| --- | --- |
| `<name>.look.pdf` | The page, cropped to the figure plus 10pt (so the soft shadow survives). A figure wider than the text width gets a red line at the text width |
| `<name>.look.png` | That page at 300 dpi, never scaled |
| `<name>.look.json` | A digest of what the look was built from, and what was measured |
| `<name>.page.png` | With `--draft`: the draft's page that holds the figure, at 300 dpi |

They go under `content/rendered/`, mirroring the figure's place under
`content/drafts/`. An unchanged figure is not recompiled.

| Flag | Default | What it does |
| --- | --- | --- |
| `--draft DRAFT` | none | Also render this draft and write `<name>.page.png` |
| `--output-dir DIR` | mirrored | Write the look (and with `--draft`, the render) here instead; required for a figure outside `content/drafts/`; confined to `content/` |

```text
$ chitragupta figure look content/drafts/rag/figures/flow.tex --draft content/drafts/rag/survey.md
wrote    content/rendered/rag/survey.pdf
current  content/rendered/rag/figures/flow.look.pdf   (336 x 114pt; text width 453pt)
current  content/rendered/rag/figures/flow.look.png   (1488 x 567 px at 300 dpi)
wrote    content/rendered/rag/figures/flow.page.png   (page 1 of survey.pdf; 2481 x 3508 px)
```

With `--draft` it renders the draft as
[`draft render`](#-chitragupta-draft-render) does and finds the
figure's page from an invisible PDF destination (`cgfig:<marker
base>`); a `.tex` draft's figures get no page picture. A figure that
does not compile prints TeX's first error, and its old look files are
deleted.

It exits **0** after any look, a figure that does not compile and a
draft that does not render included. It exits **2**, writing nothing, on
a figure that is not a readable UTF-8 file, no `lualatex`, `tikz.sty` or
`pdftoppm` (or `pandoc`, with `--draft`), a rendered directory or
`--output-dir` that resolves outside the content directory, or a figure
outside `content/drafts/` with no `--output-dir`.

### 🧠 `chitragupta enrich`

Orchestrates the enrichment layer: docling -> embeddings/Chroma ->
BERTopic -> declared keywords -> seed topics -> converge -> topic
graph. **Needs the venv.** Each stage reports `ok`, `partial`, `skipped`
or `error` ([LADDERS.md](LADDERS.md#-the-terms) says when). Without the
enrich extra `docling` is `skipped`, but `embed` and the topic stages are
an `error`.

| Flag | Default | What it does |
| --- | --- | --- |
| `--target {host,docker}` | `host` | **Informational only**: stages self-probe regardless |
| `--stages STAGES` | all seven, or `docling` alone with `--for-draft` | Comma-separated subset of `docling,embed,bertopic,extract-keywords,seed-topics,converge,topic-graph` |
| `--for-draft PATH` | -- | Scope `docling` to the papers this draft cites. Refused with any other stage named in `--stages` |

| Exit | Meaning |
| --- | --- |
| `0` | No stage errored, `partial` and `skipped` included |
| `1` | A stage reported `error`, or there is no ledger. A `docling` run that gave up on documents through a repeatedly-dying worker pool is an `error` |
| `2` | Another run holds the lock |
| `3` | `--for-draft` was refused |

```bash
chitragupta enrich --stages embed,bertopic
chitragupta enrich --stages extract-keywords   # writes content/keywords.toml
chitragupta enrich --stages seed-topics        # skipped with no content/seed_topics.toml
```

The `embed` stage prints one line per document (`embedded`,
`unchanged` or `no text to embed`; a document with no text loses the
vectors an earlier run gave it) and a closing total. Ctrl+C is
safe: every chunk upserted so far is kept, and a re-run picks up from
there.

#### 📚 Enriching one draft's papers

`--for-draft` narrows `docling` from the whole corpus to the papers one
draft cites, read as the citation gate reads them, so a draft resting on
twenty-three papers costs twenty-three parses:

```console
$ chitragupta enrich --for-draft content/drafts/digital-twins.md
Target: host
Corpus: 23 of 642 doc(s) from papers/bibliography.bib -- scoped to content/drafts/digital-twins.md

=== docling ===
[ok] {
  "ali_modeling_2024": "ok: content/docling/ali_modeling_2024.md",
  ...
}

=== Summary ===
  docling    ok
```

The other six stages refuse the scope and name the two commands to run
instead, because each builds one whole-corpus artefact and a partial one
is indistinguishable from a complete one
([LADDERS.md](LADDERS.md#-scoping-a-run-to-one-draft)). A cited citekey
the ledger has never heard of is named, and a scope matching nothing
stops. The Docling cache is per-document, so scoped and full runs never
parse a document twice.

### 🔧 `scripts/install_full_pipeline.sh`

One install path for both a bare machine and the Docker image. Takes
**stage names as positional arguments**, not flags.

| Stage | What it does |
| --- | --- |
| `python-deps` | **Default when no stage is given.** Creates the venv, creates `config.toml` from the example if there is none, and installs the `enrich` extra from `uv.lock` |
| `os-deps` | `apt-get` the system packages (TeX Live with LuaLaTeX, `upmendex` and `imakeidx` for a book's index, the render's fonts, Pandoc, `latexdiff` for `draft diff --format pdf`, poppler-utils, ripgrep (which `chitragupta webapp --agent opencode` needs), git/curl/unzip, OpenCV's runtime libraries ([PDF-PARSER.md](PDF-PARSER.md#-docling-fails-every-document-with-an-opencv-recursion-error)), and `python-is-python3`, which puts the hooks' `python` on `PATH`), plus STIX Two and Vale. Needs root; auto-sudo's. Also `chitragupta install os-deps` |
| `dev-deps` | The `dev` extra into the same venv, plus the pinned `actionlint` and `core.hooksPath` pointed at `git-hooks/`. For running the tests and committing; run `python-deps` first |
| `cpu-torch` | Swaps torch to the CPU-only wheel and removes the CUDA runtime. Never part of `all`: it asserts a GPU is absent *for good*, which the script cannot infer |
| `gpu-torch` | Runs `ensure_gpu_torch` (below) against `CHITRAGUPTA_PYTHON` rather than the script's venv; what `chitragupta install enrich` and `chitragupta install images` run as their last step |
| `actionlint`, `vale`, `stix-two`, `ripgrep` | Installs that one tool or font alone |
| `frontend-deps` | On Linux and macOS, installs [nvm](https://github.com/nvm-sh/nvm) into `NVM_DIR` (default `~/.nvm`) if it is not there, from a pinned release whose installer is checksum-verified before it runs and which adds nvm to your shell profile. nvm then installs Node at the major version `frontend/.nvmrc` names and makes it the default, and the stage runs `npm ci --ignore-scripts` in `frontend/`. Elsewhere it names that Node version for you to install. For building and testing `frontend/` and for `scripts/check_local.sh`. Never part of `dev-deps` |
| `all` | `os-deps` + `python-deps`. **Does not include `dev-deps`** |

```bash
bash scripts/install_full_pipeline.sh os-deps python-deps dev-deps

# SKIP_VENV=1 installs into the active environment instead of creating
# .venv-full/ -- what docker/Dockerfile uses for its own /opt/venv.
SKIP_VENV=1 bash scripts/install_full_pipeline.sh python-deps
```

`python-deps` and `dev-deps` also run `ensure_gpu_torch`, which
reinstalls torch from a wheel index matching the NVIDIA driver if the
default one would silently run CPU-only. It is idempotent and prints
what it decided.

**Nothing to install first.** `python-deps` installs the pinned uv into
the venv it builds, from `scripts/uv-requirements.txt`, with every
wheel's hash checked, and installs the Python dependencies with it. Each
stage ends by printing the interpreter path to use afterwards.

### 📦 `scripts/release.py`

Builds the release archive, `release/chitragupta-<version>.zip`, with
`release/chitragupta-docker-<version>.zip` (the Dockerfiles and
`DOCKER.md`) and `README.pypi.md` (the README with absolute links). A
maintainer tool. **Takes no arguments and parses none**, including
`-h`/`--help`, which it ignores while building the archive anyway:

```bash
python3 scripts/release.py
```

It first builds the webapp (`npm --prefix frontend ci --ignore-scripts`,
then `npm --prefix frontend run build`), so it needs Node, and it ships
that build, `assets/webapp/app/`, although git ignores it.
`frontend/`, `tests/`, `bench/`, `plans/`, `.github/`, `.gitignore` and
a few root-level tooling files are excluded (`EXCLUDE_TOP_LEVEL`), and
`content/` and `papers/` ship empty. Every prose document ships, plus
`.claude/`, `.agents/`, `.codex/` and `.opencode/` less their
developer-only skills.

## ⏰ Running sync on a schedule

`python -m chitragupta.corpus sync` is deterministic, idempotent, and
takes its own write lock (`chitragupta.core.runlock`), so it is safe to run
unattended. An unattended caller branches on exit codes and checks
`logs/pipeline.log` afterwards (rotated; see `[logging]` in
`config.toml.example`).

`chitragupta enrich` writes to the same file. Each line names its source
module (`sync` logs as `chitragupta.sync`, whatever the command that
started it is spelled), so either layer can be narrowed back out:

```bash
grep 'chitragupta\.sync' logs/pipeline.log      # just the corpus layer
grep 'chitragupta\.enrich' logs/pipeline.log    # just the enrichment layer
```

**Don't hand-roll a log redirect**: the log carries the warnings,
progress and summary. Only three rare messages stay terminal-only by
design: a docling worker's GPU-OOM fallback, the Ctrl+C notice, and the
lock refusal (the losing side of a race must not touch the winner's
file).

**Exit codes are the API**, not the printed text.
[`corpus sync`](#-chitragupta-corpus-sync) says what each one means:

| Exit code | What an unattended caller should do |
| --- | --- |
| `0` | Nothing |
| `1` | Alert; `logs/pipeline.log`'s FAILED/WARNING lines name which citekey and why |
| `2` | Nothing; this is expected under any schedule tight enough to overlap a slow run. The next cycle picks up whatever this one would have |
| `3` | Alert, but not at the same urgency: no document was lost by this host |

Running the `chitragupta.sync` module directly syncs nothing. It names
`chitragupta corpus sync` on stderr and exits **64**, deliberately none
of the four codes in the table.

### 🕰 cron

```bash
# crontab -e -- runs hourly, on the hour. cd into the repo first: sync
# resolves config.toml and papers/bibliography.bib relative to it.
0 * * * * cd /path/to/chitragupta && .venv-full/bin/python -m chitragupta.corpus sync
```

Without `MAILTO`, cron mails output to the crontab's owner, which needs
a local MTA most hosts lack; `logs/pipeline.log` is written every run
regardless.

### 🐧 systemd (service + timer)

```ini
# /etc/systemd/system/chitragupta-sync.service
[Unit]
Description=Chitragupta corpus sync

[Service]
Type=oneshot
WorkingDirectory=/path/to/chitragupta
ExecStart=/path/to/chitragupta/.venv-full/bin/python -m chitragupta.corpus sync
# Exit 2 (another run still holds the lock) is an expected, harmless
# outcome under this schedule, not a service failure -- don't let
# systemd treat it as one.
SuccessExitStatus=2
```

```ini
# /etc/systemd/system/chitragupta-sync.timer
[Unit]
Description=Run chitragupta-sync.service hourly

[Timer]
OnCalendar=hourly
Persistent=true

[Install]
WantedBy=timers.target
```

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now chitragupta-sync.timer
journalctl -u chitragupta-sync.service   # systemd's own transcript,
                                          # alongside logs/pipeline.log
```

Both assume `.venv-full/` is already built
([`scripts/install_full_pipeline.sh`](#-scriptsinstall_full_pipelinesh));
scheduling installs nothing.

## ⚙ Environment variables

Every `config.toml` setting has a matching environment variable that
overrides it for one run; [CONFIG.md](CONFIG.md#-every-setting) has the
full list. The ones that most often appear on a command line:

```bash
# Point at a different bibliography or output directory for one run
BIB_FILE=/path/to/other.bib .venv-full/bin/python -m chitragupta.corpus sync
CONTENT_DIR=/tmp/scratch-content .venv-full/bin/python -m chitragupta.corpus sync

# Keep config.toml somewhere else entirely
CONFIG_PATH=/etc/research/config.toml .venv-full/bin/python -m chitragupta.corpus sync

# Try the higher-fidelity parser with some parallelism, without editing the file
PARSER=docling PARSER_WORKERS=auto .venv-full/bin/python -m chitragupta.corpus sync

# Confine a docling run to one GPU (no config setting for this, by design)
CUDA_VISIBLE_DEVICES=0 .venv-full/bin/python -m chitragupta.corpus sync
```
