# A skeleton before the full draft: implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development or superpowers:executing-plans.
> Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** an author can ask for a skeleton of points, cut and reorder it, and
have it expanded, in the terminal and in the webapp.

**Architecture:** the skeleton is the draft file. New modules in
`chitragupta/core/draft/dossier/` parse its points, compare them with a
labelled snapshot and move a `- stage:` line in `scope.md`. Two new skills call
those verbs. The webapp calls the same builders in-process and adds a Skeleton
step, a card kind and two request buttons.

**Tech stack:** Python stdlib core, argparse CLI, FastAPI routes, Vue 3.

**Spec:** [1491-skeleton-draft-design.md](1491-skeleton-draft-design.md). Read
it whole before any task.

## Global constraints

- `DEVELOPER-AGENTS.md` and `docs/CODE-STANDARDS.md` govern: 25 statements a
  function, 250 code lines a module, comments only for binding constraints,
  none in tests, 100 % line and branch coverage.
- The core never prints or exits; it raises a `Refusal` and returns a payload.
- Every verb has a policy row, a CLI parser, and a route with a parity case, or
  a `NO_ROUTE` entry with its reason.
- `python -m scripts.gen_schemas` after any payload or parser change. Generated
  files are never edited by hand.
- No citekey is invented: tests use the `sample_*` keys or a test's own ledger.
- No skill-bench run. No AI co-author trailer on any commit.
- Initial JavaScript stays under the budget `npm run size` checks.
- One MINOR version, set in the last task only.
- `docs/WRITE-A-*.md` are not changed.

## Review focus

1. A draft edited on Windows (CRLF): points parse, and a write keeps the line
   endings. Task 1.
2. A skeleton marker inside a fenced code block is text, not a point. Task 1.
3. `stage expanding` run on a draft whose `skeleton` snapshot was deleted:
   refused by name, nothing written. Task 2.
4. An `outline.md` holding the same heading twice: `rename-heading` and
   `drop-pick` refuse. Task 3.
5. **Expand** clicked twice, or in two tabs: one `skeleton-edited` snapshot, and
   the second click still fills the request. Task 5.

---

### Task 1: Points, and what changed since the snapshot

**Files:** create `core/draft/dossier/_points.py` (parsing),
`_points_compare.py`, `_points_settled.py` (`skeleton-settled.json`),
`_points_command.py`; `cli/draft/_dossier_points.py`. Tests:
`tests/core/draft/test_dossier_points.py`, `test_dossier_points_compare.py`,
`tests/cli/draft/test_dossier_points.py`.

**Produces:**

```python
Kind = Literal["point", "figure", "table", "example", "exercise", "gap",
               "result", "serves", "not_grounded", "unused_pick"]

@dataclass(frozen=True)
class Entry:
    kind: Kind
    text: str            # after the marker, one line, spaces folded
    support: str         # the rest of the paragraph
    citekeys: tuple[str, ...]
    uncited: bool        # the support ends "(uncited)"
    section: str         # nearest heading
    line: int            # 1-based

@dataclass(frozen=True)
class Parsed:
    entries: tuple[Entry, ...]
    unparsed: tuple[tuple[int, str], ...]   # paragraphs that are neither

def parse(draft: Path, text: str) -> Parsed
def compare(old: Parsed, new: Parsed, settled: Mapping[str, Settled]) -> Comparison
```

`Comparison` holds `kept`, `moved`, `cut`, `new`, `uncertain` (pairs with an
`id`, `was`, `now`) and `support_changed`. An uncertain id is the first eight
hex digits of the SHA-256 of `section`, `was` and `now` joined by newlines, so an
answer stops applying when either text changes.

- [ ] Failing tests. The names say the rules: `test_a_point_is_a_paragraph_that_opens_with_the_marker`,
  `test_tex_markers_parse_like_markdown`, `test_a_marker_in_a_fence_is_text`,
  `test_crlf_parses_like_lf`, `test_before_you_start_is_not_parsed`,
  `test_headings_references_and_the_title_are_not_unparsed`,
  `test_the_same_text_in_another_section_is_moved`,
  `test_a_changed_order_in_a_section_is_moved`,
  `test_two_identical_points_are_matched_one_to_one`,
  `test_a_cut_beside_a_new_point_is_uncertain`,
  `test_a_cut_alone_is_a_cut`, `test_a_settled_pair_is_kept_or_cut`,
  `test_similarity_only_orders_the_pairs`.
- [ ] Implement. Moves within a section are what falls outside the longest
  common subsequence of matched points.
- [ ] `build_dossier_points(draft, settle: list[str] | None = None)`, verb
  `draft dossier points`, `--settle ID same|cut` (repeatable). The payload adds
  `stage`, `unsupported` (points that break the validity rule: no citekey and
  not `(uncited)`, or a citekey with no `evidence.md` block; a survey may not
  use `(uncited)`) and `objectives_unserved` (textbook only).
- [ ] CLI text, one line an item, grouped by class. Commit.

### Task 2: The stage of a draft

**Files:** create `core/draft/dossier/_stage.py`, `_stage_command.py`,
`cli/draft/_dossier_stage.py`; modify `_draft_fingerprint.py`,
`_init_create.py`, `_create.py`, `_status.py`, `_steps.py`,
`core/draft/unit/_commands.py`, `_accept_many.py`, the render command.

**Consumes:** `parse`, `compare`, `build_dossier_points`.

**Produces:**

```python
Stage = Literal["skeleton-planned", "skeleton", "expanding", "draft", "revised"]
UNWRITTEN: frozenset[Stage]      # the first three
SKELETON_GENRES = ("survey", "thesis-chapter", "textbook-chapter")

def stage_of(dossier: Path) -> Stage | None
def set_stage(dossier: Path, stage: Stage) -> None      # rewrites one header line
def save_edited(draft: Path) -> Snapshot               # `skeleton-edited`, reused when it matches
def newest_skeleton(draft: Path) -> Snapshot | None
```

- [ ] Failing tests, one for each: every row of the design's stage table; every
  refused transition; `skeleton` refused on a gate failure, on no points and on
  an unsupported point; `expanding` with an uncertain pair or an unparsed
  paragraph writes nothing and exits 1; cuts are appended to `steering.md` under
  a dated `## Cut from the skeleton`, with citekeys **not** in backticks;
  `expanding` twice writes once; a missing skeleton snapshot is refused;
  `stamp` moves `expanding` to `draft`, writes `revised` after a revision marker
  and `draft` without one, refuses `skeleton-planned` and `skeleton`, and refuses
  a leftover marker except `**Your result:**`; a rollback brings the stage back.
- [ ] Implement `_stage.py`, then the verb `draft dossier stage DRAFT
  skeleton|expanding`.
- [ ] `dossier init --skeleton`: sets `skeleton-planned`. Allowed with `--title`
  and on an existing dossier whose draft is missing or holds only a title and
  headings. Refused for other genres, naming the three.
- [ ] `status` prints the stage and the next command; `status --steps` shows
  `drafted`, `references`, `rendered` and `stamped` as pending while the stage is
  in `UNWRITTEN`, and the payload carries `stage`.
- [ ] `draft unit accept` and `accept-many` refuse an `UNWRITTEN` draft.
  `draft render` adds one note. Policy rows: `points` read, `points --settle`
  and `stage` as `stamp` has. Schemas. Commit.

### Task 3: The outline's own edits

**Files:** create `core/draft/dossier/_outline_rename.py`,
`_outline_drop.py` and their CLI modules; modify `_points_command.py` and
`_status.py` for the mismatch, and the module that reports `BareCitekey`.

**Produces:** `heading_mismatches(draft) -> list[HeadingMismatch]` with
`outline`, `draft` (or `None`) and `reason`; verbs `draft dossier
rename-heading DRAFT --from OLD --to NEW [--apply]` and `draft dossier
drop-pick DRAFT --heading H --citekey K --digest D [--apply]`. `D` is the
first twelve hex digits of the span's SHA-256, which `dossier outline --json`
gains as each pick's `digest`.

- [ ] Failing tests: only the heading changes and everything under it is byte
  for byte the same; `figures (<old>):` lines of `evidence.md` follow; each
  refusal in the design; a comment that holds the heading is left alone; CRLF is
  kept; the right pick goes when two share a paper; an emptied `picks:` label
  goes too; a dry run writes nothing; mismatch pairing by shared points, then by
  position and shared citekeys, and no pair when neither fits.
- [ ] Implement over `_outline_add.py`'s `_live` and `_section`. Policy:
  `--apply` is `_HUMAN` for both.
- [ ] `draft style` skips skeleton marker lines. Schemas. Commit.

### Task 4: The skills

**Files:** create `.claude/skills/skeleton-writer/SKILL.md` and
`.claude/skills/skeleton-expander/SKILL.md` with their harness copies; modify
`.claude/skills-common/references/genre-steps.md` §4, `draft-reviser`,
`survey-writer`, `textbook-chapter-writer`, `thesis-chapter-writer`.

- [ ] Failing test `tests/test_skill_skeleton.py`: every file and every bold step
  title in the expander's genre table exists in the skill it names; both skills
  name `dossier stage`; `skeleton-writer` never names `draft render` or
  `dossier stamp` as a step to run; `stage expanding` comes before every other
  command in the expander.
- [ ] Write both skills from the design's sections, each step ending on "Done
  when". `skeleton-writer`'s last step says the run is finished and names what
  not to do next.
- [ ] §4 gains the design's table of brief, claim, query, pick and point, and
  what to do with a `brief:`.
- [ ] `draft-reviser`: the routing row and the renamed-heading finding. The three
  genre skills: one line each in "When to invoke". Raise a size cap only with
  its reason. Update every list of skills a test reads. Commit.

### Task 5: The webapp

**Files:** routes in `chitragupta/webapp/_routes/` for `points`, `stage`,
`rename-heading`, `drop-pick` and `init`'s `skeleton`; parity cases. In
`frontend/src/`: `workspace/catalogue.ts`, a `skeleton/` folder (strip, step
view, record view), `cards/skeleton/`, `outline/OutlinePane.vue`,
`landing/new/`, `workspace/prep.ts`, a `Revise` form beside
`cards/feedback/FeedbackAsk.vue`.

Follow the wireframes in `wireframes/proposals/skeleton-draft/` on the
`issue-assets/webapp-layout` branch.

- [ ] Routes and parity first, with `pytest tests/webapp tests/feature-parity`.
- [ ] A person's **Expand** calls a route that runs `save_edited` and only then
  returns; the request is filled in after it succeeds. Disabled while the buffer
  is dirty.
- [ ] Outline's empty state: **Start from the draft's headings** and **Start
  empty**; the old Skeleton step leaves the catalogue and `?step=skeleton`
  opens the new one.
- [ ] Content shows "The full draft is not written yet" while the stage is
  `UNWRITTEN`, and Skeleton shows the `skeleton-edited` snapshot read-only after.
- [ ] Cards, their buffer edits, and the drop-pick confirmation.
- [ ] New-draft choice, for the three genres only; `handRequest` names
  `skeleton-writer` for a planned draft, with the `-opencode` name there.
- [ ] Revise form, two choices, two skills.
- [ ] Vitest for each, one end-to-end test (`e2e/skeleton.test.ts`): create,
  edit, settle, expand twice, rename a heading. `npm run size`. Commit.

### Task 6: Documentation, version, pull request

- [ ] `docs/GENRE.md`, `SKILL-STRUCTURE.md`, `DOSSIER.md`, `CLI.md`,
  `ARCHITECTURE.md`'s skill count, the webapp help, `INSPIRATION.md`'s credit,
  #1491's row in `AUTHORSHIP.md` and the roadmap.
- [ ] MINOR version, changelog conventions, the full suite, the linters, a
  fresh whole-branch review, then the PR. Its body says what was not measured.

## How it was built

Built on 2026-12-24 as version 9.45.0, for #1491. What differs from the plan:

- **Policy rows 153 to 160.** They were built as 149 to 156. `main` had by
  then given 149 to 152 to `draft preferences`, so they moved.
- **No skill-bench**, by the owner's decision. How reliably an agent follows
  the two skills, on any harness, is not measured.
- **One trial, in two parts**, on 2026-12-24 on the sample project:
  `skeleton-writer`, then `skeleton-expander` on the skeleton after it was
  edited. It changed the following:
  - the skills say when to leave `--collection` out, what `--origin` and
    `--section` to pass, where an unused pick is recorded, and where the
    genre's opening material goes in a skeleton;
  - the expander asks in chat before it renames an outline heading, since not
    every session shows an approval prompt. It may write a weaker version of a
    point when a source supports only that, and it names the picks no
    remaining point uses;
  - `draft render` no longer calls a finished expansion a skeleton;
  - `dossier points` lists each `**Not grounded:**` and `**Unused pick:**`
    line under a heading of its own, so its count matches its lists.
- **`skeleton-expander` lists the author's wording preferences**, as every
  skill that writes prose has done since #1489.
