# ⌨ The command line

Status: **reference.**

`chitragupta`, or `cg` for short, runs every step of the pipeline from a
terminal. You run the commands; a coding agent (Claude Code, Codex or
OpenCode) in the same project directory writes the prose, through
chitragupta's skills. This page says where to start and lists the pages.

## 🧭 Start here

| You want to | Page |
| --- | --- |
| Go from an empty directory to a first draft | [Quickstart](CLI-QUICKSTART.md) |
| Know what each install path and command group holds | [Installing and the CLI surface](PACKAGING.md) |
| Find the command for a task | [CLI cheat sheet](CLI-CHEATSHEET.md) |
| Look up a command's flags and exit codes | [Commands](CLI.md) |

## 📚 One page per task

These pages assume a project with a synced corpus.

| Task | Page |
| --- | --- |
| Choose what kind of document to write | [Which genre skill](GENRE.md) |
| See the whole path from corpus to finished draft | [The writing process](WRITING-PROCESS.md) |
| Write a survey | [Write a survey](WRITE-A-SURVEY.md) |
| Write a thesis chapter | [Write a thesis chapter](WRITE-A-THESIS-CHAPTER.md) |
| Write a textbook chapter | [Write a textbook chapter](WRITE-A-TEXTBOOK-CHAPTER.md) |
| Write a tutorial | [Write a tutorial](WRITE-A-TUTORIAL.md) |
| Write a deep-research report | [Write a deep-research report](WRITE-A-DEEP-RESEARCH-REPORT.md) |
| Collect the papers' own words on a topic | [Verbatim digest](VERBATIM-DIGEST.md) |
| Write a book | [Write a book](WRITE-A-BOOK.md) |
| Add a figure | [Figure skill](FIGURE-DRAWER.md) |
| Change, hand-edit or roll back a draft | [Iterating on a draft](DRAFT-ITERATION.md) |
| Copy or move a section between drafts | [Carrying a section](CARRY-TEXT.md) |
| Back up, restore or move a project | [Backing up and moving a project](MIGRATION.md) |
| Check a draft against its sources | [The review layer](REVIEW.md) |
| Have a draft read as one kind of reader | [Reader cards](PROFILES.md) |
| Find out what the corpus is about | [Explore the graph](EXPLORE-CLI.md) |

## 🧱 How the commands are arranged

| Group | What it does |
| --- | --- |
| `chitragupta corpus` | reads your bibliography and its PDFs, and searches and maps what they hold |
| `chitragupta enrich` | adds layout-aware parsing, semantic search and topics; optional |
| `chitragupta draft` | works on one draft or book: its record, its citations, its style, its renders |
| `chitragupta review` | checks a draft against its sources; advice, never a gate |
| `chitragupta figure` | starts, checks and shows a draft's figures |
| `chitragupta profile` | keeps the cards that say who a draft is for |
| `chitragupta init`, `install`, `doctor`, `config` | set a project up and say what is missing |

Only one command can stop a draft: `chitragupta draft gate`, which fails
on a citekey your corpus does not hold.
