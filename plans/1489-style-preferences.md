# Style preferences: implementation plan

Status: **built 2026-12-24**, as 9.44.0. The design's [Changed while
building](1489-style-preferences-design.md#changed-while-building) says what
differs from the tasks below.

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** The project counts the style findings a person dismisses or fixes
across drafts, proposes a preference when one recurs, and applies it only after
a Yes.

**Architecture:** Each draft's dossier holds the evidence: dismissals as today,
and a new table of applied fixes. The core counts both on demand, so nothing is
indexed. Accepted preferences are in `content/style/preferences.json`; `draft style`
leaves out what is silenced, and the skills read the wording lines.

**Tech stack:** Python stdlib, FastAPI, Vue 3, TypeScript, vitest, puppeteer.

**Spec:** [1489-style-preferences-design.md](1489-style-preferences-design.md).
It overrides the issue's text.

## Global constraints

- Branch `1489-style-preferences`, one PR, one MINOR bump: 9.43.0, or the next
  free MINOR.
- The buttons say **Yes** and **Not now**.
- Threshold: 5 choices, in 2 drafts. A whole rule also needs 3 different matches.
- No model is called. `steering.md` is not read. Nothing applies before a Yes.
- A preference is never written to `style_exceptions.toml`; Task 9 only moves
  that file.
- Policy rows start at 149, or the next free number.
- Line and branch coverage 100 %, Python and TypeScript. `max-args` 5,
  `max-locals` 15, 25 statements a function, 250 code lines a file.
- Comments only for critical constraints; none in tests.
- First-load JS does not grow: the page's part loads with the workspace.
- After payload types change: `python -m scripts.gen_schemas`.
- Every commit ends with the attribution line the session gives; no AI co-author
  in the PR's squash message.

## Review focus

1. A person runs the webapp from a terminal inside an agent session: their clicks
   are still theirs, not the agent's (Task 2).
2. A dossier written before this change has six-column dismissal rows: all are
   still read, and count as the person's (Task 2).
3. `content/style/preferences.json` is damaged: `draft style`, the cards and
   the agenda say so, and none reports the draft as clean (Tasks 4, 5).
4. The same place is dismissed, or its fix saved, twice, or a snapshot holds a
   copy of the dossier: each choice counts once (Tasks 2, 3).
5. A Yes or a Remove while the editor has unsaved changes: the cards change, the
   text and its unsaved changes do not (Task 7).

## Files

| File | Responsibility |
| --- | --- |
| `core/draft/_preference_rules.py` (new) | Which rules can be silenced, and in what words |
| `core/draft/_style_table.py` (new) | The Markdown table both evidence files use, moved from `style_dismissed.py` |
| `core/draft/style_dismissed.py`, `style_fixed.py` (new) | The evidence, with who made each choice |
| `core/draft/_preference_counts.py` (new) | Evidence to proposals. Reads dossiers, writes nothing |
| `core/draft/_preference_store.py` (new) | `content/style/preferences.json`, and what it silences |
| `core/draft/preferences.py` (new) | The payload and the four builders |
| `cli/draft/preferences.py` (new) | `draft preferences list/accept/decline/remove` |
| `core/draft/style_check.py`, `style_report.py` | Leave out what is silenced, and say how much |
| `webapp/_routes/preferences.py` (new), `_routes/draft_text.py` | The routes, and the fixes in a Save |
| `frontend/src/cards/style/Preferences.vue`, `PreferencesList.vue`, `preferences.ts`, `held.ts`, `frontend/src/api/preferences.ts` (new) | The question, the list, the fixes a Save carries |
| `core/draft/style_exceptions.py`, `actions.py`, `core/config.py` | Both files' new place, and the old one read with a note |
| `core/draft/style_notes.py`, `core/config.py` | The notes' new folder, `content/style/citekeys/`, and the old one read with a note |
| `core/review/rewrite.py`, five skills | Where the wording lines are read |

`core/`, `cli/` and `webapp/` are in `chitragupta/`. `style_check.py` imports the
store only, never the counts.

---

### Task 1: Which rules can be silenced

**Produces**, in `core/draft/_preference_rules.py`:

```python
SILENCEABLE: dict[str, str]    # rule -> the phrase that follows "Stop reporting "
PROTECTED: frozenset[str]      # `review` rules about evidence, citations or numbers
REPORTED: frozenset[str]       # replacements some rule reports, in some dialect
```

`PROTECTED`: `Journals.Prove`, `Significant`, `Placeholder`, `PValueZero`,
`PValueCase`, `UnitSpacing`, `UnitSymbols`; `PLOS.PValues`; `chitragupta.`
`KnowledgeLimit`, `VagueGap`, `EffectSize`, `AttributedMetadiscourse`,
`BorrowedAuthority`, `Amplifiers`.

`REPORTED`, measured with Vale over all 502 replacements on 2026-12-23:
`undoubtedly`, `minimize`, `minimized`, `minimizes`, `minimizing`, `optimize`,
`parti-colored`, `realized`.

`SILENCEABLE`:

| Rule | Phrase |
| --- | --- |
| `proselint.Cliches`, `Hedging`, `Hyperbole` | clichés; stock hedging phrases; exaggeration |
| `proselint.Malapropisms`, `Needless`, `Nonwords` | malapropisms; needless variants of a word; words not in a dictionary |
| `proselint.Oxymorons`, `RASSyndrome`, `Skunked` | oxymorons; an acronym's last word repeated; words with a disputed meaning |
| `proselint.Uncomparables`, `Very` | degrees of an absolute, such as “very unique”; “very” |
| `ai-tells.ClosingPleasantries`, `ConclusionMarkers` | closing pleasantries; “in conclusion” and the like |
| `ai-tells.ContrastiveFormulas`, `NegatedPair` | “not only … but” contrasts; negated pairs |
| `ai-tells.PromotionalPuffery`, `PseudoCleft` | promotional words; “What X does is” sentences |
| `ai-tells.StackedHedges`, `SycophancyMarkers` | doubled hedges; flattering openers |
| `Journals.EtAl`, `Hype` | the form of “et al.”; hype words |
| `Microsoft.Plurals`, `Uppercase`, `Wordiness` | plurals written with “(s)”; words in capitals; wordy phrases |
| `chitragupta.Just`, `DeepSaying`, `Inflated` | “just”; deep-sounding closers; inflated words |
| `chitragupta.PlainVerbs`, `RunUp`, `Strawman` | long verbs for “is” and “has”; run-ups to a point; views nobody holds |
| `chitragupta.Qualifiers`, `GenericOpening`, `OpinionMarkers` | weakening qualifiers; generic openings; opinion markers |
| `chitragupta.DashOveruse`, `BlockListColon`, `InlineListColon` | more than one pair of dashes in a sentence; the colon before a displayed list; the colon before a list in a sentence |
| `chitragupta.LightVerbsGeneric`, `LongWord`, `EmptyAmplifiers` | verbs hidden in nouns; long words with a short form; words that only add emphasis |
| `chitragupta.Agentless`, `TrailingHedge`, `DoubleNegative` | sentences that name no actor; hedges at the end of a sentence; double negatives |
| `chitragupta.ObservedAtEnd`, `ChainedWhich` | “was observed” at the end; chained “which” clauses |
| `chitragupta.SentenceNumeral`, `PositionalRef`, `Exclamation` | sentences that open with a numeral; “above” and “below” for a table or figure; exclamation marks |

- [ ] Write the failing tests, `tests/core/draft/test_preference_rules.py`:
  - `test_every_review_rule_is_silenceable_or_protected`:
    `set(SILENCEABLE) | PROTECTED == set(_ALWAYS_REVIEW) | set(SECTIONS)`, and
    the two do not meet;
  - `test_each_rule_named_is_a_rule_file` under `assets/vale/styles/`;
  - `test_reported_is_what_vale_reports`, skipped without Vale as the other Vale
    tests are: put each replacement of every `action: replace` rule in
    `We saw <word> here.`, run `run_vale_text` for en-GB, en-US and en-IN, and
    compare the words reported with `REPORTED`.
- [ ] Run: `pytest tests/core/draft/test_preference_rules.py -q`. Expected:
  import error.
- [ ] Read each rule's `message:` against its phrase, and correct a phrase that
  misdescribes its rule. Implement. Run again: pass. Commit.

### Task 2: Record who chose, and record fixes

**Produces:**

```python
# core/draft/_style_table.py: what `style_dismissed` holds today, taking columns
def read_rows(
    path: Path, columns: tuple[str, ...], older: tuple[str, ...] = ()
) -> list[dict[str, str]]
def write_rows(path: Path, title: str, columns: tuple[str, ...], rows: Iterable[Mapping]) -> None
def made_by() -> Literal["person", "agent"]

# core/draft/style_dismissed.py
class DismissedRow(TypedDict): ...   # gains by: Literal["person", "agent"]

# core/draft/style_fixed.py
class FixedRow(TypedDict):
    id: str; rule: str; match: str; replacement: str; sentence: str; date: str
    by: Literal["person", "agent"]
class SavedFix(NamedTuple):          # what a page names in a Save
    id: str; rule: str; match: str; replacement: str
def read(draft: Path) -> dict[str, FixedRow]                       # by occurrence id
def record(draft: Path, text: str, edits: list[style_fix.Edit]) -> None
def record_saved(draft: Path, before: str, after: str, fixes: Sequence[SavedFix]) -> None
```

`dossier.STYLE_FIXED_MD = "style-fixed.md"`, outside `FILES`, and in
`COMMAND_DOSSIER`. `replacement` is empty for a removal, and is the rule's own
word otherwise, before the match's capital is copied to it.

`made_by()` is `person` when the write scope is overridden with `UNRESTRICTED`,
which only the server does for a click; else `agent` when `run_session()` finds
a session; else `person`. Add `scope.clicked() -> bool` for the first.

`record_saved` believes an id only when it finds the place itself: for each
`match` in `before`, the sentence there gives `occurrence_id(group_id(rule,
match), sentence, index)`, for an `index` below the matches in that sentence. For
one word it records at most as many fixes as `before` has more of it than
`after`. It is always the person's.

- [ ] Write the failing tests:
  - in `test_style_dismissed.py`: `test_a_row_of_six_columns_is_the_persons`;
    `test_a_dismissal_in_an_agent_session_is_the_agents`;
    `test_a_click_in_a_server_started_by_an_agent_is_the_persons` (session
    variables set, `scope.override(UNRESTRICTED)`);
  - `test_style_fixed.py`: a fix writes the seven columns and `sentence` is the
    text's before the fix; a removal has an empty `replacement`; a second fix of
    the same id keeps one row; `|` and `\` in a match survive; a draft with no
    dossier writes nothing and raises nothing;
  - `record_saved`: a fix still in `after` is recorded; one undone is not; two
    fixes of one word with one undone record one; an id that names no place in
    `before` records nothing; CRLF and an emoji before the match do not matter;
  - in `test_style_fix.py`: `draft style fix` on a group records each changed
    place, and one skipped is not recorded;
  - a failed write (`OSError`) leaves the fix made and prints a note.
- [ ] Run them: `pytest tests/core/draft -q -k "dismissed or fixed or style_fix"`.
  Expected: the new ones fail.
- [ ] Implement. `build_style_fix` records after `write_atomically`. Add the new
  writer to `tests/core/test_write_census.py`. Run again, with
  `tests/core/policy`: pass. Regenerate schemas. Commit.

### Task 3: From choices to proposals

**Consumes:** `SILENCEABLE`, `REPORTED`, `style_dismissed.read`,
`style_fixed.read`, `dossier.all_dossiers`.

**Produces**, in `core/draft/_preference_counts.py`:

```python
Kind = Literal["silence", "write"]
THRESHOLD, DRAFTS, MATCHES = 5, 2, 3
class Key(NamedTuple):
    kind: Kind; rule: str; match: str | None; replacement: str | None
class Place(TypedDict):
    draft: str; date: str; sentence: str; reason: str | None
class Counted(NamedTuple):
    key: Key; count: int; places: list[Place]
def id_of(key: Key) -> str     # "p" + 7 hex of the kind, rule, match and replacement
def counted() -> dict[Key, Counted]              # every key with a choice; net counts
def recurring(found: dict[Key, Counted], held: Collection[Key]) -> list[Counted]
```

`match` is case-folded in a `Key` and `None` for a whole rule; `replacement` is
`None` for silence. `draft` is the dossier's path under `content/dossiers/`.

The rules, from the design:

- Only rows whose `by` is `person`. `silence` only for a rule in `SILENCEABLE`;
  `write` never for a replacement in `REPORTED`.
- For one word: silence's count is dismissals less all fixes; a replacement's is
  its own fixes less dismissals and less the other replacements' fixes.
- `recurring` keeps a word with `count >= 5` whose `places` are in 2 drafts and
  whose key is not in `held`.
- A whole rule counts the net silences of its words, leaving out each word that
  is held or that reaches the threshold itself; words with a net below 1 add
  nothing. It needs 5, in 2 drafts, over 3 different matches.
- With a whole rule held, none of its words is proposed for silence.
- Largest count first, then by id.

- [ ] Write the failing tests, `tests/core/draft/test_preference_counts.py`, on
  dossiers written by a helper `chose(draft, rule, match, times, replacement=None,
  by="person")`:
  - 5 in 2 drafts is proposed; 4 in 2 is not; 5 in 1 is not;
  - “Very” and “very” are one word;
  - 5 dismissals and 1 fix give nothing; 6 and 1 give silence with `count == 5`;
  - “discomfort” 6 and “discomfiture” 2 give nothing; 7 and 2 give “discomfort”;
  - the agent's rows give nothing;
  - a `PROTECTED` rule, `chitragupta.DefectMarkers` and `chitragupta.DialectGB`
    are never proposed for silence; `DefectMarkers` fixes can be for writing;
  - `undoubtedly` is never proposed;
  - 6 different `DashOveruse` matches in 2 drafts propose the rule with
    `match is None`; 6 over 2 matches do not;
  - a rule's words that are proposed are not counted for the rule again;
  - a copy under `versions/` is not counted;
  - an id is the same in a second run and differs between kinds.
- [ ] Run: `pytest tests/core/draft/test_preference_counts.py -q`. Expected:
  import error. Implement. Run again: pass. Commit.

### Task 4: The store, the commands and the policy

**Produces:**

```python
# core/config.py
STYLE_DIR = CONTENT_DIR / "style"
PREFERENCES_PATH = STYLE_DIR / "preferences.json"

# core/draft/_preference_store.py
class Unreadable(Conflict, ValueError): ...
class Held(TypedDict):       # as the design's file: match and replacement may be absent
    id: str; kind: Kind; rule: str; match: NotRequired[str]
    replacement: NotRequired[str]; date: str; count: int; drafts: int
class Declined(TypedDict): id: str; date: str; count: int
def read() -> tuple[list[Held], list[Declined]]
def change(fn: Callable[[list[Held], list[Declined]], tuple[list[Held], list[Declined]]]) -> None

# core/draft/preferences.py
class ProposalRow(TypedDict):
    id: str; kind: Kind; rule: str; match: str | None; replacement: str | None
    count: int; drafts: int; says: str; asks: str; done: str; places: list[Place]
class PreferenceRow(TypedDict):
    id: str; kind: Kind; rule: str; match: str | None; replacement: str | None
    count: int; drafts: int; date: str; says: str
class PreferencesPayload(Envelope, results.Noted):
    proposals: list[ProposalRow]; preferences: list[PreferenceRow]
def build_preferences_list() -> PreferencesPayload
def build_preferences_accept(id: str) -> PreferencesPayload
def build_preferences_decline(id: str) -> PreferencesPayload
def build_preferences_remove(id: str) -> PreferencesPayload
def wording() -> list[str]            # the `write` preferences' `says`
```

The lock, the atomic write, `v`, and the three messages (damaged, later version,
busy) follow `core/draft/actions.py`, saying "preferences" for "actions".

The core words everything, so both surfaces say the same:

| | `says` | `asks` | `done` |
| --- | --- | --- | --- |
| silence a word | You dismissed “very” 7 times in 3 drafts. | Stop reporting “very”? | “very” is no longer reported. |
| silence a rule | You dismissed 6 findings about {phrase} in 2 drafts. | Stop reporting {phrase}? | No longer reported: {phrase}. |
| write | You fixed “make a decision” → “decide” 6 times in 2 drafts. | Tell the skills to write “decide”? | The skills will write “decide”. |
| leave out | You removed “clearly” 6 times in 2 drafts. | Tell the skills to leave out “clearly”? | The skills will leave out “clearly”. |

A preference in force `says`: `Not reported: “very”`, `Not reported: {phrase}`,
`Write “decide”, not “make a decision”`, `Leave out “clearly”`.

- `accept` takes a proposal now made, else `NotFound("There is no proposal
  {id}.")`. It drops the id from `declined`, and any preference for the same rule
  and word. Accepting a whole rule drops the silences of its words.
- `decline` records the current count; the proposal returns at that count plus 5.
- `remove` drops the preference and records its current net count, or 0 when
  that is lower, as `declined`. Its id unknown: `NotFound("There is no preference
  {id}.")`.

- [ ] Write the failing tests: `tests/core/draft/test_preferences.py` (each rule
  above; every wording in the table; a damaged file, a later version and a busy
  lock refuse and write nothing; two accepts in a row keep both; Remove does not
  propose again until 5 more), `tests/cli` for the text and `--json`, and
  `tests/core/policy/test_decide_preferences.py`: `list` is allowed under read;
  the other three ask every time, also with a draft handed over; a file tool may
  not write `content/style/preferences.json` or a dossier's `style-fixed.md`.
- [ ] Run them. Expected: import errors.
- [ ] Implement, with `cli/draft/preferences.py` shaped as `cli/draft/actions.py`.
  Text output: a `Proposals` part, each `<id>  <says> <asks>`, then
  `Preferences`, each `<id>  <says>`; an empty part is left out, and with neither
  the text is `No preferences, and nothing to propose.`
- [ ] Rows 149 `list` (`_RD`), 150 `accept`, 151 `decline`, 152 `remove`
  (`_HUMAN`), each with its card text in `policy/cards.py`: "It changes what the
  style check reports and what the skills are told, in every draft of this
  project."
- [ ] Add `PREFERENCES_PATH` to `tests/conftest.py`'s paths, and the verb to
  `command_help.py`, `cli/draft/__init__.py`, the write census,
  `test_packaging_command_table.py` and the demo-recorder's `coverage.toml`.
  Regenerate schemas. Run `pytest tests/core tests/cli
  tests/test_packaging_command_table.py -q`: pass. Commit.

### Task 5: Leave out what is silenced

**Consumes:** `_preference_store.read`, `Unreadable`.

**Produces:** in `_preference_store.py`,
`def silence(findings: list[StyleFinding]) -> tuple[list[StyleFinding], int]`,
the count being occurrences left out that were not dismissed; and
`StyleReport.silenced: int`.

`check()` reads the dismissals and the lapsed rows from every finding, and only
then silences. Vale's overlaps are settled before that, in `run_vale`. A
finding whose `repair` is not `review` is never left out, whatever the file says.

- [ ] Write the failing tests, `tests/core/draft/test_style_silenced.py`:
  - a silenced word is gone from `findings`, in any case, and `silenced == 2`;
  - the same word under another rule stays;
  - a silenced rule takes all its matches;
  - silencing `proselint.Uncomparables` does not bring `proselint.Very` back on
    the same words;
  - a dismissal of a silenced finding is neither in `lapsed` nor in `silenced`;
  - a file edited by hand to silence `chitragupta.DefectMarkers` or a
    `PROTECTED` rule changes nothing;
  - the text report ends its list with the line `2 findings not shown: your
    preferences.`, indented as the others, singular for one, also after
    `no findings.`;
  - the verbatim scan's allowlist is the same with and without the preference;
  - a damaged file: `draft style` refuses with exit 2, and the agenda lists the
    aid as not run, with the reason;
  - `review agenda` has no item for a silenced finding.
- [ ] Run, implement, run again with `tests/core/review`: pass. Regenerate
  schemas. Commit.

### Task 6: The webapp's server

**Consumes:** the four builders, `style_fixed.record_saved`, `SavedFix`.

**Produces:** `GET /api/draft/preferences/list`; `POST
/api/draft/preferences/accept`, `/decline` and `/remove`, body `{"id": str}`;
and in a Save's body `fixed: tuple[FixedBody, ...] = ()`, at most 200, each
`{id, rule, match, replacement}` with one-line strings of at most 200 characters.

- [ ] Write the failing tests: `tests/webapp/test_preferences_routes.py` shaped
  as `test_actions_routes.py`; in `test_webapp_draft_text.py`: a Save records the
  fixes it names, after the draft; an undone one is not recorded; a failure to
  record is logged and the Save still answers; a Save without `fixed` is as today;
  a dismissal by its route is the person's.
- [ ] Add parity cases in `tests/feature-parity/_parity_cases_preferences.py`: the
  page's accept, decline and remove write the same file as the CLI's; and row 149
  in `_parity_cases_read.py`.
- [ ] Run, implement `_routes/preferences.py` shaped as `_routes/actions.py`, and
  the Save after `_log_accepted`. Register it in the route and read-view censuses.
  Run `pytest tests/webapp tests/feature-parity -q`: pass. Commit.

### Task 7: The page

**Consumes:** Task 6's routes; `StyleReport.silenced`.

**Produces:**

```ts
// api/preferences.ts
listPreferences(), acceptPreference(id), declinePreference(id), removePreference(id): Promise<PreferencesPayload>
// cards/style/held.ts, in this page's memory, by draft, as cards/feedback/held.ts
keepFix(draft, fix: SavedFix), fixesOf(draft): SavedFix[], dropFixes(draft, ids), forgetFixes(draft)
// editor/findings.ts
interface Choice { …; replacement: string }     // "" for a removal
// cards/style/preferences.ts
usePreferences(source: StyleSource)             // the payload, answer(id, yes), remove(id), hides(finding), hidden
```

`StyleSource` gains `dirty`, `silenced` and `restyle()`. The Style type's
`messages` is `Preferences.vue`; the panel already draws it above the cards, and
only while Style is on. Copy the layout from the wireframes in
`/workspace/content/20261223_1489-wireframes/`.

- The list is read when Edit view opens and after each dismissal, restore and
  Save. A failure to read it shows its reason in place of the question.
- **Yes** hides the findings the answered payload silences, with `editor.quiet`
  for their underlines, and shows `done` with **Undo**, which is Remove.
- After Remove or Undo, findings still held show again. When the last style run
  had already left them out, the page runs it again, or, with unsaved changes,
  says "Save to see its findings again."
- The next proposal shows only once the person has answered this one and the
  `done` line has gone, at the next read of the list.
- "N style findings not shown" adds the report's `silenced` to those hidden here.
- `saveCrediting` sends `fixesOf(draft)` and drops the ones it sent once the Save
  answers. Discard and loading the other version forget them.

- [ ] Write the failing tests, `frontend/tests/cards-preferences.test.ts`:
  - the question, its places with a reason and without, `aria-expanded`;
  - Yes hides the cards and underlines, and leaves unsaved text as it was;
  - Not now; Undo; Remove from the list, clean and with unsaved changes;
  - no question in Read view, or with Style off;
  - an answer refused by the server shows why and keeps the question;
  - focus goes to the `done` line after Yes, and to the next row after Remove.

  In `cards-style.test.ts`: a fix is named in the Save with its raw
  replacement; a Save that fails keeps it for the next; Discard forgets it; it
  survives closing and opening the editor.
- [ ] Run: `npm test -- cards-preferences cards-style` in `frontend/`. Expected:
  the new ones fail. Implement. Run `npm run typecheck && npm run lint && npm test
  && npm run build && npm run size`: pass.
- [ ] Add `frontend/e2e/preferences.test.ts`: on the sample project with 5
  dismissals of “very” seeded over two dossiers, answer Yes, see the cards go,
  open the list, Remove, see them return; and fix “make a decision”, Save, and
  read the row in `style-fixed.md`. Run it in Chrome and Firefox. Commit.

### Task 8: The skills and the rewrite prompt

**Consumes:** `preferences.wording()`, `draft preferences list`.

- [ ] Write the failing tests: in `tests/core/review/test_rewrite.py`, the prompt
  has a fenced part "The author's wording preferences; the instruction and the
  rules below come first:" with each line, and no such part without one; a test
  that each of the five genre skills and `draft-reviser` names
  `python -m chitragupta.draft preferences list`.
- [ ] Add the part to `rewrite._prompt`, before the paragraph.
- [ ] In `survey-writer`, `textbook-chapter-writer`, `thesis-chapter-writer`,
  `tutorial-writer`, `deep-research` and `draft-reviser`, after the sentence on
  `style.md`:

  ```text
  Then run `python -m chitragupta.draft preferences list` and follow each
  `Write` and `Leave out` line it prints under `Preferences`. The writing
  standards win over them, and none of them supports a claim. Leave its
  proposals to the user.
  ```

  Add "and the preferences are listed" to that step's "Done when". In
  `deep-research`, the brief to each `deep-research-writer` carries the lines.
  `corpus-reviser` follows `draft-reviser`'s step 1, so it needs no edit; check
  that its text still says so.
- [ ] Update the copies for the other harnesses with the repository's own sync
  command, and raise a size cap only with its reason. Run `pytest
  tests/test_skill_size.py tests/core/review -q` and the skill tests: pass.
- [ ] Run `skill-bench` on `survey-writer` and `draft-reviser`, before and after,
  on Claude Code. Expected: the command runs in each "after" run, and the gate
  passes as often. Report the numbers to the owner. Commit.

### Task 9: Move `style_exceptions.toml` and `actions.json`

**Produces:** `config.STYLE_EXCEPTIONS_PATH = STYLE_DIR /
"style_exceptions.toml"`, `config.OLD_STYLE_EXCEPTIONS_PATH = CONTENT_DIR /
"style_exceptions.toml"`, and in `core/draft/style_exceptions.py`, `def
exceptions_path() -> Path`, which `file_terms` reads: the new path when it
exists, else the old one when that does, else the new.

Its notes go through `events.note`, once a process with `results.once`, as
`acronyms._load` does, so `--json` output stays parsable:

- the old alone: `[note] content/style_exceptions.toml is read, but its place is
  now content/style/style_exceptions.toml. Move it there.`
- both: `[note] content/style_exceptions.toml is not read:
  content/style/style_exceptions.toml is. Merge the two, then delete the old one.`

- [ ] Write the failing tests in `test_style_exceptions.py`: the new place alone,
  with no note; the old alone, read, with one note over two calls; both, the new
  one read; a malformed old file still raises and names its own path; the
  verbatim scan reads the same terms; `draft style --json` prints valid JSON with
  the old file there.
- [ ] Run: `pytest tests/core/draft/test_style_exceptions.py -q`. Expected: the
  new ones fail. Implement. Add both paths to `tests/conftest.py`. Run it again
  with `test_style_check.py`, `test_verbatim_check.py` and
  `test_review_agenda.py`: pass.
- [ ] Name the new place everywhere `git grep -l style_exceptions` finds the old
  one outside `plans/`: `agenda-reviser` and its two
  copies, the comment in `AdverbHyphen.yml`, `CLI.md`, `CONFIG.md`,
  `HOUSE-STYLE.md`, `MIGRATION.md`, `PLAGIARISM.md`, `WRITING-STANDARDS.md`.
  `MIGRATION.md` also says to move the file. Commit.

**Then `actions.json`,** to `config.ACTIONS_PATH = STYLE_DIR / "actions.json"`,
with `config.OLD_ACTIONS_PATH = CONTENT_DIR / "actions.json"`. The old one is
read, with the same two notes, when the new place has none. Unlike the
exceptions, the program writes this file, so the first save or delete writes
the whole list to the new place, under its lock, and then deletes the old file.
A failure to delete it is a note. The lock moves to `STYLE_DIR` with it.

- [ ] Write the failing tests in `test_actions.py`: the old alone is listed, with
  one note; a save after that keeps every old action, writes the new place and
  leaves no old file; so does a delete; both present, the new one is read and the
  old one is left alone; a damaged old file refuses a save and is not deleted.
- [ ] Run: `pytest tests/core/draft/test_actions.py -q`. Expected: the new ones
  fail. Implement. Add the old path to `tests/conftest.py`. Name the new place in
  `CLI.md`, `MIGRATION.md`, `SECURITY.md`, `cli/draft/actions.py` and the module's
  own docstring. Run it again with `tests/webapp/test_actions_routes.py` and
  `tests/feature-parity/test_parity_actions.py`: pass. Commit.

### Task 10: Move the style notes to `content/style/citekeys/`

The folder is renamed; the command stays `draft style-notes`, and the file stays
`<citekey>.md`.

**Produces:** `config.STYLE_NOTES_DIR = STYLE_DIR / "citekeys"` and
`config.OLD_STYLE_NOTES_DIR = CONTENT_DIR / "style-notes"`. `note_path(citekey)`
is always the new place.

- `read` takes a paper's note from the new folder, else from the old one, with
  one note a process: `[note] content/style-notes/ is read, but its place is now
  content/style/citekeys/. Move its files there.`
- `write` writes the new place, then deletes that paper's old note. A failure to
  delete it is a note. The other old notes are left as they are.
- A note in both places: the new one is read.

- [ ] Write the failing tests in `test_style_notes.py`: a note in the old
  folder is shown, `fresh` or `stale` as before, with one note over two papers;
  a write goes to the new folder and removes only that paper's old one; a
  refused write removes nothing; with both, the new one is read; an unsafe
  citekey is refused for both folders. In `test_dossier_style.py`: `dossier
  style --check` reports a note in the old folder as fresh, not missing.
- [ ] Run: `pytest tests/core/draft/test_style_notes.py
  tests/core/draft/test_dossier_style.py -q`. Expected: the new ones fail.
  Implement. Add both folders to `tests/conftest.py`. Run again with
  `tests/webapp/test_webapp_style_routes.py` and `tests/feature-parity`: pass.
- [ ] The comment `dossier/_style.py` writes into a new `style.md` names the new
  folder; a test shows a `style.md` with the old comment still parses. The
  webapp's confirmation for a note watches both of its places.
- [ ] Name the new folder where `git grep "content/style-notes"` finds the old
  one outside `plans/`, and in `MIGRATION.md` say to move the files. Commit.

### Task 11: Documentation and release

- [ ] Docs: `CLI.md` (the verb; `style-fixed.md` and the not-shown line under
  `draft style`), `DOSSIER.md` (the `by` column and the new file),
  `WRITING-STANDARDS.md` §9 (dismissed, declared, or preferred: which to use),
  `HOUSE-STYLE.md`, `MIGRATION.md`'s table, `CARRY-TEXT.md` (not carried),
  `APPROVAL-MODEL.md`'s rows, `SECURITY.md`, `FEATURES.md`,
  `docs/web/DRAFT-ITERATION.md`, `INSPIRATION.md`'s credit to Chakrabarty et al.
  §7.3, and `FEATURE-ROADMAP.md`: CW-7 leaves the table, and the suggested order
  names CW-8, then CW-9.
- [ ] Copy the wireframes and their sources to `issue-assets/webapp-layout`, with
  a README, as #1484's were. Ask the owner before pushing.
- [ ] Set the design's status to built and bump the version to the next free
  MINOR in every file `scripts/check_version_bump.py` checks.
- [ ] Copy `config.toml.example` to `config.toml` in the worktree, then run `bash
  scripts/check_local.sh`. Expected: it ends without a failure.
- [ ] By hand, on a copy of the sample project: each line of the design's
  "Success", in the webapp and in the CLI.
- [ ] Commit, then ask the owner before opening the PR.
