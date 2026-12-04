# RP-5 Style From Example Papers Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** name example papers for a draft; chitragupta measures five
features into a per-draft `style.md`, caches model-written per-paper
observations in `content/style-notes/`, reports the two checkable
features in `draft style`, and every genre skill drafts towards the
style, with the writing standards always winning.

**Architecture:** one measuring function (`style_profile.measure`) takes
a list of heading and paragraph blocks, runs Vale once with only the
vendored `profile.*` rules, and counts in Python; papers' blocks come
from the passage sidecar, a draft's from its own text, so the same code
measures and checks. `dossier/_style.py` turns per-paper measures into
`style.md`; `style_notes.py` copies `tldr.py`'s per-citekey cache;
`style_check.check` adds profile findings when `style.md` exists.

**Tech Stack:** Python ≥3.12, stdlib `tomllib`, Vale 3.26.0, pytest at
100% line and branch.

**Spec:** `plans/1181-style-from-examples.md` (approved 2026-12-04). Read
its "Decisions" and "Calls made after the builder review" first.

**One refinement of the spec's section 5:** the house Vale run always
excludes `profile.*`, and profile findings come from a second Vale run
with only the profile rules, through the same `run_profile_vale` that
measures papers. This is how "the same rule measures and checks" holds
for headings and "we" alike; it changes no decision.

## Global Constraints

- One branch (`1181-style-from-examples`), one PR, one MINOR version bump
  on the last task; every earlier commit is plain.
- Line and branch coverage 100%; no comments or docstrings in tests
  (house style since #1259); comments in code only for critical
  constraints.
- Test fixtures use the sample project's citekeys only:
  `sample_dt_overview_2024`, `sample_dt_sync_2023`,
  `sample_dt_factory_2022`, `sample_ml_anomaly_2023`,
  `sample_std_interop_2021` (`docs/examples/sample-project/papers/bibliography.bib`).
- No new gate: `draft style` and `dossier style` exit 0 on findings.
- Feature names, in this order everywhere: `avg-sentence-words`,
  `passive-share`, `longest-sentence-words`, `we-per-paragraph-max`,
  `heading-case`.
- `repair` per feature, fixed: `guidance`, `guidance`, `guidance`,
  `review`, `edit`.
- Fewer than 3 papers with a value: `low`/`high` are `-`, not targeted,
  not checked.
- No sentence or phrase from an example paper in `style.md` or a note
  (verbatim run length `n = 8`, `overlap_index.DEFAULT_N` if equal).
- No issue or PR numbers in skill files.
- Run the full suite after each task:
  `uv run pytest -q -x` (copy `config.toml.example` to `config.toml`
  first in a `.claude/worktrees` checkout, or about 20 tests fail).

## Review Focus

1. **A paper with no structural sidecar** (pypdf or pdftotext parse):
   still measured from its parsed text, paragraphs split on blank lines,
   no headings, so it gives no `heading-case` value and never crashes.
   Test in Task 2.
2. **Vale missing** when measuring: `dossier style --from` and
   `init --style-from` refuse with the `MissingBinary` message rather
   than writing a table that differs by machine. Test in Task 3.
3. **A hand-edited `style.md` that no longer parses** (a `low` of
   `"abc"`, a deleted row): `draft style` skips that feature and adds a
   warning; never a traceback. Test in Task 6.
4. **A `.tex` draft**: `\section{...}` titles are its headings for the
   heading-case check, with their real line numbers. Test in Task 2.
5. **A citekey list with duplicates, spaces or an unsafe key**:
   deduplicated and sorted; an unsafe or unknown key refuses the whole
   command and names the key. Test in Task 3.

---

### Task 1: Vendored profile rules, kept out of the house run

**Files:**

- Create: `assets/vale/styles/profile/We.yml`, `Passive.yml`,
  `SentenceCase.yml`, `TitleCase.yml`
- Modify: `assets/vale/vale.ini` (four `profile.<Rule> = suggestion`
  lines after `Microsoft.Wordiness`), `assets/vale/README.md` (a
  `profile` paragraph: first-party, measuring only, never in the house
  run), `chitragupta/core/draft/style_language.py:58-69`
- Test: `tests/core/draft/test_style_vendored.py`,
  `tests/core/draft/test_style_check.py`

**Interfaces:**

- Produces: `style_language.PROFILE_RULES: tuple[str, ...]` =
  `("profile.We", "profile.Passive", "profile.SentenceCase",
  "profile.TitleCase")`; `rule_filter(language)` now also excludes every
  `PROFILE_RULES` entry; `style_language.PROFILE_FILTER: str` =
  `'.Name startsWith "profile."'`.

Rule contents: `We` is `existence`, `ignorecase: true`, token `we`;
`Passive` is `sequence`, a be-form (`is|are|was|were|be|been|being`,
tags `VB.*`) followed by `tag: VBN`; `SentenceCase` and `TitleCase` are
`capitalization`, `scope: heading`, `match: $sentence` / `$title`. Each
`message` names `docs/writing-standards/styles/` and says it measures a
learnt style.

- [ ] **Step 1: Write the failing tests**

```python
def test_profile_rules_are_switched_on_but_not_counted_as_vendored():
    assert {f"profile.{n}" for n in ("We", "Passive", "SentenceCase", "TitleCase")} <= all_ini_rules()
    assert enabled_in_ini() == vendored_files()

def test_the_house_filter_excludes_every_profile_rule():
    for rule in PROFILE_RULES:
        assert f'.Name != "{rule}"' in rule_filter("en-GB")
        assert f'.Name != "{rule}"' in rule_filter(None)

@vale_only
def test_profile_rules_fire_only_under_the_profile_filter(tmp_path):
    text = "# Results Of The Study\n\nWe ran it. The packet was discarded.\n"
    rules = {f["Check"] for f in vale_on_stdin(text, PROFILE_FILTER)}
    assert rules == {"profile.We", "profile.Passive", "profile.SentenceCase"}
    assert not {r for r in house_rules_on(text) if r.startswith("profile.")}
```

`enabled_in_ini()` keeps its meaning by skipping `profile.` lines;
`all_ini_rules()` is a new helper reading every `X.Y = level` line.

- [ ] **Step 2: Run** the command below.

  ```bash
  uv run pytest tests/core/draft/test_style_vendored.py tests/core/draft/test_style_check.py -q
  ```

  Expected: FAIL (`PROFILE_RULES` undefined, rule files missing).
- [ ] **Step 3: Add the four rule files, the ini lines, `PROFILE_RULES`,
  `PROFILE_FILTER`, and extend `rule_filter`'s exclusions.**
- [ ] **Step 4: Run the same command.** Expected: PASS, and the whole
  existing `test_style_*.py` set still passes (no house finding changes).
- [ ] **Step 5: Commit** with the message:

  ```text
  Add the vendored profile rules, off in the house run (#1181)
  ```

### Task 2: One measuring function for papers and drafts

**Files:**

- Create: `chitragupta/core/draft/style_profile.py`
- Test: `tests/core/draft/test_style_profile.py`

**Interfaces:**

- Consumes: `PROFILE_FILTER` (Task 1); `passages.structural_passages`,
  `_reference_cut.reference_cut_index`, `sentences.split`,
  `style_latex.for_vale`, `citation_gate.is_latex`,
  `ledger_paths.parsed_file`.
- Produces:

```python
@dataclass(frozen=True)
class Block:
    kind: Literal["heading", "paragraph"]
    text: str
    line: int  # 1-based line in the draft; block index + 1 for a paper

@dataclass(frozen=True)
class Measures:
    avg_sentence_words: float | None
    passive_share: float | None
    longest_sentence_words: int | None
    we_per_paragraph_max: int | None
    heading_case: Literal["sentence", "title"] | None
    we_by_block: dict[int, int]        # block index -> "we" count, paragraphs only
    case_by_block: dict[int, str]      # block index -> "sentence"|"title"|"both", headings only

FEATURES: tuple[str, ...]              # the five names, Global Constraints order
REPAIR: dict[str, str]                 # feature -> edit|review|guidance

def paper_blocks(con, citekey: str) -> list[Block]
def draft_blocks(draft: Path) -> list[Block]
def run_profile_vale(blocks: list[Block]) -> list[dict]   # raises style_check.MissingBinary
def measure(blocks: list[Block]) -> Measures
def value(measures: Measures, feature: str) -> float | int | str | None
```

Rules the tests pin:

- `paper_blocks`: `section_header` records become headings, `text`
  records paragraphs, everything after `reference_cut_index` dropped;
  `list_item`, `formula`, `table`, `title` ignored. No structural
  sidecar: the parsed text split on blank lines, all paragraphs.
- `draft_blocks`: `.md` headings are `#` lines; `.tex` headings are
  `\section`/`\subsection`/`\subsubsection` titles (reuse
  `style_headings`' title extraction); paragraphs are blank-line blocks
  of `style_latex.for_vale(text)` for `.tex`, of the raw text for `.md`;
  block quotes (lines starting `>`) and the references section are
  skipped, as
  `vale.ini`'s `BlockIgnores` does.
- `run_profile_vale` joins blocks into one Markdown text (headings as
  `# <text>`, blocks separated by one blank line), runs Vale once on
  stdin with `--ext=.md` and `--filter=PROFILE_FILTER`, and returns the
  findings with an added `"block"` index from Vale's `Line`.
- `measure`: words per sentence over paragraphs via `sentences.split`
  and `\b\w+\b`; passive share = `profile.Passive` matches / sentences,
  rounded to 2; average rounded to 1; heading case per heading skips
  one-word headings, `both` when neither rule fires, the paper's value
  is the strict majority of `sentence`/`title`, else `None`. No
  paragraphs: every number is `None`.

- [ ] **Step 1: Write the failing tests** (sample-project keys only,
  planted with `add_item` and `plant_sidecar` from
  `tests/_ledger_items.py`).

```python
def test_paper_blocks_cut_references_and_drop_captions(ledger_con):
    plant(...)  # section_header "1 Introduction", text x2, section_header "References", text
    assert [b.kind for b in paper_blocks(ledger_con, "sample_dt_sync_2023")] == ["heading", "paragraph", "paragraph"]

def test_a_paper_without_a_sidecar_is_paragraphs_only(ledger_con): ...
def test_tex_section_titles_are_headings_at_their_lines(tmp_path): ...

@vale_only
def test_measure_counts_the_worked_example():
    blocks = [Block("heading", "Results of the study", 1),
              Block("paragraph", "We ran it. The packet was discarded by the scheduler. We think we know.", 2)]
    m = measure(blocks)
    assert m.we_per_paragraph_max == 3
    assert m.passive_share == 0.33
    assert m.heading_case == "sentence"
    assert m.longest_sentence_words == 7

def test_measure_of_nothing_is_all_none(): ...
def test_a_tie_in_heading_case_gives_no_value(): ...
```

- [ ] **Step 2: Run** the command below. Expected: FAIL (module missing).

  ```bash
  uv run pytest tests/core/draft/test_style_profile.py -q
  ```

- [ ] **Step 3: Implement `style_profile.py`** with the signatures above.
- [ ] **Step 4: Run the same command.** Expected: PASS.
- [ ] **Step 5: Commit** with the message:

  ```text
  Measure a learnt style's five features with one function (#1181)
  ```

### Task 3: `style.md` and `dossier style --from`

**Files:**

- Create: `chitragupta/core/draft/dossier/_style.py`,
  `assets/style/style-conflicts.toml`
- Modify: `chitragupta/core/draft/dossier/__init__.py` (`STYLE_MD =
  "style.md"`, outside `FILES`), `chitragupta/core/config.py`
  (`STYLE_CONFLICTS_PATH = shipped("assets", "style",
  "style-conflicts.toml")`), `chitragupta/cli/draft/dossier.py`
  (`_add_style_parser`), `chitragupta/cli/draft/_dossier_writes.py`
  (`"style"` in `BUILDS`, `RENDERS`, `LINES`, `ARGS`, `REFUSALS`), a new
  `chitragupta/cli/draft/_dossier_style.py` for its render and lines
- Test: `tests/core/draft/test_dossier_style.py`

**Interfaces:**

- Consumes: Task 2's `paper_blocks`, `measure`, `value`, `FEATURES`,
  `REPAIR`; `collection_filter.members`; `tldr`'s ledger lookups pattern;
  `style_check.MissingBinary`.
- Produces:

```python
class StyleError(DossierError): ...

@dataclass(frozen=True)
class Row:
    feature: str
    low: str          # "-" when not targeted
    high: str
    papers: int
    values: str       # "18.7, 19.2" or "sentence x5"
    repair: str

@dataclass(frozen=True)
class StyleDoc:
    source: str                     # 'collection "My SE papers"' or "citekeys"
    papers: list[str]               # sorted citekeys
    rows: list[Row]
    observed: str                   # the section body, verbatim
    conflicts: list[dict[str, str]] # each has feature|pattern, standard, found-by

def resolve_papers(con, spec: str) -> tuple[str, list[str]]
def aggregate(per_paper: dict[str, Measures]) -> list[Row]
def table_conflicts(rows: list[Row]) -> list[dict[str, str]]
def render(doc: StyleDoc) -> str
def parse(text: str) -> StyleDoc             # raises StyleError naming the line
def remeasure(draft: Path, spec: str) -> tuple[Path, list[str]]   # path, hand-edit notices
STYLE = Invocation("draft dossier style", Positional("draft", kind="path"),
                   Option("from_spec", "--from"))
def build_dossier_style(draft: str, *, from_spec: str | None = None) -> DossierStylePayload
```

Pinned behaviour:

- `spec` is `collection "<name>"` (resolved through
  `collection_filter.members`, which exits 2 on unknown/ambiguous) or a
  comma list; keys stripped, deduplicated, sorted; any key failing
  `citekey_problem`, absent from the ledger, or without parsed text
  raises `StyleError` naming it.
- `render` writes exactly the spec's `style.md` layout: header bullets
  (`source`, `papers`, `measured-with: Vale <version>, vendored
  detectors`, the version read from `vale --version`), `## Measured`
  table, `## Observed` (body kept, or the template comment when new),
  `## Conflicts with the writing standards`.
- `values` sorted ascending; numeric `low`/`high` are min/max;
  `heading-case` gets `low`=`high` only when every measured paper
  agrees, `values` as `sentence x5` or `sentence x3, title x2`.
- `style-conflicts.toml` has one table per limited feature:
  `[avg-sentence-words] standard = "§9, sentence length is not checked mechanically"`;
  same for `longest-sentence-words`; `[passive-share] standard = "§9,
  whether a passive is justified is a judgement"`. Each entry yields a
  `found-by: table` conflict.
- `remeasure` keeps `## Observed` and every `found-by: skill` conflict,
  rewrites the rest, and when an existing row's `low`/`high` differ from
  the old `values`' min/max keeps the author's numbers and returns a
  notice per such feature.
- `--check` and its `Flag` are added in Task 5, not here.

- [ ] **Step 1: Write the failing tests**

```python
def test_the_same_papers_give_byte_identical_style_md(...):
    first = remeasure(draft, SPEC).read_bytes(); second = remeasure(draft, SPEC).read_bytes()
    assert first == second

def test_fewer_than_three_papers_leave_the_range_open(...):
    assert row("avg-sentence-words").low == "-"

def test_remeasure_keeps_observed_and_skill_conflicts_and_reports_hand_edits(...): ...
def test_an_unknown_key_refuses_and_names_it(...): ...
def test_duplicate_and_spaced_keys_are_normalised(...): ...
def test_vale_missing_refuses_rather_than_writing_a_partial_table(...): ...
def test_table_conflicts_list_the_three_section_nine_features(...): ...
def test_parse_round_trips_render(...): ...
```

Fake `style_profile.measure` with fixed `Measures` per key in the
deterministic tests; one `@vale_only` test runs the real chain.

- [ ] **Step 2: Run** the command below. Expected: FAIL.

  ```bash
  uv run pytest tests/core/draft/test_dossier_style.py -q
  ```

- [ ] **Step 3: Implement `_style.py`, the toml, the CLI wiring.**
- [ ] **Step 4: Run** the same, then
  `uv run pytest tests/cli -q -k "help or census"`. Expected: PASS
  (the help-tree census picks up the new subcommand).
- [ ] **Step 5: Commit** `Write style.md from measured example papers (#1181)`

### Task 4: `init --style-from`, the `scope.md` line, the dialect

**Files:**

- Modify: `chitragupta/core/draft/dossier/_create.py:268-321`,
  `chitragupta/cli/draft/dossier.py:_add_init_parser`,
  `chitragupta/cli/draft/_dossier_writes.py` (`init` `ARGS` lambda)
- Test: `tests/core/draft/test_dossier_style.py`

**Interfaces:**

- Consumes: `_style.remeasure`, `resolve_papers`; `style_check.propose_language`'s
  counting (factor the dialect count into
  `style_check.dialect_counts(text: str) -> dict[str, int]` so it runs
  on paper text too).
- Produces: `init(draft, genre, outline=False, style_from: str | None = None)`;
  `build_dossier_init(..., style_from: str | None = None)`; `INIT` gains
  `Option("style_from", "--style-from")`.

Pinned behaviour: `genre == "digest"` with `style_from` raises
`DossierError` before anything is written. After the normal files,
`style.md` is written via `remeasure` (only if absent); `scope.md` gains
`- style: collection "<name>" (N papers)` or `- style: citekeys (N
papers)` after the `- language:` line, only when absent; when
`language_of` is `None`, the summed dialect counts over the papers'
paragraphs pick `en-GB` or `en-US` and `_language.set_language` writes
it; a tie leaves it unset.

- [ ] **Step 1: Failing tests:** digest refusal writes nothing; the
  scope line in both spellings; language filled when unset, untouched
  when set, unset on a tie; `init` twice does not overwrite `style.md`.
- [ ] **Step 2: Run** the command below. Expected: FAIL.

  ```bash
  uv run pytest tests/core/draft/test_dossier_style.py tests/core/draft/test_dossier.py -q
  ```

- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the same.** Expected: PASS.
- [ ] **Step 5: Commit** `Name example papers at dossier init (#1181)`

### Task 5: `draft style-notes` and `dossier style --check`

**Files:**

- Create: `chitragupta/core/draft/style_notes.py`,
  `chitragupta/cli/draft/style_notes.py`
- Modify: `chitragupta/core/config.py` (`STYLE_NOTES_DIR = CONTENT_DIR /
  "style-notes"`), `chitragupta/cli/draft/__init__.py` (`VERBS`),
  `chitragupta/core/draft/dossier/_style.py` (`check`),
  `chitragupta/cli/draft/dossier.py` (`--check` flag)
- Test: `tests/core/draft/test_style_notes.py`,
  `tests/core/draft/test_dossier_style.py`

**Interfaces:**

- Consumes: `tldr._fingerprint`'s logic (move it to a shared
  `ledger_paths.parsed_fingerprint(con, citekey) -> str` raising a
  caller-chosen error, and make `tldr` use it), `overlap_index.ledger_item`,
  `overlap_index.grams_for_citekey`, `overlap_index.gram_hashes`, and a
  word normaliser equal to `verbatim_check._corpus.norm` (use
  `overlap_index_doc.WORD`, the same pattern; do not import from
  `core.review`).
- Produces:

```python
class StyleNotesError(Refusal): ...
def note_path(citekey: str) -> Path                 # content/style-notes/<citekey>.md
def copied_runs(citekey: str, text: str, n: int = 8) -> list[str]
def write(con, citekey: str, note: str) -> Path      # refuses empty, unknown, unparsed, copied
def read(con, citekey: str) -> dict | None           # {"citekey","note","fingerprint","stale"}
def build_style_notes_write(citekey: str, note: str) -> StyleNotesWritePayload
def build_style_notes_show(citekey: str) -> StyleNotesShowPayload   # state: fresh|stale|missing
# in _style.py
def check(draft: Path) -> StyleCheckResult  # {"copied": {citekey: [runs]}, "notes": {citekey: state}}
```

The note file is Markdown: `# Style notes: <citekey>`, `- fingerprint:
<sha256>`, a blank line, the note body. `--check` runs `copied_runs` of
the whole `style.md` text against each listed paper and the note state
of each; findings print, exit 0.

- [ ] **Step 1: Failing tests:** round trip fresh; reparse makes it
  stale without rewriting; a note sharing an 8-word run with the paper
  refuses and writes nothing; an empty note refuses; `show` reports
  `missing`; `--check` reports a copied run planted in `## Observed` and
  a missing note; `tldr`'s tests still pass unchanged.
- [ ] **Step 2: Run** the command below. Expected: FAIL.

  ```bash
  uv run pytest tests/core/draft/test_style_notes.py tests/core/draft/test_tldr.py tests/core/draft/test_dossier_style.py -q
  ```

- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the same.** Expected: PASS.
- [ ] **Step 5: Commit** with the message:

  ```text
  Cache per-paper style notes and check style.md for copied wording (#1181)
  ```

### Task 6: Profile findings in `draft style`

**Files:**

- Modify: `chitragupta/core/draft/style_check.py` (`check`,
  `StyleFinding`, `StyleReport`), `chitragupta/core/draft/style_report.py`
  (the `[profile]` tag in text output)
- Create: `chitragupta/core/draft/style_profile_check.py`
- Test: `tests/core/draft/test_style_profile_check.py`,
  `tests/core/draft/test_style_check.py`

**Interfaces:**

- Consumes: `_style.parse`, `STYLE_MD`, `dossier_dir`; Task 2's
  `draft_blocks`, `run_profile_vale`, `measure`.
- Produces: `style_profile_check.profile_findings(draft: Path) ->
  tuple[list[StyleFinding], list[str]]` (findings, warnings).
  `StyleFinding` gains `source: NotRequired[Literal["profile"]]`;
  `StyleReport` gains `profile_warnings: list[str]`. Name the function
  so it is not `findings` (`test_style_check`'s census would otherwise
  demand it in `PYTHON_CHECKS`, which run without Vale).

Pinned behaviour: no `style.md` → `([], [])` and no Vale run. A
heading whose case is the opposite of `heading-case`'s `low` (a `both`
heading never fires) → rule `profile.HeadingCase`, `repair: "edit"`,
its line, message naming the measured case. A paragraph whose `we`
count exceeds `we-per-paragraph-max`'s `high` → rule
`profile.WePerParagraph`, `repair: "review"`, the paragraph's first
line, message `"we" N times in one paragraph; the example papers' most
is H`. Features with `-` or listed under `## Conflicts`, and every
`guidance` feature, produce nothing. A row that fails to parse → a
warning naming the feature, the rest still checked. Called inside
`check`'s existing `try` so a missing Vale lands in `vale_error`.

- [ ] **Step 1: Failing tests:** each pinned behaviour above; the
  agenda still files `edit` profile findings as unattended
  (`tests/core/review/agenda` existing helpers, one test).
- [ ] **Step 2: Run** the command below. Expected: FAIL.

  ```bash
  uv run pytest tests/core/draft/test_style_profile_check.py tests/core/draft/test_style_check.py tests/core/review -q
  ```

- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run the same.** Expected: PASS.
- [ ] **Step 5: Commit** with the message:

  ```text
  Report a draft's headings and "we" against its learnt style (#1181)
  ```

### Task 7: Skills, docs, version

**Files:**

- Create: `docs/writing-standards/styles/learnt-style.md` (the shared
  procedure, five numbered steps from the spec's section 7, each naming
  the `style.md` field or command it uses)
- Modify: `docs/writing-standards/styles/README.md` (point at it, drop
  the "would be" wording), the five genre writers'
  `.claude/skills/{survey-writer,thesis-chapter-writer,textbook-chapter-writer,tutorial-writer,deep-research}/SKILL.md`
  and `draft-reviser`, `corpus-reviser` (one step line each: "If the
  dossier has `style.md`, follow `docs/writing-standards/styles/learnt-style.md`
  before drafting; the step is not done until `dossier style --check`
  has run"), the mirrored copies wherever the repo keeps them for Codex
  and OpenCode (`.agents/skills/`), `docs/DOSSIER.md` (file
  table row and a `### style.md` section), `docs/CLI.md` (`dossier
  style`, `style-notes`, `init --style-from`), the version and release
  notes per `DEVELOPER-AGENTS.md` (MINOR bump)
- Test: existing `tests/test_skill_size.py`, skill-mirror and doc-link
  tests

Skill bench waived by the owner (2026-12-04). The five `WRITE-A-*`
guides are not edited.

- [ ] **Step 1: Write the procedure file and the step lines.**
- [ ] **Step 2: Run** `uv run pytest -q` and
  the markdownlint command in `DEVELOPER-AGENTS.md`'s local checks.
  Expected: all pass; if a skill-size cap fails, record the reason in
  its cap row rather than cutting text.
- [ ] **Step 3: Bump MINOR, update release notes, run the local checks
  `DEVELOPER-AGENTS.md` lists before claiming done.**
- [ ] **Step 4: Commit** with the message:

  ```text
  Read a learnt style in every genre skill, and document it (#1181)
  ```

- [ ] **Step 5: Add the outcome line to the spec, push, open the PR.**
