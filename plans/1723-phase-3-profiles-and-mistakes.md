# Author profiles, phase 3: profiles and the card, and a check for eight mistakes

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task by task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Let an author choose a profile and print its card, and have an agent
read a draft for the eight writer's mistakes that need judgement.

**Architecture:** Part A adds profiles as TOML files, their check, a card
computed from profile and genre, and the commands. Part B adds one more reader
to the read-through that ships today: *a careful editor*, whose "card" is the
eight mistakes from the catalogue. Filing, dismissing, the agenda and the cards
beside a draft are then the ones that exist.

**Tech Stack:** Python standard library, pytest, Vue 3 for one menu entry.

**Spec:** [1723-author-profiles-design.md](1723-author-profiles-design.md), "The
profile", "The card", "Starter profiles", "Commands" and "The careful editor"

## Global constraints

- No new dependency. 100% line and branch coverage. Modules under 250 lines.
- Tests carry no docstrings and no full-line comments. Other code carries a
  comment only for a binding constraint.
- No issue number in `docs/`, `assets/`, skills or code.
- Core code never prints or exits, and `core/profile/` imports nothing from
  `core/draft` or `core/review`.
- A citekey is never generated, guessed or rewritten. No check becomes a gate.
- With no profile chosen, every command and skill behaves as today.
- The version stays 9.61.0. Commits name no AI co-author.

## Review focus

- **A profile names a technique that a later catalogue no longer has:** it opens,
  and the check names the id (Task 2).
- **An author's profile has the name of a sample:** the author's wins, and `list`
  says that it hides one (Task 3).
- **One profile file is broken:** `list` still shows the others (Task 3).
- **The author's own `techniques.toml` is broken:** the profiles that do not use
  it still work, and the fault is said once (Task 3).
- **The editor reports a mistake outside the eight, or none:** the first is left
  out with its reason, the second is a good result and not an error (Task 6).

## Decisions this plan takes

1. **Where a card gets the text of a rule.** `catalogue/rules.toml` holds the one
   line of each of the 12 rules that some technique strains. A test compares it
   with `rule-numbers.md`.
2. **The store of reader cards is shared, not copied.** Names, samples, hiding,
   copy and delete move from `cards.py` into `_store.py`, and both use it.
3. **The check for mistakes is not a new command.** It is a reader with the
   reserved name `careful-editor`, as `draft-reader` is one today.
4. **`rule-and-practice` does not hold WE18.** A tutorial forbids it, and the
   profile suits a tutorial.

---

## Part A: profiles and the card

### Task 1: The form of a profile

**Files:** create `chitragupta/core/profile/_author_profile.py`,
`tests/core/profile/test_author_profile.py`.

**Interfaces — produces:**

```python
PROFILE_GENRES = ("survey", "thesis-chapter", "textbook-chapter", "tutorial", "deep-research")
PLACES = ("chapter", "section", "anywhere")
MAX_CORE, MAX_CHOICES, MAX_SECTIONS = 5, 25, 2

class Prefers(NamedTuple):
    id: str; where: str; core: bool; note: str     # "anywhere", False, "" when left out

class Order(NamedTuple):
    chapter: str; sections: tuple[str, ...]        # "" and () when left out

class AuthorProfile(NamedTuple):
    title: str; summary: str; basis: str; genres: tuple[str, ...]
    never_say: tuple[str, ...]; shapes: Mapping[str, Order]
    prefers: tuple[Prefers, ...]; avoids: tuple[str, ...]

class ProfileFault(NamedTuple):
    key: str; text: str                            # key: a key, or an id; "" for the file

def parsed(raw: Mapping[str, object]) -> tuple[AuthorProfile | None, list[ProfileFault]]
```

- [x] **Step 1: Write the failing tests.** The design's `build-and-repair`
  example gives every field. One fault each, naming the key, for: a missing
  `title`, `summary`, `genres` or `prefers`; an empty `prefers`; an unknown key
  at the top, in `[[prefers]]`, in `[[avoids]]` and in `[shape.<genre>]`;
  `where = "page"`; `core = "yes"`; a note of two lines; three section shapes; genre
  `novel`; genre `digest`, whose text says that its body is the sources' own
  words; genre `research-paper`, whose text says that the catalogue has no
  column for it; a `[shape.survey]` when `genres` does not list `survey`; an empty
  `[shape.survey]`.
- [x] **Step 2: Run them.** Expected: an import error.
- [x] **Step 3: Implement** with `table`, `every`, `one_of` and `line` of
  `_fields.py`.
- [x] **Step 4: Run them.** Expected: pass. **Step 5: Commit** "Read an author
  profile from TOML".

### Task 2: Hold a profile against the catalogue

**Files:** create `chitragupta/core/profile/_profile_check.py`,
`tests/core/profile/test_profile_check.py`.

**Interfaces — produces:**
`def against(profile: AuthorProfile, catalogue: Catalogue) -> list[ProfileFault]`.
It reports every fault, in the order of the file.

- [x] **Step 1: Write the failing tests.** Each names the id, and a genre fault
  gives the catalogue's reason:
  - an unknown id in `prefers`, `avoids` and a shape; `PF20` says that a mistake
    is a check on a draft and cannot be chosen; `WS1` says that shapes of a whole
    work cannot be chosen yet;
  - an id twice in `prefers`, on both sides, and as an alias of one already
    named (`SA3` with `EG1`);
  - a preferred technique that one of the genres forbids, and `TH3`;
  - an avoided technique that one of the genres requires;
  - six core choices, and 26 choices;
  - an `SS` id as `chapter` and a `CS` id in `sections`;
  - a shape that does not suit its genre, with every reason of `unsuited`;
  - a shape with a step that the profile avoids;
  - a sound profile gives `[]`.
- [x] **Step 2: Mend `unsuited`** in `catalogue.py` so that it gives each reason
  once. First a failing test: for CS4 in a survey, EX1 is named once.
- [x] **Step 3: Implement, run, commit** "Check an author profile against the
  catalogue".

### Task 3: The store, shared with the reader cards

**Files:** create `chitragupta/core/profile/_store.py`,
`chitragupta/core/profile/authors.py`, `tests/core/profile/test_authors.py`;
modify `chitragupta/core/profile/cards.py`, `chitragupta/core/config.py`
(`AUTHOR_PROFILES_DIR`, `SAMPLE_PROFILES_DIR`), `tests/core/test_config.py`.

**Interfaces — produces**, in `authors.py`:

```python
class Usable(NamedTuple):
    name: str; profile: AuthorProfile; catalogue: Catalogue

def usable(name: str) -> Usable        # UsageRefused, with every fault, when it has one
def build_author_list() -> AuthorListPayload       # rows: name, title, summary, genres, sample, hides_sample, problems
def build_author_show(name: str) -> AuthorShowPayload           # row, text, path, expect
def build_author_check(name: str) -> AuthorCheckPayload         # name, problems: [{key, text}]
def build_author_copy(name: str, new_name: str) -> AuthorWritten
def build_author_delete(name: str) -> AuthorWritten
def author_check_verdict(payload) -> int
```

- [x] **Step 1: Move,** with no change of behaviour, what `cards.py` does about
  names, places, symlinks, bytes, hiding, copying and deleting into a `Store`
  that is given its two folders, its suffix, its noun and its reserved names. Run
  `tests/core/profile/test_cards.py`, `tests/cli/profile` and
  `tests/webapp/test_profile_cards_routes.py`. Expected: they pass unchanged.
  Commit "Share the store of reader cards".
- [x] **Step 2: Write the failing tests of `authors.py`:** list, show, check,
  copy and delete for a sample, for one's own, and for one that hides a sample;
  a copy to a name in use and a delete of a sample are refused; `techniques` is
  refused as a name, because the file of the author's own techniques stands in
  that folder and is never listed as a profile; bad TOML, bytes that are not
  UTF-8 and a symlink each leave the others listed; a broken `techniques.toml`
  gives one note, and a profile that names a broken `X-` id is told so.
- [x] **Step 3: Implement, run, commit** "Keep author profiles beside their
  samples".

### Task 4: The card

**Files:** create `chitragupta/core/profile/_author_card.py`,
`assets/profiles/writing/catalogue/rules.toml`,
`tests/core/profile/test_author_card.py`; modify `catalogue.py` (`rules:
dict[str, str]`; `rules.toml` is not a page of techniques) and `authors.py`
(`build_author_card(name, *, genre) -> AuthorCardPayload`: name, genre, text).

**Interfaces — produces:**
`def card(profile: AuthorProfile, genre: str, catalogue: Catalogue) -> str`.

The card is Markdown, in this order. A part with nothing in it is left out.

| Part | Holds |
| --- | --- |
| `# Author card: <title> (<genre in words>)` | the order of precedence: standards and genre, then the reader, then this card |
| the labels line | "It says how to arrange and explain. Never name its method in the text", then the `never_say` words, and "the reader is not told how the text is built" |
| `## Chapter order` | the names of the chapter shape's steps, joined by `>`. With no shape: "Keep the genre's own order." In a survey, a thesis chapter and a deep-research report the genre's four opening moves come first, and its ending last, whether there is a shape or not |
| `## Order inside a section` | the same for each section shape, with its `when` |
| `## Core` | the line "Each check is for you, before you finish a section. Do not write it in the text.", then for each core choice: place, `does`, note, check |
| `## Use one only where the passage needs it` | `does` and note of the others |
| `## Avoid` | `name` of each |
| `## Required by the genre` | `name` of each "must" that the profile does not name |
| `## Take care` | for each strained rule: the technique's name, the rule's text and its `when` |
| `## Ask the author, never invent` | each choice that needs true material or standing. For open fiction: "an invented case must be plainly invented, and no evidence rests on it" |

- [x] **Step 1: Write the failing tests:** one for each part, on a small
  catalogue; an unlisted genre is refused, and the message names the genres that
  the profile suits; no id such as `WE1` and no rule number appears in a card;
  the same inputs give the same text; `rules.toml` equals the lines of
  `rule-numbers.md` and holds exactly the rules that the catalogue strains.
- [x] **Step 2: Implement, run, commit** "Compute an author card from a profile
  and a genre".

### Task 5: The five samples, and the commands

**Files:** create `assets/profiles/writing/*.toml` (five),
`chitragupta/cli/profile/{author,technique}.py`,
`chitragupta/core/profile/techniques_view.py`, `docs/AUTHOR-PROFILES.md` and
their tests; modify `cli/profile/__init__.py`, `cli/command_help.py`,
`core/policy/rows.py`, `core/verdicts.py`, `assets/schemas/` (generated),
`tests/feature-parity/_parity_exclusions.py`, `docs/CLI.md`,
`docs/CLI-CHEATSHEET.md`, `docs/APPROVAL-MODEL.md`, `docs/INDEX.md`,
`docs/FEATURES.md`, `docs/PROFILES.md`, `mkdocs.yml`, the repertoire's README and
`docs/communication-model/COMMUNICATION-MODEL.md`.

The samples. Each was checked against the shipped catalogue, and no technique or
shape is forbidden in a listed genre.

| Profile | Genres | Shapes | Core | Others |
| --- | --- | --- | --- | --- |
| `build-and-repair` | textbook, thesis chapter | textbook: CS1 with SS1; thesis: SS1 | WE1, WE12, WE2 (section); CA4, TH1 (chapter) | CA2 CA3 CA8 SA2 SA6 SA10 WE4 WE18 WE19 EG3 PF7 RH1 NA1 |
| `rule-and-practice` | textbook, tutorial | both: CS4 with SS2 | EG1, EX14, EG8 (section) | CA2 CA8 CA9 SA2 SA5 SA6 EX1 EX2 EX11 WE9 WE19 PF6 TH5 NA9 RH4 |
| `principle-then-product` | textbook, thesis chapter | textbook: CS2 | CA5 (chapter); WE9, EG3 (section) | CA2 CA3 CA6 CA8 WE3 WE5 WE10 WE16 WE19 NA1 NA10 PF3 |
| `claim-and-rival` | textbook, thesis chapter, deep research | all: CS6 with SS6 | CA7, NA12 (chapter); PF1, WE4 (section) | CA3 CA4 CA10 NA2 NA3 NA10 WE2 WE11 WE18 PF3 TH2 TH5 SA1 |
| `plain-guide` | textbook, survey, thesis chapter, deep research | textbook: CS7 | WE10, WE3 (section); WE5 (anywhere) | CA3 CA5 CA8 NA1 NA4 NA5 NA9 WE9 WE18 WE19 TH4 EG1 PF1 PF7 RH1 |

`rule-and-practice` avoids WE10, and `plain-guide` avoids WE14, as on their trial
cards. The notes and `never_say` words come from the trial cards where there is
one.

Policy rows, from 177 on: `profile technique list` and `show`, `profile author
list`, `show`, `check` and `card` read (tier 1, `_RD`); `profile author copy` and
`delete` ask a person (tier 4, `_HUMAN`). Until the webapp phase they stand in
`NO_ROUTE`, which that phase empties again.

- [x] **Step 1: Write the failing tests:** each sample passes its check; every
  sample has a card for each of its genres, and no card holds the name of a
  technique that its genre forbids; each command's text and `--json`; `technique
  list` filters by `--family` and `--genre`; `technique show` of a technique, an
  alias, a shape, a mistake and an unknown id; `author check` exits 1 on a fault.
- [x] **Step 2: Implement** the samples and commands; run `python -m
  scripts.gen_schemas`.
- [x] **Step 3: Show the owner** the generated textbook cards of
  `rule-and-practice` and `plain-guide` beside the two hand-made ones, and wait.
  The trial was made with the hand-made ones, so the owner decides whether the
  generated ones say the same.
- [x] **Step 4: Put the generated cards beside them.** The owner keeps the
  hand-made ones in `cards/handwritten/`. The generated ones stand in `cards/`,
  and a test fails when either is out of date.
- [x] **Step 5: Write the pages.** `docs/AUTHOR-PROFILES.md` is a how-to: choose,
  copy, edit, check, print a card, add a technique of your own. The communication
  model takes the one meaning of *author profile*: a named way of writing a book.
- [x] **Step 6: Run** the command, policy, parity, schema and docs tests, and
  commit "Add author profiles, their cards and their commands".

## Part B: a check for eight mistakes

### Task 6: The careful editor, a reader of its own

**Files:** modify `chitragupta/core/profile/cards.py` (`EDITOR =
"careful-editor"`, a reserved name), `core/policy/new_card.py`,
`core/policy/reading.py`, `core/review/reader_of.py`,
`core/review/_reader_checks.py`, `core/review/_reader_report.py`,
`core/review/_known.py`, `core/review/reader/_render.py`,
`core/review/results_view/_reader.py`, `cli/review/reader.py`,
`webapp/_routes/reader_known.py`; tests beside those of `draft-reader`.

The text that `--brief` prints for it comes from the catalogue: for each mistake
of tier `sensor`, its id, name, `compared` and `unmet`. So PF16, PF17, PF20,
PF21, PF23, PF25, PF28 and PF30, and any that joins them later.

- [ ] **Step 1: Write the failing tests:**
  - `review reader <draft> --card careful-editor --brief` prints the eight, with
    no list of terms and none of the "known words" part;
  - a finding is `"kind": "wording"` and its `rule` starts with one of the ids;
    any other is left out, with the reason "name one of the eight mistakes in `rule`";
  - a `term` in such a finding is dropped, so that a word the reader knows cannot
    settle it unseen;
  - `--knows` with this reader is refused: an editor's list of words is not kept;
  - a hand-over with no findings files a report that says none was found;
  - the report goes stale when the draft changes, or when the catalogue's text of
    a mistake does;
  - a finding on the agenda is never unattended, and `--accept` dismisses it;
  - an author's card named `careful-editor` is refused as a name, and an existing
    file of that name is noted as not listed;
  - an agent that only reads may save this reading, on the same terms as today.
- [ ] **Step 2: Implement.** Where the code asks `== DRAFT_READER` to mean "not
  a card file", ask a new `reserved(name)`. Where it means the draft's own reader,
  leave it.
- [ ] **Step 3: Run** the reader, agenda, policy and webapp route tests. Expected:
  all of today's pass unchanged. **Step 4: Commit** "Read a draft for the eight
  mistakes that need judgement".

### Task 7: The skill and the webapp's choice

**Files:** create
`.claude/skills/reader-read-through/references/mistakes.md`; modify that skill in
its three copies, `references/reading.md`,
`frontend/src/cards/reader/{ReadAs.vue,ask.ts,ReaderDetail.vue}`,
`frontend/src/stores/profile.ts` and their tests, `docs/PROFILES.md`,
`docs/web/PROFILES.md`, `docs/REVIEW.md`, `docs/web/REVIEW.md`, and the pitfalls
page, whose last column says "Nothing" where this check now looks.

- `mistakes.md` tells the subagent, for each of the eight, where to look, what
  counts, and what does not. Three limits stand in it:
  - **PF17 and PF25** are judged from the draft's own words and evidence. Whether
    a source supports a claim is the work of `review support`, which it names.
  - **PF28** offers the sentence without the joke. **PF30** offers the plain
    sentence.
  - **An empty list is a good answer.** At most 20 findings, the worst first.
- The skill is triggered by "check my chapter for writer's mistakes" too. A fresh
  subagent reads, as for any other reader.
- [ ] **Step 1: Write the failing tests:** the skill names the reader and the new
  reference; its three copies agree; **Read as…** offers *A careful editor: eight
  common mistakes*, and sends that name.
- [ ] **Step 2: Implement; run** the skill tests, `npm test`, `npm run build` with
  its size budget, and the browser test of the reader cards in Chrome and Firefox.
- [ ] **Step 3: Try it for real** on copies of the trial chapters `e.md` and
  `f.md`, in a scratch project, with a few of the eight mistakes put in by hand.
  Record what was found, missed and wrongly reported. Show it to the owner.
- [ ] **Step 4: Commit** "Offer a reading for common mistakes in the skill and
  the webapp".

### Task 8: Prove the phase

- [ ] **Step 1:** Full suite with coverage, 100% line and branch.
- [ ] **Step 2:** `bash scripts/check_local.sh`, exit 0.
- [ ] **Step 3:** From a built wheel, in a project made by `init`: list, copy,
  edit, check and print a card, and `--brief` with `careful-editor`.
- [ ] **Step 4:** One fresh reviewer on the whole phase; mend what matters.
- [ ] **Step 5:** Tick phase 3, bring the PR's text up to date, push, read CI.
