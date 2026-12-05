# WA-6: authored content from the webapp (#1272)

Status: **approved by the owner on 2026-12-04, after a refresh against
`main` at `02bd155d0` (8.4.0). One PR and one MINOR release for the
whole of #1272: 8.5.0, once `main` reached 8.4.1 (#1415) while the
branch was built (item 20).**

**Outcome: built by the PR for #1272.** Every tier-4 row of the issue
has a route behind its confirmation; Pick files a passage under its
section of `outline.md`, writing the skeleton first; a draft is edited
in CodeMirror and every save gated; both sign-offs are recorded only by
a person's click or a person's answer to the card. What changed on the
way is items 20 to 36; the facts measured are under "Facts measured,
2026-12-05".

## Refresh of 2026-12-04: what shipped differently

WA-4 (#1270) and WA-5 (#1271) landed after this plan was written, #1406
moved the terminal policy into the core, and #1411 (learnt style) added
five rows to the tier table. Where what shipped differs from what the
sections below assumed, this list holds, and the sections are read
through it. Items 1 to 3 are the owner's; the rest were decided while
refreshing, each with its reason.

1. **One PR for the whole issue** (owner, 2026-12-02, "one per issue").
   S1 to S8 become commits on one branch, `wa-1272`, and the full suite
   and vitest pass after each slice. The PR carries the issue's one
   MINOR, the next above `main` when it opens (8.5.0 while `main` is
   8.4.0); no slice takes a PATCH. The tag waits for the owner.
2. **The pick is "4 + B"** (owner, 2026-12-04; wireframes on
   `issue-assets/webapp-layout`, boards `P4` and `QB`). This answers
   the issue's comment of 2026-12-03 ("how does a Pick know which
   section it is for?") and replaces S3's "defaults to the bound draft".
   One **Pick ▾** popover in two steps:
   - **Draft.** Preselected: the draft screen's route draft, else the
     agent-bound draft, else the last draft picked into. Listed by
     genre as the landing's tree (#1397) lists them, with files that
     have no dossier last. Choosing one with no dossier shows "No
     dossier for `<file>`" with **Create dossier** (row 11's route),
     and the pick waits.
   - **Section.** The sections of `outline.md`, or the draft's headings
     with a note that the pick creates the skeleton outline. The
     last-used section is preselected, so Pick then Enter files it.
   - **After.** "✓ Picked into §N `<heading>`" on the passage and a
     toast with **Open outline**; a duplicate says "Already picked
     under §N: nothing added" (the route's `added: false`).
   - The pick target is independent of the agent's `DraftSelector`
     binding: picking never binds a draft. The last draft and section
     are remembered per browser in `localStorage`, read and written in
     `try`/`catch`, as a convenience only.
3. **The skill bench for S4 is waived** (owner, 2026-12-04). The
   skill-text tests that pin field names pin `picks:`; no `bench/` run.
4. **The tier table has 103 rows and 25 tier-4 rows.** #1411 added rows
   99 to 103; rows 100 (`dossier style --from`), 101 (`style-notes
   write`) and 103 (`dossier init --style-from`) are tier 4. They are
   #1181's, whose plan has no webapp view, so the tier-4 census lists
   them as deferred to that issue, as #1270's lists `--html` and `--app`
   for #1277. This issue's scope is unchanged: the 21 rows and row 98.
5. **Row 98 and its denial already exist.** `rows.py` holds row 98 with
   `refused=True`; `decide` denies it through `DENIED_LEAVES` (built
   from that flag) before any scope is read, and `test_decide.py` pins
   three spellings. What S2 adds is the CLI leaf and its builder. The
   builder is a `@results.command`, so the guard's `admit` refuses it
   under any scope but `UNRESTRICTED` because the row is always denied
   (`guard._filing`), one-shot entry or not; a separate
   `refuse_always` call would say the same thing twice, so none is
   added. `test_decide_tier4.py` adds G's per-row table.
6. **The sign-off card's text exists.** `cards.sign_off_card(subject,
   digest)` (#1335) words both sign-offs, and
   `webapp/agent/_signoff.py` reads the digest afresh: `spec.digest` of
   `spec.md` for a sign, of the unit's draft for an accept. C's
   `sign_off_text` and its "unit contract's input digest" are replaced
   by these: `/api/confirm` for rows 43 and 49 builds a `SignOff` from
   the body and calls the same two functions, so the dialog's words
   and the card's are one string by construction, and a test compares
   them. #1406 refuses both sign-offs outright in the Codex and
   OpenCode terminals; #1411 changed nothing here.
7. **Tier-4 routes are `WriteRoute`s with a confirmation.**
   `_routes/_authored.py` holds `AuthoredRoute`, a `WriteRoute` with
   the files it watches, its dialog's title and words, and whether it
   snapshots and gates; the one `POST` handler; and `POST /api/confirm`.
   The routes are data in `draft_authored.py` (the dossier, retrieve,
   references and tldr rows), `book_authored.py` (spec and unit) and
   `project_authored.py` (figure and agenda), beside #1270's
   `*_writes.py`, registered by `_routes.add` and in flight through
   #1270's same in-flight set. A route's body model has no `expect`;
   the handler validates a subclass that adds it, which is what
   `/api/confirm` cannot be sent and the route cannot be sent without.
8. **What a confirmation watches is one rule per kind of row**, not
   each row's "Writes" cell: a draft row watches the draft and every
   file directly in its dossier; a book row `spec.md`, `signoff.md`
   and, for an accept, the unit's draft and record; a figure row the
   files it names; `tldr write` its summary file; `restore` the
   archive and each draft and dossier file it would overwrite. Each is
   a superset of the row's cell, so a change the cell names is always
   caught, and there is no per-row table to drift from the core. A
   watched directory's files are listed in sorted order.
9. **A tier-4 answer is a wrapper**, `{payload, snapshot, gate}`, typed
   `AuthoredResult` and generated as `api/authored`. The page validates
   every answer (#1276), and the leaf's own schema is closed, so the
   payload sits inside and is validated by its leaf's validator; the
   snapshot's label and the gate's payload sit beside it.
10. **The pick is not behind `/api/confirm`.** The popover is its
    confirmation, and Pick in it is the act (item 2). Its `expect` is
    the fingerprint of `outline.md` and the draft, returned by `GET
    /api/draft/dossier/pick-targets`, so an outline changed while the
    popover was open is `409` all the same. The body is `{draft,
    heading, citekey, passage, digest, expect}`; `digest` is the
    SHA-256 of the passage's text, which the page computes with
    `crypto.subtle` over the text the server sent.
11. **The draft list for the popover is the landing's.** `GET
    /api/draft/dossier/list` gives the drafts with a dossier, grouped by
    the landing's `buildTree`; `pick-targets` with no `draft` adds the
    `.md` and `.tex` files under `content/drafts/` that have no dossier
    (figures folders left out), listed last.
12. **An accept's sources come from its confirmation.** `/api/confirm`
    for row 49 returns `choices`, the citekeys the unit's draft cites,
    read with the gate's extractor; the dialog shows each as a
    checkbox, none checked, and asks again when one changes, as Sign
    does when its name changes. No second read route.
13. **A bound turn is `Sessions.writing(draft)`**: true when a session
    bound to that draft has a turn running. The save route reads it
    through `app.state.sessions`.
14. **E3 is not measured and the cap does not move.** The owner's
    project is not on this host; the sample's largest draft is a few
    KiB. A save over the middleware's 1 MiB cap gets its `413`, which
    the editor shows; D's per-route limit waits for a measured need.
15. **The page's confirmation is one host.** `confirmThen(route, body)`
    in `frontend/src/authored/confirm.ts` asks `/api/confirm`, opens the
    one `ConfirmWrite.vue` the shell mounts (through a small store),
    and posts only on its primary button; it resolves to the answer, or
    to `null` on Cancel, `Esc` or close. #1271's `ConfirmDestructive`
    pattern holds: focus on Cancel, one primary button named for the
    write.
16. **The Commands screen confirms a tier-4 write view.** Each tier-4
    route has a `WriteView` with `confirm: true`; `CommandView` posts it
    through `confirmThen` and shows the wrapper's payload as any other.
    That is F's "CommandView write form" for rows 11, 12, 14, 15, 18,
    22, 25, 27, 32, 34, 36, 47, 91 and 93.
17. **Snapshot labels** are `webapp-<row>-<YYYYMMDD-HHMMSS>-<4 hex>`
    for a row and `webapp-edit-…` for a save, through `_versions.take`
    with the dossier, as A and D say.
18. **No CHANGELOG file.** As #1270 and #1271 found, the PR body's
    change list and its `## Commit message` fence are the record.
19. **Browser facts are measured with Puppeteer**, as #1270 and #1271
    did: Playwright is not installed here.

20. **The MINOR is 8.5.0.** `main` reached 8.4.1 (#1415) while this was
    built, so the branch merged it and takes the next MINOR.
21. **Slices are commits, S8's docs with the end-to-end test.** S1 to
    S7 are one commit each, and the full suite and vitest pass after
    each; S8 is the agent test and the documentation.
22. **The skeleton's confirmation refuses an existing outline first.**
    `/api/confirm` for row 98 raises the core's own `Conflict` when
    `outline.md` exists, so the dialog says why and offers no button,
    instead of a write the core would refuse.
23. **`figure sync`'s write is `POST /api/figure/sync/write`.** The
    Commands screen keys a write view by its route and a read view by
    its leaf; `/api/figure/sync` would have met the `--check` view's key
    `figure/sync`, as the review aids' `/write` routes avoid already.
24. **`tldr write` has no form on the Commands screen.** Its summary is
    read from stdin, so its leaf's parameter spec has no field for it;
    `write_views.NO_FORM` names it, with that reason, and the page's
    confirmation names its leaf itself to validate the payload. The
    Paper pane's **Write summary** sends it, from a text area.
25. **The pick's popover reuses the landing's tree.** Step 1 draws
    `DraftTree` in its choose mode, the default draft as one button
    above it ("last picked into …"), and the files with no dossier
    after it; Enter on the default goes to step 2, whose section list
    is a listbox with the arrows and Enter. A toast with **Open
    outline** is new in the shell (`ToastNote.vue`), hidden after 8 s.
26. **Sources are offered by the accept's confirmation** (item 12), and
    the dialog asks again on each tick; the name for **Sign the
    outline** is remembered under `chitragupta.signoff.by`, a
    convenience only.
27. **What each new watch covers.** Beyond item 8: `acronyms-suggest
    --apply` watches the project's acronyms file too; `restore --force`
    the archive and every file its dry run would write, and it
    snapshots and gates each draft it overwrites; `review agenda
    --accept` the draft, its dossier, its acceptance record and its
    filed agenda; `spec seed` the spec files and each chapter's
    `outline.md`.
28. **`Sessions.bound_to(draft)`** replaces item 13's `writing`: the
    save refuses while any session it returns has a turn running, and
    otherwise reports `agent_bound`, which draws **Tell the agent**.
    `app.state.sessions` carries the sessions to the route.
29. **The bound draft's watch is not told what the save gated.** D's
    note is dropped: the watch may gate the same bytes once more, which
    costs one gate and changes no answer.
30. **The editor reads `draft style` after each save.** Its findings
    and the save's gate's unknown citekeys are the lint diagnostics,
    each also a line in a list that moves the cursor to it; a style
    run that fails is said under the editor, and the gate still shows.
31. **Splits the change forced.** `scripts/gen_schemas.py` was at 250
    code lines, so the answers no `--json` prints moved into a table,
    `chitragupta/webapp/api_shapes.py`, one line each;
    `chitragupta/cli/draft/dossier.py` was at 250, so `outline`, `brief`
    and the new `skeleton` parsers moved to `_dossier_outline_parsers.py`.
32. **The empty-section problem's words changed**: "nothing declared:
    no brief:, claim: or picks:", since a section of picks declares
    something. The tests that pinned the old words follow it.
33. **The confirmation store loads its API on first use**, so the shell,
    which reads the store on every screen, keeps the validators out of
    the initial JS: 135,004 bytes gzipped against the 150,000 budget.
34. **draft-reviser's cap rises 500 bytes** for the step that reads
    `picks:`, with the reason in `tests/test_skill_size.py`; the bench
    is waived (item 3).
35. **The webapp tests' sample fixture isolates the acronyms file.**
    `config.ACRONYMS_PATH` pointed into the checkout's own `content/`,
    which a write test would otherwise touch.
36. **A known flake, not this branch's.** `test_jobs_runner.py`'s
    `test_cancel_interrupts_the_whole_group_which_ends_interrupted_with_130`
    ended `stopped` twice under a 48-worker run on this host and passes
    alone; it is #1271's runner, which this branch does not touch.

The line numbers in sections A to G were checked on 2026-12-01. Of
them, only the ones the items above name were checked again on
2026-12-04.

## Facts measured, 2026-12-05

On this host (Linux, Python 3.13.5), chrome-headless-shell 158.0.8127.88
and Firefox 161.0.1, with the sample project's papers seeded.

| # | Fact | Measured |
| --- | --- | --- |
| P1 | the longest quotable passage | not measured on the owner's corpus, which is not on this host; on the papers the tests seed, 437 characters folded to one line |
| E1 | CodeMirror's runtime styles under the CSP | no `securitypolicyviolation` in Chrome or Firefox (`e2e/authored.test.ts`), with the page's style nonce passed through `EditorView.cspNonce`; a `<style>` carrying the nonce holds the editor's rules |
| E2 | the editor chunk, gzipped | 185,145 bytes, loaded only when Edit opens; `@codemirror/lang-markdown` imports the HTML, CSS and JavaScript modes for code inside Markdown. Initial JS 135,004 bytes |
| E3 | the largest draft as JSON against the 1 MiB cap | not measured: the owner's project is not on this host; the sample's largest draft is a few KiB. A larger save meets the middleware's `413` |
| E4 | the browser's spell checker in the editor | the content element carries `spellcheck="true"` in both browsers; the underline is the browser's own, checked by eye, Safari by hand |

Written on branch `1335-harness-approval-facts` (`97af189e0`, whose
code matches `origin/main` at `0a9139079`, 7.5.2). It is the twelfth
of thirteen plans written in sequence. It builds on
[plans/1269-tier-table.md](1269-tier-table.md) (its 22 tier-4 rows,
row 98 this plan's own, are this issue's scope),
[plans/1270-regenerable-outputs.md](1270-regenerable-outputs.md) (the
`webapp/_routes/` layout, bodies, `confined`, the in-flight `409`),
[plans/1271-pipeline-writers.md](1271-pipeline-writers.md) (the
confirmation dialog),
[plans/1335-agent-session.md](1335-agent-session.md) (`decide`, the
guard, `rows.py`, `cards.py`),
[plans/1337-paper-pane.md](1337-paper-pane.md) (the reader, the
executor, `paper_passages`),
[plans/1339-draft-scope.md](1339-draft-scope.md) (the bind snapshot
with its dossier, the gate watch, the draft list) and
[plans/1343-steps-rail-subway.md](1343-steps-rail-subway.md) (the
actions table and its `ready` flag). None is redefined.

**This issue is design first.** Its checklist requires this plan to be
approved by the owner before any route lands. The two questions the
owner deferred on 2026-11-28 (the editor and uploads) were put here,
with options, and the owner answered both on 2026-12-01: the editor is
CodeMirror 6, and there are no uploads (Q1, Q2).

**Written for** the owner, who approves the plan (Q1 and Q2 are
answered), and whoever then implements #1272, one PR at a time.

**Assumed:**

- \#1261, #1269, #1270 and #1271 are closed as their plans describe:
  `rows.py`, `decide`, the guard, the scope route, the draft list
  (`GET /api/draft/dossier/list`), #1270's `confined()`, `_inflight.py`
  and route helper, and #1269's generic `CommandView` all exist.
- The questions of earlier plans that matter here are decided (owner,
  2026-12-01):
  - **#1335 Q1 (b):** a write-selecting option outside the scope's list
    asks instead of meeting the guard's refusal (#1335 E, rule 7), so
    rows 22, 27, 34, 36 and 83 ask under `read` (G).
  - **#1339 Q1 (c):** the token is outside the project tree, in a
    per-user folder `decide` denies, so the agent cannot call these
    routes.
  - **#1339 Q2 (a):** no route here deletes authored content.
  - **#1343 Q2 (a):** Sign-off 2 shows as "not recorded"; nothing
    here records it.

**Not covered here:** the census of every route against every row
(#1273); removing a pick or editing `outline.md` in the page (a hand
edit, documented in S2); editing figures or dossier files in the page;
deleting a draft; Assemble, which is no CLI command (#1343 H); the
terminal's sign-off prompts (#1332); uploading a PDF or a `.bib`
export, which the owner ruled out (Q2): `papers/` and the `.bib` live
in the project folder the person launches from, and they manage those
files themselves.

## Intent

A person changes what they own from the page. They pick a passage into
a dossier's `outline.md`, for an outline before any draft exists or for
a draft that does. They edit and save a draft, and every save is gated.
They sign an outline off and accept a unit, with the same words the
agent's card shows. They run every other tier-4 row behind a
confirmation. They add PDFs and `.bib` exports in their own project
folder, as today; the page uploads nothing. Each write is the core's,
in-process, and none of it is reachable by the agent except through
`decide`.

## Decisions this plan builds on

Recorded in the issue and the tier table, and not reopened here.

1. **Scope: the 21 tier-4 rows** (11, 12, 14 to 16, 18, 22, 25, 27, 32,
   34, 36, 37, 41, 43, 47, 49, 56, 83, 91, 93), with `draft references`
   and `figure sync` moved here by Q3 (1269 B, B1, Q3), plus row 98,
   which this plan adds (B; 1269 H1), and the draft itself (#1272). The
   issue also named the inputs `papers/` and the `.bib`; the owner
   removed their uploads (Q2).
2. **Tier 4 is `POST` with confirmation**; the agent's list holds none
   of it, and the draft scope runs B4's tier-4 rows on its bound draft
   with no card (1269 A, Q4, F1).
3. **Picks go into `outline.md`**, a per-section `picks:` field beside
   `brief:`, `claim:` and `queries:`, each entry naming the citekey, the
   page and the verbatim span, for flow 1 (an outline) and flow 2 (an
   existing draft) alike (owner, 2026-11-28).
4. **The skeleton outline**: with no `outline.md`, the first pick on a
   draft writes the draft's title as the level-1 line and one heading
   per section, with no `brief:`, `claim:` or `queries:`; an existing
   `outline.md` is never regenerated or overwritten; a missing heading
   is added (owner, 2026-11-28).
5. **The generator is a core function behind a CLI mode**, human-only,
   on the agent's always-denied list; this plan names the mode (#1272;
   APPROVAL-MODEL.md, "The always-denied list").
6. **A pick under a heading the draft no longer has is reported by
   `dossier status`**, never dropped (#1272).
7. **Every draft save runs `draft gate`** and shows its result; a
   failing gate keeps the save, and nothing adds or rewrites a citekey
   to make it pass (#1272).
8. **Sign-offs** are recorded by a person's confirmed click on this
   issue's route, or by the agent after the person answers the sign-off
   card; no grant and no draft scope covers one (owner, 2026-12-01;
   1269 G5).
9. **No uploads** (owner, 2026-12-01, Q2): `papers/` and the `.bib`
   export live in the project folder the person launches from, and
   they manage those files themselves. The issue's upload limit is
   therefore not built.
10. **One MINOR for this issue, on its last PR**; every earlier PR is a
    PATCH (owner, 2026-12-01).
11. **The editor is CodeMirror 6** (owner, 2026-12-01, Q1): Markdown
    and LaTeX modes, the browser's own spell checker, `draft style`'s
    findings inline, loaded only when the editor opens, and a
    per-page style nonce if the CSP measurement fails (D).

## A. Routes, one per row, and how each is confirmed

**Naming and bodies** follow #1270 A: the CLI's layer and verb as the
path, one more segment for a flag-selected mode, the builder's own
parameter names, `extra="forbid"`, strings 1 to 512 characters, lists
at most 64. Each route calls its builder on the core executor with
`write_scope=scope.UNRESTRICTED` (#1335 D), through #1270's helper.

| Row | Command and mode | Route | Body | The route sets |
| --- | --- | --- | --- | --- |
| 11 | `draft dossier init` | `POST /api/draft/dossier/init` | `draft`, `genre` | `outline=False` |
| 12 | `… init --outline` | `POST /api/draft/dossier/init/outline` | `draft`, `genre` | `outline=True` |
| 14 | `draft dossier mark-revision` | `POST /api/draft/dossier/mark-revision` | `draft`, `label` | -- |
| 15 | `draft dossier apply-renames` | `POST /api/draft/dossier/apply-renames` | `draft` | -- |
| 16 | `draft dossier snapshot` | `POST /api/draft/dossier/snapshot` | `draft`, `label` | -- |
| 18 | `draft dossier stamp` | `POST /api/draft/dossier/stamp` | `draft` | -- |
| 22 | `draft dossier prune --apply` | `POST /api/draft/dossier/prune/apply` | `draft`, `citekeys` | `apply=True` |
| 25 | `draft dossier set-language` | `POST /api/draft/dossier/set-language` | `draft`, `language` | -- |
| 27 | `… acronyms-suggest --apply` | `POST /api/draft/dossier/acronyms-suggest/apply` | `draft` | `apply=True` |
| 32 | `draft dossier restore --force` | `POST /api/draft/dossier/restore/force` | `archive` | `force=True` |
| 34 | `draft retrieve search --log` | `POST /api/draft/retrieve/search/log` | the search's arguments, `log` | -- |
| 36 | `draft retrieve evidence --log` | `POST /api/draft/retrieve/evidence/log` | the evidence call's arguments, `log` | -- |
| 37 | `draft references` | `POST /api/draft/references` | `draft`, `heading` | -- |
| 41 | `draft spec init` | `POST /api/draft/spec/init` | `book`, `title`, `author` | -- |
| 43 | `draft spec sign` | `POST /api/draft/spec/sign` | `book`, `by` | -- |
| 47 | `draft spec seed` | `POST /api/draft/spec/seed` | `book`, `genre` | `dry_run=False` |
| 49 | `draft unit accept` | `POST /api/draft/unit/accept` | `book`, `unit`, `sources` | -- |
| 56 | `draft tldr write` | `POST /api/draft/tldr/write` | `citekey`, `summary` (1 to 4,000 characters) | -- |
| 83 | `review agenda --accept` | `POST /api/review/agenda/accept` | `draft`, `accept` | `formats` default |
| 91 | `figure sync` | `POST /api/figure/sync` | `paths` (1 to 64) | `check=False` |
| 93 | `figure new` | `POST /api/figure/new` | `figures_dir`, `name`, `layout` | -- |
| 98 | `draft dossier skeleton` (new, B) | `POST /api/draft/dossier/skeleton` | `draft` | -- |

That is 22 routes. Two more writes have no CLI row, as #1339's
rollback has none: the pick (B) and the draft save (D). Each is listed
with its own section. There are no upload routes (E).

**Bodies the routes never take**, so no write selector reaches the
browser: `outline`, `apply`, `force`, `check`, `dry_run`, `write` and an
empty `accept`. `figure sync` with no path, which the CLI reads as
every figure under `content/drafts/` (tier table row 91), is
`422`: the page sends the figures it shows. `tldr write`'s summary,
read from stdin by the CLI, is a body field, which the builder already
takes as an argument (`draft/tldr.py:170`).

**Paths.** Every path goes through #1270's `confined()` (1270 B). This
plan adds two areas: `DRAFTS` (`content/drafts/`), for `draft`, `book`,
`log`, `figures_dir` and each `figure sync` path, which must also sit
in a directory named `figures`; and `ROOT_ARCHIVE`, a `drafts-*.tar.gz`
directly in the project root, where `dossier export` writes
(1270 C), for `restore`'s `archive`. A draft path also passes #1339's
`draft_problem`.

**Confirmation: one endpoint, one fingerprint.** Every tier-4 route body
carries a required `expect`, 64 hex. The page gets it only from:

```text
POST /api/confirm  {route, body}
  -> 200 {title, text, details, expect, snapshot}
```

`route` is a `Literal` of the 22 paths plus the pick's. The body is
validated by that route's model minus `expect`. The endpoint writes
nothing: it runs the row's `confirm(body)`, held beside the route in
`webapp/_routes/_confirm.py`, which returns the text the dialog shows
and the files the write will change. `expect` is the SHA-256 over each
of those files' path and bytes, or `absent`. The route recomputes it on
the executor, just before the builder runs, and answers `409` ("This
changed after you confirmed it. Look again before you go on.") when it
differs.

Options considered: (a) #1271's `confirmed` list, a flag the page sets
(it proves the dialog ran, not what it showed); (b) a server-held
single-use ticket (state with an expiry, lost on restart, and no better
proof); (c) the fingerprint above. **Chosen: (c).** It needs no server
state, a missing `expect` is `422` before anything runs, and it also
answers "the agent or a terminal changed this file while the dialog
was open", which neither (a) nor (b) does.

**What a confirmation watches** is the files the row's tier-table
"Writes" cell names: each file it rewrites, or the absence of each it
creates (rows 11, 12, 41, 47, 93, 98). Three rows watch more: 32 every
draft and dossier its dry run (row 31) lists, 43 `spec.md` beside
`signoff.md`, and 49 the unit's draft and `spec.md` beside its record,
since those are what the person approved.

**The dialog** is #1271's pattern (1271 G): #1336's `Dialog`, focus on
**Cancel**, `Esc` and closing send nothing, one primary button named
for the write. Its title and text come from `/api/confirm`, never from
the page. `frontend/src/authored/confirm.ts` holds the one function
that posts a tier-4 route, `confirmThen(route, body)`, which calls
`/api/confirm`, opens the dialog, and posts only on its primary button.

**Snapshots before risky writes.** `snapshot: true` in the confirmation
means the route first takes `dossier snapshot` with its dossier (#1339
E's `take(with_dossier=True)`), labelled
`webapp-<row>-<YYYYMMDD-HHMMSS>-<4 hex>`, and the dialog says so.
The risky rows rewrite text a person wrote or that cannot be
rebuilt: 15 (citekeys in the draft and dossier), 22 (evidence
blocks), 37 (the draft, rewritten whole by `references.py:138-161`),
and 32 (each existing draft the
archive overwrites). The draft save has its own rule (D). The other
rows create files, change one generated line, or append; their own
history (`revisions.md`, `versions/`) is the record. A draft with no
dossier gets no snapshot, and its dialog says so.

**The gate after a write that changes a draft.** Rows 15, 32 and 37
and the save run `build_gate` (`citation_gate.py:267`) on each draft
they changed, with `write_scope=READ`, and return its payload beside
the builder's as `gate`. A failure is shown, never undone.

**In flight.** #1270's `_inflight.py` gives a second identical request
`409` while the first runs. Different routes on one draft queue on the
single executor and run in order.

## B. Picks: the format, the generator and the gate

### The format

```markdown
## Keeping the twin true

brief: Lag between plant and twin, and how it is measured.

picks:
- `<citekey>`, p. 4: <the passage, verbatim, on one line>
- `<citekey>`, p. ?: <a passage whose page the parse did not record>
```

- `picks:` is a label line, as `queries:` is (`_outline.py:29`); each
  entry is one bullet line: a backticked citekey, a comma, `p.` and a
  page number or `?`, a colon, and the span.
- **One line per entry.** The span's whitespace runs, line breaks
  included, become one space. `review quotation`'s matcher flattens
  every span to `[a-z0-9]` before comparing
  (`_quotation_match.py:58-60`), so the collapsed span is still found in
  its source. A multi-line value is what made bulleted `- quote:`
  fields misread before, so a pick never spans lines.
- **The citekey is backticked**, the dossier's token form (DOSSIER.md,
  "Which tokens count as a citekey"). `outline.md` stays out of
  `CITED_FILES` and `MENTIONED_FILES` (`_citekeys.py:30-33`): a pick
  is a candidate the person chose, not evidence a draft stands on, so
  a key leaving the ledger is reported by status (below), not as a
  broken citation.

Options considered: (a) a pick as a `quote:` block in `evidence.md`,
which the owner turned down for flow 1 (it loses the section); (b) a
nested block per pick (`- citekey:` / `page:` / `span:`), three lines
the parser must hold together and a person must keep aligned; (c) the
one-line entry. **Chosen: (c).**

### What a pick is

**The whole passage, chosen in the Paper pane, never text from the
browser.** The body names the passage, not its words:

```text
POST /api/draft/dossier/pick
  {draft, heading, citekey, passage, digest, expect}
```

`passage` is the index in #1337's payload and `digest` the SHA-256 of
its text as the reader showed it. On the executor,
`core/draft/dossier/_picks.py`'s `add_pick`:

1. runs `paper_passages(citekey)` (1337 B), so the citekey is checked by
   `citekey_problem` and must be in the ledger;
2. takes `passages[passage]`, refuses `NotFound` when the index is out
   of range, `Conflict` (409, "The paper's text changed since it was
   shown; open it again") when the digest differs, and `UsageRefused`
   (400, "A whole page is not quotable") when `quotable` is false;
3. writes the entry with the ledger's citekey, the passage's page and
   its text collapsed to one line.

The span is therefore always the core's own passage text. A
sub-selection would put browser text into the file; it is ruled out,
as it is for Ask agent (1337 G).

### Where it is written, and the skeleton

`add_pick` resolves the dossier from `draft` (`_resolve_dossier`), and
then:

| Dossier | `outline.md` | Draft file | Result |
| --- | --- | --- | --- |
| absent | -- | -- | `NotFound`: "No dossier for `<draft>`. Create one first." The dialog offers Create dossier (row 11 or 12) |
| present | present | either | the entry is added under `heading`; a heading the file lacks is appended at the end, at level 2 |
| present | absent | present | the skeleton is written first (flow 2), then the entry |
| present | absent | absent | `Conflict`: "There is no outline and no draft to build one from." The dialog offers Create outline (row 12) |

**Adding never rewrites.** The new text is the old text with lines
inserted: after the section's last `picks:` entry, or, with none, a
blank line, `picks:` and the entry at the end of the section. A test
holds every original line, byte for byte and in order, for each case. A
pick equal to one already in the section (same citekey and span) adds
nothing and answers `added: false`. The file is written with
`write_atomically` (`core/_atomic_write.py:22`).

**The skeleton**, `skeleton_text(draft) -> str`, from `sections()`
(`_sections.py:155`), the heading reader `dossier sections` uses:

- the level-1 line is the draft's first level-1 heading, or a `.tex`
  fragment's first `\chapter`, else the file's stem;
- every other heading is written once, as `##` plus one `#` per level
  below the draft's shallowest section, capped at six;
- the References heading (`references_section.section_start`) is left
  out, since `draft references` regenerates it;
- nothing else: no `brief:`, `claim:` or `queries:`.

On the sample's `dt-overview/survey.md` (no `outline.md` today) that is
its title and its six numbered sections.

### The CLI mode: `draft dossier skeleton`

**Options considered:** (a) `dossier outline --from-draft`: a write mode
on row 23, a read-allowlist entry, which `decide` cannot deny because it
never parses flags (APPROVAL-MODEL.md); (b) `dossier init --outline
--from-draft`: the same problem on row 12, which the draft scope may
run; (c) a leaf of its own. **Chosen: (c), `python -m chitragupta.draft
dossier skeleton <draft>`.** It writes the skeleton and nothing else,
refuses with `Conflict` when `outline.md` exists ("`outline.md` exists
and is never regenerated; add a heading to it by hand"), and refuses
with `NotFound` when the draft or its dossier is missing. Its own words
are what lets `decide` deny it. It joins the tier table as **row 98,
tier 4, always denied**, which takes B1's counts to 98 rows and 22
tier-4 rows: an addition the issue requires, not a change to any
decided row.

**Always denied, in three places:** `decide`'s rule 3 gains `dossier
skeleton` in verb position (#1335 E); the builder calls
`guard.refuse_always("draft dossier skeleton")`, as the five entry
sites do (#1335 D), so a one-shot entry cannot run it; and #1332's
generated static rules take it from the same data. The webapp's pick
calls `skeleton_text`, not the builder, under no scope variable.

### Validation and the report

- **`dossier outline`** parses `picks:` (`_outline.py`); each entry's
  shape is checked (backticked token, `p.` number or `?`, a non-empty
  span), and a bad one is a problem naming the line.
  `OutlineSectionEntry` gains `picks: [{citekey, page, span}]`,
  additive. A section with picks counts as declared, so the problem
  "neither a brief: nor a claim: block" (`_outline.py:157-162`)
  becomes "nothing declared: no brief:, claim: or picks:". A
  skeleton's unpicked headings are still reported by `--check`,
  correctly: they declare nothing. That does not stop flow 2, since
  only the revisers work on an existing draft, and draft-reviser reads
  `picks:` without `--check` (S4).
- **`dossier status`** gains `picks`: `{total, sections, orphaned,
  absent}`. `orphaned` lists each pick whose heading is not among the
  draft's `sections()` titles, with its citekey and page; `absent`
  lists picked citekeys no longer in the ledger, read on the connection
  status already opens. With no draft (flow 1), `orphaned` is empty.
  The text output gains one line, "Picks: 5 in 3 sections; 1 under a
  heading the draft no longer has", and each orphan under it. The exit
  code is unchanged: this is a report, not a gate.

**The genre skills read the field** (S4):
`.claude/skills-common/references/genre-steps.md` §4 gains one step:
each pick in a section is evidence the person chose; record it in
`evidence.md` as a block whose `quote:` is the pick's span verbatim,
and write its `claim:` yourself. draft-reviser reads `picks:` for a
revision the person asked for. Neither ever writes `outline.md`.

## C. Sign-offs

**Routes 43 and 49**, behind `/api/confirm` like every row, with one
difference: the confirmation text is the card's, made by one function.

- `core/policy/cards.py` (#1335 E) gains `sign_off_text(kind, subject,
  digest, by)`, used by the agent's card and by `/api/confirm`.
  "This records that YOU approved outline `<slug>` at digest `<d>`,
  signed as `<name>`. Approve only if you have read it." For a unit:
  "This records that YOU accepted unit `<unit>` of `<book>` at digest
  `<d>`. Approve only if you have read it." A test renders both from
  the same subject and asserts the strings are equal.
- **The digest** for a sign is `spec status`'s `digest`; for an accept,
  `unit contract`'s input digest with the chosen sources. `expect`
  covers `spec.md` (and the unit's draft), so an outline edited after
  the dialog opened is `409`, as the card raises a new card when the
  digest moves (#1335 E).
- **Signed as.** The Sign dialog has a name field, empty by default,
  remembered in `localStorage` (`chitragupta.signoff.by`) as a
  per-browser convenience; `/api/confirm` is called again when it
  changes, so the text shows the name that is recorded.
- **Sources for an accept** are listed from the citekeys the unit's
  draft cites, read by the server with the gate's extractor, each a
  checkbox, none checked. The person chooses; the core refuses one
  not in the ledger (`unit/_commands.py:130-146`). Nothing is added,
  guessed or prefilled.
- **One unit per click.** #1343's Accept chapter is drawn on each unit
  of a chapter; a chapter with several units has one Accept per unit,
  since each record carries its own digest. No bulk accept.
- **The gate.** `unit accept` gates the exact string it records
  (`unit/_commands.py:158-166`); its refusal is shown as returned.

**What keeps the agent out.** No route is reachable without the token
(#1339 Q1 (c)). In the agent's shell, rows 43 and 49 carry `sign_off`
(#1335 B): `decide` asks under every scope with `["once", "deny"]`, a
held grant never turns it into *allow*, and the guard refuses the row
under `read` and `draft:<path>` unless a one-shot entry for exactly that
line exists, which only *once* creates. G's tests prove both.

## D. Draft edits

**Reading.** `GET /api/draft/text?draft=<path>` returns `{draft, text,
expect}`; the draft passes `draft_problem` (#1339 A), and `expect` is
the fingerprint of the file. It reads one draft, not any file
(1270 D's reason).

**Saving.** `POST /api/draft/text {draft, text, expect}`, with no
dialog: the person's Save is the act, and a confirmation on every
save would teach people to click through the ones that matter. On
the executor:

1. **Conflict.** If the file's fingerprint is not `expect`: `409` with
   the current `expect`, "This draft changed on disk since you opened
   it, perhaps by the agent or in a terminal." The page then offers
   **Compare** (the two texts side by side, read-only), **Discard
   mine** (reload), and **Keep mine**, which posts again with the new
   `expect` after its own dialog ("This replaces the version on disk").
2. **The agent at work.** If a session bound to this draft has a turn
   running (#1339 D's lock), `409`: "The agent is writing this draft.
   Stop its turn or wait." A save between turns is allowed, and the
   result says the agent has not been told; **Tell the agent** fills the
   prompt box, as #1339's rollback does.
3. **Snapshot.** If the bytes on disk are not the ones this server last
   saved for this draft (held in memory, per path), take the snapshot
   of A first, labelled `webapp-edit-…`. So the first save of a
   session, and the first after any outside write, is undoable; a
   person's run of saves costs one snapshot.
4. **Write** with `write_atomically`, the text as sent, UTF-8.
5. **Gate** the saved file and return `{saved, expect, snapshot,
   gate}`. A bound draft's watch (#1339 F) is told the digest it just
   gated, so it does not gate the same bytes twice.

**Size.** A save is JSON under the middleware's 1 MiB cap
(`_guards.py:10`). Fact E3 measures the largest draft; if any is near
the cap, S6 gives this one route its own limit, read from
`Content-Length` before the body as `check_body_size`
(`_guards.py:77-92`) reads the global one, with the reason
SECURITY.md requires, rather than raising the global cap.

**The editor is CodeMirror 6** (Q1), behind one component,
`editor/DraftEditor.vue`:

- **Loaded only when the editor opens**, by a dynamic `import()`, as
  Help is (#1336 K), so it stays outside the 150 KB initial budget
  (E2).
- **Modes:** Markdown through `@codemirror/lang-markdown`; LaTeX
  through the `stex` mode of `@codemirror/legacy-modes`, chosen by the
  draft's suffix.
- **Spelling** is the browser's own spell checker: the content element
  carries `spellcheck="true"` (`EditorView.contentAttributes`). No
  dictionary ships.
- **`draft style` findings inline** through `@codemirror/lint`: after a
  save, the editor calls #1269's `GET /api/draft/style` (row 40, a
  tier-1 read) for the draft and shows each Vale finding at its line,
  with its rule and message. The gate's unknown citekeys are shown the
  same way, and in a list under the editor that moves to a line when one
  is chosen.
- **The CSP comes first.** CodeMirror injects its styles at run time;
  E1 measures how today's `style-src 'self'` treats them, through
  constructed stylesheets and through the `<style>` element that
  `EditorView.cspNonce` labels. **If they are refused** (decided,
  owner, 2026-12-02), the CSP gains a nonce, never `'unsafe-inline'`:
  - the middleware picks `secrets.token_urlsafe(16)` per page request
    and sends `style-src 'self' 'nonce-<n>'`;
  - `index.html` is served through a route that fills
    `<meta name="csp-nonce" content="__CSP_NONCE__">` per request,
    instead of as a static file;
  - `DraftEditor.vue` reads the meta and passes
    `EditorView.cspNonce.of(nonce)`.

  A style without this page load's nonce, such as one a parsed passage
  carried into the page, stays refused; a test plants one and asserts a
  `securitypolicyviolation`. The textarea is not shipped.

  **Already built, in #1336 (owner, 2026-12-02).** The nonce exists
  before this issue starts, built as the three points above say, for
  Reka UI's splitter cursor: the middleware's `PAGES` and `policy`,
  the page route in `webapp/_app.py`, and `frontend/src/lib/nonce.ts`,
  whose value `App.vue` hands to Reka's `ConfigProvider`; the planted
  `<style>` test is in `frontend/e2e/app.test.ts`
  ([plans/1336-shell-agent-pane.md](1336-shell-agent-pane.md), S2's
  note). `DraftEditor.vue` reuses it with
  `EditorView.cspNonce.of(cspNonce(document))`. E1 still measures how
  CodeMirror's styles fare; the fallback it would trigger is already in
  place, so a failing E1 means only passing the nonce, not building it.

Monaco was rejected: no browser spell check, not supported on mobile,
about 2 to 4 MB plus web workers, and more CSP change. A rich-text
editor re-serialises Markdown and so rewrites citekeys (Q1).

## E. No uploads

The owner decided there are no uploads (Q2). `papers/` and the `.bib`
export live in the project folder the person launches the webapp from,
and the person manages those files themselves: they copy a PDF into
`papers/` or export a `.bib` from their reference manager, as today,
and then run Sync (#1271). So this plan has no upload route, no
per-route upload limit, no staged `.bib` and no PDF target, and the
1 MiB body cap (`_guards.py:10`) holds for every route but, if E3 says
so, the draft save (D). Writes to `papers/` and the `.bib` stay always
denied to the agent (APPROVAL-MODEL.md). #1272's checklist item "An
upload above its limit is refused before its body is read" no longer
applies; the issue body needs updating to say so.

## F. Which buttons light up

\#1343 H's rule: the PR that builds a route sets `ready`, adds `run`
and its confirmation; the element does not change.

| Screen | Action | Row | Slice |
| --- | --- | --- | --- |
| Paper pane (#1337) | **Pick**, on a quotable passage; on a page block it stays `aria-disabled` with "A whole page is not quotable" | pick | S3 |
| draft steps, every stage (#1343) | **Snapshot** | 16 | S1 |
| draft steps, Outline | Outline from draft (new entry), when there is a draft and no `outline.md` | 98 | S3 |
| draft steps, Draft | Edit (new entry) | save | S6 |
| draft steps, Output | References (new entry) | 37 | S6 |
| draft steps, Check | **Accept finding**, per agenda item | 83 | S7 |
| book subway, Sign-off 1 | **Sign the outline** | 43 | S5 |
| book subway, a chapter | **Accept chapter**, per unit | 49 | S5 |
| landing (#1342) | **Book** card: a Start a book dialog | 41 | S7 |
| Paper pane header | Write summary (new entry) | 56 | S7 |

**The other rows** (11, 12, 14, 15, 18, 22, 25, 27, 32, 34, 36, 47, 91,
93) get a #1269 `CommandView` write form each, filtered to the route's
body, posting through `confirmThen`, as #1270 E did for tier-2 rows
with no view.

**Stay disabled:** Assemble (no CLI command, #1343 H). Sign-off 2 shows
as "not recorded" (#1343 Q2 (a)).

## G. The agent reaches none of this except through `decide`

**`tests/core/policy/test_decide_tier4.py`**, one case per tier-4 row
read from `rows.py` (`tier == 4`), each with a sample line in the
skills' form on `dt-overview/survey.md`, on a second draft, and on
`twin-basics`:

| Scope | Rows | Verdict |
| --- | --- | --- |
| `read` | every tier-4 row but 98 | *ask* |
| `draft:<bound>` | 11, 12, 14 to 16, 18, 22, 34, 36, 37, 91, 93 on the bound draft or its `figures/` | *allow*, no card (B4, F1) |
| `draft:<bound>` | the same rows on the other draft | *ask*, with `bind` |
| any, any grant held | 25, 27, 32, 41, 47, 83 | *ask*, `every_time`, no grant |
| any, any grant held | 43, 49 | *ask*, `sign_off`, answers `["once", "deny"]` |
| any | 98, in every spelling | *deny*, rule 3, no card |

**The guard, for real** (`tests/cli/test_scope_guard_signoff.py`): on a
copy of the sample project, with the scope file `draft:` bound to the
book's unit draft and a held *conversation* grant in the session,
`python -m chitragupta.draft spec sign content/drafts/twin-basics`
raises `WriteScopeRefused` and writes no `signoff.md`; with a one-shot
entry for exactly that line, it writes one. `dossier skeleton` is
refused with a one-shot entry too.

**End to end** (S8, `tests/webapp/agent/test_tier4_agent.py`, #1335's
fake Claude Code): bound to the unit's draft, the fake runs `draft spec
sign`; an `approval` event with the sign-off text and `["once",
"deny"]` arrives; answering `conversation` is `422`; *deny* writes
nothing; *once* writes `signoff.md`. The fake running `dossier
skeleton` gets a `refusal` with `by: "policy"` and no `approval`. A
`Write` to `outline.md` under the bound draft asks
(`outside_scope`, #1339 A), and the file is unchanged before the answer.

## Facts to measure first

**No new harness fact.** The agent side is #1335's and #1339's:
`decide`, the guard, the cards and the channels are measured
(`docs/HARNESS.md`, "Approval channels and per-call checks") or
measured in their plans. G adds cases, not facts.

Browser and server facts, each measured in the slice that first relies
on it, and recorded in the PR and `frontend/e2e/README.md`:

| # | Fact | How |
| --- | --- | --- |
| P1 | the longest quotable passage on the sample and the owner's corpus, so a pick line's length is known | a script over `paper_passages` for every ledger key; recorded only |
| E1 | CodeMirror 6's runtime styles (constructed stylesheets, and the `<style>` element `EditorView.cspNonce` labels) raise no `securitypolicyviolation` under today's `style-src 'self'` | measured first, before the editor is built: the smoke test opens the editor in chrome-headless-shell and Firefox with a CSP violation listener; a failure means the per-page style nonce (decided, owner, 2026-12-02), never `'unsafe-inline'` |
| E2 | the editor chunk's gzipped size (CodeMirror, both modes and the lint extension), loaded on demand outside #1336's 150 KB initial budget | the budget check's per-chunk print |
| E3 | the largest draft in the owner's project, as JSON, against the 1 MiB cap | one run; recorded |
| E4 | the browser's spell checker marks a misspelt word in the editor, in Chrome, Firefox and (by hand) Safari | the smoke test types a misspelt word and checks `spellcheck` on the content element; the mark itself is checked by eye and recorded |

## Slices

One PR each, test-first per DEVELOPER-AGENTS.md, every local check run,
and the docs each touches swept. No slice lands before the owner
approves this plan (the issue's first checklist item).

### S1. The machinery, and the bookkeeping rows

- **Scope and files:** `webapp/_routes/_confirm.py` (A),
  `_routes/authored.py` (the helper: confirm, snapshot, gate),
  `_routes/dossier_authored.py` with rows 14, 16 and 18; the `DRAFTS`
  and `ROOT_ARCHIVE` areas in #1270's `_paths.py`;
  `frontend/src/authored/confirm.ts`, `ConfirmWrite.vue`; #1343's
  Snapshot `ready`; `docs/SECURITY.md`, "Local webapp": tier 4, its
  fingerprint and snapshots.
- **Tests first:** `tests/webapp/test_webapp_confirm.py`: each route's
  body without `expect` is `422`; a stale `expect` is `409` and writes
  nothing (`tree_state`, #1337); the endpoint writes nothing; the route
  census for the new routes. Parity per route against the CLI's `--json`
  on a fresh copy. `tests/webapp/test_tier4_routes.py`: every tier-4 row
  in `rows.py` has a route or is in `NOT_YET`. `test_decide_tier4.py`
  (G). vitest: `confirmThen` never posts without the primary button
  (a fake `request` records zero calls on Cancel, `Esc` and close);
  Snapshot rendered both ways equal.
- **Done:** the confirmation rule shown for three rows; the `decide`
  half of the sign-off item.

### S2. Picks in the core and the CLI

- **Scope and files:** `core/draft/dossier/_outline.py` (`picks:`),
  `_picks.py` (`add_pick`, `skeleton_text`, `build_dossier_skeleton`),
  `_status.py` (the report); `cli/draft/dossier.py` (the leaf);
  `core/policy/rows.py` (row 98) and `decide`'s rule 3; the guard's
  `refuse_always` site; `docs/DOSSIER.md` (the field, the skeleton),
  `docs/CLI.md`, `docs/USER-EDITS.md` (its Step 2 lists `outline.md` as
  a file not to hand-edit, against DOSSIER.md's "Written by you"; the
  line is corrected); `plans/1269-tier-table.md` already carries row
  98 (its section H).
- **Tests first:** on a copy of the sample, a pick on `survey.md`
  writes its title and six headings and the pick under its section; a
  second pick never regenerates (the first pick's lines unchanged); an
  existing `outline.md` keeps every line byte for byte, gains a missing
  heading at the end; a duplicate adds nothing; a page passage, a
  changed digest and an index out of range are refused; `dossier
  skeleton` refuses an existing outline; `dossier status` reports a
  pick under a heading the draft lost and a key absent from the ledger;
  `dossier outline --check` reports a malformed entry. #1335's row
  counts move to 98 and 22.
- **Done:** "A pick on a draft with no `outline.md` generates a
  skeleton …" and "A pick under a heading the draft no longer has is
  reported by `dossier status`".

### S3. Pick on the page

- **Scope and files:** `webapp/_routes/picks.py`: `GET
  /api/draft/dossier/pick-targets?draft=` (the core's `pick_targets`:
  whether the outline and draft exist, and each heading with
  `in_outline` and `in_draft`), the pick route, row 98's route;
  `frontend/src/paper/PickDialog.vue`; Pick and Outline from draft
  `ready`.
- **Tests first:** the four rows of B's table through the route; the
  pick's span equals the core passage when the body's `digest` is for
  a different text (`409`); vitest: the dialog lists the payload's
  drafts, defaults to the bound draft, shows "This creates
  `outline.md` from the draft's headings" when the targets say so;
  Pick stays disabled on a page block. Smoke: a pick on the sample at
  1440 and 375px, then the outline read back through row 23's route.
- **Done:** the pick half of #1337's disabled Pick; flows 1 and 2 from
  the page.

### S4. The skills read `picks:`

- **Scope and files:** `.claude/skills-common/references/genre-steps.md`
  §4; `.claude/skills/draft-reviser/SKILL.md`, the step that reads the
  outline; no issue or PR number in either.
- **Tests first:** the skill-text tests that pin field names name
  `picks:`; a skill-bench task with a picked outline.
- **Done:** a bench on Claude Code, three runs before and three after,
  shows the picked spans as `quote:` lines in `evidence.md` and the gate
  passing.

### S5. Sign-offs

- **Scope and files:** `cards.sign_off_text`; routes 43 and 49 in
  `webapp/_routes/book_authored.py`; the sources read for an accept;
  `frontend/src/book/SignDialog.vue`, `AcceptDialog.vue`; Sign the
  outline and Accept chapter `ready`;
  `tests/cli/test_scope_guard_signoff.py`.
- **Tests first:** the card and the dialog text equal; a moved digest
  `409`; parity with `spec sign --json` and `unit accept --json` on
  `twin-basics`; the guard test (G); vitest: no source checked by
  default, the text refetched when the name changes.
- **Done:** "A sign-off is recorded only by a person's confirmed click
  or a person's answer to the sign-off card", the route and guard
  halves.

### S6. The draft editor and the rewriting rows

- **Scope and files:** `webapp/_routes/draft_text.py` (D); rows 15, 22
  and 37 with their snapshot and gate; CodeMirror 6 in
  `frontend/src/editor/` (`DraftEditor.vue`, its lint source from
  `draft style` and the gate), with `@codemirror/lang-markdown`,
  `@codemirror/legacy-modes` and `@codemirror/lint` as dependencies;
  Edit and References `ready`. E1 runs first; on failure the editor
  passes the per-page nonce #1336 built (D).
- **Tests first:** a save gated, its result returned, a failing gate's
  save kept on disk; a stale `expect` `409`, then Keep mine; a running
  bound turn `409`; one snapshot for a run of saves, a second after an
  outside write; rows 15 and 37 snapshot first and gate after. vitest:
  the mode chosen by suffix; `draft style` findings and unknown
  citekeys mapped to lint diagnostics at their lines; the editor module
  imported only on open. Smoke: edit, save, see a failing gate's
  citekey and a `draft style` finding inline and jump to its line; E1
  to E4.
- **Done:** "A draft saved from the webapp is gated, and the gate's
  result is shown".

### S7. The remaining rows

- **Scope and files:** rows 11, 12, 25, 27, 32, 34, 36, 41, 47, 56, 83,
  91 and 93; the `CommandView` forms; Accept finding, the Book card and
  Write summary `ready`. `NOT_YET` empties.
- **Tests first:** parity and files written per route; `restore` lists
  and snapshots each draft it overwrites; `figure sync` without a path
  `422`; `spec init` refuses an existing spec (`409`, the core's
  `Conflict`).
- **Done:** every tier-4 row has its route.

### S8. The agent end to end, docs, release (closes #1272)

The upload slice is removed: the owner decided there are no uploads
(Q2, E). The slices after it move up one.

- **Scope and files:** `tests/webapp/agent/test_tier4_agent.py` (G);
  `docs/ARCHITECTURE.md`'s module table; `docs/APPROVAL-MODEL.md`'s
  always-denied list, which already names `dossier skeleton`, checked
  against the code; CHANGELOG; the MINOR bump and the release.
- **Tests first:** the end-to-end test; the full smoke test.
- **Done:** the end-to-end half of the sign-off item; coverage and the
  citekey item, checked one by one in the PR body. Closes #1272.

## Versioning

S1 to S7 are PATCH bumps, each from `main` when its PR opens. S8
carries the issue's one MINOR and its release. Everything is additive:
the routes, `dossier skeleton`, the `picks:` field and its payload
keys, and the status line. One text changes: `dossier outline`'s
empty-section problem names `picks:`. The CHANGELOG names each.

## Risks, and what the plan rules out

**Boundaries.**

- `webapp/_routes/` imports the core, #1337's executor and
  `webapp/agent/` (for the bound-turn check), never `cli/` or
  `argparse` (`tests/test_import_direction_scan.py`, as #1270 S1
  extends it).
- `_picks.py` lives in `core/draft/dossier/` and imports
  `paper_passages` from the same layer; it imports nothing from
  `webapp/` or `cli/`. `cards.py` stays standard library and
  `core/refusals.py` only (#1335's lightness test).
- No core function prints or exits; refusals are typed.
- The page computes no domain state: targets, texts, digests and
  sources all come from the server; the editor shows `draft style`'s
  and the gate's findings as the server returns them.
- C1 and C2 hold for every new module (`docs/CODE-STANDARDS.md`).
- **No new gate and no citekey invented.** A pick's citekey is the
  ledger's, an accept's sources are the draft's own keys the person
  ticks, and the save writes the person's text. Tests use the sample
  project's five keys, and `<citekey>` where a missing one is needed.

**Ruled out:** a route that deletes authored content; a pick from text
the browser sends; regenerating or rewriting `outline.md`; any route,
grant or scope that records a sign-off without a person; a bulk
accept; a save that adds or rewrites a citekey to pass the gate; a
global body-cap rise; `'unsafe-inline'` in any CSP directive; Monaco; a WYSIWYG
editor; any upload route, of a PDF or a `.bib`.

**Risks.**

- **A terminal edit between the fingerprint check and the write** is
  lost. The window is one executor call; the snapshot before a save
  and before each risky row keeps what was there.
- **The agent's stale whole-file write after a person's save** (#1339
  D2): Tell the agent, and the snapshot, are the remedy.
- **Long picks.** A Docling table can be one long passage; P1 says how
  long a line gets. A pick is still one line and still verbatim.
- **Re-parsing moves a pick's page.** Nothing re-locates picks; the
  quote a skill records from one is checked by `review quotation` where
  it is quoted.

## Coverage

Python stays at 100% line and branch: `tests/core/draft/dossier/`
carries the field, the skeleton, `add_pick` and the status report;
`tests/core/policy/` the row, rule 3 and `sign_off_text`; `tests/cli/`
the new leaf and the guard test; `tests/webapp/` the confirmation, every
route and the save; `tests/webapp/agent/` the end-to-end case. vitest
stays at 100% line, branch, function and statement per file:
`confirm.ts` and the dialogs' pure helpers and the editor's lint mapping
carry the branches, component tests the dialogs, the editor's wrapper
and the action entries. The smoke test counts toward neither bar.

## Questions for the owner

Both were answered by the owner on 2026-12-01, and D, E, the facts and
the slices apply the answers.

### Q1. Which editor edits a draft, under the CSP

The CSP is `style-src 'self'` and `script-src 'self'`, with no
`unsafe-inline` and no `worker-src` beyond `default-src 'self'`
(`_middleware.py:13-17`). Drafts are Markdown or LaTeX, and the gate
reports problems by line.

- **(a) A plain `<textarea>`**, monospaced. No dependency and nothing
  to measure, but no line numbers, so a gate failure's line cannot be
  shown beside the text.
- **(b) CodeMirror 6**, with its Markdown and LaTeX (`stex`) modes,
  loaded on first open. Line numbers, search, and a jump to the gate's
  line. It styles itself through constructed stylesheets, which E1
  must show the CSP allows; if E1 fails, a per-page style nonce is
  added (decided, owner, 2026-12-02), never `'unsafe-inline'`.
- **(c) Monaco.** Needs web workers and inline styles, so a CSP change,
  and is several times (b)'s size.
- **(d) A rich-text editor** (TipTap, Milkdown). It re-serialises
  Markdown, and a re-serialised `[@key]` or `\citep{}` is a rewritten
  citekey; ruled out by the one invariant.

**Decided (owner, 2026-12-01): (b), CodeMirror 6.** Markdown via
`@codemirror/lang-markdown`; LaTeX via the `stex` mode from
`@codemirror/legacy-modes`. Spelling through the browser's own spell
checker (`spellcheck` on the content element). `draft style` (Vale)
findings shown inline via `@codemirror/lint`. Loaded only when the
editor opens. The CSP's handling of its runtime styles
(`EditorView.cspNonce`) is measured first (E1). If the CSP refuses
them, a per-page style nonce is added (decided, owner, 2026-12-02,
over a plain textarea), never `'unsafe-inline'`. Monaco was rejected:
no browser spell check, not supported on mobile, about 2 to 4 MB plus
web workers, and more CSP change. D and S6 build it.

### Q2. How an upload is bounded, and where it lands

- **(a) No uploads.** The person copies a PDF into `papers/` or
  exports a `.bib` from their reference manager, as today. The upload
  slice is dropped and no limit changes.
- **(b) Raw bodies with a per-route limit**: a PDF to the path its
  `.bib` entry names, a `.bib` staged and confirmed with the citekeys it
  adds and removes; 64 and 16 MiB until measured; refused at
  `Content-Length`, before the body.
- **(c) Chunked uploads under the 1 MiB cap**: no guard change, but the
  server holds partial uploads, and a test of "refused before its body
  is read" covers only each chunk.

**Decided (owner, 2026-12-01): no uploads at all, (a).** `papers/` and
the `.bib` export live in the project folder the person launches from,
and they manage those files themselves. The upload routes, their
limits and the upload slice are removed from this plan (E), and the
other slices move up one.

Nothing else here conflicts with `docs/APPROVAL-MODEL.md` or the tier
table: every route is a tier-4 row the table assigns to #1272, or a
write with no CLI row (the pick, the save) made only by a person's
click; row 98 is the CLI mode the issue requires, added as always denied
and now in the tier table; and the agent's path to every row is
`decide`'s, unchanged. One documentation conflict is fixed in S2:
`docs/USER-EDITS.md` tells a person not to hand-edit `outline.md`, which
`docs/DOSSIER.md` says the person writes.
