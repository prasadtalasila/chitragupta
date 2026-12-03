# WA-1.9: the draft-steps rail and the book subway (#1343)

Status: **design; written 2026-12-01, not yet approved**

Written on branch `1335-harness-approval-facts` (`39983d011`, whose
code matches `origin/main` at `0a9139079`, 7.5.2). It is the ninth of
thirteen plans written in sequence. It builds on
[plans/1336-shell-agent-pane.md](1336-shell-agent-pane.md) (the shell,
the stores, the Teleport pane hosts, `PaneHandle`, the `aria-disabled`
pattern), [plans/1337-paper-pane.md](1337-paper-pane.md) (`PaperReader`,
the executor, the `Refusal` handler, `tree_state`),
[plans/1338-corpus-pane.md](1338-corpus-pane.md) (`CorpusPane`, the
route convention, the parity tests),
[plans/1339-draft-scope.md](1339-draft-scope.md) (`agent.bind()`, the
scope route, the dossier-list route, `draft_paths`) and
[plans/1342-landing-explorer.md](1342-landing-explorer.md) (the screen
table in `shell/screens.ts`, `fit` in `layout/sizes.ts`, the
breadcrumb, the `printed` projection, `GET /api/draft/dossier/status`).
None is redefined; where a rule of theirs changes, it is named.

**Written for** whoever implements #1343, one PR at a time, and for the
owner, whose answers of 2026-12-01 to the two questions are recorded at
the end.

**Assumed:** #1335 to #1339 and #1342 are merged as their plans
describe, and #1276 generates a schema, a type and a validator for
every payload named here. The questions of those plans that matter
here are decided (owner, 2026-12-01):

- **#1342 Q1 (a)** and **Q2 (a)**: read views are options of existing
  tier-1 commands, and a WA-1 sub-issue builds the tier-1 route it
  needs ahead of #1269, which adopts it. This plan pulls six more
  routes forward on the same terms (D).
- **#1339 Q1 (c)** and **Q2 (a)**: opening an unwritten chapter binds a
  path that does not exist yet, `new: true`, with no rollback.
- **#1336 Q1 (a)** and **#1338 Q1 (a)**: the new keys join the Safari
  check made by hand on a Mac and recorded in the PR; `Ctrl+K` alone
  reaches search, and there is no `/` shortcut.

**Not covered here:** the write routes behind the disabled buttons
(#1270, #1272); what Pick writes (#1272); starting a book (`spec
init`, #1272); the topic view (#1277); `doctor`.

## Intent

A person opens a draft and sees its genre's steps as a checklist: each
step's sub-tasks, the commands they run, and which are done, current
or pending, as the core reads them from the dossier and the draft. A
person opens a book and sees its pipeline as a subway: the spec, the
first sign-off, each chapter with its own state, assembly and the
second sign-off. Every read action works. Every write action is drawn
in its final place, disabled, saying only that it is not yet available
in the webapp, and lights up later without moving anything.

## Decisions this plan builds on

Recorded in the issues and not reopened here.

1. **A3 checklist rail** for a draft: steps, sub-tasks, commands,
   marked done, current or pending; a `Sheet` with a 56px icon form at
   900–1199px; the draft's home screen below 900px (#1343; #1261,
   "Pages").
2. **D2 vertical subway** for a book: Spec, Sign-off 1, Chapters (each
   branching off), Assemble, Sign-off 2; chapter dots only at
   900–1199px; a bottom sheet below 900px (#1343; #1261).
3. **Opening a draft here switches the conversation to its scope**
   through #1339 (#1343).
4. **Read actions work**, on tier-1 commands: `draft dossier status`,
   `draft spec show` and `status`, `draft unit status`, `draft gate`,
   `review synthesis` without `--write` (#1343).
5. **Write actions are shown disabled**: render, redline, rerun agenda,
   accept finding, snapshot, sign the outline, accept a chapter,
   assemble. They keep their accessible name and say only "Not yet
   available in the webapp"; no tooltip, label or note names an issue
   or a PR (#1343; #1261, owner 2026-12-01).
6. **Nothing on these screens writes**; the agent can still do each
   write through its card, and a sign-off through the sign-off card
   (#1343; APPROVAL-MODEL.md).
7. **The browser computes no domain state** (#1343; #1274).
8. **The pane-width rules**: A3 and D2 have a 56px minimum, their icon
   form; the Agent width is shared (#1261, "Pane widths on every
   screen", rule 3). The wireframe's 64px subway strip yields to the
   issue's 56px.
9. **Every WA-1 PR is a PATCH**; the MINOR goes on the PR that closes
   \#1261 (#1261, owner 2026-12-01).

## A. Where the steps come from

No core function knows a genre's steps today. Each skill numbers its
own (`survey-writer/SKILL.md:61-286` has 0 to 17 and a 2a;
deep-research has seven phases), and `dossier status`
(`core/draft/dossier/_status.py:88-122`) reports files, counts,
retrieval cost, the outline's queries and the fingerprint, not steps.

**Options.**

- **(a)** A step table in `frontend/`, with the page deriving each state
  from the `dossier status` payload. Rejected: the page would decide
  that "evidence.md holds 12 blocks" means "scored", which is the
  domain judgement #1274 forbids, and the terminal would have no
  equivalent.
- **(b)** A new command, `draft steps <draft>`: a new tier-1 row,
  a 42nd read-allowlist entry and a 71st draft-session row. It changes
  the approved table's counts (B1) and the allowlist #1335 ships.
- **(c)** A read option on `draft dossier status`, `--steps`, whose
  builder is a new core module. Row 13 already covers `status` and
  its print options; `--steps` writes nothing, shares the entry
  `Bash(python -m chitragupta.draft dossier status:*)`, and only joins
  the row's bracketed list. No tier, entry or count changes.

**Chosen: (c).** It is #1342 Q1 (a)'s shape again: a view of a command
the agent can already run, so the agent and the terminal see the same
checklist. The owner confirmed it (Q1): no tier-table row is added.

**The table lives in the core.** `core/draft/dossier/_steps.py` (new,
standard library plus existing `core/draft/` modules) holds one tuple
per genre: six stages, each with its tasks, each task with a label, the
commands it runs, the skill step numbers it stands for, and the rule
that decides its state. `GENRES` (`dossier/__init__.py:32-40`) keys
it; `research-paper` has no writer skill, so it has no table, and its
payload says so (B).

**The skills stay the source of the steps.** A pytest test,
`tests/core/draft/dossier/test_steps_skills.py`, reads each genre's
`SKILL.md` and fails when a numbered step (`N. **`, or a `## Phase N`
heading for deep-research) is named by no task, when a task names a
step the skill lacks, or when a task's command does not appear in the
skill as `python -m chitragupta.<command>`. A skill edit that adds a
step fails CI until the table follows it.

## B. The steps payload and each state's source

`dossier status <draft> --steps` returns the `steps` view: one entry in
`dossiers`, as `--json` already prints one (`_status.py:175-176`).
`--steps` with `--all` is a `UsageRefused`, as `--all` with a draft is
(`_status.py:206-207`).

| Key | Holds |
| --- | --- |
| `draft`, `dossier`, `genre` | `draft_relpath`s; the recorded genre (`recorded_genre`, #1342 S1) or `null` |
| `known` | whether a table exists for the genre; with `false`, `reason` holds the core's sentence and `stages` is empty |
| `stages` | six, in order: `scope`, `evidence`, `outline`, `draft`, `check`, `output`, each `{id, label, state, commands, findings, tasks}` |
| `tasks` | each `{id, label, state, commands, skill_steps, evidence}`; `evidence` is the core's words for what decided the state |
| `current` | the first stage neither `done` nor `not_used`, or `null` |
| `drifted` | `Status.drifted` (`_status.py:61-63`) |
| `gate` | #1275's `GateFile` for the draft, or `null` with `gate_problem` |
| `agenda` | the last filed agenda: `{path, filed_at, older_than_draft, items}`, or `null` |

**Task states**: `done`, `pending`, `not_used` (an optional input is
absent), `unrecorded` (nothing on disk records it: a critique, a
reread, a prose check that prints only) and `unknown` (its source
refused, such as no ledger for the gate). **Stage states**: `not_used`
when every task is; `done` when each task is `done`, `not_used` or
`unrecorded` and one is `done`; then `current` for the first other
stage and `pending` after it. `unrecorded` never blocks: the rail
shows it as a hollow mark with "Not recorded by any file".

**The survey's table**, the model for the other five:

| Stage | Task | Commands | Steps | `done` when |
| --- | --- | --- | --- | --- |
| scope | Open the dossier | `draft dossier init` | 0 | `scope.md` present (`Status.files`) |
| scope | Record the language | `draft dossier init` | 0 | `language_of(draft)` is set (`style_language.py:12`) |
| evidence | Retrieve per sub-theme | `draft retrieve search --log` | 1, 2a, 3 | `retrieval_calls > 0` (`_status.py:115`) |
| evidence | Score candidates | `draft retrieve evidence`, `draft dossier check-evidence` | 2 | `evidence.md` holds a block |
| outline | Run the declared queries | `draft dossier outline --check`, `draft retrieve search --origin declared` | 1 | `outline.not_run` empty; `not_used` with no `outline.md` (`_status.py:120-121`) |
| outline | Cluster, and note disagreements | none | 4, 5 | `unrecorded` |
| draft | Write the sections | none | 6, 7, 9 | the draft exists with a heading (`Status.outline`) |
| draft | Map sections to citekeys | `draft dossier sections --citekeys --write` | 8 | `sections.md` has rows and `fingerprint.stale_section_rows` is empty |
| check | Critique against the evidence | none | 10 | `unrecorded` |
| check | Gate | `draft gate` | 11 | `gate.ok` |
| check | Prose check, verbatim scan | `draft style`, `review verbatim scan` | 15, 16 | `unrecorded` |
| check | Review agenda | `review agenda` | none | a filed agenda; `not_used` without one |
| output | References | `draft references` | 12 | a `References` heading in `Status.outline` |
| output | Render, evidence sidecar | `draft render`, `draft evidence` | 13 | `<rendered>/<stem>.pdf` exists and is newer than the draft (`render_output/_paths.py:17`) |
| output | Record steering | none | 14 | `unrecorded` |
| output | Stamp | `draft dossier stamp` | 17 | `fingerprint.recorded_digest` equals `current_digest` (`_draft_fingerprint.py:86-98`) |

The agenda task is agenda-reviser's, not the survey's, so its
`skill_steps` is empty and the test accepts that for it alone. The
check stage's `findings` is `len(agenda.items)`, the wireframe's "3
open".

**The other genres** map their skill steps to the same six stages;
each table repeats the survey's task rules and differs in labels and
step numbers:

| Genre | scope | evidence | outline | draft | check | output |
| --- | --- | --- | --- | --- | --- | --- |
| thesis-chapter | 0, 1 | 2, 3 | 2, 4 | 5 to 9 | 10, 11, 14, 15 | 12, 13, 16 |
| textbook-chapter | 0 to 2 | 3, 4 | 3 | 5 to 8, 10, 12 | 9, 11, 16, 17 | 13 to 15, 18 |
| tutorial | 1 | 6 | 2, 3, 6, 7 | 4, 5, 8 to 11 | 12, 13, 17, 18 | 14 to 16, 19 |
| deep-research | Phase 1 | Phase 2 | Phases 1, 3, 4 | Phase 5 | Phases 6, 7 | Phase 7 |
| digest | 0 | 1 to 3 | 1, 4, 5 | 6 to 9 | 10, 11, 15 to 17 | 12 to 14, 18 |

A step may sit in two stages where the skill does two things in it
(survey step 1 retrieves and checks the outline); the test asks that
every step be named at least once, not exactly once. The tutorial's
"Run it" (step 8) is `unrecorded`: no file records a run.

**Two reads that cross a layer.** The steps builder is in the drafting
layer, which never imports `core/review/` (#1342 B). So:

- **The gate** calls `citation_gate.check_document`
  (`citation_gate.py:222`) on the draft with the citable set, as
  `build_gate` does (`:296-324`); no ledger makes the task `unknown`
  with the refusal's message.
- **The agenda** is found by #1339's `draft_paths` (`review`, the
  mirror under `content/review/`) plus `<stem>.agenda.json`, read with
  `json` and its `items` copied unchanged. A test compares the path with
  `review.report_path(draft, "agenda", "json")`
  (`core/review/__init__.py:72-76`) for a top-level, a topic and a book
  draft. A file that is not an agenda payload is `agenda: null` with a
  note.

**The text view.** `cli/draft/_dossier_status.py` gains a checklist
renderer: one line per stage (`[x]`, `[>]`, `[ ]`, `[-]`) and an
indented line per task with its commands, so the terminal reads what
the rail draws.

## C. The book's data

The subway reads `draft spec status` (row 44) and `draft unit status`
(row 50). Neither says which chapter a unit belongs to, whether the
book is assembled, or which stop is current; the page may not work any
of that out.

**Additive keys** (no text output changes):

| Payload | Today | Gains |
| --- | --- | --- |
| `SpecStatusPayload` (`spec/_commands.py:73-79`) | `recorded`, `digest`; the verdict compares them (`:232-233`) | `state`: `signed`, `unsigned` or `changed` |
| `UnitRow` (`unit/_commands.py:52-55`) | `id`, `state`, `fingerprint` | `title`, `chapter` (`chapter_of`, `unit/__init__.py:146-156`), `draft` (`draft_path`'s `draft_relpath`, `:63-73`) |
| `UnitStatusPayload` (`:58-61`) | `units`, `accepted`, `orphaned` | `chapters`: `{id, title, state, units}` in outline order |

A chapter's `state` is the core's: `accepted` when every unit is;
`stale` when any is stale (`unit/__init__.py:210-228`); `unwritten`
when every unit is; `drafted` otherwise.

**The pipeline view**, `draft spec status <book> --pipeline`: one
payload holding the two documents whole, `spec` (as `spec status
--json`) and `units` (as `unit status --json`), plus:

| Stop | `state` | Source |
| --- | --- | --- |
| `spec` | `done`, `problems` | `read_parsed` (`spec/_read.py:38-42`); a parse refusal is caught here and its message becomes the stop's `detail`, so the subway still draws |
| `signoff_1` | `done`, `pending`, `changed` | `spec.state`; `changed` names `spec.chapters.moved` |
| `chapters` | `done`, `current`, `pending` | `units.accepted` of `len(units.units)`, as "1 / 5" |
| `assemble` | `blocked`, `ready`, `assembled`, `stale` | `blocked` until signed and every unit accepted; then `book.tex` in the book's rendered mirror (`_paths.py:17` on the book directory): absent `ready`; older than an acceptance record or a unit draft `stale`; else `assembled` |
| `signoff_2` | `unrecorded` | no command records it (`docs/book/ASSEMBLE.md`, step 8); the subway shows it as "not recorded", and `detail` says so (Q2) |

`current` is the first stop not `done` or `assembled`, else
`signoff_2`. `--pipeline` has its own text renderer, so the terminal
prints the subway as a list.

**The book list**, `draft spec status --all`: every `spec.md` under
`content/specs/`, each `{book, title, state}`, the `book` being the
`content/drafts/` path the spec mirrors (`spec/__init__.py:47-69`) and a
spec that fails to parse listed with `title: null` and `state:
problems`. The positional becomes optional; neither or both is a
`UsageRefused`, as in `dossier status`.

**Tier table.** `--pipeline` and `--all` print and write nothing, and
share row 44's entry; the row's bracketed list gains them. No tier,
entry or count changes, and no row is added (Q1, decided).

## D. The routes

\#1338's convention: `add_api_route` beside `/api/status` (`_app.py:23`),
arguments built by hand from bounded parameters, `await
_executor.call(...)` (#1337 C), #1337's refusal handler, and #1342's
`printed` projection where the CLI drops keys.

```text
GET /api/draft/dossier/status   #1342's route; new: steps=true
GET /api/draft/dossier/outline  ?draft=<path>&check=true    row 23
GET /api/draft/gate             ?draft=<path>               row 10
GET /api/review/synthesis       ?draft=<path>&unit=<u>      row 69
GET /api/draft/spec/status      ?book=<path>&pipeline=true | ?all=true
GET /api/draft/spec/show        ?book=<path>&unit=<id>      row 42
GET /api/draft/unit/status      ?book=<path>                row 50
```

- **Paths** are 1 to 512 characters and checked by #1339's
  `draft_problem` for a draft, and by "under `content/drafts/`, no
  `..`" for a book, before the core runs; a bad one is `422`.
- **`review synthesis`** never takes `write` or `formats`: passing
  neither keeps the write mode out, as #1338's search route keeps
  `log` out. `unit` is a `Literal` of the core's units.
- **`draft gate`** runs with no `CHITRAGUPTA_GATE_CALLER`, so
  `gate_liveness.observe` records nothing (tier table row 10).

Every row named is tier 1, and each consumer column already names
\#1269; #1269 adopts the routes with their parity and no-write tests,
as #1342 Q2 (a) has it adopt `dossier status`.

## E. Screens, routes and binding

Two rows join #1342's `shell/screens.ts`. Both screens show #1342's
status bar along the bottom, which `AppShell` renders on every screen
(1342 D):

| Route | Screen | ≥1200px | 900–1199px | <900px tabs | Storage |
| --- | --- | --- | --- | --- | --- |
| `/#/draft/<draft>?step=&paper=` | draft steps | rail, step body, Agent; Outline: rail, Corpus, Paper, Agent | rail icon form (full rail in a `Sheet`), step body, Agent; Outline: Corpus in #1336's drawer | Steps, Agent | `draft` |
| `/#/book/<book>?stop=&unit=` | book | subway, stop panel, Agent | subway icon form, stop panel, Agent | Book, Agent | `book` |

**The path segment is the payload's string**: `<draft>` is the
`draft_relpath` the dossier list or `UnitRow.draft` gave
(`content/drafts/survey-cosim.md`), declared `:draft(.*)`, so the page
never composes a domain path. `step` is a stage id, defaulting to the
payload's `current`; `paper` is a citekey in the Outline step.

**The workspace retires.** #1342 kept `/#/workspace` "linked from
nowhere" until this plan. Its three panes now live in the Outline step,
so S4 moves #1336–#1338's smoke tests there and `/#/workspace/:citekey?`
redirects to `/#/paper/<key>` or `/#/`. The Corpus pane takes an
`openPaper` prop: in the Outline step it sets `?paper=`, replacing
\#1342's `/#/workspace/<key>` link.

**Binding on open** (decision 3). Options: (a) bind on every arrival,
link and reload included: a URL would widen the scope with no click;
(b) never bind here; (c) bind on a person's click that opens the
screen, with #1342's confirmation, and offer it otherwise. **Chosen:
(c).** Continue (landing), Open chapter and a draft row open
`ConfirmBind.vue`: "Let the agent write `<draft>`" (calls
`agent.bind()`, then navigates) or "Open read-only" (navigates). A
`409` or `422` keeps the dialog open with #1342's words. Arriving by a
link, a reload or Back binds nothing; when the scope is not this draft,
a banner says "The agent may not write this draft." with the same
button. The book screen binds nothing: the book track is outside the
draft scope (tier table R5).

**Pane widths**, #1342 I's table extended:

| Screen | Pane | Default | Minimum | Below it |
| --- | --- | --- | --- | --- |
| draft | rail | 280px | 56px | the icon form |
| draft, Outline | Corpus | 260px | 200px | a strip |
| draft | step body, or Paper in Outline | the rest | 380px | never collapses |
| book | subway | 260px | 56px | the icon form |
| book | stop panel | the rest | 380px | never collapses |

**One rule added to `fit`.** The Outline step has four panes; with the
defaults it needs about 1,330px, so `fit` would drop a 1,200px shell to
the middle tier. A pane may declare `yields: "icon"`; before dropping a
tier, `fit` puts yielding panes into their icon form, in declaration
order, and only then drops. The rail and the subway yield. As in #1342,
the clamped form is used and never saved. Three handles at ≥1200px on
the four-pane step, two on the others' three panes, one at 900–1199px
(between the body and the Agent), none below.

*Reconciled with #1390 (#1385):* the tier comes from the panes'
minimums, a yielding pane's minimum being its icon form, so no saved
width drops a tier. At 1200px and up a yielding pane takes its icon
form while the clamped widths leave the flexible pane less than its
minimum; only then are the other panes' saved widths shrunk to fit, in
proportion, as #1390 does. The yield comes first because it changes no
width the person chose. At 900–1199px a yielding pane is always its
icon form.

## F. The A3 rail and the step bodies

| Path (`frontend/src/`) | Holds |
| --- | --- |
| `screens/DraftStepsScreen.vue` | the hosts, the banner, the breadcrumb ("Home ▸ `<name>` · `<genre label>`") |
| `steps/StepsRail.vue`, `StepItem.vue`, `TaskItem.vue` | the full rail |
| `steps/StepsIcons.vue` | the 56px icon form |
| `steps/StepBody.vue` | a stage's tasks, commands, evidence and actions |
| `steps/OutlineBody.vue` | Corpus and Paper hosts (#1338's `CorpusPane`, #1337's `PaperReader`) |
| `steps/marks.ts` | pure: state to icon and words |
| `api/steps.ts`, `stores/steps.ts` | the payload per draft, its four states, `refresh()` |

**The rail** is an `<ol>` in a `nav` labelled "Draft steps". Each stage
is a disclosure button (`aria-expanded`) with its number, label and
state in words ("Outline, current"), and `aria-current="step"` on the
payload's `current`. Its tasks are a nested `<ul>`, each with a mark and
its state as text, never colour alone; the open stage also shows "Runs:
`draft dossier outline` · `draft retrieve`" from the stage's
`commands`. The genre heading ("Survey · steps") comes from
`genres.json` (#1342 D). With `known: false` the rail shows the core's
`reason`.

**The icon form** lists the six numbers as buttons named as the full
rail names them; at 900–1199px, **Steps** (and a click on the strip)
opens the full rail in a left `Sheet`, which closes on `Esc` or a
choice and returns focus to the strip.

**Below 900px** the Steps tab is the checklist, as drawn, with
**Continue: `<task label>`** opening the current stage's body full
screen inside the tab, with ←. The Outline body there is #1338's
`CorpusList`; opening a paper shows the reader full screen, ← back.

**The step body** lists each task with its commands (each with a Copy
button, as #1342's Copy citekey), its state and `evidence`, then the
actions bar (H). The Check stage adds the agenda's count, its
`filed_at` and "The draft changed after this agenda was filed" when
`older_than_draft` says so; the gate's result is shown as the payload
carries it.

**States.** Loading, error (the core's `refusal.message`), offline (the
cached payload under #1337's "loaded earlier" line), and `no_dossier`
(#1342's words: "No dossier for this draft"). The store refreshes on
entry, on Status, and on each #1339 `gate` event for this draft, so a
bound draft's rail follows the agent's edits.

## G. The D2 subway

| Path (`frontend/src/`) | Holds |
| --- | --- |
| `screens/BookScreen.vue` | hosts, breadcrumb ("Home ▸ `<title>` · Book") |
| `book/Subway.vue`, `SubwayStop.vue`, `ChapterBranch.vue` | the full subway |
| `book/SubwayDots.vue` | the 56px icon form: stops and chapter dots |
| `book/StopPanel.vue`, `ChapterPanel.vue` | the middle pane |
| `api/book.ts`, `stores/book.ts` | the pipeline per book, its states |

**The subway** is a `nav` labelled "Book pipeline" holding an `<ol>` of
the five stops; Chapters holds a nested `<ol>` of chapters. Each stop
and chapter is a link setting `?stop=` (and `unit=`), named with its
state in words ("Chapter 2, Model types, drafted"); the payload's
`current` carries `aria-current="step"`, the selected one a visible
mark. Lines between stops are CSS borders on the list items, never an
SVG: no new keyboard model, which is why D3 was rejected.

**The stop panel.** Spec: title, the breakdown, `detail` on problems.
Sign-off 1: the state and the moved chapters. Chapters: the list with
each unit's state and fingerprint. Assemble: `detail`. Sign-off 2: "Not
recorded" and its `detail`. **A chapter** shows its title, the gate and
agenda chips and the six stage chips of its unit draft from the steps
route (one per unit, the first selected), and **Open chapter ▸**, which
opens `ConfirmBind` for `UnitRow.draft`.

**At 900–1199px** the icon form stays inline: stop dots, then a dot per
chapter, each a button named in full ("Chapter 2, Model types,
drafted"); a click selects it. **Below
900px** the Book tab is the subway with 44px rows; choosing a stop
opens a half-height bottom `Sheet` with that panel; `Esc`, ✕ or a swipe
closes it.

## H. Actions

One table, `actions/actions.ts`, holds every action these screens draw;
`actions/ActionButton.vue` renders one; the bar is
`actions/ActionsBar.vue`.

| Action | Where | Kind | Calls |
| --- | --- | --- | --- |
| Status | every stage, every stop | read | the steps or pipeline route again |
| Check outline | Outline | read | dossier outline `check=true`, shown in a `Sheet` |
| Gate | Outline, Draft, Check; a chapter; Assemble (on `book.tex`) | read | the gate route |
| Show agenda | Check; a chapter | read | none: the payload's `agenda.items`, in a `Sheet` |
| Synthesis | Check | read | the synthesis route |
| Spec status, Show outline | Spec, Sign-off 1 | read | spec status; spec show (tree, then a unit) |
| Snapshot | every stage | write | none yet |
| Render | Output | write | none yet |
| Redline | Output | write | none yet |
| Rerun agenda | Check | write | none yet |
| Accept finding | each item in Show agenda | write | none yet |
| Sign the outline | Sign-off 1 | write | none yet |
| Accept chapter | a chapter | write | none yet |
| Assemble | Assemble | write | none yet |

**A disabled write** is #1336's pattern: a `<button>` with
`aria-disabled="true"`, focusable, its label as its accessible name,
`aria-describedby` on a `Tooltip` whose only text is "Not yet available
in the webapp", a dashed border, and a click handler that does nothing.
No action names a command line, the agent, an issue or a PR.

**Lighting up later.** Options: (a) the server advertises live actions
in `/api/status`, but each needs its own handler and confirmation in the
page anyway; (b) hide until ready (rejected by the owner); (c) each entry
carries `ready: false` and `run: null`, and the PR that builds a route
sets `ready`, adds `run` and its confirmation. **Chosen: (c).**
`ActionButton` renders the same element, classes and slot for both
values, differing only in `aria-disabled`, `aria-describedby` and the
dashed class, so the bar does not move. A vitest test renders each
write action both ways and compares the element trees.

**A read action's result** opens in a right `Sheet` (a `DialogTitle`, the
core's text or a table of the payload); a refusal shows its message.
While one runs its button is `aria-busy`, and a second click waits on the
first (single-flight).

## I. Shortcuts and focus

- **`Ctrl+Shift+1/2/3`** (#1336 H): on the Outline step, Corpus, Paper
  and Agent, as #1261 names them; on the other steps, rail, body and
  Agent; on the book, subway, panel and Agent. Below 900px, 1 and 2
  select the Steps or Book tab.
- **No new binding.** `↑ ↓ Home End Enter` move within the rail or the
  subway as a focused list (#1342's `lib/roving.ts`); `Esc` closes a
  `Sheet` before #1338's chain.
- **After a route change** focus goes to the screen's heading, as #1342
  J says; after a `Sheet` closes, to what opened it.

## J. The landing, pointed here

\#1342 left the Continue list's targets to this plan.

- **A draft row's Continue** opens `ConfirmBind` and then
  `/#/draft/<draft>`; the wireframe's step chip is the payload's
  `current` stage label, fetched per visible row once the list rests
  (single-flight, the first twenty rows).
- **Book rows** join the Drafts tab from `spec status --all`, labelled
  "Book", opening `/#/book/<book>` with no binding. The Book genre card
  stays disabled: starting a book is `spec init` (#1342 D).

## Facts to measure first

No harness fact: these screens start no agent and change no approval;
binding is #1339's route, whose facts that plan measures (D1 to D3).
Each fact is measured in the slice that first relies on it and recorded
in the PR and `frontend/e2e/README.md`.

| # | Fact | How |
| --- | --- | --- |
| Y1 | `--steps` time with the gate, and `--pipeline` on a 15-chapter book | recorded on the owner's largest dossier and book; budgets 500 ms and 1 s from the first run. Over budget, the rail draws first and the gate task fills in from the gate route |
| Y2 | Reka's Splitter with four panels and three handles keeps #1342 X1's neighbours rule | vitest on the copied component |
| Y3 | `axe` on the nested rail, both icon forms, the `Sheet` and the bottom sheet, both themes | the smoke test, at 1440, 1024 and 375px |
| Y4 | Initial JS with the two screens lazy | `npm run size` (#1336 K) |
| Y5 | Focus returns to the icon strip when the rail's `Sheet` closes, in Chrome and Firefox | the smoke test; Safari in the written check |

## Slices

One PR each, test-first per DEVELOPER-AGENTS.md, every local check run,
and the docs each touches swept. S1 and S2 need #1342 S1; S3 needs
\#1342 S2; S4 and S5 need #1342 S6 and #1339 S4.

### S1. The steps view

- **Files:** `core/draft/dossier/_steps.py` (new), `_status.py`
  (`--steps`, the `steps` view), `cli/draft/_dossier_reads.py`,
  `_dossier_status.py` (the checklist text), #1276's schema,
  `docs/CLI.md`, `docs/DOSSIER.md`; the tier table's row 13 bracket.
- **Tests first:** each task rule on the sample project and on built
  dossiers (empty, scoped, retrieved, scored, outlined with a query not
  run, drafted, sections stale, gated failing on `<citekey>`, filed
  agenda older than the draft, rendered, stamped and changed); stage
  states and `current`, `unrecorded` never blocking; `known: false` for
  `research-paper` and a missing genre line; no ledger making the gate
  `unknown`; the agenda path against `report_path`;
  `test_steps_skills.py`; `--steps --all` refused; `dossier status`'s
  other output byte for byte unchanged.
- **Done:** the core half of "The A3 rail shows a draft's steps,
  sub-tasks and commands with their state".

### S2. The pipeline view and the unit keys

- **Files:** `core/draft/spec/_commands.py` (`state`, `--pipeline`,
  `--all`), `core/draft/unit/_commands.py` (`title`, `chapter`,
  `draft`, `chapters`), `cli/draft/spec.py`, `_spec_lines.py`, the
  schemas, `docs/book/SIGN-OFF.md`, `docs/CLI.md`; row 44's bracket.
- **Tests first** on the sample's `twin-basics` (one unit accepted, one
  unwritten) and built books: `state` for signed, unsigned and changed;
  chapter states for every unit state mix; each stop's states, a parse
  problem drawn as a stop, `book.tex` absent, present and older than a
  record; `current`; `--all` with none, two and a broken spec; the
  `spec` and `units` parts equal to `spec status --json` and `unit
  status --json`; existing text unchanged.
- **Done:** the core half of "The D2 subway shows a book's spec,
  sign-offs, chapters and assembly with their state".

### S3. The routes, parity and the no-write tests

- **Files:** `webapp/drafts.py`, `webapp/review.py` (new), `webapp/book.py`
  (new), `_app.py`, `tests/webapp/test_webapp_steps.py`; a line in
  `docs/SECURITY.md`, "Local webapp".
- **Tests first,** on #1337's seeded project and a copy of the sample's
  book: each route's status and JSON against the CLI's `--json` (through
  `printed` where it applies) for every S1 and S2 fixture; `422` for a
  path outside `content/drafts/`, a `..`, a `write` or `formats`
  parameter; the gate with no ledger (`409` against exit 3); the census
  and the `chitragupta-core` thread for each; `tree_state` before and
  after every input, compared whole, with no exclusion.
- **Done:** "Nothing on these screens writes a file"; the parity half of
  "each screen's state equals what the CLI reports".

### S4. The draft-steps screen and the actions

- **Files:** E's routes and screen rows, `fit`'s `yields`,
  `ConfirmBind.vue`, the banner, F's components, H's `actions/`, the
  workspace redirect and the moved smoke tests, `openPaper` on
  `CorpusPane`, the landing's draft rows (J).
- **Tests first (vitest):** `fit` yielding the rail before a tier drop
  at 1200, 1280 and 1440px, never saved; the rail renders every state
  exactly as the payload says (a fixture per state, no other input);
  `marks.ts`; the icon form's names; Continue on 375px; bind on a click,
  not on a link or reload, the `409` and `422` text, Open read-only; each
  action's kind, the disabled pattern, both renderings equal; every
  rendered string, label, `aria-*` and tooltip free of `#` and a digit,
  "issue", "PR" and "pull request"; the store refreshing on a `gate`
  event; four states.
- **Tests first (smoke):** the sample's draft at 1440, 1024 and 375px;
  the rail's stage and task states equal to a subprocess `dossier status
  --steps --json` run beside it; Check outline and Gate return the
  CLI's verdicts; every write button focusable with its tooltip;
  `tree_state` unchanged after the session; `axe` (Y3); 44px targets at
  375px.
- **Done:** the A3 items, "Read actions work; every action that writes
  is shown disabled …", the accessibility item for the rail.

### S5. The book screen (closes #1343)

- **Files:** G's components, `BookScreen.vue`, its routes, the book
  rows (J), the bottom sheet.
- **Tests first (vitest):** the subway from fixtures for every stop
  state, the chapter branch, `current` and the selection; the icon form
  with chapter dots and names; the bottom sheet's open and `Esc`; Open
  chapter through `ConfirmBind`; the D2 write actions disabled; the same
  text scan.
- **Tests first (smoke):** `twin-basics` at 1440, 1024 and 375px, its
  stops and chapter states equal to `spec status --pipeline --json`
  and to `unit status --json`; Spec status and Show outline; `axe`;
  `tree_state` unchanged; Y4.
- **Done:** the D2 items; the coverage and citekey items, checked one by
  one in the PR body. Closes #1343.

## Versioning

Every slice is a PATCH, bumped from `main` when its PR opens. If S5 is
the last open PR of #1261's nine sub-issues, it closes #1261 and
carries the single MINOR, the release and the unhiding of `chitragupta
webapp`; otherwise those go on whichever PR closes #1261. S1 and S2 add
options and keys, and change no existing output or argument; the
CHANGELOG names each.

## Risks, and what the plan rules out

**Boundaries.**

- `_steps.py` stays in `core/draft/dossier/` and never imports
  `core/review/`; the agenda path is #1339's arithmetic, pinned by a
  test (`tests/test_import_direction_scan.py`; `docs/ARCHITECTURE.md`,
  the import rules).
- `webapp/` imports builders and #1337's executor, never `cli/`, and
  holds no logic but argument bounds (#1269, "No logic is copied").
- The page computes no domain state: stage and task states, chapter
  states, stops, `current`, findings counts and staleness come from the
  payloads; the page maps a state to an icon and words.
- C1 and C2 hold for every new file (`docs/CODE-STANDARDS.md`;
  `eslint.config.js:18-19`).
- No new gate: the gate task reports `check_document`'s verdict and
  blocks nothing; fixtures use the sample's keys and `<citekey>`.

**Ruled out:** a step table in the page; a binding without a click; any
write route; a disabled control that hides, moves or names an issue, a
PR, the agent or a command; `review synthesis --write` or `formats` on
the route; an SVG subway; a single-character shortcut.

**Risks.**

- **The table drifts from the skills.** The skills test fails CI on a
  new or removed step; it cannot tell a renamed step's meaning.
- **`unrecorded` tasks look unfinished.** The words say why; recording
  them would need new dossier writes, which this issue does not make.
- **Render freshness by mtime** can mislead after a checkout resets
  mtimes; the task's `evidence` names the two times.
- **Gate cost on every refresh** (Y1); over budget, the gate leaves
  `--steps` for its own route.
- **Sign-off 2 never reads as done**: it shows as "not recorded" (Q2,
  decided).

## Coverage

Python stays at 100% line and branch: `tests/core/draft/dossier/`
carries `_steps.py` and the skills test; `tests/core/draft/spec/` and
`tests/core/draft/unit/` the new keys and views; `tests/cli/` the two
text renderers; `tests/webapp/` the routes, parity and no-write. vitest
stays at 100% line, branch, function and statement per file
(`vite.config.ts:78`): `marks.ts`, `actions.ts` and `fit` carry most
branches; the `steps` and `book` stores run on a real `createPinia()`;
component tests carry the rail, the icon forms, the subway, the panels,
`ActionButton` and `ConfirmBind`. The smoke test counts toward neither
bar.

## Questions for the owner

Both were answered by the owner on 2026-12-01; A, C and the stop panel
apply the answers.

### Q1. The steps and the subway as options of existing reads

The rail and the subway need a payload that knows each genre's steps,
each stop and which is current (A, C).

- **(a)** Options on existing tier-1 commands: `dossier status
  --steps`, `spec status --pipeline` and `--all`. Rows 13 and 44 gain
  them in brackets; no row, entry or count changes.
- **(b)** New commands, `draft steps` and `draft book status`: two new
  tier-1 rows, two read-allowlist entries (43) and two draft-session
  rows, and #1335's allowlist test updated.

**Decided (owner, 2026-12-01): (a).** The steps and book-pipeline
views are options on existing read commands (`dossier status --steps`,
`spec status --pipeline`, with `--all`), and no tier-table row is added
for them. Each view prints and writes nothing, and the agent gains it
in the terminal under the entry it already has.

### Q2. Sign-off 2 has no record

The second sign-off is "read it, you and only you"
(`docs/WRITE-A-BOOK.md`, step 8), and no command records it, so the
last stop can never be done.

- **(a)** Show it as `unrecorded`, with the core's sentence saying
  that reading the assembled book is the person's own judgement.
- **(b)** Add a record, a tier-4 `draft spec sign --final`, with a card
  and a later button: a new row, outside WA-1.

**Decided (owner, 2026-12-01): (a).** The book's second sign-off shows
as "not recorded"; nothing records it in #1343.

Nothing here conflicts with `docs/APPROVAL-MODEL.md` or the tier table:
every route is a tier-1 read, the only write is #1339's binding started
by a person's click, and each disabled write stays reachable through
the agent's card.
