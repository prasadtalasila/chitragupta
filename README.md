<!-- The H1 follows the centred logo block rather than opening the file.
     MD033 is already relaxed for that <picture> element; this is the
     same exception for the heading rule it displaces. -->
<!-- markdownlint-disable-next-line MD041 -->
<p align="center">
  <picture>
    <source media="(prefers-color-scheme: dark)"
            srcset="docs/logo-dark.svg">
    <img src="docs/logo.svg" alt="chitragupta" height="72">
  </picture>
</p>

<p align="center">
<b>Turns a BibTeX bibliography into grounded survey papers, thesis chapters,
undergraduate textbook chapters, hands-on tutorials, deep-research reports
and books</b>, with every citation
traceable back to a paper the bibliography actually holds.
</p>

<p align="center">
Named for the Hindu god who keeps the ledger of every deed and audits souls
against it. This does the same to citations.
<!-- Absolute on purpose. This is a raw HTML anchor inside a centred block,
     and MkDocs only rewrites Markdown links, so a relative `docs/NAME.md`
     here resolves on GitHub and 404s on the docs site. Making it a Markdown
     link is not the fix: CommonMark treats the inside of an HTML block as
     raw text, so GitHub would stop rendering it. -->
<a href="https://github.com/prasadtalasila/chitragupta/blob/main/docs/NAME.md"
>See more</a>.
</p>

---

- [What it is](#-what-it-is)
- [Quickstart](#-quickstart)
- [The enrichment layer](#-the-enrichment-layer)
- [Documentation](#-documentation)
- [Acknowledgements](#-acknowledgements)

## ✍ What it is

Chitragupta is a local-first system for **co-authoring scholarly prose
over a corpus you curated**: a human and a language model write the
same document by turns, each contributing where it is stronger. You
curate the library, decide the scope, steer, and edit; Chitragupta
retrieves sources from your corpus, writes drafts grounded in them,
verifies every citation mechanically, and remembers the judgment behind
each draft, so that changing it months later is an edit, not a rewrite
from scratch.

You contribute in three ways, and each has a mechanical effect rather
than a rhetorical one:

- **Declare structure before drafting.** An optional outline carries,
  per section, a brief the draft must obey but never show, your own
  prose as claims to be grounded, and the exact retrieval queries to
  run verbatim instead of letting the model invent sub-themes.
- **Write prose directly.** A section written by hand is a first-class
  input: the pipeline grounds it against the corpus, and any sentence
  it cannot ground is dropped *and named back to you*. That is
  deliberately the opposite of a tool that edits your draft.
- **Edit what the model produced.** A text fingerprint notices the
  draft moved, surfaces what went stale, and offers (never applies)
  one further retrieval round in which your own new wording *is* the
  query.

The design has a cost: the pipeline cannot cite a paper you have not
catalogued, and *"the corpus does not contain this"* is a frequent and
deliberate answer. You supply the argument and the corpus supplies the
warrant; where it cannot, the sentence does not ship.

### 🔑 The one rule

Asked to write a literature review, language models fabricate citations
at rates measured in the double digits, and fabricated placeholder
references have reached real published papers. Most authoring software
answers this with retrieval-augmented generation (RAG), which makes
fabrication *unlikely* but not impossible: the model is *asked* not to
invent a reference, and nothing stands between a generated citekey and
the rendered document. Many such tools also keep no record of why a
draft says what it says, so a later change starts from a blank page.
Chitragupta puts something there:

> **A citekey may only be used if it appears in your own `.bib` export
> *and* was picked up into the ledger by a real parse of a real PDF.**

That sentence is enforced by architecture, not by prompt: the
bibliography you export is the only way a source gets in, and one
blocking check, the citation gate, is the only way a draft gets
out. A gate failure loops back to drafting, not to you.

<!-- markdownlint-disable-next-line MD033 -->
<p align="center">
<img src="docs/images/demo.gif" alt="Animated recording: the webapp
opens a draft of the sample project, gates it, works its outline,
retrieval and review steps, hands it to an agent, browses the corpus and
its topics, and syncs; then a terminal runs the same pipeline's
commands, from corpus sync and topic discovery to the citation gate and
the review aids." width="704">
</p>

## 🚀 Quickstart

A coding agent that runs shell commands (Claude Code, Codex, OpenCode)
can do the pip install below for you and ask which optional features
you want: give it [the install prompt](docs/install-prompt.txt), as
[INSTALL-WITH-AN-AGENT.md](docs/INSTALL-WITH-AN-AGENT.md) says.

Two ways to get a project directory, and everything from step 2 onward
is identical either way. Pick whichever matches what you're doing:

```bash
# pip install: for using the pipeline. The venv is what avoids Debian/
# Ubuntu's PEP 668 error and keeps Claude Code's hooks able to import
# chitragupta -- docs/CLI.md's Installing says why the name matters.
mkdir my-project && cd my-project
python3 -m venv .venv-full && source .venv-full/bin/activate
pip install chitragupta-cli
chitragupta init                      # config.toml, every agent's folder, papers/, content/, docs
chitragupta --help                    # every command, one per line; COMMAND --help for its flags
chitragupta install os-deps           # TeX Live, Pandoc, poppler, ripgrep. Debian/Ubuntu, needs root
chitragupta install enrich            # optional, several GB -- only step 4 uses it
chitragupta install images            # optional -- only the ai-images skill uses it; its model
                                      # (about 15 GB) downloads into ~/.cache/huggingface
```

```bash
# git checkout: for working on the pipeline itself -- see DEVELOPER-AGENTS.md.
# Same .venv-full; the script creates it if absent, reuses it if not, and
# creates config.toml from config.toml.example the first time.
git clone https://github.com/prasadtalasila/chitragupta && cd chitragupta
bash scripts/install_full_pipeline.sh all
source .venv-full/bin/activate
```

```bash
# 1. Export Zotero's library: format BibTeX, tick "Export Files", save it
#    as `bibliography` inside papers/. Each entry's file field is relative
#    to the .bib, so don't rename or move the companion folder afterwards
#    -- see docs/ZOTERO.md.
#      papers/bibliography.bib
#      papers/bibliography/files/<id>/<name>.pdf
mkdir -p papers && cp -r /path/to/your/export/. papers/

# ...only if your field has its own acronyms (DT, FMU, ...) beyond the
#    PDF/CPU/URL/API/HTML every draft already gets. assets/style/README.md.
# cp assets/style/acronyms.toml.example content/acronyms.toml
# # then point [style].acronyms in config.toml at it

# start the webapp if you want to work in browser, continue with cli otherwise
chitragupta webapp --agent claude  # codex,opencode are also supported

# 2. Sync the corpus layer from papers/bibliography.bib. A citekey that
#    later drops out of the bib file is only *reported*; --remove-stale
#    deletes the row once you've read that list. docs/ZOTERO.md has why
#    the default is report rather than delete.
chitragupta corpus sync            # or: python -m chitragupta.corpus sync
# chitragupta corpus sync --remove-stale

# 3. Inspect what it found. Read-only, takes no lock.
chitragupta corpus ledger

# 4. Optional: the enrichment layer -- layout-aware parsing, semantic
#    search, topic clustering. No skill builds it for you, so skip it on a
#    first run. Needs the enrich extra above; chitragupta doctor says
#    whether you have it. "The enrichment layer" below, then
#    docs/RETRIEVAL.md, say which stage is worth the cost.

# 5. In your coding agent (Claude Code, Codex or OpenCode), ask for a draft, e.g.:
#    "write a survey section on digital twin composability"
#    "draft a thesis chapter on runtime verification for autonomous robots"
#    "write a textbook chapter introducing digital twin asset reuse"
#    "write a tutorial that builds a minimal digital twin asset from scratch"
#    "do deep research on fault injection for digital twin testbeds"
# The matching skill in that agent's skills folder picks this up automatically,
# including its own gate -> references -> render chain (chitragupta draft <verb>).
# docs/LLM-AGENTS.md has each agent's setup and skill names.
```

Every command that chain runs, every way to re-run one by hand, and all
eleven review-layer commands for checking a finished draft against its
sources are in
[docs/CLI.md](docs/CLI.md). Its section [The full first run, step by
step](docs/CLI.md#-the-full-first-run-step-by-step) walks the whole
sequence above and everything that follows it, in order.

## 🧠 The enrichment layer

Everything above works without it. The enrichment layer is a second,
optional pass over the same corpus that buys four things: layout-aware
parsing that yields quotable passages, semantic search that finds a
paper arguing your point in different words, topic modelling over the
whole corpus, and the topic graph that `corpus discover` and the
webapp's Topics views read.

```bash
chitragupta enrich --stages docling,embed      # or: python -m chitragupta.enrich --stages docling,embed
chitragupta enrich                             # all seven stages
```

It costs real time and disk (a first full-corpus parse is measured in
tens of minutes, and the enrich dependency group is several gigabytes),
so you build it deliberately. **No genre skill builds it for you.**
The skills read what is already there and fall back to the lightweight
default when it isn't. Inside the layer, every stage probes its own
prerequisites and reports `ok`, `partial`, `skipped` or `error` rather
than assuming. No stage needs an LLM API key; this repository
intentionally has none.

Which stage is worth the cost is [docs/RETRIEVAL.md](docs/RETRIEVAL.md)'s
question; what the topic stages produce and how to explore it is
[docs/TOPIC-DISCOVERY.md](docs/TOPIC-DISCOVERY.md)'s.

## 📖 Research Citation

When Chitragupta is used in academic work, the following reference may be used:

```bibtex
@software{talasila2026chitragupta,
author = {Prasad Talasila},
title = {Chitragupta: An automated research pipeline for literature review and thesis drafting},
year = {2026},
url = {https://github.com/prasadtalasila/chitragupta},
publisher = {GitHub}
}
```

## 🗂 Documentation

Everything beyond this overview lives in one document per question.
[docs/INDEX.md](docs/INDEX.md) lists them all, split by whether you are
using the pipeline or working on it, and hardware requirements are in
[docs/PERFORMANCE.md](docs/PERFORMANCE.md#-hardware-requirements).

## 🙏 Acknowledgements

This project borrows from several others: the deep-research skill's
7-phase method, the clean-code checklist its own code standard is written
against, and the harness-engineering reading list behind much of
`.claude/`. Each is credited, with what was taken and what deliberately
was not, in
[docs/INSPIRATION.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/INSPIRATION.md).
The files it ships that were written elsewhere, with their licences and
copyright lines, are listed in
[THIRD-PARTY-NOTICES.md](https://github.com/prasadtalasila/chitragupta/blob/main/THIRD-PARTY-NOTICES.md).
