# #1805 Carry the reader card across a book's chapters

Parts cut from [the plan of #1760](1760-write-with-reader-card.md) on
2027-01-01, kept as written. Not a finished plan: task and row numbers are the
old ones, and #1805 waits for evidence and the owner's word.

## Decisions

1. **Syncing an unsigned outline is refused**, as `spec seed` refuses one: the
   order of the chapters decides what has been explained.
2. **An outline with no `- card:` is refused** by the sync, with what to add.
   Taking a card off a book leaves the chapters' lines for the author.
3. **A chapter the agent holds** makes the webapp refuse the whole sync, as it
   does for seeding. The skipped list is for a chapter with no dossier, one
   that cannot be read, and one saved while the sync ran.
4. **"Out of date" is the dry run**: a chapter is marked when a sync would
   change it. Nothing is stored to answer it.

## Review focus

3. **A definition that holds `<!--`, a line break or starts `draft digest:`.**
   Expected: one bullet, and nothing after it is hidden or read as a baseline.
   Task 2.
4. **A chapter's `scope.md` saved between the preview and the write.** Expected:
   that chapter is skipped and named, and the others are written.

## The section in `scope.md`

  - `explained.HEADING = "Already explained"`
  - `explained.bullet(term: str, definition: str | None) -> str`
  - `explained.bullets_in(text: str) -> list[str]`
  - `explained.with_bullets(text: str, bullets: list[str]) -> str`


- [ ] **Step 2: Write the failing tests** for the section

```python
def test_a_bullet_with_and_without_a_definition():
    assert bullet("digital shadow", "a model updated one way") == (
        "- digital shadow: a model updated one way"
    )
    assert bullet("broker", None) == "- broker"

def test_the_section_stands_after_reader(scope):
    text = with_bullets(scope, ["- broker"])
    assert text.index("## Reader") < text.index("## Already explained") < text.index("## Covers")

def test_it_is_replaced_whole(scope):
    once = with_bullets(scope, ["- broker"])
    assert bullets_in(with_bullets(once, ["- topic"])) == ["- topic"]

def test_no_bullets_take_the_section_off_again(scope):
    assert with_bullets(with_bullets(scope, ["- broker"]), []) == scope

@pytest.mark.parametrize("said", ["a <!-- b", "one\ntwo", "`0123456789ab`"])
def test_a_definition_hides_and_adds_nothing(scope, said):
    text = with_bullets(scope, [bullet("draft digest", said)])
    assert len(bullets_in(text)) == 1
    assert value_in(text, "draft digest") == value_in(scope, "draft digest")
    assert section_text(text, "Glossary") == section_text(scope, "Glossary")

def test_a_scope_without_a_reader_section_gets_it_before_the_first_section(): ...
def test_line_ends_are_kept(): ...
```

- [ ] **Step 4: Implement.** Add `"card": _at_margin("- card:")` to `_READ` and
  `_CHANGED`. Move `_written` and its sign pairs out of `known_words.py` as
  public `written_term`, and use it in `bullet`, so both lists are escaped one
  way. `with_bullets` works on rows found by `section_rows`, and refuses a code
  block left open above it, as `with_word` does.

### Task 4: The book syncs its chapters' readers

**Files:** Move `core/review/_taught.py` to `core/draft/taught.py`, with its
test. Modify `core/draft/spec/_matter.py`, `spec/__init__.py`. Create
`core/draft/book/_sync_readers.py`. Test
`tests/core/draft/test_spec_card.py`, `tests/core/draft/test_sync_readers.py`.

**Interfaces:**

- Consumes: Task 2's `with_card`, `bullet`, `bullets_in`, `with_bullets`;
  `taught.before`, `taught_by`; `known_words.known_words`.
- Produces: `parsed["card"]: str | None`, and

```python
Skipped = Literal["no dossier", "unreadable", "changed meanwhile"]

class SyncedChapter(TypedDict):
    unit: str
    title: str
    draft: str
    card: str | None      # what the chapter names now, before the sync
    added: list[str]      # bullets
    removed: list[str]
    changed: bool
    skipped: Skipped | None

class SyncReadersPayload(Envelope, results.Noted):
    book: str
    dry_run: bool
    card: str
    chapters: list[SyncedChapter]

def build_book_sync_readers(book: str, *, dry_run: bool = False) -> SyncReadersPayload
```

- [ ] **Step 1: Move `_taught.py`** and change its importers. Run
  `pytest tests/core/review tests/test_layer_imports.py -q`. Expected: PASS.
- [ ] **Step 2: Write the failing tests** for the outline's line

```python
def test_the_card_stands_in_the_books_header(): ...
def test_a_card_line_in_a_chapters_brief_is_not_the_books(): ...
def test_naming_a_card_unsigns_the_outline_and_keeps_accepted_chapters(book): ...
```

- [ ] **Step 3: Write the failing tests** for the sync, on a book of three
  chapters where 1 defines *digital shadow* and 2 marks *broker* for `ece-me`

```python
def test_the_first_chapter_gets_the_card_and_no_section(book): ...

def test_a_later_chapter_gets_terms_and_marked_words_in_outline_order(book):
    build_book_sync_readers(book)
    assert bullets_in(scope_of("ch-3")) == [
        "- digital shadow: a model updated one way, from the asset",
        "- broker",
    ]

def test_a_second_sync_changes_nothing(book): ...
def test_a_moved_chapter_teaches_from_its_new_place(book): ...
def test_a_word_taken_off_leaves_every_later_chapter(book): ...
def test_a_term_both_defined_and_marked_stands_once_with_its_definition(book): ...
def test_a_word_known_in_another_sense_is_not_carried(book): ...
def test_a_word_marked_for_another_card_is_not_carried(book): ...
def test_the_authors_reader_text_and_marked_words_are_kept(book): ...
def test_a_dry_run_reports_the_same_rows_and_writes_nothing(book): ...
def test_a_chapter_without_a_dossier_is_skipped_and_the_rest_written(book): ...
def test_a_scope_saved_meanwhile_is_skipped_and_the_rest_written(book, monkeypatch): ...
def test_an_unsigned_outline_is_refused(book): ...
def test_an_outline_without_a_card_is_refused_and_says_what_to_add(book): ...
def test_a_card_that_cannot_be_used_is_refused_before_any_write(book): ...
```

- [ ] **Step 4: Run them.** Expected: FAIL.
- [ ] **Step 5: Implement.** Work out every chapter's new text before the first
  write, and confine every path first, as `seed` does. Terms are compared by
  `term_key`; the first chapter to teach one wins, and a definition wins over a
  bare word. A `Conflict` from `Held.save` becomes `changed meanwhile`.
- [ ] **Step 6: Run** `pytest tests/core/draft -q`. Expected: PASS.
- [ ] **Step 7: Commit** "Sync the reader card and the explained terms across a
  book's chapters".

---

### Task 5: The sync in the CLI and the policy

**Files:** Modify `cli/draft/book.py`, `core/policy/{rows,cards,display}.py`.
Test `tests/cli/draft/test_book_sync_readers_cli.py`,
`tests/core/policy/test_rows.py`.

**Interfaces:** Consumes `build_book_sync_readers`. Produces
`draft book sync-readers <book> [--dry-run] [--json]`, and
`Row(178, "draft book sync-readers", 1, _when(dry_run=True))`,
`Row(179, "draft book sync-readers", 4, **_HUMAN)`.

- [ ] **Step 1: Write the failing test** for the text

```text
Reader card: ece-me
  ch-what        card set
  ch-fidelity    card set, 1 term added
  ch-sync        2 terms added, 1 removed
  ch-cost        skipped: no dossier
Updated 3 of 4 chapters.
```

  A dry run ends `Would update 3 of 4 chapters.`, and one with nothing to do
  `Every chapter is up to date.`

- [ ] **Step 2: Implement**, exit 0 with skipped chapters and 1 on a refusal.
- [ ] **Step 3: Run** `pytest tests/cli tests/core/policy tests/feature-parity -q`.
  Expected: only the parity census fails, for the routes of Task 7.
- [ ] **Step 4: Commit** "Add draft book sync-readers".

## The webapp

- `GET /api/draft/book/sync-readers?book=`, the dry run, row 178.
- `POST /api/draft/book/sync-readers` with `{book}`, row 179, `writes=_chapters`
  as for seeding. Its confirmation lists each chapter's change from a dry run.

  - Chapters: **Update readers** confirms, then lists the chapters updated and
    skipped. A chapter the dry run would change is marked `reader out of date`.
    With no card in the outline the button is disabled and says where to name
    one.
