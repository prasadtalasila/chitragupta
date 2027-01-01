# 🖥 The webapp

**Terminal twins:** every task page in this section opens by naming the
terminal page it mirrors, and the
[documentation index](../INDEX.md#-terminal-and-webapp-side-by-side)
lists each pair.

Status: **reference.**

The webapp does in a browser what the commands do in a terminal. This
page says where to start and lists its pages.
[APPROVAL-MODEL.md](../APPROVAL-MODEL.md) says what the agent may do.

![A draft open on its Content step: the step menu on the left, the
draft in Read with its toolbar in the middle, a citation check's result
under the toolbar, the console folded below, the Agent pane on the right and the status bar at
the bottom](../images/web/draft-read-desktop.png)

## 🧭 Start here

| You want to | Page |
| --- | --- |
| Learn the webapp on a sample project | [Beginner's tutorial](TUTORIAL.md) |
| Start on your own papers | [Quickstart](QUICKSTART.md) |
| Know what each part of the screen is | [User interface](USER-INTERFACE.md) |
| Find the button for a task | [Webapp cheat sheet](CHEATSHEET.md) |
| Use the keyboard | [Keyboard shortcuts](KEYBOARD-SHORTCUTS.md) |

## 📚 One page per task

These pages assume a project with a synced corpus ([Import your
library](IMPORT-LIBRARY.md)).

| Task | Page |
| --- | --- |
| Sync and enrich the corpus | [Import your library](IMPORT-LIBRARY.md) |
| Write a survey, chapter, tutorial, report or digest | [Write a draft](WRITING-A-DRAFT.md) |
| Ask your papers a question, and keep the answer | [Query your papers](QUERY.md) |
| Plan the sections and gather the evidence | [Outline and retrieval](OUTLINE-AND-RETRIEVAL.md) |
| Write a book | [Write a book](WRITING-A-BOOK.md) |
| Read, edit and roll back a draft | [Iterating on a draft](DRAFT-ITERATION.md) |
| TL;DR summaries and figures | [TL;DR and figures](FIGURES-AND-TLDR.md) |
| Run the checks | [Review a draft](REVIEW.md) |
| Have a draft read as one kind of reader | [Reader cards](PROFILES.md) |
| Snapshot, compare, back up and restore | [Back up a draft](BACKUP.md) |
| Change the project's settings | [Set up a project](SETUP.md) |
| Explore the topic graph and the citations | [Explore the graph](EXPLORE.md) |

## ▶ Start the webapp

```console
chitragupta webapp --agent claude
```

Open the link it prints. The server listens on the loopback interface
only, and the link carries the token every request needs
([SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md)).

Each button runs one of the CLI's commands ([where each
lives](../ROUTE-MAP.md#-where-each-command-lives-in-the-webapp)). Handing a draft
to the agent, saving a file you edited, taking in a backup file from your
computer, and asking the agent for a [summary](QUERY.md#-step-2-summarise)
or a [rewrite](DRAFT-ITERATION.md#-rewriting-words-you-select) have no CLI
command.
