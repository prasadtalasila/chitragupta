# Author profiles: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task by task. Steps use
> checkbox (`- [x]`) syntax for tracking.

**Goal:** Find out whether a short author card changes a chapter for the better,
and, if it does, build the catalogue, the profiles and the card.

**Architecture:** Phase 1 is a trial with a card made by hand and no code.
Phases 2 to 5 are listed with their files and tests; their step-by-step plan is
written after the trial, because the trial can change the card, and because phase
3 builds on code that #1762 has not merged yet.

**Tech Stack:** Python 3 standard library (`tomllib`), pytest, Vue 3 for the
webapp.

**Spec:** [1723-author-profiles-design.md](1723-author-profiles-design.md)

## Global constraints

- No new dependency. 100% line and branch coverage.
- Citekeys come only from the ledger and are never generated, guessed or
  rewritten. No check becomes a gate.
- With no profile chosen, every command and skill behaves as today.
- One PR for #1723, with one MINOR bump on it. It stays a draft, and is
  considered for merging only when all five phases are done.
- No issue numbers in skills or docs.

## Phase 1: the trial

### Task 1: The brief and the card

**Files** (under `/workspace/content/`, not in git):

- Create: `narrative-trial/brief.md`, `narrative-trial/card.md`

- [x] **Step 1: Write `brief.md`**, the same for both chapters. It holds the
  reader, the *Covers* and *Does not cover* lists and the three objectives of
  `dossiers/book-chapters/narrative-styles/lee-seshia/scope.md` and its draft,
  and these limits: 1,000 to 1,200 words without solutions and references; a
  background of about 60 words; at most two Check yourself blocks; three
  exercises; no figure or table; inline mathematics; en-GB; the same four
  sources, and no others (`barbie_toward_2024`,
  `noauthor_foundational_nodate-1`, `thelen_comprehensive_2022-1`,
  `kapteyn_probabilistic_2021`). It names no profile and no book. Both
  chapters use the same system, an oven holding a metal casting, so that the
  owner compares the telling and not the example.
- [x] **Step 2: Write `card.md`** with this text:

```text
AUTHOR CARD: Build and repair (textbook chapter)
The writing standards and the genre come first, then the reader, then this card.

CHAPTER ORDER
Raise the need > announce the route > climb by repair > show the fault each
repair creates > summary > exercises.

CORE
- Section: let a plausible attempt fail, then repair it. Show the first idea a
  sensible person would have, the case that breaks it, and the smallest repair.
  Check: the repair changes only what failed.
- Section: show the fault that the repair creates. Check: each round names one
  fault and one repair, and the last says why it can stop.
- Section: state the cost and the limit of each remedy beside it.
- Chapter: begin with the simplest version, and let each step mend a lack in the
  last. Check: each step names what the last one could not do.
- Chapter: bring one example back, changed. Check: each return adds a new idea.

USE ONE ONLY WHERE THE PASSAGE NEEDS IT
- Keep the data and change one thing.
- Pull apart two things that people confuse, with a case that separates them.
- Work one case through to its end.
- End a warning on what to do.
- Put a very short sentence after a long one, if it adds something.
- Alter the chapter's own example in an exercise.
- Say what is left out, at the point where it matters.

REQUIRED BY THE GENRE
3 to 5 objectives, each with an exercise; the need before the mechanism; a case
before the rule; the reason for each step; support that fades; a Check yourself
block after a section that introduces a term; labelled exercises with solutions.

ASK THE AUTHOR, NEVER INVENT
An opinion or a verdict on the field. Leave the marked gap instead.
```

- [x] **Step 3: Check the brief for leaks.** Run
  `grep -n -i -E 'profile|repair|lee|seshia' narrative-trial/brief.md`.
  Expected: no output.

### Task 2: Two chapters, by two writers

**Files:**

- Create: `drafts/book-chapters/narrative-trial/a.md` and `b.md`, with their
  dossiers

- [x] **Step 1: Assign the letters by chance.** `python3 -c "import secrets;
  print(secrets.choice(['a','b']))"` gives the letter of the chapter with the
  card. Write it to `narrative-trial/key.txt` and do not mention it to the owner.
- [x] **Step 2: Draft the first chapter** in a fresh subagent with
  `textbook-chapter-writer`. It gets `brief.md`, its output path and, for the
  chapter with the card, `card.md`. Tell it to read nothing under
  `narrative-styles/` or `docs/communication-model/`.
- [x] **Step 3: Draft the second chapter** the same way, after the first has
  ended.
- [x] **Step 4: Gate both.** `python -m chitragupta.draft gate
  content/drafts/book-chapters/narrative-trial/a.md`, and the same for `b.md`.
  Expected: exit 0 for each.
- [x] **Step 5: Compare the limits.** Both hold 1,000 to 1,200 words, three
  objectives and three exercises. Have the same writer mend one that does not.
- [x] **Step 6: Remove what gives the letter away.** Neither draft names a card,
  a profile or a technique id: `grep -n -E 'card|profile|\b(WE|CA|SA|EG|TH|NA|PF|RH|EX)[0-9]'`.
  Expected: no output.

### Task 3: The owner's judgement

**Done 2026-12-30.** Round 1: the plain chapter was kept. Round 2, with a mended
card: the chapter with the card was kept. Go on to phase 2.

- [x] **Step 1: Give the owner `a.md` and `b.md`** and ask, before anything else
  is said: Can you tell them apart in how they explain? Which would you keep?
  Which passages decided it?
- [x] **Step 2: Open the key,** then set both beside `lee-seshia.md`, which was
  written from a long description of one book.
- [x] **Step 3: Note which core choices can be found** in the chapter with the
  card, and which of them the other chapter has too.
- [x] **Step 4: Record the result** in the design, and act on it:

| The owner finds | Then |
| --- | --- |
| different, and keeps the one with the card | go on to phase 2 |
| different, and keeps the plain one | mend the card and repeat Tasks 2 and 3 once |
| not different, or worse again | stop, and say so on #1723 |

## Phases 2 to 5, in outline

### Phase 2: the catalogue as data

- Create: `assets/profiles/writing/catalogue/*.toml`, `shapes.toml`;
  `chitragupta/core/profile/_catalogue.py`; `scripts/render_repertoire.py`
- Modify: the eight pages under
  `docs/communication-model/technical-repertoire/catalogue/`
- Tests: 94 selectable techniques, 5 aliases, 37 entries that cannot be selected
  and 18 shapes; every rule number resolves; every entry and note of today's
  pages survives; the pages are up to date; an `X-` id of the author's own loads,
  and one without the prefix is refused.

### Phase 3: profiles and the card (after #1762 has merged)

- Create: `chitragupta/core/profile/_author_profile.py`, `_author_card.py`;
  `chitragupta/cli/profile/author.py`, `technique.py`;
  `assets/profiles/writing/*.toml`, five samples
- Replace: the two hand-made cards in `assets/profiles/writing/cards/`, by the
  generated ones
- Tests: each check of the design refuses a file made to break it, and names the
  id; no card asks for what its genre forbids, over every sample and genre; the
  same inputs give the same card; a copy to a name in use is refused.

### Phase 4: the dossier line and the skills

- Create: one shared reference in `.claude/skills-common/`;
  `draft dossier set-author-profile`
- Modify: the five genre skills that take a profile, `skeleton-writer`,
  `skeleton-expander`, `draft-reviser`, `corpus-reviser`, and their Codex and
  OpenCode copies
- Tests: a genre the profile does not list is refused; a deleted profile gives
  one line and no failure; a dossier without the line is unchanged.

### Phase 5: the webapp

- Create: Profiles › Writing with *Techniques* and *Profiles*, the editor, the
  card preview, and the TOML writer; the choice in the new-draft wizard and
  beside a draft
- Tests: a profile saved from the form and read back is the same profile; `#`
  comments bring a warning before they are lost; a file changed on disk is not
  overwritten; browser tests in Chrome and Firefox.

## Review focus

For phases 2 to 5. Each gets its test in the plan written after the trial.

- A profile written for an older catalogue names an id that is gone: it opens,
  the check names the id, and drafting goes on without a card.
- An upgrade ships a sample with the name of an author's profile: the author's
  file wins, and the list says so.
- A profile file is not valid TOML or not UTF-8: the line is named, and the list
  still shows the others.
- The author's `note` holds quotes, a backslash or a line break: the form writes
  it and reads the same text back.
- A draft changes genre after a profile was chosen: the card is refused with the
  genres it suits.
