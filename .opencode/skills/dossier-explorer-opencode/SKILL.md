---
name: dossier-explorer-opencode
description: Answers questions about how papers are used across the drafts in content/drafts/, read-only, from the dossiers -- picks the filters for `python -m chitragupta.draft dossier discover` and answers from its JSON. Triggers when the user asks "which drafts cite", "why was this paper rejected", "where is this paper used", "compare how drafts treated", "what did we decide about", or which topics have papers no draft uses. Writes nothing. To change a draft, use draft-reviser-opencode instead. Never guesses a citekey.
tags: [dossier, citation, search]
---

# dossier-explorer-opencode

Answers a question about how papers are used across drafts from the
dossiers under `content/dossiers/`. It reads and reports; it never edits
a dossier or a draft. Paths in this skill are from the project root.

## 1. Resolve the paper first

If the question names a paper by title or author, not by citekey, get
the citekey before anything else. Run
`python -m chitragupta.draft dossier discover --paper "<words>" --json`
(`--title` also works).
If it is refused as ambiguous or not found, run
`python -m chitragupta.corpus ledger --find "<words>"`, which only
reads, and pick the citekey from its output with the person. Never
guess or reconstruct a citekey. If neither finds one, say so and stop.

## 2. Pick the filters

Filters combine, and a blank one means all. Add what the question names:

| The question names... | Add |
| --- | --- |
| a paper | `--paper <citekey or title words>` |
| a draft | `--draft "<partial path>"` |
| a topic | `--topic "<label>"` |
| kept, rejected, cited or disagreed | `--verdict kept\|rejected\|cited\|contested` |
| words only | the text query: `dossier discover "<words>"` |
| one row per paper, draft or topic | `--group-by paper\|draft\|topic` |

`--contested` and `--topics` (every topic, with its used count) still
work as shortcuts. Every command is `python -m chitragupta.draft dossier
discover <filters> --json`. Add `--limit <n>` for more than the default
20 rows. The answer is not done until the command has run.

## 3. Read the JSON before answering

- `filters` echoes what was asked and `summary` counts the whole answer
  (`drafts`, `papers`, `kept`, `rejected`, `cited`, `citations`). Check
  both match the question. `view` and `group_by` say how rows are laid out.
- `rows` holds the findings. A row's `path` is the draft file, or null;
  contested and topic rows carry it on each list entry, topics rows
  not at all. Name each draft by its `draft` key. A judgement's `file`
  and `line`, and a citation's `line`, say where to look. `in_ledger`
  false means the paper is not parsed in the ledger: say so, never
  present it as citable.
- With `--verdict contested`, `across_drafts` is true when one draft
  kept the paper and another rejected it. Compare the `kept` and
  `rejected` lists, and report the recorded reason on each side.
- `total` is the count before `--limit`. Contested, text and draft-reason
  text is clipped; for full claims ask again with `--paper <citekey>`
  without `--verdict contested`.
- `gaps` lists what the command could not read, such as "heading names no
  citekey; block not read", "has no claim" or a missing draft. Read it;
  if it is non-empty, say the answer is incomplete and what is missing.
- `truncated` true means `total` exceeds `--limit`. Say so, and rerun
  with a higher `--limit` if the question needs all of them.
- Empty `rows` with a zero `summary` means the filters match nothing; say
  so and which filters.

If `--topics` or `--topic` is refused because `content/topic_set.json` is
missing, topics have not been built. Tell the person to run
`python -m chitragupta.enrich --stages converge`, and stop; do not run it.

## 4. Answer, and write nothing

Answer in plain language, citing each draft by its `draft` key. Make no
dossier or draft edit, ever. If the user then wants a draft changed, hand off to
`draft-reviser-opencode`.
