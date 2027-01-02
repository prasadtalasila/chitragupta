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
<b>A local workspace for researching, writing, reviewing and assembling
scholarly documents from your own library of papers</b>: surveys, thesis
and textbook chapters, tutorials, deep-research reports and whole books,
with every citation traceable to a paper you hold.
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

- [What it does](#-what-it-does)
- [How you work with it](#-how-you-work-with-it)
- [What keeps a draft honest](#-what-keeps-a-draft-honest)
- [Quickstart](#-quickstart)
- [The enrichment layer](#-the-enrichment-layer)
- [Documentation](#-documentation)

## ✍ What it does

Chitragupta is for **co-authoring scholarly prose with a language model
over a library you chose**. You pick the papers, set the scope, steer and
edit. A coding agent (Claude Code, Codex or OpenCode) searches your
papers and writes, through chitragupta's skills. Chitragupta does the
searching, checking, record-keeping and typesetting around both of you,
on your own machine, in the browser or in a terminal.

<!-- markdownlint-disable-next-line MD033 -->
<p align="center">
<img src="docs/images/demo.gif" alt="Animated recording: the webapp
opens a draft of the sample project, gates it, works its outline,
retrieval and review steps, hands it to an agent, browses the corpus and
its topics, and syncs; then a terminal runs the same pipeline's
commands, from corpus sync and topic discovery to the citation gate and
the review aids." width="704">
</p>

| Stage | What you can do |
| --- | --- |
| **Build a corpus** | Import from Zotero, a BibTeX file or a folder of PDFs, then parse every paper into text, figures and equations you can search and read |
| **Explore it** | Ask your papers a question and keep the answer; map their topics and how they connect; see which papers yours cite and which you are missing |
| **Plan** | Declare an outline with briefs, claims and queries; start from a skeleton of points you can cut and reorder; say who the reader is with a reader card; learn a style from example papers |
| **Write** | Draft a survey, thesis chapter, textbook chapter, tutorial, deep-research report or verbatim digest, with figures drawn for it |
| **Revise** | Edit by hand or ask the agent; rewrite a passage you select; carry a section to another draft; compare, snapshot and roll back versions |
| **Review** | Run thirteen checks: what supports each citation, copied wording, exact quotations, uncited claims, coverage, figures, and whether your reader could follow it |
| **Assemble a book** | Sign off an outline, accept chapters one by one, keep terms and cross-references consistent, and build one LaTeX book with its PDF |
| **Publish and keep** | Render to PDF, Word, LaTeX or Markdown with a numbered reference list; export a draft with its whole record, and restore it elsewhere |

[docs/FEATURES.md](docs/FEATURES.md) lists every feature.

## 🤝 How you work with it

**In the browser or the terminal.** `chitragupta webapp` opens a local
app: your drafts beside their steps and findings, the corpus with its
papers and topic graph, a book screen, and the agent in a pane of its
own. The `chitragupta` command does the same work from a terminal, and
both run the same code.

**With the agent you already use.** Ask in ordinary words, such as
"write a survey section on digital twin composability". Eighteen skills
cover writing, revising, reviewing, figures and books. What the agent may
run or change without asking you first is limited by a written policy.

**Over months, not one session.** Every draft keeps a *dossier*: its
scope, reader, evidence, rejected sources, your steering and its
versions. A later session picks the draft up from there, so a change is
an edit and not a rewrite. The dossier also records who wrote which
words, you, a co-author or the agent.

**In your own voice.** You can write sections yourself and have their
claims backed by your papers, and teach it your preferences by accepting
or dismissing its suggestions.

## 🔑 What keeps a draft honest

A language model writes fluently whether or not a source supports it.
Chitragupta checks the text from several sides, while you write and
after:

1. **Real citations only.** The citation gate stops a draft that cites a
   paper your corpus does not hold, so an invented reference never
   reaches the finished document.
2. **Claims linked to your papers.** Each citation can show the passage
   behind it. Reviews point out claims with no citation, and citations
   whose source does not seem to support them.
3. **Plagiarism checks.** The draft is compared with every paper in the
   corpus, cited or not, for copied and closely reworded passages.
   Quotations are checked against the source's exact words.
4. **Writing standards.** Spelling, dialect, acronyms, wordiness, and
   the numbering of figures, tables and equations are checked against
   one house standard, with a one-step fix where there is one.
5. **Feedback as you write.** In the webapp's editor, misspelt words are
   underlined as you type, and findings appear as cards beside the lines
   they are about. Select a passage to have the agent suggest a rewrite.

Only the first can stop a draft. The others show you the evidence, and
you decide.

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
# 1. Fill papers/ with your library: papers/bibliography.bib and its PDFs.
#    docs/IMPORT-CORPUS.md has the other sources and the options.
uv tool install chitragupta-importer
chitragupta-importer zotero --data-dir ~/Zotero --out papers

# 2. Sync the corpus: parse every paper, and list what was found.
chitragupta corpus sync
chitragupta corpus ledger

# 3. Work in the browser. A git checkout builds the webapp first
#    (docs/PACKAGING.md).
chitragupta webapp --agent claude     # or codex, opencode
```

Then choose a card under **Start a draft**. To stay in the terminal, open
your agent in the project directory and ask for a draft instead:

```text
write a survey section on digital twin composability
draft a thesis chapter on runtime verification for autonomous robots
write a textbook chapter introducing digital twin asset reuse
write a tutorial that builds a minimal digital twin asset from scratch
do deep research on fault injection for digital twin testbeds
```

The matching skill writes the draft, passes it through the gate, builds
its reference list and renders it. Carry on with the
[webapp quickstart](docs/web/QUICKSTART.md) or the
[command-line quickstart](docs/CLI-QUICKSTART.md).

## 🧠 The enrichment layer

Everything above works without it, except the topic map, search by
meaning, and figures and equations from your papers. Those come from a
second, optional pass over the corpus:

```bash
chitragupta enrich --stages docling,embed      # layout-aware parsing and semantic search
chitragupta enrich                             # all seven stages, topics included
```

The dependencies take several gigabytes and a first run takes tens of
minutes, so nothing starts it for you. No stage needs an LLM API key.
[docs/RETRIEVAL.md](docs/RETRIEVAL.md) says which stage is worth its
cost.

## 🗂 Documentation

| Read | For |
| --- | --- |
| [Features](docs/FEATURES.md) | everything it does, on one page |
| [Import your library](docs/IMPORT-CORPUS.md) | getting papers in |
| [The command line](docs/CLI-OVERVIEW.md) | working in a terminal, page by page |
| [The webapp](docs/web/README.md) | working in the browser, page by page |
| [LLMs and coding agents](docs/LLM-AGENTS.md) | setting up each agent |
| [Glossary](docs/GLOSSARY.md) | the words used here |
| [Hardware requirements](docs/PERFORMANCE.md#-hardware-requirements) | what machine you need |
| [Documentation index](docs/INDEX.md) | every other document, for users and for developers |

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
