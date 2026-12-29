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
same document by turns. You curate the library, decide the scope, steer
and edit. Chitragupta retrieves sources from your corpus, writes drafts
grounded in them, verifies every citation mechanically, and records the
judgment behind each draft, so that changing it months later is an edit
and not a rewrite.

You contribute in three ways, and each has a mechanical effect:

- **Declare structure before drafting.** An optional outline carries,
  per section, a brief the draft must obey but never show, your own
  prose as claims to be grounded, and the retrieval queries to run
  verbatim.
- **Write prose directly.** The pipeline grounds a section you wrote
  against the corpus. Any sentence it cannot ground is dropped *and
  named back to you*.
- **Edit what the model produced.** A text fingerprint notices that the
  draft moved, reports what went stale, and offers (never applies) one
  further retrieval round with your new wording as the query.

The pipeline cannot cite a paper you have not catalogued, so *"the
corpus does not contain this"* is a frequent and deliberate answer.

### 🔑 The one rule

Asked to write a literature review, language models fabricate citations
at rates measured in the double digits, and fabricated placeholder
references have reached real published papers. Retrieval-augmented
generation makes that *unlikely*, but nothing stands between a generated
citekey and the rendered document. Chitragupta puts something there:

> **A citekey may only be used if it appears in your own `.bib` export
> *and* was picked up into the ledger by a real parse of a real PDF.**

Architecture enforces that sentence, not a prompt: the bibliography you
export is the only way a source gets in, and one blocking check, the
citation gate, is the only way a draft gets out. A gate failure loops
back to drafting, not to you.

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

You need Python 3.12 or newer. A coding agent that runs shell commands
(Claude Code, Codex, OpenCode) can do the pip install for you: give it
[the install prompt](docs/install-prompt.txt). By hand, there are two
ways to get a project directory, and the steps after them are the same:

```bash
# pip install: for using the pipeline. The venv avoids Debian/Ubuntu's
# PEP 668 error and lets the agent's hooks import chitragupta.
mkdir my-project && cd my-project
python3 -m venv .venv-full && source .venv-full/bin/activate
pip install chitragupta-cli
chitragupta init                      # config.toml, every agent's folder, papers/, content/, docs
chitragupta install os-deps           # TeX Live, Pandoc, poppler, ripgrep. Debian/Ubuntu, needs root
chitragupta doctor                    # what is still missing
chitragupta install enrich            # optional, several GB: the enrichment layer, below
chitragupta install images            # optional: the ai-images skill; its model (about 15 GB)
                                      # downloads into ~/.cache/huggingface on first use
```

**Keep the `-cli` in the name.** `chitragupta` on PyPI is a different
project, and installing it in the same environment breaks this one. To
recover, remove both and install again
([why](docs/PACKAGING.md#-three-names-one-of-them-registered)):

```bash
python -m pip uninstall -y chitragupta chitragupta-cli
python -m pip install chitragupta-cli
```

```bash
# git checkout: for working on the pipeline itself -- see DEVELOPER-AGENTS.md.
# The script creates .venv-full and config.toml if they are absent.
git clone https://github.com/prasadtalasila/chitragupta && cd chitragupta
bash scripts/install_full_pipeline.sh all
source .venv-full/bin/activate
```

```bash
# 1. Fill papers/ from your reference manager. docs/ZOTERO.md has both ways:
#    chitragupta-importer, or Zotero's BibTeX export with "Export Files"
#    ticked, saved as `bibliography`. Don't rename or move the PDF folder.
#      papers/bibliography.bib
#      papers/bibliography/files/<id>/<name>.pdf
mkdir -p papers && cp -r /path/to/your/export/. papers/

# To work in the browser, start the webapp and do the rest there. A git
# checkout builds it first (docs/PACKAGING.md).
chitragupta webapp --agent claude  # or codex, opencode

# 2. Sync the corpus. A citekey that later drops out of the bib file is only
#    *reported*; --remove-stale deletes its row once you've read that list.
#    The citation gate fails on such a key until an export restores it.
chitragupta corpus sync            # or: python -m chitragupta.corpus sync

# 3. Inspect what it found. Read-only, takes no lock.
chitragupta corpus ledger

# 4. In your coding agent (Claude Code, Codex or OpenCode), ask for a draft, e.g.:
#    "write a survey section on digital twin composability"
#    "draft a thesis chapter on runtime verification for autonomous robots"
#    "write a textbook chapter introducing digital twin asset reuse"
#    "write a tutorial that builds a minimal digital twin asset from scratch"
#    "do deep research on fault injection for digital twin testbeds"
# The matching skill picks it up, and runs gate -> references -> render itself.
# docs/LLM-AGENTS.md has each agent's setup and skill names.
```

From here, [Quickstart in the webapp](docs/web/QUICKSTART.md) carries on
in the browser, and [The full first run, step by
step](docs/CLI.md#-the-full-first-run-step-by-step) in the terminal.
[docs/CLI.md](docs/CLI.md) has every command, the thirteen review aids
that check a finished draft against its sources included.

## 🧠 The enrichment layer

Everything above works without it. The enrichment layer is a second,
optional pass over the same corpus that buys four things: layout-aware
parsing that yields quotable passages, semantic search that finds a
paper arguing your point in different words, topic modelling, and the
topic graph that `corpus discover` and the webapp's Topics views read.

```bash
chitragupta enrich --stages docling,embed      # or: python -m chitragupta.enrich --stages docling,embed
chitragupta enrich                             # all seven stages
```

A first full-corpus parse takes tens of minutes and the dependencies are
several gigabytes, so **no genre skill builds it for you**; the skills
read what is there and fall back to the lightweight default when it
isn't. Each stage probes its own prerequisites and reports `ok`,
`partial`, `skipped` or `error`. No stage needs an LLM API key.

[docs/RETRIEVAL.md](docs/RETRIEVAL.md) says which stage is worth the
cost, and [docs/TOPIC-DISCOVERY.md](docs/TOPIC-DISCOVERY.md) what the
topic stages produce.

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

[docs/INDEX.md](docs/INDEX.md) lists every document, split by whether
you are using the pipeline or working on it.
[docs/FEATURES.md](docs/FEATURES.md) is everything it does on one page,
and [docs/PERFORMANCE.md](docs/PERFORMANCE.md#-hardware-requirements)
has the hardware requirements.

## 🙏 Acknowledgements

This project borrows from several others: the deep-research skill's
7-phase method, the clean-code checklist its own code standard is written
against, and the harness-engineering reading list behind much of
`.claude/`.
[docs/INSPIRATION.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/INSPIRATION.md)
credits each, and
[THIRD-PARTY-NOTICES.md](https://github.com/prasadtalasila/chitragupta/blob/main/THIRD-PARTY-NOTICES.md)
lists the files written elsewhere that ship here, with their licences
and copyright lines.
