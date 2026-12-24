# Each Citation Gets Its Own Sentence: Implementation Plan

Status: **merged** as #1582 (9.40.2).

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Provenance, support, the agenda and the Source cards use the
sentence each citation sits in, not the first sentence of the paragraph that
cites the same paper.

**Architecture:** The citation gate reports where each key is in the file. A
new module, `_citing.py`, turns those places into one entry per citekey per
sentence, holding the claim, the span and the places. `claims()` and the
Source cards both read it, so they cannot disagree.

**Tech Stack:** Python 3 (stdlib only in the core), pytest, Vue 3 +
TypeScript, vitest.

**Spec:** [citekey-opens-paper-design.md](citekey-opens-paper-design.md),
Part 1. This is PR 1 of 2.

## Global Constraints

- PATCH bump of `pyproject.toml`; merged, not released.
- Scoring does not change: each paper is still compared with the whole
  sentence.
- One finding and one card per citekey per sentence.
- No citekey is invented: tests use the `sample_*` keys.
- 100 % line and branch coverage; no comments in tests; comments elsewhere
  only for a critical constraint.
- A module holds at most 250 lines of code. `_sources_cards.py` is near it, so
  new code goes in `_citing.py`.
- No text matching in the browser.
- Run tests with `/workspace/.venv-full/bin/python -m pytest`. A new worktree
  needs `cp config.toml.example config.toml` first.

## Review Focus

- A citation after the full stop (`Twins drift. [@key]`): it is its own
  sentence with an empty claim, as today, and nothing crashes. (Task 2)
- Identical sentences citing one key inside one list item: one card, not two
  that share an identity. (Task 2)
- Windows line endings, or a U+2028 inside a line: places and spans still
  count `\n` lines only. (Task 2)
- A report filed by an older version: its corrected cards are re-checked once,
  and the page does not re-check in a loop. (Tasks 3, 4)
- A LaTeX command with keys on two lines: `line` stays the command's line, as
  today. (Task 1)

---

### Task 1: The gate says where each key is

**Files:**

- Modify: `chitragupta/core/draft/citation_gate.py` (`extract_citekeys`)
- Test: `tests/core/draft/test_citation_places.py` (create)

**Interfaces:**

- Produces: `class CitationPlace(NamedTuple): line: int; start: int; end: int;
  citekey: str`
- Produces: `citation_places(text: str, *, latex: bool = False) ->
  list[CitationPlace]`, in `extract_citekeys`' order. `line` is the line
  `extract_citekeys` reports. `text[start:end]` is the key as written: `@key`
  or `-@key` in Markdown, the bare key inside a LaTeX command.

- [ ] **Step 1: Write the failing tests**

```python
OVERVIEW, SYNC = "sample_dt_overview_2024", "sample_dt_sync_2023"

@pytest.mark.parametrize("text, latex, written", [
    (f"A 🙂 [see @{OVERVIEW}, p. 2; -@{SYNC}].", False, [f"@{OVERVIEW}", f"-@{SYNC}"]),
    (f"`code` <!-- c --> As @{OVERVIEW} says.", False, [f"@{OVERVIEW}"]),
    (f"W % c\n\\citep[see][p. 3]{{{OVERVIEW}, {SYNC}}}", True, [OVERVIEW, SYNC]),
    (f"\\cites{{{OVERVIEW}}}{{{SYNC}}}", True, [OVERVIEW, SYNC]),
])
def test_each_place_slices_back_to_the_key_as_written(text, latex, written):
    found = citation_places(text, latex=latex)
    assert [text[each.start : each.end] for each in found] == written

def test_a_wrapped_latex_command_keeps_the_commands_line_and_the_keys_own_offset():
    text = f"One.\n\\citep{{{OVERVIEW},\n  {SYNC}}}"
    first, second = citation_places(text, latex=True)
    assert (first.line, second.line) == (2, 2)
    assert text[second.start : second.end] == SYNC

@pytest.mark.parametrize("draft", sorted(SAMPLE_DRAFTS), ids=lambda path: path.name)
def test_the_places_are_the_citations_the_gate_counts(draft):
    text, latex = draft.read_text(encoding="utf-8"), is_latex(draft)
    assert [(p.line, p.citekey) for p in citation_places(text, latex=latex)] == extract_citekeys(text, latex=latex)
```

`SAMPLE_DRAFTS` is every `.md` and `.tex` under
`docs/examples/sample-project/content/drafts`.

- [ ] **Step 2: Run them and see them fail**

Run: `/workspace/.venv-full/bin/python -m pytest
tests/core/draft/test_citation_places.py -v`
Expected: FAIL, `cannot import name 'citation_places'`

- [ ] **Step 3: Implement `citation_places`, and make `extract_citekeys`
  return `[(p.line, p.citekey) for p in citation_places(...)]`**

Blanking keeps every offset, so offsets in the blanked text are offsets in the
draft. Sort by today's sort key (the command's start for a first LaTeX group),
then by `start`.

- [ ] **Step 4: Run the new tests and the gate's own**

Run: `/workspace/.venv-full/bin/python -m pytest tests/core/draft -k
"citation" -n auto`
Expected: PASS

- [ ] **Step 5: Commit**: `Report where each citekey is in a draft`

### Task 2: One entry per citekey per sentence

**Files:**

- Create: `chitragupta/core/review/_citing.py`
- Modify: `chitragupta/core/review/citation_provenance.py` (`claims`)
- Modify: `chitragupta/core/review/_claim_sentence.py` (delete
  `sentence_around`; rename `_tidy` to `tidy`)
- Test: `tests/core/review/test_citing.py` (create); modify
  `test_citation_provenance.py`

**Interfaces:**

- Consumes: `citation_places` (Task 1), `_blocks.spans`, `_blocks.text_of`,
  `sentences.spans`, `_claim_span.sentence_span`.
- Produces:

```python
@dataclass(frozen=True)
class Citing:
    line: int                          # the first place's line
    citekey: str
    claim: str                         # tidied, as `claims()` quotes it
    span: ClaimSpan                    # the sentence; the whole block when it is not plain prose
    sentence: tuple[int, int]          # (block's first line, sentence index): equal for one sentence's keys
    places: tuple[CitationPlace, ...]

def citing(text: str, *, latex: bool = False) -> list[Citing]: ...
```

- `claims(draft_text, *, latex=False) -> list[tuple[int, str, str]]` keeps its
  shape and is built from `citing`.

- [ ] **Step 1: Write the failing tests**

```python
def _claims(text, latex=False):
    return [(each.line, each.citekey, each.claim) for each in citing(text, latex=latex)]

def test_each_citation_in_a_paragraph_takes_its_own_sentence():
    text = f"Models mirror assets [@{OVERVIEW}].\nShadows only observe [@{OVERVIEW}].\n"
    assert _claims(text) == [(1, OVERVIEW, "Models mirror assets."), (2, OVERVIEW, "Shadows only observe.")]

def test_two_sentences_on_one_line_are_two_entries():
    text = f"Models mirror [@{OVERVIEW}]. Shadows observe [@{OVERVIEW}]."
    assert _claims(text) == [(1, OVERVIEW, "Models mirror."), (1, OVERVIEW, "Shadows observe.")]

def test_one_key_twice_in_a_sentence_is_one_entry_with_two_places():
    [only] = citing(f"Twins mirror assets [@{OVERVIEW}] and states [@{OVERVIEW}].")
    assert len(only.places) == 2

def test_two_keys_in_one_sentence_share_its_sentence_and_claim():
    first, second = citing(f"Twins drift [@{OVERVIEW}; @{SYNC}].")
    assert (first.citekey, second.citekey) == (OVERVIEW, SYNC)
    assert (first.sentence, first.claim, first.span) == (second.sentence, second.claim, second.span)

def test_a_list_items_second_sentence_is_its_own_claim():
    text = f"- Item one [@{OVERVIEW}]. Then two\n  wrapped [@{OVERVIEW}]."
    assert [claim for _, _, claim in _claims(text)] == ["Item one.", "Then two wrapped."]

def test_identical_sentences_in_one_list_item_are_one_entry():
    [only] = citing(f"- Twins drift [@{SYNC}]. Twins drift [@{SYNC}].")
    assert len(only.places) == 2

def test_a_citation_after_the_full_stop_has_an_empty_claim():
    assert _claims(f"Twins drift. [@{SYNC}]") == [(1, SYNC, "")]

@pytest.mark.parametrize("ending", ["\r\n", "\n"])
def test_lines_end_at_a_newline_only(ending):
    text = f"One{chr(0x2028)}two.{ending}{ending}Twins drift [@{SYNC}].{ending}"
    [only] = citing(text)
    assert (only.line, only.span["from_line"], only.span["from_col"]) == (3, 3, 0)

def test_the_sample_survey_gives_each_citation_its_own_sentence():
    text = SURVEY.read_text(encoding="utf-8")
    found = {(line, key): claim for line, key, claim in _claims(text)}
    assert len(found) == 20
    assert found[(14, OVERVIEW)].startswith("The distinction is one of data flow")
```

In `test_citation_provenance.py`, move the two suffixed-sibling cases onto
`cp.claims(text)` and delete
`test_citekey_not_in_any_sentence_falls_back_to_the_paragraph`.

- [ ] **Step 2: Run them and see them fail**

Run: `/workspace/.venv-full/bin/python -m pytest
tests/core/review/test_citing.py -v`
Expected: FAIL, no module `_citing`

- [ ] **Step 3: Implement `citing`**

A place's sentence cannot be found by searching for the key, which is the bug.
Mark the place instead, and see which sentence the mark lands in:

```python
def _sentence_index(raw: list[str], row: int, column: int, mark: str) -> int:
    """`mark` goes inside the key, where neither the block rules nor the sentence splitter look."""
    marked = [*raw]
    marked[row] = marked[row][: column + 1] + mark + marked[row][column + 1 :]
    text = _blocks.text_of(marked)
    return next(i for i, (a, b) in enumerate(sentences.spans(text)) if mark in text[a:b])
```

`mark` is the first character from U+E000 up that the draft does not contain.
Split the draft with `text.split("\n")`, never `splitlines()`. Take the claim
and the span from the **unmarked** block, by that index; pass `sentence_span`
an identity `column`. Merge entries with equal `(citekey, claim, span)`,
keeping the first `line` and every place. Results are ordered by first place.

- [ ] **Step 4: Run the review tests**

Run: `/workspace/.venv-full/bin/python -m pytest tests/core/review -n auto`
Expected: PASS. `span_of` still serves the cards until Task 3.

- [ ] **Step 5: Commit**: `Read each citation's own sentence, not the
  paragraph's first`

### Task 3: One card per citekey per sentence, and an old report counts as stale

**Files:**

- Modify: `chitragupta/core/review/_sources_cards.py`, `sources.py`,
  `citation_provenance.py` (`_line_cards`)
- Modify: `chitragupta/core/review/_claim_span.py` (delete `span_of`, now
  unused)
- Regenerate: `assets/schemas/review/sources.schema.json`,
  `provenance.schema.json`
- Test: `tests/core/review/test_sources.py`, `test_claim_span.py`

**Interfaces:**

- Consumes: `Citing` (Task 2).
- Produces: `SourceCard` gains `key: str`, `f"{id}:{from_line}:{from_col}"`
  from the sentence's span. It is set on every card, an edited one included,
  and is unique in a payload.
- Produces: `cards(draft, claims: list[Citing], provenance, count,
  text=None)`.
- Produces: `report_state(draft, aid, filed_report, ids: set[str] | None =
  None) -> ReportState`: also "stale" when `ids` holds an id the filed
  findings lack.

- [ ] **Step 1: Write the failing tests** in `TestRepeatedCitations`

```python
def test_two_sentences_on_one_line_are_two_cards_with_their_own_passages(self):
    draft = _draft(f"{MIRROR[:-1]} [@{OVERVIEW}]. {WEATHER[:-1]} [@{OVERVIEW}].\n")
    _provenance(draft)
    first, second = sources.build_sources(draft)["cards"]
    assert (first["passage"]["text"], second["passage"]["text"]) == (MATCHED, WEATHER)
    assert first["key"] != second["key"]

def test_identical_sentences_share_an_id_and_not_a_key(self):
    draft = _draft(f"Twins drift [@{SYNC}]. Twins drift [@{SYNC}].\n")
    _provenance(draft)
    first, second = sources.build_sources(draft)["cards"]
    assert first["id"] == second["id"]
    assert first["key"] != second["key"]

def test_a_report_newer_than_the_draft_that_lacks_a_sentence_is_stale(self):
    draft = _draft()
    _provenance(draft)
    path = review.report_path(draft, "provenance", "json")
    filed = json.loads(path.read_text(encoding="utf-8"))
    filed["findings"].pop()
    path.write_text(json.dumps(filed), encoding="utf-8")
    later = draft.stat().st_mtime + 10
    os.utime(path, (later, later))
    assert sources.build_sources(draft)["provenance_report"] == "stale"
    cp.recheck(draft)
    os.utime(path, (later, later))
    assert sources.build_sources(draft)["provenance_report"] == "current"
```

In `test_claim_span.py`, replace each `span_of(lines, line, key)` with the
`span` of the matching `citing(text)` entry and keep every expected value.
Delete `test_a_citation_outside_every_block_gives_its_line` and
`test_a_sentence_holding_no_key_falls_back_to_the_block`: a place always lies
in a block and a sentence now.

- [ ] **Step 2: Run them and see them fail**

Run: `/workspace/.venv-full/bin/python -m pytest
tests/core/review/test_sources.py -v`
Expected: the three new tests FAIL

- [ ] **Step 3: Implement**

`build` takes the span from its `Citing`, and drops the `(line, citekey)`
filter in `cards`. An edited card's `span` stays `None`. `build_sources`
passes `ids` for provenance only.

- [ ] **Step 4: Regenerate the schemas and run**

Run: `/workspace/.venv-full/bin/python -m scripts.gen_schemas &&
/workspace/.venv-full/bin/python -m pytest tests/core/review tests/cli/review
tests/webapp tests/test_schemas_current.py -n auto`
Expected: PASS

- [ ] **Step 5: Commit**: `Give each citing sentence its own Source card`

### Task 4: The webapp keys cards by sentence

**Files:**

- Modify: `frontend/src/cards/sources/shared.ts` (`keyOf`)
- Modify: `frontend/tests/sources-data.ts`, `source-overlay-data.ts` (add
  `key` to each card)
- Test: `frontend/tests/cards-sources.test.ts`, `cards-sources-runs.test.ts`

**Interfaces:**

- Consumes: `SourceCard.key` (Task 3).
- Produces: `keyOf = (card: SourceCard) => card.key`.

- [ ] **Step 1: Write the failing tests**

- `draws two rows for two sentences citing one paper on one line`: two cards
  with the same `id`, `line` and `citekey` but different `key`, `claim` and
  `span`. Expect two `[data-source-card]` rows, and Rephrase on the second
  selects the second sentence.
- `re-checks a stale report once and stops when it stays stale`: `getSources`
  always answers `provenance_report: "stale"`. Expect `recheckSources` called
  once after everything settles.

- [ ] **Step 2: Run and see the first fail**

Run (in `frontend/`): `npm ci && npx vitest run tests/cards-sources.test.ts
tests/cards-sources-runs.test.ts`
Expected: the two-row test FAILS; the re-check test may pass already, and
stays as a guard.

- [ ] **Step 3: Change `keyOf`**

- [ ] **Step 4: Run every front-end check**

Run: `npm run typecheck && npm run lint && npm test && npm run build && npm
run size`
Expected: all pass, 100 % coverage

- [ ] **Step 5: Commit**: `Key the Source cards by sentence`

### Task 5: Samples, docs, version, PR

**Files:**

- Regenerate: `docs/examples/sample-project/content/review/dt-overview/`
  provenance, support and agenda reports for `survey.md` and
  `trust-chapter.tex`
- Modify: `docs/CITATION-PROVENANCE.md`, `docs/REVIEW.md`, `pyproject.toml`,
  `uv.lock`

- [ ] **Step 1: Regenerate the sample reports by running the pipeline**

In `docs/examples/sample-project`, run `python -m chitragupta.corpus sync`,
then each report's own recorded command (its `command` field) for those two
drafts. Never edit a report by hand. Expected: 6 claims change in the survey
and 1 in the trust chapter. If the support model is not installed here, leave
the support reports alone and say so in the PR.

- [ ] **Step 2: Update the docs**

State in `CITATION-PROVENANCE.md` that a finding is one citekey in one
sentence. Search `docs/` for snippets quoting a regenerated report, and update
them.

- [ ] **Step 3: Bump the PATCH version and run everything**

Run: `/workspace/.venv-full/bin/python -m pytest -n auto --cov
--cov-report=term-missing` and `bash scripts/check_local.sh`
Expected: 100 % coverage, all checks pass

- [ ] **Step 4: Commit and open the PR**

The description lists the schema changes, and says that corrected citations
are scored again and that one accepted under the wrong sentence must be
accepted again.
