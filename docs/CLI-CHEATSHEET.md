# 📋 CLI cheat sheet

**Webapp twin:** [Webapp cheat sheet](web/CHEATSHEET.md).

Status: **reference.**

The commands you type most, by what you want to do. `cg` is short for
`chitragupta`, `<draft>` is a path such as
`content/drafts/dt-overview/survey.md`, and `<citekey>` is a key from
your `.bib`. [CLI.md](CLI.md) has every command and flag, and
`chitragupta <command> --help` prints them in the terminal.

## 🚀 Get started

| To | Type |
| --- | --- |
| Make a project directory | `chitragupta init my-project` |
| Check the installation | `chitragupta doctor` |
| See every setting | `chitragupta config list` |
| See one setting | `chitragupta config get parser.backend` |
| Change a setting | `chitragupta config set parser.backend docling` |
| Answer the common settings | `chitragupta config wizard` |
| Install the system packages | `chitragupta install os-deps` |
| Open the webapp | `chitragupta webapp --agent claude` |
| Print the version | `chitragupta --version` |

## 📚 Build the corpus

Put `bibliography.bib` and its PDFs in `papers/` first.

| To | Type |
| --- | --- |
| Read new and changed papers | `chitragupta corpus sync` |
| Parse every PDF again | `chitragupta corpus sync --reparse` |
| Drop papers that left the `.bib` | `chitragupta corpus sync --remove-stale` |
| See what the sync found | `chitragupta corpus ledger` |
| List the PDFs that failed | `chitragupta corpus ledger --status parse_failed` |
| Show one paper's record | `chitragupta corpus ledger --citekey <citekey>` |
| List the collections | `chitragupta corpus ledger --collections` |
| Add layout, semantic search and topics | `chitragupta enrich` |
| Run chosen stages only | `chitragupta enrich --stages docling,embed` |

## 🔎 Search the papers

| To | Type |
| --- | --- |
| Find a paper by title, author or citekey | `chitragupta corpus ledger --find "digital twin"` |
| Ask what the papers say | `chitragupta draft query run "stale data"` |
| Rank by meaning, after `enrich --stages embed` | `chitragupta draft query run "stale data" --semantic` |
| Keep the answer | `chitragupta draft query run "stale data" --save` |
| List the answers you kept | `chitragupta draft query list` |
| Search as a skill does | `chitragupta draft retrieve search "stale data" --k 15` |
| Look closer at one paper | `chitragupta draft retrieve evidence "stale data" --citekey <citekey>` |
| Read a paper's passages | `chitragupta draft paper <citekey>` |
| Find a paper's PDF | `chitragupta corpus pdf <citekey>` |
| Find the page a phrase is on | `chitragupta review verbatim locate <citekey> "stale data"` |

## 🕸 Explore topics and citations

| To | Type |
| --- | --- |
| List every topic | `chitragupta corpus discover` |
| Open one topic | `chitragupta corpus discover "digital twin"` |
| See a paper's topics | `chitragupta corpus discover --paper <citekey>` |
| Connect two topics | `chitragupta corpus discover --path "digital twin" "anomaly detection" --family semantic` |
| Check your own seed topics | `chitragupta corpus topics` |
| List cited papers you do not have | `chitragupta corpus citations --missing` |

## ✍ Write a draft

A coding agent writes the prose. Open it in the project directory and
ask, for example, "write a survey section on digital twins"
([GENRE.md](GENRE.md)).

| To | Type |
| --- | --- |
| Create an empty draft and its dossier | `chitragupta draft dossier init <draft> --genre survey --title "Digital twins"` |
| Plan the sections first | `chitragupta draft dossier init <draft> --genre survey --outline` |
| Check the outline's shape | `chitragupta draft dossier outline <draft> --check` |
| See which steps are done | `chitragupta draft dossier status <draft> --steps` |
| Carry a section to another draft | `chitragupta draft carry <draft> <target> --section "Methods" --apply` |

## ✅ Check, cite and render

| To | Type |
| --- | --- |
| Check every citekey | `chitragupta draft gate <draft>` |
| Build the References section | `chitragupta draft references <draft>` |
| Make a PDF | `chitragupta draft render <draft> --format pdf` |
| Make a Word file | `chitragupta draft render <draft> --format docx` |
| Render the quoted evidence beside it | `chitragupta draft evidence <draft>` |

## 🔍 Review

Every review is advice. Only `draft gate` can stop a draft.

| To | Type |
| --- | --- |
| Check the prose | `chitragupta draft style <draft>` |
| See what supports each citation | `chitragupta review provenance <draft>` |
| Check that quotations are exact | `chitragupta review quotation <draft>` |
| Find copied wording | `chitragupta review verbatim scan <draft>` |
| Find sentences with no citation | `chitragupta review uncited <draft>` |
| Merge the filed reports into one list | `chitragupta review agenda <draft>` |
| File a report, not only print it | `chitragupta review quotation <draft> --write` |
| See what every check last found | `chitragupta review results <draft>` |
| List drafts changed since their review | `chitragupta review activity --stale` |

## 💾 Snapshot, compare, undo

| To | Type |
| --- | --- |
| Keep a named version | `chitragupta draft dossier snapshot <draft> --label "sent to Ana"` |
| List the versions | `chitragupta draft dossier versions <draft>` |
| See what changed since the last one | `chitragupta draft diff <draft>` |
| Make a redline PDF | `chitragupta draft diff <draft> --format pdf` |
| See what a rollback would do | `chitragupta draft dossier rollback <draft> 1` |
| Roll back | `chitragupta draft dossier rollback <draft> 1 --force` |
| Back up every draft | `chitragupta draft dossier export` |
| Back up one version | `chitragupta draft dossier export <name> --at 1` |
| List the backup files | `chitragupta draft dossier backups` |
| Restore a backup | `chitragupta draft dossier restore <archive> --force` |

## 📖 Write a book

`<book>` is a directory such as `content/drafts/twin-basics`
([WRITE-A-BOOK.md](WRITE-A-BOOK.md)).

| To | Type |
| --- | --- |
| Start the outline | `chitragupta draft spec init <book>` |
| Approve it | `chitragupta draft spec sign <book> --by "Your Name"` |
| Accept a finished chapter | `chitragupta draft unit accept <book> <unit>` |
| See what is left | `chitragupta draft unit status <book>` |
| Check terms and cross-references | `chitragupta draft registry check <book>` |
| Assemble the book | `chitragupta draft book assemble <book>` |

## 🪪 Reader cards

An agent does the reading: ask it to "read `<draft>` as my-ece-me"
([PROFILES.md](PROFILES.md)).

| To | Type |
| --- | --- |
| List the cards | `chitragupta profile card list` |
| Read one | `chitragupta profile card show ece-me` |
| Check one for problems | `chitragupta profile card check my-ece-me` |
| Make a sample your own | `chitragupta profile card copy ece-me my-ece-me` |
| Delete a card of yours | `chitragupta profile card delete my-ece-me` |
| Write a draft for a card | `chitragupta draft dossier set-card <draft> my-ece-me` |
| Take the card off again | `chitragupta draft dossier set-card <draft> --none` |
| See what the readers found | `chitragupta review reader <draft>` |

## 🖋 Author profiles

A named way of writing, chosen from a catalogue of techniques
([AUTHOR-PROFILES.md](AUTHOR-PROFILES.md)).

| To | Type |
| --- | --- |
| List the profiles | `chitragupta profile author list` |
| Read one | `chitragupta profile author show plain-guide` |
| See what it asks for in a genre | `chitragupta profile author card plain-guide --genre survey` |
| Make a sample your own | `chitragupta profile author copy plain-guide my-way` |
| Check one for problems | `chitragupta profile author check my-way` |
| Delete a profile of yours | `chitragupta profile author delete my-way` |
| Find a technique | `chitragupta profile technique list --genre survey` |
| Read a technique | `chitragupta profile technique show WE1` |
| See what earlier chapters teach | `chitragupta review reader <draft> --card my-ece-me --brief` |
| Say the reader knows a finding's term | `chitragupta review reader <draft> --card my-ece-me --knows <id>` |
| Take a word off again | `chitragupta review reader <draft> --card my-ece-me --forgets broker` |
| Dismiss a finding | `chitragupta review agenda <draft> --accept <id>` |

## 🧾 Look up

### Flags most commands share

| Flag | Meaning |
| --- | --- |
| `-h`, `--help` | show the command's own flags |
| `--json` | print the answer as JSON, for a script |
| `--write` | also file a review's report under `content/review/` |
| `--apply`, `--force` | do it; without the flag the command only says what it would do |

### Exit codes

| Code | Meaning |
| --- | --- |
| `0` | it worked; for a review, findings or not |
| `1` | it refused, or the gate found a citekey it does not know |
| `2` | a wrong flag or value, no project here, or another sync is running |
| `3` | the ledger could not be read, or `draft gate` could not read a draft or the settings |
| `130`, `141` | you pressed Ctrl+C, or the program reading the output closed the pipe |

[CLI.md](CLI.md#-every-command-and-flag) lists the commands that differ.

### Where things live

| Path | Holds |
| --- | --- |
| `papers/` | your `.bib` and PDFs |
| `content/drafts/` | the drafts |
| `content/dossiers/` | each draft's scope, evidence and versions |
| `content/rendered/` | the PDFs and other renders |
| `content/review/` | the filed review reports |
| `content/profiles/readers/cards/` | your reader cards |
| `config.toml` | the project's settings ([CONFIG.md](CONFIG.md)) |
