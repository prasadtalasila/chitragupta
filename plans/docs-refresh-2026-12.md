# Docs refresh: features shipped since 6.155.0

Status: **done in PR #1473, 9.15.0.** Issue #1472, on the branch that
also closes #1471.

**Written for** whoever next audits the docs, and the reviewer of this
branch. **Assumed:** the code at 9.15.0, and the ground rules of
[docs-refresh-2026-10.md](docs-refresh-2026-10.md), which still hold.
**Not covered here:** the six `WRITE-A-*` guides and pages outside the
mkdocs site, which this audit does not touch; the dossier snapshot,
rollback and export changes of #1471, documented by their own commits.

## How it was audited

Every first-parent commit in `v6.155.0..24e94c56` (194 commits, each a
squash-merged PR) was read, split in two halves of 97. Each was marked
user-facing or not; for each user-facing change the page that documents
it was found and its current text checked against the current code,
with a file and line for every claim. 86 commits are not user-facing,
93 are documented correctly, and 15 left a page missing something or
saying something the code no longer does.

## What this branch changes

- `docs/CLI.md`: the `draft registry build` row names all four files,
  each page's source and every way the build stops; `review synthesis`
  and `review uncited` list the `digest` genre; `os-deps` names
  `latexdiff`, `upmendex` and `imakeidx`; `draft style` says a malformed
  `style_exceptions.toml` exits 2; `doctor` lists every check it runs;
  the `dossier` tables gain `skeleton` and `status --steps`; the Schemas
  section describes the verb-less files without a count; the drafting
  layer has sixteen commands.
- `docs/book/REGISTRIES.md`: four registries, not three.
- `docs/DRAFT-ITERATION.md`: links to the dossier's file table rather
  than giving a stale count.
- `docs/web/QUICKSTART.md`, `docs/web/README.md`, `docs/web/EXPLORE.md`:
  a `chitragupta init` project is set up for three harnesses, so
  `chitragupta webapp` needs `--agent`; `--json` and the harness
  versions are listed.
- `docs/PACKAGING.md`: `doctor`, `corpus ledger`, `draft render` and
  `draft figures` show their current flags and checks.
- `docs/HOOKS.md`: the terminal policy's two hooks, written only into a
  scaffolded project.
- `docs/MIGRATION.md`: `content/tokens.jsonl` is not in a bundle.
- `docs/ARCHITECTURE.md`, `docs/LADDERS.md`: sixteen draft verbs and
  twenty `_dossier_*.py` modules.
- `README.md`: `dossier-explorer` among the skills.

## Left for later

- `chitragupta/cli/command_help.py` is code, not a page; nothing in it
  was found stale against the aid count (still eleven: `review activity`
  is not an aid, `chitragupta/core/review/activity.py`). One auditor's
  claim otherwise was checked and is wrong.
- `docs/FEATURES.md` could name `--json` and its schemas, learning a
  style from example papers, and `review activity`; each has a page.
- `APPROVAL-MODEL.md`, `TOKENS.md` and `INDEX.md` are built into the
  site but not in `nav:`.
- `docs/CLI.md` has no `chitragupta webapp` entry under "Every command
  and flag"; `docs/web/QUICKSTART.md` documents its flags.

## Per-commit record

### Commits 1 to 97

| commit | subject (short) | user-facing? | page | status | evidence / what to fix |
| --- | --- | --- | --- | --- | --- |
| 9d3623e1 | docs refresh; `Just` is review | yes (style rule) | WRITING-STANDARDS.md §9 | fine | line 307 says `Just`: no (`review`); matches style_rules.py:56-62 |
| c3bc0b9c | cap SKILL.md sizes | no | -- | n/a | skill-size tests, shared references |
| 33bb9242 | Glossary / List of Symbols pages | yes | CLI.md registry; book/REGISTRIES.md | fine | glossary half correct; the notation half went stale with ccaf0358 (see that row) |
| efa4c7ef | drop raw LaTeX from md render | yes | CLI.md render ("dropping raw LaTeX") | fine | |
| 988d81e7 | math spans by named rules | yes | DOSSIER.md:47; writing-standards/mathematics.md "Not mathematics" | fine | |
| ccaf0358 | math.md `## Symbols` table | yes | CLI.md:1690; book/REGISTRIES.md:124 | **stale** | CLI.md:1690 says `build` rebuilds "`terms.md`, `claims.md`, `xrefs.md`" and writes the List of Symbols "from the units' `scope.md` glossaries", refusing only "if a glossary bullet cannot be printed or pandoc is missing". Code: build writes four files incl. `symbols.md` (core/draft/registry/_markdown.py:15-20); List of Symbols comes from each unit's `math.md` `## Symbols` (registry/_symbols.py:1-2, _pages.py:96-108); unresolved symbol links/pointers and unmapped/malformed rows also block (_symbols.py:163-167). REGISTRIES.md:124 also says "the three registries" (four) |
| b8e3a59a | figure looks under --output-dir | yes | CLI.md render `--output-dir` | fine | |
| a879659e | cite only parsed; BareCitekey | yes | CLI.md gate, style table; WRITING-STANDARDS §16 | fine | gate text names parsed requirement and statuses |
| a9ce1bc8 | CI tests in parallel | no | -- | n/a | |
| f0d6238a | unit-prefixed heading labels | yes | RENDERING-FLOW.md | fine | |
| 3274c73f | mathematical-prose rules | yes (skills) | writing-standards/mathematics.md | fine | |
| c0f2eb81 | figure look --output-dir, 10pt margin | yes | CLI.md figure look | fine | flag, refusal and 10pt crop all documented |
| 9b656e2f | figure check --page | yes | CLI.md figure check | fine | 453pt/437.5pt and auto-choice documented |
| 17b282f4 | front matter, appendices, back matter | yes | CLI.md spec/unit; book/FRONT-MATTER, APPENDICES, BACK-MATTER | fine | `--author`, templates, orphaned records, `Appendix A:` drop (APPENDICES.md:81-84) all present |
| 5f9bf427 | private-use markers; parsed-only passages | yes | CLI.md, RENDERING-FLOW.md, LADDERS.md:296-302 | fine | LADDERS wording matches passages.py:116-122 |
| ce7bcaac | figure check: late shadows, tag clearance to ink | yes | figure-checks/CONNECTORS.md:81-116 | fine | stroke-edge measure and cgtag 1.5mm (inner 0.5 + outer 1mm, cg-figstyle.tex:209) agree |
| 0698a895 | stale help text, sample project | yes (help) | -- | fine | topic app panel since removed; no page names it |
| e19021ee | book index | yes | CLI.md registry/render; book/BOOK-INDEX.md | fine | see a76b9ba1 for upmendex missing from os-deps row |
| f72a8e8f | review digest as a survey in sources' words | yes | VERBATIM-DIGEST.md, REVIEW.md, CLI.md | **stale** | CLI.md synthesis table (2165-2169) and uncited table (2214-2218) list no `digest` row, though `--genre` choices include it. Code: core/review/_units.py:31-32 `"digest": "paragraph"`, :51-52 `"digest": "ordinary"`. WRITING-STANDARDS §11 already has the digest row |
| 1825ebaf | research-paper genre | yes | CLI.md, DOSSIER.md, DRAFT-ITERATION.md | **stale** | DRAFT-ITERATION.md:66 "the ten files"; DOSSIER.md:31-34 and code (`dossier/__init__.py:27-80`) give README + seven core + five optional (`math`, `outline`, `paper`, `style`, `figure-conventions`) |
| 7d59eef8 | rc-daemon supervisor | yes (Docker) | DOCKER.md | fine | |
| 9b5651f0 | Vale 3.26.0 | yes (install) | DOSSIER.md:384 | fine | matches install_full_pipeline.sh:357 |
| fa9dae41 | demo-recorder skill | no (developer-only) | -- | n/a | |
| 3bcbd49f | demo-recorder install script | no | -- | n/a | |
| 9aa75085 | Glossary/Symbols running heads | yes (bug fix) | -- | fine | no page contradicts |
| c6293873 | style exceptions, AcronymCase | yes | CLI.md style; WRITING-STANDARDS.md:405-419 | **missing** | CLI.md:1503-1504 says `draft style` "exits 0 whatever it finds" and never mentions that a malformed `content/style_exceptions.toml` is refused with exit 2 (style_check.py:265-276 raises `UsageRefused`, exit_code 2 at core/refusals.py:42-44) |
| a76b9ba1 | draft diff redline | yes | CLI.md draft diff; os-deps row | **missing** | `draft diff` itself fine. CLI.md:2651's os-deps package list omits `latexdiff` (installed at install_full_pipeline.sh:187, needed by `diff --format pdf`) and `upmendex`/`imakeidx` (lines 299-314, needed by `registry index`); PACKAGING.md does not mention latexdiff either |
| 327e67ca | remote control without prompts | yes (Docker) | DOCKER.md:248-253, 381-383 | fine | defaults match rc-daemon.sh:26 and docker/docker-compose.yml |
| 9cbaf678 | skill-bench skill | no | -- | n/a | |
| d5f33a86 | split writing standards into layers | no (docs restructure) | -- | n/a | |
| a9c69d74 | bench handoff measurement | no | -- | n/a | |
| cc65f47a | shrink survey-writer | no (skill text) | -- | n/a | |
| b40c3253 | findings cite moved standard files | yes (finding text) | -- | fine | |
| 18adc5e9 | critique loop behind pointer | no | -- | n/a | |
| 56a7c735 | shrink book-assembler | no | -- | n/a | |
| e6cef01f | shrink draft-reviser | no | -- | n/a | |
| b392448a | shrink review-digest | no | -- | n/a | |
| c8413d94 | shrink agenda-reviser | no | -- | n/a | |
| 75afc3f8 | shrink corpus-reviser | no | -- | n/a | |
| a7bb1609 | shrink textbook/thesis/tutorial | yes (tutorial captions) | FIGURE-DRAWER.md | fine | |
| 697028a6 | shrink deep-research | no | -- | n/a | |
| 5cbb9e65 | fix skill-shrink review findings | yes (thesis figure floats) | FIGURE-DRAWER.md | fine | |
| 09de0378 | release 6.174.0 | no | -- | n/a | |
| 4570438a | SKILL-STRUCTURE page | no (docs) | -- | n/a | |
| 14103ed4 | click-style --help tree | yes | CLI.md:714-716, README.md:211 | fine | live `--help` output matches |
| bdea660c | click-style --help everywhere | yes | CLI.md, PACKAGING.md:89 | fine | no lowercase `usage:` left in docs |
| 725aa8df | release only X.Y.0 | yes | PACKAGING.md:13, 39-44 | fine | |
| 4c5a7c71 | figure from photo of corrections | yes | MANUAL-FIGURE.md | fine | |
| 9862c8cb | readable figures, shorter site | no (docs) | -- | n/a | |
| 7254a882 | cliches, hype, machine-prose rules | yes | WRITING-STANDARDS.md §4/§9, AGENDA.md | fine | |
| 0fd52e29 | diff --help summary | yes | -- | fine | |
| cde4dbd0 | arrowheads, coincident, covered tags | yes | figure-checks/CONNECTORS.md, NODES.md | fine | |
| c31f7265 | join test pools | no | -- | n/a | |
| 98721942 | join every test pool | no | -- | n/a | |
| 823176a9 | several quote: lines | yes | DOSSIER.md:474-512, CLI.md quotation, REVIEW.md | fine | |
| ce254141 | .tex preview keeps figures; preamble | yes | RENDERING-FLOW.md:434-445 | fine | `<stem>.preamble.tex` / `preamble.tex` matches _tex_preview.py:56-66 |
| 0992f1b3 | opt-in spelling correction | yes | CONFIG.md:270,294; RETRIEVAL.md; CLI.md retrieve | fine | default false matches config.py:181 |
| 532bb6c8 | steady Codex/OpenCode bench | no | -- | n/a | |
| 24144722 | bench three local models | no | -- | n/a | |
| 6d455624 | cg-collections, renamed citekeys | yes | CLI.md:873-905, 926-966; ZOTERO.md; DRAFT-ITERATION.md | fine | |
| 34922f25 | rename chains, atomic apply-renames | yes | CLI.md:880 | fine | |
| 0fef909c | Poetry to uv | yes (install) | CLI.md install stages, ARTWORK.md:171 | fine | no stale Poetry instruction in nav pages; PACKAGING.md:272 refers to poetry-core, still the build backend |
| 02d06da6 | ai-images skill | yes | README.md:158,214; FEATURES.md:206; ARTWORK.md | fine | |
| 34d4f66c | trim test comments | no | -- | n/a | |
| 084a3cba | trim code comments | no | -- | n/a | |
| 17d50d79 | webapp foundation | yes | web/QUICKSTART.md:19-32; PACKAGING.md | fine | `--port`, `--no-browser` documented; note CLI.md's "Every command and flag" has no `webapp` section (low priority, below) |
| 6d44dc7d | REVIEWER-COPY page | no (docs) | -- | n/a | snapshot topic, skipped |
| 5603ea4a | import-direction ratchet | no | -- | n/a | |
| 5e64d51d | move topic app tests | no | -- | n/a | |
| e3b425d4 | figure into core/ | no | -- | n/a | |
| 19bb1b14 | review into core/ | no | -- | n/a | old `review.<aid>` form documented as an error in ARCHITECTURE.md |
| 2b929b5b | draft modules into core/ | no | -- | n/a | |
| 2e2df3a6 | draft packages into core/ | no | -- | n/a | |
| 62365da1 | corpus layer into core/ | no | -- | n/a | |
| 74ab3330 | shared modules into core/ | no | -- | n/a | |
| 98e1dd13 | frontend toolchain | no (developer) | -- | n/a | `frontend-deps` stage is in CLI.md |
| ec9bb040 | config into core/ | no | -- | n/a | |
| 90a4d0eb | serve built webapp; doctor check | yes | PACKAGING.md:178-193; CLI.md:739-745 | fine | messages match core/webapp_build.py:19-31 |
| 24ed8f29 | ship built webapp | no (packaging) | PACKAGING.md:157-175 | n/a | documented anyway |
| 925441f9 | corpus front ends into cli/ | no | -- | n/a | |
| cba6c322 | third-party notices | no | -- | n/a | |
| 0f988008 | draft front ends into cli/ | no | -- | n/a | |
| 2994149b | review/enrich/figure dispatchers | no | -- | n/a | |
| 3d39c762 | figure command per verb | no | -- | n/a | |
| 1668548b | webapp cli/serve split | no | -- | n/a | no page uses `python -m chitragupta.webapp` |
| e0ea3fc2 | command tree into cli/ | no | -- | n/a | |
| 2e4ea338 | core/printing split machinery | no | -- | n/a | |
| 5abcb67b | split ledger/topics | no | -- | n/a | |
| dd56de75 | split four review aids | no | -- | n/a | |
| d956c76c | split remaining aids | no | -- | n/a | |
| bb6d51a9 | split review agenda | no | -- | n/a | |
| 8637cd8f | split corpus sync | no | -- | n/a | |
| aa44eba3 | split enrich | no | -- | n/a | `--for-draft` exit 3 documented (CLI.md enrich) and matches _scope.py:54-55 |
| b9bb23ea | split corpus discover | no | -- | n/a | |
| 83c8d6c4 | split gate and five verbs | no | -- | n/a | |
| 2cd97018 | gate: missing path exits 2 | yes | CLI.md:1059-1077; HOOKS.md:445-448 | fine | |
| 2365e006 | malformed topic_seeds.json one line | yes | CLI.md:986-989 | fine | |

### Commits 98 to 194

| commit | subject (short) | user-facing? | page | status | evidence / what to fix |
| --- | --- | --- | --- | --- | --- |
| df144e89 | split draft retrieve | no | -- | n/a | internal split |
| 3a770b04 | split dossier reads | no | -- | n/a | internal split |
| 8a594377 | split dossier writes | no | -- | n/a | internal split |
| 93caf72a | split spec/unit/registry | no | -- | n/a | internal split |
| c8f4ba86 | split doctor/init/install | no | -- | n/a | internal split |
| 7f075623 | split draft render | no | -- | n/a | internal split |
| 602a3532 | split draft diff | no | -- | n/a | internal split |
| 7e54f2a0 | split figure verbs | no | -- | n/a | internal split |
| 67a2b59b | correct stale paths in messages | no | -- | n/a | changes message wording only |
| f2ce1514 | print split-built fields in --json | yes | CLI.md Structured output, AGENDA.md | fine | `written`, `accepted_now`, `status <draft> --json` fields are documented (CLI.md:243-345, 1276-1290) |
| a5af72dd | hard import rules, 7.4.0 | no | -- | n/a | developer rule |
| 406e0c24 | webapp build and how it ships | yes | PACKAGING.md "What carries the webapp" | fine | PACKAGING.md:157-195 |
| 5d23343f | apply-renames refuses with no dossier | yes | CLI.md dossier table | fine | CLI.md:1185 "a draft with no dossier (run `dossier init` first)" |
| 0e9515e2 | verb and notes on review aids' JSON | yes | CLI.md Structured output | fine | envelope table CLI.md:252-257 |
| 93502547 | envelope on twelve more docs | yes | CLI.md | fine | `dossier_versions` and the exit 1 for no dossier are documented (CLI.md:328, 1265-1268) |
| d7932469 | canonical `command` | yes | CLI.md | fine | CLI.md:259-275 |
| 7f588ac8 | refusal under --json | yes | CLI.md "A refusal under --json" | fine | reason enum matches `assets/schemas/refusal.schema.json` and every `REASON =` in code |
| 062c31b2 | --json on ledger, topics, gate... | yes | CLI.md | fine | only `init` and `install` lack `--json` in code, as CLI.md:502 says |
| 6fad6760 | --json on twelve read views | yes | CLI.md | fine | as above |
| b9ad8307 | optimise PNGs/GIF | no | -- | n/a | assets |
| f1c7867b | docs/ in wheel only | no | -- | n/a | reverted by abfb4d35 |
| 38d8b618 | --json on regenerable writers | yes | CLI.md | fine | CLI.md:332-345 |
| 0a913907 | --json on authored-content cmds | yes | CLI.md | fine | dossier write keys CLI.md:1292-1306 |
| abfb4d35 | revert #1352 | no | -- | n/a | packaging revert |
| 423b7f2c | refuse a draft path naming no file | yes | CLI.md gate/references/evidence/render | fine | CLI.md:1059-1063, 1123-1126, 1161-1164, 1441-1445 |
| af90cf94 | sync/enrich JSON Lines | yes | CLI.md JSON Lines | fine | CLI.md:405-470 |
| 29052646 | `view` on agenda/digest | yes | CLI.md, AGENDA.md | fine | CLI.md:286-289 |
| e0b2b48e | type discover payload | no | -- | n/a | typing |
| a8f52cd6 | JSON Schema per --json doc | yes | CLI.md Schemas | **stale** | CLI.md:477 "Seven files belong to no verb", then lists 7. Today `chitragupta/webapp/api_shapes.py:20-47` registers 22 `api/*` shapes (job, agent-scope, agent-rollback, confirm, pick-targets, picked, draft-text, draft-saved, dossier-file(s), dossier-saved, review-files, review-index, rendered-files, rendered-markdown, topic-graph, authored, ...), and `assets/schemas/webapp/` also holds `job-event`, `read-views.json`, `write-views.json` |
| c2100e5b | type remaining payload regions | no | -- | n/a | CLI.md "Every field is typed" still holds |
| dba4aa0b | validate docs against schemas in tests | no | -- | n/a | tests |
| 0676b2d7 | check skill/hook --json fields | no | -- | n/a | tests |
| 1b24cde4 | type webapp client from schemas | no | -- | n/a | internal; CLI.md:555-557 already says the page validates |
| 02475450 | approval model docs, CC facts | no | -- | n/a | docs and fixtures |
| d119f948 | CC draft-scope facts | no | -- | n/a | measurement |
| 71c87b40 | tier table and decide | no | -- | n/a | core, no surface on its own |
| e235128f | Codex facts | no | -- | n/a | measurement |
| 975bd801 | scope file and guard | yes | CLI.md refusal reasons | fine | `write_scope` listed (CLI.md:373-376) |
| 642c460d | OpenCode facts | no | -- | n/a | measurement |
| cb11e190 | Claude Code adapter, `--agent` | yes | web/QUICKSTART.md | **stale** | see the first item below (made stale by eb0ace33) |
| b9bbdd17 | owner decisions on approval model | yes | APPROVAL-MODEL.md (not in nav) | fine | not verified line by line |
| 24606b78 | embedding search uses the enrich interpreter | yes | CORPUS-SEARCH.md, CLI.md "Which interpreter" | fine | -- |
| 42d34363 | one agent session per tab | yes | web/README.md | fine | -- |
| 59e385ed | shell, Agent pane, approval card, Help | yes | web/README.md | fine | shortcut table matches `frontend/src/keys/shortcuts.ts:39-59` row for row |
| b8b8254d | webapp stop signal | no | -- | n/a | robustness |
| 80fe5c3e | Paper pane, ask agent | yes | web/README.md, web/OUTLINE-AND-RETRIEVAL.md | fine | -- |
| de9087bf | Codex in the webapp | yes | web/QUICKSTART.md, HARNESS.md | fine | Codex 0.173.0 floor is in HARNESS.md:498. QUICKSTART could name it (see item 1) |
| 082649e2 | keep project's Codex layer out | yes | HARNESS.md | fine | HARNESS.md:461 (a project's `.codex/rules/` refuses the start) |
| 3c4745ce | agent writes one bound draft | yes | DRAFT-ITERATION.md, web/DRAFT-ITERATION.md | fine | DRAFT-ITERATION.md:296-352. No page still names `content/.webapp/` |
| 1f856251 | Corpus pane, Ctrl+K, F3, retrieve exit 3 | yes | web/README.md, CLI.md retrieve | fine | CLI.md retrieve section, exit 3 |
| 7e0bf5bc | OpenCode in the webapp, ripgrep | yes | CLI.md install, HARNESS.md | fine | ripgrep at CLI.md:2651, 2658. The doctor line is covered under eb0ace33 |
| 2199622f | landing, explorer, ledger find/sort | yes | CLI.md corpus ledger, PACKAGING.md | **stale** (PACKAGING) | CLI.md:920-935 is complete. PACKAGING.md:97 lists only `--list, --status, --citekey, --collection, --collections, --json`. Code adds `--find --in --author --sort --desc --grouped --limit` (`chitragupta/cli/corpus/ledger.py:86-117`) |
| f370ed44 | `;`/`&&` shell lines | yes | APPROVAL-MODEL.md | fine | -- |
| 89e9d1a4 | Corpus pane stays a side panel | no | -- | n/a | layout fix |
| 2ec7b88f | hide short passages | yes | CONFIG.md `[webapp]` | fine | CONFIG.md:446-461 matches `core/config.py` and `config.toml.example:834` |
| 7f2148b9 | steps, book pipeline, webapp in --help | yes | DOSSIER.md, CLI.md spec | fine (DOSSIER) / **missing** (CLI.md ref table) | `dossier status --steps` is DOSSIER.md:751, but the CLI.md "Every command and flag" dossier tables (CLI.md:1176-1235) have no `--steps` row. The flag exists (`draft dossier status`: `--all --steps --json`) |
| 35e40c80 | way back Home | yes | web/README.md | fine | Ctrl+Shift+0 row |
| 6d458d05 | drafts by genre/folder/title | yes | web/README.md, CLI.md list --json | fine | -- |
| a54697f8 | four writing standards adopted | yes | WRITING-STANDARDS.md, REVIEW.md, DOSSIER.md | fine | REVIEW.md:127 (quotation checks the draft's own quotations) |
| fee913e6 | Gate on Assemble stop | yes | web/WRITING-A-BOOK.md | fine | table row "Assemble ... Status, Gate" |
| e0c9e2b9 | every read-only cmd in webapp | yes | -- | fine | Commands screen later removed (fababaad). No site page still names it |
| eb0ace33 | terminal policy, init scaffolds all harnesses | yes | LLM-AGENTS.md, HARNESS.md, CLI.md init/doctor, HOOKS.md, web/QUICKSTART.md | **stale** x3 | (a) QUICKSTART default-agent claim, item 1. (b) CLI.md:741-745 doctor list leaves out the terminal policy check (`core/doctor.py:287`). (c) HOOKS.md registry (HOOKS.md:119-125) leaves out the `PreToolUse *` and `PostToolUse *` terminal-policy hooks init writes (`core/terminal_profile.py:158-159`). No page still says `init --agent` |
| 649bcac5 | regenerable outputs from webapp | yes | web/* | fine | -- |
| 316fada6 | textbook Background and objectives | yes | writing-standards/genres/textbook-chapter.md | fine | -- |
| da2d825b | learnt style from example papers | yes | DOSSIER.md, styles/learnt-style.md, CLI.md | fine | FEATURES.md does not mention `dossier style --from` (optional, low) |
| 207802ee | pane drag restore | no | -- | n/a | layout fix |
| 02bd155d | sync/enrich as webapp jobs | yes | web/IMPORT-LIBRARY.md, WINDOWS.md | fine | -- |
| b9dd866c | agenda pdf with draft text | yes | REVIEW.md | fine | REVIEW.md:281-282 (skipped format deletes the earlier file) |
| 1c5e7216 | picks, editor, sign-offs, skeleton | yes | DOSSIER.md, web/* | fine (DOSSIER) / **missing** (CLI.md ref table) | `dossier skeleton` is in DOSSIER.md:336-341 and CLI.md:194 (quick run) and :690 (census), but not in the CLI.md dossier subcommand table (CLI.md:1176-1206) |
| 0cba8c9c | parity census, draft paper, dossier pick | yes | CLI.md | fine | census table is held equal to code by a test |
| 0bc44da3 | slow reads in fresh process | no | -- | n/a | internal lane |
| 7571f89d | slow verbs off core thread | no | -- | n/a | internal lane |
| 70124374 | Topics screen; remove discover --app/--html | yes | web/EXPLORE.md, EXPLORE-CLI.md | fine | no site page still mentions `--app`, `--html` or EXPLORE-WEB.md |
| 8cc98542 | book solutions policy | yes | book/SOLUTIONS.md, CLI.md | fine / **stale** (PACKAGING) | PACKAGING.md:108 render row lacks `--omit-solutions` (and `--index-terms`). Both are in code (`cli/draft/render.py:96,103`) |
| fababaad | draft workspace, one Corpus screen | yes | web/*, INDEX.md | fine | Continue chips and Render status texts match `frontend/src` |
| 35665945 | record plan shipped | no | -- | n/a | plans |
| 504ccc42 | agent text in one block | no | -- | n/a | bug fix |
| 84804fe7 | TexMathDelimiter | yes | CLI.md draft style, mathematics.md | fine | CLI.md style table |
| 2ea96351 | Check yourself blocks | yes | CLI.md SectionNoCheck, genre standard | fine | -- |
| fc4d4260 | bench of math sentence | no | -- | n/a | bench |
| 3b15d4c0 | refusal causes, security log | yes | APPROVAL-MODEL.md (not in nav), ARCHITECTURE.md | fine / **stale** (CLI.md doctor) | the log is documented. CLI.md:741-745 doctor does not say it reports the security log (`core/doctor.py:288`) |
| a7f6b3ab | headless genre skill under policy | yes | HARNESS.md, APPROVAL-MODEL.md | fine | -- |
| cc8e2535 | only Edit deny rules | yes | APPROVAL-MODEL.md | fine | -- |
| b3f0e01d | flaky tests, 3 product bugs | no | -- | n/a | bug fixes, no documented behaviour |
| 980ca208 | dossier page, review page | yes | web/README.md, web/DRAFT-ITERATION.md, web/REVIEW.md | fine | Ctrl+Shift+8/9 rows match code |
| 6ef8f8fc | ai-images --ref/--from | yes | ARTWORK.md | fine | -- |
| 74469402 | figure conventions | yes | CLI.md, DOSSIER.md, FIGURE-DRAWER.md | fine / **stale** (PACKAGING) | PACKAGING.md:117 "`chitragupta draft figures` \| *(none; takes a citekey)*". Code has `--draft`, `--section`, `--json` (`cli/draft/figures.py:35-37`). CLI.md:1757-1786 is right |
| bad4fed6 | no ask for safe reads | yes | APPROVAL-MODEL.md | fine | -- |
| 55342e63 | snippet-length bench | no | -- | n/a | bench |
| 4e8f5a64 | draft dossier discover | yes | DOSSIER.md, CLI.md, web/EXPLORE.md, FEATURES.md | fine | -- |
| 4ea1a8d0 | Draft › Render panel | yes | web/WRITING-A-DRAFT.md | fine | status texts match `frontend/src/outputs/RenderView.vue` |
| fddb5d43 | apply-renames drops a cited key | yes | CLI.md, DRAFT-ITERATION.md | fine | CLI.md:1185 |
| f81fd79e | Usage filters combine | yes | CLI.md, DOSSIER.md, web/EXPLORE.md | fine | CLI.md:1199 |
| 4836e0d7 | topic graph stale-citekey message | no | -- | n/a | message text |
| a410891a | --against takes a directory name | yes | CLI.md diff, REVIEWER-COPY.md, web/BACKUP.md | fine | CLI.md:1814, 1828 |
| 33487aba | review activity, place switcher | yes | CLI.md, REVIEW.md, web/REVIEW.md, web/README.md | fine | CLI.md:1925-1941. `--since`, `--limit`, exit 2 match the parser |
| 24e94c56 | token log per draft | yes | CLI.md, FEATURES.md, HOOKS.md, web/README.md, MIGRATION.md | fine / **missing** (MIGRATION) | `content/tokens.jsonl` (`core/tokens/_log.py:12`) is not in MIGRATION.md's "what lives in content/" table (MIGRATION.md:36-48). Export does not carry it either (`core/draft/dossier/_archive.py:22` ARCHIVE_ROOTS) |
