# WA-10: one schema per command payload, generated from the core (#1276)

Status: **complete, pending the 7.7.0 release; T0 to T6 have landed
(T6 carries the MINOR and closes the issue). The owner's answers to Q1
to Q12 recorded (2026-11-30).** Written 2026-11-30 on `pl-1276-plan` at `origin/main`
67a2b59b3 (7.3.40). Starts when #1275's closing PR (P9 in
`plans/1275-structured-results.md`) has merged.

**Written for** whoever implements #1276, one PR at a time, and for the
owner reviewing those PRs and cutting the release at the end. It says
what the schemas describe, how they are generated from the core's
`TypedDict`s, where the generated JSON Schema, TypeScript types and
validators live, which of them are committed (the schemas only), how
drift is caught and how a breaking change is reported, and the PRs in
order.

**Assumed:** #1280 has closed (every leaf has a `build_<verb>()` whose
return annotation is a `TypedDict` or a union of them, and J prints
every field the builders build); #1275 has closed as its plan says (the
envelope, `notes`, the refusal document, JSON Lines for `corpus sync`
and `enrich`, `results.command()` and its `REGISTRY`, `view` on
`discover`, `dossier_versions`); #1283 has closed (`frontend/` with
vitest at 100%, `src/api/generated/` already excluded from coverage,
ESLint and SonarQube).

**Not covered here:** webapp routes and their parity tests
(#1261, #1269 to #1273); the parameter spec a route validates a form against
(#1269); the standalone topic-graph app and its `payload.js` (#1277);
`--json` for `init`, `install` and `webapp`.

## Intent

Each `--json` document gets one JSON Schema file, generated from the
`TypedDict`s the core already declares, committed and shipped in the
wheel. The webapp's TypeScript types and runtime validators are
generated from those files whenever the front end is type-checked,
linted, tested or built, and are never committed. Tests check that the
schema files are current, that every printed document matches its
file, and that every field a skill reads still exists. A PR that
changes a schema says in its description which class of change it is
(D1); no test enforces the rule. Nothing in the core gains a
dependency. One PR changes output: `review agenda` and `review digest`
gain `view` (`report` or `recheck`), as `ledger` and `discover` have;
no other command computes or prints anything different. One PR at the
end carries the MINOR bump and is released.

## Decisions this plan builds on

Made by the owner; not reopened here.

1. The payload's shape is declared once, as a `TypedDict` in the core,
   by #1280 (owner, 2026-11-28, in #1276's body). The core keeps no
   third-party dependency: "`TypedDict` plus generation in the dev
   environment".
2. `assets/schemas/` is generated, committed and shipped in the wheel
   (owner, 2026-11-28). The webapp reads it as one of "two seams between
   the stacks": no Python file reads `frontend/`, and no TypeScript file
   reads `chitragupta/` (#1274, owner's comment, 2026-11-28).
3. The front end uses generated types and Ajv **standalone** validators,
   "run only in `api/client.ts`" (#1274's comment). `src/api/generated/`
   is excluded from vitest's 100% bar (owner, 2026-11-28; #1283 already
   excludes it from coverage, ESLint and SonarQube).
4. What counts as breaking (approved by the owner, 2026-11-28; #1275's
   decision 8): removing or renaming a field, changing its type or its
   nesting is MAJOR; adding an optional field is not.
5. Schema paths: one directory per word of the `verb`,
   `assets/schemas/draft/dossier/status.schema.json`,
   `assets/schemas/doctor.schema.json` (owner, 2026-11-30, #1275's Q15).
6. #1275's envelope: `verb`, `command`, `version` added to the
   top-level object, never wrapping it; review aids keep `notice`, `aid`
   and `draft`; every one-document payload ends with `notes` (owner,
   2026-11-28 and 2026-11-30). A refusal under `--json` is one document
   with `refusal: {reason, message, exit_code}` (#1275's D1). `corpus
   sync` and `enrich` print JSON Lines with `kind` first on every line
   (#1275's E).
7. Pre-rendered lines are allowed in a payload where the text is the
   object, and each is listed (owner, 2026-11-29, #1280's F Q11).
8. One MINOR bump per issue, on its last PR; every other PR is a PATCH
   (owner, 2026-11-29, #1275's Q1 and Q13).
9. npm dependencies of `frontend/` are pinned exactly, installed with
   `npm ci --ignore-scripts`; a bundled package's licence must be MIT,
   ISC, BSD-2-Clause, BSD-3-Clause or Apache-2.0; a development-only
   tool outside that list is recorded in `THIRD-PARTY-NOTICES.md`'s
   "Development-only npm tools" section (owner, 2026-11-29 and
   2026-11-30, #1283 and #1274). The Python `test` job installs no Node
   (#1283).
10. The standalone topic-graph app, `assets/webapp/payload.js` included,
    stays as it is until the webapp has a topic view (owner,
    2026-11-28, #1260 and #1277).

## How this was measured

**Run** from this worktree with `PYTHONPATH=.` under `.venv-full`
(Python 3.13.5; `chitragupta.__file__` printed by every script as this
worktree's `chitragupta/__init__.py`). Scripts and outputs are in the
session's scratch folder `p1276/`, not committed. Candidate libraries
that are not already in `.venv-full` were installed into a throwaway
venv (`p1276/venv-try`) and a throwaway npm directory
(`p1276/npm-try`), never into a project environment.

- **`inventory.py`**: walks the 68 leaves with `tests/cli/_census.py`'s
  `leaves()` and `builders()`, reads each builder's return annotation
  with `typing.get_type_hints`, and walks every type it reaches,
  recording `TypedDict`s, required and optional keys, bases, `Literal`,
  unions, `list`, `dict`, bare `dict`/`list`, `Any` and `object`. Also
  walks `SyncEvent` and `EnrichEvent`. Numbers in section A.
- **`perleaf.py`**: the untyped regions per leaf (A2).
- **`try_pydantic.py`**: `TypeAdapter(T).json_schema()` (pydantic
  2.14.4, already in `uv.lock` through FastAPI) for all 71 targets (69
  builders, 2 event unions): 71 generated, 0 failed, 0.10 s, 121 KB in
  all, deterministic on a repeat; 946 `title` keys, 78 `anyOf`, 30
  `const`, 6 `description` (from docstrings), 3 empty schemas (`Any`).
- **`try_stdlib.py`**: a standard-library walker of about 70 lines.
  After dropping `title` and `description`, its output equals pydantic's
  on 68 of 71 targets; the other 3 differ only in how `Any` is spelled
  (`{}` against `true`, a missing `items` against `{}`). In a strict
  mode that refuses bare `dict`, `list`, `Any` and `object`, it refuses
  16 targets (the 13 leaves of A2, counting agenda's and digest's two
  builders, plus `EnrichEvent`).
- **`try_msgspec.py`**: `msgspec.json.schema` (0.23.0, throwaway venv)
  fails on 5 of 71: any union of more than one `TypedDict` (`corpus
  ledger`, `corpus discover`, both event unions) and `object` (`enrich`).
- **`npm-try/gen_ts.mjs`**: `json-schema-to-typescript` 16.0.0 over the
  71 pydantic schemas: as generated, 940 exported types (a named alias
  for every titled property, `View`, `View1`, `MaxHops`); with property
  titles stripped, 159 exported types, 25 KB, 1,296 lines, 257 ms,
  byte-identical on a repeat, and `tsc` 6.0.3 under the front end's
  strict options accepts all 71 files. Unions of `TypedDict`s with a
  `const` `view` come out as TypeScript discriminated unions.
- **`npm-try/gen_ajv.mjs`, `per_ajv.mjs`**: Ajv 8.20.0 standalone (draft
  2020-12, `esm`, `strict`) over the same 71: no `eval` or `new
  Function` in the output and **no import** of any Ajv runtime module,
  so nothing of Ajv is bundled; deterministic on a repeat. One module
  per schema: 757 KB unminified in all, each module a single line.
  Minified and gzipped: median 1.2 KB, largest 5.2 KB (`corpus
  discover`); all 71 in one module, 45 KB (53.5 KB with every object
  closed).
- **Licences** (from `npm-try/package-lock.json`):
  `json-schema-to-typescript` pulls 13 packages, 12 MIT and `argparse`
  under PSF-2.0 (through `js-yaml`), plus `prettier`; `ajv` pulls 5, 4
  MIT and `fast-uri` BSD-3-Clause.
- **`validate_today.py`**: today's `--json` output on a copy of the
  synced sample project, validated with `jsonschema` 4.26.0 against the
  pydantic schemas: no document passes except `draft style`, each
  failing only on fields #1280's J and #1275 have yet to print
  (`written`, `allowlist`, `geometry_skipped`, `view`), or on `dossier
  versions` being an array; closing every object changed no verdict.
  This is why #1276 starts after #1275.
- **pydantic as a validator**: `TypeAdapter(LedgerFailures)
  .validate_python(...)` drops an undeclared key silently and coerces
  `"1"` to `1`.
- **`skill_paths.py`**: 36 field paths read by hand from the text of
  `agenda-reviser`, `draft-reviser` (`references/re-grounding.md`) and
  `.claude/hooks/style_check_hook.py`; 14 resolve in today's generated
  schemas, 22 fall inside an untyped region. Some nesting is assumed
  from the prose (for example that `same_pdf` sits on each `.dossiers[]`
  entry); P5 builds the exact table.
- **Repository facts** (grep): `jsonschema` 4.26.0 is in `uv.lock`
  through `chromadb` and `docling-core`; `fastjsonschema` and `msgspec`
  are not. 47 test files parse `--json` output (168 `json.loads` calls
  in files passing `"--json"`). `.gitattributes` pins `eol=lf`. `assets/`
  ships whole in the sdist and wheel (`pyproject.toml`'s `include`).
  `.pylintrc` lists third-party imports in `ignored-modules`, and the
  `lint` job installs only pylint, ruff and bibtexparser. `scripts/` is
  under the 100% coverage bar. The front end's only payload type today
  is the hand-written `Status` in `frontend/src/api/client.ts`, for
  `/api/status`, whose route returns `dict[str, str]`.

**Inferred, not run:** the event kinds #1275 P9 adds (`start`,
`progress`, the terminal lines), and the shape of the 46 untyped
regions (A2), which only reading their builders will settle; per-PR
file counts.

## A. The inventory

### A1. Counts

| What | Count | Where |
| --- | --- | --- |
| Leaves in the help tree | 68 | `tests/cli/_census.py`'s `leaves()` |
| Leaves with a builder | 67 | all but `webapp` |
| Builders | 69 | `review agenda` and `review digest` have two |
| Builders returning a union | 2 | `corpus ledger` (5 members), `corpus discover` (11) |
| Top-level payload types | 83 | 67 single + 5 + 11 |
| `TypedDict`s reachable from a builder or event union | 149 | 21 inherit from another `TypedDict` |
| `TypedDict`s with optional keys | 4 | `DiscoverTopic` and `DiscoverSearch` (`NotRequired`), `TldrShowPayload` (`total=False`, no required key), `CoveragePayload` (`corrections`) |
| `Literal` sites | 36 | 20 in payloads (18 `view`, discover's `resolved_via` and `max_hops`), 16 in events (`kind`, `channel`, `outcome`) |
| Nullable fields (`X \| None`) | 81 | |
| `dict[str, X]` fields | 34 | 13 are the aids' `written: dict[str, str]` |
| Recursive types | 0 | |
| Tuples, sets, `Path`, dataclasses | 0 | #1280's B5 rule holds |
| Leaves that print a document after #1275 | 65 | 68 less `init`, `install`, `webapp` |
| Of which JSON Lines | 2 | `corpus sync`, `enrich` |
| Event unions | 2 | `SyncEvent` (7 members), `EnrichEvent` (6) |

The event unions are module-level aliases in `core/corpus/sync.py` and
`core/corpus/enrich/run.py`. The builders' `on_event` parameter is
annotated `OnEvent`, not the union, so #1280's E ("the event union is the
`on_event` parameter's annotation") does not hold; B1 says how the
generator finds them.

### A2. Untyped regions

46 field sites in 13 leaves are a bare `dict`, a bare `list`, `Any` or
`object`. A schema says nothing about what is inside them, and a
TypeScript type for them is `unknown`.

| Leaf | Sites | Fields | Read by |
| --- | --- | --- | --- |
| `corpus discover` | 18 | every view's rows: `topics[]`, `topic`, `members[]`, `linked`, `brokerage`, `neighbourhood[]`, `results[]`, `groups[]`, `rings[]`, `overlap`, `semantic`, `semantic_only[]`, `overlap_only[]`, `hops[]`, `pairs[]`, `bridges[]`, `edges` | no skill; no webapp issue yet (#1277) |
| `review agenda` | 8 | `items[]`, `sources`, `stale_spans[]`, `accepted[]`; recheck `resolved[]`, `persisting[]`, `new[]`, `accepted[]` | `agenda-reviser` (`items[].class`, `.unattended`, `.id`, `.summary`, `.detail.message`, `.verbatim_id`, `resolved[].id`) |
| `review digest` | 6 | `items[]`, `spans[]`, `unverifiable[]`; recheck `resolved[]`, `persisting[]`, `new[]` | `review-digest` |
| `review verbatim recheck` | 3 | `resolved[]`, `persisting[]`, `new[]` | |
| `review verbatim scan` | 2 | `findings[]`, `tiers_not_run[]` | |
| `draft registry excerpt` | 2 | `terms[]`, `symbols[]` | |
| `draft dossier status` | 1 | `dossiers: list[Any]` | `draft-reviser` (`.dossiers[0]` and eight fields in it) |
| `draft style` | 1 | `drafts: list[dict[str, Any]]` | `style_check_hook.py` (`drafts[].findings[]`, `.language`) |
| `draft figures` | 1 | `figures: list[dict[str, Any]] \| None` | |
| `draft spec align` | 1 | `chapters[]` | |
| `draft spec seed` | 1 | `chapters[]` | |
| `review figure` | 1 | `findings[]` | |
| `enrich` | 1 | `StageOutcome.detail: object` (and `StageResult.detail` in `EnrichEvent`) | #1271's job runner |

Every nested field a skill or hook reads (A6) is inside one of these
regions; only top-level fields such as `pass_bound` are typed today.
The skill-field check (C3) cannot work until these are typed (Q6).

### A3. Unions and how a reader tells the members apart

| Verb | Members | Discriminator today |
| --- | --- | --- |
| `corpus ledger` | `LedgerSummary`, `LedgerItem`, `LedgerItems`, `LedgerCollections`, `LedgerAbsent` | `view`, a `const` in each |
| `corpus discover` | 11 `Discover*` views | `view` (#1275's Q9 prints it) |
| `review agenda` | `AgendaPayload`, `AgendaRecheckPayload` (two builders, one verb) | none today; only the recheck has `baseline`. T0 adds `view` (Q9) |
| `review digest` | `DigestPayload`, `DigestRecheckPayload` | none today; only the recheck has `baseline`. T0 adds `view` (Q9) |
| `corpus sync`, `enrich` lines | events, `start`, `result`, `refusal`, `interrupted`, `error` | `kind`, first on every line |
| any verb | its document or the refusal document | `refusal` present (#1275's D1) |

`draft dossier status` and `draft spec show` also carry `view`, but
return one type; the value selects which fields are filled.

### A4. Pre-rendered text in payloads

Fields that hold lines for a person, not data. Found by field name, then
checked against #1280's Outcome, which lists each one it kept under its
F Q11:

| Leaf | Field | Source |
| --- | --- | --- |
| `corpus ledger --collections` | `lines: list[str]` | `bib_collections.report`, shared with other output |
| `draft render` | `looks: list[str]` | the `[figure-look]` lines |
| `draft spec init` | `scaffolded: list[str]` | `_scaffold` |
| `draft spec sign` | `stamped: str \| None` | `_scaffold` |
| `figure look` | `notes: list[str]` | the `[figure-look]` note events |
| `draft registry index` | `report: str` | found by name; S10's Outcome does not list it, so P3 confirms |
| `init` | `report: list[str]` | prints no document (excluded) |

Text that **is** the object, and so is data: `draft dossier brief`'s
`blocks[].block`, `draft retrieve search`'s `text`, doctor's `message`
(#1280 split doctor's lines into `tag` and `message`).

### A5. What #1275 adds, and therefore what a schema describes

A schema describes the document `--json` prints, not the builder's
return type alone. After #1275 that document is:

| Kind | Keys, in order (#1275's B3) |
| --- | --- |
| Review aid | `notice`, `aid`, `verb`, `draft`, `command`, `version`, the findings, `notes` |
| Any other object | `verb`, `command`, `version`, the payload's keys, `notes` |
| `dossier versions` | `verb`, `command`, `version`, `dossier_versions`, `notes` |
| Refusal | `verb`, `command`, `version`, `refusal`, `notes` |
| JSON Lines line | `kind` first; `start` adds the envelope; `result` the envelope and the payload; `refusal` the refusal document |

Two collisions #1275 must settle before its P7, found here:

- **`figure look`'s payload already has `notes`** (the `[figure-look]`
  lines, A4). #1275's `enveloped()` refuses a payload that holds an
  envelope key, and B6 makes `notes` the last key of every document.
  One of the two has to be renamed when `figure look` gains `--json`;
  the payload's field is the cheaper, since nothing prints it yet.
- **`draft unit contract` has a top-level `kind`.** Harmless in a
  one-document command; #1275's F9 already forbids it in a JSON Lines
  payload.

Fourteen aid payloads already declare `notice`, `aid`, `draft`,
`command` and `version` themselves; seven non-aid payloads have a
`draft` field of their own. The generator adds only what the decorator
adds (B2).

### A6. Readers of `--json` today

| Reader | Command | Paths |
| --- | --- | --- |
| `agenda-reviser` | `review agenda`, `--baseline` | `pass_bound`, `objective_class_count`, `items[]` (`class`, `unattended`, `id`, `summary`, `detail.message`, `verbatim_id`, `severity`), `stale_spans`; recheck `not_refreshed`, `refresh_errors`, `resolved[].id`, `persisting`, `new`, `objective_delta`, `objective_new`, `objective_after` |
| `draft-reviser` | `draft dossier status` | `dossiers[0]`, and in it `corpus_available`, `recorded`, `renamed`, `missing`, `candidates`, `reconsider`, `new`, `same_pdf` |
| `style_check_hook.py` | `draft style` | `drafts[]`, `findings[]` (`count`, `line`, `rule`, `message`), `language` |
| `figure-drawer` | `figure check` | none named ("prints the same report as data") |
| The front end | `/api/status` | `project`, `version` (hand-written `Status`) |

## B. Generation

### B1. What the generator reads

`scripts/gen_schemas.py` imports the core and reads #1275's
`results.REGISTRY` (verb to builders, filled on import). For each verb:

- the payload type is each builder's return annotation, through
  `typing.get_type_hints`;
- the event union, for a JSON Lines verb, comes from the decorator:
  `@results.command("corpus sync", INVOCATION, events=SyncEvent)`. #1275
  P9 adds the argument, or T1 does if P9 has not; the census (C2) fails
  when a JSON Lines verb has none;
- the envelope types are #1275's `Envelope`, `AidEnvelope`,
  `RefusalDocument` and `Noted`, imported, never restated.

Walking `REGISTRY`, not `cli/`, keeps the generator on the core alone;
the census (C2) checks that `REGISTRY` and the help tree agree.

### B2. One document per schema

The generator composes each schema's root object in #1275's key order
(A5), so a schema's `properties` read in the order the document prints:

- `verb` is a `const` (`"const": "review agenda"`), so a document names
  its own schema and a TypeScript type for one verb never accepts
  another's document.
- A union payload becomes `anyOf` of composed members, each carrying the
  envelope; agenda's and digest's two builders likewise. After T0 every
  member of every union has a `const` `view` or `kind` (Q9), so a
  reader tells the members apart by one key.
- A JSON Lines verb's schema describes **one line**: `anyOf` the `start`
  line, each event, and the four terminal lines, each with its `kind`
  `const`. A reader validates line by line.
- The refusal document is one shared file, `assets/schemas/refusal.schema.json`,
  with `verb` a plain string. Each verb's schema describes its success
  document only; a reader tells them apart by `refusal` (#1275's D1).
- `init` and `install` print no document and get no schema.
- `/api/status` is not a command. Its route gains a `StatusPayload`
  `TypedDict` in `chitragupta/webapp/` and a schema at
  `assets/schemas/api/status.schema.json`, so the front end keeps no
  hand-written type (the issue's checklist). The census fails if a
  leaf is ever named `api` or `refusal`.

So `assets/schemas/` holds 65 verb files, `refusal.schema.json` and
`api/status.schema.json`: 67 files.

### B3. The generator: comparison

| | Standard-library walker (Q1 A) | pydantic `TypeAdapter` (Q1 B) | msgspec |
| --- | --- | --- | --- |
| New dependency | none | none in the lock (2.14.4 via FastAPI); `pydantic` joins `.pylintrc`'s `ignored-modules`, since the `lint` job does not install it | a new package |
| Runs on the 71 targets | yes; strict mode refuses the 16 with untyped regions | yes, 71 of 71 | 66 of 71 |
| `Literal` | `const` or `enum` | `const` or `enum` | not measured |
| Unions of `TypedDict`s | `anyOf` | `anyOf`, no `discriminator` | refuses |
| `NotRequired`, `total=False` | from `__required_keys__` | same | not measured |
| Inheritance | flattened, base keys first (`get_type_hints`) | flattened, base keys first | flattened, keys sorted |
| Recursion | not handled; none exists (A1); add when needed | handled (documented; not measured, none exists) | not measured |
| Bare `dict`, `Any`, `object` | refused in strict mode, so the census can ratchet them out | `{}` or an open object, silently | refuses `object` |
| Extra output | none | `title` on every property (946), docstrings as `description` (6); titles must be stripped for TypeScript (B5) | properties reordered |
| Output stability | changes only when this repository changes | can change on a pydantic upgrade in a lock refresh; the drift test (B8) then fails until regenerated | |
| Code to maintain | about 70 lines (measured prototype), held to 100% coverage and C1/C2 | about 30 lines of composition and post-processing | |

Both viable options produce the same schema after normalising (68 of
71 identical, 3 differing only in how `Any` is spelled), so the choice
is about dependency and control, not output.

### B4. Files

- **Path:** the `verb` with spaces as slashes, plus `.schema.json`
  (decision 5): `assets/schemas/corpus/ledger.schema.json`,
  `assets/schemas/draft/dossier/status.schema.json`,
  `assets/schemas/enrich.schema.json`.
- **Format:** `json.dumps(schema, indent=2, ensure_ascii=False)` plus a
  final newline; keys in the order B2 gives, `$defs` sorted by name.
  `.gitattributes`' `eol=lf` keeps the Windows leg byte-identical.
- **Header keys:** `"$schema": "https://json-schema.org/draft/2020-12/schema"`,
  `$id` (D2, Q11: `urn:chitragupta:schema:corpus/ledger`), and
  `title` naming the root type (`LedgerPayload`,
  `DossierStatusPayload`), which becomes the TypeScript type's name.
  A union root, which has no class, is named by #1280's B5 rule
  (`build_ledger` gives `LedgerPayload`).
- **`$defs` names** are the class names. Two names repeat across modules
  (`FindingEntry`, `PageEntry`) but never inside one schema; the
  generator refuses a collision inside one file rather than renaming.
- **Docstrings** of payload `TypedDict`s become `description`, which
  `json-schema-to-typescript` prints as a TSDoc comment. A docstring edit
  therefore changes a schema file; the drift test (B8) says so and
  regenerating fixes it.
- **Self-contained:** each file holds its own `$defs`; nothing is
  referenced across files, so a skill author, Ajv and the TypeScript
  generator each read one file.

### B5. TypeScript types

- **Generator:** `json-schema-to-typescript`, pinned exactly as a
  devDependency of `frontend/` (Q3), run by `frontend/scripts/gen-api.mjs`
  over `../assets/schemas/**/*.schema.json`. The output is not committed
  (Q4, B7).
- **Property titles are not emitted** (with them, 940 types; without,
  159). With the stdlib generator there are none to strip; with pydantic
  the Python side strips them.
- **One module per schema**, mirroring the path:
  `frontend/src/api/generated/corpus/ledger.ts` exports `LedgerPayload`
  and its `$defs`. Shared names (`Notice`, `Envelope`) repeat in several
  modules, which is harmless because each is imported from its verb's
  module; there is no barrel `index.ts`, since `FindingEntry` and
  `PageEntry` would collide in one.
- **Discriminated unions come for free:** `view: "summary"` and `kind:
  "progress"` are literal types, so `switch (doc.view)` narrows (seen in
  the generated `corpus ledger` module); after T0 that holds for
  agenda's and digest's `view: "report" | "recheck"` too.
- **Objects are closed** (`additionalProperties: false`, Q5), so a
  generated interface has no index signature.

### B6. Validators

- **Ajv standalone**, draft 2020-12, `esm`, `strict`, pinned exactly as a
  devDependency. The generated modules import nothing from Ajv
  (measured), so Ajv is never bundled and its licence check does not
  arise; a schema that one day uses `minLength`, `format` or
  `uniqueItems` would make the code import an Ajv runtime helper, and
  the bundle's licence check (MIT, BSD-3-Clause today) would see it.
- **One module per schema** beside its types, built, never committed:
  `generated/corpus/ledger.validate.js` and a generated
  `ledger.validate.d.ts` declaring `validate(doc: unknown): doc is
  LedgerPayload`, so `vue-tsc` needs no `allowJs`.
- **Imported by the view that needs it**, through `api/client.ts`'s one
  `fetch`: every view loads on first use (#1274), so a validator rides
  in that view's chunk. Largest measured 5.2 KB gzipped; all 71 in one
  module would add 45 KB to the 150 KB initial-JS budget (47 KB used
  today).
- **CSP:** no `eval` or `new Function` in the output (measured), so
  `script-src 'self'` holds.

### B7. Committed or built (Q4: schemas only)

| File | Size (measured) | Decided |
| --- | --- | --- |
| `assets/schemas/**` | 121 KB as pydantic emits it, less without titles | committed (decision 2) |
| TypeScript types | 25 KB, 1,296 lines | built, never committed |
| Ajv validators | 757 KB, one line per module | built, never committed |

- **One command builds both.** `frontend/scripts/gen-api.mjs` reads the
  committed schemas and writes the types and validators under
  `frontend/src/api/generated/`, deleting what it wrote before, so a
  removed schema leaves no stale module. The types for the 71 measured
  targets took 257 ms; the validators were not timed.
- **It runs before everything that reads them.** `package.json`'s
  `typecheck`, `lint`, `test`, `build` and `dev` scripts each start with
  it (`"typecheck": "node scripts/gen-api.mjs && vue-tsc --noEmit"`).
  It is chained in the script itself rather than set as an npm `pre`
  script, because npm skips `pre` scripts when `ignore-scripts` is set
  in a user's configuration, and every install here already passes
  `--ignore-scripts`. So CI's `frontend` job (typecheck, lint, test,
  build), the `e2e` job's build, `scripts/release.py`'s build and
  `scripts/check_local.sh` all generate first with no new workflow step,
  and `tests/test_check_local.py`'s pin of the step list is unchanged.
- **Gitignored:** `frontend/src/api/generated/` joins the `frontend/`
  lines of the root `.gitignore`. It is already excluded from vitest's
  coverage, ESLint and SonarQube (decision 3).
- **What a reviewer loses:** a PR no longer shows its effect on the
  TypeScript side. The schema diff in `assets/schemas/` shows the same
  change one step earlier, and `vue-tsc` fails the PR when a schema
  change breaks code that uses it (B8).

### B8. Drift

| Check | Where | Fails when |
| --- | --- | --- |
| `tests/test_schemas_current.py` | Python `test` job, both legs; `check_local.sh` runs pytest anyway | regenerating `assets/schemas/` in memory differs from the files by one byte, or a file exists that no verb produces; the message names `python scripts/gen_schemas.py` |
| Generated types against the code that uses them | CI `frontend` job's `typecheck`, which generates first (B7); the same step in `scripts/check_local.sh` | a schema change leaves `api/client.ts` or a view using a field or `view` value that the freshly generated types no longer have |
| Wheel | `tests/test_wheel_contents.py` | the wheel or sdist lacks `assets/schemas/corpus/ledger.schema.json`, `assets/schemas/refusal.schema.json`, or any of the 67 |

There is no drift check for the TypeScript types or validators: they
are rebuilt from the committed schemas on every run, so they cannot
fall out of date. What drift remains is between the core and the
schemas, which the first row catches. The `frontend` job reads only
the committed schemas, so it needs no Python, and the Python job needs
no Node (#1283).

## C. Validation

### C1. Python tests: every printed document

- **One fixture, no edits to 47 test files.** An autouse fixture in
  `tests/cli/conftest.py` wraps the one place `cli/_run.py` writes a
  JSON document or line (#1275's F5 makes it the only one) and validates
  each against its schema, chosen by the document's `verb` (or the
  refusal schema when `refusal` is present). Every existing `--json` test
  then validates, as the issue asks, by construction.
- **Every leaf is reached.** #1275's F3 census already requires a test
  per leaf that runs `--json` (`assert_same_dict`), and F6 raises every
  `Refusal` class per leaf; both go through `_run`, so the fixture sees
  at least one success document per leaf and every refusal shape.
- **Filed documents.** The aids' `.json` and `draft diff`'s `.diff.json`
  are written by the core, not `_run`. Their tests already parse the
  file; a helper `assert_matches_schema(doc)` is called there (T2
  counts the sites).
- **The validator** is `jsonschema`'s `Draft202012Validator` (Q2). Not
  pydantic: it drops undeclared keys and coerces `"1"` to `1` (measured),
  so it would pass documents the schema rejects.

### C2. The census

`tests/cli/test_schema_census.py`, beside #1275's F1:

- every `REGISTRY` verb outside `init` and `install` has exactly one file
  at its path; every file is a verb's, `refusal` or under `api/`;
- every builder's return type is fully typed: the generator's strict
  mode runs, with an exemption set that holds the 13 leaves of A2 at T1
  and shrinks to empty by T4 (`NOT_YET_TYPED`, like #1280's
  `NOT_YET_SPLIT`), and a test that fails on a stale entry;
- every member of a union carries a `const` discriminator, `view` for
  a document and `kind` for a JSON Lines line (Q9); T0 lands first, so
  agenda and digest need no exemption;
- a JSON Lines verb declares its events (B1);
- #1275's left-over half: each payload's `verb` names a schema file.

### C3. Skills name only real fields

`tests/test_payload_fields_skills.py` (the name #1274's layout gives):

- a table of `(reader, verb, path)` rows, A6's paths written as JSON
  paths (`items[].unattended`, `dossiers[0].corpus_available`), for
  `agenda-reviser`, `draft-reviser`, `review-digest` if its text names a
  field, and `style_check_hook.py`;
- each path must resolve through the schema's `properties`, `items`,
  `$ref` and `anyOf` (in at least one member of a union);
- a scan of every skill directory and hook for `--json` invocations
  fails when one has no row, so a new reliance cannot go unlisted. The
  scan reads `.claude/skills/` and `.claude/hooks/`; whether the
  `.agents/` and `.opencode/` copies need rows of their own is settled
  in T5.

Measured today: 22 of 36 such paths are in untyped regions, so the test
lands after the typing PRs (E1).

### C4. The front end

- `api/client.ts` gains `getPayload<T>(path, validate)`: one `fetch`,
  then `validate(json)`; a failure is a `Refusal("shape")` naming the
  first Ajv error's path, never a silent cast. The hand-written `Status`
  goes; `getStatus()` uses the generated type and validator.
- vitest covers the client's valid and invalid branches at 100% with
  fixture documents; the generated modules are excluded (decision 3).
- An error body from `/api/` is validated against the refusal schema.

### C5. Never at runtime in the CLI (Q10)

The CLI does not validate its own output: the core is standard library
only, and the tests already prove every leaf's document (C1). The
webapp does not use FastAPI's `response_model` for the same reason C1
rejects pydantic: it would strip an undeclared field instead of failing.
The route tests of #1269 validate each route's body with the C1 helper.

## D. Versioning

### D1. How a schema diff maps to decision 4

A reader of a document is the only party; nothing writes these
documents back. So a change is breaking when a document valid under the
new schema can surprise a reader of the old one:

| Change | Class |
| --- | --- |
| A property removed or renamed | MAJOR |
| A property's type changed, widened (`str` to `str \| None`) or moved under another key | MAJOR |
| A required property made optional | MAJOR |
| A property added, required or optional | PATCH (owner, 2026-11-30) |
| A type narrowed (`str \| None` to `str`, `str` to a `Literal`) | MINOR |
| A `Literal` value or union member added (a new `view`, status, event `kind`) | PATCH (Q8) |
| A docstring (`description`) or `$defs` name changed | PATCH |
| A pre-rendered text field's wording | not a schema change (Q7) |
| A new verb's file | MINOR |

The class is of the schema change alone. A PR's version bump is the
highest class among all its changes, so a new `view` that arrives with
a new option is still MINOR by DEVELOPER-AGENTS.md's general rule for
new functionality, though its schema change is PATCH (decided by the
owner below). `docs/CLI.md` tells readers to ignore a `view`, status or
event `kind` they do not know, since one can now appear in any version.

Nothing is released between #1276's first and last PR (decision 8), so
the baseline for the first release is #1275's released output; schema
files that only become more precise inside this issue (T3, T4) are not
breaking, and T0's added `view` is an added property, PATCH (D1).

### D2. `$id`

Decided (Q11): `$id` is a stable, versionless URN per verb, the
`verb` with spaces as slashes, `urn:chitragupta:schema:corpus/ledger`,
and carries no version; `$schema` names draft 2020-12. A
document's `version` field says which release produced it; the schema
for that release is in that release's wheel. A version inside `$id`
would rewrite every file in every PR, since every PR bumps the version.

### D3. Reported in the PR, not tested (Q12)

No test enforces D1. A PR that changes a file under `assets/schemas/`
says in its description, under a "Schema changes" line, each changed
file and its D1 class, and the bump follows the highest class. The
owner checks it at review, as with every other bump. T1 adds the rule
to DEVELOPER-AGENTS.md's "Shipping a code change" and D1's table to
`docs/CLI.md`, so every later PR of this issue reports that way.

`scripts/schema_diff.py` is dropped, not kept as a print-only helper.
The PR's own diff of `assets/schemas/` already shows each change with
its context, and D1 is a short table to read it against; a script that
fails nothing would still sit under the 100% coverage bar of
`scripts/` with tests of its own, and would need the last release tag
fetched into a job that has none. Dropping it is the smaller change.

## E. The PR sequence

### E1. The slices

Starts after #1275's P9. Each PR is green alone at 100% line and branch
coverage on Linux and Windows and runs the shipping cycle's review and
docs sweep. Version numbers assume #1280 releases 7.4.0 and #1275
7.5.0.

| PR | Scope | Tests | Docs | Files, roughly | Bump |
| --- | --- | --- | --- | --- | --- |
| T0 `view` on agenda and digest **(output-changing)** | `view: Literal["report"]` on `AgendaPayload` and `DigestPayload`, `Literal["recheck"]` on the two recheck payloads (Q9), the first of the payload's own keys after the envelope, as in `ledger`'s members; every printed and filed agenda and digest document gains it; the 4 sample `*.agenda.json` under `docs/examples/sample-project/content/review/` re-run, never hand-edited | the agenda and digest CLI and core tests assert `view` in both shapes; a filed report without `view` still reads as a `--baseline` (`read_baseline` checks `aid` and `items` only) | `docs/AGENDA.md`'s field table gains `view`; `docs/VERBATIM-DIGEST.md`'s "The repair loop and `--baseline`" names it, and `docs/CLI.md` wherever it lists either aid's keys | 12 | PATCH (an added property is PATCH, D1) |
| T1 generator and schemas | `scripts/gen_schemas.py` (Q1), composition (B2), `events=` if P9 lacks it, `StatusPayload`, the 67 files | `test_schemas_current.py`, `test_schema_census.py` with `NOT_YET_TYPED` of 13, generator unit tests at 100%, `test_wheel_contents.py` | `docs/CLI.md`: a "Schemas" section (where, what one describes, how to read one) and "What counts as a breaking change" (D1, D2, ignore unknown values); `DEVELOPER-AGENTS.md`'s "Regenerate, never hand-edit" gains `assets/schemas/` and the command, and "Shipping a code change" the PR's "Schema changes" line (D3); `docs/PACKAGING.md` lists it in the wheel | 85 (67 generated) | PATCH |
| T2 every document validated | the C1 fixture and helper; `jsonschema` in the `dev` extra (Q2) | the fixture's own tests; the 14 filed-document call sites | `docs/CLI.md` one paragraph | 20 | PATCH |
| T3 type the review aids and draft regions | A2's rows except `discover`: 28 sites in 12 leaves become `TypedDict`s; the A4 fields marked (Q7); `figure look`'s `notes` if #1275 left it | `NOT_YET_TYPED` shrinks to `discover`; #1280's C harness shows no output byte changes | none | 35 | PATCH |
| T4 type discover | 18 sites (Q6) | `NOT_YET_TYPED` empty and the set removed | `docs/TOPIC-DISCOVERY.md` if it lists the fields | 15 | PATCH |
| T5 skill fields | C3 | `test_payload_fields_skills.py` | `docs/SKILL-STRUCTURE.md`: a skill that reads `--json` adds a row | 5 | PATCH |
| T6 front end, close, release | `json-schema-to-typescript`, `ajv` devDependencies (Q3), `scripts/gen-api.mjs` chained into `typecheck`, `lint`, `test`, `build` and `dev` (B7), `src/api/generated/` gitignored (Q4), `client.ts` (C4), `Status` removed | vitest for the client; no new CI or `check_local.sh` step (B7) | `THIRD-PARTY-NOTICES.md` "Development-only npm tools" (adds `argparse` PSF-2.0 and the two tools), `frontend/` notes in `DEVELOPER-AGENTS.md` (the generated directory is built, never committed); this plan's Outcome | 15 (none generated) | **MINOR** |

### E2. Why this order

- **The one output change first** (T0): every schema is then generated
  from the final output, and the census's discriminator rule (C2) holds
  from T1 with no exemption. T0 is labelled output-changing, in its
  title as #1329 and #1331 were, so the release notes name it.
- **Schemas next** (T1): every later PR is checked against them.
- **Validation before typing** (T2 before T3): typing a region then
  proves itself against every real document the suite already prints,
  instead of a fixture written for the purpose.
- **Typing before the skill check** (T3, T4 before T5): 22 of 36 skill
  paths are inside untyped regions today.
- **Discover alone** (T4): 18 sites, one module, no reader; Q6 keeps it
  in this issue, and a PR of its own keeps it from holding up the rest.
- **Front end after the schemas settle** (T6): no generated file is
  committed (Q4), but `client.ts` and its fixtures would otherwise be
  rewritten as each typing PR turns an `unknown` into a type.
- **Close with the front end** (T6): with no committed types and no
  diff script, nothing is left for a separate closing PR, so T6 carries
  the Outcome and the MINOR.

T5 may follow T6 instead; whichever merges last carries the MINOR and
the Outcome.

### E3. How each PR proves nothing else changed

Reused from #1280 (`plans/1280-core-split.md`, section C) and #1275's
G3: the parser dump, the invocation set, the sample runs and the suite
trace give byte-identical stdout, stderr and exit codes between base and
head for every PR. T1 to T6 change no printed byte, so the JSON field
comparison of #1275's G3 must report nothing added, removed or changed
for them. T0 is the one exception: its comparison must report exactly
one added key, `view`, in every `review agenda` and `review digest`
document, printed or filed, and nothing else.

### E4. The MINOR bump and the release

Seven PRs, T0 to T6. T6 carries the bump (decision 8), 7.6.0 if
nothing else is released first; T0 to T5 are PATCH. The release follows
DEVELOPER-AGENTS.md's "Shipping a code change", steps 7 to 10, and the
notes cover every PATCH since #1275's release: `view` on agenda and
digest (the one output change), the schemas and where they ship, that
every document is checked against them, the breaking-change rule and
how a PR reports its class, and the front end's generated types.

## F. Risks and open questions

Each with options, a recommendation and its evidence.

**Q1. Which generator writes the JSON Schema?** Option A: a
standard-library walker in `scripts/gen_schemas.py` (about 70 lines,
under 100% coverage), strict about untyped regions. Option B: pydantic's
`TypeAdapter(...).json_schema()` as the issue proposes, dev-only, plus
post-processing (titles) and a `.pylintrc` entry. Recommended A: the
output then changes only when this repository does, and strict mode is
the census C2 needs. Evidence: A's prototype equals pydantic's output
on 68 of 71 targets and differs on 3 only in how `Any` is spelled;
pydantic emits 946 titles that inflate the TypeScript to 940 types;
msgspec fails on 5 of 71.
**Decided (owner, 2026-11-30):** Option A, the standard-library
walker in `scripts/gen_schemas.py`, as recommended.

**Q2. Which library validates documents in Python tests?** Option A:
`jsonschema`, declared in the `dev` extra (4.26.0 is already in
`uv.lock` through `chromadb` and `docling-core`, so no new package).
Option B: pydantic's `TypeAdapter.validate_python`. Option C: a
hand-written validator for the subset B3 emits. Recommended A.
Evidence: pydantic drops an undeclared key and coerces `"1"` to `1`
(run); C is a second piece of code to keep at 100% for a solved
problem.
**Decided (owner, 2026-11-30):** Option A, `jsonschema` in the `dev`
extra, as recommended.

**Q3. Which tool generates the TypeScript types?** Option A:
`json-schema-to-typescript` 16.0.0 as a pinned devDependency (13
packages; `argparse` is PSF-2.0, recorded as a development-only tool).
Option B: emit TypeScript from the Python generator; no npm dependency,
but about 60 more lines of Python and the TypeScript drift check moves
to the Python job. Recommended A. Evidence: A's output passes `tsc`
strict on all 71 files and is deterministic (run); B puts a Python step
in front of the front end's type check, crossing the seam of
decision 2 in the other direction.
**Decided (owner, 2026-11-30):** Option A,
`json-schema-to-typescript` 16.0.0 as a pinned devDependency, as
recommended.

**Q4. Which generated files are committed?** Option A: schemas and
TypeScript types committed; Ajv validators built before `typecheck`,
`test` and `build`, gitignored. Option B: all three committed. Option
C: only the schemas committed; types and validators built. Recommended A.
Evidence: types are 25 KB in 1,296 lines and show a payload change's
effect in the PR; validators are 757 KB in 71 single-line modules
(run), unreviewable, and a pure function of the committed schemas;
and #1283 rejected committing a bundle for the same reason.
**Decided (owner, 2026-11-30):** Option C, schemas only. TypeScript
types and Ajv validators are both generated, not committed. This
differs from the recommendation; B5, B6, B7, B8 and T6 follow it.

**Q5. Are payload objects closed?** Option A: `additionalProperties:
false` on every object that came from a `TypedDict`. Option B: open, as
both generators emit by default. Recommended A: a builder that adds a
key without declaring it fails a test, which is what keeps the
`TypedDict` the one source of truth. Cost: a reader validating with an
older release's schema rejects a newer document's added field; the
documents and schemas ship together in one wheel. Evidence: closing
every object changed no verdict on today's documents (run); closed
validators are 53.5 KB gzipped against 45 KB.
**Decided (owner, 2026-11-30):** closed objects,
`additionalProperties: false` on every `TypedDict` object, as
recommended.

**Q6. How much of the untyped payload is typed in #1276?** Option A:
all 46 sites in 13 leaves (T3 and T4), and the census allows none
afterwards. Option B: all but `corpus discover`'s 18, which stay
exempt and listed until a webapp view or #1277 needs them. Recommended
A, so the rule "no untyped region" has no standing exception and no
generated type is `unknown`. Evidence: A2; `discover` has no skill or
webapp reader today (#1275's A1, web column), and its rows come from
the topic graph artefact, so B saves one PR.
**Decided (owner, 2026-11-30):** type all 46 untyped sites, including
`discover`'s 18; afterwards the census allows no untyped region. As
recommended.

**Q7. How are pre-rendered text fields typed?** Option A: a marker in
the core, `Annotated[str, PRE_RENDERED]` from `typing` (no dependency),
which the generator turns into a `description` ("lines for a person;
wording may change in any release"), and a list in `docs/CLI.md`;
wording changes are not breaking. Option B: replace each with
structured fields now. Option C: plain `str`, unmarked. Recommended A.
Evidence: six fields (A4); #1280's F Q11 already allows them where the
text is the object; B rewrites shared producers such as
`bib_collections.report` for no reader that needs the data.
**Decided (owner, 2026-11-30):** the `Annotated[str, PRE_RENDERED]`
marker, as recommended.

**Q8. Is adding a value to a `Literal` or a member to a union MAJOR?**
Option A: MINOR; `docs/CLI.md` tells readers to ignore unknown values,
unknown `view`s and unknown event `kind`s. Option B: MAJOR, reading
decision 4's "changing its type" literally. Recommended A. Evidence: 36
`Literal` sites (A1); #1275 itself adds a `progress` kind and a `view`
on discover, and B would make each such addition a major release.
**Decided (owner, 2026-11-30):** adding a `Literal` value or a union
member is a fix (PATCH) version change, not MAJOR and not MINOR. This
differs from the recommendation (MINOR); D1 follows it.

**Q9. How does a reader tell agenda's and digest's two shapes apart?**
Option A: no new field; the schema's `anyOf` holds both, and a reader
tests for `baseline`, which only the recheck has. Option B: add `view`
(`report`, `recheck`) to both, as `ledger` and `discover` have; an
added field in every filed aid report. Recommended A, since no output
changes and `aid` already names the aid. Evidence: A3; the recheck has
10 keys the report lacks and the report 6 the recheck lacks (run).
**Decided (owner, 2026-11-30):** Option B, add `view` (`report` /
`recheck`) to agenda's and digest's documents, as `ledger` and
`discover` have; every filed aid report of those two gains the field.
This differs from the recommendation; T0 does it, and A3, B2, B5, C2
and E3 follow it.

**Q10. Does anything validate at runtime?** Option A: no; the CLI never
validates, the webapp sets no `response_model`, and tests validate every
document (C1) and route (#1269). Option B: routes declare
`response_model` from the `TypedDict`. Option C: the CLI validates under
an environment variable, for debugging. Recommended A. Evidence: the
core is standard library only; pydantic's validation strips an
undeclared field and coerces types (run), so B hides the drift C1
catches; there is no development mode to restrict it to (#1283: no
development server, `debug=False`).
**Decided (owner, 2026-11-30):** no runtime validation; tests only.
As recommended.

**Q11. What identifies a schema, and does it carry a version?** Option
A: a versionless URN `$id` per verb and `$schema` 2020-12; the
document's `version` field and the wheel say which release. Option B: a
`$id` with the chitragupta version. Option C: no `$id`. Recommended A.
Evidence: every PR bumps the version, so B rewrites all 67 files in
every PR; C leaves a skill author or reviewer with no name to cite.
**Decided (owner, 2026-11-30):** the versionless URN `$id`
(`urn:chitragupta:schema:<verb path with slashes>`, e.g.
`urn:chitragupta:schema:corpus/topics`) plus `$schema` 2020-12; the
release is the document's `version` field. As recommended.

**Q12. Is decision 4 enforced by a test?** Option A:
`scripts/schema_diff.py` against the last release tag fails when a
MAJOR-class change ships without a MAJOR version (D3). Option B: report
the classification in the PR and leave the bump to review. Recommended
A: it is the one thing the issue says nothing detects today, and
comparing against the release, not the PR base, keeps in-issue PATCH
PRs free to change unreleased schemas. Evidence: D1; the issue's
"Nothing detects one".
**Decided (owner, 2026-11-30):** Option B, report the classification
in the PR only; no test enforces the breaking-change rule. This differs
from the recommendation; D3 follows it, and `scripts/schema_diff.py` is
dropped.

Follow-ups to the answers, **decided (owner, 2026-11-30):**

- **An added property is PATCH too.** Every purely additive schema
  change (a property, a `Literal` value, a union member) is PATCH; only
  a removal, a rename, a retype, a widening, a move or a required
  property made optional is MAJOR (D1's table).
- **The highest class wins.** Q8 classes the schema change alone; a
  PR's bump is the highest class of all its changes, so a new
  `discover` view behind a new option is MINOR as new functionality.
- **The Q12 rule is written in DEVELOPER-AGENTS.md.** T1 adds the
  sentence to "Shipping a code change": a PR that changes
  `assets/schemas/` lists each changed file and its D1 class under a
  "Schema changes" line in its description; `docs/CLI.md` holds the D1
  table.

Defaults settled here, not put to the owner:

- Schema files describe what `--json` prints, envelope included (B2);
  JSON Lines verbs describe one line; refusal and `/api/status` have
  their own files; `init` and `install` have none.
- The generator reads `results.REGISTRY` and an `events=` argument
  (B1), not `cli/`.
- TypeScript: one module per schema, no barrel; validators lazy, per
  view (B5, B6).
- Python validation through one autouse fixture at `cli/_run.py`'s
  printer, not by editing 47 test files (C1).
- `assets/webapp/payload.js` and its case files stay (decision 10); the
  issue's "replaces `payloadProblems`" waits for #1277.

Risks with no question attached:

- **Docstring edits** change `description`, so the drift test fails on
  a comment-only change in a payload module. Cheap to fix; the message
  names the command.
- **#1275's `notes` against `figure look`'s `notes`** (A5) must be
  settled in #1275's P7, or T3 renames the payload field.
- **Typing a region can find a real inconsistency** (two code paths
  building one list with different keys). The typing PR then adds
  `NotRequired` keys, never changes output, and lists each case.
- **Volume:** T1 commits 67 generated schema files; reviewers read the
  generator and a sample, and the drift test vouches for the rest. T6
  commits none (Q4).
- **A breaking change can ship unnoticed** (Q12). Nothing fails when a
  PR misreads its schema diff; the "Schema changes" line (D3) and the
  owner's review are the only guard.
- **The generated front-end modules are absent from a fresh checkout**
  (Q4). Anything that reads `src/api/generated/` without going through
  the chained npm scripts (an editor's TypeScript server, a bare `npx
  vue-tsc`) sees unresolved imports until `node scripts/gen-api.mjs` has
  run once; the `frontend/` notes in DEVELOPER-AGENTS.md say so (T6).
  The SonarQube job runs no npm script, so it scans `client.ts` with its
  imports unresolved; inferred, not run, that this only lowers what its
  TypeScript analysis can check, and T6 confirms on its first scan.
- **T0 changes filed reports** (Q9). Agenda and digest reports filed
  before T0 lack `view`; they still read as `--baseline`
  (`read_baseline` checks `aid` and `items`), but a reader that switches
  on `view` must treat a missing one as a report from before 7.6.0.
- **Node 26 and TypeScript 6.0** pins (#1283) bound the tool versions;
  `json-schema-to-typescript` 16.0.0 (2026-08-28) and Ajv 8.20.0
  (2026-04-24) were tried with them.

### Statements in the issue made stale

1. "`assets/schemas/<group>/<verb>.schema.json`": one directory per word
   (decision 5).
2. "`chitragupta/discover/_page.py`", "`chitragupta/review/__init__.py`":
   both under `chitragupta/core/` since #1281.
3. "FastAPI validates each route's response against the same `TypedDict`"
   in development mode: there is no development mode (#1283), and
   pydantic's response validation strips and coerces (Q10).
4. "Every command covered by #1275 declares its payload as a
   `TypedDict`": true on `main` already for all 67 builders (#1280); the
   open part is the 46 untyped sites (A2).
5. "replacing hand checks like `payloadProblems`": deferred with the
   topic-graph app (decision 10).
6. #1280's E, "the event union is the `on_event` parameter's
   annotation": the parameter is `OnEvent`; B1's `events=` replaces it.

## Outcome

### T0, view on agenda and digest (7.6.1)

Landed in seven commits: this plan, the code with its tests, the docs,
the sample agendas re-run, the bump, a test tightened, and this
outcome. `review agenda` and `review digest` documents gain one key,
`view`, right after `version`: `report` on the worklist or report,
printed and filed, and `recheck` on a `--baseline` comparison. The
filed `.json` is always a `report`, since a `--baseline` run files the
regenerated report. Refusal documents, text output, stderr, exit codes
and every other command are unchanged.

| Document | Before | After |
| --- | --- | --- |
| `review agenda` printed and filed | `... "version", "sources", ...` | `... "version", "view": "report", "sources", ...` |
| `review agenda --baseline` printed | `... "version", "baseline", ...` | `... "version", "view": "recheck", "baseline", ...` |
| `review digest` printed and filed | `... "version", "unsupported_fraction", ...` | `... "version", "view": "report", "unsupported_fraction", ...` |
| `review digest --baseline` printed | `... "version", "baseline", ...` | `... "version", "view": "recheck", "baseline", ...` |

Differences from the plan:

- **`view` is declared on the four `*Report` classes**
  (`AgendaReport`, `AgendaRecheckReport`, `DigestReport`,
  `DigestRecheckReport`), not on the `*Payload` classes the PR table
  names. The filed `.json` is the report, and each payload inherits
  from its report, so declaring it there puts it first among the
  payload's own keys in both, in the order T1's generator reads.
- **The sample agendas moved by more than `view`.** The four committed
  `*.agenda.json` were filed by 6.166.1, before #1275, and #1275's Q3
  regeneration PR has not landed. Re-running `review agenda` on the
  synced sample project also gives them `verb`, the `--json` command,
  `version` 7.6.1 and `notes`, and the survey's agenda one surfaced
  `prose` item (`proselint.Very`) and two `also_flagged` links; one
  staleness-tutorial message now names
  `docs/writing-standards/page.md`. Their `.md` siblings were refiled
  by the same run and are committed with them, and `docs/AGENDA.md`'s
  quoted agenda moved to the new run. The other 28 sample aid reports
  are still 6.166.1's. The same run at the base and at the head differs
  only by `view`.
- **The risk line on filed reports** says "a report from before
  7.6.0"; the first release with `view` is 7.6.1.

Proof, base `af90cf942` (7.6.0) against the head:

- **Suite**: base 12676 passed, 9 skipped; head 12679 passed, 9 skipped,
  405 slow tests included, 100% line and branch; `-m "not slow"` with
  `coveragerc-windows.toml` 12274 passed (base 12271), 100%. No test ID
  removed; three added (the agenda's and the digest's view-less
  baseline tests and the digest's view-less `load_baseline` test).
- **Field comparison**: #1280's J sample run (297 runs, 177 of them
  `--json`, refusals included) by both launch forms, base and head,
  compared after masking the version, the run directory, timings,
  timestamps and the overlap index's per-run corpus key: every stdout,
  stderr, exit code and written file identical except 12 printed and 11
  filed agenda and digest documents per form, each the base document
  plus `view` after `version` (`recheck` on the two comparisons, a
  `report` on every other) and nothing else, and one merged-stream run
  differing by the one `"view": "report",` line. The parser dump (149
  paths) is identical, and so are the 1,558 runs of the help harness
  (every `--help` and refusal, by both forms), but for its 16 `review
  agenda --json` runs, each one `"view": "report",` line longer.
- **Old baselines**: an agenda and a digest report filed by 7.6.0 (no
  `view`) recheck under the head with exit 0: 28 agenda items
  persisting, none resolved or new; 6 digest items persisting.

For T1:

- The four shapes now carry a `const` `view`, so the census's
  discriminator rule (C2) needs no exemption for agenda or digest.
- A schema generated from the committed sample reports would not match
  them: 28 of the 32 still lack `verb` and `notes`. Validate printed
  documents and freshly filed ones (T2), never the committed samples,
  until a PR regenerates them.
- The field comparison is `scratchpad/t0/smoke/cmp_t0.py` over
  `sample_t0.py` (J's run unchanged); T1 to T6 can reuse it with the
  `view` allowance removed, so it must report no difference at all.

### T4, type discover (7.6.2)

Branch `wa-1276-t4`, run before T1 and T2 (in parallel with T0), version
7.6.2.

- **Site count as measured: 18**, as A2 says. They are the 17 fields A2
  lists, plus `DiscoverPaper.topics`, which A2's list gives only once as
  `topics[]` although `DiscoverList.topics` and `DiscoverPaper.topics` are
  both `list[dict]`. `DiscoverClusters.overlap` and `.semantic` were
  declared `list` but the builder puts a dict there
  (`{"mcl-<n>": [label, ...]}`). Their declaration was wrong, not just
  imprecise. They are now `dict[str, list[str]]`. No output changed.
- **19 new `TypedDict`s in `core/corpus/discover/_payload.py`** (226
  lines): `TopicSummary`, `ScoredTopic`, `TopicMember`, `OverlapLink`,
  `SemanticLink`, `LinkedTopics`, `FamilyBrokerage`, `Brokerage`,
  `SearchHit`, `TopicGroup`, `RingTopic` (`via` is `NotRequired`, ring 1
  only), `HopRing`, `ClusterPair`, `PathHop`, `SharedPair`, `BridgePaper`,
  `OverlapEdge`, `SemanticEdge`, `MutualEdges`. No `$defs` name repeats
  inside the discover union. Builders are unchanged; their return
  annotations stay `dict` (A2 counts payload sites only).
- **Literal choices:** `TopicSummary.provenance` is `Literal["seed",
  "emergent"]`, the only values `topic_converge` writes. Values derived
  from `--family` (`RingTopic.via`, `PathHop.family`) stay `str`, because
  the core does not validate `family` (only argparse's `choices` does),
  and `DiscoverPath.family` and `DiscoverHops.families` were already
  `str`. `SearchHit.title` is `str | None`, as in `draft retrieve`'s
  payload, since the ledger's `title` column is nullable.
- **No pre-rendered field in discover** (A4 lists none). The `entry`
  fields are IEEE entries and count as text that is the object, like
  `retrieve`'s `text`. So T4 does not define `PRE_RENDERED`; T3 does.
- **Untouched and still untyped:** `DiscoverShown.payload: dict` in
  `_views.py`. It is the `discover_shown` event, not a payload, and A2
  does not count it. Typing it as `DiscoverPayload` would need an import
  cycle broken.
- **What T1 should absorb:** `tests/cli/_typed.py` holds a stdlib walker
  (`untyped_regions`) and a document checker (`mismatches`, plus
  `keys_seen`/`keys_declared`). `tests/cli/corpus/test_discover_payload_types.py`
  uses them:
  - discover's union has no untyped region (a local stand-in for C2's
    strict mode, so discover needs no `NOT_YET_TYPED` entry);
  - each of the 11 views' documents from the existing fixtures
    (`a_view`), plus 9 optional shapes, conforms, both as built and as
    printed;
  - every declared key, recursively, appears in some document.

  T1's census can replace the first test. T2's `jsonschema` fixture can
  replace the second and third, or keep the key-coverage check, which a
  schema validator does not do. T1 or T2, whichever lands second, can
  delete `_typed.py`. `NOT_YET_TYPED` was not created here; when T1
  lands, it should be created without `corpus discover`.
- **Proof.**
  - **Full suite:** base 12676 passed, 9 skipped; head 12729 passed, 9
    skipped (+53, all in the new module; 0 IDs removed); 100.00% line
    and branch.
  - **`-m "not slow"` with `coveragerc-windows.toml`:** base 12271, head
    12324 passed, 100.00%.
  - **`corpus discover` smoke:** S5's run on a fresh copy of
    `docs/examples/sample-project`, 97 commands plus 8 extra, by both
    launch forms, from the checkout and from the built wheel. Stdout,
    stderr and exit codes are byte-identical between base and head after
    normalising the version and the scratch run directory's name (291 + 24
    files per root and form, 0 differ). Written files: 44, 0 head-only
    differences (`retrieval_index.json` differs between two base runs
    too).
  - **Real `--json` documents:** all 88 printed success documents (every
    view) conform to `DiscoverPayload`.
  - **Parser dump and help output:** the parser dump (149 records) is
    identical, and so are 1558 help and usage invocations, from the
    checkout and from the wheel (stdout, stderr and exit code). Both were
    compared after normalising the version and the root path.
  - **Lint:** `check_local.sh` rc 0, and `uv lock --check` passed.

### T1, generator and schemas (7.6.3)

Landed in seven commits: what the core declares for the generator, the
generator with its tests, the 67 generated files with the drift test,
the census and the wheel check, the docs, the bump, a markdownlint fix,
and this outcome. `python -m scripts.gen_schemas` imports every core
module, which fills `results.REGISTRY`, and writes one file per verb,
`refusal.schema.json` and `api/status.schema.json`: 67 files, 145 KB.
No printed byte changes.

Differences from the plan:

- **The command is `python -m scripts.gen_schemas`**, not `python
  scripts/gen_schemas.py`: CI installs the project with
  `--no-install-project`, and `scripts/` puts no checkout on
  `sys.path`, so only the module form imports this checkout's core.
- **`events=` is new** (P9 had not added it): `results.command(...,
  events=SyncEvent)`, recorded in `results.EVENTS`. The argument shadows
  the `events` module inside `command`, so the collecting sink moved
  into `_collecting_sink`.
- **A JSON Lines file** is an `anyOf` of `StartLine` (the envelope),
  each event, `ResultLine` (the payload), `RefusalLine` (the refusal
  document), `Interrupted` (the event's own type, which the terminal
  line shares) and `ErrorLine`, a new `TypedDict` in `results.py`
  that `cli/_run.py` now builds its error line from. The first three
  are composed by the generator with `kind` first; the root is
  `SyncLine` or `EnrichLine`.
- **Keys `--json` does not print** are left out of the schema: the
  generator reads `NOT_YET_PRINTED` from each builder's module, keeping
  only keys that builder's type declares. `draft diff` printed its
  filed report without `redline`, which no constant named; its module
  gains `NOT_YET_PRINTED = ("redline",)`. The census checks that every
  listed key is declared by a builder of its module; nothing yet checks
  that `cli/` hides exactly those keys per verb, which T2's fixture
  will.
- **An untyped region is `{}`**, any value, whatever its annotation:
  `corpus discover`'s `overlap` and `semantic` are annotated `list` and
  print an object, so `{"type": "array"}` would have rejected real
  documents. T4 should type them as what they print.
- **Root titles.** `review agenda` and `review digest`, whose B5 name is
  their report member's own class, are titled `AgendaDocument` and
  `DigestDocument`; `corpus ledger` and `corpus discover` keep
  `LedgerPayload` and `DiscoverPayload`. Each `$defs` entry carries its
  class name as `title`.
- **`PRE_RENDERED`** is in `results.py` and the generator turns
  `Annotated[str, PRE_RENDERED]` into the `description`; no field is
  marked yet (T3, as the PR table says).
- **`StatusPayload`** is in `chitragupta/webapp/_status.py`, which
  imports no FastAPI, so the generator and the lint job's pylint read it
  without the `webapp` extra. The route is registered with
  `response_model=None` (Q10); its body is unchanged.
- **Property order** matches the printed key order on every document
  checked but the four printed with `sort_keys` (`spec align`, `unit
  status`, `tldr show` seen; `unit contract` the fourth).
- **Docs**: `docs/CLI.md` gains "Schemas" and "What counts as a
  breaking change" (D1, without its Q8 reference); DEVELOPER-AGENTS.md
  the "Schema changes" sentence in step 2 of the shipping cycle and
  `assets/schemas/` under "Regenerate, never hand-edit"; DEVELOPER.md's
  tree and `docs/PACKAGING.md` list the files.

`NOT_YET_TYPED` holds the 13 leaves of A2: `corpus discover`, `draft
dossier status`, `draft figures`, `draft registry excerpt`, `draft spec
align`, `draft spec seed`, `draft style`, `enrich`, `review agenda`,
`review digest`, `review figure`, `review verbatim recheck`, `review
verbatim scan`. A test fails when an entry generates in strict mode.

Proof, base 4e5875a75 (7.6.1) against the head:

- **Suite**: base 12,679 passed and 9 skipped, head 12,751 and 9, slow
  tests included, 100% line and branch on both; `-m "not slow"` with
  `coveragerc-windows.toml` 12,274 and 12,346, 100%. Test IDs 12,688
  to 12,760: none removed, 72 added (57 generator, 8 census, 2 drift,
  2 wheel, 2 webapp, 1 decorator).
- **Determinism**: two runs into empty directories are identical to
  each other and to the committed files.
- **No output change**: T0's field comparison with its `view` allowance
  removed (`cmp_t1.py`), #1280's J sample run, 297 runs by each launch
  form: every stdout, stderr and exit code identical, and every written
  file but one, a `draft diff --format pdf` run's LuaLaTeX `.log` whose
  only line of difference is `44 fonts using N bytes`, which the head
  rewrote and the base did not. The parser dump (149 paths) is
  identical once the two checkouts' directory names are masked.
- **Validation** (`jsonschema` 4.26.0, draft 2020-12): every printed
  document of the head's sample run (176 documents and 166 refusals
  over both forms) and 23 more from a synced copy of the sample project
  (`doctor`, `corpus ledger` in five views, `draft gate` and 13 others)
  validate, 39 verbs and the refusal in all; so do the 508 lines of
  P9's 64 JSON Lines streams (every `kind` of both verbs) and 23 lines
  of fresh head runs.
- **Wheel**: `uv build --wheel` holds all 67 under `assets/schemas/`.

For T2 and T3:

- **Filed aid reports do not match the printed schemas**: the filed
  `.json` lacks `written` (and the agenda's `accepted_now`), and
  `draft diff`'s `.diff.json` is the printed document.
  `assert_matches_schema` on a filed aid needs those keys dropped from
  the required set, or a schema of its own; the plan's C1 assumed one
  schema.
- The C1 fixture closes the one hole the census leaves: it sees the
  document `_run` printed, so a hidden key the generator kept or
  dropped wrongly fails there.
- A docstring on a payload with hidden keys can describe them
  (`DossierStatusPayload`'s mentions `view`); T3 may want to trim it
  when typing the region.
- After T4 merges, `corpus discover` leaves `NOT_YET_TYPED` and its
  schema must be regenerated in the rebase.

### T3, type the aids and draft regions (7.6.4)

Landed in nine commits: the six draft commands, `enrich`, the five
review aids, the pre-rendered marks, `docs/CLI.md`'s sentence, the
bump, the verbatim buckets read off their literal, the baseline item
types, and this outcome. Every region A2 lists outside `discover` is a
`TypedDict`, a `Literal` or a union of them; with T4's `discover`
typed, every verb generates in strict mode, so the census's
`NOT_YET_TYPED` and its stale-entry test are gone and
`test_every_verb_is_fully_typed` requires it. No printed byte changes.

Rebased from T1's old tip (dfb5ec6b4) onto main after T4 (#1359) and
T1 (#1360). The conflicts were all in `tests/cli/test_schema_census.py`
(each typing commit removed entries from a set T4 had also shrunk);
the review aids' commit, which empties it, removes the set and the
stale-entry test as the PR table's T4 row says. `docs/CLI.md` now says
every field is typed. All 67 schemas regenerated, unchanged by the
rebase.

Measured sites: 28 field sites in the 12 leaves, as A2 counts them
(`enrich` once for `StageOutcome.detail`, which `StageResult`
inherits). Typing them reached nested `Any` the census could not see
behind them: `draft dossier status`'s `files`, `revisions`,
`fingerprint`, `recorded` and `current`, and `Drift.renamed`.

| Leaf | New types |
| --- | --- |
| `draft dossier status` | `DriftEntry`, `CandidateEntry`, `ReconsiderEntry`, `RenamedEntry`, `DriftStatusEntry`, `FileEntry`, `RevisionEntry`, `FingerprintEntry`; `dossiers` is `DriftEntry \| DriftStatusEntry \| StatusEntry` |
| `draft figures` | `FigureRecord` |
| `draft registry excerpt` | `ExcerptTerm`, `ExcerptSymbol` |
| `draft spec align` | `ChapterSkipped`, `ChapterUnwritten`, `ChapterAligned` (`section_described` and `written` as `Literal` booleans) |
| `draft spec seed` | `SeededChapter` |
| `draft style` | `StyleReport`, `StyleFinding`, `LanguageProposal` |
| `enrich` | `StageDetail`: `str`, two maps, `StageSkipped` and one `TypedDict` per stage; `status` a four-value `Literal` |
| `review agenda` | `AgendaItem`, `AlsoFlagged`, one detail per class, `StaleSpan`, `AcceptedRecord`, `AgendaSources` and its four flag types |
| `review digest` | `DigestItem`, five details, `SpanEntry`, `UnverifiableEntry` |
| `review verbatim scan`, `recheck` | `VerbatimFinding`, `TierNotRun` |
| `review figure` | one `TypedDict` per finding `kind` |

Pre-rendered fields marked `Annotated[str, PRE_RENDERED]` (Q7):
`corpus ledger --collections`' `lines`, `draft render`'s `looks`,
`draft spec init`'s `scaffolded`, `draft spec sign`'s `stamped` and
`figure look`'s `figure_look_lines` (#1275's P7 renamed `notes`, so A5's
collision is gone). `draft registry index`'s `report` is a path, not
text, and is not marked.

Differences from the plan:

- **Real inconsistencies, kept as `NotRequired`**: `style_acronym_drift`
  stamps no `repair` on its findings, and a figure index the docling
  stage wrote before #657 has no `bbox`.
- **Item classes are read off the literal**: `agenda/_items.CLASSES`,
  `_digest_model.CLASSES` and verbatim's `BUCKET_ORDER` are now
  `get_args` of the `Literal` the payload is typed with, so the two
  cannot part.
- **Module splits forced by C2**: `_status.py` was at 218 code lines, so
  its entry types (with `QueryEntry` and `OutlineEntry`, moved) are in
  `dossier/_status_entries.py`; the agenda's in `agenda/_payload.py`;
  `enrich`'s in `enrich/_stage_details.py`.
- **`docs/CLI.md`** said thirteen commands had an untyped field; it now
  says every field is typed and the census fails on a new `{}`. The
  plan said no docs.
- **Strict mode's test** used `draft style`; it now registers a verb of
  its own, so typing a real verb cannot break it.
- **Baseline items have a looser type.** `--baseline` copies the
  baseline file's items unchanged into `resolved` (and agenda's
  `accepted`), and `read_baseline` checks only `aid` and `items`, so a
  baseline an older release filed prints older-shaped items. The
  owner's decision (2026-12-01): "a looser 'baseline item' type", a
  separate `BaselineItem` `TypedDict` in which `id` and `class` are
  required and every other key the current item has is `NotRequired`
  with the same value type, so any baseline chitragupta ever filed
  validates; the agenda's own `items` keep the strict type.
  `review/_baseline_form.py` builds such a type from the current one.
  Applied to every list copied from the file unchanged:
  - `review agenda --baseline`'s `resolved` and `accepted`:
    `BaselineItem`. Two extensions the rule needed to hold: `class`
    also admits the two classes #759 retired (`uncited-source`,
    `candidate`, with their details), which a pre-#759 baseline
    holds; and `detail` is any class's detail with every key optional,
    since the six tests in `tests/cli/review/test_agenda.py` file
    `"detail": {}` through `_item_dict` and must pass unchanged. The
    detail key sets themselves never changed since #419 (checked
    across every commit touching the item builders).
  - `review digest --baseline`'s `resolved`: `BaselineDigestItem`,
    `id` and `class` required, detail keys optional likewise.
  - `review verbatim recheck`'s `resolved`: `BaselineFinding`, with the
    eight `_BASELINE_FIELDS` that `load_baseline` refuses a baseline
    without kept required: the series check limits the shape drift,
    but a version-less baseline or a patch release's field still
    reaches `resolved`.
  `persisting` and `new` are this run's items and keep the strict
  types. `jsonschema` joins the dev extra (as T2 adds it) for a test
  that a pre-#759 baseline item validates and a current item without
  `id` does not.

Proof, base main a8f52cd68 (7.6.3) against the head:

- **Suite**: head 12,804 passed and 9 skipped, slow tests included,
  100% line and branch; `-m "not slow"` with `coveragerc-windows.toml`
  12,399 and 9, 100%. Test IDs 12,813 on both: the census's two
  `NOT_YET_TYPED` tests became one, and the baseline test is new.
- **No output change**: `cmp_t3.py` (T1's comparison, no allowance)
  over #1280's J sample, 297 runs by each launch form: every stdout,
  stderr and exit code identical (891 streams per form), and every
  written file but one, a `draft diff --format pdf` LuaLaTeX `.log`
  the head rewrote and the base did not, T1's font-memory case. The
  parser dump (149 paths) is identical once the checkout names are
  masked.
- **Validation** (`jsonschema` 4.26.0) of the regenerated schemas: the
  head's sample run, 84 documents of the typed verbs (176 documents
  and 166 refusals in all), no problem; agenda, digest and verbatim
  rechecks in a synced sample copy against old-shaped baselines (the
  sample's 6.166.1 agenda baseline without page and paragraph keys
  plus one item of each retired class, a digest baseline without
  `disposition` and `section`, a verbatim baseline of only the eight
  required fields; 29, 6 and 11 items in `resolved`) validate, and
  fail the pre-change schemas; and the whole suite under T2's printed
  document fixture (its `tests/document_schemas.py` as a plugin):
  12,804 passed, so every document `cli/` printed validates, the six
  agenda documents included.

For T2 and T5:

- **T2 adds `jsonschema` to the dev extra too**: the same line here,
  so its rebase keeps one.
- **A detail built with `.get` is nullable**: the agenda's details read
  filed aid `.json` and in-process `style_check` findings with `.get`,
  so their values are `X | None` even where the source always has them.
  Two tests stub `style_check.check` with findings lacking `message`
  and `count`, and narrowing those to `str`/`int` would fail them too.
- **A6's nested paths now point into types**, but some sit under a
  union (`items[].detail` is one `anyOf` member per class, `dossiers[]`
  three), so C3's resolver must look through `anyOf` inside a
  property, not only at the root; `same_pdf` is on each
  `dossiers[].renamed` value, not on the entry as A6 assumed.
- **T2's census edits** meet a file without `NOT_YET_TYPED`.

### T2, every document validated (7.6.5)

Landed in eight commits: `jsonschema` in the `dev` extra, the fixture
with its own tests, the filed-report checks, the `docs/CLI.md`
paragraph, the bump, a review fix, this outcome and a fix to two of its
counts. No file under
`chitragupta/` or `assets/schemas/` changes, so no printed or filed
byte does.

Differences from the plan:

- **The fixture watches `json.dumps`, not `_run`'s printer.** C1
  assumed #1275's F5 left `cli/_run.py` the only writer of a document.
  It did not: `tests/cli/test_one_printing_path.py`'s
  `WRITES_LEFT_TO_MOVE` still lists 14 modules, and six of them print a
  `--json` document themselves (`corpus discover`, the dossier group's
  runner, `draft diff`, `draft figures`, the review aids' `_emit.py`,
  `review verbatim`). So the autouse fixture wraps `json.dumps` for the
  test: a mapping with a `verb` that a `chitragupta.cli.*` module dumps
  is a document, and anything `_run.write_line` dumps is a JSON Lines
  line, validated against the `verb` of the stream's `start` line. A
  refusal document (`refusal` and no `kind`) goes to
  `refusal.schema.json`; a refusal line, which has `kind`, to its
  verb's line schema. Core code that files a report, and tests that
  build JSON themselves, are not watched.
- **A plugin, not `tests/cli/conftest.py`.** Thirteen test modules
  outside `tests/cli/` print `--json` documents (the core review,
  draft and discover tests among them), so the fixture lives in
  `tests/document_schemas.py`, which the root `tests/conftest.py` loads
  with `pytest_plugins`; it applies to the whole suite.
- **A mismatch fails the test after it ran.** The fixture records each
  mismatch and a `pytest_runtest_call` wrapper raises once the test
  body has returned, so the command under test still runs and exits as
  it would; the failure lists every mismatch as `<verb>: at <JSON
  path>: <message> (rule '<keyword>' at <schema path>)`. Raising inside
  `json.dumps` would have been caught by the commands that catch broad
  exceptions (`run_lines` turns any exception into an `error` line).
- **What is not seen:** documents printed by a CLI run in a subprocess
  (`run_python`, the slow end-to-end tests), since the fixture lives in
  the test process. The census already requires an in-process `--json`
  test for every leaf (F3), and every one of the 65 verbs was validated
  in-process in the run below.

**The filed-document choice.** A filed aid report is validated against
its verb's printed schema less `written` and `accepted_now`, the keys
an aid adds to its document only after filing (T1's note (a)). The
filed form is derived in memory by the helper (`filed_form`): the two
keys leave `properties` and `required` of the root object and of each
`anyOf` member, so a filed report that carried `written` would fail
(objects are closed), and one that lacked it passes. No schema file is
added and the generator is unchanged. `draft diff`'s `.diff.json` is
its printed document, so its filed form is its schema as is. The 14
sites: `conftest.filed_then`, which the 12 tests that compare an aid's
printed document with its filed report already call (one per aid,
two for `review verbatim scan`), now checks the filed report first;
and the two `draft diff` tests that read `survey.diff.json`, one after
a text-mode run, so a report no `--json` run printed is checked too.
The 28 committed 6.166.1 sample reports are not validated (T0's note).

**Hidden keys (T1's note (b)).** With every object closed and every
key required, a key `cli/` prints that the generator dropped fails as
unexpected, and a key the generator kept that `cli/` hides fails as
missing. Every verb's printed documents passed, so for each of the 65
verbs `NOT_YET_PRINTED` and what `cli/` hides agree.

Documents validated in one full run (slow tests included, `-n auto`),
counted by a scratch plugin, not committed, that wraps `mismatch`:

| Verb | Documents | Lines | Filed |
| --- | --- | --- | --- |
| `corpus discover` | 29 | | |
| `corpus ledger` | 13 | | |
| `corpus sync` | | 187 | |
| `corpus topics` | 10 | | |
| `doctor` | 2 | | |
| `draft diff` | 8 | | 2 |
| `draft dossier` (17 verbs) | 40 | | |
| `draft evidence`, `figures`, `gate`, `references`, `render` | 23 | | |
| `draft registry` (4 verbs) | 7 | | |
| `draft retrieve` (2 verbs) | 11 | | |
| `draft spec` (6 verbs) | 10 | | |
| `draft style` | 4 | | |
| `draft tldr` (2 verbs) | 5 | | |
| `draft unit` (3 verbs) | 10 | | |
| `enrich` | | 148 | |
| `figure` (4 verbs) | 10 | | |
| `review agenda` | 20 | | 1 |
| `review digest` | 7 | | 1 |
| the other eight aids and `review verbatim scan` | 62 | | 12 |
| `review verbatim locate`, `overlap`, `recheck` | 4 | | |
| refusal documents | 550 | | |
| `x run`, a planted verb with no schema | 1 | | |
| **All** | **826** | **335** | **16** |

Every one of `results.REGISTRY`'s 65 verbs printed at least one
document. The lines cover every `kind` of both streams: `start` (57
and 53), each event, `result`, `refusal`, `interrupted` and `error`.
The figures include the 13 new tests' own checks, among them 5
deliberate mismatches and 2 of the 16 filed checks; every other
document, line and filed report matched. **Real-document failures:
none.**

Proof, base `aaaf6eb59` (T1, 7.6.3) against the head:

- **Suite**: base 12,804 passed and 9 skipped, head 12,817 and 9, slow
  tests included, 100% line and branch on both; `-m "not slow"` with
  `coveragerc-windows.toml` 12,399 and 12,412, 100%. Test IDs 12,813
  to 12,826: none removed, 13 added, all in
  `tests/test_document_schemas.py`.
- **Wall time** (pytest's own figure, `-n auto` on 96 cores, three
  runs each, alternated): base 98.4, 102.5 and 101.0 s; head 98.9,
  103.4 and 100.8 s (101.4 s at the final head). The overhead is
  within the noise: each schema is compiled once per worker
  (`functools.cache`), and a `json.dumps` call that is not a CLI
  document costs one `isinstance`.
- **No output change**: the diff touches `tests/`, `docs/CLI.md`,
  `pyproject.toml`, `uv.lock` and this plan only.
- **Lint**: `bash scripts/check_local.sh` rc 0; `uv lock --check`
  clean.
- **Review**: OCR in delegate mode over `wa-1276-t1..wa-1276-t2` (six
  reviewable files); the two findings, a full-line comment in the
  plugin against the tests' comment rule and a `KeyError` on a frame
  without `__name__`, are fixed.

For T5 and T6:

- `tests/document_schemas.py`'s `assert_matches_schema(document)` is
  the C1 helper #1269's route tests can call on a route's body; it
  picks the schema by `verb` or `refusal` as the fixture does. A body
  with no `verb` (`/api/status`) needs a schema name passed to
  `mismatch` instead.
- T5's skill-field check reads the same files; `schema_path(verb)`
  gives a verb's file.
- `tests/cli/_typed.py` (T4) is still there: T4's
  `test_discover_payload_types.py` uses it for a key-coverage check
  the schema validation does not do. Removing it was left to a later
  PR, since T2's scope names no test file outside the fixture's.
- When T3 types a region, the fixture checks the typed region against
  every document the suite prints, with no new test.

### T5, skill fields (7.6.6)

Landed in four commits: the test with the `docs/SKILL-STRUCTURE.md`
section, the bump, a review fix and this outcome.
`tests/test_payload_fields_skills.py` holds 98 rows; every one
resolves in today's schemas, and no skill text needed a change. No file
under `chitragupta/` or `assets/schemas/` changes, so no printed or
filed byte does.

**How a row reads.** A row is `(reader, verb, path, view)`. The path is
a JSON path through the document: `name`, `name[]` or `name[0]` for an
array's items, and `*` for any value of a map (`renamed.*.same_pdf`,
`refresh_errors.*`). The resolver flattens `$ref` and `anyOf` at every
step, the root and inside a property alike, and a path resolves when it
reaches a node in at least one member: `items[].detail.verbatim_id`
goes through the per-class `anyOf` of `detail`, and
`dossiers[0].renamed.*.same_pdf` through the three entry types.
`view` picks the root member of `review agenda` and `review digest`
by its `const`, so a recheck path (`objective_delta`, `resolved[].id`)
must resolve in the recheck member and fails in the report member. A
test requires a row of a union verb to name its view and a row of any
other verb not to.

| Reader | Verb (view) | Rows |
| --- | --- | --- |
| `agenda-reviser/SKILL.md`, in `.claude/`, `.agents/` and `.opencode/` | `review agenda` (report, recheck) | 10 + 8 each, 54 |
| `agenda-reviser/references/repair-prose.md` | `review agenda` (report, recheck) | 3 + 1 |
| `agenda-reviser/references/repair-missing-citekey.md` | `review agenda` (report) | 2 |
| `agenda-reviser/references/repair-verbatim-run.md` | `review agenda` (report); `review verbatim scan`, its filed `.verbatim.json` | 1; 6 |
| `draft-reviser/references/re-grounding.md` | `draft dossier status` | 15 |
| `review-digest/references/digest.md` | `review digest` (recheck) | 3 |
| `skills-common/references/critique.md` | `review verbatim scan`, `recheck`, `draft style` | 1 each |
| `skills-common/references/verbatim-scan.md` | `review verbatim scan` | 4 |
| `.claude/hooks/style_check_hook.py` | `draft style` | 6 |

**The scan.** It reads every `.md`, `.py`, `.js` and `.sh` file under
`.claude/skills/`, `.claude/skills-common/`, `.claude/hooks/`,
`.claude/agents/`, `.agents/` and `.opencode/` (an installed
`node_modules` left out) that mentions `--json`. A file with no row
fails, and so does each command it runs with `--json` that has no row
for that file: the command is read off a logical line (`\` continuations
joined, a Markdown code span taken alone) as `chitragupta.<noun>` or
`chitragupta <noun>` and the lowercase words after it, so it covers the
skills' `python -m` lines and the hook's argument list alike. A
`--baseline` run of a union verb also needs a recheck row. Two files
mention `--json` without a field: `figure-drawer`'s `check.md` names no
field (`NAMES_NO_FIELD`, checked to name a verb with a schema), and
`code_standards_hook.py` runs `scripts/code_standards.py --json`, a
developer script with no schema (`RUNS_A_SCRIPT_NOT_A_DOCUMENT`,
checked to still run that script and no chitragupta command).

Differences from the plan:

- **The `.agents/` and `.opencode/` copies have rows of their own**,
  as C3 left to T5. Their text differs from `.claude`'s (the edit tool
  names, the paths they point at), and each is loaded by another agent
  on its own, so a copy that drifts must fail on its own row. Their
  references point at `.claude/skills/` and `.claude/skills-common/`,
  so only the three `SKILL.md` files carry rows.
- **More readers than A6.** A6 named four. Reading every file found
  the agenda-reviser's three repair references (they act on the same
  payload), `skills-common`'s `critique.md` (`review verbatim scan`,
  `recheck` and `draft style` under `--json`, which C3's list missed)
  and `verbatim-scan.md`, and `re-grounding.md`'s `files[].present`,
  `current`, `unresolved_collections` and the candidate, rename and
  reconsider entries' keys. A6's `same_pdf` is on each
  `renamed.*` value, as T3 found; the resolver's negative test pins
  that `dossiers[0].same_pdf` does not resolve.
- **Filed reports count as reading.** `repair-verbatim-run.md` reads
  the scan's filed `.verbatim.json`, so it has rows against `review
  verbatim scan`'s schema; every field it names is in the filed form
  too (T2's filed form drops only `written` and `accepted_now`).
- **`review-digest` reads text, and has rows all the same.** It runs
  `review digest --formats md` with no `--json`, and its `digest.md`
  names `resolved`, `new` and `fell`, which the text rendering prints
  under those names from the payload; C3 asked for its rows if it named
  a field.
- **`figure-drawer` names no field**, so it is listed in
  `NAMES_NO_FIELD` rather than given a row.
- **A skill-text discrepancy, reported and not fixed.**
  `repair-verbatim-run.md` calls `min_run` "the looked-up finding's
  own field", but `min_run` is a key of the scan document, not of a
  `findings[]` entry. The row is `min_run` at the root, where the field
  is; the sentence is not a typo of a real field, so it is left for the
  owner.

Proof, base `dba4aa0b0` (T2, 7.6.5) against the head, run with
`/workspace/.venv-full/bin/python -m pytest` from the worktree
(`chitragupta.__file__` is the worktree's):

- **Suite**: head 12,943 passed and 9 skipped, slow tests included,
  100% line and branch; `-m "not slow"` with `coveragerc-windows.toml`
  12,538 and 9, 100%. Test IDs 12,826 to 12,952: none removed, 126
  added, all in `tests/test_payload_fields_skills.py` (98 rows, 6
  verbs' view checks, and 22 others).
- **No output change**: the diff touches `tests/`,
  `docs/SKILL-STRUCTURE.md`, `pyproject.toml`, `uv.lock` and this plan.
- **Lint**: `bash scripts/check_local.sh` rc 0; `uv lock --check`
  clean.
- **Review**: OCR in delegate mode over `origin/main..HEAD` (two
  reviewable files of four; the docs and `uv.lock` excluded); one
  finding, an installed `.opencode/node_modules` the scan would have
  read as unlisted readers, is fixed with a planted test.

For T6:

- A skill or hook that starts reading a new field fails the scan only
  if it adds a `--json` invocation; a new field named in a file that
  already has rows is caught by review, not the test. The section in
  `docs/SKILL-STRUCTURE.md` says to add the row with the text.
- The front end reads documents too, but through generated types (C4),
  which T6 makes; it needs no row here.
- T5 is a PATCH and carries no Outcome close: T6 carries the MINOR and
  the release, as E1 says.

### T6, front end and close (7.7.0)

Landed in seven commits: the generator with its npm scripts, the
client, the docs, the `min_run` skill fix, the bump, a review fix and
this outcome. No file under `chitragupta/`, `assets/schemas/` or
`tests/` changes, so no printed or filed byte does, and the Python
suite is the same set of tests.

What landed:

- **Two devDependencies, pinned exactly:** `json-schema-to-typescript`
  16.0.0 and `ajv` 8.20.0, installed with `npm ci --ignore-scripts`.
  The lockfile gains 14 entries: `@apidevtools/json-schema-ref-parser`,
  `@jsdevtools/ono`, `@types/lodash`, `js-yaml` 5.5.0 and 4.3.2,
  `argparse` 3.0.4 and 2.0.1, `minimist`, `prettier`, `fast-uri`,
  `require-from-string` and the two tools; ESLint's `ajv` 6 moves under
  `eslint/node_modules/`. Every new package is MIT or BSD-3-Clause
  except `argparse`, which is PSF-2.0 (2.0.1 spells it `Python-2.0`).
  All are development-only; the build's licence notice is unchanged, so
  nothing from Ajv is bundled.
- **The generator** is `frontend/scripts/gen-api.mjs`, a short entry
  that names the two directories, and `frontend/scripts/api-codegen.ts`,
  which does the work: it deletes `src/api/generated/`, then for each
  `*.schema.json` under `assets/schemas/` writes `<path>.ts` (the types,
  root named by `title`), `<path>.validate.js` (Ajv 2020 standalone,
  `esm`, `strict`) and `<path>.validate.d.ts` (`validate(doc: unknown):
  doc is <Title>` and its `errors`). Paths go through `node:path`, so it
  runs the same on Windows. All 67 schemas compile under Ajv's strict
  mode; no validator imports anything or uses `eval` or `new Function`.
  A run takes about 1.4 s.
- **Chained** into `dev`, `build`, `typecheck`, `lint` and `test`
  (`node scripts/gen-api.mjs && ...`), as B7 says. CI's `frontend` job
  runs all four of its scripts, the `e2e` job runs `build`, and
  `scripts/release.py` runs `build`, so each generates first with no new
  step; `scripts/check_local.sh` and its pin in `tests/test_check_local.py`
  are unchanged. The `frontend` job runs on Linux only.
- **Gitignored:** `frontend/src/api/generated/`. It was already outside
  vitest's coverage, ESLint and SonarQube's coverage (#1283).
- **`api/client.ts`:** `getJson` is replaced by
  `getPayload(path, validate)`, still the one `fetch`. A success body is
  passed to the generated validator and returned typed; a failure is
  `Refusal("shape", <path>)`, the path the first Ajv error's
  `instancePath` (`/` for the root). An error body that validates
  against `refusal.schema.json` becomes `Refusal(<reason>, <message>)`;
  any other error body, the middleware's empty one included, stays
  `Refusal(<status>)`. `Status` is gone: `getStatus()` returns the
  generated `StatusPayload` through its validator, and `StatusView`
  imports that type.
- **Docs:** `DEVELOPER-AGENTS.md`'s `frontend/` notes (built, never
  committed, and how to regenerate); a new "Development-only npm tools"
  section in `THIRD-PARTY-NOTICES.md`; one sentence each in
  `docs/CLI.md` (the webapp's page is the one reader that validates at
  run time), `docs/SECURITY.md` (bodies are validated; the validators
  hold `script-src 'self'`; `npm run dev` generates first) and
  `DEVELOPER.md`'s tree.
- **The skill text T5 reported.** `repair-verbatim-run.md` listed
  `min_run` among what a looked-up finding gives and called it "the
  looked-up finding's own field". Both sentences now say it is a
  top-level key of the same `.verbatim.json`. T5's row was already
  `min_run` at the root, so `tests/test_payload_fields_skills.py` is
  unchanged and passes; no other skill, copy or shared reference names
  `min_run`. The edit adds 20 bytes and was not benched.

Differences from the plan:

- **The generator is two files, and is tested.** B7 named one,
  `gen-api.mjs`. The work is in `api-codegen.ts`, which Node 26 runs
  by stripping types, so vitest can import and cover it: the coverage
  `include`, `tsconfig.json` and ESLint's node globals gain `scripts/`.
  Four tests run it on fixture schemas in a temporary directory (path
  mirroring, a standalone validator that imports nothing and checks,
  removal of a stale module, identical bytes on a second run), and one
  imports the entry with the work mocked to check the two directories.
  Without them SonarQube's coverage on new code would count the
  generator as uncovered.
- **The validator declaration carries `errors`**, which B6's
  `validate(doc: unknown): doc is LedgerPayload` left out;
  `getPayload` reads the first error's path from it.
- **A body that is not JSON** is a `shape` refusal at `/` rather than
  an escaping `SyntaxError` (the review fix).
- **Sizes.** The generated tree is 2.4 MB: 1.8 MB of validators and
  276 KB of types, more than B7's measurement, since the schemas have
  grown since. Only the two the client imports are bundled:
  `api/status` (2.5 KB, 0.9 KB gzipped) and `refusal` (7.8 KB, 1.7 KB
  gzipped). The entry chunk is 36.8 KB gzipped.
- **Development-only licences already in the lockfile.** Before this
  PR, `frontend/package-lock.json` already held packages outside
  decision 9's list (BlueOak-1.0.0 `glob`, `minimatch` and others,
  MPL-2.0 `lightningcss`, 0BSD `tslib`, CC-BY-3.0 and CC0-1.0 `spdx-*`
  data), none bundled and none recorded. The new section names only
  what this PR adds; the rest is left for the owner.
- **Closed objects against "ignore what you do not know".** `docs/CLI.md`
  tells a reader to ignore a property it does not know; the page's
  validators refuse one, because objects are closed (Q5). That holds
  only because the page is built from the same release's schemas as the
  server it talks to.
- **SonarQube.** B8's note that the scan sees `client.ts` with its
  generated imports unresolved is still to be confirmed on the PR's
  first scan.

Proof, base `0676b2d71` (T5, 7.6.6) against the head, run with
`/workspace/.venv-full/bin/python -m pytest` from the worktree
(`chitragupta.__file__` is the worktree's):

- **Python suite**: 12,943 passed and 9 skipped, slow tests included,
  100% line and branch; `-m "not slow"` with `coveragerc-windows.toml`
  12,538 and 9, 100%. 12,952 test IDs, as at T5: none added or removed.
- **Front end**, from a clean state (`node_modules/`,
  `src/api/generated/`, `coverage/` and the build deleted, then
  `npm ci --ignore-scripts`, and `src/api/generated/` deleted again
  before each script): `typecheck`, `lint`, `test` and `build` each
  pass, so each generates. vitest: 54 tests in 6 files (42 in 4 at the
  base), 100% statements, branches, functions and lines over 15 files,
  `scripts/` included. `git status` shows nothing generated.
- **End to end**: `npm run e2e` against a real `chitragupta webapp`
  passes all 6 tests, so the real `/api/status` body passes its
  generated validator in Chrome under the page's CSP.
- **No output change**: the diff touches `frontend/`, `.gitignore`,
  the docs named above, the skill reference, `pyproject.toml`,
  `uv.lock` and this plan.
- **Lint**: `bash scripts/check_local.sh` rc 0; `uv lock --check`
  clean.
- **Review**: OCR in delegate mode over `origin/main..HEAD` (11
  reviewable files of 21; the Markdown, the tests and `uv.lock`
  excluded); one finding, a non-JSON success body escaping as a
  `SyntaxError`, is fixed with a test.
