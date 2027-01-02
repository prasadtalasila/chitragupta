# 🗂 Documentation index

Status: **reference.**

[README.md](../README.md) is the overview: what the pipeline is, how to
get it running, and what it needs. Every other question has one
document, listed here under what you are doing: using the pipeline, or
working on it.

The split follows the task, not the person, and one session can switch
between the two. [CLAUDE.md](../CLAUDE.md) is the one-screen router for
that switch.

## ▶ Using it

### 🚀 Getting started

| Document | Answers |
| --- | --- |
| [FEATURES.md](FEATURES.md) | What can it do for me? The whole capability surface in one place, written for someone deciding whether it fits: from getting a library in, through topic discovery, drafting and review, to what it deliberately does not do |
| [IMPORT-CORPUS.md](IMPORT-CORPUS.md) | How do I get my library and its PDFs into `papers/`, from Zotero, a BibTeX file or a folder of PDFs? The guide to `chitragupta-importer` |
| [LLM-AGENTS.md](LLM-AGENTS.md) | Which coding agents and models can I use, and how do I set a project up for each? |
| [DOCKER.md](../DOCKER.md) | How do I run this in a container? |
| [WINDOWS.md](WINDOWS.md) | What works on Windows and WSL2, and how do I install it there? |
| [examples/README.md](examples/README.md) | What do a corpus, a dossier, a draft and a review report look like? A committed sample project, artefact by artefact |
| [DEMO.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/DEMO.md) | What does running it look like? The webapp, then the terminal, recorded against the committed sample project |

### ⌨ CLI

| Document | Answers |
| --- | --- |
| [CLI-OVERVIEW.md](CLI-OVERVIEW.md) | How do I work in a terminal? Where to start, and the page for each task |
| [CLI-QUICKSTART.md](CLI-QUICKSTART.md) | What do I type, in order, from an empty directory to a first draft? |
| [PACKAGING.md](PACKAGING.md) | What does the package install, and which commands does it give me? |
| [GENRE.md](GENRE.md) | Which of the eighteen skills writes what? How to pick a genre, how to get a skeleton of points before the prose, what each one refuses to do, and why changing an existing draft never goes back through the genre skill |
| [WRITING-PROCESS.md](WRITING-PROCESS.md) | How do I go from a bare corpus to a finished draft, or a whole book, in order? The step-by-step walkthrough tying the rest of this table together |
| [WRITE-A-SURVEY.md](WRITE-A-SURVEY.md), [WRITE-A-THESIS-CHAPTER.md](WRITE-A-THESIS-CHAPTER.md), [WRITE-A-TEXTBOOK-CHAPTER.md](WRITE-A-TEXTBOOK-CHAPTER.md), [WRITE-A-TUTORIAL.md](WRITE-A-TUTORIAL.md), [WRITE-A-DEEP-RESEARCH-REPORT.md](WRITE-A-DEEP-RESEARCH-REPORT.md) | How do I write one of these, step by step, on the sample project? |
| [VERBATIM-DIGEST.md](VERBATIM-DIGEST.md) | How do I get the papers' own words on a topic into one private study file, and how do I know which sentences in it are not the papers'? The `review-digest` skill and the `review digest` aid |
| [WRITE-A-BOOK.md](WRITE-A-BOOK.md) | How do I write a book, from its outline to one PDF? |
| [FIGURE-DRAWER.md](FIGURE-DRAWER.md) | How do I get a figure into a draft? What to ask for, what the `figure-drawer` skill writes, a worked example, and what to do when a figure breaks the PDF |
| [MANUAL-FIGURE.md](MANUAL-FIGURE.md) | How do I correct a figure with a pen, or add one from a hand sketch? What to photograph, the read-back of your marks, and how unclear marks are handled |
| [ARTWORK.md](ARTWORK.md) | How do I make a cover or an illustration, repeat it exactly, or refine it from a reference image? The `ai-images` skill, the settings each PNG records, and `--from` and `--ref` |
| [DRAFT-ITERATION.md](DRAFT-ITERATION.md) | What does a draft's dossier hold, and how do I change a draft weeks later without re-running the pipeline that produced it? |
| [USER-EDITS.md](USER-EDITS.md) | I edited a draft myself, by hand. How do I hand it back so the pipeline picks the edit up cleanly, and what does it check for when I do? |
| [CARRY-TEXT.md](CARRY-TEXT.md) | How do I copy or move a section from one draft to another, with its evidence, figures and equations, and undo it? What travels, file by file, and what does not |
| [REVIEWER-COPY.md](REVIEWER-COPY.md) | How do I prepare a copy of a draft for a reviewer? |
| [MIGRATION.md](MIGRATION.md) | How do I back up my drafts, restore them, or move a project to another directory, another computer or a container without parsing my library again? |
| [DOSSIER.md](DOSSIER.md) | What is each file in a dossier, and which command writes it? |
| [REVIEW.md](REVIEW.md) | What does each review aid check, and how far can I trust its report? |
| [AGENDA.md](AGENDA.md) | How do I read the merged worklist, and accept or repair what is on it? |
| [PROFILES.md](PROFILES.md) | Could one kind of reader follow my draft? How to describe a reader on a card, have an agent read the draft as that reader, and answer what it found |
| [CITATION-PROVENANCE.md](CITATION-PROVENANCE.md) | What does the provenance report say, and how do I read it? |
| [PLAGIARISM.md](PLAGIARISM.md) | How much of a draft's wording came from its sources? What the verbatim `overlap`/`scan` checks catch, and (just as important) what they cannot see, since these drafts are LLM-written and the tier that catches a genuine restatement does not run everywhere |
| [WRITING-STANDARDS.md](WRITING-STANDARDS.md) | What prose standards do the genre skills follow? (Where they come from is in [INSPIRATION.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/INSPIRATION.md).) |
| [figure-checks/README.md](figure-checks/README.md) | What does a `figure check` finding mean, and how do I fix it? Every rule in one sentence, then a page per family with a faulty and a fixed figure for each |
| [TOPIC-DISCOVERY.md](TOPIC-DISCOVERY.md) | How are topics found and linked, and what does each number mean? |
| [EXPLORE-CLI.md](EXPLORE-CLI.md) | How do I find out what my corpus is about, and how its topics connect? |
| [CLI-CHEATSHEET.md](CLI-CHEATSHEET.md) | What do I type to do this? The common commands by task, on one page |
| [CLI.md](CLI.md) | What commands are there, what flags does each take, and which interpreter does it need? |

### 🖥 Webapp

| Document | Answers |
| --- | --- |
| [web/README.md](web/README.md) | How do I draft in a browser? Where to start in the webapp, and the page for each task |
| [web/TUTORIAL.md](web/TUTORIAL.md) | I have never used the webapp. What do I click first? A 20-minute lesson on the sample project |
| [web/USER-INTERFACE.md](web/USER-INTERFACE.md) | What is each part of the webapp's screen, and what does it do? |
| [web/QUICKSTART.md](web/QUICKSTART.md) | How do I get from a project to a first draft in the browser? |
| [web/IMPORT-LIBRARY.md](web/IMPORT-LIBRARY.md) | How do I sync and enrich the corpus from the browser? |
| [web/SETUP.md](web/SETUP.md) | How do I change the project's settings in a form? |
| [web/WRITING-A-DRAFT.md](web/WRITING-A-DRAFT.md) | How do I write a survey, chapter, tutorial, report or digest? |
| [web/OUTLINE-AND-RETRIEVAL.md](web/OUTLINE-AND-RETRIEVAL.md) | How do I plan the sections and gather the evidence? |
| [web/WRITING-A-BOOK.md](web/WRITING-A-BOOK.md) | How do I write a book on the Book screen? |
| [web/FIGURES-AND-TLDR.md](web/FIGURES-AND-TLDR.md) | How do I add a figure, or a one-paragraph summary of a paper? |
| [web/DRAFT-ITERATION.md](web/DRAFT-ITERATION.md) | How do I read, edit, rewrite and roll back a draft? |
| [web/BACKUP.md](web/BACKUP.md) | How do I snapshot, compare, back up and restore a draft? |
| [web/REVIEW.md](web/REVIEW.md) | How do I run the checks and read what they found? |
| [web/PROFILES.md](web/PROFILES.md) | How do I make a reader card and have a draft read as that reader? |
| [web/QUERY.md](web/QUERY.md) | How do I ask my papers about a subject and keep the answer? |
| [web/EXPLORE.md](web/EXPLORE.md) | How do I explore the topic graph and the citations? |
| [web/CHEATSHEET.md](web/CHEATSHEET.md) | Which button does this task? |
| [web/KEYBOARD-SHORTCUTS.md](web/KEYBOARD-SHORTCUTS.md) | Which keys does the webapp take, on Windows, Linux and macOS? |

### 🔭 Understanding the system

| Document | Answers |
| --- | --- |
| [GLOSSARY.md](GLOSSARY.md) | The working vocabulary (citekey, ledger, dossier, gate, topic, review aid), each defined by what it is *to you*, grouped by when you first meet it. Read it once and every other document gets easier |
| [SOUL.md](../SOUL.md) | One page: why this exists, the one invariant, and what it refuses to become |
| [NAME.md](NAME.md) | Why is it called chitragupta, and why is the package `chitragupta-cli`? |
| [CLAUDE.md](../CLAUDE.md) | One screen: which of the two agent guides applies to the task you are about to start, and the one rule that binds both |
| [AGENTS.md](https://github.com/prasadtalasila/chitragupta/blob/main/AGENTS.md) | The rules an agent *drafting with* this pipeline must follow; above all, never fabricate a citekey |
| [ARCHITECTURE.md](ARCHITECTURE.md) | What runs, what does each part write, which parts are optional, and why do some commands need the venv? |
| [DIAGRAMS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/DIAGRAMS.md) | The workflow drawn fourteen ways: six by depth, three by genre, three in an appendix, two for topic discovery. Pick the one that matches what you already know |
| [LADDERS.md](LADDERS.md) | Where does the pipeline choose between two ways of doing one job? Every ladder it walks for you and every tier you pick yourself, and what the bottom rung costs |
| [RETRIEVAL.md](RETRIEVAL.md) | BM25, embeddings, topic models: which one answers my question, and which is worth building? |
| [PROMPTS.md](PROMPTS.md) | What does the prompt sent to the model contain, layer by layer, for a single-context genre skill and for the multi-agent `deep-research` skill, and why don't the two look the same? |
| [COMMUNICATION-MODEL.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/communication-model/COMMUNICATION-MODEL.md) | What should a draft be specified by? A proposal, built only in part: a graph of the subject, a reader profile, a genre and an author profile, with the checks they imply |
| [technical-repertoire/](https://github.com/prasadtalasila/chitragupta/blob/main/docs/communication-model/technical-repertoire/README.md) | How do good books explain technical subjects? A catalogue of writing techniques, each with a check, and the twelve books it was drawn from |
| [reader/](https://github.com/prasadtalasila/chitragupta/blob/main/docs/communication-model/reader/README.md) | Where do the sample reader cards come from? How they were made, two sample profiles behind them, and which have been tried |

### ⚙ Choosing settings

| Document | Answers |
| --- | --- |
| [CONFIG.md](CONFIG.md) | What settings exist, what values does each accept, and what is the default? Starts with a minimal `config.toml`. Includes `[parser].backend`, which decides how faithfully your PDFs are read |
| [PERFORMANCE.md](PERFORMANCE.md) | What does each setting *cost*? Every measured figure in one place, organised by setting |
| [PDF-PARSER.md](PDF-PARSER.md) | Which PDF backend should I use, why were two dropped, and why was each newer candidate not adopted? |

## 🤝 Working on it

| Document | Answers |
| --- | --- |
| [RENDERING-FLOW.md](RENDERING-FLOW.md) | How does a draft's citation resolve into a rendered bibliography, which of five possible stores does a `.tex` fragment's citation defer to, and what happens to a figure on the way through? |
| [ROUTE-MAP.md](ROUTE-MAP.md) | Where is each command in the webapp, and which commands are in only one of the two? |
| [REJECTION.md](REJECTION.md) | Why is turning a source *down* the judgment this pipeline is most careful about? The reasoning behind a retrieval change that was built and then withdrawn, and what was kept from it |
| [TOKENS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOKENS.md) | Where do a run's tokens go, which of them get billed once and which get billed every turn, and how do I measure that without paying for a full run? |
| [DESIGN.md](DESIGN.md) | Why does this refuse what it refuses? The hard constraints, the conflict policy when two runs collide, and the failure analysis behind both |
| [REQUIREMENTS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/REQUIREMENTS.md) | What must a system do that writes long documents drawn from a corpus, how do closed- and open-source tools compare against that bar, and where does this pipeline stand against its own requirement set: what's built, what was measured and declined, and what's left? |
| [PARALLELISM.md](PARALLELISM.md) | How does the parallel parse work, what is each component for, and what is planned next? |
| [GROBID-CITATION-GRAPH.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/GROBID-CITATION-GRAPH.md) | **A superseded proposal, not built.** What would it take to build a corpus-internal citation graph from the PDFs, and is it worth a JDK and a long-running service? The importer's citation network covers the need instead |
| [TLDR.md](TLDR.md) | What does `chitragupta draft tldr` cache today, and (**parked, not built**) what would it take to generate it unattended: the two-path design, what was measured on the real corpus, and why it's waiting on an acceptance workflow that doesn't exist yet? |
| [AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md) | **Built, one step declined.** The pipeline assembles its own worklist (`review agenda`) and `agenda-reviser` attempts the mechanical repairs: what was built, and what it has to satisfy. Normative, and carries no argument |
| [AUTO-IMPROVEMENT-RATIONALE.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/AUTO-IMPROVEMENT-RATIONALE.md) | Why that loop, and where its line falls: why every quality signal here currently ends in prose a human must act on, what a machine may never repair, and the one documented rule this cannot satisfy without the user's approval |
| [FIGURE-ROADMAP.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/FIGURE-ROADMAP.md) | **Proposal.** What has shipped for figures, the figure work still open, and the order to build it in |
| [HOUSE-STYLE.md](HOUSE-STYLE.md) | Why prose is the axis a machine improves *best*, why a readability score is the wrong target, and which of your preferences should outlive the draft that prompted them |
| `DEVELOPER.md` (git checkout only; `chitragupta init` deliberately does not scaffold it) | How do I run the tests, where does everything live, and what is unbuilt? |
| `DOCKER-DEVELOPER.md` (git checkout only) | How are the Docker images themselves built and verified before a release? |
| `DEVELOPER-AGENTS.md` (git checkout only) | The rules an agent *changing this repo* must follow: test policy, the local check suite, code standards, commit/PR/release conventions |
| [CODE-STANDARDS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/CODE-STANDARDS.md) | What must the code itself look like? The clean-code checklist mapped rule by rule, the two size rules that are machine-checked as a ratchet, why they count statements rather than lines, and why the rest is left to review |
| [INSPIRATION.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/INSPIRATION.md) | What did this project borrow, and from whom? Every external idea, what was taken, and (where the licence requires it) what was deliberately not |

Every prose document ships in the release archive (everything under
`docs/`, plus `README.md`, `SOUL.md`, `CLAUDE.md`, `AGENTS.md`,
`DEVELOPER-AGENTS.md`, `DEVELOPER.md`, `DOCKER.md`, `DOCKER-DEVELOPER.md`
and `THIRD-PARTY-NOTICES.md`), as do the genre skills in `.claude/`,
`.agents/` and `.opencode/`. Only this repo's own machinery stays behind:
`tests/`, `bench/` (the measurement harness and its raw timings), `plans/`,
`.github/`, `.gitignore` and a few root-level CI and tooling files.
