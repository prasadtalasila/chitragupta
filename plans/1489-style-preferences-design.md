# Style preferences learned from the cards

Status: **built 2026-12-24, as 9.44.0.** Written 2026-12-23 for issue
[#1489](https://github.com/prasadtalasila/chitragupta/issues/1489) (CW-7) and
approved by the owner 2026-12-24, on branch `1489-style-preferences`, on `main`
with #1484 merged. One PR, a MINOR bump. Where the build changed what this page
says, [Changed while building](#changed-while-building) has it.

**Written for** whoever plans and builds #1489. **Assumed:** the Style cards
([1479-style-findings-inline-design.md](1479-style-findings-inline-design.md)),
what `draft style` checks
([WRITING-STANDARDS.md](../docs/WRITING-STANDARDS.md) §9), and how a Save names
what was accepted in it
([1483-section-feedback-design.md](1483-section-feedback-design.md)).

## Why

An author dismisses the same style finding, or clicks the same fix, in draft
after draft. Chakrabarty et al. (C&C '24, §7.3) propose inferring a writer's
preferences from what they did before. Here the project counts those choices,
asks once, and remembers the answer.

**Goals.** Count dismissals and fixes across drafts. Propose a preference when
one recurs. Apply it only after a **Yes**. Let the author see and remove each one.

**Non-goals.** Technical content. What was typed in chat (`steering.md`). Rejected
rewrites and discarded comments, which are kept nowhere (#1483, #1484). Sentences
the author rewrites by hand. Preferences shared between projects.

**Anti-goals.** Nothing is applied without a Yes. An agent's choice never counts
as the author's. A preference never changes a writing standard, and never hides
a finding about evidence.

## Decided by the owner, 2026-12-23

1. Evidence is style and language choices made on the cards, not `steering.md`.
2. Dismissals **and** applied fixes are counted (approach B).
3. The button says **Yes**, not Add.
4. Preferences are in `content/style/preferences.json`, and
   `style_exceptions.toml` and `actions.json` move beside it.
   `content/style-notes/` becomes `content/style/citekeys/`. `acronyms.toml`
   stays (2026-12-24).

## Approaches considered

| | Trade-off | |
| --- | --- | --- |
| A. Count dismissals only | smallest; drafts are written as before | |
| **B. Count dismissals and fixes** | skills also learn what is always fixed; touches the Save | **chosen** |
| C. B, and an agent reads the reasons | finer rules; costs tokens and can guess wrong | |

## What a person sees

One proposal at a time, above the Style cards in Edit view:

```text
You dismissed "very" 7 times in 3 drafts.
Stop reporting "very"?
(Yes) (Not now)   Show the 7 places
```

```text
You fixed "make a decision" → "decide" 6 times in 2 drafts.
Tell the skills to write "decide"?
(Yes) (Not now)   Show the 6 places
```

- **Show the places** lists each draft, its date, its reason if one was given,
  and the start of its sentence when it was recorded.
- **Yes** saves the preference. A silenced finding's cards and underlines go at
  once, and a line says so, with **Undo**.
- **Not now** hides the proposal until 5 more such choices are made.
- **Preferences (3)**, in the same place, lists those in force, each with
  **Remove**. It is there whenever there is one.
- **Remove** also counts as Not now, or the same evidence would propose it again
  at once. **Undo** straight after a Yes does the same.

Wireframes on the real webapp are made from a mock and are not in this branch.
The builder adds them to `issue-assets/webapp-layout`, as #1484's were.

`draft style` says what was left out, so a clean report is never mistaken for a
clean draft: `4 findings not shown: your preferences`.

## The two kinds

| Kind | Comes from | What Yes does |
| --- | --- | --- |
| **silence** | dismissals | `draft style`, the cards and the review agenda no longer report it |
| **write** | fixes | the skills are told "write *decide*, not *make a decision*" before they draft or revise |

**Silence** names a word under one rule ("very" under `proselint.Very`), or a
whole rule. A whole rule is proposed when no single word accounts for it, as with
`DashOveruse`, whose match is a different stretch of text each time.

**Write** names the matched words and what replaced them, or "leave out" where
the fix removes them. Only the 14 rules with a fix button can teach one:
`LightVerbs`, `Redundancy`, `WordyPhrases`, `DefectMarkers`, `Metadiscourse` and
the like. `LongWord` ("utilization") has no button, so it cannot.

### The standards always win

- A **write** preference repeats a rule's own fix. It makes a skill attend to
  what this author keeps correcting. A fix whose new words another rule reports
  is never proposed: `Nonwords` offers "undoubtedly", which `DefectMarkers`
  reports.
- A **silence** preference stops the report only. The standard still stands, and
  the skills still write to it.
- Only rules whose findings a person must judge (`review`, §9) can be silenced.
  An `edit` rule cannot, since the standards call every match wrong.
- Rules about evidence can never be silenced: every §7 rule (`Prove`,
  `Significant`, `Placeholder`, `KnowledgeLimit`, `VagueGap`, `EffectSize`);
  `AttributedMetadiscourse` and `BorrowedAuthority`, whose repair is a citation;
  `Amplifiers`, whose repair is the number; and the rules on how a number is
  reported (`PValueZero`, `PValueCase`, `PValues`, `UnitSpacing`, `UnitSymbols`).
- Only Vale's rules are counted. The dialect rules are not, since `scope.md`
  sets the dialect. Nor are the Python checks on tables, figures and citekeys,
  nor a dossier's learnt style.

A test lists every Vale rule as silenceable or not, so a new rule must be placed.

## When a proposal is made

A choice recurs when there are at least **5** of it, across at least **2** drafts.

- Words are compared ignoring case.
- For a whole rule, the 5 leave out words already proposed or silenced, and
  must include at least 3 different matches.
- Opposite choices cancel. For one word under one rule, dismissals less fixes
  must reach 5 to propose silence, and fixes less dismissals to propose writing.
  With two possible replacements, each counts against the other.
- Accepting one replaces any preference already held for the same word and rule.
- A restored dismissal is not counted; its row is gone. Nor is a fix undone before
  the Save. A fix reversed later still counts, since the choice was made. A
  rollback restores or leaves these files as it does the dossier's others.
- Choices an agent made are not counted. An agent may run `draft style fix` and
  `dismiss` on its own draft, so each row now says who made it.

Counting reads the live dossiers' two files each time, never the copies in
`versions/`. Nothing else is stored, so there is no index to go stale. No model
is called.

## Where things are stored

**The preferences: `content/style/preferences.json`.** One file for the
project, so it covers every draft in it. It is written atomically under a lock,
like #1484's `actions.json`, and never by hand.

```json
{
  "v": 1,
  "preferences": [
    {"id": "p3fa9c21", "kind": "silence", "rule": "proselint.Very",
     "match": "very", "date": "2026-12-23", "count": 7, "drafts": 3},
    {"id": "p81c0d4e", "kind": "write", "rule": "chitragupta.LightVerbs",
     "match": "make a decision", "replacement": "decide",
     "date": "2026-12-23", "count": 6, "drafts": 2}
  ],
  "declined": [{"id": "p77ab012", "date": "2026-12-23", "count": 5}]
}
```

`match` is absent when a whole rule is silenced. An id hashes the kind, the rule,
the match and the replacement, so a proposal keeps its id between runs. A
damaged file, or one from a later version, is an error and never read as empty.

**The evidence stays with each draft**, in its dossier:

| File | Holds | Change |
| --- | --- | --- |
| `style-dismissed.md` | each dismissal | gains a `by` column, filled only for an `agent`. A row without one is the person's |
| `style-fixed.md` | each applied fix: `id`, `rule`, `match`, `replacement`, `sentence`, `date`, `by`. The server fills `sentence` from the text before the fix | new |

An agent writes neither file directly; both are commands only.

**`style_exceptions.toml` moves to `content/style/`** too. A project that still
has it in `content/` keeps working: it is read there when the new place has
none, with a note naming the move. With both, the new one is read and the note
says the old one is not. No command moves it, since `draft style` only reads.

**`actions.json` moves there as well**, read from the old place in the same way.
The next save or delete of an action writes it to the new place and removes the
old file, since the program owns this one.

**`content/style-notes/` becomes `content/style/citekeys/`**, with one
`<citekey>.md` for each example paper as today. The `draft style-notes` command
keeps its name. A note still in the old folder is read, with a note naming the
move; writing a paper's note puts it in the new folder and removes its old one.

```text
content/style/
    preferences.json         new: what you said Yes to
    style_exceptions.toml    from content/
    actions.json             from content/
    citekeys/<citekey>.md    from content/style-notes/
```

**A preference does not go in `style_exceptions.toml`**, which the issue
suggests. A term there is hidden from every rule, and the plagiarism scan
treats it as boilerplate. Silencing "very" must do neither. That file stays the
author's own list of names and terms.

## Recording a fix

- **In a terminal,** `draft style fix` adds a row for each place it changed.
- **In the webapp,** a fix changes only the unsaved text. The Save names the fixes
  it carries, beside the accepted rewrites. The server records one only when the
  saved text has fewer of the matched words than the file had, so a fix undone
  before the Save leaves nothing.
- It is recorded after the draft is written. A failure is a note, never a refused
  Save.
- A draft with no dossier records nothing, as it cannot be dismissed in either.

## Commands

```text
draft preferences list [--json]      proposals, then the preferences in force
draft preferences accept <id>        Yes
draft preferences decline <id>       Not now
draft preferences remove <id>
```

An agent may list. If it runs one of the other three, the person is asked every
time and that approval is their Yes, as for `draft actions save`. The webapp
has a route for each, over the same core. Policy rows start at 149.

## How the skills read them

- **Silence** needs nothing: the skills already run `draft style`.
- **Write:** the five genre skills and both revisers run `draft preferences list`
  where they read the dossier. One sentence in each says to follow the `write`
  lines, that the standards win, and that a preference never supports a claim.
  `deep-research` passes the lines to its section writers.
- **#1484's rewrite prompt** includes the `write` lines, since that agent may run
  no command.

`skill-bench` runs before and after on one genre skill and `draft-reviser`.

## What it touches

- **Core:** a preferences module (store, counting, proposals); `style_check` to
  leave out what is silenced, after overlapping rules are settled so a hidden rule
  does not bring back the one it beat; `style_dismissed`'s column; the fix record;
  the rewrite prompt.
- **A dismissal of a finding now silenced** is not reported as lapsed.
- **Webapp:** four routes, and the fixes in the Save body.
- **Page:** the proposal and the list above the Style cards. They load with the
  workspace, not on first load.
- **CLI and policy:** the verbs, their rows, parity entries.
- **The new places in `content/style/`**, wherever a page, a skill or a rule
  names an old one.
- **Skills:** the five genre skills and two revisers.
- **Docs:** CLI.md, DOSSIER.md, WRITING-STANDARDS.md §9, HOUSE-STYLE.md,
  MIGRATION.md's table of `content/`, CARRY-TEXT.md (a fix record is not carried,
  as a dismissal is not), the webapp help, the roadmap row, and INSPIRATION.md's
  credit to the paper.

## Calls made here, open to correction

1. The threshold is 5 choices in 2 drafts, fixed in the code.
2. Preferences belong to the project, not to a person. Co-authors share them.
3. **Not now** asks again after 5 more choices; there is no "never".
4. A whole rule can be silenced, but only a `review` rule not about evidence.
5. Proposals show above the Style cards, not on a screen of their own.
6. Deleting a draft removes its evidence, not a preference already accepted.
7. Dismissing and fixing the same word cancel each other out.
8. Removing a preference counts as Not now.

### Changed while building

1. Accepting a whole rule keeps the silences held for its words. They are
   different preferences, and Undo must put things back as they were. So the
   list can show a word and its rule together.
2. A silence in the file for a rule that cannot be silenced has no effect. The
   list says so, instead of refusing the file.
3. A held preference stores how many choices were made, not the net of the
   opposite ones, so "7 dismissals" is true. The net still decides when to ask,
   and when to ask again.
4. The agenda and the book's style step also say how many findings were hidden,
   not only `draft style`.
5. A person's row in `style-dismissed.md` has no `by`, so that 9.43, which reads
   only rows of six cells, keeps it. It drops an agent's, which counts for
   nothing.
6. The words of a preference are one line of at most 200 characters, since they
   reach a skill. A file with others is damaged, and a choice with others is not
   counted.
7. A dossier whose draft is gone is not counted.

## Left to the builder

Module names, exact wording, the list's layout, and where the sentence goes in
each skill.

## Success

- [x] Five dismissals of "very" across two drafts give a proposal in the webapp
      and the CLI; four, or five in one draft, give none.
- [x] Five fixes to "decide" across two drafts do the same, made in either.
- [x] Nothing changes before Yes. After it, "very" is gone from `draft style`, the
      cards and the agenda, and the report says how many findings it left out.
- [x] An agent's dismissals and fixes give no proposal, and an agent cannot accept
      one without the person's approval.
- [x] No evidence rule and no `edit` rule can be silenced.
- [x] A fix undone before the Save is not recorded.
- [x] A skill told to write "decide" is shown the line before it drafts.
- [x] Remove brings the findings back, and does not propose the same thing at once.
- [x] `style_exceptions.toml` and `actions.json` work from `content/style/`, and
      still from `content/` with a note. No saved action is lost.
- [x] A style note works from `content/style/citekeys/`, and still from
      `content/style-notes/` with a note.
- [x] 100 % line and branch coverage.
