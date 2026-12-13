# New draft: Simple / Advanced dialog, opened on the draft page

Status: **built** (v9.15.0). Written 2026-12-12 (revised the same
day: extend `dossier init`; empty-only outline rule), for
[issue 1469](https://github.com/prasadtalasila/chitragupta/issues/1469).
On the way: the docs sweep for the outline rule was wider than Task 1
planned; policy rows 111 and 112 were added; the `--prepare` loader lives
in core; the dialog navigates through `draftLocation`; the draft page
fetches the draft text once more to tell a title-only draft; row 112 is
in the census as a field of row 111's route; and the strip now hides only
when the agent writes this draft, not any draft.

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Written for** whoever builds the new **Start a draft** dialog and the
core command behind it. **It assumes**
[DEVELOPER-AGENTS.md](../DEVELOPER-AGENTS.md),
[docs/CODE-STANDARDS.md](../docs/CODE-STANDARDS.md),
`chitragupta/core/draft/dossier/_init_style.py` (what `dossier init`
does today) and `chitragupta/webapp/_routes/style_authored.py` (the
authored-route pattern this copies). **Not covered here:** picking
evidence inside the dialog, learning a style from a draft's own prose, or
any change to a genre skill's process (only the outline rule's sentence in
`genre-steps.md` changes).

**Goal:** Home's **Start a draft** dialog gets a **Simple** tab (Title,
What is it about?, File) and an **Advanced** four-step wizard (Basics →
Reader & scope → Argument → Outline + Options). Both create the draft and
its dossier in one confirmed call and open the draft page with the agent
unbound. The person presses **Hand to agent** when they are ready.

**Architecture:** `dossier init` gains options instead of a sibling
command. Passing `--title` puts it in **create mode**: it refuses a draft
or dossier that already exists, validates every input before it writes
anything, then writes the draft file, the dossier with the outline, style
and figure options, `scope.md`'s fields and `outline.md`'s sections, and
records the topic in `steering.md`. If a write fails partway, it removes
what it created. Without `--title`, `init` behaves exactly as today: it
creates only missing files and is safe on an existing dossier, which the
genre skills rely on. One new authored route,
`POST /api/draft/dossier/init/draft`, calls it in-process. Separately,
`outline.md`'s shape rule relaxes: a section is refused only when it is
empty (no brief, claim, queries or picks). The
front end replaces `NewDraftDialog.vue`'s agent claim with that route and
a route push. On the draft page, a step strip guides the person until the
draft has prose. **Hand to agent** on a draft that has only its title
fills the genre request it fills today.

**Tech Stack:** Python core + argparse CLI leaf + FastAPI authored route,
Vue 3 + Pinia + shadcn-vue. No new dependency.

**Spec (the owner's decisions, 2026-12-11 / 12):**

- Design 2: a stepper dialog. Evidence is picked on the existing
  **Prepare › Retrieval** page, not in the dialog.
- **Create draft** = create the file + dossier init + open the draft
  page. The agent is never bound by the dialog.
- Style sources: **Collection**, **Papers** (ledger search, no
  typed citekey) and **Same as a draft** (re-measure that draft's
  `style.md` `papers:`). Hidden for a digest.
- Figure conventions: a checkbox, shown only for survey, thesis chapter
  and textbook chapter. Plus a toggle under **Dossier** for later.
- **Extend `dossier init`**, don't add `draft dossier new` (2026-12-12).
- **An outline section is refused only when it is empty**: no brief, no
  claim, no queries (and no picks, which already count). This applies to
  `outline.md` everywhere, not only to the wizard (2026-12-12).
- One PR for the issue. Its last commit carries the single MINOR bump
  (9.12.0 → 9.13.0 or whatever `main` is at, +1 minor).

## Global Constraints

- No citekey is ever typed, guessed or rewritten. Every style paper
  reaches the core as a key the ledger returned, and the core re-checks
  each one through `resolve_papers`.
- A refused Create leaves **no** file and **no** dossier behind.
- The core never writes `scope.md`'s argument fields on its own; it
  writes only what the person typed, verbatim (`_argument.py`'s
  contract).
- Minimal comments, none in tests (house style).
- 100% line and branch coverage, Python and front end.
- The webapp is hidden-flag-free here: it ships visible.
- Disabled actions never show issue or PR numbers.

## Review Focus

1. **Collection with an unparsed paper.** Expect the picker to flag it
   before Create, and the core to refuse with nothing written (Task 2
   test `test_create_refuses_unparsed_style_paper_and_writes_nothing`).
2. **File or dossier already exists.** Expect a refusal naming the
   path, with nothing written. The person goes to Continue instead
   (Task 2 `test_create_refuses_existing_draft`, `..._existing_dossier`).
3. **Same as a draft whose papers have since left the corpus.** Expect
   the same refusal as a bad key, naming the key (Task 2
   `test_style_like_rechecks_every_paper`).
4. **Outline row with only a heading.** Expect the wizard's Create to
   stay disabled with a line saying why, and the core to refuse it too.
   A row with only queries is accepted and `dossier outline --check`
   passes on it (Task 1 `test_queries_only_section_passes`, Task 2
   `test_create_refuses_empty_section`, Task 5 dialog test).
5. **A `.tex` draft.** Expect the first line to be `\section{<Title>}`,
   not `# <Title>` (Task 2 `test_create_tex_title_line`).
6. **A skill calling plain `dossier init` on a dossier the wizard made.**
   Expect it to change nothing the person typed (Task 2
   `test_plain_init_after_create_changes_nothing`).

---

## File structure

| File | Responsibility |
| --- | --- |
| `chitragupta/core/draft/dossier/_outline.py` (modify) | A section is a problem only when it declares nothing at all |
| `chitragupta/core/draft/dossier/_create.py` (modify) | `_OUTLINE_TEMPLATE`'s comment states the new rule |
| `chitragupta/core/draft/dossier/_init_style.py` (modify) | `build_dossier_init` gains the create-mode options; `INIT` gains their flags |
| `chitragupta/core/draft/dossier/_init_create.py` (create) | Create mode: validation, atomic write, roll-back |
| `chitragupta/core/draft/dossier/_scope_fill.py` (create) | Write the reader, covers, does-not-cover and argument fields into a fresh `scope.md` |
| `chitragupta/core/draft/dossier/_outline_write.py` (create) | Render sections to `outline.md` text |
| `chitragupta/core/draft/dossier/__init__.py` (modify) | `DossierEntry.style: str \| None` in `dossier list` |
| `chitragupta/cli/draft/_dossier_writes.py`, `dossier.py` (modify) | The new `init` flags |
| `chitragupta/webapp/_routes/init_draft_authored.py` (create) | `POST /api/draft/dossier/init/draft`, `POST /api/draft/dossier/figure-conventions` |
| `chitragupta/webapp/_routes/authored_views.py` (modify) | Two `_asks` rows |
| `frontend/src/landing/NewDraftDialog.vue` (rewrite) | Tabs, stepper, Create |
| `frontend/src/landing/new/` (create) | `BasicsStep.vue`, `ScopeStep.vue`, `ArgumentStep.vue`, `OutlineStep.vue`, `StylePicker.vue`, `newDraft.ts` (form state → request body) |
| `frontend/src/workspace/PrepStrip.vue` (create) | The step strip |
| `frontend/src/workspace/DraftToolbar.vue` (modify) | Hand to agent fills the genre request for a title-only draft |
| `frontend/src/workspace/catalogue.ts` (modify) | `figure-conventions` step under Dossier |
| Docs (modify) | See Tasks 1 and 7 |

---

### Task 1: An outline section is refused only when it is empty

**Files:**

- Modify: `chitragupta/core/draft/dossier/_outline.py` (`_Parser.finish`, the
  `parse` docstring), `chitragupta/core/draft/dossier/_create.py`
  (`_OUTLINE_TEMPLATE`: "A section needs at least a brief, a claim or a
  queries: list")
- Modify docs that state the old rule: `docs/CLI.md` (the `outline` row),
  `docs/DOSSIER.md` (§ `outline.md`), `docs/DESIGN.md` (§ "What is declared
  instead": add a **queries** row — not in the draft; the pipeline retrieves
  with them and writes the section from what it finds),
  `.claude/skills-common/references/genre-steps.md` (line ~150), and the one
  sentence in each of `docs/WRITE-A-SURVEY.md`,
  `docs/WRITE-A-THESIS-CHAPTER.md`, `docs/WRITE-A-TUTORIAL.md`,
  `docs/WRITE-A-TEXTBOOK-CHAPTER.md`. The owner approved these WRITE-A-*
  edits on 2026-12-12; change only the rule's sentence there.
- Test: `tests/core/draft/test_dossier_outline.py`,
  `tests/cli/draft/test_dossier_outline.py` (extend)

**Interfaces:**

- Problem text, exactly: `nothing declared: no brief:, claim:, queries: or
  picks:`.

- [ ] **Step 1: Failing tests:** `test_queries_only_section_passes` (no
  problem, `queries == ["q"]`), `test_empty_section_still_refused` (the exact
  text above), and the CLI `--check` exit 0 for a queries-only outline.
- [ ] **Step 2: Run** `python -m pytest tests/core/draft/test_dossier_outline.py
  tests/cli/draft/test_dossier_outline.py tests/core/draft/test_dossier_picks.py
  tests/core/draft/test_dossier_reads.py -q`. Expected: the new tests FAIL; old
  ones pinning the old text FAIL until updated.
- [ ] **Step 3: Implement**: add `and not section.queries` to the condition and
  update the text, then update the pinned strings in those four test files.
- [ ] **Step 4: Run** the same command. Expected: PASS.
- [ ] **Step 5: Commit** `Accept an outline section that declares only queries
  (#1469)`.

### Task 2: `dossier init` create mode

**Files:**

- Create: `chitragupta/core/draft/dossier/_init_create.py`, `_scope_fill.py`,
  `_outline_write.py`
- Modify: `chitragupta/core/draft/dossier/_init_style.py`,
  `chitragupta/core/draft/dossier/__init__.py` (`DossierEntry.style`)
- Test: `tests/core/draft/test_dossier_init_create.py`

**Interfaces:**

- Produces:

```python
class NewSection(TypedDict):
    heading: str
    brief: str
    claims: list[str]
    queries: list[str]

class NewScope(TypedDict, total=False):
    reader: str
    covers: str
    does_not_cover: str
    language: str            # BCP-47; absent = "settle later"
    condition: str
    consequence: str
    question: str
    key_terms: list[str]
    objections: list[tuple[str, str]]   # (objection, section heading)

def build_dossier_init(
    draft: str, genre: str, *,
    outline: bool = False,
    style_from: str | None = None,
    figure_conventions: bool = False,
    title: str | None = None,            # set = create mode
    topic: str = "",
    scope: NewScope | None = None,
    sections: list[NewSection] | None = None,
    style_like: str | None = None,
) -> DossierInitPayload: ...

class DossierInitPayload(...):           # existing fields, plus:
    draft_created: str | None            # the draft path in create mode, else None
    figure_conventions: bool

def create(draft: Path, genre: str, title: str, ...) -> list[Path]: ...   # _init_create.py
def fill_scope(draft: Path, scope: NewScope) -> None: ...                  # _scope_fill.py
def outline_text(sections: list[NewSection]) -> str: ...                   # _outline_write.py
def style_spec_of(other_draft: str) -> str: ...  # _init_create.py; comma-joined style.md papers
```

- Rules: `topic`, `scope`, `sections` and `style_like` without `title` are a
  `UsageRefused` ("--topic, --prepare and --style-like need --title"). In
  create mode, `outline` is implied by non-empty `sections`.
- Consumes: `init`, `init_styled`, `check_genre`, `switch_on`,
  `set_language`, `learnt_from`, `read_doc`, `parse` (Task 1's rule, for
  validating the sections before writing).

- [ ] **Step 1: Write the failing tests** in
  `tests/core/draft/test_dossier_init_create.py`, against the fake ledger
  fixture the style tests use. Use citekeys that fixture already defines;
  never invent one.

```python
def test_create_writes_title_dossier_and_topic(tmp_project):
    out = build_dossier_init("content/drafts/x/survey.md", "survey", title="Twins", topic="battery health")
    assert Path("content/drafts/x/survey.md").read_text() == "# Twins\n"
    assert "- Topic: battery health" in (Path(out["dossier"]) / "steering.md").read_text()
    assert out["draft_created"] == "content/drafts/x/survey.md"

def test_create_tex_title_line(tmp_project):
    build_dossier_init("content/drafts/x/ch.tex", "thesis-chapter", title="Twins")
    assert Path("content/drafts/x/ch.tex").read_text() == "\\section{Twins}\n"

def test_create_fills_scope_verbatim(tmp_project): ...
    # reader/covers/does_not_cover under their ## headings, comments kept;
    # argument_fields(draft) == ArgumentFields("c", "q2", "q", ("a", "b"), (Objection("o", "Model types"),))
def test_create_writes_outline_that_parses(tmp_project): ...   # headings, briefs, claims, queries round-trip; no problems
def test_create_accepts_queries_only_section(tmp_project): ...
def test_create_refuses_empty_section(tmp_project): ...        # DossierError; nothing on disk
def test_create_refuses_existing_draft(tmp_project): ...       # Conflict naming the path
def test_create_refuses_existing_dossier(tmp_project): ...
def test_create_refuses_unparsed_style_paper_and_writes_nothing(tmp_project): ...
def test_create_refuses_figure_conventions_for_tutorial(tmp_project): ...
def test_create_refuses_style_for_digest(tmp_project): ...
def test_create_refuses_both_style_from_and_style_like(tmp_project): ...
def test_style_like_rechecks_every_paper(tmp_project): ...    # other draft's paper gone from ledger -> refused
def test_style_like_without_style_md_refused(tmp_project): ...
def test_create_options_without_title_refused(tmp_project): ...
def test_create_rolls_back_when_a_write_fails(tmp_project, monkeypatch): ...
    # fill_scope raises OSError; draft file and dossier dir are gone afterwards
def test_language_given_wins_over_style_dialect(tmp_project): ...
def test_plain_init_after_create_changes_nothing(tmp_project): ...  # every file byte-identical
def test_dossier_list_reports_style_source(tmp_project): ...  # entry["style"] == 'citekeys (2 papers)' / None
```

- [ ] **Step 2: Run** `python -m pytest
  tests/core/draft/test_dossier_init_create.py -q`. Expected: FAIL
  (`TypeError: unexpected keyword argument 'title'`).
- [ ] **Step 3: Implement.** `build_dossier_init` hands off to `create` when
  `title` is set; the plain path is untouched. Order inside `create`:
  1. Validate everything: the draft and dossier don't exist; `check_genre` if
     figures are on; not both style options; `style_like` → `style_spec_of`;
     `learnt_from(spec)` (this refuses bad, missing or unparsed keys);
     `parse(outline_text(sections))` has no problems.
  2. Write the draft title line, `mkdir`-ing its parent only if missing.
     Record each created path.
  3. `init_styled(...)` if a style was given, else `init(...)`, with
     `outline=bool(sections)`.
  4. `fill_scope`, then write `outline_text(sections)` over the template, then
     `set_language` if given, then `switch_on` if figures, then append a dated
     `- Topic: <topic>` entry to `steering.md`.
  5. On any exception after step 2, delete what step 2 created and the dossier
     directory if this call created it, then re-raise.

  `outline_text` keeps `_OUTLINE_TEMPLATE`'s leading comment, then per section
  writes `## <heading>`, `brief:` if set, each `claim:` if set, and `queries:`
  with `- <q>` lines if set.
- [ ] **Step 4: Run** the same command plus `python -m pytest tests/core/draft
  -q -k "dossier or style"`. Expected: PASS, nothing regressed.
- [ ] **Step 5: Commit** `Let dossier init create the draft and fill a
  prepared dossier with --title (#1469)`.

### Task 3: CLI flags on `chitragupta draft dossier init`

**Files:**

- Modify: `chitragupta/cli/draft/_dossier_writes.py` (`ARGS["init"]`,
  `render_init`), `chitragupta/cli/draft/dossier.py` (parser),
  `INIT` in `_init_style.py`
- Test: `tests/cli/draft/test_dossier_init_create_cli.py`

**Interfaces:**

- CLI: `draft dossier init <draft> --genre G [--outline] [--style-from SPEC |
  --style-like DRAFT] [--figure-conventions] [--title T [--topic S]
  [--prepare FILE.json]] [--json]`
- `--prepare` JSON: `{"scope": NewScope, "sections": [NewSection]}`, keys
  exactly Task 2's TypedDict fields. An unknown key is a usage error.
- `render_init` adds a first line `Created <draft>.` in create mode.

- [ ] **Step 1: Failing tests:** `test_init_title_human_output`,
  `test_init_prepare_file` (scope and outline written),
  `test_init_unknown_prepare_key_is_usage_error` (exit 2),
  `test_init_topic_without_title_is_usage_error` (exit 2),
  `test_init_json_matches_payload`, and the existing `init` CLI tests still
  pass unchanged.
- [ ] **Step 2: Run** `python -m pytest
  tests/cli/draft/test_dossier_init_create_cli.py tests/cli/draft -q -k init`.
  Expected: the new tests FAIL (`unrecognized arguments: --title`).
- [ ] **Step 3: Implement** the flags, the args lambda and the render line.
- [ ] **Step 4: Run** it plus `python -m pytest tests/feature-parity -q`.
  Expected: PASS.
- [ ] **Step 5: Commit** `Add --title, --topic, --prepare and --style-like to
  dossier init (#1469)`.

### Task 4: Webapp routes

**Files:**

- Create: `chitragupta/webapp/_routes/init_draft_authored.py`
- Modify: `chitragupta/webapp/_routes/authored_views.py`, the router
  registration that lists `style_authored.ROUTES`
- Test: `tests/webapp/test_webapp_init_draft_routes.py`

**Interfaces:**

- `POST /api/draft/dossier/init/draft`, body model `InitDraftBody(OnDraft)`:
  `genre: Literal[GENRES]`, `title: Text`, `topic: str = ""`, `scope:
  NewScopeBody | None`, `sections: list[NewSectionBody] = []`, `style_from:
  Text | None`, `style_like: Text | None`, `figure_conventions: bool = False`.
  Text lengths capped with the existing `Text` / `MAX_NOTE` constraints. It
  calls `build_dossier_init` with `title` set.
- Confirmation: "Create the draft?" — "This creates `{draft}` and its dossier
  for a {genre}{, with a learnt style}{, with figure conventions}. Nothing goes
  to the agent."
- `POST /api/draft/dossier/figure-conventions`, body `{draft}`: calls
  `build_dossier_init(draft, recorded_genre, figure_conventions=True)`, safe on
  an existing dossier. Confirmation "Switch on figure conventions?".
- Both `watched`; `_asks` rows with leaf `draft dossier init`.

- [ ] **Step 1: Failing tests** (copy `test_webapp_style_routes.py`'s harness):
  `test_init_draft_route_asks_then_creates`,
  `test_init_draft_route_refusal_writes_nothing`,
  `test_init_draft_route_rejects_unknown_key` (a `style_from` key not in the
  ledger → 4xx with the core's message),
  `test_figure_conventions_route_switches_on`,
  `test_figure_conventions_route_refuses_tutorial`.
- [ ] **Step 2: Run** `python -m pytest
  tests/webapp/test_webapp_init_draft_routes.py -q`. Expected: FAIL (404).
- [ ] **Step 3: Implement** the two `AuthoredRoute`s and register them.
- [ ] **Step 4: Run** it plus `python -m pytest tests/webapp -q -k "authored or
  route or parity"`. Expected: PASS.
- [ ] **Step 5: Commit** `Add the create-draft and figure-conventions routes
  (#1469)`.

### Task 5: The dialog

**Files:**

- Rewrite: `frontend/src/landing/NewDraftDialog.vue`
- Create:
  `frontend/src/landing/new/{BasicsStep,ScopeStep,ArgumentStep,OutlineStep,StylePicker}.vue`,
  `frontend/src/landing/new/newDraft.ts`
- Modify: `frontend/src/landing/genres.ts` (expose `figures: boolean`, `style:
  boolean` per genre)
- Test: `frontend/tests/landing-dialog.test.ts` (extend),
  `frontend/tests/new-draft-pure.test.ts` (create)

**Interfaces:**

- `newDraft.ts`: `type NewDraftForm = {...}`, `requestBody(form, genre):
  NewDraftBody`, `blockers(form, genre, step): string[]`. These are the
  plain-language reasons Create or Next is disabled, for example "Model types
  is empty: give it a brief, a claim or a query".
- The dialog posts with `confirmThen("/api/draft/dossier/init/draft", body, { action:
  "Create draft" })`. On success, `router.push` to `/draft/<path>`: Simple with
  no step query, Advanced with the step query that `draftLocation` maps to
  **Prepare › Retrieval**.
- `StylePicker.vue`:
  - **Collection** lists `GET /api/corpus/ledger?collections=true`. It shows
    parsed/total counts and a warning when they differ.
  - **Papers** searches `GET /api/corpus/ledger?find=…`. Rows whose status isn't
    parsed are disabled, and there is no free-text key input. It emits
    `style_from` as the picked keys, comma-joined.
  - **Same as a draft** lists `dossier list` entries whose `style` is set, and
    emits `style_like`.
- Copy, exactly: tabs "Simple" / "Advanced"; steps "1 Basics", "2 Reader &
  scope", "3 Argument", "4 Outline"; description "Nothing goes to the agent
  until you hand it over."; button "Create draft".

- [ ] **Step 1: Failing tests.**
  - Pure: `requestBody` maps every field. `blockers` names an empty section
    (no brief, claim or query), an empty title and an empty file; a
    queries-only section is not a blocker. The style option is hidden for a
    digest, and figures are hidden for tutorial, deep research and digest.
  - DOM: Simple Create posts once and pushes `/draft/...`, and **never calls
    `agent.claim`**. Advanced Next/Back keeps the typed values. Papers mode
    offers no text input that becomes a key. An unparsed row is disabled. A
    refusal shows in the dialog's alert and does not navigate.
- [ ] **Step 2: Run** `cd frontend && npx vitest run
  tests/landing-dialog.test.ts tests/new-draft-pure.test.ts`. Expected: FAIL.
- [ ] **Step 3: Implement.** The outline step's table has four columns:
  Section, Brief, Claims and Queries, one claim or query per line. Only an
  all-empty row blocks Create.
- [ ] **Step 4: Run** the same tests plus `npx vue-tsc --noEmit` and `npx vitest
  run --coverage tests/landing*`. Expected: PASS at 100%.
- [ ] **Step 5: Commit** `Replace the new-draft dialog with Simple and Advanced,
  opening the draft page (#1469)`.

### Task 6: Draft page: step strip, Hand to agent, figure toggle

**Files:**

- Create: `frontend/src/workspace/PrepStrip.vue`
- Modify: `frontend/src/screens/DraftWorkspace.vue` (mount the strip),
  `frontend/src/workspace/DraftToolbar.vue`,
  `frontend/src/workspace/catalogue.ts`
- Test: `frontend/tests/workspace-prep-strip.test.ts` (create),
  `frontend/tests/workspace-toolbar.test.ts` (extend),
  `frontend/tests/steps-pure.test.ts` (extend)

**Interfaces:**

- `PrepStrip` props `{ draft: string; marks: Set<string>; titleOnly: boolean;
  bound: boolean }`.
  - It shows only when `titleOnly && !bound`.
  - Steps and ticks: Basics (always ✓), Scope (`scope`), Outline (`outline`),
    Pick evidence (`evidence`), Hand to agent.
  - Each label links to its step. "Hand to agent" calls the toolbar's `hand()`.
- `titleOnly` is true when the draft text, after its title line and blank lines
  are stripped, is empty. It's computed from the text the page already loads.
- `DraftToolbar.hand()`: after a successful `agent.claim` on a title-only draft,
  call `useFillPrompt()` with `Start a ${label} in ${draft} with the ${skill}
  skill. Topic: ${topic}.` The genre comes from `scope.md`, the topic from
  `steering.md`'s `- Topic:` entry (read via `GET /api/draft/dossier/file`), and
  the label and skill from `GENRES`. Nothing is sent.
- `catalogue.ts`: `step("figure-conventions", "dossier", "Figure conventions",
  "runs", ["POST /api/draft/dossier/figure-conventions"])`.

- [ ] **Step 1: Failing tests.**
  - The strip is hidden once the draft has prose, and hidden while the agent is
    bound.
  - Ticks follow the marks.
  - Hand to agent on a title-only draft fills the prompt with the exact string
    above. On a draft with prose it does not fill the prompt.
  - The Figure conventions step posts through its confirmation.
- [ ] **Step 2: Run** `cd frontend && npx vitest run
  tests/workspace-prep-strip.test.ts tests/workspace-toolbar.test.ts
  tests/steps-pure.test.ts`. Expected: FAIL.
- [ ] **Step 3: Implement.**
- [ ] **Step 4: Run** the same tests plus `npx vitest run --coverage`. Expected:
  PASS at 100%.
- [ ] **Step 5: Commit** `Guide a new draft on its page until it is handed to
  the agent (#1469)`.

### Task 7: Docs, help bundle, version

**Files:**

- Modify: `docs/web/WRITING-A-DRAFT.md` (Steps 1–4: Simple, Advanced, Create
  opens the page, Hand to agent; drop "the webapp has no New dossier button"),
  `docs/web/QUICKSTART.md`, `docs/CLI.md` (the new `init` flags), the
  terminal twin `docs/WRITING-A-DRAFT.md` only if `test_docs_web_twins.py`
  demands it, `pyproject.toml` (MINOR bump), this plan's outcome line.
- Screenshots: re-shoot the dialog and the strip at desktop and narrow width
  with chrome-headless-shell, into `docs/images/web/`.

- [ ] **Step 1: Run** `python -m pytest tests/test_docs_web_twins.py
  tests/test_docs_pins.py -q` after editing. Expected: PASS.
- [ ] **Step 2: Check** that the webapp help bundle stays under its size cap
  (`python -m pytest tests/webapp -q -k help`).
- [ ] **Step 3: Run** `bash scripts/check_local.sh`. Expected: green.
- [ ] **Step 4: Commit** `Document the new-draft dialog and bump to <next minor>
  (#1469)`.

## Builder's calls left open

- How `PrepStrip` reads the marks: reuse whatever `StepsSide.vue` already
  reads. Don't add a second fetch.
- The narrow-width layout of the outline table: stack its columns
  below 480 px, the container breakpoint `GenreCards.vue` uses.
