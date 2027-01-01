# Live checks in the draft editor, starting with spelling

Status: approved 2027-01-01.

## Intent

The webapp's editor should underline spelling mistakes while the author
types, and the same machinery should be able to show findings from any
review aid.

## Goals

- A spelling check in the core, reported by `draft style` and underlined
  in the webapp's editor, on unsaved text too.
- A project word list, shared by the CLI and the webapp.
- One finding shape and one way for an aid to appear in the editor.

## Non-goals and anti-goals

- No language server yet. The finding shape must allow one later.
- No checking in the browser. No dictionaries kept in this repository.
- Nothing here blocks a draft. The citation gate is unchanged.
- No check may write the draft, or change it without the author's click.
- A slow aid must never start because the author typed.

## Approaches

| Approach | Trade-off |
| --- | --- |
| A. Write unsaved text to a temporary file and run each aid unchanged | Quick, but aids find the dossier from the draft's path |
| **B. One shared check contract in the core** | A small adapter per aid; one format for the editor |
| C. Language server | Also serves other editors; much more to build |

B was chosen. C can later be a translation layer over B's adapters.

## What exists today

- The editor sets `spellcheck="true"`, so the browser's checker is on.
- `draft style` runs Vale and Python checks. Its findings have ids, lines,
  cards, underlines and dismissals. Vale findings also have columns, and
  some have a fix. Python findings have no columns. None has an end line.
- `run_vale_text` runs Vale on text that is not in a file, but it ignores a
  project's `vale_config` and does no LaTeX blanking. Typing runs must use
  the same config and blanking as a saved run, or ids will differ.
- The webapp runs the style check on the saved file only.
- `core/review/_aids.py` lists the builders of the 13 review aids. They
  read the draft from disk.

## Design

### The finding

Every adapter returns findings with: id, aid, rule, severity, message,
line, column, end line, end column, and an optional fix. Lines count from

1. Columns count characters, as today's `Occurrence` does.

An aid that knows only a line reports the whole line. A finding about no
place in the draft has no position: it gets a card and no underline. A
language server needs nothing more than this.

### When an aid runs

Each check declares one timing, in a new table. It is separate from
`_aids.py`, which holds only the 13 review aids; style is not one of them.

| Timing | Meaning | Checks, from the measurements below |
| --- | --- | --- |
| typing | After a pause, on the unsaved text | spelling; later uncited and synthesis, once they read unsaved text (until then, save) |
| save | After Save, on the saved file | style, quotation, authorship, provenance |
| demand | When the author presses Run | figure, coverage, agenda, verbatim, support |

"Save" means 5 seconds or less on all three drafts. Union, digest and reader
are on demand until measured on drafts they apply to.

An aid without an adapter behaves as it does today. Adapters arrive one
aid at a time, after spelling and the contract. Existing card types stay;
aids without cards get one generic findings card.

### Typing runs

- The editor waits for a pause (proposed: 1 second), then sends the draft's
  name and text to a read-only route.
- The route writes nothing: no report, no journal entry, no snapshot.
- A reply for text that has since changed is dropped, and the underlines
  already shown stay, as the style run does now.
- Only one run per editor is in flight.
- Dismiss is disabled on unsaved text, because it checks the saved file.
  "Add to dictionary" works at any time and rechecks the text.
- A run on Save refreshes reports already filed, and never the agenda, so
  it cannot overwrite an agenda baseline (owner, 2027-01-01). Typing runs
  file nothing. The save runs, their worker pool and settings are designed
  in `plans/1809-save-checks.md` (branch `plan-save-checks`). This design
  owns spelling, typing runs and the finding.
- Still open between the two designs: whether a quick form of verbatim
  runs on Save and coverage can be switched on there, and one shared table
  of check, timing, cost class and default. Whoever builds first adds it.
- The full style check takes up to 3.7 s warm, so it runs on Save.

### Spelling

- Vale's `Vale.Spelling` rule, run as part of `draft style`. It is a style
  finding, so it gets cards, dismissals and underlines with no new aid.
- The reference list, code, maths, citekeys, URLs and quoted material are
  not checked. Today's
  LaTeX blanking is not enough: it must also blank the arguments of
  `\label`, `\ref`, `\url`, `\texttt` and `\includegraphics`, and display
  maths.
- Spelling findings are marked for review, never for unattended editing.
  They show in `draft style` and the editor, and are left out of the review
  agenda and the style hook (my call: names and terms would bury the rest,
  and an agent could "correct" them).
- The built-in dictionary accepts both British and American spellings. The
  existing dialect rules keep that job.
- It flags names and technical terms ("Kalman", "cosimulation"). Three
  things are therefore accepted: the project word list, the dossier's
  glossary, and author surnames and title words from the ledger.
- The word list is `content/style/spelling.txt`, one word a line. The core
  filters findings against it, so the shipped Vale files do not change.
- "Add to dictionary" is on the finding's card, with matching CLI verbs to
  add, remove and list. Adding needs the person's confirmation, as a
  dismissal does.
- Without Vale, the run says that spelling was not checked.

### The browser's checker

While the core check is working, turn the browser's checker off, so a word
is not underlined twice. Otherwise leave it on, and set the editor's `lang`
to the draft's language.

### Corrections

Vale finds the words; SymSpell (`symspellpy`, MIT, a new dependency) only
suggests corrections for them, when the author opens a finding. A finding's
card offers up to five, "Add to dictionary" and "Dismiss"; a picked
correction changes only that word.

- SymSpell uses its packaged English frequency list, loaded once in the
  running server. The word list, glossary and ledger words are added to it.
- Suggestions pass through the same Vale check and filter before they are
  shown, so none is underlined once picked. They also follow the draft's
  dialect.
- The browser's right-click suggestions go with the browser's checker.

Measured on 14 common typos:

| Suggester | Right word first | In its first five | Time per word |
| --- | --- | --- | --- |
| `vale fix` | 6 | 10 | 200 ms |
| **SymSpell** | **12** | **14** | under 1 ms |
| `spylls` | 12 | 14 | 110 ms |
| `pyspellchecker` | 11 | 13 | 25 to 50 ms |

SymSpell took about 1.2 s to load. It is not used to find mistakes: Vale
already skips markup and gives positions, and the SymSpell list lacks words
Vale accepts, such as "dataset".

## Measured, 2027-01-01

chitragupta 9.60.3 on a copy of the project; AMD EPYC 7443 (96 threads),
247 GB RAM, one NVIDIA A40 per draft, the three drafts run at the same time.
Wall-clock seconds, first run. Drafts: tutorial chapter 3 (8,900 words),
book chapter 4 (18,200) and the applications survey (26,400).

| Check | Tutorial | Chapter | Survey | CPU cores | Peak RAM | Peak GPU memory |
| --- | --- | --- | --- | --- | --- | --- |
| spelling | 0.1 | 0.2 | 0.2 | 3-5 | 53 MB | none |
| uncited, synthesis, authorship | 0.4 | 0.5 | 0.6 | 1 | 50 MB | none |
| quotation | 0.4 | 0.5 | 2.6 | 1 | 181 MB | none |
| provenance | 0.4 | 0.7 | 1.8 | 1 | 260 MB | none |
| style | 1.0 | 2.7 | 4.1 | 1 | 92 MB | none |
| agenda | 1.5 | 3.8 | 5.1 | 1 | 99 MB | none |
| figure | 5.5 | 13.6 | 0.4 | 1 | 677 MB | none |
| coverage | 3.3 | 32.6 | 25.6 | 1 | 143 MB | none |
| verbatim, first | 103 | 70 | 220 | 2-15 | 3.1 GB | 1.9 GB |
| verbatim, second | 16 | 56 | 186 | 7-18 | 3.1 GB | 1.9 GB |
| support | 15 | 200 | 565 | 3-4 | 1.7 GB | 4.5 GB |

Support scored 4, 131 and 408 claims, and its second run took as long as the
first. Nothing reached the 15-minute limit. Union and reader refused for lack
of a spec and a card, so they are unmeasured. Digest was run on drafts that
are not digests, so its times say nothing.

Spelling noise, words flagged:

| | Tutorial | Chapter | Survey |
| --- | --- | --- | --- |
| As Vale reports | 10 | 130 | 540 |
| Reference list skipped | 0 | 12 | 138 |
| Also accepting ledger words | 0 | 6 | 54 |

The reference list must therefore be skipped. The last row accepted any word
found anywhere in the ledger, which is wider than authors and titles, so the
real count will be somewhat higher.

### Warm trials

One long-lived worker per check and draft, imports done before timing. Median
of the trials after the first, in seconds. The webapp calls the core in a
running process, so these are the figures that apply to it.

| Check | Tutorial | Chapter | Survey | Trials |
| --- | --- | --- | --- | --- |
| spelling | 0.13 | 0.17 | 0.22 | 20 |
| synthesis | 0.01 | 0.07 | 0.06 | 10 |
| uncited | 0.05 | 0.13 | 0.20 | 10 |
| authorship | 0.05 | 0.15 | 0.27 | 10 |
| provenance | 0.07 | 0.32 | 1.28 | 10 |
| quotation | 0.06 | 0.20 | 2.26 | 10 |
| style | 0.65 | 2.40 | 3.67 | 10 |
| agenda | 0.74 | 3.04 | 4.26 | 10 |
| figure | 5.1 | 13.0 | 0.03 | 10 |
| coverage | 2.7 | 33.9 | 25.6 | 10 |
| verbatim | 9.0 | 52 | 180 | 3-5 |
| support | 8.9 | 195 | 564 (first run only) | 0-5 |

Trials stopped at 15 minutes per check and draft. Chapter verbatim fell from
80 s to 52 s after two trials.

## Constraints

- The CLI and the webapp share the core code. Policy rows and feature
  parity cases cover the new verbs and route.
- LaTeX drafts go through the same blanking as the style check, and
  positions must still match the original text.

## Build order

1. Spelling and the word list in `draft style`.
2. Typing runs in the editor.
3. The contract and timing table.
4. Adapters for other aids, one at a time.

## Left to the builder

Names of the route and verbs, how the Python checks accept text, and the
look of the generic card.
