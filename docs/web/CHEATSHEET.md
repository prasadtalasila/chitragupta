# 📋 Webapp cheat sheet

**Terminal twin:** [CLI cheat sheet](../CLI-CHEATSHEET.md).

Status: **reference.**

Where to click, by what you want to do. A step such as **Backup ›
Versions** is in the menu on the left of an open draft. One marked
*Advanced* must be ticked first: press **Advanced**, then **+ Add a
step**. [Keyboard shortcuts](KEYBOARD-SHORTCUTS.md) has the keys.

## 🚀 Get around

| To | Do this |
| --- | --- |
| Start the webapp | type `chitragupta webapp --agent claude` in the project directory |
| Go Home | the name in the top bar, or `Ctrl+Shift+0` |
| Find a paper from anywhere | the box in the top bar, or `Ctrl+K`, then type |
| Get help | `F1` |
| See the keys | `Ctrl+/` |
| Hide the side pane or the Agent pane | the « or » in its header |
| See the command behind a button | **Command** on the result line, or the console under the page |
| Check the installation | **Corpus › Project › Doctor** |

## 📚 Build the corpus

Fill `papers/` outside the webapp first
([Import your library](IMPORT-LIBRARY.md)).

| To | Do this |
| --- | --- |
| Read new and changed papers | **Sync** in the status bar, then **Start sync** |
| Parse every PDF again | the same, with **Re-parse every PDF** ticked |
| Add layout, semantic search and topics | **Corpus › Maintain › Sync and enrich**, then **Start enrich** |
| See what the sync found | **Corpus › Papers › All papers** |

## 🔎 Search the papers

| To | Do this |
| --- | --- |
| Find a paper by title, author or citekey | **Corpus › Papers › Find** |
| Ask what the papers say | **Corpus › Papers › Query** |
| Have the answer summarised | **Summarise with agent**, on the Query page |
| Keep the answer | **Save**, on the Query page |
| Send passages to a draft's outline | tick them, then **Send to section…** |
| Read a paper | click its title in **Corpus › Papers › Find**, or **Open paper** in its details |
| See its actual PDF | **PDF**, beside the paper's title |
| See which drafts used a paper | **Corpus › Papers › Usage** |

## 🕸 Explore topics and citations

| To | Do this |
| --- | --- |
| List the topics | **Corpus › Topics**, then **Table** |
| See how they connect | **Corpus › Topics**, then **Graph** |
| See what surrounds a topic | **Corpus › Topics › Graph**, and type it into **Around** |
| See a topic's papers | click it |
| See the papers two topics share | click the line between them |
| Find a path between two topics | choose both in **Around**, then **Path** on the same page |
| See what your papers cite | **Corpus › Citations** |
| Draw what a paper cites and what cites it | **Corpus › Citations › Graph**, and type it into **Around** |

## ✍ Write a draft

| To | Do this |
| --- | --- |
| Start one | a card under **Start a draft** on Home |
| Get the points before the prose | choose **A skeleton** in that dialog |
| Plan its sections | **Prepare › Outline** |
| Find passages for a section | **Retrieval**, on that page |
| Set its language | **Language**, on **Prepare › Scope** |
| Let the agent write it | **Hand to agent**, then `Ctrl+Enter` to send |
| Stop the agent | `Ctrl+.` |
| Stop the agent writing to the draft, and edit it again | **Agent writes ▾ › Take back** |
| Open a draft again | **Continue**, on Home |

## 📝 Change a draft

| To | Do this |
| --- | --- |
| Edit it yourself | **Edit**, or click a paragraph in Read, then **Edit here** |
| See the text and the result together | **Side by side** |
| Save | **Save**, which also runs the citation gate |
| Have a few words rewritten | select them in Edit, then **Tighten**, **Clarify**, **Add citation** or **Ask for…** |
| Ask for a bigger change | **Revise…** |
| Ask for an opinion on a section | **Feedback…**, in Edit |
| Carry a section to another draft | **Carry…** |

## ✅ Check, cite and render

| To | Do this |
| --- | --- |
| Check every citekey | **Check citations** |
| Build the References section | **References…**, in the **⋯** menu of **Draft › Content** |
| Make a PDF, Word or LaTeX file | **Draft › Render**, then **Render ▾** or **Re-render ▾**, and **Defaults** |
| Give a reviewer the exact words behind the citations | **Evidence for reviewers**, on **Draft › Render** |
| Start or check a figure | **Draft › Figures** (*Advanced*) |

## 🔍 Review

Every review is advice. Only the gate can stop a draft.

| To | Do this |
| --- | --- |
| Preview what a citation points to | rest the pointer on its citekey, or tap it |
| Open the paper at that place | **Open paper** in that preview, or `Shift`+click the citekey |
| See the findings beside the text | the cards, or `Ctrl+Shift+7` when they are hidden |
| Put a finding away without judging it | **×** on its card, and **Show** above the cards to bring it back |
| Run a check, or read what it found | **Review › Checks** |
| Run most of them at once | **Run all but slow**, on that page |
| Find copied wording | **Verbatim**, on that page |
| See who wrote what, or declare an author | **Authorship**, on that page |
| Check the prose | **Review › Style** |
| Have it read as one kind of reader | **Read as…**, in Edit |
| Stop that reading | **Cancel**, on the line above the text |
| Follow the style of papers you like | **Papers to write like**, on that page |
| See every finding in one list | **Review › Report** |
| See which reviews are out of date | **Activity**, in the top bar |

## 🪪 Reader cards

| To | Do this |
| --- | --- |
| See the cards | **Profiles**, in the top bar |
| Make a sample your own | **Copy to edit** |
| Have the agent write one | **New card…** |
| Write a draft for a card | **Reader card**, on **Prepare › Scope** or in a new draft's **Advanced** |
| Say the reader knows a term | **Reader knows this**, on a Reader card beside the draft |
| Take a word off again | **Undo**, or **Remove it there** when an earlier chapter marked it |

## 💾 Snapshot, compare, undo

| To | Do this |
| --- | --- |
| Keep a named version | **Backup › Versions**, then **Take a snapshot…** |
| See what changed since a version | **Diff**, on its row |
| Make a redline PDF | **Make the PDF**, in that report |
| Go back to a version | **Roll back…**, on its row |
| Back up one version to a file | **Back up…**, on its row |
| Back up the draft with all its versions | **Back up everything…**, on the same page |
| Restore from a backup file | **Restore…** on its row, or **Restore from a file…** |
| Bring back a draft that is gone | **Restore from a file…**, on Home |

## 🗂 Look after a draft's dossier

| To | Do this |
| --- | --- |
| Read the kept evidence of one section | **Dossier › Working notes** (*Advanced*), then **Evidence** |
| See what the corpus changed under a draft | **Dossier › Upkeep** (*Advanced*) |
| Swap renamed citekeys | **Apply…**, on that page |

## 🧾 What the marks mean

| Mark on a step | Meaning |
| --- | --- |
| ✓ | done |
| ▸ | current |
| ○ | pending |
| ◐ | filled in but not run, or a skeleton ready to expand |
| – | not used |
| ◌ | not tracked: the step leaves no file to read |
| ? | unknown |
| ! | the rendered files are out of date |

| Chip on a draft in Home | Meaning |
| --- | --- |
| *drift* | a paper it cites is missing or renamed, or new papers fit its searches |
| *current* | no review is out of date |
| *N stale* | that many reviews are out of date |
