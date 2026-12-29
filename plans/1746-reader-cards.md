# #1746 Reader cards and the read-through Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Keep, copy, write and edit reader cards; have a separate agent read a
draft as the reader on a card; and show its findings as a review report, in the
cards panel, in Review › Checks and in the agenda, from the CLI and the webapp.

**Architecture:** A new `core/profile/` holds the card file and imports no other
layer. `reader` becomes the thirteenth review aid: an agent hands over
`reader.json`, as `feedback.json` is handed over, and `review reader` checks,
files and serves it. The agenda reads the filed report and owns every dismissal.
The webapp gains a place, Profiles, and an eighth `CardType`.

**Tech Stack:** Python 3.12+ (core, CLI, FastAPI), Vue 3, Pinia, CodeMirror,
vitest, JSON Schema to generated TypeScript.

**Spec:** `plans/1746-reader-cards-design.md` (read it first). Mockups:
<https://claude.ai/artifact/1cbyUwpXcMrg5EbusWB6LY>. Patterns to follow: #1483
(`plans/1483-section-feedback.md`) for the hand-over, #1528
(`plans/1528-verbatim-cards.md`) for a card type, #1489 for a small store.

## Global Constraints

- Branch `1746-reader-cards` from the latest `main`; one PR, closes #1746;
  MINOR, the next free number (9.59.0 today). No release without the owner's
  word.
- No new dependency. No model is called from `chitragupta/core/`.
- 100 % line and branch coverage, Python and frontend. At most 25 statements a
  function and 250 code lines a module.
- No docstrings or comments in tests; in code only binding constraints.
  TypedDict docstrings generate schemas: run `python -m scripts.gen_schemas`
  after a type or parser change.
- Fixtures use only the sample project's citekeys. Never generate, guess or
  rewrite one. No new gate.
- Initial JS stays under 170,000 bytes (`npm run size`): Profiles is a lazy
  route.
- "Webapp", never "workbench". No issue numbers in skills, docs or code. No AI
  co-author trailers.
- `cp config.toml.example config.toml` in the worktree before pytest.
- After each task, post a short status and go on.

## Review Focus

1. **A card file saved on Windows, with CRLF ends or a BOM.** Expected: it reads
   as the same card, and Save keeps its line ends. Task 1.
2. **A term that is part of another**, such as "state" on the card and "state
   machine" in a finding. Expected: only the whole term settles. Task 5.
3. **The same sentence twice in a chapter**, as in a Summary. Expected: the
   finding is dropped with a reason that says to quote more; none lands on the
   wrong copy. Task 4.
4. **A card deleted or broken after its report was filed.** Expected: the report
   still opens, says the card is gone or unreadable, and settles nothing. Task
   5.
5. **Two agents, or an agent and a click, at one report at once.** Expected: one
   write after the other, neither card's part lost. Task 5.

## File map

| File | Holds |
| --- | --- |
| `core/profile/_card.py` (new) | the card: parse, problems, write back, basis |
| `core/profile/cards.py` (new) | samples and the author's cards, and the builders |
| `chitragupta/profile.py`, `cli/profile/` (new) | the command group |
| `assets/profiles/readers/cards/*.md` (new) | the six samples |
| `core/review/_taught.py` (new) | terms earlier chapters taught |
| `core/review/_reader_places.py`, `_reader_checks.py` (new) | a finding's place, id and checks |
| `core/review/_reader_report.py`, `reader.py` (new) | the parts, staleness, rendering; the builder |
| `cli/review/reader.py` (new) | the aid's parser and text |
| `core/review/agenda/*`, `_result_*.py` | two classes; the Checks sentence and rows |
| `webapp/_routes/profile_cards.py` (new), `review_reads.py`, `review_writes.py` | the routes |
| `.claude/skills/reader-card-writer/`, `reader-read-through/` (new) | the skills, and their Codex and OpenCode copies |
| `frontend/src/profiles/`, `screens/ProfilesScreen.vue` (new) | the place, the list, the editor |
| `frontend/src/cards/reader/`, `readerType.ts` (new) | the card type and Read as… |

`core/`, `cli/`, `webapp/` are under `chitragupta/`.

---

### Task 1: The card file, and the six samples

**Files:** Create `core/profile/__init__.py`, `core/profile/_card.py`,
`assets/profiles/readers/cards/{ece,me,cs,ece-me,ece-cs,ece-me-cs}.md`. Modify
`docs/communication-model/reader/README.md`, `tests/test_layer_imports.py`.
Delete `docs/communication-model/reader/cards/`. Test
`tests/core/profile/test_card.py`, `tests/core/profile/test_sample_cards.py`.

**Interfaces, produces:**

```python
class Problem(NamedTuple): line: int; text: str
class Term(NamedTuple): term: str; group: str | None; line: int
class Card(NamedTuple):
    title: str; reader: str
    free: tuple[Term, ...]; remind: tuple[Term, ...]; explain: tuple[Term, ...]
    meanings: tuple[str, ...]; start: tuple[str, ...]; beliefs: tuple[str, ...]
    chapters: str                      # "By chapter", as written
class Basis(TypedDict): text: str; free: list[str]; remind: list[str]; explain: list[str]

def term_key(term: str) -> str         # casefold, white space folded; nothing dropped
def parse(text: str) -> tuple[Card, list[Problem]]   # never raises
def with_known(text: str, term: str) -> str          # moves or adds it to Use freely
def basis(card: Card) -> Basis         # `text`: a digest of all but the three lists
def changed(was: Basis, now: Basis) -> bool
```

`HEADINGS`, in this order: `Reader`, `Use freely`, `Remind in one clause`,
`Explain at first use`, `Say which meaning is intended`, `Start from`, `Wrong
beliefs`, `By chapter`. `core/profile/` may import only `core/` leaf modules;
pin that in `tests/test_layer_imports.py`, as the corpus layer's rule is pinned.

- [ ] **Step 1: Failing tests** (`CARD` is the design's example):

```python
def test_a_card_reads_whole():
    card, problems = parse(CARD)
    assert problems == [] and card.title == "ECE + ME"
    assert [t.term for t in card.free] == ["calculus", "Bayes' theorem"]
    assert card.explain[1] == Term("broker", "software", 18)

@pytest.mark.parametrize(("text", "said"), [
    (CARD.replace("## Reader", "## Readers"), "`Readers` is not a heading of a card"),
    (CARD.replace("- time constant", "- broker"), "`broker` is also under Explain at first use"),
    (CARD.replace("- API", "API"), "not a bullet"),
    (CARD.replace("# ECE + ME", ""), "a card starts with its title"),
])
def test_each_fault_is_named_with_its_line(text, said):
    found = parse(text)[1]
    assert any(said in p.text and p.line > 0 for p in found)

def test_reader_and_one_list_are_required()        # two problems for "# T\n"
def test_crlf_and_a_bom_read_as_the_same_card()    # parse(BOM + CARD with \r\n) == parse(CARD)

def test_a_known_term_moves_and_nothing_else_changes():
    after = with_known(CARD, "Broker")
    assert "- broker\n" in after.split("## Remind")[0]
    assert "broker" not in after.split("## Explain")[1]
    assert after.replace("- broker\n", "") == CARD.replace("- broker\n", "")

def test_a_term_on_no_list_is_added_and_line_ends_are_kept()

def test_only_a_new_free_term_is_no_change():
    was = basis(parse(CARD)[0])
    assert not changed(was, basis(parse(with_known(CARD, "broker"))[0]))
    assert not changed(was, basis(parse(with_known(CARD, "queue"))[0]))
    assert changed(was, basis(parse(CARD.replace("- calculus\n", ""))[0]))
    assert changed(was, basis(parse(CARD.replace("- API\n", "- API\n- cache\n"))[0]))
```

- [ ] **Step 2:** `.venv-full/bin/python -m pytest tests/core/profile` fails: no
  module.
- [ ] **Step 3: Implement** `_card.py`.
- [ ] **Step 4: Convert the samples by hand.** One term a bullet; the area words
  (`software:`) become `###`; `# CHAPTERS` goes under `By chapter`; `START FROM`
  under `Start from`; `# TASK` and "Report a term only if…" leave for Task 8.
  `test_sample_cards.py` holds, for each sample, `parse(...)[1] == []` and a
  table of its old terms, copied from the deleted pages, each found in one list.
- [ ] **Step 5:** Point the reader README at the new files; run `pytest
  tests/core/profile tests/test_layer_imports.py` and the docs link tests: pass.
- [ ] **Step 6: Commit** `Read and write a reader card, and ship six samples
  (#1746)`.

### Task 2: `chitragupta profile card`

**Files:** Create `core/profile/cards.py`, `chitragupta/profile.py`,
`cli/profile/__init__.py`, `cli/profile/card.py`. Modify `core/config.py`,
`cli/main.py` (`LAYERS`), `cli/command_help.py`, `core/policy/rows.py`,
`tests/test_packaging_command_table.py`, `docs/CLI.md`. Test
`tests/core/profile/test_cards.py`, `tests/cli/profile/test_card.py`.

**Interfaces:** consumes Task 1. Produces:

```python
# config.py
READER_CARDS_DIR = CONTENT_DIR / "profiles" / "readers" / "cards"
SAMPLE_CARDS_DIR = shipped("assets", "profiles", "readers", "cards")

NAME = re.compile(r"[a-z0-9]+(?:-[a-z0-9]+)*"); MAX_NAME = 40
class Held(NamedTuple): name: str; sample: bool; path: Path; text: str
def held(name: str) -> Held                # NotFound; the author's before a sample
def usable(name: str) -> tuple[Held, Card] # UsageRefused naming the problems

class CardRow(TypedDict):
    name: str; title: str; reader: str; sample: bool
    hides_sample: bool; problems: int
def build_card_list() -> CardListPayload                    # cards: list[CardRow]
def build_card_show(name: str) -> CardShowPayload           # row, text, path, expect
def build_card_check(name: str) -> CardCheckPayload         # problems
def build_card_copy(name: str, new_name: str) -> CardWritten
def build_card_knows(name: str, terms: Sequence[str]) -> CardWritten
def build_card_delete(name: str) -> CardWritten
def save(name: str, text: str, expect: str | None) -> CardWritten  # the webapp's; None creates
```

Rows 166 to 171, renumbered if `main` took them: `profile card list`, `show`,
`check` tier 1 `**_RD`; `copy`, `knows`, `delete` tier 4 `**_HUMAN`. The CLI
verb is `profile`, its one leaf group `card`. `check` exits 1 when there are
problems. Writes are atomic and refuse a symlink or a path outside `content/`.

- [ ] **Step 1: Failing tests:**

```python
def test_a_copy_needs_a_new_name(cards):
    for taken in ("ece-me", "ece"):                 # itself, and another sample
        with pytest.raises(Conflict, match="is already the name of a card"):
            build_card_copy("ece-me", taken)
    assert build_card_copy("ece-me", "my-ece-me")["name"] == "my-ece-me"

@pytest.mark.parametrize("bad", ["", "Mine", "a b", "../x", "a--b", "x" * 41])
def test_a_name_is_letters_digits_and_hyphens(bad)          # UsageRefused

def test_a_sample_is_never_written(cards):
    for write in (lambda: build_card_knows("ece", ["broker"]),
                  lambda: build_card_delete("ece"),
                  lambda: save("ece", CARD, None)):
        with pytest.raises(UsageRefused, match="copy it first"): write()

def test_the_authors_card_hides_a_sample_of_its_name(cards) # hides_sample is True
def test_a_save_over_a_changed_file_is_refused(cards)       # Conflict; file unchanged
def test_a_save_with_problems_is_refused_and_names_them(cards)
def test_no_cards_folder_lists_the_six_samples(cards)
```

  In `test_card.py`: exit codes, `--json`, and `knows ece-me broker "message
  queue"` taking two terms.

- [ ] **Step 2:** Run them: fail.
- [ ] **Step 3: Implement**, then fix each census the suite names (command
  order, help imports, policy leaves, JSON refusals, write census, schema).
- [ ] **Step 4:** `pytest tests/core/profile tests/cli tests/core/policy
  tests/test_packaging_command_table.py` passes. The parity census stays red
  until Task 7: say so in the commit body.
- [ ] **Step 5: Commit** `Add chitragupta profile card: list, show, check, copy,
  knows, delete (#1746)`.

### Task 3: What earlier chapters taught

**Files:** Create `core/review/_taught.py`. Test
`tests/core/review/test_taught.py`.

**Interfaces, produces:**

```python
class TaughtTerm(TypedDict): term: str; definition: str; unit: str; title: str
class Taught(TypedDict):
    terms: list[TaughtTerm]
    no_glossary: list[str]        # titles of earlier units with none
    drafts: list[str]             # the earlier units' drafts, for the reader to search
    book: str | None              # None: in no book
def taught(draft: Path) -> Taught
def fingerprints(found: Taught) -> dict[str, str]   # registry term_key -> digest of unit and definition
def moved(was: dict[str, str], now: dict[str, str]) -> bool   # one gone or changed; new ones do not count
```

The book is the draft's own folder when its `spec.md` exists and lists the
draft; order is `unit.acceptance_units`, and units after the draft are left out.
Glossary rows come from `_glossary.glossary_entries`, keyed by
`registry._terms.term_key`. A term two earlier units define is kept twice.
Generated pages and units with no file are passed over. A spec that does not
parse means `book=None` with a note, never a refusal.

- [ ] **Step 1: Failing tests**, on a three-chapter book with an appendix:
  `test_chapter_three_is_taught_what_one_and_two_define`,
  `test_the_first_chapter_and_a_draft_in_no_book_are_taught_nothing`,
  `test_a_later_chapter_and_the_appendix_teach_nothing`,
  `test_an_unaccepted_chapter_teaches`,
  `test_a_chapter_with_no_glossary_is_named`, `test_a_broken_outline_is_a_note`,
  and:

```python
def test_only_a_lost_or_changed_term_counts_as_moved():
    was = {"rest api": "a", "dose": "b"}
    assert not moved(was, {**was, "cap": "c"})
    assert moved(was, {"dose": "b"}) and moved(was, {**was, "dose": "x"})
```

- [ ] **Steps 2 to 4:** run red, implement, run green.
- [ ] **Step 5: Commit** `Collect the terms a book's earlier chapters taught
  (#1746)`.

### Task 4: A finding's place, id and checks

**Files:** Create `core/review/_reader_places.py`,
`core/review/_reader_checks.py`. Test `tests/core/review/test_reader_places.py`,
`test_reader_checks.py`.

**Interfaces:** consumes `quotes.find`, `_claim_span.span_at`,
`_feedback_checks.named`, `_ids.finding_id`, `authorship._units.units`,
`sentences.spans`. Produces:

```python
def place_of(text: str, start: int, end: int, *, latex: bool) -> tuple[int, int]
Kind = Literal["wording", "correction"]
class ReaderFinding(TypedDict):
    id: str; kind: Kind; card: str; section: str | None
    line: int; span: ClaimSpan
    place: str; quote: str        # as the draft spells them
    term: str | None
    rule: str | None              # the card line it breaks; None for a correction
    why: str; fix: str
class GlossaryLine(TypedDict):
    term: str; definition: str; unit: str; title: str; sentence: str
def finding_id(kind, card, section, place, term, quote) -> str
def checked(said: Mapping, at: Place) -> ReaderFinding      # raises LeftOut with the reason
def same(a: ReaderFinding, b: ReaderFinding) -> bool
def carried(new: list[ReaderFinding], earlier: list[ReaderFinding]) -> list[ReaderFinding]
def glossary_line(said: Mapping, earlier: Taught) -> GlossaryLine   # raises LeftOut
```

`place_of`: the row in a table, the line in a code block, the whole of an
equation, caption or heading, else every sentence the quote touches.
`finding_id` hashes `"reader"`, the class (`reader-wording`,
`reader-correction`), the section, the card for wording and `""` for a
correction, the folded place, and the term's key or the folded quote. `same`:
one kind, one folded place, one card for wording, and the same term key, or with
no term overlapping quotes. `carried` gives a new finding the id of the earlier
one it is `same` as.

- [ ] **Step 1: Failing tests:**

```python
@pytest.mark.parametrize(("quote", "place"), [
    ("a message broker", "A cold-path report should not be reading a message broker."),
    ("926 bit/s", "| 10 MB a day | 926 bit/s |"),
    ("poll(sensor)", "    value = poll(sensor)"),
    ("T_s", "$$T_s = 1 / f_s$$"),
    ("first. Second", "The first. Second one."),
])
def test_the_place_of_a_quote(quote, place)                 # Markdown; five more in LaTeX

def test_a_quote_found_twice_is_left_out_and_told_to_quote_more()
def test_a_finding_naming_a_citekey_not_in_the_ledger_is_left_out()
def test_a_wording_finding_may_have_no_term_and_a_correction_has_no_rule()
def test_a_correction_has_one_id_under_every_card()         # and a wording finding has not

def test_a_reworded_rerun_keeps_the_earlier_id():
    before = finding(term=None, quote="four thousand times smaller")
    after = finding(term=None, quote="thousand times smaller", why="other words")
    assert carried([after], [before])[0]["id"] == before["id"]

def test_a_second_error_in_one_row_has_its_own_id()         # quotes that do not overlap
def test_a_glossary_line_needs_its_sentence_once_and_the_term_missing()
```

- [ ] **Steps 2 to 4:** run red, implement, run green.
- [ ] **Step 5: Commit** `Place a reader's findings, and give each an id a
  re-read keeps (#1746)`.

### Task 5: `review reader`, the thirteenth aid

**Files:** Create `core/review/_reader_report.py`, `core/review/reader.py`,
`cli/review/reader.py`. Modify `core/review/__init__.py` (`AIDS["reader"] =
"Reader read-through"`), `_aids.py`, `_report_files.py` (`KINDS`),
`cli/review/_registry.py`, `cli/review/__init__.py` and `command_help.py`
("thirteen"), `core/policy/rows.py`, `core/policy/draft_paths.py`
(`FILE_TOOL_DOSSIER`), `core/draft/dossier_files.py` (`READER_JSON =
"reader.json"`), `core/draft/dossier/_archive.py` (leave it out, as
`FEEDBACK_JSON`). Test `tests/core/review/test_reader.py`,
`test_reader_report.py`, `tests/cli/review/test_reader.py`.

**Interfaces:** consumes Tasks 1 to 4. Produces:

```python
MAX_WORDING = 20; MAX_CORRECTIONS = 200; MAX_FILE = 400_000
class Part(TypedDict):
    card: str; section: str | None; alone: bool
    draft: str                    # the draft's fingerprint when read
    basis: Basis; taught: dict[str, str]
class ReaderState(TypedDict):     # worked out on every read, never filed
    card: str; stale: bool; why: str | None    # "draft", "card", "earlier chapters", "card gone"
    read: str | None              # the oldest part's time
class ReaderReport(AidEnvelope):
    parts: list[Part]; findings: list[ReaderFinding]; glossary: list[GlossaryLine]
class ReaderPayload(ReaderReport, results.Noted):
    states: list[ReaderState]
    settled: dict[str, str]       # finding id -> "known" | "dismissed"
    gone: list[str]               # ids whose place is not in the draft
    dropped: list[str]; written: dict[str, str]
class BriefPayload(Envelope, results.Noted): card: str; text: str; taught: Taught

def build_reader(draft, *, card: str | None = None, alone: bool = False,
                 move_to: str | None = None, formats=review.FORMATS) -> ReaderPayload
def build_reader_brief(draft, *, card: str, alone: bool = False) -> BriefPayload
def open_findings(draft: Path, report: Mapping) -> list[ReaderFinding]   # for the agenda
```

Hand-over, `reader.json`: `{"section", "line"?, "findings": [...], "glossary":
[...]}`; a finding holds `kind`, `quote`, `why`, `fix`, and `term` and `rule`
where it has them. Taken only when `--card` is given, the file exists and
`guard.files()` is true; deleted whatever follows.

Merge, under `_file_lock` on the report: a whole read replaces its card's parts
and findings; a section's read replaces that section's. A dismissed finding of
the replaced part stays while its place exists. Read times go in
`<stem>.reader.run.json` (as `_verbatim_run.py`), so the report holds no date.

Rows: 172, `review reader`, tier 2 `**_UNFILED`; 173, the same with
`_when(move_to=True)`, `flags=("--move-to",)`, tier 4 `**_HUMAN`.
`verbs("review")["reader"]`: "can the reader on a card follow this draft?"

- [ ] **Step 1: Failing tests:**

```python
def test_a_hand_over_is_checked_filed_and_deleted(read):
    found = read([WORDING, CORRECTION])
    assert [f["kind"] for f in found["findings"]] == ["wording", "correction"]
    assert not handoff.exists() and report_json.is_file()

def test_a_malformed_hand_over_is_deleted_and_leaves_the_report()
def test_the_first_twenty_wording_findings_are_kept_and_the_rest_said()
def test_a_second_card_adds_a_part_and_keeps_the_first()
def test_a_section_read_replaces_only_that_section()
def test_no_hand_over_prints_the_filed_report_and_writes_nothing()
def test_no_report_and_no_hand_over_is_not_found()

def test_known_settles_the_whole_term_only(read):
    read([wording(term="state machine")]); build_card_knows("mine", ["state"])
    assert build_reader(DRAFT)["settled"] == {}
    build_card_knows("mine", ["State Machine"])
    assert list(build_reader(DRAFT)["settled"].values()) == ["known"]
    assert build_reader(DRAFT)["states"][0]["stale"] is False

@pytest.mark.parametrize("change", ["draft", "card", "earlier chapters"])
def test_each_change_makes_the_part_stale_and_says_why(change)
def test_reading_one_section_again_leaves_the_others_stale()
def test_a_deleted_card_leaves_a_report_that_says_so()      # why == "card gone", settled == {}
def test_a_finding_whose_place_is_gone_is_listed_gone()
def test_a_dismissed_finding_survives_a_read_that_misses_it()
def test_moving_gives_the_findings_and_dismissals_to_the_copy()  # wording ids are the copy's; the accepted record follows
def test_two_writers_keep_both_parts()                       # two threads, two cards
def test_the_report_holds_no_date_and_the_run_file_does()
def test_the_brief_holds_the_card_and_what_was_taught()      # and nothing taught with alone=True
def test_a_glossary_line_goes_once_the_glossary_has_the_term()
```

  CLI: the text gives the counts for each card, what was dropped, the glossary
  lines and the report's path, in under 12,000 characters with 200 corrections.

- [ ] **Steps 2 and 3:** run red, implement.
- [ ] **Step 4:** `pytest tests/core/review tests/cli tests/core/policy
  tests/core/draft/dossier*` passes but for Task 6's agenda census.
- [ ] **Step 5: Commit** `Add review reader, which files what a reader found
  (#1746)`.

### Task 6: The agenda and the Checks results

**Files:** Modify `core/review/agenda/_payload.py`, `_items_findings.py`,
`_items.py`, `_accept.py`, `_recheck.py`, `_refresh.py`, `_sources.py`,
`core/review/results_view.py` (`CHECKS`, `SLOW`), `_result_findings.py`,
`_result_words.py`, `.claude/skills/agenda-reviser/SKILL.md` and its copies.
Test the matching files under `tests/core/review/`.

**Produces:** `AgendaClass` gains `"reader-correction"` after `"prose"` and
`"reader-wording"` last, both in `ACCEPTABLE`; `ReaderDetail(TypedDict): cards:
list[str]; term: str | None; why: str; fix: str`.

- An item's id **is** the finding's id; `unattended=False` always; summary is
  the term or the quote, then the reason, cut to 80 characters.
- Items come from `reader.open_findings`: neither gone nor settled by the card.
  Dismissed ones reach `_accept.partition` as any item does. One correction
  under two cards is one item naming both.
- `_refresh` never runs `reader` and leaves its `refreshed` as `None`.
  `_recheck.uncompared` returns both classes with "reader findings not compared:
  a read-through needs an agent", whenever a reader report is on file on either
  side.

- [ ] **Step 1: Failing tests:**
  `test_a_correction_outranks_an_unsupported_claim_and_wording_is_last`,
  `test_no_reader_item_is_ever_unattended`,
  `test_accepting_an_item_settles_its_card_and_unaccepting_opens_it` (through
  `build_reader(...)["settled"]`),
  `test_one_correction_found_by_two_readers_is_one_item`,
  `test_a_known_term_is_no_item`,
  `test_a_recheck_leaves_the_reader_out_and_names_no_failed_aid` (`not_refreshed
  == []`, `objective_delta` as without the report),
  `test_a_draft_never_read_says_not_run`, and for results: "ECE + ME: 14
  wording, 6 corrections" and `CheckFinding` rows whose `note` is `why`.

- [ ] **Steps 2 and 3:** run red, implement. One row in `agenda-reviser` names
  the two classes among those it never touches; stay under its size cap.
- [ ] **Step 4:** `pytest tests/core/review tests/cli/review tests/test_skill*`
  passes.
- [ ] **Step 5: Commit** `Put a reader's findings on the agenda and among the
  checks (#1746)`.

### Task 7: Webapp routes

**Files:** Create `webapp/_routes/profile_cards.py`. Modify the app's route
list, `_routes/read_views.py`, `review_reads.py`, `review_writes.py`,
`write_views.py`, `tests/feature-parity/_parity_cases_read.py`,
`_parity_cases_write.py`, `_parity_exclusions.py`. Test
`tests/webapp/test_profile_cards_routes.py`, `test_webapp_reader.py`.

**Produces:**

| Route | Serves |
| --- | --- |
| `GET /api/profile/card/list`, `/show?name=`, `/check?name=` | rows 166 to 168 |
| `POST /api/profile/card/copy` `{name, new_name}`, `/knows` `{name, terms}`, `/delete` `{name}` | rows 169 to 171 |
| `POST /api/profile/card/save` `{name, text, expect}` | `WEBAPP_ONLY`, kind `EDITOR` |
| `POST /api/profile/card/problems` `{text}` | `WEBAPP_ONLY`, kind `SUPPORT`: the parsed card and its problems, for text not saved yet |
| `GET /api/review/reader?draft=`, `/brief?draft=&card=&alone=` | row 172 |
| `POST /api/review/reader/move` `{draft, card, move_to}` | row 173 |

- [ ] **Step 1: Failing tests:** each route's answer equals the builder's
  payload; the 409 and 400 bodies of Task 2; `GET /api/review/reader` never
  takes a waiting `reader.json`; a name with `/`, `..` or a NUL is refused; a
  held draft refuses `move` as other draft writes do; the parity cases.
- [ ] **Steps 2 and 3:** run red, implement.
- [ ] **Step 4:** `pytest tests/webapp tests/feature-parity` passes, the census
  included.
- [ ] **Step 5: Commit** `Serve reader cards and the reader report to the webapp
  (#1746)`.

### Task 8: The two skills

**Files:** Create `.claude/skills/reader-card-writer/SKILL.md`,
`.claude/skills/reader-read-through/SKILL.md` and the copies the repo keeps for
Codex and OpenCode (as `section-feedback`'s). Modify `tests/test_skill_size.py`
(4,000 bytes each) and the skill lists that name `section-feedback`. Test
`tests/test_skill_reader.py`.

`reader-read-through`, in order:

1. Settle the draft, the card and the part; `profile card list` if none is
   named.
2. **Start one fresh subagent** and give it only: the draft's path, its
   `scope.md`, the card's name, the part, `--alone` or not, and step 3. Nothing
   the conversation knows of the draft. If the harness cannot start one, say so,
   ask for a new conversation for the reading, and stop.
3. The subagent: runs `review reader <draft> --card <name> --brief`; reads the
   draft as that reader; before reporting a term, looks for it in the taught
   terms, in the same sense, then in the earlier chapters listed; writes the two
   lists, worst first (the task text moved from the sample cards: recompute
   every worked number, compare lists, counts and cross-references, prefer
   adding a clause to removing one, the draft's main reader stays the one in
   `scope.md`); writes `reader.json`; runs `review reader <draft> --card
   <name>`; mends and repeats once if all was dropped.
4. Report the counts, what was dropped and the glossary lines. Change no text.
   "Fix 2" goes to `draft-reviser`, word for word.

`reader-card-writer`: ask who the reader is if not told; start from the nearest
sample or the card named; write `content/profiles/readers/cards/<name>.md`, one
term a bullet, in the headings of `profile card show ece-me`; run `profile card
check` until clean; keep every line the author wrote unless told otherwise;
never write a citekey.

- [ ] **Step 1: Failing tests** in `test_skill_reader.py`: both name only
  commands that exist; the read-through says "fresh subagent", names what it is
  given, and says to stop where none can start; its JSON example passes
  `_reader_checks`; neither holds a citekey nor an issue number.
- [ ] **Step 2: Write both**; run the skill tests: pass.
- [ ] **Step 3: Try it for real**, on a copy of the sample project and never on
  `/workspace`: read one draft with `ece-me` under Claude Code, and under Codex
  and OpenCode where installed. Note for each whether a subagent started, the
  counts, and what was dropped. Mend the skill for what fails.
- [ ] **Step 4: Commit** `Add the skills that write a reader card and read a
  draft with one (#1746)`.

### Task 9: The Profiles screen and the card editor

**Files:** Create `frontend/src/screens/ProfilesScreen.vue`,
`frontend/src/profiles/{views.ts,CardList.vue,CopyCard.vue,NewCard.vue,CardEditor.vue,SectionsEdit.vue,TermChips.vue,cardText.ts}`,
`frontend/src/api/profile.ts`, `frontend/src/stores/profile.ts`. Modify
`router.ts`, `shell/places.ts`, `shell/screens.ts`, `help/pages.ts`. Test
`frontend/tests/profiles-*.test.ts`.

**Produces:** `Place` gains `"profiles"` between Corpus and Activity; screen
`profiles` with tabs `["profiles", "view", "agent"]`, `second: "view"`, `start:
"view"`, as `corpus`; routes `/profiles` (to `/profiles/readers/cards`),
`/profiles/readers/cards`, `/profiles/readers/cards/:name`. `cardText.ts`:

```ts
export function addTerm(text: string, list: List, term: string): string;
export function removeTerm(text: string, list: List, term: string): string;
export function setSection(text: string, heading: string, body: string): string;
```

Both editors edit one string. Sections draws the card `POST …/problems` returns
for it and writes back through `cardText.ts`, so lines it does not touch stay as
they are. The menu shows **Readers › Cards** only.

- [ ] **Step 1: Failing tests:**
  - the list shows whose each card is, Edit on the author's, Copy to edit on
    samples;
  - Copy disables Create while the name is empty or malformed, shows the
    server's words for one in use, and opens the copy;
  - a term added in Sections shows in Markdown and the reverse, unsaved;
  - `removeTerm(addTerm(t, "free", "x"), "free", "x") === t` for every sample;
  - a text with problems keeps the page in Markdown, lists them with their
    lines, and disables Sections, saying why;
  - Save sends `expect`; on a conflict both texts are offered, as the draft
    editor's MovedChoice does; leaving with unsaved text asks;
  - a sample opens read-only; Delete asks once;
  - New card… and Ask agent to revise… fill the prompt and send nothing;
  - phone width shows the tabs, and controls are at least 44 px high.
- [ ] **Steps 2 and 3:** run red, implement.
- [ ] **Step 4:** `npm run typecheck && npm run lint && npm test && npm run
  build && npm run size` pass.
- [ ] **Step 5: Commit** `Add Profiles, with a list of reader cards and two
  editors (#1746)`.

### Task 10: Reader cards beside a draft, and Read as…

**Files:** Create `frontend/src/cards/readerType.ts`,
`frontend/src/cards/reader/{context.ts,reads.ts,status.ts,ReadAs.vue,ReaderSummary.vue,ReaderQuick.vue,ReaderDetail.vue,ReaderReport.vue,ReaderMessages.vue}`,
`frontend/src/api/reader.ts`. Modify `cards/ReadCards.vue`,
`editor/DraftEditor.vue`, `styles/tokens.css` (`--reader`,
`--reader-foreground`, 4.5:1 in both themes). Test
`frontend/tests/cards-reader*.test.ts`.

**Produces:** `useReaderType(source): CardType<ReaderRow>`, name `"Reader"`,
views edit and read, `tracked`, filters `all` (open ones), `wording`,
`correction`, `settled`; `worst`: correction 2.65, wording 2.2, settled 0.

- The report is read on mount, after a Save, and when an agent's command naming
  `review reader` ends well, a subagent's included.
- **Reader knows this** is shown only with a term. On a sample it opens Copy
  with the note that other drafts' findings stay with the sample, then calls
  `copy`, `move`, `knows` in that order; a failure stops there and says what was
  done.
- **Dismiss** and Undo are the agenda's accept and un-accept, as Uncited's
  Accept.
- **Ask agent to fix** fills the prompt for `draft-reviser` with the line, the
  quote, the reason and the suggested words.
- **Read as…** stands beside Feedback…, off while there are unsaved changes with
  "Save first". Fields: the card (the last one this draft was read with, else
  the first), the part, and "Read it by itself, without the earlier chapters",
  unticked and shown only for a draft in a book.
- With several cards read, the Filters menu picks one, the newest first.
- The Reader report in the Filters menu lists the missing glossary lines, each
  with **Ask agent to add**.

- [ ] **Step 1: Failing tests**, one for each line above, and: a finding whose
  sentence has unsaved edits is dashed with its buttons off; a stale state says
  which of "draft", "card", "earlier chapters" or "card gone"; no report shows
  Read as… and no empty card.
- [ ] **Steps 2 to 4:** run red, implement, all five npm checks pass.
- [ ] **Step 5: Commit** `Show what a reader found beside each sentence
  (#1746)`.

### Task 11: Checks, the agenda page and end-to-end

**Files:** Modify `frontend/src/checks/questions.ts` (group "Can this reader
follow it?"; Run opens Read as… in place of a run), `checks/CheckDetail.vue`,
`checks/CheckList.vue`, `steps/AgendaList.vue`, `workspace/catalogue.ts`. Create
`frontend/e2e/profiles.test.ts`, `frontend/e2e/reader-cards.test.ts`.

- [ ] **Step 1: Failing vitest tests:** Reader is listed with its counts for
  each card; "Run every check" leaves it out and says an agent does it; the
  agenda shows both classes with **Dismiss**, not Accept; one dismissed there is
  settled in the panel.
- [ ] **Step 2: Implement**; vitest passes.
- [ ] **Step 3: e2e:** copy a sample under a new name, add a term, save; read a
  draft through the fake agent's `reader.json`; press Reader knows this and
  Dismiss; find both gone from Review › Report; axe finds nothing serious in
  both themes at 1440 and 375 px.
- [ ] **Step 4:** `npm run e2e` and `npm run e2e:firefox` pass.
- [ ] **Step 5: Commit** `List the reader's findings in Checks and on the agenda
  page (#1746)`.

### Task 12: Docs, sample project, version, PR

**Files:** Create `docs/PROFILES.md`, `docs/web/PROFILES.md`. Modify
`mkdocs.yml`,
`docs/{CLI,CLI-CHEATSHEET,REVIEW,AGENDA,ARCHITECTURE,FEATURES,GLOSSARY,SKILL-STRUCTURE,DOSSIER,FEATURE-ROADMAP}.md`,
`docs/web/{REVIEW,DRAFT-ITERATION,USER-INTERFACE,CHEATSHEET}.md`, the help
bundle, `docs/communication-model/reader/README.md` ("Nothing reads these pages"
is no longer true), `pyproject.toml`, `uv.lock`,
`docs/examples/sample-project/`. No page a skill reads is restyled; `WRITE-A-*`
pages stay as they are.

- [ ] **Step 1:** In the sample project, copy a card, read one draft with an
  agent, and commit the real report. Never write one by hand.
- [ ] **Step 2: Write the docs**: what a card is, writing and editing one,
  reading a draft, what earlier chapters teach, answering a finding, and the
  limits: a finding is a model's judgement, and the glossaries decide what
  counts as taught. "Four layers" stays true; `profile` sits beside them.
- [ ] **Step 3: Prove the design's *Done when* list**, on a copy of the real
  book and never in `/workspace/content`: *REST API* has no finding in Chapters
  3 and 4 and has one with `--alone`. A model decides this, so give the runs and
  their counts in the PR, misses included.
- [ ] **Step 4:** Bump the version; `uv lock --check`; the full suite with
  coverage; `bash scripts/check_local.sh`: all green.
- [ ] **Step 5:** Commit, push, open the PR from the template. Only #1746
  follows a closing word; #1757 to #1760 are named without one. Merge once CI is
  green; release only when the owner says so.

## Order

Tasks 1 and 3 stand alone. 2 needs 1; 4 needs 3; 5 needs 1 to 4; 6 needs 5; 7
needs 2 and 6; 8 needs 5; 9 and 10 need 7; 11 needs 10; 12 is last.
