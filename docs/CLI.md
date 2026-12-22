# ⌨ Command reference

Status: **reference.**

**Written for** anyone running this pipeline: it is the reference you
keep open beside a terminal. **Assumed:** nothing beyond
[README.md](../README.md)'s Quickstart. **Not covered here:** why any of
it is built the way it is; [ARCHITECTURE.md](ARCHITECTURE.md) has the
shape and [DESIGN.md](DESIGN.md) the constraints.

Every command this repository provides, every flag it accepts, and which
interpreter each one needs.

## 🔧 Installing

**On Windows or WSL2, read [WINDOWS.md](WINDOWS.md) first.** Both work,
and CI runs a blocking `windows-latest` leg, but native Windows needs a
POSIX shell and three OS binaries installed by hand, and WSL2 has one
filesystem-layout trap. Everything else on this page applies unchanged.

There are two install paths. Both land in a venv named `.venv-full`, and
everything below this section is identical either way:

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
`externally-managed-environment` error, and while it is activated in
the shell you launch Claude Code from, the hooks can import
`chitragupta` ([HOOKS.md](HOOKS.md#-the-launcher-contract)).

`chitragupta init DIR` writes the same project directory a checkout
gives you (`config.toml`, `.claude/`, `papers/`,
`content/{drafts,dossiers,specs,review,rendered}/`, `assets/` and the
prose docs), with every harness's folders and its terminal policy
([LLM-AGENTS.md](LLM-AGENTS.md)).

The base `pip install chitragupta-cli` covers tiers 1 and 2
([Which interpreter](#-which-interpreter)), everything except the
enrichment layer. `chitragupta install <stage>` adds each optional
feature, and refuses four stage names by pointing at the command that
reaches them:

```bash
# chitragupta install python-deps refuses, naming `chitragupta install enrich`,
# whose pip equivalent is:
pip install 'chitragupta-cli[enrich]'   # tier 3 -- chitragupta enrich (docling, embeddings, topic clustering)

# chitragupta install dev-deps refuses, naming this. Only a checkout ships
# the test suite, so this extra is not useful outside one.
pip install 'chitragupta-cli[dev]'

# The enrich extra, pinned to the chitragupta already running, so asking
# for an extra cannot upgrade the tool underneath the command that asked;
# then torch is matched to the GPU driver. gpu-torch refuses, naming this.
chitragupta install enrich

# The images extra for the ai-images skill, the same two steps.
chitragupta install images

# chitragupta install all refuses, naming `chitragupta install enrich`
# plus this (Debian/Ubuntu + root; `chitragupta doctor` reports what is
# missing on any other host):
chitragupta install os-deps
```

[PACKAGING.md](PACKAGING.md) has the full command-surface table;
[NAME.md](NAME.md) has why the distribution is `chitragupta-cli` while
the command stays `chitragupta` (`cg` for short).

## ⚖ Which interpreter

Three tiers. `python` means your Python 3 interpreter; `python3` is
equally correct. The tiers distinguish environments, not names. The
one place the name is fixed is `.claude/settings.json`, which launches
the hooks as `python` ([HOOKS.md](HOOKS.md#-the-launcher-contract) says
why).

| Tier | Interpreter | Commands |
| --- | --- | --- |
| 1 | **`python`**: stdlib only, no venv | `chitragupta.draft` (all seventeen commands), `chitragupta.corpus ledger`, `chitragupta.corpus topics`, `chitragupta.corpus discover` (its semantic rung upgrades itself when tier 3 is installed), `chitragupta.corpus citations`, `chitragupta.review` (all twelve aids; `support` needs the `enrich` extra and exits 0 with a notice without it) |
| 2 | **`.venv-full/bin/python`**: venv, for `bibtexparser` | `chitragupta.corpus sync` |
| 3 | **`.venv-full/bin/python`**: venv with the `enrich` group | `python -m chitragupta.enrich`; the embedding search (`embed_index.search()`) that `deep-research`'s agents and `draft-reviser` may use |

Tier 1 is deliberate. The chain that enforces the one rule
(`chitragupta.draft gate` -> `chitragupta.draft references` ->
`chitragupta.draft render`) imports nothing outside the standard
library, so a broken, missing or wrong-Python virtual environment
cannot block it.
[ARCHITECTURE.md](ARCHITECTURE.md#-which-interpreter-and-why) has the
full reasoning. `draft render` shells out to `pandoc` and LuaLaTeX, and
`review verbatim` to `pdftotext`, but those are OS packages, not Python
dependencies.

For a `pip install`ed project there is one environment, and the tiers
collapse to whether a command needs the `enrich` extra: only tier 3
does. `chitragupta <layer> <verb>` and `python -m chitragupta.<layer>
<verb>` reach the same command once that interpreter is the venv's own.
The module form is kept because the hooks and every genre skill invoke
`python -m chitragupta.draft gate`; use either form by hand, but don't
change what a hook or a skill invokes.

In an `init`-ed project, tier 1's promise covers the code, not finding
the interpreter. A checkout's `-m` finds `chitragupta/` beside it from
any `python`; an installed project has none, so
`python -m chitragupta.draft gate` needs the venv's `bin/` on `PATH`.
Without it, `citation_gate_hook.py` reports an environment fault,
distinct from a bad citekey.

The most likely first error is the wrong interpreter:
`ModuleNotFoundError: No module named 'bibtexparser'` means you ran
`python -m chitragupta.corpus sync` instead of `.venv-full/bin/python -m
chitragupta.corpus sync`.

## 🚀 The full first run, step by step

Every command appears below at least once, in the order a first run
reaches it; [Every command and flag](#-every-command-and-flag) is the
exhaustive reference.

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
# chitragupta corpus sync --reparse         # re-extract text even if the PDF is unchanged
# chitragupta corpus sync --remove-stale    # only after reading the stale list it prints

# 5. Inspect what it found. Read-only, takes no lock, needs no venv.
chitragupta corpus ledger
# chitragupta corpus ledger --list
# chitragupta corpus ledger --status parse_failed
# chitragupta corpus ledger --citekey talasila_composable_2025
# chitragupta corpus ledger --collections    # your collections, if chitragupta-importer wrote the bib

# 5b. Optional: name your topics in content/seed_topics.toml and see
#     which papers match each.
# chitragupta enrich --stages seed-topics
chitragupta corpus topics
# chitragupta corpus topics --topic "digital twin"

# 6. Optional: the enrichment layer. Nothing below needs it --
#    RETRIEVAL.md says which stage is worth your time.
chitragupta enrich --stages docling,embed
# chitragupta enrich --stages docling --for-draft content/drafts/<slug>.md

# 7. Search the corpus the way a skill does. Read-only.
chitragupta draft retrieve search "digital twin composability" --k 15
chitragupta draft retrieve search "digital twin composability" --unit passage
chitragupta draft retrieve evidence "calibration" --citekey talasila_composable_2025 \
    --log content/drafts/<slug>.md

# 8. In your coding agent (Claude Code, Codex or OpenCode), ask for a draft, e.g.:
#    "write a survey section on digital twin composability"
#    "draft a thesis chapter on runtime verification for autonomous robots"
# The matching skill runs its own gate -> references -> render chain and
# writes a dossier beside the draft. LLM-AGENTS.md has each agent's setup.

# 9. Re-run that chain by hand (no venv needed). `render` runs the gate
#    first and refuses a draft citing a key the ledger does not hold.
chitragupta draft gate content/drafts/<slug>.md
chitragupta draft references content/drafts/<slug>.md --heading "References"
chitragupta draft render content/drafts/<slug>.md --format pdf
chitragupta draft render content/drafts/<slug>.md --format tex
chitragupta draft render content/drafts/<slug>.md --format docx
chitragupta draft render content/drafts/<slug>.md --format md    # numbered Markdown copy, no pandoc needed

# 10. Read and maintain the draft's dossier.
chitragupta draft dossier list
chitragupta draft dossier brief content/drafts/<slug>.md
chitragupta draft dossier sections content/drafts/<slug>.md --citekeys --write
chitragupta draft dossier status --all --json
chitragupta draft dossier status content/drafts/<slug>.md --steps   # the genre's steps as a checklist
chitragupta draft dossier skeleton content/drafts/<slug>.md   # outline.md from the draft's headings; never over an existing one
chitragupta draft dossier declare-author content/drafts/<slug>.md --author agents   # who wrote text nothing recorded; a person only
chitragupta draft dossier export <slug>

# 11. Check the draft against its sources. Review aids, not gates.
chitragupta review provenance content/drafts/<slug>.md            # what in each source supports the claim citing it
chitragupta review verbatim overlap content/drafts/<slug>.md <citekey>  # wording shared with that one source
chitragupta review verbatim scan content/drafts/<slug>.md        # ...with *any* parsed source, cited or not
chitragupta review verbatim locate <citekey> "a phrase to find"  # which pdf page a phrase is on
chitragupta review coverage content/drafts/<slug>.md --query "digital twin composability"
chitragupta review synthesis content/drafts/<slug>.md            # how many sources each unit rests on
chitragupta review figure content/drafts/<topic>/<slug>.md   # what the TikZ figures' geometry says
chitragupta review uncited content/drafts/<slug>.md              # which sentences carry no citation at all
chitragupta review quotation content/drafts/<slug>.md            # is each quoted span really in that source?
chitragupta review agenda content/drafts/<slug>.md               # merges the eight draft-level aids into one worklist
chitragupta review support content/drafts/<slug>.md              # does the cited source actually entail this claim?
chitragupta review union content/rendered/<book>/book.tex          # did assembling the book lose a unit's citekey?
chitragupta review authorship content/drafts/<slug>.md           # who wrote the words, equations, code and figures?
chitragupta review activity --since 2026-11-01 --stale             # which drafts changed, and which reviews are now stale?
chitragupta review sources content/drafts/<slug>.md              # the passage and score beside each citation
chitragupta review candidates content/drafts/<slug>.md           # each section's uncited candidates, from the filed coverage report
# add --write to any of these to file the report under content/review/,
# mirroring the draft's path -- printing stays the default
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
example `python -m chitragupta.corpus sync` or
`python -m chitragupta.draft gate content/drafts/<slug>.md`. This is the
form hooks and skills invoke, and it works however the package got here.
Skills spell it `python -P -m ...`, which keeps the working directory off
`sys.path`; the approval policy reads the two as one command
([APPROVAL-MODEL.md](APPROVAL-MODEL.md#decide-and-the-tier-table)).

### 📦 Checkout and `pip install` side by side

A checkout and an installed package run the same commands. Where a
checkout copies `config.toml.example` and runs
`scripts/install_full_pipeline.sh`, an installed package runs
`chitragupta init`, `chitragupta install` and `chitragupta doctor`
([PACKAGING.md](PACKAGING.md) has the command table).

**Before `chitragupta init`, with no `config.toml`**, only `--help`,
`--version`, `init`, `install` and `doctor` run. Any other command
prints one line on stderr, no traceback, and exits **2**; `draft gate`
exits **3**, because it checked nothing and a hook that runs it must
block rather than pass. An installed package is told to run
`chitragupta init` or to set `CHITRAGUPTA_PROJECT` to a project folder;
a git checkout is told to `cp config.toml.example config.toml`. A
`CONFIG_PATH` or `CHITRAGUPTA_PROJECT` that names nothing is said as
what it is. The two installs are told apart by a `pyproject.toml` beside
the package, which a wheel never carries.

## 🧱 Structured output (`--json`)

A command that takes `--json` prints one JSON document on stdout,
`indent=2`, and nothing else; whatever text mode writes to stderr still
goes to stderr. The three long-running writers, `corpus sync`, `enrich` and
`draft book assemble`, print [JSON Lines](#-json-lines-corpus-sync-and-enrich)
instead. Every document carries an envelope, the fields that say
what produced it:

| Key | Type | What it holds |
| --- | --- | --- |
| `verb` | string | the command's path in the help tree, such as `review agenda` or `review verbatim scan`; it names the document's shape |
| `command` | string | the invocation that reproduces it, built from the arguments the command ran with (see below) |
| `version` | string | the chitragupta version that ran: this checkout's `pyproject.toml` when run from a checkout, the installed distribution's otherwise, `unknown` when neither can be read |
| `notes` | list of strings | every line text mode writes to stderr as a note while the command runs (a skipped render, a private-use character set aside), verbatim, leading spaces included, in order; `[]` when there are none. Log records are not notes |

`command` is canonical: the same arguments give the same string,
however they were typed. It is `python -m chitragupta.<layer> <verb>`,
then the positionals as given (a relative path stays relative), then
the options in the order `--help` lists them, not the order typed, then
`--json`, always, since that is the run that prints the document. An
option at its default is left out, because `version` says which default
applied, and so are a flag that is off and an option given no value:
`review verbatim scan` at its default `--min-run` of 8 records no
`--min-run`, as it records no `--gap 1`. Two writes are never in it: `review
agenda`'s `--accept`, recorded in the acceptance file instead, and the
`--baseline` of an agenda or digest comparison in the report that run
files, which names the run that regenerates it. Values are quoted for a
POSIX shell. A review aid's Markdown report shows the same string on its
`- Command:` line. Before 7.4.5 each aid built its own, and most
recorded `--json` only when the run printed JSON; 7.4.5 recorded
`--min-run 8` in every scan's.

A review aid's document, printed and filed, opens with `notice`,
`aid`, `verb`, `draft`, `command` and `version`, then the aid's own
findings, and ends with `notes`. The two shapes of it:

- **The filed `.json` sibling**: the opening fields, the findings,
  `notes`. It is what a later `--baseline` run reads.
- **What `--json` prints**: the same document with this run's own keys
  between the findings and `notes`: `written` on every filing aid, and
  `accepted_now` and `unaccepted_now` on the agenda's worklist (see
  [the agenda](#-chitragupta-review-agenda)).

`review agenda` and `review digest` open their findings with `view`:
`report`, or `recheck` for a `--baseline` comparison. Their filed
`.json` is always a `report`; one filed before 7.6.1 has no `view`, and
still reads as a `--baseline`.

`notes` in a filed `.json` holds the notes written before it was
filed, and the printed `notes` every note of the run. No document
carries a timestamp, so two runs over unchanged inputs print the same
bytes.

Every other document opens with `verb`, `command` and `version`, then
the command's own keys in their usual order, and ends with `notes`. Four
are printed with their keys sorted, so the envelope's keys land where
they sort: `draft spec align`, `draft unit contract`, `draft unit
status` and `draft tldr show`. Seven have more to say:

- **`corpus discover`** opens its own keys with `view`, which names the
  shape: `list`, `topic`, `search`, `paper`, `why`, `groups`, `hops`,
  `clusters`, `path` or `compare`.
- **`corpus ledger`** opens its own keys with `view` too: `summary`,
  `item`, `items`, `found`, `collections`, or `no_ledger`, which holds
  the instruction text mode prints and exits 0. Each row carries the
  paper's `title`, `null` when it has none, and its `authors`, each
  "Given Family", `[]` when the bib gave none; `collections` lists each
  collection as data, `slug`, `display`, `papers` and `parsed`, beside the
  `lines` text mode prints. The summary carries `last_synced`, the
  latest row's, `null` for an empty ledger. `items` echoes `find`,
  `field`, `author`, `sort` (the one applied) and `desc`; `found`, the
  `--grouped` view, holds `citekeys` and `titles` (rows), `authors`
  (`name`, `papers`), each cut to `limit`, and `counts`, each group's
  full size.
- **`corpus citations`** opens its own keys with `view` too: `network`,
  `fields`, `paper`, or `no_network`, which holds the `message` text
  mode prints and exits 0. `network`, `fields` and `paper` carry
  `fields`, the filters deduced from the network's attributes, each with
  its `kind`, how many papers have a value (`known`), and its range or
  its choices. A paper's `values` leave an unknown value out.
- **`draft gate`** prints one entry per file in `files` and, when no
  key is citable, why in `problem`. `--json` may come anywhere among
  the files, and replaces the report lines rather than following them.
- **`draft retrieve search` and `evidence`** print the hits, or the
  passages, and where `--log` recorded the call (`logged`, or
  `log_error`). Their stderr notes are the same in both modes. `search`
  also prints `terms`, the words it ranked on: the query's own, then
  any that acronym expansion or spelling correction added.
- **`draft dossier versions`** holds its snapshots in
  `dossier_versions`; until 7.4.4 it printed them as a bare array.
  Since 9.16.1 each entry's `has_dossier` says whether it holds a copy
  of the dossier, which `dossier rollback` needs. Since 9.21.0 it lists
  every snapshot, `agent-run` checkpoints included, adds `hidden` (how
  many of those the text hides without `--all`), and each entry carries
  `taken_by`, plus `phase`, `skill`, `harness` and `session`, which are
  `null` on a snapshot that recorded none.
- **`draft diff`** prints the report it files as `<stem>.diff.json`,
  byte for byte, so its `notes` are those written before the report
  was filed; a redline's notes come after.

A command that writes a file prints what it wrote, never the file's
content: `draft evidence` the sidecar's `path` (`null` when nothing is
quoted), `draft render` its `output`, `draft dossier export` its
`archive`, `draft registry build` the registries `written` and its
`index` and `pages`, `draft registry index` its `report`, `figure sync`
each file's `outcomes`, and `figure look` its `look`, `page` and the
draft's `pdf`. The lines `draft registry build` and `figure look` print
on stdout as each write lands (`Wrote ...`, `wrote ...`, and `draft
render`'s refusal line when `figure look --draft` cannot render the
draft) go to stderr under `--json`, in the same order, since stdout is
the document's. `figure look` holds its `[figure-look]` notes in
`figure_look_lines` as well as in `notes`, and that refusal line's text
in `render_refused` (`null` when the draft rendered, or none was named),
so a reader of the document alone sees why `pdf` is `null`.

### 🚫 A refusal under `--json`

When a command refuses under `--json` (a missing draft, no ledger yet,
flags that do not combine), stdout carries a refusal document, where
until 7.4.6 it carried nothing. The exit code is the one text mode
gives:

```json
{
  "verb": "review agenda",
  "command": "python -m chitragupta.review agenda content/drafts/nope.md --json",
  "version": "7.4.6",
  "refusal": {
    "reason": "not_found",
    "message": "No such draft: content/drafts/nope.md",
    "exit_code": 1
  },
  "notes": []
}
```

The envelope is the one the command's result would have carried, so
`command` is canonical here too. `refusal.message` is the sentence text
mode prints, without its prefix. `notes` holds the notes written
before the refusal. `refusal.reason` is one of `refused`, `not_found`,
`outside_project`, `usage`, `conflict`, `tool_missing`,
`writer_busy`, `command_removed`, `no_ledger`, `stale_ledger`,
`unreadable_ledger`, `write_scope`, the scope guard's refusal of a
write the webapp agent's scope does not cover
([APPROVAL-MODEL.md](APPROVAL-MODEL.md)), `not_written`, a
multi-file write that failed before anything was written, and
`record_unreadable`, a `review agenda --accept` or `--unaccept` that found
the draft's acceptance record unreadable and would not rewrite it. A refusal
document is the only document with a `refusal` key, so that key tells
it from a result. A review aid's
refusal is this document too, without the aid's `notice`, `aid` and
`draft`.

| Mode | stdout | stderr | Exit |
| --- | --- | --- | --- |
| text | as before: nothing, or the sentence, for the commands that print their refusals on stdout | the sentence, with the command's own prefix | unchanged |
| `--json` | the refusal document, `indent=2`, and nothing else | the same sentence with the same prefix, whichever stream text mode uses | unchanged |

These are not refusals, and print as before under `--json`:

- **A command line argparse cannot read** (a missing argument, an
  unknown flag): the usage on stderr, exit 2, nothing on stdout. No
  `command` can be built from it.
- **A verdict**, such as findings or a failed check: the document, with
  the verdict's exit code. `draft dossier status <draft>` with no
  dossier is one: its entry, exit 1. So is `draft carry --apply` that
  committed with a file still to be placed: its document, exit 3.
- **A failure after the document has printed**: `draft diff --format
  pdf`'s failed redline, or a review aid's failed filing, leaves the
  document it already printed as the only one, the sentence on stderr.
- **A failed `discover --out` write**: the view's `out_error`, exit 1.
- **An uncaught exception**, which is a bug: a traceback on stderr, exit
  1, nothing on stdout.

`review support` without the `enrich` extra is a refusal that exits 0,
as its text does: under `--json` it prints a `tool_missing` document.

### 📡 JSON Lines: `corpus sync` and `enrich`

`corpus sync --json`, `enrich --json` and
[`draft book assemble --json`](#-chitragupta-draft-book) run for minutes,
so they print one JSON object per line on stdout while they work, each
written whole
and flushed, rather than one document at the end. Every line opens
with `kind`:

| Line | When | Fields after `kind` |
| --- | --- | --- |
| `start` | first, before the write lock is taken | `verb`, `command`, `version` |
| an event | while the run works, as text mode prints its line | the event's own fields (below) |
| `result` | last, when the run finished | the payload: `verb`, `command`, `version`, the command's own keys, `notes` |
| `refusal` | last, when the run refused | `verb`, `command`, `version`, `refusal`, `notes`, as [a refusal document](#-a-refusal-under---json) |
| `interrupted` | last, on Ctrl+C or SIGINT, or Ctrl-Break on Windows | `detail` |
| `error` | last, on an uncaught exception | `message` (`Type: text`); the traceback follows on stderr |

Exactly one of the last four ends the stream; read lines until one
arrives. The exit code is text mode's in every case, and 130 after
`interrupted`. SIGTERM and SIGKILL end the process with no last line.
`result` is the `--json` document the command would print in one piece,
with `kind` first; `refusal` is a refusal document with `kind` first.
The two refusals of `sync` are `writer_busy` (exit 2) and `conflict`
(the prune refused for a bib file that read as empty); `enrich` adds
`no_ledger` and `refused` (a `--for-draft` scope, exit 3).

The events of `corpus sync`:

| `kind` | Fields | Text mode's line |
| --- | --- | --- |
| `notice` | `channel` (`report` or `note`), `text` | `text`, verbatim |
| `bib_reading` | `path` | `Reading bibliography from ...` |
| `bib_found` | `count` | `found N bibliographic item(s)` |
| `parsing` | `count`, `workers` | `parsing N document(s) with W workers` |
| `progress` | `done`, `total`, `citekey`, `outcome` (`parsed`, `failed` or `backend_unavailable`) | none on stdout; the `[k/N]` line on stderr |
| `parsed`, `no_pdf`, `stale`, `pruned` | `citekey`, and `detail` but for `parsed` | one per document |
| `interrupted` | `detail` | the `interrupted -- ...` line; it is also the last line |

The events of `enrich`: `notice` as above (`Target:`, `Corpus:`, a
stage's own reports and warnings), `stage` (`name`) as a stage starts,
`progress` (`stage`, `done`, `total`, `item`) for each of `docling`'s
`[k/N]` lines, `embed_reached` (`position`, `total`, `citekey`) and
`embed_done` (`outcome`, `chunks`) for each document `embed` reaches,
`stage_result` (`name`, `status`, `detail`) as a stage ends, and
`interrupted` from a worker pool. The events of `draft book assemble`
are its `notice`s and one `assemble_step` (`step`) each time a step
starts and each time it ends.

`progress` lines arrive in the order documents finish, which differs
from run to run under a pool; `parsed` lines follow the pool, in the
bib file's order. Key by `citekey`, never by position. Everything else,
but the result's `parse_elapsed`, is the same for two runs over
unchanged inputs. A `notice` is a line on stdout and is not repeated on
stderr; stderr keeps the log records it has in text mode (the
warnings, errors and `[k/N]` lines), a refusal's sentence, and a
traceback. `logs/pipeline.log` is unchanged. On a Windows console a
line may end `\r\n`.

```console
$ chitragupta corpus sync --json
{"kind": "start", "verb": "corpus sync", "command": "python -m chitragupta.corpus sync --json", "version": "7.6.0"}
{"kind": "bib_reading", "path": "/home/you/thesis/papers/bibliography.bib"}
{"kind": "bib_found", "count": 5}
{"kind": "parsing", "count": 5, "workers": 2}
{"kind": "progress", "done": 1, "total": 5, "citekey": "...", "outcome": "parsed"}
...
{"kind": "result", "verb": "corpus sync", "command": "python -m chitragupta.corpus sync --json", "version": "7.6.0", "bib_file": "/home/you/thesis/papers/bibliography.bib", "found": 5, "parsed": 5, ..., "notes": []}
```

### 📐 Schemas

Every document has a JSON Schema (draft 2020-12) under
`assets/schemas/`, shipped in the wheel and generated from the types
the core declares for it. The path is the `verb` with each space a
slash: `assets/schemas/corpus/ledger.schema.json`,
`assets/schemas/draft/dossier/status.schema.json`,
`assets/schemas/doctor.schema.json`. The files that belong to no verb
are `refusal.schema.json`, the [refusal document](#-a-refusal-under---json)
every command prints; the files under `api/`, each the body of a webapp
route no command prints (`api/status.schema.json` for `/api/status`,
`api/refusal.schema.json` for the bare `{"refusal": {...}}` body a
route answers with when it refuses, and the agent, editor, confirmation
and job routes' bodies); and the files under `webapp/`: one event of
the agent stream, one line of a job, and the read and write views the
webapp's forms are built from. The webapp's `/api/corpus/ledger`,
`/api/draft/retrieve/search`, `/api/draft/dossier/list`,
`/api/draft/dossier/status`, `/api/draft/tldr/show` and
`/api/draft/figures` answer with the documents `corpus ledger`, `draft
retrieve search`, `draft dossier list`, `draft dossier status`, `draft
tldr show` and `draft figures` print under `--json`, refusals included,
so their schemas are those commands'. So do `/api/draft/dossier/outline`,
`/api/draft/gate`, `/api/review/synthesis`, `/api/draft/spec/status`,
`/api/draft/spec/show` and `/api/draft/unit/status`, for `draft dossier
outline`, `draft gate`, `review synthesis` (never with `--write`),
`draft spec status`, `draft spec show` and `draft unit status`.
`webapp.schema.json` is `webapp --json`'s document, which names the
webapp's runtime folder and serves nothing;
`running` is true when its `server.json` names a live process and the
server's lock is held, and then `port` and `url` say where it serves
(never with the token, which only the launch file holds). `init` and
`install` print no document and have no schema.

Beside each schema sits a parameter spec, `<verb>.params.json`: one
per command, `init` and `install` included, generated from the
command's parser. It lists each positional and option with its flag,
kind, choices, default and help. The webapp draws a command's form
from it, and its server validates what the form sends, never the spec.
An option whose default comes from `config.toml` records
`"default_from": "config"` instead of a value.

What one file describes:

- **The document `--json` prints**, envelope included, its properties
  in the order the document prints its keys (the four sorted documents
  aside). `verb` is a `const`, so a document names its own schema, and
  `required` lists every key the document always has.
- **Every shape a command prints.** Where there are several (`corpus
  ledger`, `corpus discover`, `corpus citations`, `review agenda`,
  `review digest`), the
  root is an `anyOf` of them, and each shape's `view` is a `const`
  that tells them apart.
- **One line**, for `corpus sync` and `enrich`: an `anyOf` of the
  `start` line, each event and the four last lines, each with its
  `kind` a `const`. Validate a stream line by line.
- **A success only.** A reader tells a refusal by its `refusal` key and
  validates it against `refusal.schema.json`.

Every object is closed (`additionalProperties: false`): a key the
schema does not declare fails it. `title` names the root type, and
`$defs` holds the nested types under their names in the core.
`$id` is `urn:chitragupta:schema:` and the path without its suffix,
`urn:chitragupta:schema:corpus/ledger`, and carries no version: a
document's `version` says which release printed it, and that release's
wheel holds the schemas it matches. Every field is typed: no schema
has a `{}` that allows any value, and `tests/cli/test_schema_census.py`
fails if a command's document gains one. A field whose
`description` says it holds lines for a person is text, not data: its
wording may change in any release.

```bash
chitragupta corpus ledger --json > ledger.json
python -c "import json, jsonschema; jsonschema.validate(json.load(open('ledger.json')), json.load(open('assets/schemas/corpus/ledger.schema.json')))"
```

The test suite holds the schemas to the documents. Every document a
command prints under `--json` during the tests, refusals included, and
every line of a `corpus sync` or `enrich` stream is validated against
its file, and one that does not match fails the test that printed it,
naming the verb, the JSON path and the rule it broke
(`tests/document_schemas.py`). A review aid's filed `.json` is checked
against its verb's file less `written`, `accepted_now` and
`unaccepted_now`, the keys the
aid adds only after filing. The CLI validates nothing at run time: the
command prints what the core built, and the tests are what prove that
matches the schema. The webapp's page is the one reader that checks
at run time: it validates every body it fetches with validators
generated from these files, built from the same release as the server.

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

A release's version is the highest class among all its changes, so a
new `view` that arrives with a new option is a MINOR release, though
its schema change alone is a PATCH.

## 🌐 Where each command lives in the webapp

124 of the 134 commands and modes have a route in the webapp; 10 do not,
and each line says why. A test renders this table from the parity census
in `tests/feature-parity/`, and fails when the two differ. The page's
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
| `draft paper` | nothing | `GET /api/paper` |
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
| `draft dossier declare-author` | authored content, after a confirmation | `POST /api/draft/dossier/declare-author` |

## ⌨ Every command and flag

Defaults shown are the value used when the flag is omitted. Examples
use the console script; `python -m chitragupta.<layer> <verb>` reaches
the same command. Activate `.venv-full` first. The scheduling and
environment-variable sections spell out `.venv-full/bin/python`
because a cron job or systemd unit has activated nothing.

Run `chitragupta --help` for every layer and verb, and
`<command> --help` (for example `chitragupta draft gate --help`) for
every flag. Help works in any directory, with or without a
`config.toml`; where a default comes from the config, help shows the
shipped one.

Three commands set a project up rather than work in one: `init`,
`doctor` and `install`. [PACKAGING.md](PACKAGING.md) has the design
behind them.

### 🏗 `chitragupta init`

Scaffolds a project directory: `config.toml` (from
`config.toml.example`), `.claude/`, `papers/`,
`content/{drafts,dossiers,specs,review,rendered}/`, `assets/`, the
prose docs, and every harness's folders (`.codex/`, `.agents/`,
`.opencode/`) with chitragupta's terminal policy in each harness's
config. A config that already exists gets the policy only if you say
yes when asked, on a terminal. Exits `1`, writing nothing, when the
source files are missing or the target is unsafe.

| Flag | Default | What it does |
| --- | --- | --- |
| `[DIR]` | `.` | Where to write the project |
| `--force` | off | Overwrite existing files, named one by one |
| `--dry-run` | off | Print the tree that would be written; write nothing |

### 🩺 `chitragupta doctor`

Probes and reports: OS binaries, the optional `pdflatex` and `ripgrep`,
the enrich extra, torch against the GPU driver, a competing
distribution, the hook launchers, the terminal policy each harness's
config carries, the security log and any hook failure it records,
OpenCode's skill copies, the PDF fonts, and whether the webapp is built
(and, in a checkout, older than `frontend/src/`). Takes
one flag, `--json` ([Structured output](#-structured-output---json)),
installs nothing and always exits `0`. It runs with no project too:
every check above reads nothing from one, and the approval-log check is
replaced by one `[project]` line, `no project yet: run chitragupta init`
(a checkout is told to copy `config.toml.example` instead).

### 🔧 `chitragupta install`

Installs one optional feature. Takes one stage name, and exits with the
first failing step's code.

| Stage | What it does |
| --- | --- |
| `os-deps` | Runs the script's `os-deps` stage (needs root) |
| `enrich` | Installs the `enrich` extra, pinned to the running version, then reinstalls torch from a wheel index matching the GPU driver when the default wheel would run CPU-only. Without bash the GPU step is skipped with a note |
| `images` | The same two steps for the `images` extra |
| `all`, `dev-deps`, `python-deps`, `gpu-torch` | Refused by name; prints the command that reaches them instead (exit `1`) |

`install`, like `init` and `webapp`, is a person's to run: an agent in a
project's terminal policy is refused it ([LLM-AGENTS.md](LLM-AGENTS.md)).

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
| `--agent claude\|codex\|opencode` | the one harness the project is set up for | The agent harness the webapp runs. A project `chitragupta init` made is set up for all three, so it needs this flag. Codex needs 0.173.0 or later, OpenCode 1.19.6 or later with ripgrep |
| `--json` | off | Print the paths of the project's private runtime folder and its files, and exit without serving |

### 🔄 `chitragupta corpus sync`

Bibliography -> ledger -> parsed text. **Needs the venv.** Takes the
write lock, so only one run at a time; a second run exits **2** rather
than waiting.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `--reparse` | off | Re-extract every PDF, ignoring the ledger's record of what is already parsed. For when output is recorded as fine but you have reason to doubt it |
| `--remove-stale` | off (report only) | Delete ledger rows for citekeys no longer in the bib file. Without it they are only *reported* |
| `--json` | off | Print [JSON Lines](#-json-lines-corpus-sync-and-enrich): the run's events, then its result |

```bash
chitragupta corpus sync
# chitragupta corpus sync --reparse
# chitragupta corpus sync --remove-stale
# chitragupta corpus sync --reparse --remove-stale

# Exit codes: 0 = clean, 1 = documents this host could not parse,
#             2 = another run holds the lock,
#             3 = everything parsed, but the bibliography has a hole in it.
```

The exit code is the whole API an unattended caller has. The two
nonzero completion codes split by *remedy*:

- **1**: this host could not produce documents it was asked for: a
  parse failure in this run, a deterministic one left by a previous run
  (not retried, so it stays nonzero until you deal with it), or the
  parse backend being unavailable. The remedy is on this machine.
- **3**: everything asked for was parsed, but the bibliography
  promises something that is not there: the bib file yielded no
  references against a non-empty ledger, a PDF it points at is missing
  or unreadable, two entries share one citekey, the BibTeX parser
  dropped an entry (usually unbalanced braces), or a citekey was
  skipped because it cannot be a filename. The remedy is in the bib
  file or on the disk it points at.

`1` wins when both hold; `!= 0` means "anything went wrong". After a
dropped entry or unusable citekey, `--remove-stale` deletes nothing and
prints `Refusing to prune: ...`, since the run read less than the bib
file holds. A shared citekey is named in a `WARNING` and *none* of its
entries is synced, because the pipeline does not guess which paper the
key means. An entry type outside BibTeX's standard list (`@software`,
`@online` and the rest of biblatex's) is ignored by design, silently.

Three of the summary's `no-PDF breakdown` reasons set the exit code:

| `no-PDF breakdown` reason | Exit | Why |
| --- | --- | --- |
| `PDF path no longer exists on disk` | **3** | The bib file claims a PDF the disk does not have. `chitragupta/core/corpus/bib_reader.py` calls it "a silent data-loss failure". Fix the path, or drop the `file` field |
| `PDF is on disk but could not be read` | **3** | Permissions, or a failing device. The file is there, so fixing the path is *not* the remedy; check the mode, the mount, the disk |
| `PDF path resolves outside the bib file's own directory` | **3** | The bib file claims an attachment this corpus will not open (see below). Move it beside the `.bib`, point `[bib] path` at the tree it is really in, or drop the `file` field |
| `no file field in bib entry` | 0 | An item with no attachment saved. An ordinary state of a bibliography |
| `non-PDF attachment only` | 0 | Typically an HTML snapshot saved instead of the PDF. Invisible to retrieval, but not a hole |
| `malformed file field` | 0 | This project could not parse the `file` field's `Desc:path:mimetype` shape |

There is deliberately no flag to suppress the first three; fix the path
or drop the `file` field.

#### 📎 Why an attachment has to live beside the bib file

A `.bib` export is data someone else's tool wrote, and its `file` field
may name any file on the host. Without a limit, `/etc/passwd` or
`~/.ssh/id_rsa` could be parsed into `content/parsed/` and quoted into
a draft. So an attachment is accepted only where it *resolves* inside
the directory the `.bib` lives in (`papers/` by default, or wherever
`[bib] path` points); the refusal names the path on stderr. Symlinking
the whole of `papers/` elsewhere is fine; symlinking a subdirectory of
it (to a Zotero storage directory, say) is refused. Point `[bib] path`
at the real location instead.

The same rule applies on the way out. A ledger row whose `parsed_path`
does not resolve inside `content/parsed/` reads as having no parsed
text: `search`, `evidence`, `tldr`, `verbatim` and the enrichment
stages decline it, and the next `corpus sync` re-parses it. Both path
columns are stored relative, so moving a project or its `content/`
directory re-parses nothing ([MIGRATION.md](MIGRATION.md)).

### 🧾 What else still references a citekey you are about to remove

Whenever a run has stale citekeys to report (in report-only mode, and
again just before `--remove-stale` deletes anything), `sync` names what
else in the corpus and enrichment layers still points at each one:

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
Drafts and dossiers are the drafting layer's, so sync does not read
them: it records the stale keys in the ledger, and
`chitragupta draft dossier status --all` lists every draft citing one,
as `missing` or `renamed`, before the prune as well as after it. That is
the list to act on; topic hits expire at the next enrichment run.
Citekeys match exactly. A class that could not be scanned (no
`content/chroma/`, no `enrich` extra, a truncated file) gets a `NOTE:`
line rather than a silent zero.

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
reported as `same PDF as a, b`, never guessed to be a rename. The stale
line names the new key, in report-only and `--remove-stale` runs alike:

```text
  stale   lehner_pattern_2023-1 (no longer in bibliography.bib; renamed to lehner_pattern_2023, same PDF)
```

`sync` writes two things to the ledger, and nothing else:

- `renames`: each `old -> new`, recorded **before** `--remove-stale`
  can prune the old row, so the mapping outlives it.
- `stale_citekeys`: every key the last whole read of the bib no longer
  has.

Nothing is recorded from a read that lost entries, for the reason
`--remove-stale` refuses on one. `sync` never opens a draft or a
dossier; the drafting layer reads both tables to report and swap the
keys
([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-swapping-a-renamed-citekey)).

### ♻ When `sync` re-parses a document it already parsed

A PDF whose bytes haven't changed is not re-parsed. The one exception:
a `parsed` document whose passage sidecar is missing or unreadable is
parsed again, so a `.txt` or sidecar deleted or damaged by hand is
restored. An *empty* sidecar is what a parse that found no prose writes,
and does not trigger a re-parse. It costs one parse each, once
([PERFORMANCE.md](PERFORMANCE.md)); `--reparse` forces all of them now.

### 🗄 `chitragupta corpus ledger`

Read-only view of the corpus layer. **Takes no lock**, so it works while
a sync is running. With no flags it prints a summary.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `--list` | off | List every item |
| `--status STATUS` | -- | List only items with this status: `parsed`, `no_pdf`, `discovered`, `parse_failed` |
| `--citekey CITEKEY` | -- | Show one item in full |
| `--collections` | off | List every collection the corpus holds, with its slug path, display path, paper count and parsed count, and stop |
| `--collection PATH` | -- | List only items in this collection or one beneath it: a slug path or a `/` display path. An unknown or ambiguous one exits 2 |
| `--find TEXT` | -- | List only items where every word of TEXT is in the field `--in` names, ignoring case and braces |
| `--in FIELD` | `all` | What `--find` searches: `citekey`, `author` (one author's name), `title`, or `all`, where each word may match any of the three |
| `--author NAME` | -- | List only this author's items, by the exact "Given Family" name a row's `authors` holds |
| `--sort COLUMN` | `match` with `--find`, else `citekey` | Order the list by `match`, `citekey`, `title`, `authors`, `year` or `status`; ties fall to the citekey and a missing value sorts last |
| `--desc` | off | Reverse the order |
| `--grouped` | off | With `--find`: the matching citekeys, authors and titles as three groups, each counted, the `found` view |
| `--limit N` | 5 | With `--grouped`: show at most N of each group |
| `--json` | off | Machine-readable output, with `view` naming its shape ([Structured output](#-structured-output---json)) |

```bash
chitragupta corpus ledger
# chitragupta corpus ledger --list
# chitragupta corpus ledger --status parse_failed
# chitragupta corpus ledger --status no_pdf
# chitragupta corpus ledger --citekey talasila_composable_2025
# chitragupta corpus ledger --collections
# chitragupta corpus ledger --collection digital-twin
# chitragupta corpus ledger --find "digital twin" --in title --sort year --desc
# chitragupta corpus ledger --find synchron --grouped
```

`--find`, `--author` and `--sort` combine with `--status` and
`--collection`, which narrow the rows first. `match` ranks a citekey
equal to the query first, then one starting with it, then a title
holding the whole query, then an author's name holding it.

Exits `0` with no ledger yet, or one that needs a sync to migrate it,
printing the instruction (under `--json`, the `no_ledger` view). Exits
`3` with the cause on stderr when SQLite will not read the ledger (an
interrupted write's journal, a lock held past the timeout, a damaged
file). A stale ledger still exits `0` here, unlike the gate.

Collections come from a bib written by chitragupta-importer
([ZOTERO.md](ZOTERO.md#-keeping-your-collections-optional)); without
them `--collections` prints nothing and says why. `--collections` prints
each collection's slug path, display path, paper count and parsed
count, counting the papers beneath it. `--collection` takes a slug path
or a `/` display path, and a parent selects everything beneath it. A
value that names no collection, or several, **exits 2** with the choices on stderr.

### 🏷 `chitragupta corpus topics`

Read-only view of which papers matched each of your seed topics.
**Takes no lock and needs no venv**, though what it reads is written by
`chitragupta enrich --stages seed-topics`. With no flags it prints every
topic.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `--topic PHRASE` | -- | Show only this seed topic's papers |
| `--json` | off | Machine-readable output ([Structured output](#-structured-output---json)) |

```bash
chitragupta corpus topics
# chitragupta corpus topics --topic "digital twin"
```

Exits `1` when no report has been written yet, or when `--topic` names a
phrase the report does not hold. A report that is not valid JSON (a
truncated write, say) also exits `1`, with one line on stderr naming the
file and nothing on stdout. A paper is listed under every topic it
matched, and the papers that matched none are listed too. See
[CONFIG.md](CONFIG.md#-seed-topics-organising-the-corpus-by-phrases-you-wrote).

### 🕸 `chitragupta corpus discover`

Resolve a phrase to a topic the corpus has, list a topic's papers and
linked topics, or invert the question with `--paper`. **Takes no lock.**
The relations come from `content/topic_graph.json`, written by
`chitragupta enrich --stages topic-graph`.
[TOPIC-DISCOVERY.md](TOPIC-DISCOVERY.md) explains each relation and the
resolution ladder; [EXPLORE-CLI.md](EXPLORE-CLI.md) walks the views.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `PHRASE ...` | -- | A topic to look up: a known label, a near-miss, or any free phrase. Omitted, every topic is listed |
| `--paper CITEKEY` | -- | Show this paper's topics instead of resolving a phrase |
| `--groups N` | -- | Cut the stored merge tree into as close to N groups as it allows. Composes with `--json` only; exits `2` below one, `1` when the artefact stores no hierarchy |
| `--compare TOPIC TOPIC ...` | -- | Compare two to six topics: shared citekeys, bridge papers, and the edges among them. Composes with `--json` only; exits `2` past six topics, `1` when the phrases collapse onto fewer than two topics |
| `--clusters` | -- | The stored MCL partitions of both edge families and where they disagree. Composes with `--inflation` and `--json` only; exits `1` when the inflation has no partition or the artefact predates the field |
| `--inflation X` | `2.0` | Which stored inflation `--clusters` reads (1.2 to 4.0 by 0.1) |
| `--path TOPIC TOPIC` | -- | The strongest chain between two topics over one family, each hop with its evidence. Requires `--family`; "no path" exits `0`. Composes with `--json` only; exits `1` when the artefact predates the matrices |
| `--family F` | -- | `overlap` or `semantic`, never one fused weight. Required by `--path`; optional on `--hops` |
| `--why TOPIC TOPIC` | -- | Why there is no overlap edge between two topics, with the stored threshold. Composes with `--json` only; exits `1` when a name resolves to no topic or both to the same one |
| `--hops N` | -- | With a phrase: the topic's neighbourhood as rings by hop distance. `N` is a positive count or `all`; add `--family F` to walk one family |
| `--origins LIST` | every class | Only topics of these origins: `seed`, `keyword`, `corroborated`, `emergent`. **`seed` and `keyword` each include the corroborated topics**, so `corroborated` alone asks for that intersection. Composes with every view; `--path` refuses a narrowing `--origins` (exit `2`). Exits `1` on an unknown class |
| `--json` | off | Machine-readable output |
| `--out FILE` | -- | Also write the topic view as a Markdown overview: papers, linked topics, and verbatim member-paper snippets |
| `--k N` | `5` | Results to show when falling back to paper search. With `[retrieval].spelling_correction` on, that search notes any correction on stderr |

```bash
chitragupta corpus discover
# chitragupta corpus discover "digital twin"
# chitragupta corpus discover "digital twin" --out overview.md
# chitragupta corpus discover --paper kritzinger_digital_2018
# chitragupta corpus discover --compare "digital twin" "physical twin" "application"
# chitragupta corpus discover --path "digital twin" "devops" --family overlap
# chitragupta corpus discover --origins emergent
```

Exits `1` when the graph artefact is missing (naming the stage to run),
when `--paper` names a citekey in no topic, when a phrase resolves
nowhere and even the paper-search fallback finds nothing, and when an
`--out` target cannot be written. The write failure goes to
**stderr**, after the view has printed, so check the exit status.

When the resolution degraded (a model that would not load, a reranker
skipped), the text opens with a `note:` line; under `--json` the topic
view and the paper-search fallback carry the same text as `note`, their
last key before `notes`; the other views' JSON leaves it out.

### 📑 `chitragupta corpus citations`

Show the papers your corpus cites and the papers that cite it.
**Takes no lock, needs no venv and no network connection.** It reads
`citation-network.gexf`, an optional file beside your bibliography that
`chitragupta-importer` writes
([ZOTERO.md](ZOTERO.md#-building-the-citation-network-optional)). Without
the file it prints how to build one and exits `0`.
[web/EXPLORE.md](web/EXPLORE.md#-citations-what-your-corpus-cites-and-what-cites-it)
shows the same network in the webapp.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `--filter NAME:VALUE` | -- | Show only papers whose attribute has this value. Repeatable; the grammar is below |
| `--find TEXT` | -- | Show only papers that hold every word of `TEXT` in their ID, name, title or other text |
| `--missing` | off | Papers outside your corpus, most linked to it first. Leaves out one that may be your own under another record |
| `--influential` | off | Your corpus papers, most cited first |
| `--fields` | off | List what this network can be filtered and sorted by, and stop |
| `--paper ID` | -- | Show one paper in full, by its citekey or OpenAlex ID: its values, what it cites and what cites it |
| `--sort NAME` | most corpus links first | Order by `name` or by any attribute `--fields` lists. Unknown values come last |
| `--desc` | off | With `--sort`: highest first |
| `--json` | off | Machine-readable output ([Structured output](#-structured-output---json)) |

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
attributes of the papers in the network, and gives them along with the
network. An attribute that a later importer adds is a filter at once.
`--fields` prints the names and values yours has, with at most the eight
most frequent values of each; `--json` lists them all. Some of its lines
for the same network:

```console
$ chitragupta corpus citations --fields
corpus_links  range  0..4  (11 of 11 papers)
kind  choice  external 6, corpus 5  (11 of 11 papers)
cited_by_count  range  4..1840  (10 of 11 papers)
retracted  boolean  (10 of 11 papers)
work_type  choice  article 8, review 2  (10 of 11 papers)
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
chitragupta corpus citations --filter cited_by_count:10..
# chitragupta corpus citations --filter work_type:review --filter work_type:article
# chitragupta corpus citations --missing --filter year:2020.. --filter retracted:no
# chitragupta corpus citations --filter doi:unknown
# chitragupta corpus citations --influential --find "digital twin"
# chitragupta corpus citations --sort year --desc
# chitragupta corpus citations --paper W1000000001
```

A value the network does not have is unknown, never zero. A filter hides
the papers it cannot judge, and the last line counts them: `9 of 11
papers. 1 hidden: cited_by_count unknown.`

`--missing` and `--influential` set filters and a sort of their own, and
combine with `--filter`, `--find` and `--sort`. `--paper` and `--fields`
each print their own answer and ignore the other options.

When your bibliography has changed since the network was built, the
output opens with a line that says so and gives the command that
rebuilds it.

Exits `0` with no network file, and when no paper matches. Exits `1`
when the file is there but cannot be used, with the reason on stderr,
and when `--paper` names a paper the network does not hold. Exits `2` on
a filter, sort or preset the network lacks the attribute for, on a value
of the wrong kind, and on `--missing` with `--influential`. Exits `3`
when SQLite will not read the ledger. With no ledger yet, the command
still works, and corpus papers show without their titles
and DOIs.

### ✅ `chitragupta draft gate`

The hard gate: fails if a draft cites a citekey the ledger doesn't hold
as a parsed source. A key with no ledger row fails as `not found in
ledger`; one whose PDF never parsed (`no_pdf`, `discovered`,
`parse_failed`) fails naming its status.
**Takes one option, `--json`**: every other argument is a file to check.

| Argument | What it does |
| --- | --- |
| `-h`, `--help` | Show usage and exit 0 |
| `--json` | Machine-readable output, anywhere among the files; the exit codes do not change ([Structured output](#-structured-output---json)) |
| `<file> [<file> ...]` | One or more drafts to check |

```bash
chitragupta draft gate content/drafts/survey.md
# chitragupta draft gate content/drafts/*.md      # several at once

# Exit codes: 0 = every citation verified,
#             1 = at least one unresolved citekey, or a file outside content/,
#             2 = no files given, or a path that names no file
#                 (missing, or a directory),
#             3 = the ledger could not be read, so nothing was checked
#                 (also: no project, so no ledger to read).
```

A file outside `content/` is a `FAIL` for that document and the rest
are still checked, so one bad path cannot hide the others; it exits 1,
not the usage code 2, because it is a document that did not pass.

**A path that names no file is not a verdict either.** Every path is
checked first, inside `content/` or not, before the ledger is read. If
any is missing or a directory, the gate prints
`gate: no such file: <path>` or `gate: is a directory: <path>` on
stderr for each one, in argument order, prints nothing on stdout,
checks nothing, and exits 2, even when the ledger could not have been
read either. Under `--json` stdout is the refusal document, reason
`not_found`. `references`, `evidence` and `render` refuse their draft
path the same way, each under its own name.

**Exit 3 is never a verdict.** The ledger is there but could not be
read (an interrupted write's journal, another process holding the
lock, a damaged file, or one needing a sync to migrate). The gate then
checks nothing, prints nothing on stdout, and says on stderr what to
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

Append or replace a `References` section built from a draft's own cited
citekeys. Entries are IEEE-style, numbered by first appearance (the
order citeproc numbers in, so this list and the PDF agree on `[1]`),
and each ends with its citekey in a code span:

```text
[1] J. Doe and R. Roe, "A Paper," *IEEE Trans. Testing*, vol. 3, pp. 1–9, 2024. `doe_paper_2024`
```

Authors, venue, volume and pages come from the ledger's `bib_fields`
column; a row synced before that column existed degrades to title and
year until the next `chitragupta corpus sync`.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<input>` | required | The draft file (Markdown) |
| `--heading HEADING` | `References` | Heading text, e.g. `"6. References"` to match a draft's own numbered headings |
| `--json` | off | Machine-readable output: the draft and the citekeys written ([Structured output](#-structured-output---json)) |

```bash
chitragupta draft references content/drafts/survey.md
# chitragupta draft references content/drafts/thesis.md --heading "6. References"

# Exit codes: 2 = bad usage, or a draft path that names no file
#                 (`references: no such file: <path>` or
#                 `references: is a directory: <path>` on stderr; nothing
#                 read or written, before any other refusal).
```

### 🧾 `chitragupta draft evidence`

Render the **evidence sidecar** beside a draft: each cited source, and
the verbatim spans its dossier marked quotable, grouped by the section
that leans on them. `content/drafts/dt/survey.md` produces
`content/rendered/dt/survey.evidence.{md,tex,pdf}`. A sidecar is
**never committed** (`.gitignore` excludes
`content/rendered/**/*.evidence.*`), because it carries verbatim
wording from copyrighted sources.

It prints only `quote:` fields, never `claim:` or a legacy `support:`
([DOSSIER.md](DOSSIER.md)); a block with several prints each, in order,
under its source's one heading. Its universe is the draft's own citations,
so it cannot introduce a citekey, and every citekey it prints sits in a
code span the gate blanks, so it adds no citation. With no dossier or
no `quote:` it prints `no quoted evidence recorded` and exits **0**.
It reads both `[@citekey]` and `\citep{...}`, so a thesis `.tex`
fragment gets a standalone sidecar too.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<input>` | required | The draft file (Markdown or LaTeX) |
| `--format FORMAT` | `md` | Output format, passed to `render` for anything but `md`. Exactly one; a comma-separated list is a usage error (`exit 2`) |
| `--output-dir DIR` | mirrored | Write here instead of `content/rendered/<mirrored path>`; confined to `content/` |
| `--json` | off | Machine-readable output: the draft and the sidecar written ([Structured output](#-structured-output---json)) |

```bash
chitragupta draft evidence content/drafts/dt/survey.md --format pdf
# leaves survey.evidence.md beside survey.evidence.pdf -- the Markdown is
# the sidecar's own source, and the only diffable form of it

# Exit codes: 2 = bad usage, or a draft path that names no file
#                 (`evidence: no such file: <path>` or
#                 `evidence: is a directory: <path>` on stderr; nothing
#                 read or written, before any other refusal).
```

### 🗂 `chitragupta draft dossier`

The working state behind a draft: create it, inspect it, back it up,
restore it. `content/drafts/dt/survey.md` gets
`content/dossiers/dt/survey/`. [DOSSIER.md](DOSSIER.md) describes every
file in it (including the opt-in `outline.md`) and
[DRAFT-ITERATION.md](DRAFT-ITERATION.md) the design. Stdlib only, never
a gate: it takes no lock and opens the ledger read-only.

| Subcommand | What it does |
| --- | --- |
| `init <draft> --genre G` | Create the skeleton. Only adds missing files, so it is safe to re-run |
| `status <draft>` | What each file holds, the section count, and whether the corpus moved since; with an `outline.md`, which declared queries ran, returned nothing (`no evidence`) or were never issued |
| `status --all` | Corpus drift over every dossier: broken citations (including keys the last sync found stale, before `--remove-stale` prunes them), citekeys sync recorded as renamed, recorded collections that no longer resolve, and new candidates. Always exits 0 |
| `sections <draft>` | Heading -> line range, for editing one section instead of the file |
| `sections <draft> --citekeys` | The `sections.md` table derived from the draft: each heading with the citekeys cited under it |
| `outline <draft>` | Read and validate `outline.md` (sections are `##`-or-deeper headings). **Exits 1** if there's no `outline.md`, or a section declares nothing (no `brief:`, `claim:`, `queries:` or `picks:`) |
| `skeleton <draft>` | Write `outline.md` from the draft's title and headings, with no brief, claim or query. Never replaces an existing `outline.md` |
| `mark-revision <draft>` | Record a revision boundary in `retrieval.md`, so `status` totals retrieval cost per revision, and keep a numbered snapshot of the draft, its figures and its dossier's top-level files under `versions/` (skipped when neither the draft nor the dossier's files, `retrieval.md` aside, changed since a latest snapshot that holds the dossier) |
| `apply-renames <draft>` | Swap every citekey sync recorded as renamed for its replacement, in the draft, `evidence.md`, `sections.md` and `rejected.md`, and log it in `revisions.md`. A renamed key whose new key the draft cites or `evidence.md` heads leaves `rejected.md` instead of being swapped there (its row goes when it named nothing else), and is logged and printed (`dropped` in `--json`): it rejected a duplicate that no longer exists, and swapping it would list a cited paper as rejected. A paper rejected for one query and kept for another, with no rename, is left alone. Refuses, changing nothing for it, a key whose recorded renames form a cycle or whose replacement is not citable (a parsed row sync did not find stale), swaps the rest, and **exits 1** naming each refused key. Writes every file or none: a failed write (a full disk, say) changes nothing and logs nothing. **Exits 1** too, changing nothing, for a draft path that does not exist, a draft with no dossier (run `dossier init` first), or a file that is not UTF-8 text. Names the `review quotation` re-check when a renamed paper's PDF changed |
| `declare-author <draft> --author WHO` | Say who wrote the text that nothing recorded: `agents`, or a person's id. Writes to the dossier's `authorship/` folder and never to the draft. Only a person can run it ([Declaring an author](#-declaring-an-author)) |
| `snapshot <draft> --label TEXT` | Keep the draft, its figures and its dossier's top-level files as a named version (`002-sent-to-supervisor`) for `draft diff --against` and `rollback`. Always taken |
| `versions <draft> [--all]` | Every snapshot, newest first: number, date and time to the minute, who took it (`mark-revision`, `manual`, `webapp-bind`, `webapp-edit`, `before-rollback`, `agent-run`), its label, and `(no dossier)` for one that holds no copy of the dossier and so cannot be rolled back to. `agent-run` checkpoints, taken at each agent run's start and end, are hidden and counted unless `--all` |
| `stamp <draft>` | Record the draft's text digest in `scope.md`, so `status` reports `CHANGED since last stamp` after a hand edit. Run after `gate` passes, never before |
| `set-language <draft> <language>` | Record the draft's dialect (a BCP-47 tag: `en-GB`, `en-US`, `en-IN`) in `scope.md` for `draft style` |
| `acronyms-suggest <draft>` | Acronyms this draft defines that aren't in `[style].acronyms` yet. Prints only |
| `acronyms-suggest <draft> --apply` | The same, then writes them to your acronyms file. Refuses if `[style].acronyms` is unset, rather than writing into the vendored `assets/style/acronyms.toml` |
| `brief <draft> [citekey ...]` | The kept-evidence blocks for a section or citekeys, for a subagent to read. **Exits 1 if nothing resolves** |
| `check-evidence <draft>` | Advisory: a citekey with **more than one block** (readers get only the first), a block that repeats `claim:`, `relevance:` or `support:` (only the first is read), and a `claim:` that reads like one of its block's `quote:` lines with the words moved. Exits 1 only when there is no dossier |
| `discover [query]` | Read-only, across every dossier: a text query, `--paper VALUE` (a citekey or title words) or `--title WORDS` (every draft that kept, rejected or cited the paper), `--draft PATH` (one draft's rows), `--contested` (kept in one place, rejected in another), `--topic LABEL` (each member of a topic, with the drafts that kept or rejected it) or `--topics` (every topic's used (kept or cited), rejected and unused counts). Filters combine and an omitted one means all, so no argument lists every (draft, paper) pair; `--verdict` (`kept`, `rejected`, `cited` or `contested`) keeps the pairs a dossier judged that way (or a draft cites) and `--group-by` (`paper`, `draft` or `topic`) picks the row shape. A text line names the filters first and `N drafts · N kept · N rejected` closes the rows. `--limit N` caps the rows, and `total` in the JSON counts them before the cap. Contested rows, draft-row `reasons` and text-query `body` are clipped to 240 characters; paper rows are not. Rows a dossier could not give are counted on a final `unparsed: N gaps` line. Exits 2 on a usage mistake, 1 for an unknown paper or draft |
| `prune <draft>` | A **dry run** listing the `evidence.md` blocks for citekeys the draft no longer cites. Exits 0 |
| `prune <draft> --apply` | The same, and removes them by line span, from `evidence.md` only, never `sections.md` or `rejected.md` |
| `prune <draft> --citekey <key>` | Restrict to one citekey (repeatable). Exits **1** if a named citekey was refused (still cited, unrecorded, `sections.md`-only, or with more than one block) |
| `list` | Every dossier on this machine |
| `export [<name> ...]` | Bundle drafts + dossiers to a `.tar.gz`. A draft's name brings the figures its markers name, and the bundle carries the `content/tokens.jsonl` lines naming its drafts. Refuses a symlinked file |
| `restore <archive>` | Unpack a bundle. **Dry run unless `--force`**. Appends the bundle's token lines the log lacks, never overwriting the log: `tokens.jsonl: N lines to add, M already present`. `--force` is refused, writing nothing, while an unfinished carry or Undo still has a file it would write to place; the refusal names the journal, and the next carry or Undo on the draft, or the next webapp start, finishes it |
| `rollback <draft> <version>` | Put the draft, its figures and its dossier's top-level files back as a version holds them, after a `before-rollback-*` snapshot of the present state. **Dry run unless `--force`**; refuses a version with no dossier copy, and `--force` while an unfinished carry or Undo still has a file it would write to place, as `restore` does |
| `style <draft> --check` | Read-only: scan `style.md` for 8-word runs copied from the listed papers, and report each paper's `style-notes` entry as fresh, stale or missing. Prints findings and exits 0 |
| `pick [<draft>]` | Where a pick can go: `outline.md`'s sections with their pick counts (or, with no outline yet, the sections its skeleton would hold), and the draft files that have no dossier. With `--heading`, `--citekey`, `--passage` and `--digest`, also the line the pick would add. Writes nothing |
| `pick <draft> --heading H --citekey K --passage N --digest D --apply` | File that passage of `K` (its index and digest as `draft paper` prints them) under section `H` of `outline.md`, appending one line to its `picks:` that names `K`, the page and the passage's text; a repeated pick adds nothing. With no outline yet, a person's first pick writes it from the draft's headings first; an agent's is refused, and an agent's pick always asks the person first. **Exits 2** for a missing option, a digest that is not 8 to 64 hex digits, or a whole page; **1** for an index past the last passage or a paper whose text changed since the digest was read |
| `style <draft> --from <spec>` | Measure the example papers named by `<spec>` (`collection "<name>"` or a comma-separated citekey list) into `style.md`: five features, one row each. Re-running rewrites the measured rows and keeps `## Observed`, the skill's conflicts and any `low`/`high` you edited. **Exits 1**, writing nothing, for an unknown, unsafe or unparsed citekey, or when Vale is missing |

| Flag | Applies to | What it does |
| --- | --- | --- |
| `--genre GENRE` | `init` | Required: `survey`, `thesis-chapter`, `textbook-chapter`, `tutorial`, `deep-research`, `digest`, `research-paper` (which also gets a `paper.md`) |
| `--outline` | `init` | Also create `outline.md`. Opt-in |
| `--style-from SPEC` | `init` | Learn the writing style from example papers (`collection "<name>"` or a comma-separated citekey list): writes `style.md` unless one exists, adds a `- style:` line to `scope.md`, and fills an unset `language:` from the papers' dialect. Refused for the `digest` genre |
| `--figure-conventions` | `init` | Opt in to figure conventions: writes `figure-conventions.md` unless one exists and a `- figure-conventions: on` line in `scope.md`. Safe on an existing dossier. Refused, writing nothing, unless the genre (as `scope.md` records it, else `--genre`) is `survey`, `thesis-chapter` or `textbook-chapter` ([FIGURE-DRAWER.md](FIGURE-DRAWER.md)) |
| `--style-like DRAFT` | `init` | Learn the style from another draft's dossier (the papers its `style.md` was learnt from). Needs `--title`; give this or `--style-from`, not both |
| `--title TITLE` | `init` | Create mode: also write the draft file, headed by this title, and the dossier, all or nothing (an existing draft or dossier is refused, writing nothing). **Exits 2** for an empty title |
| `--topic TOPIC` | `init` | With `--title`: record the topic as a line in `steering.md`. **Exits 2** without `--title` |
| `--prepare FILE.json` | `init` | With `--title`: a JSON file `{"scope": {...}, "sections": [...]}` that fills `scope.md` (`reader`, `covers`, `does_not_cover`, `language`, `condition`, `consequence`, `question`, `key_terms`, `objections` as `[objection, section]` pairs) and writes `outline.md` from sections of `heading`, `brief`, `claims`, `queries`. **Exits 2** for an unknown key, a malformed file, or no `--title`, and for a scope or section value `dossier init` would refuse (a bad language tag, a heading line, an empty objection, an empty section); `"language": ""` means settle it later |
| `--all` | `status` | Report every dossier. Mutually exclusive with a draft path |
| `--steps` | `status` | The draft's genre steps as a checklist, each task done, pending or not used. A scope, outline or evidence stage you have filled in but not run prints as `[/] N. Label, <state>, filled in, not run yet` |
| `--json` | `status`, `versions`, `apply-renames`, `sections`, `outline`, `brief`, `acronyms-suggest`, `check-evidence`, `discover`, `list` | Emit JSON, for `draft-reviser` rather than a terminal ([Structured output](#-structured-output---json)) |
| `--from SPEC` | `style` | The example papers: `collection "<name>"` or a comma-separated citekey list |
| `--check` | `style` | Scan instead of measure; mutually exclusive with `--from` |
| `--json` | `init`, `mark-revision`, `snapshot`, `stamp`, `prune`, `set-language`, `restore`, `rollback`, `style`, `skeleton`, `declare-author` | Print what the command wrote as JSON; it writes the same files either way |
| `--label TEXT` | `mark-revision` | Optional name for this revision; unlabelled markers are numbered (`revision 1`, ...) |
| `--label TEXT` | `snapshot` | Required: the milestone's name. Not all digits, unique within the draft, with at least one ASCII letter or digit |
| `--citekeys` | `sections` | Print the derived `sections.md` table. A citekey cited above the first heading is reported on stderr |
| `--write` | `sections` | With `--citekeys`: replace the dossier's `sections.md`. Refused without `--citekeys` or a dossier |
| `--check` | `outline`, `brief` | Report shape problems, or what resolves, without printing the content. What an orchestrator runs before dispatching |
| `--section NAME` | `brief` | Take the citekeys from that `sections.md` row, matched without numbering; an ambiguous name matches nothing |
| `--score` | `check-evidence` | Also print each warning's overlap score. Off by default, so there is nothing to reword against |
| `--out FILE` | `export` | Archive path (default `drafts-<name>-<date>.tar.gz`) |
| `--with-rendered` | `export` | Include `content/rendered/` and the non-Markdown review renders (large) |
| `--json` | `export` | Emit JSON: the archive written, its file count and size ([Structured output](#-structured-output---json)) |
| `--author WHO` | `declare-author` | Required: `agents`, or the name of the person who wrote it, such as `ana`: lowercase letters, digits and hyphens |
| `--at SNAPSHOT` | `declare-author` | Only up to this snapshot: its number, label or folder name. Not with `--unrecorded` |
| `--unrecorded` | `declare-author` | Only the change that is not recorded yet |
| `--force` | `restore`, `rollback` | Actually write, overwriting what is there |
| `--heading H`, `--citekey K`, `--passage N`, `--digest D` | `pick` | The outline section, the paper, the passage's index and its digest (at least the first 8 hex digits). All four or none |
| `--apply` | `pick` | Actually add the pick; needs the draft and all four options |
| `--json` | `pick` | Emit JSON: the targets, or the pick as filed |

```bash
chitragupta draft dossier init content/drafts/survey.md --genre survey --outline
chitragupta draft dossier sections content/drafts/survey.md --citekeys --write
chitragupta draft dossier mark-revision content/drafts/survey.md --label "shorten intro"
chitragupta draft dossier snapshot content/drafts/survey.md --label "sent to supervisor"
chitragupta draft dossier brief content/drafts/survey.md --section "2. Failure modes" --check
chitragupta draft dossier prune content/drafts/survey.md --apply
chitragupta draft dossier status --all --json                  # after a sync
chitragupta draft dossier export digital-twins-for-software-engineers --with-rendered
chitragupta draft dossier restore drafts-all-2026-08-06.tar.gz --force
chitragupta draft dossier rollback content/drafts/survey.md "sent to supervisor" --force
```

#### 📣 Declaring an author

`declare-author` is for text whose author chitragupta did not see: a draft a
skill wrote before 9.30.0, or a co-author's paragraph you pasted in.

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
somebody's own never changes author. To correct a declaration, run the same
form again with another author. With `--unrecorded` this works only until
the draft changes again.

**Use `--unrecorded` before anything else records the change**: a Save, a
snapshot, an agent run, a rollback, a carry or an export records it, and
it can then not be declared.

It refuses, and writes nothing, when:

- nothing is left to declare, or the text already has that author;
- the draft has a record and also a change nothing has recorded, unless you
  give `--unrecorded`. Declare that change first, or take a snapshot to
  record it as yours;
- an agent run is open and has changed the draft, unless you give
  `--unrecorded`;
- another command is recording the draft, or an unfinished carry or Undo
  still has its record to place;
- the draft has no dossier, or the snapshot is not one of its versions;
- the author is not a valid id, or `--at` and `--unrecorded` are given
  together. These two **exit 2**, every other refusal **1**.

**Only a person can run it.** An agent is refused, in the webapp and in a
terminal session with the policy's hooks
([APPROVAL-MODEL.md](APPROVAL-MODEL.md#the-always-denied-list)).
[AUTHORSHIP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTHORSHIP.md#-declared-steps)
has the rules and the limits.

`export` first records any change to a draft that already has an
authorship journal, as a snapshot does, so its author is known where the
archive is opened. `restore` never overwrites such a journal: it adds the
entries this project lacks and lists the files under `joined`
([DOSSIER.md](DOSSIER.md#-sharing-a-draft-with-a-co-author)).

**Exit codes.** `status` on a draft with no dossier prints the `init`
command and **exits 1**, with or without `--json`; with no ledger, or
an unreadable one, it reports the dossier without the drift check and
**exits 0**. So `status <draft> >/dev/null` tests "does this draft have
a dossier yet" in both modes. Until 7.4.4, `--json` exited 0 with no
dossier. `status --all` always exits 0, because drift is the
normal state of a live corpus; it reports `missing` citekeys,
`candidates` and `reconsider`
([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-drift-across-every-dossier)),
and under `--json` each entry's `clean`, true when the text would say
"no drift" (`reconsider` alone leaves it clean). `list --json` gives
each dossier its `genre`, the `- genre:` line of `scope.md`, and
`modified`, the draft's modification time in ISO 8601 UTC, both `null`
when absent.
`brief` exits 1 when it printed no block (no dossier, unknown section,
a row with no citekeys, nothing transcribed), with everything but the
blocks on stderr
([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-dispatching-from-the-dossier)).

Under `--json`, `sections`, `outline` and `brief` write nothing on
stderr: what text mode writes there (a citekey cited before the first
heading, the section and problem counts, the brief's headers and
warnings) is in the document instead, as `unattributed`, `sections`
and `problems`, and `blocks` and `missing`. A refusal still writes its
sentence there, as for every command.

**`status <draft> --json`** prints the envelope, then `dossiers`, a
one-element list, then `notes`. The entry is the drift
report `--all --json` gives each dossier, then ten keys holding what
the text shows and the drift lacks: `sections` (the draft's heading
count), `files` (per dossier file: `name`, `present`, `entries`,
`shape`), `versions` (`count`, `latest`, `taken_on`, `unreadable`),
`retrieval_calls`, `retrieval_chars`, `revisions` (per `mark-revision`
segment: `label`, `calls`, `chars`), `outline` (`run`, `empty`,
`not_run`, `extended`, `regrounded`), `fingerprint` (the draft
fingerprint's `recorded_digest`, `current_digest` and five finding
lists), `picks` (the outline's passage picks: `total`, `sections`,
`orphaned`, each pick under a heading the draft no longer has, with
its `heading`, `citekey` and `page`, and `absent`, the picked citekeys
the ledger no longer holds) and `unfinished_carries` (the id of each
carry or Undo left unfinished on the draft or its dossier, which the
next carry or Undo on it, or the next webapp start, finishes; `status`
only reports it). `versions` and `fingerprint` are `null` with no
draft, and `outline` and `picks` with no `outline.md`. A key both
reports hold keeps the drift's value, so `unconsidered` is a count here
and a list of citekeys in the text.

The writes print, between the envelope and `notes`: `init` `dossier`,
`created`, `fingerprinted`, `ledger`, `style`, `language_set`,
`draft_created` and `figure_conventions`;
`mark-revision` `path` (the `retrieval.md` it appended to) and `label`;
`snapshot` `draft`,
`snapshot`, `number` and `label`; `stamp` `draft` and `digest`; `prune`
`draft`, `apply` and `results` (each citekey's outcome);
`set-language` `language` and `scope`; `style` `path`, `source`,
`papers`, `rows`, `edited`, `check`, `copied` and `note_states`; `restore` `archive`,
`content_dir`, `performed`, `new` and `overwrite`; `declare-author`
`draft`, `author`, `snapshot` (`null` without `--at`), `units` (how many
change author) and `steps` (how many entries it speaks for). Each writes
the same files, byte for byte, with or without `--json`. `stamp` and `prune`
print a missing draft or dossier on stdout in text mode; under `--json`
that sentence goes to stderr, as every refusal's does, and, as for
`sections`, `outline` and `brief`, nothing else does. A
`mark-revision` warning that no snapshot was taken is a note: on
stderr in both modes, and in `notes`.

A bundle carries `drafts/`, `dossiers/`, and the `.md` and `.json`
files under `review/` (`--with-rendered` adds `rendered/`), paths
relative to `content/`. It does **not**
carry `content/ledger.sqlite` (regenerate with `chitragupta corpus
sync`) or `papers/bibliography.bib` (your export stays the source of
truth). Export refuses a symlinked file, naming it, and writes no
archive. Restore refuses the whole archive if any entry is a link or
device node, escapes the extraction directory, or sits outside those
four directories. [MIGRATION.md](MIGRATION.md) covers backups.

### 🔎 `chitragupta draft retrieve`

BM25 retrieval over the synced corpus. Read-only, takes no lock, needs no
venv. [RETRIEVAL.md](RETRIEVAL.md) has the ranking details.

| Subcommand | What it does |
| --- | --- |
| `search "<query>"` | Rank the corpus and return a snippet per candidate |
| `evidence "<query>" --citekey KEY` | The passages of that one document that bear on the query (`--windows`, 2 by default) |

`evidence` is a lookup, not a stage: use it when a `search` snippet is
not enough to judge a source. Nothing is obliged to call it
([REJECTION.md](REJECTION.md) has why a mandatory first pass was
withdrawn).

Under each search hit and each evidence window, a `figures:` line names
the source figures that text references (`Fig. 3`, `Figs. 5 and 6`,
`Figures 2-4`, `FIGURE 7`, `Fig. 4(b)`, `Fig. 14.3`), as the cite
strings of `draft figures`: `figures: Figure 3 of [@<citekey>], p.7`. A
passage hit adds those of the next paragraph, marked `(next paragraph)`.
A number no caption carries follows as `unresolved:`; the line reads
`none referenced`, or `not indexed (run enrich --stages docling)` when
the paper has no figure index. Under `--json` it is `figures` (and
`figures_next`) on each hit, and `passage_figures`, one per window, on
`evidence`. The skills copy it into `evidence.md`
([DOSSIER.md](DOSSIER.md#-evidencemds-claimquote-contract-a2)).

| Flag | Applies to | Default | What it does |
| --- | --- | --- | --- |
| `--k N` | `search` | 5 | How many candidates to rank |
| `--unit document\|passage` | `search` | `document` | What a result is: `passage` ranks paragraphs and returns the scoring paragraph with its page. Scores are not comparable across units |
| `--collection PATH` | `search` | -- | Rank only inside this collection or one beneath it: a slug path or a `/` display path (see `ledger --collections`). An unknown or ambiguous one exits 2. Scoring stays corpus-wide; only the candidate set narrows |
| `--chars N` | all | 600 / 500 | Window size (evidence / search) |
| `--citekey KEY` | `evidence` | required | Which document to read |
| `--windows N` | `evidence` | 2 | How many passages to return |
| `--log DRAFT` | all | -- | Record the call, its collection and its payload size in DRAFT's dossier `retrieval.md` |
| `--origin declared\|extended\|reground` | all | -- | With `--log`: whether this query came from `outline.md` verbatim, extended a section that came up thin, or re-ran a section's query with `--y-prev` after a hand edit |
| `--y-prev TEXT` | `search` | -- | Append this text (bounded to 1500 characters) to the query for a second retrieval round, merged with the first and capped back to `--k` (FEATURE-ROADMAP.md's E4). The text is never spelling-corrected |
| `--json` | all | off | Machine-readable output ([Structured output](#-structured-output---json)); the text, which skills parse, is unchanged |

```bash
chitragupta draft retrieve search "digital twin architecture" --k 15 \
    --log content/drafts/survey.md
chitragupta draft retrieve evidence "digital twin architecture" \
    --citekey ferko_architecting_2022 --log content/drafts/survey.md
chitragupta draft retrieve search "digital twin architecture" \
    --y-prev "the drift compensator now recomputes offset every cycle" \
    --k 15 --origin reground --log content/drafts/survey.md
```

A `--log` path outside `content/drafts/`, or a filesystem error while
writing it, is reported on stderr and skipped; the measurement never
fails the search. Exits 1 with the fix if there is no ledger or one
that needs a sync to migrate. When the ledger is there but SQLite will
not read it, both subcommands exit 3, as `corpus ledger` does, with
the cause on stderr, a damaged page the first read missed included
(each used to exit 1, and the damaged page printed a traceback). An
empty result is not an error. A single-character query
word never ranks, so either subcommand warns, naming it; two-character
words (`AI`, `5G`) do rank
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
heading. The draft file itself is never modified.

**Where the output lands.** Every format is written mirroring the
draft's path under `content/drafts/` into `content/rendered/`, the same
rule `content/dossiers/` follows:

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
run. Lua in the draft's own TeX or figures is not fenced:
[SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md)
has what this does and does not cover.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<input>` | required | The draft file (Markdown or LaTeX) |
| `--format FORMAT` | `pdf` | Output format, e.g. `pdf`, `tex`, `docx`, `md`. Exactly one; a comma-separated list is a usage error (`exit 2`), not rendered as several formats. Render each needed format with its own `--format`; a review aid's plural `--formats` is the one that takes a list |
| `--documentclass CLASS` | `article` | LaTeX documentclass |
| `--fontsize SIZE` | `12pt` | LaTeX font size |
| `--papersize SIZE` | `a4` | LaTeX paper size, **without** the `paper` suffix pandoc appends itself, so `a4`, `letter` |
| `--margin MARGIN` | `1in` | Page margin, passed to the `geometry` package |
| `--csl PATH` | `assets/csl/ieee.csl` | CSL style for citations and the bibliography. A relative path is looked for under the current directory first (like `<input>`), then the project directory, then the shipped assets, so both your own style and the vendored one are found from anywhere |
| `--no-collapse-citations` | off | Render a run as `[3], [4], [5], [6]` instead of `[3]–[6]`, i.e. leave the style exactly as it is on disk |
| `--fragment` | off | Emit an `\input`-able LaTeX fragment (no preamble) whose top heading is a chapter, for assembling a book; see [below](#-assembling-a-book---fragment-and---output-dir) |
| `--output-dir DIR` | mirrored | Write here instead of `content/rendered/<mirrored path>`, a `pdf`'s figure looks included; confined to `content/` |
| `--index-terms PATH` | off | With `--fragment` only: place the book index's entries from the term table `registry build --index` wrote, and write `<unit>.index.json` beside the fragment; see [the index](book/BOOK-INDEX.md) |
| `--omit-solutions` | off | With `--fragment` only: leave out a textbook chapter's `### Solutions and hints`, for a book whose policy prints them in the back matter or not at all; see [exercises and solutions](book/SOLUTIONS.md) |
| `--json` | off | Machine-readable output: the file written, its format and the figure looks' notes ([Structured output](#-structured-output---json)). A refusal's line goes to stderr, where text mode prints it on stdout |

```bash
chitragupta draft render content/drafts/survey.md --format pdf
# chitragupta draft render content/drafts/survey.md --format tex
# chitragupta draft render content/drafts/survey.md --format docx
# chitragupta draft render content/drafts/survey.md --format md   # numbered Markdown, no pandoc needed
# chitragupta draft render content/drafts/thesis.md \
#     --documentclass report --fontsize 11pt --papersize letter --margin 1.5in

# Exit codes: 2 = bad usage, or a draft path that names no file
#                 (`render: no such file: <path>` or
#                 `render: is a directory: <path>` on stderr, not the
#                 `[error]` line on stdout; nothing read or written,
#                 before any other refusal).
```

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
half-page figure stays on a text page; a `--fragment` gets the file
copied beside it. A figure still alone on a page is reported as a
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
one number across the book.
[RENDERING-FLOW.md](RENDERING-FLOW.md#-three-rewrites-only-a-fragment-gets)
has the rewrites.

A unit already lands in `content/rendered/<book>/`, where `book.tex`
is composed, so `--output-dir` is only for output that belongs
elsewhere under `content/`. [WRITE-A-BOOK.md](WRITE-A-BOOK.md) is the
assembly procedure.

### 🎨 `chitragupta draft style`

Report where a draft's prose departs from
[WRITING-STANDARDS.md](WRITING-STANDARDS.md): Vale's prose rules, the
recorded dialect, acronym drift, and checks computed in plain Python
(listed in `chitragupta/core/draft/style_rules.py`'s `PYTHON_CHECKS`). **A review
aid: it exits 0 whatever it finds**, and nothing blocks on it. A malformed
`content/style_exceptions.toml` is refused with exit 2, since reading it
as empty would raise again every term it declares.

| Rule | What it means |
| --- | --- |
| `chitragupta.TableNoCaption`, `TableNoId`, `TableDuplicateId`, `TableMalformedId`, `TableUnreferenced`, `TableUnknownRef`, `TableRefOutsideSection` | A table with no caption, no `<!-- table: <id> -->`, a duplicate or malformed id, no reference, a `tableref` to nothing, or references only from another section (§13) |
| `chitragupta.TableNumberAbsent`, `CaptionInterprets` | A sentence that discusses a table and states a number found nowhere in it, and a table or figure caption that interprets the result instead of describing the table (§13). Both are `review` |
| `chitragupta.KeyTermsAbsent` | A section that uses none of the key terms `scope.md` lists. Always `review` |
| `chitragupta.SectionNoCheck` | A textbook section where a `## Glossary` term first appears that closes with no Check yourself block (`::: {.check}`). Always `review` |
| `chitragupta.ResearchNarrative`, `CitationAsSubject`, `WeakEnding` | A "First I searched, then I read" narrative, a paragraph whose sentences keep opening with a citation as their subject, and a draft whose last section closes on a gesture instead of a concrete next question (§4, §7, §11). All `review` |
| `chitragupta.FigureNoCaption`, `FigureDuplicateId`, `FigureMalformedId`, `FigureUnreferenced`, `FigureUnknownRef`, `FigureRefOutsideSection` | The same contract for `<!-- figure: -->` markers and `figureref`s (§10) |
| `chitragupta.EquationOrphanMarker`, `EquationDuplicateId`, `EquationMalformedId`, `EquationUnreferenced`, `EquationUnknownRef`, `EquationRefOutsideSection` | The same for an equation opted in with `<!-- equation: id -->`; an orphan marker has no `<!-- math -->` block below it (§12) |
| `chitragupta.TexMathDelimiter` | A Markdown draft writes math as `\(…\)` or `\[…\]`, which pandoc prints as plain text; the finding names the `$…$` or `$$…$$` form to write instead (§12) |
| `chitragupta.AcronymCase` | An acronym's expansion written in a different case from `content/acronyms.toml`. A capital at a sentence, line or heading start is accepted. Always `review` |
| `chitragupta.BareCitekey` | A ledger citekey a reader would see printed raw: in prose without its `@`, or set as code. A parsed key in prose may be repaired unattended to `[@key]`; a code span or a key with no parsed PDF is `review` (WRITING-STANDARDS.md §16) |
| `chitragupta.BareUrl` | A URL is printed raw where a `[text](https://…)` link would read better and give the pdf something to click. A code span that is *only* a URL counts; one holding a command that contains a URL does not |
| `chitragupta.WideCodeLine` | A code line is wider than the page fits. In a Markdown draft the render wraps it, so this is a quality note; in a `.tex` fragment nothing can wrap it and it runs into the margin |
| `profile.HeadingCase` | A heading not in the case measured from the example papers in the dossier's `style.md` (sentence or title case). Reported only when `style.md` exists; `edit` |
| `profile.WePerParagraph` | A paragraph with more "we" than the example papers' `high` in `style.md`. Reported only when `style.md` exists; `review` |
| `chitragupta.ChapterSelfNumbered` | A `.tex` unit's `\chapter{}` states its own number or appendix letter (`Chapter 1: …`), so the book prints it twice. A Markdown unit's `--fragment` render drops the prefix, so nothing is reported for one |

[WRITING-STANDARDS.md](WRITING-STANDARDS.md#-9-what-is-checked-mechanically-and-what-is-not)
maps every rule to its standard. §14's third rule (a breakable form for a very
long token) is deliberately **not** checked: TeX hyphenates long English words
correctly, so there is no overflow to prevent. Terms in
`content/style_exceptions.toml` are never reported by a prose rule other than
`Acronyms`. Findings group per rule and matched words, with a count.

Each group line ends with the group's id, and beneath it each place it
occurs, as a line number and an occurrence id (`line 12  3fa9c21.a7b2`).
An occurrence id hashes the sentence it sits in, so an edit elsewhere
keeps it and an edit to that sentence changes it. Three verbs act on an
id, named as the first word:

| Verb | What it does |
| --- | --- |
| `fix <draft> <id> [--with TEXT]` | Applies the fix the finding offers (a replacement, or removing the words). A group id fixes each occurrence not dismissed; a group that needs a person's review is refused, listing its occurrence ids to fix one at a time. Where several replacements are offered, `--with` picks one, or the occurrence is skipped and named. It refuses an id with no fix, an id no longer found, and any edit that touches a citation. It takes a snapshot first when the draft has a dossier, writes the draft once, then runs the gate and prints each changed line before and after |
| `dismiss <draft> <occurrence-id> [--reason TEXT]` | Sets one occurrence aside in the dossier's `style-dismissed.md`. The listing then leaves it out and the group line says `(1 dismissed)`. A dismissal lapses when its sentence is edited. A draft without a dossier is refused |
| `restore <draft> <occurrence-id>` | Removes the dismissal |

`--dismissed` lists only the dismissed occurrences, with their reason and
date, and marks a dismissal whose sentence has since changed as "no longer
in the draft". `--json` carries every occurrence and dismissal either way.

```bash
chitragupta draft style content/drafts/<path>
chitragupta draft style content/drafts/<path> --json
chitragupta draft style content/drafts/<path> --dismissed
chitragupta draft style fix content/drafts/<path> 3fa9c21
chitragupta draft style dismiss content/drafts/<path> 3fa9c21.a7b2 --reason "a quotation"
chitragupta draft style restore content/drafts/<path> 3fa9c21.a7b2
```

It cannot be made a gate, not even behind a flag: it measures against
a `language:` line someone typed, which can be wrong
([ARCHITECTURE.md](ARCHITECTURE.md)'s "Layer 4"). The dialect is
declared, never inferred; the report names which source it used:

1. `--language en-GB`, for this run only. Writes nothing.
2. The `language:` line in the dossier's `scope.md`.
3. `[style].language` in `config.toml`.

```bash
chitragupta draft dossier set-language content/drafts/<path> en-GB
```

With none set, **no dialect rules run**, and the command measures the
draft both ways and proposes one:

```text
dialect: not checked -- no `language:` in scope.md and no [style].language
it reads as en-GB (en-GB: 0, en-US: 13). To record that:
  chitragupta draft dossier set-language content/drafts/<path> en-GB
```

It proposes and never writes ([HOUSE-STYLE.md](HOUSE-STYLE.md)).

**Vale's findings need the `vale` binary on `PATH`** (`chitragupta
install os-deps`); without it the header says so and the Python checks
still run. `assets/vale/README.md` lists what the vendored rules
deliberately leave out, such as `licence`/`license`, which no string
match settles.

### 🎯 `chitragupta draft spec`

The outline a book is generated from, and the human sign-off on it
([WRITE-A-BOOK.md](WRITE-A-BOOK.md)). Stdlib only. Writes only under
`content/specs/`, mirroring the book's directory under
`content/drafts/`.

```bash
chitragupta draft spec init content/drafts/<book> --title "<title>" [--author "<name>"]
chitragupta draft spec show content/drafts/<book> [--json]
chitragupta draft spec show content/drafts/<book> --unit sec-1
chitragupta draft spec show content/drafts/<book> --text [--json]
chitragupta draft spec sign content/drafts/<book> --by "<name>"
chitragupta draft spec status content/drafts/<book> [--json]
chitragupta draft spec status content/drafts/<book> --pipeline [--json]
chitragupta draft spec status --all [--json]
chitragupta draft spec align  content/drafts/<book> [--json]
chitragupta draft spec seed   content/drafts/<book> --genre <genre> [--dry-run]
chitragupta draft spec write  content/drafts/<book> [--base <digest>] < spec.md
```

| Command | Does | Exit |
| --- | --- | --- |
| `init` | write an outline skeleton with front and back matter, a preface template (`content/drafts/<book>/preface.md`), a copyright page template (`content/specs/<book>/copyright.tex`) and the index's exceptions (`content/specs/<book>/index.toml`); `--author` writes the outline's `- author:` line. Never overwrites the three templates | 1 if a spec is already there |
| `show` | the outline as a tree, under its title and `author:` line, or `--unit <id>` for one unit's slice; `--text` prints `spec.md`'s text instead, with its problems when it does not parse and, below it, what changed since the text that was signed | 1 on an unknown unit or a spec that does not parse (`--text` prints one that does not); 2 for `--text` with `--unit` |
| `sign` | record that a human approved this outline, by whole-file digest and one per chapter, and keep the text it signed as `spec.signed.md` beside `signoff.md` for `show --text`'s diff; and, while `copyright.tex` still holds its `<year>` placeholder, write the current year over it (in practice once, at the first sign-off) | 1 on a spec that does not parse |
| `status` | what the outline holds, whether it is signed off, and which chapters moved; `--pipeline` the book's five stops instead, `--all` every book a spec describes | 1 when unsigned or changed since sign-off; `--pipeline` and `--all` exit 0 |
| `align` | whether each authored chapter still matches the sections the outline declares | 1 on any finding, or on a chapter file symlinked out of its book |
| `seed` | write each chapter's declared sections into its dossier `outline.md`, as bare headings | 1 on an unsigned or unparseable outline, or on a chapter file symlinked out of its book |
| `write` | replace `spec.md` with the text on stdin; never signs, so a signed outline reads `changed` afterwards, and a signed outline with no kept copy of its text gets one first. `--base` is the digest the text was read at, refused as a conflict when `spec.md` is no longer that | 1 on text that does not parse (nothing is written), on a stale `--base`, or on a book with no spec |

`align --json` prints, keys sorted among the envelope's, `chapters` (one
report per authored chapter), `findings` (their total), and the text's
header line as two keys: `spec`, the outline's path, and `title`, the
book's title. `show --json` and `status --json` keep their keys in the
order the text reads them, since `status`'s `breakdown` is in outline
order: `show` prints `view` (`tree` or `unit`), `title`, `author`,
`units`, `unit`, `signed_off`, and, set by `--text` and `null` or empty
otherwise, `text`, `digest`, `signed`, `diff` and `problems`; `status`
prints `view` (`status`), `spec`, `title`, `breakdown`, `recorded`,
`digest`, `chapters` and `state` (`signed`, `unsigned` or `changed`).

`status --pipeline` is one document holding the other two whole:
`spec`, as `spec status --json` prints it, and `units`, as `unit status
--json` prints it, both `null` when the outline does not parse; then
`stops`, the five stops (`spec`, `signoff_1`, `chapters`, `assemble`,
`signoff_2`), each with its `label`, `state` and `detail`, and
`current`, the first stop not yet done. `assemble` is `blocked` until
the outline is signed and every unit accepted, then `ready`,
`assembled` or `stale` by `content/rendered/<book>/book.tex`'s age
against each unit and its acceptance record; `signoff_2` is always
`unrecorded`, since no command records it; the webapp's Read stage stands
there and shows what `draft book status` lists. `status --all` lists every
`spec.md` under `content/specs/` as `books`, each with its `book` path,
its `title` and its `state`, `problems` for one that does not parse. A
book path and `--all` together, or neither, is refused.

Four heading levels: `#` the book, `##` a part, `###` a chapter, `####`
a section, each with an explicit `{#id}`, because a derived id changes
when a heading is reworded. The reserved part and generated-page ids
are covered in [front matter](book/FRONT-MATTER.md),
[appendices](book/APPENDICES.md), [back matter](book/BACK-MATTER.md)
and [the index](book/BOOK-INDEX.md).

`status`'s exit code is **not a gate**: it reads back a record of a
person's decision and refuses no write
([the book design notes](book/DESIGN-NOTES.md#-what-statuss-exit-code-is-and-is-not)).

`init`, `sign` and `seed` take `--json` too, and print what they wrote
in the order the text reads it: `init` `path` (the outline), `book` and
`scaffolded` (a line per template it wrote); `sign` `breakdown`, in
outline order, `digest`, `path` (`signoff.md`) and `stamped` (the line
naming the year it wrote into `copyright.tex`, or `null`); `seed`
`dry_run` and `chapters`, each with `id`, `title`, `added` and
`created`. The line `init` and `sign` print as the outline or sign-off
is written goes to stderr under `--json`; the files are the same, byte
for byte.

### 🧱 `chitragupta draft unit`

One section's generation contract, and the record of its acceptance
([WRITE-A-BOOK.md](WRITE-A-BOOK.md)). Reads the outline `spec` owns;
writes only `content/specs/<book>/units/<id>.json`.

```bash
chitragupta draft unit contract content/drafts/<book> <unit-id> [--source CITEKEY]...
chitragupta draft unit contract content/drafts/<book> <unit-id> --json
chitragupta draft unit accept   content/drafts/<book> <unit-id> [--source CITEKEY]... [--json]
chitragupta draft unit accept-many content/drafts/<book> <unit-id>... [--json]
chitragupta draft unit status   content/drafts/<book>
```

| Command | Does | Exit |
| --- | --- | --- |
| `contract` | the inputs one unit is generated from, and their digest | 1 on an unknown unit, a part/chapter, or a spec that does not parse |
| `accept` | record a generated unit, once the citation gate passes on it | 1 if the unit's own chapter is unsigned or misaligned, the draft is missing, a `--source` is not in the ledger, or the gate refuses it |
| `accept-many` | `accept` for each unit named, on its own record and digest: a unit that has a record keeps the sources recorded with it, and one that has none records none. The gate runs on each unit first, and one it or the contract refuses is reported and left as it was while the others go on | 1 when any unit was refused; the missing-ledger and unreadable-ledger refusals stop the whole call |
| `status` | where every unit stands, and what its dossier says about the same prose (`--json`); then any acceptance record whose unit has left the outline, as `accepted, but no longer in the outline: <ids>` (`"orphaned"` in `--json`), deleting nothing | 1 while any unit is not accepted and current; orphaned records do not count |

`--source` is repeatable and part of the input digest, which covers the
inputs only, never the unit's prose. `accept` **invokes the citation
gate, it does not replace it**: nothing here is a second gate.
`accept --json` prints `unit`, `input_digest`, `path` (the acceptance
record) and `gate`, the gate's report on the unit (`path`, `ok`,
`citations`, `unknown`, `outside`); the gate's lines, which text mode
prints first, go to stderr, and the record is the same, byte for byte.
`accept-many` is a person's: its policy row (131) is denied to an agent,
which accepts one unit at a time through `accept` and its own card, and
the webapp posts it from the Chapters table behind one confirmation.
`accept-many --json` prints `units`, one `{unit, accepted,
input_digest, sources, reason}` per unit named, and `accepted`, how many
were.
`status --json` gives each unit its `title`, its `chapter` and the
`draft` path its prose lives at, and adds `chapters`, one per chapter
in outline order with its `title`, its `units`, its `part` and
`part_title` (the part the outline puts it under) and its `state`:
`accepted` when every unit is, `stale` when any is, `unwritten` when
every unit is, `drafted` otherwise.

### 📇 `chitragupta draft registry`

Terminology, claims and cross-references over a book's **accepted**
units ([WRITE-A-BOOK.md](WRITE-A-BOOK.md)), written under
`content/specs/<book>/registries/`.

```bash
chitragupta draft registry build   content/drafts/<book> [--glossary PATH] [--notation PATH] [--index PATH] [--solutions PATH]
chitragupta draft registry check   content/drafts/<book> [--json]
chitragupta draft registry excerpt content/drafts/<book> <unit-id> [--json]
chitragupta draft registry index   content/drafts/<book> --idx content/rendered/<book>/book.idx
```

`build` and `index` take `--json` too
([Structured output](#-structured-output---json)); `build`'s `Wrote`
lines then go to stderr.

| Command | Does | Exit |
| --- | --- | --- |
| `build` | rebuild `terms.md`, `symbols.md`, `claims.md`, `xrefs.md` from accepted units; with `--glossary`/`--notation`, also write the book's Glossary (from the units' `scope.md` glossaries) and List of Symbols (from each unit's `math.md` `## Symbols` table) as LaTeX | 1 if the book has no readable outline; with either flag, also 1 if a glossary bullet cannot be printed, a symbol's glossary link or `see` pointer resolves to nothing, a symbol would print as code, a symbol row's meaning is undefined, or pandoc is missing, and then no page is written |
| `check` | what the registries disagree on | **always 0** |
| `excerpt` | what one unit's generation should be told the rest of the book settled | 1 only if the book has no readable outline |
| `build --solutions PATH` | also write the book's back-matter Solutions page as LaTeX, one `\input` of each chapter's `<unit>.solutions.tex` ([SOLUTIONS.md](book/SOLUTIONS.md)); with no chapter's solutions to show, remove last run's page instead | 1 if a solutions subsection cites, and then no page is written |
| `build --index PATH` | also write the index's term table, `index-terms.json`, from the glossaries and `content/specs/<book>/index.toml` | 1 if `index.toml` is malformed or names a term, chapter or target that does not exist, and then nothing is written |
| `index` | after the book's third `lualatex` pass: turn `book.idx` into `book.ind` through `upmendex`, and write `index.md` and `index.json` beside the other registries, each finding with the `index.toml` line that fixes it | 1 on a stale build (a chapter rendered without, or against an older, term table), a `book.idx` older than the table or a sidecar, a missing `upmendex` or pandoc, or an `upmendex` failure; no `book.ind` and no report are written then |

**`check` is a review aid and exits 0 whatever it finds**: it reports a
machine's reading of prose, not a human's decision, and no flag makes
it block
([the book design notes](book/DESIGN-NOTES.md#-why-registry-check-exits-0-when-the-two-status-commands-do-not)).
Every report names the units it skipped. `check --json` prints
`accepted`, `skipped` and `findings`, each finding a `[kind, message]`
pair; `excerpt --json` prints `book`, `terms`, `symbols` and `anchors`.
Contradiction between claims is **not** detected, only duplication,
because a machine can decide that.

### 🏗 `chitragupta draft book`

What is built from a signed outline and its accepted units
([the assembly tutorial](book/ASSEMBLE.md)).

```bash
chitragupta draft book assemble content/drafts/<book> [--author NAME] [--no-pdf] [--style] [--verbatim] [--json]
chitragupta draft book status   content/drafts/<book> [--json]
```

`assemble` runs ten steps in order and writes under
`content/rendered/<book>/` and `content/specs/<book>/registries/`. It
writes no prose, edits no chapter, signs nothing and accepts nothing.
Each step reports as it ends. A step marked *stops* ends the run when it
fails; the others report and the run goes on.

| Step | Does | Rule |
| --- | --- | --- |
| 1 `units` | the outline is signed, every chapter is accepted and the book has an author (the outline's `- author:` line, or `--author` for this build only) | stops |
| 2 `registry` | `registry check`, every finding printed | reports |
| 3 `back_matter` | `registry build` with the glossary, symbols, index terms and solutions pages the outline has | stops |
| 4 `fragments` | each chapter as a fragment beside `book.tex`; a table, figure or equation id two chapters use stops the run | stops |
| 5 `compose` | `book.tex` and `book.md` from the outline, and `preamble.tex` and `copyright.tex` copied from the outline's folder when it has them | stops |
| 6 `gate` | `draft gate` on `book.tex` | stops |
| 7 `pdf` | `lualatex`, `bibtexu`, `lualatex` twice, then with an index `registry index` and one more pass; a citation that did not reach the bibliography stops the run | stops |
| 8 `split` | one PDF per chapter, appendix and preface under `pdf/`, cut from `book.pdf` by the pages its markers recorded | reports |
| 9 `formats` | each chapter's Markdown and Word under `formats/`, by the standalone render with the chapter's own reference list; a chapter whose inputs are those of the last assembly is left as it is | reports |
| 10 `scans` | with `--style` and `--verbatim`, the style check and the verbatim scan on each chapter | reports |

A step whose tool this machine lacks says so in a plain line: no
`lualatex` or `bibtexu` skips step 7 (and so step 8) and leaves
`book.tex` built, `--no-pdf` skips both on purpose, and no `pdfseparate`
or `pdfunite` skips step 8. A missing `pandoc` stops step 3 or 4, which
need it. Each chapter's fragment gets `\label{<id>}` and a page marker
after its `\chapter`, in the `.tex` a chapter was drafted as too;
a chapter drafted as `.tex` whose `\chapter` spans lines, or that has no
`\chapter`, is left alone, reported, and has no PDF of its own.

Exit 0 when every step ran to the end (a *reports* step may still have
reported), 1 when step 1 blocked the run or a *stops* step failed, 130
after Ctrl+C or Stop. Its policy row (132) asks an agent every time; the
webapp's Assemble stage starts it as a job behind one confirmation.

After each step the run writes `content/rendered/<book>/assemble-status.json`,
whole, and prints the same step as a line. The file holds `book`, `folder`
(the rendered folder), `state` (`running`, `done`, `blocked` for step 1,
`failed` for a later *stops* step, `interrupted`), `started`, `ended`,
`options` (`author` for this build or `null`, `pdf`, `style`, `verbatim`),
`steps` (ten of `id`, `number`, `title`, `rule`, `state`, `summary`,
`lines`; a step's `state` is `pending`, `running`, `ok`, `warn`, `failed`
or `skipped`), `stopped_at` (`step`, `message`, and `stage`, the Book
stage that fixes it: `outline`, `chapters` or `null`), `files` (each
`path` relative to the folder, its `kind`, its `unit`, `size` and
`modified`), `chapters` (each `id`, `title`, `matter`, `part`, its
`first_page` and `last_page` in `book.pdf`, and the `tex`, `pdf`, `md`
and `docx` files by name) and `pdf` (`path`, `pages`).

`status` reads that file and changes nothing: the last assembly's state,
each step as it ended, what stopped it and what it built, by name
relative to the rendered folder. It always exits 0. `status --json`
prints `book`, `folder` and `assembly`, the file's document or `null`
when no assembly has run (or the file is not one this version wrote).
The webapp's Assemble stage reads it once a second while a run goes on.

`--json` prints [JSON Lines](#-json-lines-corpus-sync-and-enrich): the
`start` line, a notice or an `assemble_step` line each time a step
starts and ends, and then the `result`, which is the status file's
document with the envelope and `notes`. The first line of an `assemble`
refusal (an outline that does not parse, a book with none) is a `refusal`
line.

### 🔭 `chitragupta draft tldr`

A one-paragraph summary per citekey. `write` never generates one: it
stores what a person or skill passes on stdin under
`content/tldr/<citekey>.json`, keyed to a fingerprint of the current
parsed text, and `show` reports it **stale** after a re-parse. With
none written, `show` falls back to the authors' own abstract from the
passage sidecar, re-derived on every read. It never touches
`content/ledger.sqlite`, since a summary may be LLM output.
[TLDR.md](TLDR.md) has the design and measurements.

```bash
echo "This paper proposes ..." | chitragupta draft tldr write smith2024
chitragupta draft tldr show smith2024
chitragupta draft tldr show smith2024 --json
```

| Command | Does | Exit |
| --- | --- | --- |
| `write <citekey> [--json]` | store stdin as `<citekey>`'s summary | 1 if the citekey isn't in the ledger, has no parsed text yet, or stdin is empty |
| `show <citekey> [--json]` | print the best available summary, its `source`, and whether it's stale | **always 0**; nothing recorded is not an error |

| `source` | Meaning |
| --- | --- |
| `human` | somebody wrote a TL;DR; `stale` reports it against the current parse |
| `abstract` | nobody did, so the authors' own abstract stands in; never stale |
| `none` | nobody did, and this paper has no abstract ("abstract not available") |
| `unknown` | nobody did, and there is no passage sidecar, so nothing can tell; a re-parse with `[parser].backend = "docling"` fixes it |

`write --json` reads its summary from stdin too, and prints `path`, the
file it wrote, which is the same either way. Its `command` has no
summary in it: stdin is not an argument.

### ✍ `chitragupta draft style-notes`

What one example paper's prose does, in the drafting skill's own words,
per citekey. Like `tldr`, `write` stores stdin under
`content/style-notes/<citekey>.md` beside a fingerprint of the current
parsed text, and `show` reports it `stale` after a re-parse.

```bash
echo "Short declarative sentences ..." | chitragupta draft style-notes write <citekey>
chitragupta draft style-notes show <citekey> --json
```

| Command | Does | Exit |
| --- | --- | --- |
| `write <citekey> [--json]` | store stdin as `<citekey>`'s note | 1 if the citekey is unsafe, not in the ledger, unparsed, the note is empty, or it copies an 8-word run of that paper |
| `show <citekey> [--json]` | print the note and its `state`: `fresh`, `stale` or `missing` | 0 |

### 🖼 `chitragupta draft figures`

One paper's figures: caption, page, the exact string to cite each by,
and the path to the crop, so a drafting session can look at a figure
while grounding a claim about it.

```bash
chitragupta draft figures smith2024
chitragupta draft figures smith2024 --json
chitragupta draft figures --draft content/drafts/survey.md --section "2. Layers"
```

| Command | Does | Exit |
| --- | --- | --- |
| `<citekey> [--json]` | list that paper's figures | 1 if the citekey isn't in the ledger, or its figure index names an image outside `content/docling/`; **0** otherwise |
| `--draft DRAFT --section "<heading>" [--json]` | list the figures the section's kept evidence names in `figures (<heading>):` lines, across papers, each with its `citekey`, and as `unmatched:` any cite no index record carries | **0**, an unknown section included; 2 unless exactly one of a citekey or `--draft` with `--section` is given |

**Consider, never replicate.** Having a paper in your library grants no
right to reproduce its figures; the `cite` string is what belongs in a
draft.

| What you see | Means |
| --- | --- |
| a list of figures | that paper's figures, from its docling parse |
| `no figures recorded in its docling parse` | the paper has none |
| `no figure index for <citekey> …` | the docling stage has not run for it; run `chitragupta enrich --stages docling`, with `[enrich].docling_images` on |

It reads `content/docling/<citekey>.figures.json` as a path, never by
importing the enrichment layer.
[CONFIG.md](CONFIG.md#-docling_images) says what the index excludes.

### 📄 `chitragupta draft paper`

One synced paper's passages in reading order, as the webapp's paper
pane shows them, so a terminal can choose a passage to pick.

```bash
chitragupta draft paper smith2024
chitragupta draft paper smith2024 --json
chitragupta draft paper smith2024 --passage 3cb72760 --context 1
```

| Command | Does | Exit |
| --- | --- | --- |
| `<citekey> [--json]` | list that paper's passages | 1 if the citekey isn't in the ledger; 2 for a citekey that is not a safe name; **0** otherwise |
| `<citekey> --passage DIGEST [--context N] [--json]` | print the passage whose digest starts with `DIGEST` (8 to 64 hex digits) and `N` passages either side (default 0), in full, the matched one marked `*` | as above, and 2 when the paper was re-parsed and no longer holds that passage, or for a digest or `N` of the wrong shape |

With `--passage`, `--json` adds `focus`, the matched passage's index in
the whole paper, and `first`, the index of the first passage printed, so
the indexes stay the ones `draft dossier pick` takes.
`review provenance --line` prints the `--passage` command for each
citation it shows.

Each line holds the passage's index, its page and label, the first
eight digits of the SHA-256 of its text, and its opening words. The
index and the digits are what `draft dossier pick` names a passage by.
A whole page read from the PDF has no digest and says `not quotable`:
only a passage from a structural parse can be picked. A paper with no
passages prints the reason instead. Read-only: it opens the ledger
read-only and writes nothing.

### 🔀 `chitragupta draft diff`

What changed in a draft since a snapshot of it. The baseline is the
latest snapshot (`dossier mark-revision` takes one each pass), or
`--against` a snapshot number, label, directory name, or any file.
The output is a review copy: never gated, never a deliverable, never
a source.
[DRAFT-ITERATION.md](DRAFT-ITERATION.md#-reviewing-a-revision) has how
to use it.

```bash
chitragupta draft diff content/drafts/survey.md
chitragupta draft diff content/drafts/survey.md --against "sent to supervisor" --format pdf
chitragupta draft diff content/drafts/survey.md --against 2 --json
```

| Flag | Default | What it does |
| --- | --- | --- |
| `<draft>` | required | The draft, under `content/drafts/` |
| `--against REF` | the latest snapshot | A snapshot number (`2`, `002`), a snapshot label, its directory name (`002-sent-to-supervisor`), or a path. A path wins when it exists as a file; a file with no `figures/` beside it leaves the figures uncompared |
| `--format md\|pdf` | `md` | `md` writes the change report; `pdf` also writes a redline, built with latexdiff from both versions rendered with their citations deferred |
| `--json` | off | Print the report as JSON instead of Markdown. Both files are written either way |

The report lists sections added, removed, moved or changed (each with
the `revisions.md` entries naming it), citekeys added and dropped,
figures changed, and any changed section no log entry explains. A
changed References section is listed as `regenerated`. It is written to
`content/review/<topic>/<stem>.diff.{md,json}` before any PDF work;
`pdf` adds `<stem>.diff.tex` and `<stem>.diff.pdf`. A baseline citation
that is no longer citable becomes `(citation withdrawn)` in the
redline.

| Situation | Exit |
| --- | --- |
| Report written, including `No changes.` (no PDF then, and an older redline is removed) | 0 |
| No snapshot yet, an unknown `--against`, a `.md` draft against a `.tex` baseline, or a draft outside `content/drafts/` | 1 |
| Either version cites a key and there is no ledger yet (before the first `corpus sync`). A draft citing nothing is diffed without one, as `draft render` renders it | 1, naming the sync to run |
| `--format pdf` without latexdiff, LuaLaTeX or bibtexu, a side the gate refuses, or a redline that does not compile after one retry | 1, the report already written |

Each refusal is reported on stderr as an `[error]` line.

### 🔢 `chitragupta draft tokens`

What each Claude Code, Codex or OpenCode session spent, and on which
draft. `mark` is a skill's last step; `show` is what you run.

```bash
chitragupta draft tokens show                        # per draft, the default
chitragupta draft tokens show --by session --json    # one row per session
chitragupta draft tokens show --draft content/drafts/survey.md --by skill
chitragupta draft tokens mark content/drafts/survey.md --skill draft-reviser
```

| Command | Does | Exit |
| --- | --- | --- |
| `mark <draft> [--skill NAME] [--json]` | append the running total of the session that runs it to `content/tokens.jsonl`, naming the draft and the skill | **0** whether or not a line was written; 1 for a draft that does not exist; refused for a draft outside the bound draft scope |
| `show [--draft DRAFT] [--by draft\|skill\|harness\|session] [--json]` | read the log back, grouped by `--by` (default `draft`); `--draft` keeps only what was spent on that draft | **always 0**; an empty or missing log prints `No token usage recorded.` |

`mark` finds its session from the environment, innermost harness first:
`CODEX_THREAD_ID`, then `OPENCODE=1`, then `CLAUDE_CODE_SESSION_ID`.
It reads the total from the harness's own log, so a model cannot type a
wrong number. Outside any session, or when that log cannot be read, it
writes nothing, prints a note saying why and exits 0: it never fails a
skill. Each harness's end-of-turn hook writes a `checkpoint` line the
same way ([HARNESS.md](HARNESS.md#-the-end-of-turn-token-hook)).

**The log.** `content/tokens.jsonl` is append-only, one JSON object per
line, each written by a single append so two sessions never interleave:

```json
{"v":1,"ts":"2026-12-11T14:05:17Z","kind":"mark","harness":"claude-code","session":"b8ee2fd3-…","model":"claude-sonnet-5-5","effort":"high","draft":"dt-overview/staleness-chapter.md","skill":"draft-reviser","usage":{"fresh":14,"cache_read":206715,"cache_write":32557,"output":1635,"reasoning":null,"cost_usd":null}}
```

| Field | Holds |
| --- | --- |
| `kind` | `mark` (a skill ran `mark`, or the webapp marked an agent-pane turn, with `skill` null) or `checkpoint` (an end-of-turn hook); a checkpoint's `draft` and `skill` are null |
| `harness` | `claude-code`, `codex` or `opencode` |
| `effort` | the effort level the harness logged for the session's last main-agent reply (OpenCode's `variant`), else null, as on every line written before 9.29.0. `show --by session` prints null as `not recorded` |
| `draft` | the draft's path relative to the drafts folder, or its project-relative path for a file outside it (book-assembler's `content/rendered/<book>/book.tex`) |
| `usage` | the session's **running total** so far, subagents included: `fresh` (uncached input), `cache_read`, `cache_write`, `output`, and `reasoning` and `cost_usd` where the harness reports them, else null. Only OpenCode reports `cost_usd`; a Claude Code line always holds null |

It holds counts, ids, a model name, an effort level, a draft path and a
skill name, and never prompt or response text. It sits outside every
dossier, so a rollback never rewinds it; `dossier export` bundles the
lines that name the exported drafts, and `dossier restore` appends those
the log does not already hold, so a restored project keeps their token
history.

`mark` also records the end of the run for `review authorship`, inside a
harness session, and takes its `agent-run` checkpoint
([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-reviewing-a-revision)).

**How `show` attributes a session.** It groups the lines by session and
walks each one's running totals in time order. What a session spent up
to a mark goes to that mark's draft; what it spent after its last mark
goes to that draft too. A session that never marked is `unattributed`.
Input is `fresh + cache_read + cache_write`; total is input plus output.

| Mark | Means |
| --- | --- |
| `≥` before a total | a lower bound: the session's last line is a `mark`, so no hook closed it and its last call or two are missing. A session on a harness with no hook installed always reads this way |
| `irregular` (JSON) | a session's running total went down between two of its lines; that step counts as 0 |

The text table prints `key | sessions | harnesses | input | output |
total`, a final `all` row, and how many lines the log holds. Under
`--by session` it adds `ended | harness | model | skills`, with `ended`
as `YYYY-MM-DD HH:MM` UTC, and lists the sessions newest first; every
other grouping lists the largest total first. It shows everything the
Tokens screens show. No screen or text table shows money; `cost_usd`
stays in the log and the JSON.

`--draft` takes the draft as the log names it (relative to the drafts
folder, from any directory) or as a path to the file.

`show --json` carries everything the webapp's Tokens screens show:

| Field | Holds |
| --- | --- |
| `rows` | one per group: `key`, `sessions`, `harnesses`, `input`, `output`, `total`, `lower_bound`, `irregular`, `skills`; under `--by session` also that session's `harness`, `model` and `ended` |
| `unattributed` | under `--by draft`, the row for sessions that never marked, or null |
| `summary` | the same fields over every row shown, keyed `all` |
| `lines`, `skipped_lines` | how many lines the log holds, and how many could not be read |
| `log`, `drafts_dir` | the log's path and the drafts folder, from the project root |

### 📦 `chitragupta draft carry`

Copy or move a section, or a run of whole blocks, from one Markdown
draft into another, with each citekey's evidence block, its figure and
image files, `math.md` rows, glossary terms and outline entry. A dry run
unless `--apply`. [CARRY-TEXT.md](CARRY-TEXT.md) has what travels, file
by file, and why.

```bash
chitragupta draft carry content/drafts/dt-overview/survey.md \
    content/drafts/dt-overview/staleness-chapter.md \
    --section "2. Keeping the twin true" --after "3.2 Definitions"
chitragupta draft carry <source> <target> --blocks 20-43 --end --apply
chitragupta draft carry <source> <target> --section "Methods" --move --apply --json
```

| Flag | Default | What it does |
| --- | --- | --- |
| `<source>` | required | The draft to carry from, under `content/drafts/` |
| `<target>` | required | The draft to carry into, under `content/drafts/` |
| `--section HEADING` | -- | The section under this heading, with its subsections, named as the draft writes it (a leading `#` run is ignored). One of `--section` and `--blocks` is required |
| `--blocks A-B` | -- | Lines A to B of the source, widened outwards to whole blocks |
| `--after HEADING` | -- | After this section of the target, its subsections included |
| `--before HEADING` | -- | Before this heading of the target |
| `--end` | on, when neither of the two above is given | At the end of the target. At most one of `--after`, `--before` and `--end` |
| `--move` | off | Also take the text out of the source, prune its orphaned evidence blocks and `math.md` rows, and drop its `outline.md` entry |
| `--add-to-spec` | off | When the target is a book chapter the outline describes by section, also declare the sections the carry brings that the outline lacks. The chapter's approval then no longer holds (the carry never signs), and Undo restores the outline |
| `--apply` | off | Carry it: refuse if anything the plan read has changed, snapshot each draft written (`carry-before-*`), write, and leave the record in the target's `carries/` |
| `--on-clash rename\|reuse\|omit` | `rename` | A figure or image file the target already holds with other bytes: copy it as the first free `<name>-N`, use the target's, or leave it out |
| `--on-ref bring\|cut\|leave` | `bring` | A figure, table or equation the selection cites from outside it: bring the block along, cut the references to it, or leave it behind unresolved (a warning names the target's block of the same id, which the reference then prints) |
| `--on-left-ref keep\|cut\|refuse` | `keep` | On a move, a selected block text staying in the source still cites: keep it in the source, cut those references, or refuse |
| `--on-duplicate-figure drop\|keep` | `drop` | A selected figure the target already shows: drop the carried marker and caption, or keep both. On a move, a dropped figure stays in the source |
| `--on-math-conflict target\|skip` | `target` | A span the target's `math.md` maps differently: keep the target's row, or skip the block that uses it |
| `--ref BLOCK=ANSWER` | -- | One brought block's own `--on-ref` answer (`bring`, `cut` or `leave`), the block named as the report's choices name it, for example `--ref "table strategies=leave"`; spaces around the block and the answer are ignored. Repeatable; the webapp's review ticks are these. A block the selection does not cite from outside it, directly or through another such block, an answer other than the three, or two answers for one block exit 2; the same answer twice counts once |
| `--json` | off | Print the payload as JSON |

The report names the selection and where it goes, each citekey and
what happens to its evidence block, any paper reopened (taken out of the
target's `rejected.md`) with its earlier reason, the figure and image
files, every file written, created or appended to, the blocks brought
along, the glossary terms, `math.md` rows and outline entries, each
choice met with the answer taken and the flag that changes it, the
warnings, the **Left for you** checklist, and the gate's citation
count. `--apply` adds the carry's id, its record and its snapshots, and
says that only the webapp's Undo rolls it back; no command does.

For a draft that belongs to a book the report adds a **Book** part per
book, and `--json` a `books` list: each chapter's `state` and
`state_after`, the new `registry check` findings (`registry`) and
`spec align` findings (`align`), the headings the outline lacks (`spec`,
and `spec_added`), and what is `left` for the author, each with the
stage it belongs to.

The `--json` payload carries the same, plus `text` (the carried text
as it lands), `writes` (each `path` with `write`, `create` or
`append`), `choices` (each with `choice`, `subject`, `taken`, `default`,
`flag` and `others`), `expect` (the SHA-256 of each file the plan read,
which the webapp's apply sends back), `plan_digest` (one SHA-256 of the
carried text, every write, append and choice, the date of a
`revisions.md` entry left out, which the apply sends back too and must
match), and `carry`, `record` and `snapshots`, null or
empty on a dry run. `unplaced` lists each file a carry committed but
could not yet place, with the reason, and `overwritten` each file it
placed over an edit made after its commit; both are empty on a dry run.
A carry that overwrote a file also prints `[warning] These files were
changed after the carry began and were overwritten by it:` and their
paths on stderr, whatever its exit code.
`unfinished` names, on a dry run only, the carries and Undos left
unfinished on either draft. The text report prints one `Unfinished carry
or Undo <id>` line for each, saying that the next carry or Undo on these
drafts, or the next webapp start, finishes it; a dry run only reports
one and writes nothing.

The approval model lets an agent run the dry run and asks a person
every time for `--apply`, with or without `--move`: a carry writes two
drafts and an agent's grant names one.

| Situation | Exit |
| --- | --- |
| Planned (dry run) or carried | 0 |
| Carried, but files still to be placed; the next carry or Undo on these drafts, or the next webapp start, places them. A `[warning]` line on stderr names them | 3 |
| A refusal, with nothing written: a draft missing, not Markdown, outside `content/drafts/`, in a book or with no dossier; source and target the same; an unknown or repeated heading; a composed draft that fails the gate; a rejected paper with no evidence block in the source; more than 20 blocks to bring along; an unsafe figure or image path or a symlink; `--on-left-ref refuse` met; a file changed since the plan; a symlinked topic folder; another carry or Undo still writing one of these files; a disk or permission failure before the commit (`not_written`) | 1 |
| Bad usage: neither or both of `--section` and `--blocks`, more than one placement flag, a `--blocks` range that is not one or not inside the draft, an answer a choice does not take | 2 |

Each refusal is reported on stderr as an `[error]` line, and under
`--json` as a refusal document.

### 🗓 `chitragupta review activity`

One row per draft: last change, workflow step, gate, open agenda items,
and each filed review report marked stale when it is older than the
draft file. Not an aid: it files nothing and takes no lock.
[REVIEW.md](REVIEW.md#-activity-across-every-draft-review-activity)
says what each column means.

```bash
chitragupta review activity                              # every draft, newest change first
chitragupta review activity --since 2026-11-01 --stale   # changed since then, with a stale review
chitragupta review activity --draft survey --json        # one dossier name or part of it, as JSON
```

`--limit` caps the rows (default 50); `total` in `--json` counts every
row that matched. `--since` takes `YYYY-MM-DD` and keeps drafts changed
on or after that day. A bad date or `--limit 0` exits 2.

### 🔖 `chitragupta review sources`

Every citation's Source card, read from the filed `provenance` and
`support` reports and the agenda's acceptance record: the cards the
webapp's Edit and Read views draw beside each cited sentence. Not an aid: it
runs no aid and files nothing. With no provenance report filed it
prints no cards and says `provenance report: missing`.

```bash
chitragupta review sources content/drafts/survey.md          # every card, in line order
chitragupta review sources content/drafts/survey.md --json   # the cards as JSON
```

**`--json`**: the shared envelope, `provenance_report` and
`support_report` (`missing`, `current` or `stale`),
`changed_since_support`, `support_modified` and `support_seconds` (when
the support report was filed and how long its run took, or `null`),
`citations`, `fingerprint` (the draft text the spans were read from),
`support_formats` (the formats the support report is filed in),
`recheck_running` and `support_running` (always `false` from the CLI:
only the webapp knows whether it is running a re-check or a support
run), and `cards`, each shaped as `review provenance --line`'s.

### 🧭 `chitragupta review candidates`

Each section's Coverage card, read from the filed `coverage` report, the
draft's current citations and its dossier's `rejected.md`: the cards the
webapp's Edit and Read views draw beside each `##` heading. Not an aid:
it runs no search and files nothing, so it answers at once even where
`review coverage` takes half a minute. With no coverage report filed it
prints no cards and says `coverage report: missing`.

Each recorded query is placed at one section: the heading
`draft retrieve search --section` logged for it, else the `outline.md`
section declaring it, else a heading equal to it (section numbers set
aside), else the section whose text it fits best by BM25 when that
score beats the runner-up by 1.2 times. A query that fits none goes to
a **Whole draft** card. A paper the draft cites anywhere, or that
`rejected.md` names in any form (backticked, `@key`, or bare when the
ledger holds the key), is never "to judge".

```bash
chitragupta review candidates content/drafts/survey.md          # every card, in line order
chitragupta review candidates content/drafts/survey.md --json   # the cards as JSON
```

**`--json`**: the shared envelope, `report` (`missing`, `current` or
`stale`: stale when the ledger changed after the report was filed, a
recorded query is not in it, or it predates `queries`),
`recorded_queries`, `queries_total`, `last_seconds` (how long the last
filed run took, or `null`), `coverage_running` (always `false` from the
CLI), and `cards`, each with `id`, `heading` (`null` for Whole draft),
`line`, `queries` (`{query, method}`), `to_judge` (`citekey`, `title`,
`best_rank`, `queries`, `passage`) and `rejected` (`citekey`, `reason`,
`query`, `by_card`, `date`).

### 🗺 `chitragupta review agenda`

One ranked, deduplicated worklist merged across the other eight aids'
`.json`, `chitragupta.draft style --json`'s prose findings, and the
dossier's drift report. Advisory, not a gate. In its bare form it
**reads, never runs, an aid**: an aid's `.json` that does not exist yet
is named as absent in the header. Each item carries a `class`, a
section anchor, and whether it is `unattended` (safe for an automated
pass) or surfaced for a person. [AGENDA.md](AGENDA.md) walks through an
agenda file section by section, including the JSON sibling, and
[AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md) has the item classes.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<draft>` | required | The Markdown draft to check |
| `--formats FORMATS` | `md,tex,pdf` | Extra formats beside the Markdown report, which is always written; `tex` needs `pandoc`, `pdf` also LuaLaTeX |
| `--json` | off | Print the worklist as JSON instead of just the written-files summary. The `.json` sibling is filed either way |
| `--accept ID` | unset | Record this item id as considered and accepted, keeping it off the worklist while the finding's identity is unchanged. Repeatable. Only `claim-support`, `uncited-claim`, `unsupported-claim` and `verbatim-run` may be accepted; every other class is refused with exit code 2 |
| `--unaccept ID` | unset | Remove this id from the acceptance record, so the agenda raises the item again. Repeatable. An id neither the record nor this run's `--accept` holds is refused with exit code 2, and nothing is written, `--accept` included |
| `--baseline PATH` | unset | Re-run the eight aids at `--formats md`, rebuild, and report `resolved`/`persisting`/`new`/`accepted` against the agenda `.json` at `PATH`, with the objective count before and after. **The one mode that runs another aid** (the bare command above never does), so it costs seconds rather than milliseconds |

```bash
chitragupta review agenda content/drafts/survey.md
# chitragupta review agenda content/drafts/survey.md --formats md
# chitragupta review agenda content/drafts/survey.md --json > agenda.json
# chitragupta review agenda content/drafts/survey.md --accept 3f2a91c40b7e
# chitragupta review agenda content/drafts/survey.md --unaccept 3f2a91c40b7e
# chitragupta review agenda content/drafts/survey.md \
#     --baseline content/review/survey.agenda.json --json
```

`--accept` stores identities only, in
`content/review/<topic>/<stem>.accepted.json`; an edit to the span
raises a new id and the item returns by itself. Defect classes cannot
be accepted, `misquoted` included;
[AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md) has why. Under `--baseline
--json`, stdout carries the comparison payload (`view`: `recheck`), not
the worklist (`view`: `report`).
`--baseline` needs a ledger: with none it exits 1 having changed
nothing; a bad baseline exits 2. The `.md` and `.json` are filed on
every run (there is no `--write`).

**What every filing aid's `--json` prints.** Each review aid that files
a report (all but `verbatim overlap`, `recheck` and `locate`) prints
under `--json` the document it files as its `.json` sibling, with one
more key before the closing `notes`: `written`, the `{format: path}` of
every file this run filed, the same paths the written-files summary
lists on stderr, and `{}` when it filed nothing (an aid run without
`--write`). The filed `.json` never carries `written`. The agenda's
worklist then adds `accepted_now`, one string per `--accept` id,
worded as the text mode prints it (`[]` without `--accept`), and
`unaccepted_now` the same for `--unaccept`; its
`--baseline` comparison gains `written` alone.
[Structured output](#-structured-output---json) has the fields every
aid's document shares.

### 📐 `chitragupta review figure`

What a draft's TikZ figures' own geometry says about them.
**Informational, not a gate**: it exits 0 whatever it finds. It reads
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

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<draft>` | required | The draft whose figures to check |
| `--json` | off | Print the findings as JSON; `--write` files the `.json` either way |
| `--write` | off | Also file the report under `content/review/`, mirroring the draft's path |
| `--formats FORMATS` | `md,tex,pdf` | With `--write`, extra formats beside the Markdown report, which is always written |

```bash
chitragupta review figure content/drafts/<topic>/survey.md
# ... --write
# ... --json > figure.json
```

### 📊 `chitragupta review coverage`

How much of what retrieval surfaced made it into a draft's citations.
**Informational, not a gate.** Stdlib-only. A written report records
the whole invocation, queries included, since a coverage figure means
nothing without knowing 62% *of what*.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<draft>` | required | The draft to check |
| `--query QUERY` | the recorded queries, repeatable | A retrieval query to check coverage against. Give it more than once. Without one, the distinct queries the draft's `retrieval.md` recorded; a draft with none is refused, since coverage never makes one up |
| `--k K` | `5` | Top-k results per query |
| `--json` | off | Print the findings as JSON; `--write` files the `.json` either way |
| `--write` | off | Also file the report under `content/review/`, mirroring the draft's path |
| `--formats FORMATS` | `md,tex,pdf` | With `--write`, extra formats beside the Markdown report, which is always written; `tex` needs `pandoc`, `pdf` also LuaLaTeX |
| `--section HEADING` | -- | Print a section's Coverage card from the filed report: its uncited candidates (rank, citekey, the query that found it) and what `rejected.md` already turned down there. Two sections with the same heading are all printed, in file order; `--json` keeps `section` as the first and lists every one in `sections`. Runs no search |
| `--reject CITEKEY` | -- | Record in the dossier's `rejected.md` that this candidate was considered and left out. Runs no search; the draft is not changed. Asks every time |
| `--reason TEXT` | none | With `--reject`: why. Without it the row reads "rejected from coverage card, no reason given". Given for a key only the cards rejected, it replaces that row's reason |
| `--unreject CITEKEY` | -- | Remove the `rejected.md` row `--reject` wrote for this key. A row written by hand is left alone. Asks every time |

The three flags read the filed `<stem>.coverage.json` and refuse when
there is none, or when it was filed before findings kept their queries:
run `review coverage <draft> --write` first. A rejection row ends with a
`<!-- coverage-card YYYY-MM-DD -->` marker, which is how `--unreject`
finds it; every reader of `rejected.md` strips it.

```bash
chitragupta review coverage content/drafts/survey.md \
    --query "digital twin composability" \
    --query "runtime verification"
# ... --k 10
# ... --write --formats md
# ... --json > coverage.json
```

**`--json`**: the shared envelope plus `queries`, `k`, `coverage_pct`,
`candidates_total`, `cited_candidates_total`, and one `findings` object
per itemised citekey (`id`, `citekey`, `title`, `status`:
`uncited_candidates` or `cited_outside_candidates`). An uncited
candidate also carries `queries` (every `{query, rank}` that surfaced
it) and `passage` (`{page, index, digest}` of the parsed passage its
best-ranked snippet came from, or `null`). With `--section`, `--reject`
or `--unreject` the document adds `section` (that card),
`rejected_now`, `reasoned_now` or `unrejected_now`. With
`[retrieval].spelling_correction` on, a `corrections` object maps each
corrected query to what was added; both reports list them too. The key
is absent when nothing was corrected.

### 📖 `chitragupta review provenance`

Reports what in each cited source supports the claim citing it,
quoting a real passage. Advisory, not a gate. Like `agenda`, it writes
by default, to `content/review/<topic>/<stem>.provenance.md` with its
`.tex`/`.pdf` renders and `.json` sibling, whether or not `--json` is
given.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<draft>` | required | The Markdown draft to check |
| `--formats FORMATS` | `md,tex,pdf` | Extra formats beside the Markdown report, which is always written; `tex` needs `pandoc`, `pdf` also LuaLaTeX |
| `--json` | off | Print the findings as JSON instead of just the written-files summary. The `.json` sibling is filed either way |
| `--line N` | unset | After the run, also print the Source card of each citation in the paragraph (block) that holds line `N`: the matched passage with its page and its place in the paper, the wording band, the entailment score from the last filed `review support` (or why there is none), a check note, and the `draft paper --passage` command that shows the source. `no citation on line N` when it cites nothing |
| `--recheck` | off | Score the sentences the filed report has no finding for, and any whose filed passage the paper no longer holds, reuse the rest, and file the report again in the formats it already has (`--formats` is not read). The webapp runs it after each save |

```bash
chitragupta review provenance content/drafts/survey.md
# chitragupta review provenance content/drafts/survey.md --formats md
# chitragupta review provenance content/drafts/survey.md --line 42
# chitragupta review provenance content/drafts/survey.md --recheck
# chitragupta review provenance content/drafts/survey.md --formats md,tex,pdf
# chitragupta review provenance content/drafts/survey.md --json > provenance.json
```

**`--json`**: the shared envelope plus one `findings` object per citing
sentence, worst match first: `id`, `line`, `citekey`, `claim`, `score`,
`band`, `passage` (`page`/`quotable`/`text`, or `null`) and `note`.
With `--line`, it adds `cards`, that line's Source cards; the filed
`.json` never carries them. A card's `state` is `supported`, `weak` or
`no support` from the wording band, `check` when the band is
`supported` and its entailment score is among the `[review]
check_count` lowest of the draft's well-worded citations (a rank, not a
cutoff), `edited` when the sentence changed since the report was filed
(no passage or score is shown), or `accepted`
when the agenda's acceptance record holds one of its ids (listed in
`accepted_ids`, which `review agenda --unaccept` takes). A support score
filed before `review support` recorded the passage it scored has
`passage_known` false, prints as "scored passage not recorded", and is
left out of the check rank.
With `--json`, the written-files summary moves to stderr.

### 🔬 `chitragupta review support`

Does the cited source entail the claim citing it? Scored with an NLI
entailment model rather than [`provenance`](#-chitragupta-review-provenance)'s
lexical overlap, and ranked rather than banded. **Advisory, exits 0
whatever it finds.** Needs the `enrich` extra; without it, it prints a
notice on stderr and still exits 0 (under `--json`, with a
`tool_missing` refusal document on stdout).

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<draft>` | required | The draft to check |
| `--json` | off | Print the findings as JSON; `--write` files the `.json` either way |
| `--write` | off | Also file the report under `content/review/`, mirroring the draft's path |
| `--formats FORMATS` | `md,tex,pdf` | With `--write`, extra formats beside the Markdown report; `tex` needs `pandoc`, `pdf` also LuaLaTeX |

```bash
chitragupta review support content/drafts/survey.md
# ... --write --formats md
# ... --json > support.json
```

**`--json`**: the shared envelope plus `scored`, `unscoreable`, and one
`findings` object per citation (`id`, `line`, `citekey`, `claim`,
`score`, `note`, and `passage`, the premise scored as its `page` and
`digest`, or `null` when nothing was scored). `scored` counts
findings; `unscoreable` counts
citekeys with no passage to score against, either because no passage
has readable text or because every readable one is a section heading.
Headings are excluded from the premises because a heading asserts
nothing.

### 🧾 `chitragupta review union`

Does an assembled book still carry every citekey its accepted units stand on?
The one aid that reads a **book**. **Advisory, exits 0 whatever it finds.**
Stdlib-only set arithmetic over the assembly's resolved includes. A *dropped*
finding is an accepted unit the assembly never includes; an *appeared* finding
is a citekey in an included file no unit owns. It refuses, with exit 1, a path
in no book and a path that is one of the book's own units.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<draft>` | required | The assembled document, e.g. `content/rendered/<book>/book.tex` |
| `--json` | off | Print the findings as JSON; `--write` files the `.json` either way |
| `--write` | off | Also file the report under `content/review/`, mirroring the book's path |
| `--formats FORMATS` | `md,tex,pdf` | With `--write`, extra formats beside the Markdown report; `tex` needs `pandoc`, `pdf` also LuaLaTeX |

```bash
chitragupta review union content/rendered/twins/book.tex
# ... --write --formats md
# ... --json > union.json
```

**`--json`**: the shared envelope plus `units_checked`,
`units_unchecked`, `units_omitted`, `includes_outside_units`,
`includes_unresolved`, `citekeys_outside_units`,
`appeared_determinable`, and one `findings` object per citekey (`id`,
`citekey`, `status`, `units`). **Read `appeared_determinable` before
trusting an empty `appeared`**: while any unit is unwritten, unaccepted
or edited since acceptance, that direction is withheld and the field is
`false`. `includes_unresolved` lists includes that could not be opened,
so a report with entries there covers less than it appears to.

### 🖋 `chitragupta review authorship`

Who wrote the words, displayed equations, code blocks and figures of a
draft: one row for each person, one for all agents. **Continuous and
advisory, exits 0 whatever it finds**: a person reads it, and no agenda,
baseline or loop acts on it. Stdlib-only: it reads the record in the
dossier's `authorship/` folder and writes nothing there. A change is an
agent's only when its run's start and end were both recorded; every other
change, unknown origin included, counts as the person's until its author is
[declared](#-declaring-an-author). Citekeys,
comments and inline code are not counted; mathematics between `$` signs
is one word. [AUTHORSHIP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTHORSHIP.md)
has the rules.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<draft>` | required | The draft |
| `--json` | off | Print the report as JSON; `--write` files the `.json` either way |
| `--write` | off | Also file the report under `content/review/`, mirroring the draft's path |
| `--formats FORMATS` | `md,tex,pdf` | With `--write`, extra formats beside the Markdown report; `tex` needs `pandoc`, `pdf` also LuaLaTeX |

```text
$ chitragupta review authorship content/drafts/dt-overview/survey.md
Authorship for content/drafts/dt-overview/survey.md
author   words  equations  code  figures  written  kept  share
person     734          0     0        0      734   734    98%
agents      16          0     1        0       17    17     2%
Units written and kept, not contribution: a word, a displayed equation, ...
```

Each person who set `[author].id` has a row, yours first; words recorded
with no name set are in a row named `person`. Declared units count in their
author's row, and one line under the table says how many there are:
`Declared, not recorded: 40 of ben's units, 1200 of agents'.`

`written` is how many units each ever wrote, `kept` how many are in the draft
now, and `share` is `kept` over every unit in the draft. While an agent run is
open, a note says that what changed since it started counts as the person's
until it ends. **`--json`**: the shared envelope plus `rows` (`author`,
`words`, `equations`, `code`, `figures`, `written`, `kept`, `share`,
`declared`), `units` (in the whole draft), `tint` (`line`, `start`, `end`,
`kind`, `author`, `skill`, `text`, `declared`: what the webapp's Read view
tints; `skill` is empty on a person's range and on a declared one) and
`counted`. A journal written by a newer version, or a
damaged one, is refused and exits 1.

`review retention`, which this replaced in 9.30.0, is gone. Its reports
already filed as `<stem>.retention.*` stay where they are.

### 🧩 `chitragupta review synthesis`

How many sources each unit of a draft rests on, at the unit its genre
binds at ([WRITING-STANDARDS.md](WRITING-STANDARDS.md) §11). **Advisory,
exits 0 whatever it finds.** The unit comes from the genre in the
dossier's `scope.md`:

| Genre | Unit |
| --- | --- |
| `survey`, `thesis-chapter`, `deep-research`, `research-paper`, `digest` | paragraph |
| `textbook-chapter` | section: its paragraphs are free to be single-source, its *consecutive* paragraphs are not free to be the same single source |
| `tutorial` | document: the body carries no citations by design, so the floor is on the lesson's derivation |

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<draft>` | required | The draft to check |
| `--unit {paragraph,section,document}` | from `scope.md` | Measure at this unit instead. For a draft with no dossier, or to look at one deliberately at another scale |
| `--json` | off | Print the findings as JSON; `--write` files the `.json` either way |
| `--write` | off | Also file the report under `content/review/`, mirroring the draft's path |
| `--formats FORMATS` | `md,tex,pdf` | With `--write`, extra formats beside the Markdown report; `tex` needs `pandoc`, `pdf` also LuaLaTeX |

```bash
chitragupta review synthesis content/drafts/survey.md
# ... --unit section          # a draft whose dossier records no genre
# ... --write --formats md
# ... --json > synthesis.json
```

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

**`--json`**: the shared envelope plus `genre`, `unit`, `unit_source`,
`units_total`, `uncited`, `single_source`, `multi_source`, `declared`,
`undeclared`, `single_source_pct`, and one `findings` object per
itemised unit (`id`, `kind`, `line`, `unit`, `citekeys`, `declared`,
`longest_run`).

### 🔍 `chitragupta review uncited`

Which sentences of a draft carry **no citation at all**.
**Advisory, exits 0 whatever it finds.** It reads only the draft.
Headings, captions, references, comments and code are excluded; table
*rows* are not, since a citekey in backticks is not a citation.

| Genre | Uncited prose is | Findings |
| --- | --- | --- |
| `survey`, `thesis-chapter`, `deep-research` | exceptional | one per uncited sentence |
| `textbook-chapter`, `tutorial`, `research-paper`, `digest` | ordinary: most prose is original by design, per [WRITING-STANDARDS.md](WRITING-STANDARDS.md) §11 | none. The counts are still reported |
| not recorded in `scope.md` | exceptional | raised, and the report says the genre was not recorded |

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<draft>` | required | The draft to check |
| `--genre {deep-research,digest,research-paper,survey,textbook-chapter,thesis-chapter,tutorial}` | from `scope.md` | Read the draft under this genre instead. For a draft with no dossier, or to read one strictly on purpose |
| `--json` | off | Print the findings as JSON; `--write` files the `.json` either way |
| `--write` | off | Also file the report under `content/review/`, mirroring the draft's path |
| `--formats FORMATS` | `md,tex,pdf` | With `--write`, extra formats beside the Markdown report; `tex` needs `pandoc`, `pdf` also LuaLaTeX |

```bash
chitragupta review uncited content/drafts/survey.md
# ... --genre survey          # a draft whose dossier records no genre
# ... --write --formats md
# ... --json > uncited.json
```

Nothing repairs these findings for you: the fix for an uncited claim is
evidence, and rewording one would make it look supported without making
it supported.

**`--json`**: the shared envelope plus `genre`, `genre_source`,
`standing`, `sentences_total`, `uncited`, `bare`, and one `findings`
object per uncited sentence (`id`, `line`, `section`, `sentence`,
`span`, `block_cites`). `id` is the agenda's id for the sentence, and
`span` its line and columns in the draft.

`--line N` also prints the cards of the paragraph that holds line `N`
(the cards [`review uncited-cards`](#-chitragupta-review-uncited-cards)
gives), and with `--json` adds them as `cards`. The filed report never
holds `cards`.

### 🪧 `chitragupta review uncited-cards`

Every uncited sentence's card, as the webapp's Edit and Read views draw
them. Not an aid: it runs the uncited check on the saved draft in
process and files nothing.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<draft>` | required | The draft |
| `--genre {deep-research,digest,research-paper,survey,textbook-chapter,thesis-chapter,tutorial}` | the genre the filed report was given, else from `scope.md` | Read the draft under this genre |
| `--json` | off | Print the cards as JSON |

```bash
chitragupta review uncited-cards content/drafts/survey.md
chitragupta review uncited-cards content/drafts/survey.md --json
```

**`--json`**: the shared envelope plus `genre`, `genre_source`,
`standing`, `note` (why there are no cards in a genre where uncited
prose is ordinary, else `null`), `report` (`missing`, `current` or
`stale`: the filed `uncited` report), `fingerprint` (the draft text the
spans were read from), `latex`, `refile_running` (always `false` from the
CLI) and `cards`, each with `id`, `line`, `section`, `sentence`, `span`,
`block_cites`, `state` (`bare`, `in-block` or `accepted`), `search` (the
`draft retrieve search` command, or `null` when the sentence is too long
to search) and `accept` (the `review agenda --accept` command).

### 📖 `chitragupta review quotation`

Does each **quoted span** in a draft's dossier, and each prose quotation
of four or more words in a sentence that cites, appear in the source it
is attributed to? A misattributed quotation is the one part of the
fabricated-citekey failure class
[`chitragupta draft gate`](#-chitragupta-draft-gate) cannot see,
because the citekey *is* real. **Advisory, exits 0 whatever it finds.**
It checks exactly the `quote:` fields
[`draft evidence`](#-chitragupta-draft-evidence) would print, never a
legacy `support:` block. A block with several quotes has each checked
on its own, and the report names it as `quote N of M`.

| Outcome | Means | A finding? |
| --- | --- | --- |
| found | The span is in the source. The report gives the page and the tier that matched | no |
| absent | It is not, and the source *was* readable in reading order. Carries the page its distinctive words concentrate on, so you can tell a fabrication from an edited quotation | **yes** |
| not checkable | The source has no reading-ordered passages, only `pdftotext -layout` text, whose column splicing makes a correct quotation non-contiguous. Reporting it absent would accuse a draft of something it did not do | no |

Matching is exact over a normalised `[a-z0-9]` stream, with elided
fragments required **in order**; there is no similarity score. The
report's `- Universe:` line is `no-dossier`, `no-quotes` or `checked`;
only `checked` means a quote was looked at.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<draft>` | required | The draft to check |
| `--json` | off | Print the verdicts as JSON; `--write` files the `.json` either way |
| `--write` | off | Also file the report under `content/review/`, mirroring the draft's path |
| `--formats FORMATS` | `md,tex,pdf` | With `--write`, extra formats beside the Markdown report; `tex` needs `pandoc`, `pdf` also LuaLaTeX |

```bash
chitragupta review quotation content/drafts/survey.md
# ... --write --formats md
# ... --json > quotation.json
```

**`--json`**: the shared envelope plus `universe`, `quotes_total`,
`found`, `absent`, `unverifiable`, a `quotes` object per checked span
(`id`, `citekey`, `verdict`, `tier`, `pages`, `reason`, `index`, `of`)
and a `findings` object per absent one (`id`, `citekey`, `quote`,
`near_miss_page`, `near_miss_score`, `index`, `of`). `index` is the
quote's place among its block's `quote:` lines and `of` their count,
an identical repeat counted once;
`quotes_total` counts quotes, not sources. `tier` is `exact`, `exact-pair`,
`elided` or `elided-pair`.

### 📋 `chitragupta review digest`

How much of a **verbatim digest** is not the sources' own words, and
what every such sentence is. [VERBATIM-DIGEST.md](VERBATIM-DIGEST.md)
explains digests, the report's fractions and classes, page notes, and
the repair loop. It uses [`review quotation`](#-chitragupta-review-quotation)'s
matcher, so it needs the Docling sidecars `chitragupta enrich --stages
docling` writes; a source without one is reported as not checkable.
**Advisory, exits 0 whatever it finds.** Any draft can be given to it;
one that is not a digest simply reports most of its prose as not
copied. Its finding classes are `unsupported-text`, `copy-mismatch`,
`dangling-reference`, `repeated-text` and `unquoted-text`, each item
`[surfaced]`. The report and its `.json` are filed on every run,
because the `.json` is the next pass's baseline.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<draft>` | required | The digest to check |
| `--formats FORMATS` | `md,tex,pdf` | Extra formats beside the Markdown report; the `.md` and `.json` are always written. `tex` needs `pandoc`, `pdf` also LuaLaTeX |
| `--json` | off | Print the payload (or, with `--baseline`, the comparison) as JSON instead of the summary |
| `--baseline PATH` | -- | Compare this run against a previously filed `<stem>.digest.json`: resolved, persisting and new items, counts and fractions before and after, and whether unsupported text fell |

```bash
chitragupta review digest content/drafts/<topic>/notes.md --formats md
chitragupta review digest content/drafts/<topic>/notes.md --json > digest.json
chitragupta review digest content/drafts/<topic>/notes.md \
    --baseline content/review/<topic>/notes.digest.json
```

**`--json`**: the shared envelope plus `view` (`report`), the three
fractions (`unsupported_fraction`, `copied_fraction`,
`unverifiable_fraction`), word counts, a `counts` object per class, an
`items` list, a `spans` list per copied span and an `unverifiable`
list. Under `--baseline` the printed payload carries `view`
(`recheck`), `baseline`, `resolved`, `persisting`, `new`, the before
and after counts and fractions, and `fell`; the filed `.json` is always
the bare report.

### 📋 `chitragupta review verbatim`

Verbatim overlap with one cited source, a whole-draft x whole-corpus
scan, a re-scan against a recorded one, and page location for a
phrase. Stdlib-only; `locate` uses `pdftotext` when present and falls
back to `content/parsed/` (page-level) without it. Run with no
arguments to print its usage.

[PLAGIARISM.md](PLAGIARISM.md) covers what each tier catches and
misses, severity buckets, cost, the `--json` fields, repair, and
[how the tiers were chosen](PLAGIARISM.md#-how-the-tiers-were-chosen).

| Subcommand | Arguments | What it does |
| --- | --- | --- |
| `overlap` | `<draft> <citekey> [--n N] [--json]` | Longest verbatim word-n-gram runs shared between the draft's sentences citing `<citekey>` and that source's parsed text. `--n` defaults to `8` |
| `scan` | `<draft> [--min-run N] [--gap N] [--limit N] [--line N] [--json] [--write [--lexical]] [--formats F]` | Slides the whole draft across the whole corpus index, catching reuse `overlap` cannot: an uncited source, or prose that cites nothing. `--min-run` (default `8`) is the reporting length floor; `--gap` (default `1`) tolerates that many non-matching words inside a run; `--limit` caps how many findings print (default all). `--line N` also prints, after the normal output, the cards of each flagged passage in the block holding line `N` (below), and with `--json` adds them as `cards`; they are never filed. A review digest has no cards, so there it prints the reason (`note` in `--json`). `--lexical`, which needs `--write`, re-runs only the exact and skip-gram tiers and files the report again, keeping the filed restatements whose words are still in the draft. It takes its floor and formats from the filed report and every finding, so a `--min-run`, `--gap`, `--limit` or `--formats` given with it is a usage error (`exit 2`). `--json`, `--write` and `--formats` (default `md,tex,pdf`) as for the other aids |
| `recheck` | `<draft> --baseline PATH [--json]` | Re-scans the draft and compares it against a payload `scan --write` filed earlier, reporting each finding as resolved, persisting or new plus the change in the objective count. `--baseline` is required and its `--min-run`/`--gap` are reused, so the two scans are comparable. Prints only; there is no `--write` |
| `locate` | `<citekey> "<phrase>" [more...] [--json]` | Which PDF page each phrase (or its distinctive words) appears on |

**Exit codes**, shared with the other eleven review aids. `0` on every
successful invocation, findings or not: these are advisory, never a
gate. That includes `recheck`: a draft that got worse still exits 0.
`1` is a draft this layer will not read, because it is missing or
resolves outside `content/`. `2` is a malformed invocation; `recheck`
also uses `2` for a baseline it cannot compare against.

```bash
chitragupta review verbatim overlap content/drafts/survey.md talasila_composable_2025
# chitragupta review verbatim overlap content/drafts/survey.md talasila_composable_2025 --n 12
chitragupta review verbatim scan content/drafts/survey.md
# chitragupta review verbatim scan content/drafts/survey.md --min-run 12 --gap 2 --limit 10
# chitragupta review verbatim scan content/drafts/survey.md --write --formats md
# chitragupta review verbatim scan content/drafts/survey.md --json > findings.json
# chitragupta review verbatim scan content/drafts/survey.md --line 42
# chitragupta review verbatim scan content/drafts/survey.md --write --lexical
# chitragupta review verbatim recheck content/drafts/survey.md --baseline content/review/survey.verbatim.json
# chitragupta review verbatim locate talasila_composable_2025 "a digital twin is"
```

`overlap --json` prints `citekey`, `n`, `source_found` and `runs`, each
run with `words`, `page`, `fragment` and `context`; `locate --json`
prints `citekey`, `pages` and `phrases`, each phrase with its `best`
pages as `page` and `score`. Neither files anything.

**A clean scan is not a clean bill of health.** The exact tier cannot
see a substituted word, the skip-gram tier cannot see restatement, and
the embedding tier runs only where the enrichment layer, the Docling
sidecars and the draft's dossier are all present. Read a clean run as
"nothing found by the tiers that ran"; every form of the output names
any tier that did not run, and why (`tiers_not_run` in `--json`). Both
paraphrase tiers are advisory only; treat skip-gram findings with
*more* scrutiny than exact ones.

**`--json`** serialises what `scan` computed, never recomputing; a
clean draft emits `"findings": []` and exits 0. `start` is a word
offset into the normalised word stream, not a character offset or line
number; `line`, `char_start`, `char_end` and `draft_text` index the
draft as written, from the first matched word to the last, interior
punctuation included and a trailing period excluded, so `draft_text`
can be used as an `Edit` `old_string`. `id` is a digest of
`(citekey, page, fragment)`, not of position, so it survives the repair
of another finding. `aligned_citekeys` lists the papers whose text aligns
at the finding's position; a report filed before it existed has none.
`--write` files the same document, without
[`written`](#-chitragupta-review-agenda), as
`content/review/<topic>/<stem>.verbatim.json`, with no timestamp; with
both flags, the written-files summary goes to stderr.
[PLAGIARISM.md](PLAGIARISM.md#-repairing-what-the-scan-found) has every
field.

**A scan replaces the report it files.** `--write` always does.
`--write --lexical`, the webapp's **Run verbatim...**, and the webapp's
Accept, when the filed report lacks an id it needs and files the quick
half again first, replace it too, and `recheck` reads the filed report
as its baseline. Copy it before you use it that way:
`cp content/review/<topic>/<stem>.verbatim.json baseline.json`, then
`recheck --baseline baseline.json`. A `--lexical` report says in
`tiers_not_run` that tier 3 did not run on this text. Where an earlier
full run had filed restatements, that entry has `earlier: true` and the
restatements are those of the earlier run; its `changed` counts the ones
every re-file since has dropped because their words changed. Saving a
draft never files a report.

**`recheck`** reports `resolved`, `persisting`, `new`, and the change
in the objective count (the `long` and `short` buckets, excluding a
quoted-and-cited run and every `embedding` finding). Read `new` as well
as the delta: one finding resolved and another introduced leaves the
delta at 0. The floor comes from the baseline, never a flag. It refuses
(exit 2, naming the remedy) a baseline it cannot compare against:
another aid's payload, one written under `--limit`, one missing a
field, one from a different `major.minor` release, or one that is not
JSON. There is no `--write`: a comparison is stale the next time the
draft is touched. The `agenda-reviser` skill
([GENRE.md](GENRE.md#-working-the-agenda-agenda-reviser)) is the
intended caller.

**The disk cache.** The first `scan` builds a corpus-wide index under
`content/overlap/` (about 27s over a 497-document corpus); later scans
over an unchanged corpus are sub-second, and a changed document is
re-fingerprinted alone. Delete the directory and the next run rebuilds
it. `scan` also honours a per-host, gitignored
`content/verbatim_allowlist.toml`
([PLAGIARISM.md](PLAGIARISM.md#-the-boilerplate-allowlist)).

`locate` numbers pages by form feeds. Under `docling`, a page with no
extracted text shifts the numbering after it; where the two disagree,
believe `chitragupta review provenance`.

### 🪧 `chitragupta review verbatim-cards`

Every flagged passage's card, as the webapp's Edit and Read views draw
them. Not an aid: it runs the scan's exact and skip-gram tiers on the
saved draft in process, adds the filed report's restatements whose words
are still in the draft, and files nothing. It never runs the embedding
tier.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `<draft>` | required | The draft |
| `--json` | off | Print the cards as JSON |

```bash
chitragupta review verbatim-cards content/drafts/survey.md
chitragupta review verbatim-cards content/drafts/survey.md --json
```

The text form prints each card's line, state, kind and paper, the
draft's words, the source's words, and its accept command. A copied card
also says what Quote it would put in the draft, or that it needs the
citation first or is already in quotation marks; it says neither where
the words do not read the same in the paper. A card whose ids the filed
report lacks first prints the `review verbatim scan <draft> --write
--lexical` command to run. An accepted card prints its
`--unaccept` command instead.

**`--json`**: the shared envelope plus `note` (why there are no cards in
a review digest, else `null`), `fingerprint` (the draft text the spans
were read from), `latex`, `formats` (the formats the filed report has),
`restatements`, `scan_running` (always `false` from the CLI) and
`cards`. `restatements` holds `run_at` and `seconds` (when the filed
restatements were last found and how long it took, else `null`),
`changed` (that run's restatements whose words are no longer in the
draft, those a `--lexical` re-file has since dropped included) and
`not_run`. That is the filed `tiers_not_run` without the `earlier`
entry, which `run_at` and `changed` already cover, or one entry saying
the tier has never been run where no report is filed, so that no
restatements reads as "checked" where the tier did not run. Each card
has `id`, `line`, `span`, `kind` (`copied`, `near copy` or `restated`),
`state` (`open`, `cited` or `accepted`), `cites_source` (the paragraph
cites a paper the passage matches), `cites_shown` (it cites `citekey`,
the paper shown), `quoted`, `citekey`, `page`, `end_page`, `score`,
`matched_words`, `draft` and `source` (runs of `text` and a `mark` of
`none`, `changed` or `dropped`; `source` is `null` on a copied card, and
where the source's words are not known), `passage` (what See source
opens, or `null`), `also` (the other papers and pages with the same
words), `quote` (the edit Quote it makes, as `match` and `text`, or
`null`), `agenda_ids`, `accepted_ids` and `needs_refile` (whether the
filed report lacks an id Accept needs). Cards are in draft order. A
review digest has none.

[REVIEW.md](REVIEW.md#-the-flagged-passages-beside-the-text-review-verbatim-cards)
says what a card shows and offers.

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

Everything outside the markers is left byte for byte, and a second run
changes nothing.

| Flag | Exit |
| --- | --- |
| *(none)* | **0** whatever it found; it is an aid |
| `--check` | writes nothing; **1** if any file is not current, else 0 |
| either | **2** on a usage error, or when the installed block or its version register cannot be read (`chitragupta doctor`) |
| `--json` | prints each file's outcome as JSON instead ([Structured output](#-structured-output---json)); the exit codes do not change |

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
chitragupta figure check figures/flow.tex --width 345    # a narrower target, in pt
chitragupta figure check figures/flow.tex --layout map   # read sizes against another layout
chitragupta figure check figures/flow.tex --json
```

| Flag | Default | What it does |
| --- | --- | --- |
| `--page article\|book` | `book` for a figure under a book's drafts directory (one with a `content/specs/<book>/spec.md`), else `article` | The page to check against. `article` is `draft render`'s page, 453pt by 700.5pt; `book` is `book-assembler`'s, 437.5pt by 685pt. Its text width is `size-width`'s target, and its text height is what `size-height` reports a share of. The report's second line names the page and why it was chosen |
| `--width PT` | the page's text width | Target text width in pt for `size-width`, overriding the page's alone: the height stays the page's |
| `--layout NAME` | the figure's `% cg-layout:` line | Read the advisory size reports against this layout's reference ranges. One of the layouts with a file under `.claude/skills/figure-drawer/references/layouts/`; any other name is a usage error |
| `--json` | off | The same report as JSON: `width_pt`, `page` (`name`, `text_width_pt`, `text_height_pt`, `why`), `layout` (or `null`), `findings` and `advisory` (each with `rule`, `class`, `scope`, `target`, `measurement`), `allowed` (each with the `measurement` it set aside), `stale` and `unchecked` (each with `why`), `malformed`, `not_measured` and `diagnostics` |

| Exit | When |
| --- | --- |
| **0** | after any run, whatever it found; it is an aid |
| **2** | a usage error, a path that is not a readable file, or no `lualatex` or `tikz.sty` on the host. It then checks nothing rather than report the source-only rules, whose silence would read as a clean figure (`chitragupta doctor`) |

### 🌱 `chitragupta figure new`

Starts a figure from a layout's scaffold in `assets/tikz/`: copies it
to `<figures-dir>/<name>.tex`, copies the layout's ASCII twin to
`<name>.txt`, and runs [`figure sync`](#-chitragupta-figure-sync) on the
copy. It never overwrites: an existing `<name>.tex` or `<name>.txt`, or
a symlink at either, is refused and nothing is written. The
`figure-drawer` skill starts every figure with it.

```bash
chitragupta figure new content/drafts/rag/figures flow --layout zoned-spine
```

```text
created  content/drafts/rag/figures/flow.tex   (from zoned-spine)
created  content/drafts/rag/figures/flow.txt   (from zoned-spine)
figure sync: 1 current
```

| Argument | What it is |
| --- | --- |
| `<figures-dir>` | A directory named `figures`, the name `figure sync`'s walk and the render's markers look in. Created if its parent exists |
| `<name>` | The figure's file stem: no path, no suffix |
| `--layout ID` | A scaffold whose own `% cg-layout:` line names its file stem: `branching-tree`, `comparison`, `control-loop`, `hub-and-spoke-network`, `layered-stack`, `map`, `pipeline`, `sequence`, `state-machine`, `timeline` or `zoned-spine` |

| Exit | When |
| --- | --- |
| **0** | the figure was written |
| **2** | a refusal (a name with a path in it, a directory not named `figures`, an unknown layout, a file already there), or an installed scaffold or house block that cannot be read (`chitragupta doctor`). Nothing is written |

`--json` prints `layout`, `figure`, `twin`, `twin_written` and `sync`
(the `figure sync` outcome for the copy: `path`, `action`, `detail`)
between the envelope and `notes`, and writes the same two files; a
refusal is a document with exit code 2.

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
`content/drafts/`, or into `--output-dir DIR`, which a figure outside
`content/drafts/` requires. An unchanged figure is not recompiled.

```bash
chitragupta figure look content/drafts/rag/figures/flow.tex
chitragupta figure look content/drafts/rag/figures/flow.tex --draft content/drafts/rag/survey.md
chitragupta figure look ~/scratch/figures/flow.tex --output-dir content/scratch
```

```text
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

| Flag | Default | What it does |
| --- | --- | --- |
| `--draft DRAFT` | none | Also render this draft and write `<name>.page.png` |
| `--output-dir DIR` | mirrored | Write the look (and with `--draft`, the render) here instead of `content/rendered/<mirrored path>`; required for a figure outside `content/drafts/`; confined to `content/` |
| `--json` | off | Print the look as JSON; the `wrote` line and a refused render's line go to stderr ([Structured output](#-structured-output---json)) |

| Exit | When |
| --- | --- |
| **0** | after any look, a figure that does not compile and a draft that does not render included |
| **2** | a figure that is not a readable UTF-8 file, no `lualatex`, `tikz.sty` or `pdftoppm` (or `pandoc`, with `--draft`), a rendered directory or `--output-dir` that resolves outside the content directory, or a figure outside `content/drafts/` with no `--output-dir`. Nothing is written (`chitragupta doctor`) |

### 🧠 `chitragupta enrich`

Orchestrates the enrichment layer: docling -> embeddings/Chroma ->
BERTopic -> declared keywords -> seed topics -> converge -> topic
graph. **Needs the venv.** Each stage probes its own prerequisites and
reports `ok`, `partial`, `skipped` or `error`, so `skipped` on a machine
without the enrich extra is a correct answer.

| Flag | Default | What it does |
| --- | --- | --- |
| `-h`, `--help` | -- | Show help and exit |
| `--target {host,docker}` | `host` | **Informational only**: stages self-probe regardless |
| `--stages STAGES` | all seven, or `docling` alone with `--for-draft` | Comma-separated subset of `docling,embed,bertopic,extract-keywords,seed-topics,converge,topic-graph` |
| `--for-draft PATH` | -- | Scope `docling` to the papers this draft cites. Refused with an explicit `--stages embed`, `bertopic`, `extract-keywords`, `seed-topics`, `converge` or `topic-graph` |
| `--json` | off | Print [JSON Lines](#-json-lines-corpus-sync-and-enrich): the run's events, then its result |

**Exit code**, which is all a schedule can read: `1` when any stage
reports `error` or there is no ledger, `2` when another run holds the
lock (as for `sync`), `3` when `--for-draft` is refused, `0` otherwise,
including `partial` and `skipped`. A `docling` run that gave up on
documents through a repeatedly-dying worker pool reports `error`, so
it exits `1`.

```bash
chitragupta enrich
# chitragupta enrich --stages docling
# chitragupta enrich --stages embed,bertopic
# chitragupta enrich --stages extract-keywords   # writes content/keywords.toml
# chitragupta enrich --stages seed-topics   # skipped with no content/seed_topics.toml
# chitragupta enrich --for-draft content/drafts/digital-twins.md
```

The `embed` stage prints one line per document (`embedded`,
`unchanged` or `no text to embed`) and a closing total. Ctrl+C is
safe: every chunk upserted so far is kept, and a re-run picks up from
there.

#### 📚 Enriching one draft's papers

`--for-draft` narrows `docling` from the whole corpus to the papers one
draft cites, read with the citation gate's own
`chitragupta.core.draft.citation_gate.extract_citekeys`, so a draft resting on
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

Follow it with `chitragupta review provenance <draft>`, a tier-1
command needing no venv and no lock. The other six stages refuse the
scope (exit 3) and name the two commands to run instead, because each
builds one whole-corpus artefact and a partial one is indistinguishable
from a complete one ([LADDERS.md](LADDERS.md)). A cited citekey the
ledger has never heard of is named, and a scope matching nothing stops.
The Docling cache is per-document, so scoped and full runs never parse
a document twice.

### 🔧 `scripts/install_full_pipeline.sh`

One install path for both a bare machine and the Docker image. Takes
**stage names as positional arguments**, not flags.

| Stage | What it does |
| --- | --- |
| `python-deps` | **Default when no stage is given.** Creates the venv, creates `config.toml` from the example if there is none, and installs the `enrich` extra from `uv.lock`. `chitragupta install` refuses it, naming `chitragupta install enrich` |
| `os-deps` | `apt-get` the system packages (TeX Live with LuaLaTeX, `upmendex` and `imakeidx` for a book's index, the render's fonts, Pandoc, `latexdiff` for `draft diff --format pdf`, poppler-utils, ripgrep (which `chitragupta webapp --agent opencode` needs), git/curl/unzip, OpenCV's runtime libraries ([PDF-PARSER.md](PDF-PARSER.md#-docling-fails-every-document-with-an-opencv-recursion-error)), and `python-is-python3`, which puts the hooks' `python` on `PATH`), plus STIX Two. Needs root; auto-sudo's. Opt-in. Also `chitragupta install os-deps` |
| `dev-deps` | The `dev` extra into the same venv, plus the pinned `actionlint` and `core.hooksPath` pointed at `git-hooks/`. For running the tests and committing; run `python-deps` first. Pip equivalent: `pip install 'chitragupta-cli[dev]'` |
| `cpu-torch` | Swaps torch to the CPU-only wheel and removes the CUDA runtime. Never part of `all`: it asserts a GPU is absent *for good*, which the script cannot infer |
| `gpu-torch` | Runs `ensure_gpu_torch` (below) against `CHITRAGUPTA_PYTHON` rather than the script's venv; what `chitragupta install enrich` and `chitragupta install images` run as their last step |
| `actionlint` | Installs the pinned workflow linter alone, without the venv `dev-deps` also builds |
| `vale` | Installs Vale alone, without the rest of `os-deps` |
| `stix-two` | Installs the pinned STIX Two font alone, for a host whose TeX Live and Noto fonts came from somewhere else |
| `ripgrep` | Installs ripgrep alone, for `chitragupta webapp --agent opencode`, without the rest of `os-deps` |
| `frontend-deps` | On Linux and macOS, installs [nvm](https://github.com/nvm-sh/nvm) into `NVM_DIR` (default `~/.nvm`) if it is not there, from a pinned release whose installer is checksum-verified before it runs and which adds nvm to your shell profile. nvm then installs Node at the major version `frontend/.nvmrc` names and makes it the default, and the stage runs `npm ci --ignore-scripts` for the root manifest and for `frontend/`. Elsewhere it names that Node version for you to install. For building and testing `frontend/` and for `scripts/check_local.sh`. Never part of `dev-deps` |
| `all` | `os-deps` + `python-deps`. **Does not include `dev-deps`** |

```bash
bash scripts/install_full_pipeline.sh              # = python-deps
# bash scripts/install_full_pipeline.sh all
# bash scripts/install_full_pipeline.sh os-deps
# bash scripts/install_full_pipeline.sh dev-deps
# bash scripts/install_full_pipeline.sh os-deps python-deps dev-deps
# bash scripts/install_full_pipeline.sh frontend-deps

# SKIP_VENV=1 installs into the active environment instead of creating
# .venv-full/ -- what docker/Dockerfile uses for its own /opt/venv.
# SKIP_VENV=1 bash scripts/install_full_pipeline.sh python-deps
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

Builds the release archive under `release/`. A maintainer tool.
**Takes no arguments and parses none**, including `-h`/`--help`, which
it ignores while building the archive anyway:

```bash
python3 scripts/release.py
```

It first builds the webapp (`npm --prefix frontend ci --ignore-scripts`,
then `npm --prefix frontend run build`), so it needs Node, and it ships
that build, `assets/webapp/app/`, although git ignores it.
`frontend/`, `tests/`, `bench/`, `plans/`, `.github/`, `.gitignore` and
a few root-level tooling files are excluded (`EXCLUDE_TOP_LEVEL`). Every
prose document ships: `docs/`, `README.md`, `SOUL.md`, `AGENTS.md`,
`DEVELOPER-AGENTS.md` and `DEVELOPER.md`, plus `.claude/`, `.agents/`,
`.codex/` and `.opencode/`.

## ⏰ Running sync on a schedule

`python -m chitragupta.corpus sync` is deterministic, idempotent, and
takes its own write lock (`chitragupta.core.runlock`), so it is safe to run
unattended. An unattended caller branches on exit codes and checks
`logs/pipeline.log` afterwards (rotated; see `[logging]` in
`config.toml.example`).

`chitragupta enrich` writes to the same file. Each line names its source
module (`sync` logs as `chitragupta.sync` whatever the command that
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

**Exit codes are the API**, not the printed text:

| Exit code | Meaning | What an unattended caller should do |
| --- | --- | --- |
| `0` | Clean: everything that needed parsing, parsed | Nothing |
| `1` | **Documents this host could not parse**: the conditions [`corpus sync`](#-chitragupta-corpus-sync) lists under code 1, deliberately neither restated nor counted here | Alert; `logs/pipeline.log`'s FAILED/WARNING lines name which citekey and why |
| `2` | Another run already holds the write lock | Nothing; this is expected under any schedule tight enough to overlap a slow run. The skipped cycle costs nothing; the next one picks up whatever this one would have |
| `3` | **Everything parsed, but the bibliography has a hole in it**: a stale `file` path, an unreadable PDF, an export that yielded no references, or a bib file the parser read only part of (a dropped entry, an unusable or shared citekey) | Alert, but not at the same urgency: no document was lost by this host. The remedy is in the bib file or on the disk it points at |

Running the `chitragupta.sync` module directly syncs nothing. It names
`chitragupta corpus sync` on stderr and exits **64**, deliberately none
of the four codes in the table, so a caller that reads `2` as "expected,
do nothing" cannot mistake it for a skipped cycle.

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
# BIB_FILE=/path/to/other.bib .venv-full/bin/python -m chitragupta.corpus sync
# CONTENT_DIR=/tmp/scratch-content .venv-full/bin/python -m chitragupta.corpus sync

# Keep config.toml somewhere else entirely
# CONFIG_PATH=/etc/research/config.toml .venv-full/bin/python -m chitragupta.corpus sync

# Try the higher-fidelity parser with some parallelism, without editing the file
# PARSER=docling PARSER_WORKERS=auto .venv-full/bin/python -m chitragupta.corpus sync

# Confine a docling run to one GPU (no config setting for this, by design)
# CUDA_VISIBLE_DEVICES=0 .venv-full/bin/python -m chitragupta.corpus sync
```
