# LaboredPoint in `draft style`: implementation plan

Status: **stopped after Task 1, not merged.** See the design's status line.

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** `draft style` reports two paragraphs of a section that make one point
with one citation, with a rule-written trim, and an agent can hand in a rewrite
that the core checks and the style card shows.

**Architecture:** `style_paragraphs.py` finds the pairs and joins
`PYTHON_CHECKS`. `style_suggestions.py` checks and stores what an agent hands
in, and `style_check.check` attaches it to the finding's occurrence. The CLI and
the webapp card only draw what the payload carries.

**Tech Stack:** Python 3.12+, argparse CLI, JSON schemas from
`scripts.gen_schemas`, Vue 3 and CodeMirror 6, pytest, vitest, Puppeteer e2e.

**Spec:** `plans/1485-paragraph-findings-design.md`, approved. Read it first;
this plan does not restate its reasons.

## Global constraints

- Read `DEVELOPER-AGENTS.md` and `docs/CODE-STANDARDS.md` before the first edit.
  Comments only for a constraint the code cannot show; none in tests.
- Run `cp config.toml.example config.toml` once, untracked. Run pytest from
  `/workspace/.venv-full/bin/python -m pytest` in this worktree.
- Core never calls a model. `draft style` stays advisory and exits 0.
- Fixtures use only citekeys existing tests use (`smith_simply_2020`,
  `jones_novel_2021`, `sample_dt_sync_2023`). Never text from the owner's
drafts.
- Thresholds: Jaccard at least 0.2; paragraphs of at least 12 words.
- Every commit ends with `Co-Authored-By: Claude Code <noreply@anthropic.com>`.
- One PR, version 9.33.0 or the next free MINOR. No release without the owner.

## Review focus

1. The agent edits the draft and then runs `suggest` in one turn: at the turn's
   end the editor's text is not the file's, so the style run must not mark it.
   (Task 4.)
2. The person is typing a dismissal reason when the turn ends: the box and its
   text stay. (Task 4.)
3. Beside the repeat, a paragraph cites one key for two other claims, and the
   rewrite keeps one citation: refused. (Task 2.)
4. A hard-wrapped `.tex` paragraph: `places` name the line each sentence starts
   on, not the paragraph's first line. (Task 1.)
5. `style-suggestions.json` is unreadable or hand-edited: the findings still
   show, without suggestions. (Task 2.)

---

### Task 1: The finding and its identity

**Files:**

- Create: `chitragupta/core/draft/style_paragraphs.py`,
  `tests/core/draft/test_style_paragraphs.py`
- Modify: `chitragupta/core/draft/style_occurrences.py` (`Occurrence`, `group`,
  `_start`), `chitragupta/core/draft/style_rules.py` (`PYTHON_CHECKS`)
- Modify: `tests/core/draft/test_style_occurrences.py`
- Generated: `assets/schemas/draft/style.schema.json`

**Interfaces, produced:**

```python
# style_paragraphs.py
RULE = "chitragupta.LaboredPoint"

@dataclass(frozen=True)
class Sentence:
    text: str          # whitespace collapsed, citations kept
    line: int          # 1-based line it starts on
    keys: tuple[str, ...]

@dataclass(frozen=True)
class Paragraph:
    text: str          # as in the file
    sentences: tuple[Sentence, ...]

@dataclass(frozen=True)
class Pair:
    earlier: Paragraph
    later: Paragraph
    first: Sentence    # the compared sentence of `earlier`
    repeat: Sentence   # the compared sentence of `later`

    @property
    def fingerprint(self) -> str: ...   # sha256 hex of both texts, in order

def pairs(draft: Path) -> list[Pair]: ...
def findings(draft: Path) -> list[dict]: ...

# style_occurrences.py
class Place(TypedDict):
    line: int
    text: str

class Suggestion(TypedDict):
    source: Literal["rule", "agent"]
    kind: Literal["trim", "rewrite", "not-a-repeat"]
    text: str
    line: int
    keep_citations: NotRequired[list[str]]
    new_words: NotRequired[list[str]]
    citations_before: NotRequired[list[str]]
    citations_after: NotRequired[list[str]]

# Occurrence gains:
    places: NotRequired[list[Place]]
    suggestions: NotRequired[list[Suggestion]]
    fingerprint: NotRequired[str]
```

A Python-side finding may carry `basis`, `places`, `suggestions` and
`fingerprint`. `group()` puts the last three on the occurrence, hashes `basis`
in place of the sentence when it is there, and leaves all four off the group.

- [ ] **Step 1: Write the failing detection tests**

```python
A = "Most twins in the survey were prototypes that gave observability to the operator [@smith_simply_2020]."
B = "The survey found that most twins were prototypes giving the operator observability, not control [@smith_simply_2020]."
OTHER = "Calibration of the pump model needs four readings taken a day apart by hand [@smith_simply_2020]."

def draft_of(*paragraphs, heading="## Results"): return "\n\n".join([heading, *paragraphs]) + "\n"
```

| Test | Draft | `len(pairs(draft))` |
| --- | --- | --- |
| `test_a_repeat_in_one_section_is_one_pair` | `A, OTHER, B` | 1 |
| `test_a_different_fact_from_one_source_is_none` | `A, OTHER` | 0 |
| `test_the_same_words_with_another_key_are_none` | `A`, `B` citing `jones_novel_2021` | 0 |
| `test_a_repeat_across_level_two_sections_is_none` | `A`, `## Next`, `B` | 0 |
| `test_a_subsection_belongs_to_its_section` | `A`, `### Detail`, `B` | 1 |
| `test_a_repeat_inside_one_paragraph_is_none` | `A + " " + B` | 0 |
| `test_three_paragraphs_give_three_pairs` | `A, B, A` with "Again, " put before the last | 3 |
| `test_two_repeats_between_two_paragraphs_are_one_pair` | each paragraph holding both `A`-like and a second shared claim | 1, at the higher overlap |
| `test_skipped_blocks` (parametrised) | `B` as a list item, table row, caption, block quotation, code fence, `$$` block, or after `## References` | 0 |
| `test_a_latex_table_is_not_prose` | `.tex`, `B` inside `\begin{table}…\end{table}` | 0 |
| `test_a_latex_paragraph_reads_its_citations` | `.tex`, `\citep{smith_simply_2020}` in both | 1 |
| `test_a_digest_is_exempt` | the repeat, `- genre: digest` in `scope.md` | `findings` is `[]`, `pairs` is 1 |

And for Review focus 4, `test_places_name_each_sentences_own_line`: a `.tex`
paragraph wrapped over four lines whose compared sentence starts on its third;
assert `findings(draft)[0]["places"][1]["line"]` is that line.

- [ ] **Step 2: Run them; expect an import error**

```bash
/workspace/.venv-full/bin/python -m pytest \
  tests/core/draft/test_style_paragraphs.py -q
```

- [ ] **Step 3: Implement `pairs`**

Take blocks from `style_profile.draft_blocks`. A block's raw text is the file's
lines from `block.line`, as many as `block.text` has: `draft_blocks` blanks
`.tex` citations. A heading of level 1 or 2 (`#`, `##`, `\section`) starts a
section. Skip a `.tex` block inside any `\begin{…}` environment except
`document`. Sentences come from `core.sentences.split`, keys from
`citation_gate.extract_citekeys_from_line(…, latex=is_latex(draft))`, citations
are removed with `style_edits.citation_spans`, and words are
`set(stem_filter(_norm(text))[0])`, with `_norm` from
`core.overlap_index_doc`. For each pair of paragraphs keep the pair of sentences
with the highest Jaccard, the first on a tie, if it is at least 0.2.

- [ ] **Step 4: Write the failing finding and identity tests**

```python
def test_the_finding(tmp_path):
    [found] = style_paragraphs.findings(write(tmp_path, draft_of(A, B)))
    assert found["rule"] == "chitragupta.LaboredPoint"
    assert found["match"] == "Most twins in the survey were"
    assert (found["line"], found["repair"]) == (3, "review")
    assert [p["line"] for p in found["places"]] == [3, 5]
    assert found["message"].endswith("For the author to decide; do not edit for this unasked.")
    [trim] = found["suggestions"]
    assert (trim["source"], trim["kind"], trim["line"]) == ("rule", "trim", 5)
    assert trim["text"] == "Trim the repeat at line 5."
    assert trim["keep_citations"] == []
    assert trim["new_words"] == ["found", "giving", "control"]

def test_a_citation_only_the_repeat_holds_is_one_to_keep(tmp_path): ...
    # B also cites jones_novel_2021 -> keep_citations == ["jones_novel_2021"]
```

In `test_style_occurrences.py`, through `style_check.check(..., propose=False)`
with Vale stubbed as `test_style_dismissed.py` does:

| Test | Edit | Id |
| --- | --- | --- |
| `test_an_edit_elsewhere_keeps_the_id` | insert a paragraph above, and a third paragraph repeating `A` | the first pair's id unchanged |
| `test_a_renamed_citekey_keeps_the_id` | rename the key in both | unchanged |
| `test_an_edit_to_either_compared_sentence_changes_the_id` | one word in `A`; then in `B` | changed both times |
| `test_a_finding_with_no_basis_hashes_its_sentence_as_before` | none | equals the id computed by `occurrence_id(group_id(...), sentence, 0)` |

Also assert `"basis" not in` and `"places" not in` the group, and
`"basis" not in` the occurrence.

- [ ] **Step 5: Run them; expect failures, then implement**

Implement `findings`, the `Occurrence` fields and `group()`'s handling, and add
`findings` to `PYTHON_CHECKS` after `argument_findings`.

The message, exactly:

```text
this paragraph and a later one in its section make the same point with the same
citation. Keep the fuller one and trim the other to what it adds
(WRITING-STANDARDS.md §4). For the author to decide; do not edit for this unasked.
```

`new_words` are the repeat's words, lower-cased and in the order written, whose
stem is not among the first sentence's, each once.

- [ ] **Step 6: Regenerate the schema and run the style, agenda and schema
  tests**

Run: `/workspace/.venv-full/bin/python -m scripts.gen_schemas`, then pytest
over `tests/core/draft tests/core/review tests/cli/draft -q -n auto`.
Add to the agenda's tests: a `LaboredPoint` item has `unattended` false.
Expected: all pass.

- [ ] **Step 7: Commit** "Report two paragraphs that make one point in draft
  style (#1485)"

---

### Task 2: `draft style suggest`

**Files:**

- Create: `chitragupta/core/draft/style_suggestions.py`,
  `tests/core/draft/test_style_suggestions.py`
- Modify: `chitragupta/core/draft/dossier/__init__.py` (two file names),
  `chitragupta/core/draft/style_actions.py`,
  `chitragupta/core/draft/style_check.py` (`check`),
  `chitragupta/core/draft/style_report.py`, `chitragupta/cli/draft/style.py`
- Modify: `tests/cli/draft/test_style_check.py`,
  `tests/cli/test_json_refusals.py`
- Generated: `assets/schemas/draft/style/suggest.{params,schema}.json`

**Interfaces:**

- Consumes: `Pair`, `pairs`, `RULE`, `Suggestion`, `Occurrence.fingerprint`.
- Produces:

```python
# dossier/__init__.py, outside FILES as STYLE_DISMISSED_MD is
STYLE_REWRITE_MD = "style-rewrite.md"
STYLE_SUGGESTIONS_JSON = "style-suggestions.json"

# style_suggestions.py
def problems(pair: Pair, rewrite: str, *, latex: bool) -> list[str]: ...
def store(draft: Path, ident: str, pair: Pair, kind: str, text: str, live: set[str]) -> Suggestion: ...
def attach(draft: Path, findings: "list[StyleFinding]") -> "list[StyleFinding]": ...

# style_actions.py
class StyleSuggestPayload(Envelope, results.Noted):
    draft: str
    id: str
    suggestion: Suggestion

def build_style_suggest(draft: str, id: str, not_a_repeat: bool = False) -> StyleSuggestPayload: ...
```

- [ ] **Step 1: Write the failing check tests** for `problems`, on a later
  paragraph `P = B + " " + OTHER` (both cite `smith_simply_2020`) and an earlier
  `A`:

| Rewrite | Result |
| --- | --- |
| `OTHER` | `[]`: the repeat's own citation may go, as `A` holds the key |
| `P` with both claims and one citation removed from `OTHER`'s | `[]`: a count cannot tell which claim lost it, so the card shows both lists |
| both claims, no citation | one problem naming `smith_simply_2020`, "cited 0 times, needs 1" |
| `P2` where the later paragraph cites the key three times, rewrite keeps one | one problem, "cited 1 time, needs 2" |
| the repeat was the only citation of `jones_novel_2021`, rewrite drops it, `A` does not cite it | one problem naming it |
| adds `[@jones_novel_2021]` | one problem: a citekey the paragraph does not hold |
| adds "42" | one problem: a number the paragraph does not hold |

The needed count for a key is its citations in the later paragraph outside the
repeat, or 1 if that is 0 and the earlier paragraph does not cite it. Numbers
are `\d+(?:\.\d+)?` with citations removed first.

- [ ] **Step 2: Run them; expect an import error. Implement `problems`**

- [ ] **Step 3: Write the failing store and command tests**

- `test_a_rewrite_is_stored_and_shown`: write `style-rewrite.md`, call
  `build_style_suggest`; the file is gone; `check()` gives the occurrence two
  suggestions, the second `source` "agent", `kind` "rewrite", with
  `citations_before` and `citations_after` as written in the text
  (`["[@smith_simply_2020]", …]`).
- `test_not_a_repeat_is_an_opinion`: `not_a_repeat=True`; kind "not-a-repeat";
  the finding's `count` is still 1 and nothing is dismissed.
- `test_a_new_one_replaces_the_old`.
- `test_an_edit_to_either_paragraph_hides_it`: edit a sentence of the later
  paragraph that is not compared; the id holds, the agent suggestion is absent.
- `test_a_store_drops_suggestions_whose_finding_is_gone`.
- `test_a_broken_store_hides_only_the_suggestions` (Review focus 5):
  parametrise `"{"`, `"[]"`, `'{"x": 1}'`; `check()` returns the findings with
  the rule's suggestion alone, and a later `suggest` replaces the file.
- `test_a_refused_rewrite_stays_in_the_file`: `UsageRefused` lists every
  problem; `style-rewrite.md` is unchanged and nothing is stored.
- `test_refusals`, parametrised: another rule's id; a group id; an unknown id; a
  dismissed one; no dossier; `style-rewrite.md` missing; empty.

- [ ] **Step 4: Run them; expect failures. Implement `store`, `attach` and
  `build_style_suggest`**

The store is `{"<occurrence id>": {"kind", "text", "fingerprint", "date"}}`,
written with `write_atomically`. `check()` calls `attach` after
`style_dismissed.apply`; it shows an entry only where the occurrence's
`fingerprint` matches. The text is stored with whitespace collapsed. Find the
pair by the occurrence's `fingerprint`.

- [ ] **Step 5: Write the failing CLI tests, then implement the verb**

`draft style suggest <draft> <id> [--not-a-repeat] [--json]`. `--help` must say:

```text
Hand in a rewrite of the later paragraph of a LaboredPoint finding, for the
author to judge. First write the whole paragraph, without the repeated point, to
style-rewrite.md in the draft's dossier, then run this. Keep every citation the
other sentences need, copy citations exactly, and add no fact, number or
citekey. Read it for words that pointed at what you removed, such as "both".
With --not-a-repeat, the file holds one or two sentences saying why the
paragraphs make different points. Nothing in the draft changes.
```

`draft style` prints under the finding's id line:

```text
           91   "…first compared sentence, cut at 70 characters…"
           125  "…second…"
           Trim the repeat at line 125.
             Keep these citations: [@jones_novel_2021]
             Only said here: found, giving, control
           Agent's rewrite of line 125: <text>
             Citations before: … after: …
```

With no citation to keep, the line reads "Keep these citations: none only cited
here". An opinion prints as "Agent: not a repeat, because <text>".

- [ ] **Step 6: Regenerate schemas and test**

Run pytest over `tests/core/draft tests/cli -q -n auto`. Expected: a pass.

- [ ] **Step 7: Commit** "Let an agent hand in a checked rewrite with draft
  style suggest (#1485)"

---

### Task 3: Permission, parity and the dossier's other verbs

**Files:**

- Modify: `chitragupta/core/policy/rows.py`, `binding.py` (`ROLES`),
  `terminal_rows.py` (`STYLE_VERBS`), `display.py`, `draft_paths.py`
- Modify: `tests/core/policy/test_decide_tier4.py`,
  `tests/core/policy/test_draft_paths.py`,
  `tests/feature-parity/_parity_cases*.py`, `test_parity_census.py`,
  and the terminal policy's tests

**Interfaces:** `Row(135, "draft style suggest", 4, **_DD)`, or the next free
number; its `ROLES` entry is `_DRAFT`. `style-rewrite.md` joins
`FILE_TOOL_DOSSIER`; `style-suggestions.json` joins `COMMAND_DOSSIER`.

- [ ] **Step 1: Write the failing policy tests**

For `python -m chitragupta.draft style suggest <draft> 3fa9c21.a7b2`, with and
without `--not-a-repeat`: `terminal.answer` gives `allow` under Claude Code and
`pass` under Codex and OpenCode, and `decide_all` allows it in the webapp for
the
bound draft and not for another. A file write to `style-rewrite.md` gives the
same answers as one to `revisions.md`; one to `style-suggestions.json` the same
as `style-dismissed.md`.

- [ ] **Step 2: Run them; expect failures. Add the row, role, verb and names**

- [ ] **Step 3: Record the parity**

Row 135 has no route: `NoRoute("AGENT", …, proof=…)` with the reason "an agent
hands in its own text; a person edits the draft", and the Task 2 store test as
the proof. Update the pinned sizes: 133 rows, `AGENT` 2.

- [ ] **Step 4: Test the dossier's other verbs**

Export then restore keeps `style-suggestions.json`; `dossier status` does not
report either file as a gap; `draft carry` copies neither file. Rolling back to
a snapshot restores the store with the folder.

- [ ] **Step 5: Test**

Run pytest over `tests/core/policy tests/feature-parity tests/cli
tests/core/draft -q -n auto`. Expected: a pass.

- [ ] **Step 6: Commit** "Let a bound agent run draft style suggest (#1485)"

---

### Task 4: The style card

**Files:**

- Create: `frontend/src/cards/style/StyleRepeat.vue`,
  `frontend/tests/cards-style-repeat.test.ts`
- Modify: `frontend/src/editor/findings.ts`,
  `frontend/src/cards/style/context.ts`, `StyleDetail.vue`,
`frontend/src/editor/DraftEditor.vue`,
  `frontend/tests/style-cards-data.ts`
- Modify: the e2e style-card test and `frontend/e2e/style-cards.ts`

**Interfaces:** `StyleFinding` gains `places?: Place[]` and
`suggestions?: Suggestion[]`, from the generated types. `StyleSource` gains
`dirty: boolean`. The context gains `goto(line: number)`, `ask(card)`,
`copy(card, text)`, `copied` and `copyProblem`.

- [ ] **Step 1: Write the failing card tests**

- The detail shows both places with their lines, "Trim the repeat at line 5.",
  the keep line (both forms) and "Only said here: …".
- "Go to 5" calls the editor's `goto(5)`.
- "Ask agent" fills the prompt box, sends nothing, and the text is exactly:

```text
`draft style` finding <id> in <draft>: lines 3 and 5 make the same point with the same citation. Read both paragraphs, then follow `python -m chitragupta.draft style suggest --help` to hand in either a rewrite of the paragraph at line 5 or, with --not-a-repeat, why it is not a repeat. Do not edit the draft.
```

- "Ask agent" is disabled while the editor is dirty, with "Save first" beside
  it.
- An agent rewrite shows its text, "Citations before: … after: …" and Copy; Copy
  writes the text to the clipboard, says "Copied", and changes no editor text. A
  refused clipboard shows the uncited card's wording.
- A `not-a-repeat` shows "Agent: not a repeat, because …" and no Copy.
- A finding with no `places` renders as it did.

- [ ] **Step 2: Run `npm --prefix frontend run test -- cards-style-repeat`;
  expect failures. Implement**

`StyleRepeat.vue` holds all of the above and is loaded with
`defineAsyncComponent`, to stay out of the initial JS. `StyleDetail.vue` renders
it when `card.places` is there.

- [ ] **Step 3: Write the failing turn-end tests**

- `agent.running` going true then false, with a clean editor and the same
  `expect` on disk: `draft style` is fetched again and the new suggestion shows.
- The same with an unsaved edit: not fetched.
- The same with a changed `expect` on disk (Review focus 1): not fetched, and
  the marks already shown stay.
- With a dismissal reason half typed (Review focus 2): after the run the box is
  still open with its text, if its card is still there.
- A dossier file open in the editor: not fetched.

- [ ] **Step 4: Run them; expect failures. Implement**

Watch `agent.running` in `DraftEditor.vue`; on true to false, if not dirty and
not a dossier file, `read()` and call `restyle(found.text)` only when
`found.expect === expect.value`. In `styleContext`'s watch, clear `dismissing`
only when no finding has that id.

- [ ] **Step 5: Add the e2e case**

In the style-card e2e: a draft with a repeat shows the card, "Go to" moves the
cursor, and a suggestion stored through the CLI shows after a reload.

- [ ] **Step 6: Run vitest, `npm --prefix frontend run build` and
  `npm --prefix frontend run size`, then the style-card e2e; expect a pass and
  initial JS within budget**

- [ ] **Step 7: Commit** "Show a repeated point and its suggested change on the
  style card (#1485)"

---

### Task 5: Re-measure, document, ship

**Files:** `assets/vale/README.md`, `docs/WRITING-STANDARDS.md` (§4 and the §9
table), `docs/CLI.md`, `docs/AGENDA.md`, `docs/CARRY-TEXT.md`,
`docs/web/DRAFT-ITERATION.md`, `docs/AUTHORSHIP.md`, `docs/INSPIRATION.md`,
`docs/FEATURE-ROADMAP.md`, `AGENTS.md` if it lists the rules, `pyproject.toml`,
`uv.lock`, both `plans/1485-*` files.

- [ ] **Step 1: Re-measure with the shipped code**

Outside the repository, run `style_paragraphs.pairs` over
`~/bench-runs/cw3-paragraphs/drafts` and join the pairs to `out/labels.json`
through the sentence texts in `out/pairs.json`. Read any pair that has no label
and label it. Expect about 16 findings: 7 clear, 4 partial, 5 wrong. Time
`draft style` on the longest draft before and after. **If more than half are
wrong, stop and ask the owner.**

- [ ] **Step 2: Write the documentation**

- WRITING-STANDARDS.md §4 gains the rule the message cites: "Make a point once
  in a section. Where a later paragraph needs it again, say only what it adds."
  Its §9 row is "detectable, as a review finding".
- `assets/vale/README.md`: a `LaboredPoint` row with the measured rates and the
  false positives found.
- CLI.md: the rule, the `suggest` verb and its row in the parity table.
- DRAFT-ITERATION.md: the card's new parts. CARRY-TEXT.md: a row for each new
  file, nothing carried.
- AUTHORSHIP.md's #1485 row: a rewrite the author pastes counts as the author's
  until #1483.
- FEATURE-ROADMAP.md: the CW-3 row moves out, and `cut-candidate`,
  `repeated-opener` and `flat-rhythm` join the items measured and not built,
  with their numbers. INSPIRATION.md credits the paper for this item.

- [ ] **Step 3: Bump the version, run everything**

The full suite with coverage at 100 %, then `bash scripts/check_local.sh`, as
`DEVELOPER-AGENTS.md` gives them. Then its shipping cycle from step 3, including
the OpenCodeReview pass.

- [ ] **Step 4: Open the PR**

"Closes #1485", the "Schema changes" line, the three findings not built and why,
and the known limit on credit. Merge once CI is green. Ask the owner before any
release.
