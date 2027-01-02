# 🏗 Architecture

Status: **reference.**

What runs, what each part writes, and which parts are optional, for
someone who has the pipeline working and wants to change something.
Every flag is in [CLI.md](CLI.md), every setting in
[CONFIG.md](CONFIG.md), and the reasons in [DESIGN.md](DESIGN.md).

## 🗺 The whole system in one figure

[![Chitragupta's architecture in three bands. Front ends: the webapp in a browser, the command line in a terminal, and an agent, with skills and hooks shared by all three. Core: five shared parts above the four layers, 1 corpus, 2 drafting with the draft gate, 3 enrichment (optional) and 4 review. Files: papers, the ledger and parsed text, the drafts, the enrichment files and the review reports, with arrows for what each layer reads and writes.](diagrams/architecture-overview.png)](diagrams/architecture-overview.png)

Read it from the top: a front end takes your request, `core/` does the
work, and the result is a file in your project. Click the figure for its
full size, or open its
[draw.io source](https://github.com/prasadtalasila/chitragupta/blob/main/docs/diagrams/architecture-overview.drawio).
The sections after this one take one part each and draw it in more detail.

### 🚪 The front ends

There are three ways to work, and you can mix them on one draft:

- **Browser: the webapp.** `frontend/` is the page and `webapp/` the server
  behind it, which only this machine can reach. It starts an agent session
  for each tab that asks for one, and runs its long jobs (`corpus sync`,
  `enrich` and a book assembly) as the commands you could type yourself.
- **Terminal: the command line.** `cli/` reads the arguments, calls the
  core and prints the answer, with one module per command.
- **Agent: Claude Code, Codex or OpenCode.** It writes and revises drafts,
  and runs the same commands you type.

**Skills and hooks are shared by all three.** A project holds one set of
them. A skill is a written procedure, such as how to write a survey or
revise a draft, and the commands it names are the ones on the command
line. The agent follows the same skill whether you started it in a
terminal or the webapp started it. A hook is a check the harness runs by
itself: after an agent writes a draft, it runs the citation gate and the
style check. [HARNESS.md](HARNESS.md) says how each harness loads both, and
[HOOKS.md](HOOKS.md) what each hook does.

**One arrow leads into the core.** `webapp/` and `cli/` call the same
`build_<verb>` functions, so a command and its button give the same answer.

### 🧱 The core

The top row holds the parts that belong to no single layer:

| Part | What it does |
| --- | --- |
| `figure/` | Holds the rules for a draft's figures |
| `policy/` | Allows, denies or asks about each command and file an agent wants |
| `tokens/` | Records the tokens each agent session used, per draft |
| config, write lock | Reads the settings, and lets one `sync` or `enrich` write at a time |
| results, events | Give every answer, note and refusal one form, which the terminal prints and the page shows |

The bottom row is the four layers. Their numbers are the order you meet
them, not a rank:

1. **Corpus** reads your bibliography, records each paper in the ledger and
   extracts the text of its PDF. No language model takes part.
2. **Drafting** searches the corpus, keeps each draft's dossier, checks its
   style, and builds its reference list and its PDF. It holds the **draft
   gate**, the one check that can stop a draft: every citekey must be in the
   ledger, from a PDF that was really parsed.
3. **Enrichment** adds page layout, embeddings, topics and a topic graph.
   It is optional, so its lines are dashed.
4. **Review** gives advice on a finished draft: what supports a claim, what
   overlaps with a source, what was found and not cited. It never blocks.

### 📁 The files between the layers

No layer runs another. Each one writes files, and another reads them,
which is what the arrows at the bottom show:

| Files | Written by | Read by |
| --- | --- | --- |
| `papers/`: your `.bib` export and PDFs | You | Corpus |
| `ledger.sqlite` and `parsed/` | Corpus: only `corpus sync` writes the ledger | Every later layer |
| `drafts/`, `dossiers/` and `rendered/` | You or the agent, and the drafting layer | Review |
| `docling/`, `chroma/` and the topic files | Enrichment | Drafting and review, if they are there |
| `review/`: the filed reports | Review | You |

All but `papers/` are under `content/`. The figure leaves two arrows out
to stay readable: `corpus topics` and `corpus discover` read the topic
files too, and an agent writes a draft straight into `drafts/`, which is
why a hook checks it there.

Two rules follow from this shape. A citekey can enter only through
`papers/` and `corpus sync`, and a rendered draft can leave only through
the gate. [The next section](#-the-four-layers) shows both.

## 🧩 The four layers

The figure above shows what each layer reads and writes. This one adds how
each runs: whether it needs a virtual environment, whether it takes the
write lock, and which artifact another layer relies on, as evidence, as
authority or only if it is present. The commands that belong to no layer
are in a box of their own:

<!-- diagram: architecture-layers -->
```mermaid
%%{init: {
  "theme": "base",
  "look": "classic",
  "flowchart": {
    "wrappingWidth": 200
  },
  "themeVariables": {
    "fontSize": "14px",
    "primaryColor": "#E6F1F7",
    "primaryBorderColor": "#0072B2",
    "primaryTextColor": "#1A1A1A",
    "lineColor": "#0072B2",
    "secondaryColor": "#E6F5F1",
    "secondaryBorderColor": "#009E73",
    "tertiaryColor": "#FBEFE6",
    "tertiaryBorderColor": "#D55E00"
  }
}}%%
flowchart TB

  subgraph J1["<b>LAYER 1 · CORPUS</b>: deterministic, no LLM"]
    direction TB
    SYNC["<code>chitragupta corpus sync</code><br/>needs the venv · takes the write lock"]
    OUT1[/"<b>ledger.sqlite</b> · <b>parsed/</b>"/]
    SYNC --> OUT1
  end

  subgraph PKG["<b>PACKAGE COMMANDS</b>: beside the layers"]
    direction TB
    P["<code>init</code> · <code>doctor</code> · <code>install</code> · <code>config</code> · <code>figure</code> · <code>profile</code><br/>bare python · no lock"]
    W["<code>chitragupta webapp</code><br/>venv · the same builders, in a browser"]
    P ~~~ W
  end

  subgraph J2["<b>LAYER 2 · DRAFTING</b>: generative, on demand"]
    direction TB
    SKILL["<b>genre skills</b><br/>read the corpus, never write the ledger"]
    CHAIN["<code>draft gate</code>: the hard gate<br/><code>draft references</code> · <code>draft render</code><br/>bare python, no venv"]
    SKILL --> CHAIN
  end

  subgraph JH["<b>LAYER 3 · ENRICHMENT</b>: optional, you run it"]
    direction TB
    FULL["<code>chitragupta enrich</code><br/>venv + enrich group · same write lock"]
    OUT3[/"docling/ · chroma/ · topic files"/]
    FULL --> OUT3
  end

  subgraph AID["<b>LAYER 4 · REVIEW</b>: advisory, no lock"]
    direction TB
    A["<code>chitragupta review ‹aid›</code><br/>bare python · runs during a sync"]
    OUT4[/"<b>content/review/</b>"/]
    A --> OUT4
  end

  OUT1 == "the only evidence" ==> SKILL
  OUT1 == "the only authority" ==> CHAIN
  OUT3 -. "read if present" .-> SKILL
  OUT3 -. "quotable passages" .-> A
  CHAIN --> A
  OUT1 ~~~ FULL
  OUT4 ~~~ P


  class SYNC flow
  class SKILL,CHAIN alt
  class FULL absent
  class OUT1,OUT3,OUT4 alt
  class A absent
  class P,W absent

  %% house roles: generated by scripts/render_diagrams.py --sync
  classDef flow fill:#E6F1F7,stroke:#0072B2,stroke-width:1.4px,color:#1A1A1A
  classDef alt fill:#E6F5F1,stroke:#009E73,stroke-width:1.4px,color:#1A1A1A
  classDef key fill:#FBEFE6,stroke:#D55E00,stroke-width:2px,color:#1A1A1A
  classDef absent fill:#FFFFFF,stroke:#8C8C8C,stroke-width:1.2px,stroke-dasharray:4 3,color:#1A1A1A
```

Two properties carry the safety argument:

- **The bibliography is the only entrance.** Citekeys come from your own
  BibTeX export. The pipeline never fetches a paper, never invents a
  citekey, and never renames one.
- **The gate is the only exit.** `chitragupta.draft gate` consults
  `content/ledger.sqlite` and nothing else, and passes only a citekey
  whose PDF a `sync` really parsed, so no other can survive into a
  rendered draft.

### 📦 Package commands beside the layers

`chitragupta init`, `doctor`, `install <stage>`, `config`, `figure
sync|check|new|look` and `profile card` sit on the package rather than in a
layer. None of them reads or writes the ledger or takes the write lock.
`figure` works on one figure file rather than a draft, so it is not a
`draft` verb ([figure-checks/README.md](figure-checks/README.md)).
`profile` works on the reader cards, which belong to no draft
([PROFILES.md](PROFILES.md)). The webapp is
beside the layers too: it runs the same builders as the command line
([below](#-where-the-code-lives)), and starts `sync`, `enrich` and a book
assembly only as the child commands a person could type.

### 🗂 Where the code lives

`core/` holds the work, grouped by layer; `cli/` holds every parser and
everything that prints; `webapp/` serves the same work to a browser. The
top level of `chitragupta/` holds only shims, which
`tests/core/test_top_level.py` lists. An arrow below is an import, a call or
a build-time read, and none points out of `core/`:

<!-- diagram: architecture-parts -->
```mermaid
%%{init: {
  "theme": "base",
  "look": "classic",
  "flowchart": {
    "wrappingWidth": 200
  },
  "themeVariables": {
    "fontSize": "14px",
    "primaryColor": "#E6F1F7",
    "primaryBorderColor": "#0072B2",
    "primaryTextColor": "#1A1A1A",
    "lineColor": "#0072B2",
    "secondaryColor": "#E6F5F1",
    "secondaryBorderColor": "#009E73",
    "tertiaryColor": "#FBEFE6",
    "tertiaryBorderColor": "#D55E00"
  }
}}%%
flowchart TB

  HK["<b>hooks and skills</b><br/><code>.claude/</code> · <code>.agents/</code> · <code>.opencode/</code>"]
  SH["<b>shims</b> · <code>chitragupta/*.py</code><br/><code>python -m chitragupta.‹layer›</code><br/>and the console scripts"]
  PG["<b>the page</b> · <code>frontend/</code><br/>built into <code>assets/webapp/app/</code>"]

  CLI["<b>cli/</b><br/>every parser and printer,<br/>one module per verb"]
  WEB["<b>webapp/</b><br/>loopback server: guards,<br/>routes as data, the agent session"]
  SCH[/"<b>assets/schemas/</b><br/>a schema per <code>--json</code> document,<br/>a parameter spec per command"/]

  CORE["<b>core/</b>: the work<br/><code>corpus/</code> with <code>enrich/</code> · <code>draft/</code> · <code>review/</code><br/><code>figure/</code> · <code>policy/</code> · <code>tokens/</code><br/>never prints, exits or parses arguments"]

  HK -- "run" --> SH
  SH -- "delegate to" --> CLI
  PG -- "HTTP, loopback only" --> WEB
  CLI == "<code>build_‹verb›</code>" ==> CORE
  WEB == "the same builders" ==> CORE
  CLI -. "starts, inside a function only" .-> WEB
  PG -. "types and validators generated from" .-> SCH
  SCH -. "written by <code>scripts/gen_schemas.py</code> from" .-> CORE

  class HK,SH,CLI,WEB flow
  class CORE key
  class PG,SCH absent

  %% house roles: generated by scripts/render_diagrams.py --sync
  classDef flow fill:#E6F1F7,stroke:#0072B2,stroke-width:1.4px,color:#1A1A1A
  classDef alt fill:#E6F5F1,stroke:#009E73,stroke-width:1.4px,color:#1A1A1A
  classDef key fill:#FBEFE6,stroke:#D55E00,stroke-width:2px,color:#1A1A1A
  classDef absent fill:#FFFFFF,stroke:#8C8C8C,stroke-width:1.2px,stroke-dasharray:4 3,color:#1A1A1A
```

`tests/` mirrors the split
(`tests/core/<layer>/`, `tests/cli/<layer>/`, `tests/webapp/`), and
`tests/feature-parity/` alone imports both front ends: its census keeps
every command and every route in step
([ROUTE-MAP.md](ROUTE-MAP.md#-where-each-command-lives-in-the-webapp)).

A module's own docstring says what it does. This table says where to look:

| Path under `chitragupta/` | What it holds |
| --- | --- |
| `__main__.py`, `corpus.py`, `sync.py`, `draft.py`, `review.py`, `enrich.py`, `figure.py`, `profile.py`, `config.py`, `doctor.py`, `init.py`, `install.py`, `terminal_hook.py` | Shims: each only delegates to its front end in `cli/`. `sync.py` only refuses (exit 64) |
| `cli/main.py`, `cli/entry.py`, `cli/_run.py` | The command tree; the guard that turns a missing project or a refused setting into one line and an exit code; and the end every command shares: call the builder, print text or JSON, exit with the verdict |
| `cli/corpus/`, `cli/draft/`, `cli/review/`, `cli/figure/`, `cli/profile/`, `cli/config/` | One dispatcher per command group (`__init__.py`) and one module per verb. `cli/review/_registry.py` maps each aid to its module |
| `cli/enrich.py`, `cli/webapp.py`, `cli/doctor.py`, `cli/init.py`, `cli/install.py` | The parsers and printers of the commands outside the four layers, over `core/corpus/enrich/`, `webapp/`, `core/doctor.py`, `core/init.py` and `core/install.py` |
| `cli/command_help.py`, `cli/help_format.py`, `cli/param_spec.py` | Every one-line help in one table, read without importing a layer; the click-style `--help`; and each leaf command's parameters as its parser declares them, which the webapp's forms are drawn from |
| `core/corpus/` | The corpus layer: the bibliography reader, the ledger, `sync`, the PDF backends (`pdf_text/`), the passages of each source and which may be quoted (`passages/`), keyword retrieval (`retrieval/`), the splitting of long PDFs (`pdf_split/`), `discover/` and `citations/`. Enrichment is `core/corpus/enrich/` |
| `core/draft/` | The drafting layer: the gate, the `retrieve` commands, the prose check and the style learnt from example papers (`style/`), one parsed paper's passages (`paper_passages.py`), where a draft's dossier is and what its files are called (`dossier_files.py`), the one reader and writer of its `scope.md` (`scope_md.py`, `scope_sections.py`), the cells of its tables (`dossier_rows.py`), its snapshots (`snapshots.py`), and one package each for `dossier/`, `new_draft/` (what `dossier init` creates), `render_output/`, `draft_diff/`, `carry/` ([CARRY-TEXT.md](CARRY-TEXT.md)), `authorship/` ([AUTHORSHIP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTHORSHIP.md)), `query/` (saved queries and their summaries, [web/QUERY.md](web/QUERY.md)), and the book track's `spec/`, `unit/`, `registry/` and `book/` |
| `core/review/` | The review layer, with a package each for the agenda, the verbatim scan, the verbatim digest, the figure layout check, the citation coverage and the results view; `feedback/`, with its `rewrite.py`, checks what an agent hands back about one section or one selection; `reader/` takes in and merges what an agent found reading as a card's reader, while the modules the agenda reads (`_reader_filed.py`, `_reader_report.py` and what they import) stay beside it, since the package imports the agenda |
| `core/figure/` | The `figure` commands and every figure rule |
| `core/profile/` | The reader cards: reading and checking one, and listing, copying, saving and deleting them. It imports neither the drafting nor the review layer; `core/review/reader/` imports it |
| `core/tikz/` | Reading a figure's TikZ source and measuring the picture it draws, for `core/figure/` and `core/review/`; it imports neither |
| `core/settings/` | Every setting of `config.toml`, with its kind, default and help, and the reading and saving of the file, for `chitragupta config` and the webapp's setup |
| `core/config*.py`, `core/ledger_*.py`, `core/runlock.py`, `core/overlap/`, `core/acronyms.py`, `core/report_kinds.py` | What more than one layer reads: the settings, the ledger's paths and citable rows, the write lock, the overlap index, the acronym vocabulary, the kinds of review report and which draft a filed one belongs to |
| `core/refusals.py`, `core/events.py`, `core/verdicts.py` | How the core reports without `print` or `sys.exit`: a refusal is raised with its exit code and HTTP status, a note or progress line is an event, a verdict is a value in the payload |
| `core/envelope.py`, `core/results.py`, `core/invocation.py` | What every `--json` document carries, and the `command()` decorator that registers a builder under its verb and marks a slow one |
| `core/markup/` | What a Markdown or LaTeX text cites, and which of it is prose. The citation gate reads drafts through it (`citekeys.py`), but not through `structure.py`, which gives every other reader a draft's headings, fenced code and reference list ([below](#-one-reader-for-a-drafts-structure)); it imports no layer |
| `core/_atomic_write.py`, `core/fingerprint.py`, `core/overlay.py` | A file written whole or not at all; what a person saw of some files as one hash, so a confirmed write runs only while they still match; and files as a planned write would leave them, for a check that writes nothing |
| `core/wording.py`, `core/clock.py`, `core/text_digest.py`, `core/sigterm.py` | Small helpers every layer shares: text on one line and a counted noun, the time as a file records it, a digest, and SIGTERM as an interrupt |
| `core/journal/`, `core/_file_lock.py` | The redo journal that makes a write to several files, such as a carry and its Undo, all or nothing, even across a crash. It imports nothing from `core/draft/`; backups and snapshots leave its folder out |
| `core/policy/` | The approval model: the tier table (`rows.py`) and `decide`, which allows, denies or asks for one tool call ([APPROVAL-MODEL.md](APPROVAL-MODEL.md)). It imports only the standard library and `core/refusals.py`, since a hook pays its imports on every call ([its modules](#-the-approval-policys-modules)) |
| `core/terminal_*.py`, `core/agent_layout.py`, `cli/terminal_hook.py` | The terminal policy hook, the harness settings `init` writes for it, and `doctor`'s report on it. The hook exits 2 on any failure |
| `core/webapp_runtime.py`, `core/security_log.py` | The webapp's private folder outside the project, and the log there of every approval decision |
| `core/tokens/` | The token log, read from each harness's own session log ([TOKENS.md](TOKENS.md)) |
| `core/hook_launchers.py`, `core/launcher_configs.py`, `core/import_probe.py` | Whether the hooks a project registers can start, and which `chitragupta` each would import; `doctor` and the session-start hook report it ([HOOKS.md](HOOKS.md)) |
| `webapp/` | The loopback-only webapp: `serve.py` starts it and `setup/serve.py` the setup server, both through `_launch.py`; `_middleware.py` and `_guards.py` check every request before any route, `_routes/` holds its routes as data, which call the builders above, and `_executor.py`, `_spare.py`, `_jobs.py` and `_searcher.py` decide which process runs each call ([below](#-the-webapps-processes)) |
| `webapp/agent/` | The agent session: one adapter each for Claude Code, Codex and OpenCode, the bound draft, and the answer to every tool call |

**Every command but `webapp` is a builder and a printer.** A
`build_<verb>` in the core returns a payload; its `cli/` module prints it.
`tests/cli/test_census.py` fails on a command that is not split, and
`tests/test_import_direction_scan.py` holds the rules between the parts,
with no exception but three modules that may write a standard stream:

- `core/` imports neither `argparse`, `cli/`, `webapp/` nor a web
  package, and never prints, exits or writes a standard stream.
- `cli/` imports no web package, and imports `webapp/` only inside a
  function.
- `webapp/` imports neither `cli/` nor `argparse`.
- A shim does nothing but delegate to `cli/`.

### 🧵 The webapp's processes

**The webapp runs the core in its own process**, on one thread
(`_executor.py`), because core reads assume one caller at a time. Four
kinds of work go elsewhere, so that no quick call waits behind them:

<!-- diagram: architecture-webapp-processes -->
```mermaid
%%{init: {
  "theme": "base",
  "look": "classic",
  "flowchart": {
    "wrappingWidth": 200
  },
  "themeVariables": {
    "fontSize": "14px",
    "primaryColor": "#E6F1F7",
    "primaryBorderColor": "#0072B2",
    "primaryTextColor": "#1A1A1A",
    "lineColor": "#0072B2",
    "secondaryColor": "#E6F5F1",
    "secondaryBorderColor": "#009E73",
    "tertiaryColor": "#FBEFE6",
    "tertiaryBorderColor": "#D55E00"
  }
}}%%
flowchart TB

  PAGE["<b>the page</b><br/>one tab, one token"]
  GUARD{{"<b>guards</b>, in a fixed order<br/>Host · method · Origin · token · body size"}}
  SRV["<b>THE SERVER PROCESS</b> · loopback only<br/><b>the core thread</b> (<code>_executor.py</code>): every quick builder that is not a check, one at a time<br/><b>the event loop</b>: starts jobs, streams their lines and the agent's events"]

  SPARE["<b>checks, slow verbs</b><br/><code>_spare.py</code><br/>a process per call<br/>3 run, 2 of them slow<br/>2 more slots for<br/>slow confirmations"]
  JOBS["<b>jobs</b><br/><code>_jobs.py</code><br/>one <code>corpus sync</code><br/>or <code>enrich</code><br/>one <code>draft book</code><br/><code>assemble</code>"]
  SEARCH["<b>semantic search</b><br/><code>_searcher.py</code><br/>one child, models<br/>kept loaded; ends<br/>when a sync or<br/>enrich starts"]
  AGENT["<b>the agent</b><br/><code>agent/</code><br/>one harness<br/>session per tab"]
  LOCK[/"<b>pipeline.lock.db</b><br/>the write lock"/]

  PAGE --> GUARD --> SRV
  SRV -. "check or slow" .-> SPARE
  SRV -. "a child command" .-> JOBS
  SRV -. "one at a time" .-> SEARCH
  SRV <-. "each tool call judged<br/>by <code>core/policy/</code>" .-> AGENT
  JOBS -- "sync, enrich" --> LOCK

  class PAGE,SRV flow
  class GUARD key
  class SPARE,JOBS,SEARCH,AGENT absent
  class LOCK alt

  %% house roles: generated by scripts/render_diagrams.py --sync
  classDef flow fill:#E6F1F7,stroke:#0072B2,stroke-width:1.4px,color:#1A1A1A
  classDef alt fill:#E6F5F1,stroke:#009E73,stroke-width:1.4px,color:#1A1A1A
  classDef key fill:#FBEFE6,stroke:#D55E00,stroke-width:2px,color:#1A1A1A
  classDef absent fill:#FFFFFF,stroke:#8C8C8C,stroke-width:1.2px,stroke-dasharray:4 3,color:#1A1A1A
```

- **Checks and slow verbs** (every `review` report the webapp files, the
  editor's typing checks and spelling suggestions, the `review
  verbatim-cards` read, `review verbatim scan`, `review agenda`,
  `review support`, `draft render`, `draft dossier declare-author`, `draft
  dossier backups`, and `dossier status` over every draft) each run in a
  process that serves one call (`_spare.py`), and ends itself, with the
  pandoc and TeX engine of a render it started, if the server dies or
  stops before taking its answer. The server keeps `[checks].workers`
  processes ready, beside those running, and runs that many calls at
  once. Slow ones take at most `[checks].slow_workers`, so a quick check
  does not wait behind them (`_queue.py`). A person's call starts before
  an automatic one. A fixed number more wait; an identical request is
  dropped with `503`, and one past the bound is refused with `409`. A
  check can be stopped (`POST /api/review/stop`): a waiting one is
  withdrawn, and a running one has its process's input closed, which ends
  the process and the programs it started. The process first closes the
  filing step (`core/report_staging.py`), so nothing is moved into place
  afterwards; if its report is already filed it answers as usual.
- **Slow confirmations** (those of `declare-author`, `dossier restore` and
  measuring a style's papers) run in the same kind of process, in two slots
  of their own, so a dialog never waits behind a slow verb. One asked for
  again while it runs, on files that have not changed, is joined and gets
  the same answer.
- **A restore's write** runs on the core thread, so a server that stops
  finishes it. Other quick calls wait meanwhile. The check of a backup file
  sent from the browser runs in the slow verbs' kind of process.
- **Jobs** (`corpus sync`, `enrich`, `draft book assemble`) run as a child
  command the server starts and can stop (`_jobs.py`): one at a time for
  a sync or enrich, and one for an assembly.
- **Semantic searches** go to one child that keeps the models loaded
  (`_searcher.py`), one at a time in order. It opens the index again when
  another process wrote it, and ends when idle, when a sync or enrich
  starts, and with the server, a search it is running included.

The agent is a process of its own too, one harness session per tab
(`webapp/agent/`). It runs no builder in the server: it types commands as
a person would, and the server answers each of its tool calls from
`core/policy/` ([APPROVAL-MODEL.md](APPROVAL-MODEL.md)). Each decision
runs on a worker thread, off the core thread: the policy reads no
ledger, corpus or config file, only names on the file system and the
layout fixed at start-up, and keeps what it walked in a context
variable that lives for that one decision, so the one-caller rule for
core reads does not reach it. A session keeps every event of the
current turn to replay to a tab that attaches again, with adjacent text
of one agent held as one run. The tab names the last event it applied,
and the replay sends only later ones, each run of text as one event
numbered as its last fragment, so a tab that lost its connection
mid-reply gets the rest of it once. The events empty at the next prompt
and are freed 30 seconds after the tab leaves.

### 🧾 What the page may not supply

Text that reaches a draft or a person is built or checked by the server,
and the page names it by reference:

**An agent's feedback reaches the page checked twice.** `review feedback`
checks the comments an agent handed over and prints them.
`webapp/agent/_feedback.py` takes only that command's output, runs the
same check on each comment again, and tells the page once. The page holds
the comments in memory and asks `_routes/feedback.py` where each quote now
is.

**A summary is the server's from end to end.** `webapp/agent/_summary.py`
builds the prompt from passages the core read, keeps the agent's text
after its last command, checks it, and files it with a saved query. The
page names passages and summaries by reference only.

**A rewrite of selected words is the server's too.** The page names the
words by their place in the saved draft. `core/review/feedback/rewrite.py`
widens them to whole sentences, builds the prompt and checks the reply with the
same rules as `review feedback`. `webapp/agent/_rewrite.py` sends the
prompt, has every tool call of that turn refused, holds back the reply's
text until it passes, and keeps the latest reply for follow-ups in memory,
until the tab's session ends. `core/draft/actions.py` holds the named
instructions, and a Save adds what was accepted to `revisions.md` through
`core/draft/revision_log.py`.

**The style preferences are counted, not stored.** `core/draft/style/preferences.py`
reads every dossier's `style-dismissed.md` and `style-fixed.md` at each
call, so no index can go stale. Only the person's answers are kept, in
`content/style/preferences.json`. `core/draft/style/check.py` leaves out
what they silence and returns the number, which every report built on it
shows.

### 🚦 Routes are data, in four tiers

A route that runs one command is a row naming a builder and its
arguments, and the button's words and field names where the page needs
them. One handler per tier runs the rows of that tier, so a row holds no
logic of its own. The tiers are the approval model's:

| Tier | What it writes | Handler | What a request needs |
| --- | --- | --- | --- |
| 1 | Nothing, or a cache that rebuilds | `_routes/_reads.py` | The token |
| 2 | An output rebuilt from a draft or a book | `_routes/_writes.py` | The token and a click, under no scope but that click's |
| 3 | The ledger and the enrichment artefacts | `_routes/jobs.py`, as a child command | The token, and the page's confirmation for a destructive option |
| 4 | What a person authored or signs off | `_routes/_authored.py` | The `expect` hash that `POST /api/confirm` gave for the same body, checked again just before the builder runs |

`tests/feature-parity/` runs each route beside its command and compares
the two documents, so a route cannot answer differently from the CLI.

**Ten reads have a second handler in `_routes/_reads.py`.** The rows of
`_routes/legacy_reads.py` are `LegacyReadRoute`s: they were written by
hand before the rows existed, and a bad request to one still gets the
answer it got then. A new read is a `ReadRoute`, never one of these.

**Six reads are still written by hand,** each because no row can say what
it does:

| Route | Where | Why it is not a row |
| --- | --- | --- |
| `/api/corpus/ledger` | `webapp/corpus.py` | Its key `in` is a Python keyword, which no query model can name |
| `/api/draft/dossier/status` | `webapp/drafts.py` | With `all` it runs in a process of its own and waits for a run already under way; otherwise it is a quick read |
| `/api/draft/gate` | `webapp/drafts.py` | It takes a draft or a book, never both, and turns a book into its `book.tex` |
| `/api/paper` | `webapp/paper.py` | The paper pane reads it without the command's envelope, and no form lists it |
| `/api/paper/figure`, `/api/paper/pdf` | `webapp/paper.py` | They answer with a file, not a document |

The first three carry a `HandRoute`, so the page's lists hold them too.
The other modules of `_routes/` have handlers of their own as well: the
editor's text and dossier files, a pick, a carry, the Query page, the
selection menu, an upload, the files a page shows, and the jobs.

### 🧬 The page is generated from the core's types

The page computes nothing the core can compute, and types nothing by
hand that the core already declares:

1. A builder returns a `TypedDict`, and its `cli/` module declares the
   parser.
2. `python -m scripts.gen_schemas` writes `assets/schemas/`: one JSON
   Schema per `--json` document, one parameter spec per leaf command, and
   the lists of read and write views the page may offer, which
   `webapp/_routes/page_views.py` builds from the routes' own records.
   `tests/test_schemas_current.py` fails on a file that differs from a
   fresh run.
3. `frontend/scripts/gen-api.mjs` reads only `assets/schemas/`, never
   `chitragupta/`, and writes a TypeScript type and a validator for each
   schema into `frontend/src/api/generated/`, which git ignores.
4. `npm run build` writes the page into `assets/webapp/app/`, which the
   wheel, the sdist and the release zip carry ([PACKAGING.md](PACKAGING.md)).

So a change to a payload starts in the core's type, and the page's form
for a command is drawn from that command's own parser.

### 🛂 The approval policy's modules

Each module of `core/policy/`, by what it decides:

- **The table and the verdict.** `rows.py`: the tier table, one row per
  command and per mode a flag selects. `row_type.py`: what one row
  holds. `display.py`: each verb's options that select no row.
  `actions.py`: the action, the project layout and the decision.
  `decide.py`: `decide`, for one tool call. `several.py`: `decide_all`,
  one answer for a request that makes several calls, and
  `decide_quoted`, which reads curly quotes as PowerShell does too.
  `cards.py`: the text of each reason and of a sign-off's card.
- **A tool call as actions.** `claude_calls.py`, `codex_calls.py` and
  `opencode_calls.py`, one per harness.
- **Reading a command line.** `lines.py`: its programs and chitragupta
  commands. `line_reader.py`: a line read once for every rule that
  refuses, and the ways one is cut into words, each named with the rules
  it is for. A rule that allows reads a line by `lines.py` or
  `sequence.py` instead, which give up on a line they cannot read.
  `spelling.py`: the other spellings a line is read in. `rejudged.py`:
  which of those are judged again, a `~/` path and a line before its
  trailer. `sequence.py`: a line split at `;` and `&&`. `moves.py`:
  whether a line changes directory, asked for three reasons that stay
  apart.
- **What the agent may read or reach.** `reads.py`: the read rule for
  files, searches and shell reads. `operands.py`: the same rule for
  every word of a chitragupta command. `searches.py`: which programs
  search, and what a search or a glob reaches, for every harness.
  `search_options.py`: the options that leave a recursive search a read.
  `walks.py`: the one walk of a search's tree that every rule reads, kept
  for one decision.
  `private.py`: the one list of private directories. `reach.py`: which
  paths and words reach one, or a secret file. `homes.py`: the scope
  file's and Codex home's variables, the Codex home and the root's
  instruction files. `opencode.py`: only what is OpenCode's, its server
  password, the person's OpenCode folders and the root's config files.
  `environment.py`: the lines that could print the environment.
  `state_home.py`: the webapp's runtime folders. `network.py`: the
  programs that reach the network.
- **What the agent may change.** `scope.py`: the scope file, `read` or
  one draft, and the approved one-shot entries. `draft_paths.py`: the
  bound draft's paths. `binding.py`: which arguments of a write row say
  where it writes. `guard.py`: the scope guard inside every command,
  which also holds three read commands to the content directory.
  `reading.py`: when a reader report is filed unasked.
- **The terminal.** `terminal.py`: one answer for a terminal harness's
  call. `terminal_rows.py`: which draft rows it lists. `new_card.py`: the
  reader card it lets an agent save unasked. `terminal_git.py`
  and `terminal_paths.py`: the git and path rules for Codex and OpenCode,
  which cannot ask.

### 🧱 One reader for a draft's structure

`core/markup/structure.py` finds a draft's headings, its fenced code and
the start of its reference list. It asks the citation gate's scan what
is code or a comment, and never changes that scan. A caller states its
own limit as a filter, such as "levels 1 to 4 only".
`tests/test_structure_scan.py` fails on a pattern of the same kind
anywhere else in the drafting and review layers, and lists the files
that read something else, each with its reason.

Markdown is read as pandoc reads it, with these exceptions, each kept on
purpose:

| In the draft | Pandoc | Here |
| --- | --- | --- |
| `## Title` right under a prose or list line | Text | A heading: the author meant one, and dropping it would join two sections |
| `##References`, with no space, or `## References` with one to three spaces before it | Text | Opens the reference list, or a second list would be written below it. It is a heading for nothing else, and in a list item it is text |
| An underlined title | A heading | A heading for the outline, `draft diff` and the reference list only |
| A heading in a block quote or a list item, or with seven `#`s | A heading | Not one |
| `\section{Title}` in Markdown | Raw LaTeX, which the PDF prints as a heading | A heading for the outline and the review reports |

In LaTeX a heading starts its line, and its title may run over a line
break. The outline of a book, `spec.md`, keeps a reader of its own,
`_prose_lines.py`: a sign-off holds digests of the spans it finds.

## 📚 Layer 1: the corpus layer

One entry point, `python -m chitragupta.corpus`. Its verb `sync` does the
work; `ledger`, `topics` and `discover` read what was recorded; `pdf`
says where a paper's PDF is; `citations` reads an optional file from
outside the pipeline.

`sync` reads `papers/bibliography.bib`, updates one ledger row per
citekey, resolves each PDF from the entry's `file` field, and extracts
text to `content/parsed/<citekey>.txt`. It is incremental: a PDF whose
bytes have not changed is not re-parsed. It also reports near-duplicate
citekeys, a backend that starts losing word boundaries, and stale
citekeys (deleted only under `--remove-stale`). Exit codes are `0` clean,
`1` a parse failed, `2` another writer holds the lock, `3` the
bibliography has a hole ([CLI.md](CLI.md#-running-sync-on-a-schedule)).

`ledger` is read-only, takes no lock and runs on bare `python`, so it
answers "what does the corpus hold?" while a sync runs.

`citations` reads `papers/citation-network.gexf`, the one optional input
beside the bibliography. `chitragupta-importer` writes it
([IMPORT-CORPUS.md](IMPORT-CORPUS.md#network---build-a-citation-network)); no
other command reads it. The filters are deduced from the attributes the
file declares, so the CLI and the webapp hold no list of them. A paper
outside the corpus keeps its OpenAlex ID and never gets a citekey.

## ✍ Layer 2: the drafting layer

Eighteen user-facing skills in `.claude/skills/`: six write a new draft in
one go, `skeleton-writer` and `skeleton-expander` write one as points
first and prose after, three revise an existing one, `book-assembler`
composes a book from accepted units, `figure-drawer` draws the figures the
others ask for, `ai-images` makes a picture from a prompt,
`dossier-explorer` answers read-only questions from the dossiers,
`section-feedback` comments on one section of a draft or suggests new
words for one passage, `reader-card-writer` writes a reader card, and
`reader-read-through` has a separate agent read a draft as the reader on
one; the last five draft nothing and run none of the chain below.
[GENRE.md](GENRE.md) says what each produces.

`skeleton-writer` stops at the points. Of the chain below it runs only
the gate, through `dossier stage`.

Each other skill retrieves from the corpus layer, drafts into
`content/drafts/`, then runs the same chain on its own output:

1. `python -m chitragupta.draft gate <draft>`: the hard gate. The skill
   loops until it exits 0 and presents nothing before that.
2. `python -m chitragupta.draft references <draft>`: an IEEE reference
   list from exactly the citekeys cited (skipped for thesis `.tex`
   fragments, whose surrounding LaTeX owns the bibliography).
3. `python -m chitragupta.draft render <draft> --format pdf`.

**The citation rule is enforced, not requested.** The gate runs at three
points, and only one depends on the skill. A hook runs it on every write
under `content/drafts/`, the skill runs it before presenting, and `draft
render` runs it before producing any format, so a draft written around
the hook still cannot become a document. [HARNESS.md](HARNESS.md) has
what each harness enforces and [HOOKS.md](HOOKS.md) the hooks
themselves.

The skills only read the corpus. They never run `sync` or the enrichment
layer: both take the write lock and can run for tens of minutes, so
starting one is your decision. Only `sync` writes the ledger, through
`ledger.connect()`; every reader opens it with `ledger.read_connection()`,
which creates nothing and refuses a missing or outdated ledger. The gate
is the exception: with no ledger it still runs, and fails every citekey.
On an empty ledger the genres that must cite stop, and the two
teaching genres ask whether to continue uncited.

## 🧠 Layer 3: the enrichment layer

This layer extends the corpus layer. Nothing in it is generative, no
skill runs it, and it takes the *same write lock* as `sync`:

```bash
.venv-full/bin/python -m chitragupta.enrich --stages docling,embed
.venv-full/bin/python -m chitragupta.enrich --for-draft content/drafts/digital-twins.md
```

| Stage | Writes |
| --- | --- |
| `docling` | `content/docling/<doc>.md` and a `.passages.json` sidecar of quotable passages; the only stage `--for-draft` scopes |
| `embed` | `content/chroma/`: a vector per 200-word chunk |
| `bertopic` | `content/topics.json`: a cluster per document |
| `extract-keywords` | `content/keywords.toml`: the papers' own declared keywords |
| `seed-topics` | `content/topic_seeds.json`: citekeys matching the seed phrases |
| `converge` | `content/topic_set.json`: emergent and named topics joined |
| `topic-graph` | `content/topic_graph.json` ([TOPIC-DISCOVERY.md](TOPIC-DISCOVERY.md)) |

A review report and a render are deliberately not stages: hosting them
here would make this layer import the review and drafting layers, and
make them wait on a running `sync`. None of the stages needs an LLM API
key. What each status means, and how to scope a run, is in
[LADDERS.md](LADDERS.md#-scoping-a-run-to-one-draft); which stage is
worth your time is in [RETRIEVAL.md](RETRIEVAL.md#-which-should-i-build).

A skill reads what this layer produced (`content/chroma/`,
`content/docling/`) when it exists and falls back to the lightweight
default when it does not.

## 🔍 Layer 4: the review layer

Thirteen aids behind one command, run over a finished draft (or, for `union`,
a book), and verbs that file no report: those that only read
(`activity`, `results`, and the cards' `sources`, `candidates`,
`uncited-cards` and `verbatim-cards`), and `feedback`, which checks the
comments an agent hands over on one section. [REVIEW.md](REVIEW.md) covers
what each answers; this section is the layer's boundary only:

- **A skill runs one only where its `SKILL.md` says so.** A genre skill
  runs `verbatim scan` before presenting, and `agenda-reviser` reads
  `review agenda` when asked. The rest are yours to run.
- **They take no lock**, so they keep working during a `sync`.
- **None of them gates anything, and none may be promoted to one.**

Output lands in `content/review/`, mirroring the draft's path, with
`chitragupta/core/review/__init__.py` owning that contract. The layer is
called *review*, not *verification*, because the gate is the
verification and lives in the drafting layer.

**Which side a check falls on is decided by what it is measured against,
not by how decidable its answer is.** The gate compares a citekey to the
ledger, which is ground truth, so an absolute verdict is available. A
check measured against a recorded preference or against a parse can be
wrong for reasons outside the draft. `quotation` is the hard case: its
answer is binary, but it is measured against today's parse, which a
re-parse or a switched backend can change, so it needs a third outcome,
`unverifiable`. Such a check reports and never blocks, whichever layer it
lives in. A harness may guarantee that it runs and that its findings are
seen, never that they were obeyed, which is why `DEVELOPER-AGENTS.md`
bars promoting any new check into a gate beside
`chitragupta/core/draft/citation_gate.py`.

`verbatim scan` is the gate's complement: the gate proves each citekey is
*real*, and the scan reports what *wording* came with it
([PLAGIARISM.md](PLAGIARISM.md)).

## ♻ Incremental by default, honest about failure

**Nothing is recomputed without a reason.** `sync`, the embedding index
and the Docling stage each skip input that has not changed, so a second
run over an unchanged corpus costs close to nothing and `sync` is safe on
a schedule. The topic model reuses its embeddings and clusters afresh.
**A stage that cannot run says so**, with `missing-binary`, `skipped` or `error`,
rather than crashing or silently succeeding.

## 🔁 What is reproducible, and what is not

Run the pipeline twice over an unchanged bibliography and some artifacts
come back byte-identical, some equivalent, and one genuinely different.

| Artifact | Stable across a re-run on unchanged input? |
| --- | --- |
| `content/ledger.sqlite` rows | **Yes, except `last_synced`**, which is wall-clock. Paths are stored relative, so moving the project re-parses nothing |
| `pdf_size`, `pdf_mtime_ns` | Only while the file is untouched; a fresh mtime causes a re-hash, not a re-parse |
| `content/parsed/<citekey>.txt`, `pdftotext` | **Yes**: byte-identical, measured |
| `content/parsed/<citekey>.txt`, `docling` | **No**, under a worker pool: about 1 in 300 differed |
| `content/parsed/<citekey>.passages.json` | **No**, and this is the one that matters (below) |
| `content/rendered/*.md`, `*.tex` | **Yes**: byte-identical, measured |
| `content/rendered/*.pdf`, `content/review/*.pdf` | **No**: the TeX engine embeds a timestamp and `/ID` |
| `content/review/*.md` and `.json` | **Yes**: no wall-clock line, so they diff against the next revision; only a `.run.json` records when a run was. A re-parse that moved a quoted span moves them too |
| `content/topics.json` | **Yes**, but a topic id is not a stable identifier: adding a document can renumber every topic |
| `content/retrieval_index.json`, `retrieval_passage_index.json`, `content/overlap/` | Caches: delete them and the next run rebuilds them |
| `content/chroma/` | Persistent and incremental; inherits its input text's instability |

**The passage sidecar.** Docling groups elements slightly differently
under load, and one passage is written per element, so a bibliography
entry can split in two or two can merge. About 1% of
across-configuration comparisons changed a passage's text. So:

- **A previously quoted span is not guaranteed to survive a re-parse.**
  If a reviewed quotation matters, the reviewed text is the artifact, not
  its offset.
- **Serial parsing is the stable configuration.** `[parser].workers = 1`
  (the default) has not been observed to vary. A pool on one quiet GPU
  kept passage text stable over 1,200 comparisons; a contended GPU did
  not.

Docling exposes no determinism setting, and torch's
`use_deterministic_algorithms` raises rather than degrades.
[bench/RESULTS.md](https://github.com/prasadtalasila/chitragupta/blob/main/bench/RESULTS.md)
has the measurements.

## 🚫 What this architecture does not do

- **It does not fetch papers** or write back to your reference manager.
- **It does not verify claims.** The gate guarantees a citekey is *real*,
  not that its sentence is *right*; the review aids help you check that.
- **It takes an outline only if you write one** (`spec.md` for a book,
  `outline.md` in a draft's dossier, [DOSSIER.md](DOSSIER.md)).
- **It notices a hand edit but does not adapt to it on its own**
  ([USER-EDITS.md](USER-EDITS.md)).
- **It does not mark in a draft who wrote a sentence, and will not.**
  `review authorship` keeps that record outside it
  ([DESIGN.md](DESIGN.md#-what-happens-to-prose-a-person-supplies)).

It also does not sandbox a PDF, a TeX run or Pandoc;
[SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md)
lists what it does and does not protect.

## 🔧 What each capability requires

| Capability | What it needs |
| --- | --- |
| Parse the bib file | `bibtexparser` (venv) |
| Extract PDF text | `pdftotext` (`os-deps` stage), or `docling` ([CONFIG.md](CONFIG.md#-backend-pdftotext-or-docling)) |
| Ledger, BM25 retrieval, gate, references, `md` render of a Markdown draft | stdlib only |
| Prose conformance (`draft style`) | stdlib, plus `vale` on PATH for the vendored rules |
| The webapp | `fastapi` and `uvicorn` (venv), and a harness for the agent |
| Docling, embeddings, BERTopic, `review support`'s model, `verbatim scan`'s embedding tier | venv, `enrich` extra |
| `tex`/`pdf` render | `pandoc`; for `pdf` also LuaLaTeX, `latexmk` and the fonts in `chitragupta/core/pdf_fonts.py` |
| `draft diff --format pdf` | `latexdiff` and `bibtexu`, plus the above |

## 🐍 Which interpreter, and why

| Tier | Needs | Commands |
| --- | --- | --- |
| 1 | bare `python`, stdlib only | every `draft`, `review` and `figure` command, `doctor`, and every `corpus` verb but `sync` |
| 2 | a venv with the base install | `corpus sync`, `webapp` |
| 3 | a venv with the `enrich` extra | `enrich`; the embedding search (`embed_index.search()`) that `deep-research`'s agents and `draft-reviser` may use |

The gate chain is deliberately in tier 1, so the pipeline's one safety
guarantee cannot be blocked by a broken or missing virtual environment
(PEP 668 makes that a slow fix on most distributions). Two review aids
reach past tier 1 for one optional part (`review support`'s model,
`verbatim scan`'s embedding tier) and say so when it is missing.
[CLI.md](CLI.md#-which-interpreter) has the detail.

**One entry point per layer, one level deep.** The command surface is
`chitragupta <layer> <verb>`, with `python -m chitragupta.<layer> <verb>`
alongside it for the hooks and skills ([PACKAGING.md](PACKAGING.md)). A
layer's code may nest as deep as it likes; its command surface does not.
The price is one silent trap. Modules under `core/` and `cli/` carry
no `__main__` block, so `python -m chitragupta.core.corpus.enrich.docling_parse`
imports the module and exits 0 having done nothing. Under a layer's own
name the same spelling (`chitragupta.enrich.docling_parse`) is an error
and exits 1, because `chitragupta/enrich.py` is one file and not a
package. `chitragupta/sync.py` refuses by name, because it
is the spelling that sits in a crontab: it prints the command to use and
exits **64**. `tests/test_command_depth_scan.py` pins the rule in code and
prose.

Every `--help` uses `ClickParser` from `chitragupta/cli/help_format.py`:
argparse laid out the way click prints it, with no new dependency.
`--help` needs no `config.toml`. Without one, only `init`, `install` and
`doctor` run; every other command prints one line and exits 2 (3 for
`draft gate`), because `cli/entry.py` guards the import that reads the
config. `tests/cli/test_help_everywhere.py` and
`tests/cli/test_no_project.py` walk every command for both.

## 🪜 Ladders and tiers

A **ladder** is a chain the code walks *automatically*, falling to the
next rung when one cannot answer: evidence passages, the enrichment text
source, and the accelerator. A **tier** is a menu you choose from, with
no automatic descent: the parser backend, the interpreter, the render
format. A ladder degrades quietly; a tier fails loudly and says what is
missing. [LADDERS.md](LADDERS.md) has each one and what its bottom rung
costs. The detection tiers of `verbatim scan` are the exception: all that
can run do ([PLAGIARISM.md](PLAGIARISM.md#-how-the-tiers-were-chosen)).

## 🔒 One writer at a time

`sync` and the enrichment layer take the same lock,
`content/pipeline.lock.db`. The second writer to start exits `2`, and the
lock releases itself if its holder is killed. Readers are never blocked:
`corpus ledger`, the gate, retrieval and the review layer all run during
a sync. [DESIGN.md](DESIGN.md#-one-writer-at-a-time) has the reasoning.
