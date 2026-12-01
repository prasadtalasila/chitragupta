# WA-9: one structured result per command, printed by `--json` (#1275)

Status: **design; the owner's answers to Q1 to Q16 recorded (2026-11-29
and 2026-11-30).** Written 2026-11-29 on
`pl-1280-plan` (3edb5db70: `origin/main` at 0f988008b plus
`plans/1280-core-split.md`). Starts when #1280's closing PR (S14) has
merged.

**Written for** whoever implements #1275, one PR at a time, and for the
owner reviewing those PRs and cutting the release at the end. It says
what `--json` prints for each of the 65 commands that take it, the
exact envelope and its key order, the rule that makes `command`
canonical, what a refusal prints under `--json`, the JSON Lines stream
of `corpus sync` and `enrich`, the tests that make text and JSON drift
impossible by construction, and the PRs in order, with the one that
carries the MINOR bump.

**Assumed:** the nine decisions below (the owner's, not reopened); the
tree `plans/1280-core-split.md` **ends** with: every command has a
`build_<verb>()` in `core/` returning a `TypedDict`, `cli/<layer>/<verb>.py`
prints `render_text(payload)`, refusals are `core/refusals.py` classes,
events leave through `core/events.py`, `cli/_run.py` is the one runner,
`cli/command_help.py` holds `HELP` (#1279 S6); the proof harness of
issues #1281, #1279 and #1280 (C1 to C9 in `plans/1280-core-split.md`).

**Not covered here:** generating JSON Schema and TypeScript from the
payloads, and the check that a skill reads only real fields (#1276);
webapp routes and their parity tests (#1269 to #1272); the parity census
of routes (#1273); `--json` for `init`, `install` and `webapp`.

## Intent

Every command and mode in the help tree except `init`, `install` and
`webapp` accepts `--json` and prints the payload its builder returned,
with three provenance fields added to the top-level object. The text is
rendered from that same value; nothing else writes to stdout. A refusal
under `--json` is a document too. `corpus sync` and `enrich` print JSON
Lines. Exit codes do not change; no existing field moves, is renamed or
changes type. One PR at the end carries the MINOR bump and is released.

## Decisions this plan builds on

Made by the owner (issue text, `c1275.md`, the task brief):

1. Every command and mode in `command_help.HELP` except `init`, `install`
   and `webapp` accepts `--json`, which prints the payload with
   `json.dumps(..., indent=2)`. The text is rendered from the same value.
   Exit codes do not change, with one exception the owner made
   (2026-11-30, Q10): `draft dossier status <draft>` with no dossier
   exits 1 under `--json` too, as it already does in text mode.
2. One envelope: `verb`, `command`, `version`, **added** to each
   payload's existing top-level object, never wrapping it. Review aids
   keep `notice`, `aid` and `draft`. No timestamp.
3. `command` is a canonical invocation built in the core from the typed
   arguments, the same string for the CLI and the webapp.
4. One JSON document for everything that finishes in one request; JSON
   Lines (events, then one final result object) for `corpus sync` and
   `enrich`, carrying the events #1280's `on_event` already carries.
5. A command whose output is a file returns what it wrote, not the
   file's content.
6. Under `--json`, a refusal, a missing artefact or a failed write is a
   JSON document on stdout with the same exit code; prose goes to stderr.
7. Status strings and field names are defined once, as constants the
   renderer and the payload both use.
8. Removing or renaming a field, changing its type or its nesting is
   MAJOR; adding an optional field is not. Two named exceptions,
   shipped as PATCH (owner, 2026-11-30): `dossier versions --json`
   becomes an object (Q2), and `dossier status`'s `--json` exit code
   with no dossier becomes 1 (Q10). Nothing outside this repository
   reads either.
9. This issue is a MINOR version, released at the end with a tag, a
   GitHub Release and a PyPI upload.
10. Every one-document `--json` result and refusal document ends with
    `notes`: the lines text mode writes to stderr through the event
    sink, as a list of strings, `[]` when there are none (owner,
    2026-11-30; B6). Log records are not in it yet, and can be added
    later without a MAJOR (B6).

## How this was measured

**Verified by running a script** (from this worktree with
`PYTHONPATH=.`, scripts in the untracked `.p1275/tools/`, not committed;
the sample project copied from a synced `docs/examples/sample-project`):

- **The help tree.** Patching `ArgumentParser.print_help`, calling
  `chitragupta.__main__.main([*path, "--help"])` for each of `HELP`'s 37
  leaf paths and walking each parser's subparsers: **68 leaves** (67
  commands and modes plus `webapp`), **24 with `--json`**, 44 without
  (the issue's 43 plus `webapp`). Every leaf's positionals and options,
  in declaration order, with defaults and action types: the source of
  section C's templates. `draft gate` has no parser.
- **`HELP` holds 9 groups and 33 verbs, not the modes.** 38 of the 65
  commands that need `--json` (dossier's 17, spec 6, unit 3, registry 4,
  tldr 2, retrieve 2, verbatim 4) are subparsers, not `HELP` entries.
- **Today's 24 documents**, run on the sample project: exit code, top
  type, top-level key order, `command` and `version` (section B3's
  table). One is a top-level array (`dossier versions`); four are
  printed with `sort_keys=True`; no document has a `verb` key; `unit
  contract` has a top-level `kind`; `draft style` has a `notice` but no
  `aid`.
- **`version` today**: from this checkout, `review.version()` is
  `7.3.16` and `chitragupta.__main__._version()` is `unknown`; from the
  7.3.16 wheel installed into a directory (`s2/site`, built by #1279's
  S2 proof), `review.version()` is **`unknown`** and `_version()` is
  `7.3.16`. The wheel has no `pyproject.toml` (its file list checked).
- **`corpus discover`** under `--json`, eight views and refusals: five
  shapes with no shared discriminator; `--html` prints `{"written":
  FILE}`; a refusal prints nothing on stdout and prose on stderr (exit 1
  or 2).
- **Refusals under `--json` today**: `review agenda` on a missing draft,
  `verbatim recheck` on an old baseline, `spec align` outside
  `content/drafts/`, `union` without a spec, `diff` without a snapshot:
  each prints nothing on stdout, a sentence on stderr, exit 1 or 2.
- **Readers of `command`**: no module under `chitragupta/`, no skill,
  hook or agent reads a payload's `command` (grep); about twenty test
  assertions in `tests/core/review/` read it or the functions that build
  it (section C4).
- **Readers of `--json`** in skills and hooks: `agenda-reviser`
  (`unattended`, `objective_class_count`, `pass_bound`, `stale_spans`,
  `objective_delta`), `draft-reviser` (`.dossiers[0]`,
  `corpus_available`, `renamed`, `new`, `same_pdf`), `critique.md`
  (`objective_delta`, `style`'s finding count), `figure-drawer`
  (`figure check --json` described, no field named),
  `style_check_hook.py` (`drafts`, `count`).
- **Tests comparing whole `--json` documents**: one,
  `tests/cli/draft/test_draft_diff_cli.py:198`, asserts the printed
  `diff --json` equals the filed `.diff.json`. No test asserts the
  top-level key set of any of the 24 documents (grep for whole-dict and
  key-set assertions; not exhaustive, so P1's full run confirms it).
- **Tags**: the last release is `v7.3.0`; `main` is at 7.3.16 with 16
  PRs since, all PATCH, two of them features (#1293 the frontend
  toolchain, #1296 serving the built webapp).

**Inferred, not run:** payload contents for the 41 commands without
`--json` (from #1280's A1, which read their `print` calls); the
refusal reasons per command (from #1280's A1 and B2); the enrich event
kinds (#1280's S4 has not been written); per-PR file counts.

## A. The inventory

### A1. Every command

Columns: **today** `J` has `--json`; **payload** the type #1280 gives the
builder (B5's naming rule; `|` a union of builders or views); **prints**
what `--json` prints after this issue; **shape** `doc` one document,
`JL` JSON Lines, `arr` a top-level array; **refusals** each case as
`reason exit`, with `V` for a verdict that keeps its payload; **PR** the
slice in section G; **web** the first consumer: `W1` a #1261 pane, `W3`
a #1269 read view, `W4` #1270, `W5` #1271, `W6` #1272.

Under `--json`, every refusal listed prints the refusal document of
section D on stdout and its sentence on stderr, with the exit code
shown. "(stdout)" marks a sentence that is on stdout in text mode today
and moves to stderr under `--json` only.

| # | Command | Today | Payload (#1280) | `--json` prints | Shape | Refusals and verdicts | PR | Web |
| --- | --- | --- | --- | --- | --- | --- | --- | --- |
| 1 | `corpus sync` | - | `SyncPayload`, events `SyncEvent` | start, events, result | JL | `writer_busy 2`; `conflict 1` (`PruneRefused`); V 1 parse failure, V 3 bib integrity | P9 | W5 |
| 2 | `corpus ledger` | - | `LedgerPayload` (5 views, `view`) | payload + envelope | doc | `unreadable_ledger 3`; `usage 2` (collection); V 1 unknown `--citekey`; no ledger is the `no_ledger` view, exit 0 | P5 | W1, W3 |
| 3 | `corpus topics` | - | `TopicsPayload` | payload + envelope | doc | V 1 no report, unknown `--topic` | P5 | W3 |
| 4 | `corpus discover` | J | `DiscoverPayload` (views) | today's view + envelope (+ `view`, Q9) | doc | `not_found 1` (artefact, no match, no partition, no matrices); `usage 2` (14 sites; 1 at `--origins`); `out_error` V 1 | P2 | -- |
| 5 | `draft gate` | - | `GatePayload` | payload + envelope | doc | `usage 2` (no argument); `not_found 2` (#1302); `unreadable_ledger 3`; V 1 unresolved key | P5 | W3 |
| 6 | `draft dossier init` | - | `DossierInitPayload` | payload + envelope | doc | `conflict 1` (`DossierError`) | P8 | W6 |
| 7 | `draft dossier status` | J | `DossierStatusPayload` | today's `{"dossiers": [...]}` + envelope | doc | `usage 2` (neither or both arguments); no dossier: text V 1 (stdout), `--json` 0 (B4) | P2 | W3 |
| 8 | `draft dossier mark-revision` | - | `DossierMarkRevisionPayload` | payload + envelope | doc | `conflict 1` (`DossierError`) | P8 | W6 |
| 9 | `draft dossier apply-renames` | J | `DossierApplyRenamesPayload` | today's + envelope | doc | V 1 any refused | P2 | W6 |
| 10 | `draft dossier snapshot` | - | `DossierSnapshotPayload` | payload + envelope | doc | `not_found 1` (no draft) | P8 | W6 |
| 11 | `draft dossier versions` | J | `{dossier_versions: list[VersionEntry]}` | **wrapped**: envelope, then `dossier_versions` (B4, Q2) | arr | `refused 1` (corrupt manifest) | P2 | W3 |
| 12 | `draft dossier stamp` | - | `DossierStampPayload` | payload + envelope | doc | `not_found 1` no draft, no dossier (stdout) | P8 | W6 |
| 13 | `draft dossier sections` | - | `DossierSectionsPayload` | payload + envelope | doc | `not_found 1` (no draft, no headings, no dossier); `usage 1` (`--write` without `--citekeys`) | P6 | W3 |
| 14 | `draft dossier prune` | - | `DossierPrunePayload` | payload + envelope | doc | `not_found 1` (no draft, stdout); V 1 a refused key | P8 | W6 |
| 15 | `draft dossier outline` | - | `DossierOutlinePayload` | payload + envelope | doc | `not_found 1` (no `outline.md`); V 1 problems | P6 | W3 |
| 16 | `draft dossier brief` | - | `DossierBriefPayload` | payload + envelope | doc | `usage 1` (no key or section); `not_found 1` (no dossier, unknown section); V 1 nothing resolved | P6 | W3 |
| 17 | `draft dossier set-language` | - | `DossierSetLanguagePayload` | payload + envelope | doc | `outside_project 1`; `refused 1` | P8 | W6 |
| 18 | `draft dossier acronyms-suggest` | - | `DossierAcronymsSuggestPayload` | payload + envelope | doc | none (0; #1280 to confirm its stdout refusal text) | P6 | W3 |
| 19 | `draft dossier check-evidence` | - | `DossierCheckEvidencePayload` | payload + envelope | doc | `not_found 1` (no dossier, stdout) | P6 | W3 |
| 20 | `draft dossier list` | - | `DossierListPayload` | payload + envelope | doc | none | P6 | W3 |
| 21 | `draft dossier export` | - | `DossierExportPayload` (`archive`) | payload + envelope | doc | `conflict 1` (`DossierError`) | P7 | W4 |
| 22 | `draft dossier restore` | - | `DossierRestorePayload` | payload + envelope | doc | `not_found 1` (no archive); `conflict 1` (`DossierError`, `TarError`) | P8 | W6 |
| 23 | `draft retrieve search` | - | `RetrieveSearchPayload` | payload + envelope | doc | `no_ledger 1`; `usage 1` (`--y-prev` with passages); `refused 1` (no outcome); `usage 2` (collection) | P5 | W1, W3 |
| 24 | `draft retrieve evidence` | - | `RetrieveEvidencePayload` | payload + envelope | doc | `no_ledger 1`; `refused 1` | P5 | W1, W3 |
| 25 | `draft references` | - | `ReferencesPayload` (the Markdown) | payload + envelope | doc | `not_found 2` (no such draft); `not_found 1` (`KeyError`); `outside_project 1`; `no_ledger 1` | P5 | W3 |
| 26 | `draft evidence` | - | `EvidencePayload` (written path) | payload + envelope | doc | `not_found 2` (no such draft); `not_found 1`; `outside_project 1`; `tool_missing 1` | P7 | W4 (Q11) |
| 27 | `draft render` | - | `RenderPayload` (`output`, format, looks) | payload + envelope | doc | `not_found 2` (no such draft, stderr); `tool_missing 1`, `refused 1` (both stdout) | P7 | W4 |
| 28 | `draft style` | J | `StylePayload` | today's + envelope | doc | `usage 2` (`ValueError`); a missing file is 0 findings, exit 0, as today | P2 | W3 |
| 29 | `draft spec init` | - | `SpecInitPayload` | payload + envelope | doc | `conflict 1` (exists, `SpecError`) | P8 | W6 |
| 30 | `draft spec show` | - | `SpecShowPayload` | payload + envelope | doc | `not_found 1` (unknown unit); `conflict 1` (problems) | P6 | W3 |
| 31 | `draft spec sign` | - | `SpecSignPayload` | payload + envelope | doc | `conflict 1` (problems) | P8 | W6 |
| 32 | `draft spec status` | - | `SpecStatusPayload` | payload + envelope | doc | V 1 not signed, changed | P6 | W3 |
| 33 | `draft spec align` | J | `SpecAlignPayload` | today's + envelope, `sort_keys` | doc | `conflict 1` (problems, outside `content/drafts/`); V 1 findings | P2 | W3 |
| 34 | `draft spec seed` | - | `SpecSeedPayload` | payload + envelope | doc | `conflict 1` (not signed, problems) | P8 | W6 |
| 35 | `draft unit contract` | J | `UnitContractPayload` | today's + envelope, `sort_keys` | doc | `conflict 1` | P2 | W3 |
| 36 | `draft unit accept` | - | `UnitAcceptPayload` | payload + envelope | doc | `refused 1` | P8 | W6 |
| 37 | `draft unit status` | J | `UnitStatusPayload` | today's + envelope, `sort_keys` | doc | `conflict 1`; V 1 not all accepted | P2 | W3 |
| 38 | `draft registry build` | - | `RegistryBuildPayload` | payload + envelope | doc | `conflict 1` (problems); `tool_missing 1`; `refused 1` (conversion) | P7 | W4 |
| 39 | `draft registry index` | - | `RegistryIndexPayload` | payload + envelope | doc | `tool_missing 1`; `conflict 1` | P7 | W4 |
| 40 | `draft registry check` | - | `RegistryCheckPayload` | payload + envelope | doc | none | P6 | W3 |
| 41 | `draft registry excerpt` | - | `RegistryExcerptPayload` | payload + envelope | doc | `conflict 1` | P6 | W3 |
| 42 | `draft tldr write` | - | `TldrWritePayload` | payload + envelope | doc | `refused 1` (`TldrError`) | P8 | W6 |
| 43 | `draft tldr show` | J | `TldrShowPayload` | today's + envelope, `sort_keys` | doc | `not_found 1` | P2 | W1, W3 |
| 44 | `draft figures` | J | `FiguresPayload` | today's + envelope | doc | `not_found 1` (two sites) | P2 | W1, W3 |
| 45 | `draft diff` | J | `DiffPayload` | today's + envelope (`ensure_ascii=False`) | doc | `refused 1` (`_FAILURES`); `no_ledger 1` | P2 | W3, W4 |
| 46 | `review provenance` | J | `ProvenancePayload` | today's + `verb` | doc | `not_found 1`; `outside_project 1`; `no_ledger 1` | P1 | W3 |
| 47 | `review verbatim overlap` | - | `VerbatimOverlapPayload` | payload + envelope | doc | none | P6 | W3 |
| 48 | `review verbatim scan` | J | `VerbatimScanPayload` | today's + `verb` | doc | as 46; `usage 2` (`--min-run`) | P1 | W3 |
| 49 | `review verbatim recheck` | J | `VerbatimRecheckPayload` | today's + `verb` | doc | `usage 2` (unreadable or other-series baseline) | P1 | W3 |
| 50 | `review verbatim locate` | - | `VerbatimLocatePayload` | payload + envelope | doc | none | P6 | W3 |
| 51 | `review coverage` | J | `CoveragePayload` | today's + `verb` | doc | as 46 | P1 | W3 |
| 52 | `review synthesis` | J | `SynthesisPayload` | today's + `verb` | doc | as 46 | P1 | W3 |
| 53 | `review figure` | J | `ReviewFigurePayload` | today's + `verb` | doc | as 46 | P1 | W3 |
| 54 | `review uncited` | J | `UncitedPayload` | today's + `verb` | doc | as 46 | P1 | W3 |
| 55 | `review quotation` | J | `QuotationPayload` | today's + `verb` | doc | as 46 | P1 | W3 |
| 56 | `review agenda` | J | `AgendaPayload` \| `AgendaRecheckPayload` | today's + `verb` | doc | as 46; `usage 2` (baseline, not acceptable) | P1 | W3 |
| 57 | `review support` | J | `SupportPayload` | today's + `verb` | doc | as 46 | P1 | W3 |
| 58 | `review union` | J | `UnionPayload` | today's + `verb` | doc | as 46; `not_found 1` (no spec) | P1 | W3 |
| 59 | `review digest` | J | `DigestPayload` \| `DigestRecheckPayload` | today's + `verb` | doc | as 46; `usage 2` (baseline) | P1 | W3 |
| 60 | `enrich` | - | `EnrichPayload`, events `EnrichEvent` | start, events, result | JL | `writer_busy 2`, `no_ledger 1` (both stdout); `refused 1` (scope); V 1 a stage errored | P9 | W5 |
| 61 | `init` | - | `InitPayload` | **not added** (#1273's exclusion) | -- | unchanged | -- | -- |
| 62 | `doctor` | - | `DoctorPayload` | payload + envelope | doc | none | P5 | W3 |
| 63 | `install` | - | `InstallPayload` | **not added** | -- | unchanged | -- | -- |
| 64 | `figure sync` | - | `FigureSyncPayload` | payload + envelope | doc | `refused 2` (house block); V 1 `--check` and stale | P7 | W4 |
| 65 | `figure new` | - | `FigureNewPayload` | payload + envelope | doc | `refused 2` | P8 | W6 |
| 66 | `figure look` | - | `FigureLookPayload` | payload + envelope | doc | `not_found 2`, `outside_project 2`, `tool_missing 2` | P7 | W4 |
| 67 | `figure check` | J | `FigureCheckPayload` | today's + envelope | doc | `not_found 2`; `tool_missing 2` | P2 | W3 |
| 68 | `webapp` | - | none | **not added** | -- | unchanged | -- | -- |

**Counts.** 24 have `--json` today: 12 `review` commands (14 document
shapes, since `agenda` and `digest` print another under `--baseline`)
and 12 others, of which `dossier versions` is an array today and an
object after P2 (Q2), so 24 objects.
41 gain it: P5 7, P6 12, P7 7, P8 13, P9 2. Three
are excluded. 24 + 41 + 3 = 68. The webapp's first needs, in the order
of #1261 and #1269: `corpus ledger`, `retrieve search`, `retrieve evidence`
(P5, the #1261 corpus and paper panes, beside `tldr show` and `figures`
which have `--json` already), then the rest of `W3` (P5, P6).

### A2. Where today's code differs from #1280's end state

- **`review.envelope()` and `review.version()`** are in
  `core/review/__init__.py` today and stay there after #1280; #1280's E
  places a `core/envelope.py` "called by `cli/_run.py` when printing
  JSON, never by a builder". This plan moves that call into the builder
  (B2), because a route calls the builder and must get the same payload.
- **`core/review/_emit.py`** (`emit(text=..., payload=...)`, the
  separate callables the issue names) is deleted by #1280's S2c; its
  printing half is `cli/review/_emit.py`.
- **The aids' `_command()` functions** (ten of them, plus
  `recheck_command` twice and `accept_command`) build `command` from
  `as_json` and `write` today; #1280 keeps them, with `record_json`
  (its Q10). P3 replaces all of them with one rule (C).
- **`draft gate`** has no parser today and none after #1280; `--json`
  is parsed by hand in `cli/draft/gate.py` (P5).
- **`exit_code(verb, payload)`** (#1280 B3) can drop its first argument
  once `verb` is in every payload (P2); `dossier versions` has no
  verdict row and returns 0.
- **#1280's J** prints the A2 fields (`written`, `accepted_now`,
  `redline`, `note`, `spec`, `title`, the status fields of
  `.dossiers[0]`) and is MINOR. Q1 recommends moving it here as P0.

## B. The envelope

### B1. The fields and the helper

```python
# chitragupta/core/envelope.py  (standard library only)
class Envelope(TypedDict):
    verb: str      # the command's path in the help tree: "review agenda"
    command: str   # section C's canonical invocation
    version: str   # B5


def version() -> str: ...                     # B5; functools.cache: a pure cache
def envelope(verb: str, command: str) -> Envelope: ...
def enveloped(env: Envelope, payload: Mapping[str, object]) -> dict:
    """`env`'s keys first, then `payload`'s in its own order. Raises
    ValueError when `payload` already holds one of them."""
```

```python
# chitragupta/core/review/__init__.py
class AidEnvelope(Envelope):
    notice: str
    aid: str
    draft: str


def envelope(env: Envelope, draft: Path, aid: str) -> AidEnvelope:
    """notice, aid, verb, draft, command, version: today's fields in
    today's order, with `verb` after `aid` (the issue's example)."""


version = chitragupta.core.envelope.version   # kept: tests and baselines import it
```

`review.envelope()` stops taking a `command` string; it takes the
`Envelope` the builder was given and adds the aid's three fields around
it. `header()` (the Markdown report's opening lines) reads `command` and
`version` from the same `Envelope`, so the `.md` and the `.json` still
name the same invocation (`test_the_report_and_its_payload_record_the_same_command`).

### B2. Where the envelope is attached: in the builder, by a decorator

```python
# chitragupta/core/results.py  (standard library only)
def command(verb: str, invocation: Invocation):
    """Registers `verb` and wraps a builder. On a call it binds the
    arguments (inspect.signature(...).bind, apply_defaults), builds
    `command` from them by section C's rule, and then either passes
    `envelope=` to a builder that files a document (it places the fields
    itself), or returns `enveloped(env, payload)`. A Refusal raised
    inside gets `exc.envelope = env` and propagates."""

REGISTRY: dict[str, list[Callable]]   # verb -> its builders, filled on import


def refusal_document(exc: Refusal) -> RefusalDocument: ...   # section D
```

```python
@results.command("review agenda", INVOCATION)
def build_agenda(draft: Path, *, accept=(), formats=("md", "tex", "pdf"),
                 envelope: Envelope, on_event: OnEvent = ignore) -> AgendaPayload: ...

@results.command("corpus ledger", INVOCATION)
def build_ledger(*, citekey=None, status=None, collection=None,
                 list_all=False, collections=False) -> LedgerPayload: ...
```

Why the builder and not `cli/_run.py`:

- **A route calls the builder** (#1269: "Each route calls the same core
  function the CLI calls"), and its payload must equal the CLI's. If
  `cli/_run.py` added the envelope, the webapp, which may not import
  `cli/`, would need a second copy of the step.
- **Filed documents carry it.** The aids file their `.json` inside the
  builder, and `draft diff` files `.diff.json` whose bytes a test
  compares with the printed document. Both need the envelope before they
  write.
- **The text is unaffected.** `render_text` takes the whole payload and
  reads none of the three fields; #1280's purity check (C8) still holds.

Builders that file a document take `envelope` as a keyword-only
parameter: the eleven aids (two builders each for `agenda` and `digest`),
`draft diff`. Every other builder is wrapped. `init` and `install` are not
decorated (excluded). The census (F1) checks every builder named in a
`cli/` module's `BUILD` or `BUILDS` is registered under that module's
verb.

### B3. Key order in the printed object

| Kind | Order | Documents |
| --- | --- | --- |
| Review aid report | `notice`, `aid`, **`verb`**, `draft`, `command`, `version`, findings as today, then **`notes`** | 14 shapes: the 12 `review` commands, plus `agenda --baseline` and `digest --baseline` |
| Any other object | **`verb`, `command`, `version`**, then the payload's keys in today's order, then **`notes`** | `discover`, `dossier status`, `apply-renames`, `style`, `figures`, `diff`, `figure check`, and every command that gains `--json` |
| Printed with `sort_keys=True` | alphabetical, so `command`, `notes`, `version` and `verb` land where they sort | `spec align`, `unit contract`, `unit status`, `tldr show` |
| Formerly a top-level array | **`verb`, `command`, `version`**, then `dossier_versions` (the old array), then **`notes`** (B4) | `dossier versions` |
| JSON Lines | `kind` first on every line; the terminal object `kind`, then the envelope, then the payload | `corpus sync`, `enrich` |

Recommended: keep `sort_keys` on the four (dropping it would reorder
every existing key, and nothing reads key order); keep `ensure_ascii=False`
on `diff`; every new document uses `indent=2` and the default
`ensure_ascii=True`, which a Windows console can print.

**What inserting the fields does to the 24 documents.** Each gains one
line (`"verb": ...`) per aid document, or three lines for the others, at
a fixed place; no existing line changes in P1 and P2 except, from an
installed wheel, the aids' `version` (B5). Before and after, from the
sample project, with values shortened:

`review agenda content/drafts/dt-overview/survey.md --json`

```json
{
  "notice": "Review aid, not a gate. ...",
  "aid": "agenda",
  "draft": "content/drafts/dt-overview/survey.md",
  "command": "python -m chitragupta.review agenda content/drafts/dt-overview/survey.md --json",
  "version": "7.3.16",
  "sources": {"...": "..."},
  "pass_bound": 3,
  "objective_class_count": 11,
  "items": ["..."],
  "stale_spans": [],
  "accepted": []
}
```

```json
{
  "notice": "Review aid, not a gate. ...",
  "aid": "agenda",
  "verb": "review agenda",
  "draft": "content/drafts/dt-overview/survey.md",
  "command": "python -m chitragupta.review agenda content/drafts/dt-overview/survey.md --json",
  "version": "7.4.0",
  "sources": {"...": "..."},
  "pass_bound": 3,
  "objective_class_count": 11,
  "items": ["..."],
  "stale_spans": [],
  "accepted": [],
  "written": {"md": "...", "tex": "...", "pdf": "...", "json": "..."}
}
```

`written` is #1280's J field (P0). `command` is the same string before
and after here, because the run used the default `--formats`.

`draft dossier status content/drafts/dt-overview/survey.md --json`

```json
{
  "dossiers": [
    {
      "name": "dt-overview/survey",
      "dossier": "content/dossiers/dt-overview/survey",
      "draft": "content/drafts/dt-overview/survey.md",
      "corpus_available": true,
      "recorded": [5, "ded95cf5e89c"],
      "current": [5, "ded95cf5e89c"],
      "drifted": false,
      "missing": {},
      "unresolved_collections": [],
      "renamed": {},
      "candidates": [],
      "reconsider": [],
      "unconsidered": 0
    }
  ]
}
```

```json
{
  "verb": "draft dossier status",
  "command": "python -m chitragupta.draft dossier status content/drafts/dt-overview/survey.md --json",
  "version": "7.4.0",
  "dossiers": [
    {
      "name": "dt-overview/survey",
      "...": "the same thirteen keys, then #1280's status fields (J)"
    }
  ]
}
```

`.dossiers[0]` does not move, so `draft-reviser` reads what it read.
`--all` gives the same envelope with `command` ending `status --all
--json`.

### B4. The two awkward documents

Both decided by the owner on 2026-11-30, each as a named exception to
decision 8 or decision 1, shipped as PATCH in P2.

**`draft dossier versions --json` printed a top-level array** (Q2). No
field can be added to an array, so it is wrapped:

```json
{
  "verb": "draft dossier versions",
  "command": "python -m chitragupta.draft dossier versions content/drafts/dt/survey.md --json",
  "version": "…",
  "dossier_versions": [
    { "number": 1, "label": "shorten §4", "…": "…" },
    { "number": 2, "label": "sent to supervisor", "…": "…" }
  ],
  "notes": []
}
```

With no snapshots, `dossier_versions` is `[]`. The key is not
`versions`, which would sit next to `version` (the chitragupta
version) and read as its plural (owner, 2026-11-30). A reader that did `listed[0]`
now does `listed["dossier_versions"][0]`. The only reader is
`test_dossier_versions.py:348-371`, which P2 edits; no skill, hook,
script or doc example parses it. Rejected: (a) leaving the array as the
one document with no envelope, a permanent exception in F1, the docs
and #1276; (c) a second flag (`--json-object`), a second spelling of
`--json` for good. The census (F1) has no exemptions.

**`draft dossier status <draft>`: text exited 1 with no dossier, `--json`
exited 0** (Q10). #1280 (its Q3) makes one builder and keeps the
difference as `0 if as_json else exit_code(...)`. This issue removes it:
with no dossier, **both modes exit 1**. That is what decision 6 gives a
missing artefact under `--json`: a document on stdout and the text
mode's exit code. `--all` still exits 0 always. In P2:

- `verdicts.exit_code(payload)` takes no mode; the `as_json` branch and
  its pinning test go. F8 fails on any mode-dependent row.
- The `--json` tests that assert 0 for a missing dossier assert 1.
- `docs/CLI.md:714-719` drops "but only without `--json`, which exits 0
  either way"; `status <draft> >/dev/null` now tests for a dossier in
  both modes.
- `draft-reviser`'s `references/re-grounding.md` R2 ("`--json` returns an
  almost-empty entry and still exits 0") says it exits 1, and that the
  payload's `recorded: false` is still the thing to branch on. The file
  exists once: the `.agents/` and `.opencode/` skill copies point at
  `.claude/skills/draft-reviser/references/`. A skill edit needs a bench
  run (DEVELOPER-AGENTS.md); P2 records it.
- The webapp's "no dossier yet" view receives the document with exit 1,
  as it does every refusal (D).

### B5. `version`

Today two functions disagree, in opposite places (run, see "How this
was measured"):

| Where it runs | `review.version()` (aids' `version`, report headers) | `__main__._version()` (`chitragupta --version`) |
| --- | --- | --- |
| a checkout, no installed distribution | `7.3.16` (reads `pyproject.toml` beside the package) | `unknown` |
| an installed wheel | **`unknown`** (no `pyproject.toml` ships) | `7.3.16` (`importlib.metadata`) |

So every review-aid document a `pip install`ed chitragupta has ever
written says `"version": "unknown"`, its Markdown header says
`chitragupta unknown`, and the verbatim and digest baselines' series
check (`_baseline._series`) is off for every installed user.

Recommended `core/envelope.version()`, first answer wins:

1. `pyproject.toml` in `config.shipped()` (the checkout root) **if** its
   `[project].name` is `chitragupta-cli`; the name check keeps a stray
   `pyproject.toml` another wheel dropped into `site-packages` from
   naming the wrong project.
2. `importlib.metadata.version("chitragupta-cli")`.
3. `"unknown"`.

From a checkout every value stays byte-identical, so no test changes;
from a wheel the aids' `version` becomes the real one, a fix listed in
P1's description and the release notes. Old baselines that say
`unknown` still pass the series check (`_series` treats it as no
series). `__main__._version()` is left alone: it must stay importable
without `core/`, and `--version` is not a payload (Q12).

### B6. `notes`: what text mode writes to stderr

Owner, 2026-11-30: a `--json` reader must not have to read stderr to
learn that its query was rewritten or the ledger was missing. Two runs
on the sample project, today:

- `draft gate` with no ledger writes `WARNING: No ledger at ... Every
  citekey will be reported as unknown.` on stderr; the verdict on
  stdout does not say why every key failed.
- `draft retrieve search 'DT synchronisation of a twin'` writes
  `[note] acronym expansion added: dt -> digital` (indented two spaces)
  on stderr; a skill parsing stdout never learns its query was
  expanded.

```python
# chitragupta/core/results.py, extended
class Noted(TypedDict):
    notes: list[str]   # each `Notice` with channel "note", text verbatim
```

- **Collected in the decorator, not in `cli/_run.py`**, for B2's reason:
  a route must get the same document. `results.command()` wraps the
  builder's call in a sink that records every `notice` whose `channel`
  is `"note"` and forwards every event to the caller's sink
  (`events.current()`, #1280 S2c). So text mode still prints each note
  on stderr when it is emitted, in today's order, and the payload ends
  with the same lines in the same order.
- **Last key, always present**, `[]` when nothing was noted, so a reader
  never tests for it. A filed `.json` (the aids, `draft diff`) carries it
  too; the decorator passes it to a builder that files, beside
  `envelope`. A refusal raised inside gets `exc.notes`, and the refusal
  document (D1) ends with it.
- **Strings, not objects.** The text is the line exactly as stderr shows
  it, leading spaces included. Objects (`channel`, `text`) would carry a
  channel nothing reads; changing a string to an object later is a
  MAJOR, so the choice is made now and is strings.
- **Text mode is unchanged.** `render_text` never reads `notes` (C8's
  purity check gains it as a key the renderer must not need).
- **`report` notices are not notes.** They are part of the answer and
  already in the payload or printed on stdout; only `"note"` (today's
  stderr) is collected.
- **JSON Lines needs none.** `corpus sync` and `enrich` already put
  every `notice` on its own line (E1); their terminal object has no
  `notes`.

**Log records stay on stderr, for now.** `logging_setup`'s console
handler writes WARNING and ERROR records (and the `[k/N]` INFO line)
to stderr, and `logs/pipeline.log` keeps them all. Only `corpus sync`
and `enrich` configure it, and their records already reach the console
there; no one-document command logs to the console today. Keeping them
out of `notes` costs:

- a `--json` reader of sync or enrich sees a warning only on stderr;
- a webapp request's warnings go to the server's terminal, not the
  response;
- the logging module is process-global, so records from two concurrent
  requests interleave on that terminal with nothing to tell them apart.

None of these breaks a parser: stderr never mixes into the stdout
document. **Moving them in later is additive and needs no core change.**
The core already logs through `logger.warning(...)` only. A
`NoteHandler(logging.Handler)` in `core/events.py` whose `emit` calls
`events.note(self.format(record))` turns each record into a note in
whatever sink is current, and the per-request sink is a `ContextVar`,
so records attach to the request that logged them. Installing it on the
`chitragupta` logger inside `results.command()`, with the console
handler filtered out for that call so a line is not printed twice, puts
log records into `notes` for the CLI and the webapp at once. That is an
added string in an existing list, so a PATCH, not a MAJOR (decision 8).
Q16.

## C. `command`, canonical

### C1. The rule

`command` is the invocation that reproduces the document it is in,
built by `core/invocation.py::canonical(invocation, arguments)` from the
typed arguments the builder was called with. With `version`, it says
which defaults applied.

1. **Words.** `python -m chitragupta.<group>` and then the rest of the
   verb: `python -m chitragupta.review verbatim scan`,
   `python -m chitragupta.doctor`. Every group and top-level command has
   a `python -m chitragupta.<name>` module today (the shims), and it is
   the form the aids already record and the skills already document.
2. **Positionals**, in the parser's order. A path is
   `str(Path(value))` of what the caller passed: relative stays
   relative, absolute stays absolute, as every aid records it today and
   as the payload's own `draft` field does. A list (`nargs="+"`) is one
   word per value, in the order given.
3. **Options**, in the parser's declaration order (not the order typed):
   - a `store_true` flag appears, bare, when true;
   - an `append` option appears once per value, in the order given;
   - an option whose default is a **literal** fixed by this version
     (`--k 5`, `--gap 1`, `--formats md,tex,pdf`, and `verbatim scan
     --min-run 8`, a code constant the builder resolves) is left out
     when the value equals it, since `version` names the default (owner,
     2026-12-01, for `--min-run`: P3 wrote it always);
   - an option whose default is **read from `config.toml` at run time**
     is always written, with the value used, because another project's
     config would give another answer (no option today);
   - `None`, `False` and empty lists are left out.
4. **`--json` last**, always: the command that printed this document.
5. **Quoting** by `shlex.join`, as today.
6. **One document, one command.** Where a run writes two documents, each
   names the run that reproduces it: `agenda --baseline` prints a
   comparison whose `command` has `--baseline B`, and files a report whose
   `command` has neither `--baseline` nor `--accept` (it is the next
   baseline, so it must name a regenerating run, as today). `--accept`
   is a one-time write, recorded in the acceptance file's own envelope,
   which is not a payload and does not change (`accept_command`).

Each builder module declares its `INVOCATION`:

```python
INVOCATION = Invocation(
    "review verbatim scan",
    Positional("draft", kind="path"),
    Option("min_run", "--min-run", kind="int", config_default=True),
    Option("gap", "--gap", kind="int", default=1),
    Option("limit", "--limit", kind="int"),
    Flag("write", "--write"),
    Option("formats", "--formats", kind="csv", default=("md", "tex", "pdf")),
)
```

The core cannot read the argparse parser (it may not import `cli/`), so
the declaration is a copy; F4 makes it a checked one: it walks every
leaf's parser and fails when an `INVOCATION`'s flags, their order,
their literal defaults or its positionals differ, and when a builder
parameter is neither in it nor in the fixed set of non-argument
parameters (`envelope`, `on_event`, `configure_logging`).
`config_default` cannot be checked against the parser (its default is
`None`); a reviewer checks it, and P3's description lists every option
marked so, with the `config` key each reads.

### C2. Shown on five shapes

| Typed | Canonical `command` |
| --- | --- |
| `chitragupta corpus ledger --status parsed --json` | `python -m chitragupta.corpus ledger --status parsed --json` |
| `cg draft retrieve search "digital twin" --unit passage --k 10` (the webapp passes the same typed arguments) | `python -m chitragupta.draft retrieve search 'digital twin' --k 10 --unit passage --json` (`--chars 500` is the default and left out; parser order puts `--k` first) |
| `chitragupta review coverage content/drafts/dt/survey.md --write --query "digital twin" --query composability` | `python -m chitragupta.review coverage content/drafts/dt/survey.md --query 'digital twin' --query composability --write --json` (today: `... --query composability --k 5 --write`) |
| `chitragupta review verbatim scan content/drafts/dt/survey.md --write`, default floor 8 | `python -m chitragupta.review verbatim scan content/drafts/dt/survey.md --write --json` (today: `... --min-run 8 --gap 1 --write`) |
| `chitragupta draft gate content/drafts/a.md content/drafts/b.md --json` | `python -m chitragupta.draft gate content/drafts/a.md content/drafts/b.md --json` |
| `chitragupta draft dossier prune content/drafts/s.md --apply --citekey b_2024 --citekey a_2023` | `python -m chitragupta.draft dossier prune content/drafts/s.md --citekey b_2024 --citekey a_2023 --apply --json` |
| `chitragupta draft render content/drafts/s.md --fragment --format tex` | `python -m chitragupta.draft render content/drafts/s.md --format tex --fragment --json` |

### C3. Every command's template

Generated from the parsers (`.p1275/tools/templates.py`). `[...]` is
left out by C1's rule; `V...` a list; every template ends `--json`.

| Command | Template |
| --- | --- |
| `corpus sync` | `python -m chitragupta.corpus sync [--reparse] [--remove-stale]` |
| `corpus ledger` | `python -m chitragupta.corpus ledger [--list] [--status V] [--citekey V] [--collection V] [--collections]` |
| `corpus topics` | `python -m chitragupta.corpus topics [--topic V]` |
| `corpus discover` | `python -m chitragupta.corpus discover <phrase>... [--paper V] [--why V] [--groups V] [--compare V...] [--hops V] [--clusters] [--inflation V] [--path V] [--family V] [--out V] [--k V] [--html V] [--origins V] [--app V]` |
| `draft gate` | `python -m chitragupta.draft gate <file>...` |
| `draft dossier init` | `python -m chitragupta.draft dossier init <draft> [--genre V] [--outline]` |
| `draft dossier status` | `python -m chitragupta.draft dossier status [<draft>] [--all]` |
| `draft dossier mark-revision` | `python -m chitragupta.draft dossier mark-revision <draft> [--label V]` |
| `draft dossier apply-renames` | `python -m chitragupta.draft dossier apply-renames <draft>` |
| `draft dossier snapshot` | `python -m chitragupta.draft dossier snapshot <draft> [--label V]` |
| `draft dossier versions` | `python -m chitragupta.draft dossier versions <draft>` |
| `draft dossier stamp` | `python -m chitragupta.draft dossier stamp <draft>` |
| `draft dossier sections` | `python -m chitragupta.draft dossier sections <draft> [--citekeys] [--write]` |
| `draft dossier prune` | `python -m chitragupta.draft dossier prune <draft> [--citekey V]... [--apply]` |
| `draft dossier outline` | `python -m chitragupta.draft dossier outline <draft> [--check]` |
| `draft dossier brief` | `python -m chitragupta.draft dossier brief <draft> <citekeys>... [--section V] [--check]` |
| `draft dossier set-language` | `python -m chitragupta.draft dossier set-language <draft> <language>` |
| `draft dossier acronyms-suggest` | `python -m chitragupta.draft dossier acronyms-suggest <draft> [--apply]` |
| `draft dossier check-evidence` | `python -m chitragupta.draft dossier check-evidence <draft> [--score]` |
| `draft dossier list` | `python -m chitragupta.draft dossier list` |
| `draft dossier export` | `python -m chitragupta.draft dossier export <names>... [--out V] [--with-rendered]` |
| `draft dossier restore` | `python -m chitragupta.draft dossier restore <archive> [--force]` |
| `draft retrieve search` | `python -m chitragupta.draft retrieve search <query> [--k V] [--chars V] [--unit V] [--collection V] [--y-prev V] [--log V] [--origin V]` |
| `draft retrieve evidence` | `python -m chitragupta.draft retrieve evidence <query> [--citekey V] [--chars V] [--windows V] [--log V] [--origin V]` |
| `draft references` | `python -m chitragupta.draft references <input> [--heading V]` |
| `draft evidence` | `python -m chitragupta.draft evidence <input> [--format V] [--output-dir V]` |
| `draft render` | `python -m chitragupta.draft render <input> [--format V] [--documentclass V] [--fontsize V] [--papersize V] [--margin V] [--csl V] [--output-dir V] [--fragment] [--index-terms V] [--no-collapse-citations]` |
| `draft style` | `python -m chitragupta.draft style <draft>... [--language V]` |
| `draft spec init` | `python -m chitragupta.draft spec init <book> [--title V] [--author V]` |
| `draft spec show` | `python -m chitragupta.draft spec show <book> [--unit V]` |
| `draft spec sign` | `python -m chitragupta.draft spec sign <book> [--by V]` |
| `draft spec status` | `python -m chitragupta.draft spec status <book>` |
| `draft spec align` | `python -m chitragupta.draft spec align <book>` |
| `draft spec seed` | `python -m chitragupta.draft spec seed <book> [--genre V] [--dry-run]` |
| `draft unit contract` | `python -m chitragupta.draft unit contract <book> <unit> [--source V]...` |
| `draft unit accept` | `python -m chitragupta.draft unit accept <book> <unit> [--source V]...` |
| `draft unit status` | `python -m chitragupta.draft unit status <book>` |
| `draft registry build` | `python -m chitragupta.draft registry build <book> [--glossary V] [--notation V] [--index V]` |
| `draft registry index` | `python -m chitragupta.draft registry index <book> [--idx V]` |
| `draft registry check` | `python -m chitragupta.draft registry check <book>` |
| `draft registry excerpt` | `python -m chitragupta.draft registry excerpt <book> <unit>` |
| `draft tldr write` | `python -m chitragupta.draft tldr write <citekey>` (the summary arrives on stdin and is not part of the command) |
| `draft tldr show` | `python -m chitragupta.draft tldr show <citekey>` |
| `draft figures` | `python -m chitragupta.draft figures <citekey>` |
| `draft diff` | `python -m chitragupta.draft diff <draft> [--against V] [--format V]` |
| `review provenance` | `python -m chitragupta.review provenance <draft> [--formats V]` |
| `review verbatim overlap` | `python -m chitragupta.review verbatim overlap <draft> <citekey> [--n V]` |
| `review verbatim scan` | `python -m chitragupta.review verbatim scan <draft> [--min-run V] [--gap V] [--limit V] [--write] [--formats V]` |
| `review verbatim recheck` | `python -m chitragupta.review verbatim recheck <draft> --baseline V` |
| `review verbatim locate` | `python -m chitragupta.review verbatim locate <citekey> <phrases>...` |
| `review coverage` | `python -m chitragupta.review coverage <draft> --query V... [--k V] [--write] [--formats V]` |
| `review synthesis` | `python -m chitragupta.review synthesis <draft> [--unit V] [--write] [--formats V]` |
| `review figure` | `python -m chitragupta.review figure <draft> [--write] [--formats V]` |
| `review uncited` | `python -m chitragupta.review uncited <draft> [--genre V] [--write] [--formats V]` |
| `review quotation` | `python -m chitragupta.review quotation <draft> [--write] [--formats V]` |
| `review agenda` | `python -m chitragupta.review agenda <draft> [--formats V] [--baseline V]` (`--accept` never: C1.6) |
| `review support` | `python -m chitragupta.review support <draft> [--write] [--formats V]` |
| `review union` | `python -m chitragupta.review union <draft> [--write] [--formats V]` |
| `review digest` | `python -m chitragupta.review digest <draft> [--formats V] [--baseline V]` |
| `enrich` | `python -m chitragupta.enrich [--target V] [--stages V] [--for-draft V]` |
| `doctor` | `python -m chitragupta.doctor` |
| `figure sync` | `python -m chitragupta.figure sync <paths>... [--check]` |
| `figure new` | `python -m chitragupta.figure new <figures_dir> <name> [--layout V]` |
| `figure look` | `python -m chitragupta.figure look <figure> [--draft V] [--output-dir V]` |
| `figure check` | `python -m chitragupta.figure check <figure> [--page V] [--width V] [--layout V]` |

### C4. What changes in the 24 existing documents

Only the aids carry `command` today; the other eleven objects gain it.

| Document | Today | Canonical (P3) |
| --- | --- | --- |
| `provenance` | `provenance <d>` + `--json` only when printed | + `--formats F` when not default; `--json` always |
| `verbatim scan` | `scan <d> --min-run N --gap G [--limit L] [--write] [--json]` | `--gap` only when not 1; + `--formats`; `--json` last |
| `verbatim recheck` | `recheck <d> --baseline B --json` | unchanged |
| `coverage` | `coverage <d> --query Q... --k K [--json] [--write]` | `--k` only when not 5; `--write` before `--json`; + `--formats` |
| `synthesis`, `uncited` | `<aid> <d> [--unit U \| --genre G] [--json] [--write]` | `--write` before `--json`; + `--formats`; `--json` always |
| `figure`, `quotation`, `support`, `union` | `<aid> <d> [--json] [--write]` | as above |
| `agenda` (report, printed and filed) | `agenda <d>` + `--json` only when printed | + `--formats F` when not default; `--json` always |
| `agenda --baseline` (printed) | `agenda <d> --baseline B --json` | + `--formats F` when not default |
| `digest` (report) | `digest <d> [--formats F]`, never `--json` | + `--json` |
| `digest --baseline` (printed) | `digest <d> --baseline B --json` | + `--formats F` when not default |
| the other eleven objects | no `command` | added (P2) |

The visible effect: a filed `.json` names the same command whether the
run printed text or JSON, which it does not today (`--json` appears in
it only when the filing run printed JSON). The Markdown report's
`- Command:` line changes with it, since `header()` reads the same value.

**Who depends on the old value.** No module, skill, hook or agent
reads a payload's `command` (grep of `chitragupta/`, `.claude/`,
`.agents/`, `.opencode/`, `.codex/`). Tests do. These pin a value the
rule changes, or call a function P3 deletes, and are edited in P3, each
listed in its description with before and after:

- `test_review_claim_support.py:547` (`--json` absent under `--write`);
- `test_review_agenda.py:2375` (the filed bare command, exact) and
  `:2157` (compares with `_recheck.recheck_command`, deleted);
- `test_review_digest.py:423` and `:520` (exact, no `--json`);
- `test_verbatim_check.py`'s `TestScanCommand` (`scan_command`, deleted;
  `--min-run 8 --gap 1` exact at `:1532`);
- the payload-function unit tests that pass a `command` string
  (`test_review.py:268`, `test_review_agenda.py:2649`,
  `test_review_digest.py:164`), which take an `Envelope` instead.

The rest hold under the rule: `--json`, `--write`, `--limit 1`,
`--unit paragraph`, `--genre tutorial`, both `--query` values and
`--k 3` present (`test_review_uncited.py:396`,
`test_verbatim_check.py:1915`, `test_review_claim_support.py:512`,
`test_review_synthesis.py:328`, `test_citation_coverage.py:229`,
`test_review_digest.py:488`), and `--baseline` and `--accept` absent
from a filed report (`test_review_agenda.py:2374`, `:3059`,
`test_review_digest.py:497`).

**Additive or breaking?** Recommended: **neither MAJOR nor a new
field: a corrected value, PATCH within this MINOR series.** Decision 8
names removing, renaming, retyping and renesting; this keeps the name,
type and place, and keeps the meaning ("an invocation that reproduces
this document"), which today's values fulfil only partly (the filed
report of a text run omits the `--json` the document needs). No program
reads it. Its cost is that a person diffing a filed `.json` across this
release sees the line change, as `version` changes in every release.
The release notes say so (G4).

## D. Refusals under `--json`

### D1. The document

```json
{
  "verb": "review agenda",
  "command": "python -m chitragupta.review agenda content/drafts/nope.md --json",
  "version": "7.4.0",
  "refusal": {
    "reason": "not_found",
    "message": "No such draft: content/drafts/nope.md",
    "exit_code": 1
  },
  "notes": []
}
```

```python
# chitragupta/core/refusals.py, extended
class Refusal(Exception):
    REASON: ClassVar[str] = "refused"      # one constant per class
    exit_code: int = 1
    http_status: ClassVar[int] = 422
    envelope: Envelope | None = None       # set by results.command()


class RefusalBody(TypedDict):
    reason: Literal["refused", "not_found", "outside_project", "usage",
                    "conflict", "tool_missing", "writer_busy",
                    "command_removed", "no_ledger", "stale_ledger",
                    "unreadable_ledger"]
    message: str      # str(exc): the sentence text mode prints, no prefix
    exit_code: int


class RefusalDocument(Envelope):
    refusal: RefusalBody
    notes: list[str]                       # B6
```

- **One shape for every command**, the aids included: a refusal is not
  an aid report, so it has no `notice`, `aid` or `draft`. A reader tells
  a refusal from a result by the presence of `refusal`; no payload has
  that key (F1 checks), and a top-level `kind` would collide with `unit
  contract`'s.
- **`reason`** is the `REASON` of the nearest class that declares one:
  #1280's subclasses (`DossierError`, `SpecError`, `MissingBinary`, ...)
  inherit their base's. `http_status` is the webapp's and stays off the
  document. The same function, `results.refusal_document(exc)`, builds
  the CLI's stdout and the webapp's error body.
- **`exit_code`** is the instance's, so the sites that exit 2 or 3 today
  (figure's 2, `gate`'s and `ledger`'s 3, #1302's 2) stay as they are.
- **`command`** is canonical from the typed arguments, which exist before
  the builder runs; the decorator attaches the envelope to the exception.

### D2. What goes where

| Mode | stdout | stderr | exit |
| --- | --- | --- | --- |
| text | as today: nothing, or the sentence for the six commands that print refusals on stdout (`render`, `enrich`, `stamp`, `prune`, `check-evidence`, `status`) | as today, with each command's `REFUSALS` prefix (#1280 B2) | unchanged |
| `--json` | the refusal document, `indent=2`, and nothing else | the same sentence with the same prefix as text mode, whatever stream text mode uses | unchanged |
| `--json`, JSON Lines | any events already written, then the refusal document as one line with `"kind": "refusal"` first | as above | unchanged |

Not refusals, and unchanged under `--json`:

- **A command line argparse cannot read** (a missing positional, an
  unknown flag): usage on stderr, exit 2, empty stdout. The typed
  arguments do not exist, so neither does a canonical `command`, and the
  webapp never produces one. Q6.
- **A verdict** (gate failed, problems found): the payload, with the
  verdict's code.
- **A missing artefact that is a view**: `corpus ledger` with no ledger
  is the `no_ledger` view at exit 0; `dossier status --json` with no
  dossier is the near-empty entry at exit 0 (B4).
- **A failed extra write after the answer**: `discover --out`'s failure is
  #1280's `out_error` field with a verdict of 1, since the view is the
  answer.
- **An uncaught exception** is a bug: a traceback on stderr, exit 1, as
  today (one-document commands; JSON Lines adds a terminal line, E5).

### D3. The four past drift cases, after

| Issue | What drifted | Why it cannot recur |
| --- | --- | --- |
| #580 | `discover --out` failure printed prose on stdout under `--json` | No `core/` module can write to stdout (S14's hard rule); `cli/` writes stdout in one place, `cli/_run.py`, which under `--json` writes exactly one document (F5's scan, F6's per-verb run). The failure is `out_error` in the payload |
| #587 | `discover --html` ignored `--json` and printed `written: ...` | A write's result is a payload field (decision 5), and `_run` picks JSON or text for the whole payload; no verb module decides its own output mode (F5) |
| #594 | refusals ignored `--json`: a sentence on stdout | Refusals leave the core as exceptions, and the only `except Refusal` that prints is `_run`'s, which honours `--json` for every verb; F6 raises each `Refusal` class from each verb's builder and parses stdout |
| #331 | a status spelled `uncited_candidate` in JSON and `uncited_candidates` in the property and text | The text is rendered from the payload's value, so it prints the spelling the JSON holds; and F7 fails on a status string literal written anywhere but its constant |

## E. JSON Lines: `corpus sync` and `enrich`

### E1. Lines

Every line is one JSON object, `json.dumps(obj)` with no indent, written
with **one** `sys.stdout.write(text + "\n")` and a flush, so a signal
handler cannot split it and a pipe reader gets it at once. Every line
has `kind` first.

| Line | When | Fields |
| --- | --- | --- |
| `start` | first, before the lock is taken | `kind`, `verb`, `command`, `version` |
| events | while it runs, in emission order | `kind` and the event's fields, exactly #1280's `TypedDict`s (B4, B8) |
| terminal | last, exactly once | `kind` ∈ `result`, `refusal`, `interrupted`, `error`, then as below |

Terminal lines:

- `{"kind": "result", "verb", "command", "version", ...payload}`: the
  builder's payload with `kind` first, so the final object is the
  one-document payload plus one field. Its exit code is the verdict's.
- `{"kind": "refusal", "verb", "command", "version", "refusal": {...}}`:
  D1's document with `kind` first (`writer_busy` exit 2 when the lock is
  held, which #1271 shows as the CLI's own refusal).
- `{"kind": "interrupted", "detail": "..."}`: SIGINT (E4), exit 130.
- `{"kind": "error", "message": "..."}`: an uncaught exception; the
  traceback still goes to stderr, exit 1 as today.

A consumer reads lines until one has a terminal `kind`. Neither payload
has a field named `kind`, and F9 fails if one gains it.

### E2. Event kinds

**`corpus sync`**, from #1280's B8: `notice` (`channel`, `text`),
`bib_reading`, `bib_found`, `parsing` (`count`, `workers`), `parsed`
(`citekey`), `no_pdf`, `stale`, `pruned` (`citekey`, `detail`),
`interrupted`. This issue adds **`progress`** (`done`, `total`,
`citekey`, `outcome`): emitted where the `[k/N]` log line is written
today, on the main thread's commit callback, so #1271 can draw a bar
during the pool, when no other event arrives for minutes. Text mode
renders nothing for it: the `[k/N]` line stays a log record on stderr,
byte for byte.

**`enrich`**, from #1280's S4 (names fixed there; this plan requires
only that each is typed): the target and corpus lines, a stage's start,
per-document progress (docling's `[k/N]`, `embed_index`'s partial-line
counter), a stage's result (`status`, `detail`), and `notice`. Where S4
leaves a progress line as a `notice` with text, P9 types it as
`progress` (`stage`, `done`, `total`, `item`): #1271 relays lines
without parsing log text, so anything it acts on must be a field.
`notice` stays for prose a person reads (warnings), shown verbatim.

### E3. Ordering

- Lines are written in emission order. Every emit site runs on the main
  thread (#1280 B4 pins it), so no two lines interleave.
- **`progress` lines arrive in completion order**, which differs from run
  to run under a pool; `parsed` lines arrive in bib order after the pool,
  as their text does today. A consumer keys by `citekey`, never by
  position. Everything except `progress` order and the result's
  `parse_elapsed` is reproducible across runs over unchanged inputs.
- The final object is written after every event.

### E4. stderr, the log file, and SIGINT

- **stderr** keeps what the console log handler writes today (WARNING,
  ERROR and the `[k/N]` INFO records) and the refusal sentence; nothing
  else. A `notice` is a line on stdout, never duplicated on stderr.
- **`logs/pipeline.log`** is unchanged: `say()` already logs file-only
  (#1280 B4).
- **SIGINT during the worker pool**: `pdf_text/_interrupt`'s handler
  emits `interrupted` (#1280), which the JSON renderer writes as the
  terminal line with one write and a flush, then terminates the workers
  and `os._exit(130)` as today. The ledger keeps every committed document;
  the writer lock dies with the process.
- **SIGINT outside the pool** raises `KeyboardInterrupt`; under `--json`
  the runner catches it, writes `interrupted` and exits 130 (text mode
  keeps today's traceback).
- **SIGTERM, SIGKILL** end the process with no terminal line. #1271's
  runner treats end of stream without a terminal line as "stopped", by
  its exit status; its own shutdown path (SIGINT, grace, SIGTERM) gets a
  terminal line in the common case.
- **Windows** has no SIGINT to a process group (#1271's own question);
  the stream's shape does not depend on it. Lines end in `\r\n` on a
  Windows console in text mode; a consumer strips the line ending, which
  `json.loads` tolerates anyway.

### E5. Checked against #1271

| #1271 needs | Here |
| --- | --- |
| "progress events while they run, then one final result object" | events, then exactly one terminal line, `result` on success |
| relay each line as one SSE event "without parsing log text" | every line is an object with `kind`; progress is typed (`progress`) |
| "the page says so using the CLI's own exit-2 refusal" | `refusal` line, `reason: writer_busy`, exit 2 |
| cancel with SIGINT | `interrupted` terminal line, exit 130 |
| a reloaded page catches up from a bounded buffer | lines are self-contained; the runner numbers them as SSE ids |
| events validated by generated validators (#1276) | one `TypedDict` per kind, unioned on the builder's `on_event` annotation |

## F. Tests that make drift impossible by construction

Placement follows `tests/test_import_direction_scan.py`: `tests/core/`
imports neither `cli` nor `webapp`; `tests/cli/` may import `core` and
`cli`; `tests/feature-parity/` may import all three and is #1269's (no
route exists yet, so this issue adds none there).

| # | Test | Where | Fails when |
| --- | --- | --- | --- |
| F1 | `test_json_census.py` | `tests/cli/` | it walks the leaves (HELP plus every parser's subparsers, as #1280's census does; `HELP` alone misses 38 modes) and a leaf outside `{init, install, webapp}` lacks `--json` (`draft gate` checked by running it); a leaf has no registered builder, or a builder is registered under a verb that is not a leaf; a payload `TypedDict` declares `refusal`, or a JSON Lines payload declares `kind`; a leaf is exempt from the envelope |
| F2 | `test_render_text_signatures.py` (#1280's C8 census, kept) | `tests/cli/` | a `render_text` takes anything but one parameter annotated with its builder's return type |
| F3 | `_same_dict.py` helper and its census | `tests/cli/` | `assert_same_dict(verb, argv, fixture)` runs one fixture in text and `--json` mode and asserts `render_text(json.loads(json_out)) == text_out`; the census fails when a leaf has no test calling it (scanned statically from `tests/cli/`) |
| F4 | `test_invocation_matches_parser.py` | `tests/cli/` | an `INVOCATION`'s positionals, flags, flag order or literal defaults differ from its parser, or a builder parameter is unaccounted for (C1) |
| F5 | `test_one_printing_path.py` (AST scan) | `tests/cli/` | anything under `chitragupta/cli/` other than `_run.py` and the help modules calls `print`, `json.dump(s)` or writes `sys.stdout`/`sys.stderr` |
| F6 | `test_json_refusals.py` | `tests/cli/` | for each leaf and each `Refusal` class, with the builder replaced by one that raises it (wrapped by the same decorator): stdout is not exactly one parseable document with `refusal.reason == cls.REASON`, or the exit code is not the exception's; and with a builder returning a fixed payload, stdout is not `json.dumps(enveloped(...), indent=2)` |
| F7 | `test_status_vocabulary_scan.py` | `tests/cli/` | the vocabulary is every string in a `Literal[...]` reachable from a registered builder's return type (`typing.get_type_hints`, recursively); the scan fails on any such string written as a literal in `chitragupta/core/` or `chitragupta/cli/` outside a `Literal[...]`, a module-level constant assignment or a docstring; and on a label table in `cli/` keyed by one `Literal`'s constants whose keys are not exactly that `Literal`'s values |
| F8 | `test_exit_codes.py` (#1280's verdict census, extended) | `tests/cli/` | a verb returns non-zero without a verdict row; an exit code depends on `--json` (B4) |
| F9 | `test_sync_json_lines.py`, `test_enrich_json_lines.py` | `tests/cli/corpus/`, `tests/cli/` | a line does not parse, lacks `kind`, has a `kind` outside the event union; the first is not `start`; there is not exactly one terminal line, last; a SIGINT run (POSIX only, a subprocess with a planted slow document) does not end in `interrupted` with 130 |
| F10 | `test_envelope.py`, `test_invocation.py`, `test_refusal_document.py` | `tests/core/` | `version()`'s three sources in order (a planted foreign `pyproject.toml` is ignored); two calls give equal bytes (no clock); `enveloped` refuses a colliding key; C2's rows; the key orders of B3 |

F3 is the issue's "text and JSON come from the same dict"; F2, F5 and F6
are what make a second computation impossible to write, not merely
untested. A run-twice comparison remains only in the PR proofs (G3).

## G. The PR sequence

### G1. The slices

Starts after #1280's S14. Each PR is green alone at 100% line and branch
coverage on Linux and Windows, and runs the OpenCodeReview plugin and
the docs sweep of the shipping cycle.

| PR | Commands | Work | Tests | Docs, skills | Files, roughly | Bump |
| --- | --- | --- | --- | --- | --- | --- |
| P0 (#1280's J, Q1) | the A2 commands of #1280 | remove the `NOT_YET_PRINTED` tuples, so `written`, `accepted_now`, `redline`, `note`, `spec`, `title` and the status fields print | the JSON tests gain the fields | `docs/CLI.md`, `docs/AGENDA.md` field lists | 15 | PATCH |
| P1 envelope, aids | the 12 `review` commands (14 shapes) | `core/envelope.py`, `core/results.py` (decorator, registry), `core/invocation.py` (types only, rule in P3), `review.envelope` extension, `version()` (B5), the aids' builders decorated, `verb` inserted, `notes` collected (B6), the filed `.json` too (Q3) | F10 (envelope part), F1 skeleton (shrinking exemption set of 41 verbs), F3 helper and its 24 uses | `docs/CLI.md`: a "Structured output" section (envelope table, key order, two shapes); `AGENDA.md`, `AUTO-IMPROVEMENT.md` (they name `review.envelope()`) | 40 | PATCH |
| P2 envelope, the rest | the other 11 objects and `dossier versions` | decorate their builders; `dossier versions` wrapped as `dossier_versions` (Q2); `exit_code(payload)` with no mode, `dossier status` exits 1 under `--json` with no dossier (Q10); `discover` gains `view` (Q9) | F8; the `versions` and `status` tests edited (B4) | `docs/CLI.md` per command and its exit-code paragraph; `draft-reviser` R2 and its copies, with a bench run (B4) | 30 | PATCH |
| P3 canonical `command` | all 24 objects | `canonical()`; every builder's `INVOCATION`; delete the ten `_command()`s, `recheck_command` twice, `scan_command`; mark the `config_default` options (listed) | F4; F10 (C2's rows); the edited assertions of C4, listed | `docs/CLI.md` defines `command`; `REVIEWER-COPY.md` if it quotes one | 35 | PATCH |
| P4 refusals under `--json` | the 24 | `refusal_document` (ending with `exc.notes`, B6); `_run`'s `--json` path; `REASON` constants | F6 for the 24; F5 | `docs/CLI.md`: the refusal document and D2's table | 20 | PATCH |
| P5 `--json`, webapp first | `corpus ledger`, `topics`, `draft gate`, `references`, `retrieve search`, `retrieve evidence`, `doctor` | add the flag (gate by hand); nothing else, the payloads exist | F3 and F6 for each; F1's exemptions shrink by 7 | `docs/CLI.md` rows; `docs/RETRIEVAL.md` if it lists outputs | 25 | PATCH |
| P6 `--json`, read views | `dossier sections`, `outline`, `brief`, `acronyms-suggest`, `check-evidence`, `list`; `spec show`, `spec status`; `registry check`, `excerpt`; `verbatim overlap`, `locate` | as P5 | as P5, 12 | as P5 | 35 | PATCH |
| P7 `--json`, regenerable outputs | `draft evidence`, `render`, `dossier export`, `registry build`, `registry index`, `figure sync`, `figure look` | as P5; renderer notes leave stdout under `--json` | as P5, 7 | as P5 | 25 | PATCH |
| P8 `--json`, authored content | `dossier init`, `mark-revision`, `snapshot`, `stamp`, `prune`, `set-language`, `restore`; `spec init`, `sign`, `seed`; `unit accept`; `tldr write`; `figure new` | as P5 | as P5, 13 | as P5 | 35 | PATCH |
| P9 JSON Lines, close, release | `corpus sync`, `enrich` | the JSON Lines renderer in `_run`; `start` and terminal lines; `progress` events; typed enrich progress; `KeyboardInterrupt` path; F1's exemption set empty | F9; F1, F3, F6 for both | `docs/CLI.md`: the JSON Lines section; this plan's Outcome | 30 | **MINOR** |

### G2. Why this order

- **Envelope first** (issue's order), split so a reviewer sees the aids'
  existing contract change (P1) apart from eleven new objects (P2).
- **`command` before any new `--json`** so every new document is born
  canonical, and the only PR that changes an existing value is P3, alone.
- **Refusals before new `--json`**, so a command never ships a `--json`
  that prints nothing on a refusal.
- **P5 first among new flags**: #1261's panes (`ledger`, `retrieve`)
  and #1269's most-used views; #1276 can generate their schemas while
  P6 to P8 land.
- **P6 to P8 by #1269's tiers**: read, regenerable, authored, the order
  the webapp issues consume them.
- **JSON Lines last** (issue's order, and #1271 is sixth in #1260's
  order); it is the largest change to output and the natural close.

### G3. How each PR proves nothing else changed

Reused from #1280 (`plans/1280-core-split.md`, section C): C1 the parser
dump, C2 the invocation set, C3 the sample runs, C5 the suite trace, C9
merged streams; plus 100% coverage and `check_local.sh`.

- **Text and exit codes**: C2, C3 and C5 for every invocation without
  `--json` must be byte-identical between base and head; every PR.
- **The JSON field comparison** (C7, extended into a report): for each
  `--json` invocation present at base, parse both; list keys added,
  removed, and changed in value, recursively. Removed must be empty;
  added and changed must equal the PR's declared lists (P0: J's fields;
  P1: `verb` on aids, and `version` on wheel runs only; P2: the three on
  objects, `view` on discover; P3: `command` values only; P4: none, since
  only refusal invocations change, from empty stdout to a document).
  Then a line diff of the raw bytes: every `-` line must be absent and
  every `+` line must be one of the added keys or changed values.
- **New `--json` invocations** (P5 to P9) exist only at head; F3 runs
  each against its text, and C5 proves their text twins unchanged.
- **Existing tests**: every exit-code assertion unmodified. Edited
  assertions are only P3's (C4) and any P1 finds that compares a whole
  aid document (none known); each listed in the PR with before and
  after.

### G4. The MINOR bump and the release

**P9 carries the MINOR bump**; P0 to P8 are PATCH bumps. Each earlier
PR adds a flag, which by the letter of "MINOR: new backward-compatible
functionality" is MINOR, but a PATCH version is never released, so
users receive all of it in one release; the precedent on `main` is
PRs #1293 and #1296, features landed as 7.3.x PATCHes, and #1280's J, whose
added fields reach users only with a MINOR. The alternative, a MINOR per
PR, is nine releases (Q13).

The version: **7.4.0 if P0 is here** (Q1; #1280 then ships no MINOR),
**7.5.0 if J stays in #1280** (which releases 7.4.0 itself).

Release checklist, after P9 is green (DEVELOPER-AGENTS.md "Shipping a
code change", steps 7 to 10):

1. Check `main` has not moved since CI ran; if it has, rebase and redo
   from the bump.
2. `python scripts/merge_pr.py <N>` (it re-checks the version and tags).
3. `git fetch origin -q --tags`, read `main`'s `pyproject.toml` version:
   it must be P9's.
4. Tag `v7.4.0` (or `v7.5.0`) on that merge commit and push the tag.
5. Confirm `release.yml` finished; the Release has
   `chitragupta-<version>.zip`, `chitragupta-docker-<version>.zip`, the
   wheel and the sdist; `chitragupta-cli==<version>` is on PyPI.
6. Write the Release body from `.github/RELEASE_TEMPLATE.md`, covering
   **every PATCH since the previous release**: with P0 here, since
   `v7.3.0`: the 16 PRs already on `main` (#1267, and #1285 to #1300:
   the ratchet, #1281's core move, #1279's S1 and S2, the frontend
   toolchain, the built webapp, the licence notices), #1279's S3 to S6,
   #1280's S0 to S14 with G (#1302) and K, and P0 to P9. "In Detail"
   names: every command takes `--json` (except three); the envelope;
   `command` is canonical and its value changes in filed reports; a
   refusal under `--json` is a document; JSON Lines for `sync` and
   `enrich`; `version` is real on installed copies (it was `unknown`);
   `dossier versions --json` is an object (read `.dossier_versions`);
   `dossier status <draft> --json` exits 1 with no dossier. "Upgrading":
   those two, for anyone who scripted them.
7. Update `plans/1275-structured-results.md`'s Outcome and #1275's
   checklist.

## H. Risks and open questions

Each with a recommendation and its evidence.

**Q1. Where #1280's J lands.** J is MINOR (#1280 D) and, by the rules,
would be released alone as 7.4.0 in the middle of the PL epic, with
this issue then 7.5.0. Recommended: move J here as P0. It is the same kind
of change (fields appearing in `--json`), #1280 stays all PATCH, and one
release (7.4.0) covers everything since `v7.3.0`, as the brief assumed.
Alternative: keep J in #1280 and release twice.
**Decided (owner, 2026-11-29):** J stays in #1280. An issue has one
MINOR bump however many PRs it makes: every PR of #1280 takes a PATCH
version and its closing PR makes the one MINOR release, which ships
the fields J prints. P0 is dropped from this plan. The same rule
holds here: P1 to P8 are PATCH, and P9 makes this issue's one MINOR
release, whose notes cover the PATCHes merged since the release that
closed #1280, not since v7.3.0.

**Q2. `dossier versions`' array.** Recommended B4(a): leave it, exempt
and documented, and list it for the next MAJOR. Evidence: one test and
no skill or hook reads it.
**Decided (owner, 2026-11-30):** (b), wrap it now as
`{verb, command, version, dossier_versions, notes}`, a PATCH in P2 and
a named exception to decision 8 (B4).

**Q3. Do filed documents carry the envelope?** Recommended: yes. The
review package promises the `.json` sibling "serialises the same
findings", `test_draft_diff_cli.py:198` asserts printed equals filed for
`diff`, and a file found on disk is exactly where `verb` names the schema.
Cost: every newly filed aid `.json` gains `verb` (old ones still read as
baselines, since `read_baseline` checks `aid` and `items` only), and the
32 committed sample `.json` reports under
`docs/examples/sample-project/content/review/` become stale in format.
They are already stale (`version` 6.166.1 and 6.179.0). Recommended: one
PATCH PR after P3 that re-runs the aids on the sample project and
commits their real output, per "Regenerate, never hand-edit"; or leave
them, if the owner prefers, since nothing compares them with fresh
output.
**Decided (owner, 2026-11-30):** yes, as recommended, including the
PATCH PR after P3 that regenerates the sample reports.

**Q4. Defaults in `command`.** Recommended C1.3: literal defaults left
out, `config.toml` defaults always written. Alternative: every option
always written: no default rule to explain, but `render` gains nine
options and every aid `--formats md,tex,pdf`.
**Decided (owner, 2026-11-30):** as recommended (C1.3).

**Q5. `--json` in `command`.** Recommended: always (the command that
printed this document). It matches the issue's two examples and
`recheck_command`'s precedent. Alternative: never, since the payload is
the same in either mode; that changes the other half of C4's tests.
**Decided (owner, 2026-11-30):** always.

**Q6. argparse errors under `--json`.** Recommended: unchanged (usage on
stderr, exit 2, empty stdout). There are no typed arguments to make a
canonical `command` from, and the webapp builds typed arguments itself.
Alternative: a refusal document with the raw argv as `command`, which
would make `command` non-canonical in exactly one case.
**Decided (owner, 2026-11-30):** as recommended, unchanged.

**Q7. Uncaught exceptions.** Recommended: one-document commands keep the
traceback and an empty stdout; JSON Lines ends with an `error` line, so
the job runner (#1271) can tell a crash from an early exit.
**Decided (owner, 2026-11-30):** as recommended.

**Q8. Sync's `progress` event.** Recommended: add it (E2). Without it a
sync's stream is silent between `parsing` and the `parsed` lines, which
arrive only after the pool, so #1271's page would show nothing for the
whole parse.
**Decided (owner, 2026-11-30):** add it.

**Q9. `corpus discover`'s views have no discriminator.** Five shapes, no
shared key (run). Recommended: add `view` in P2, as #1280 did for
`corpus ledger`; additive, and #1276 needs it to tell the members of the
union apart.
**Decided (owner, 2026-11-30):** add `view` in P2.

**Q10. `dossier status`' mode-dependent exit code.** Recommended: keep
(B4), named, tested, and listed for the next MAJOR. Alternatives: unify
on 0 (breaks `draft-reviser` SKILL.md step 1's cue and the text-mode
`>/dev/null` idiom) or on 1 (edits `draft-reviser` R2).
**Decided (owner, 2026-11-30):** unify on 1, as a PATCH in P2 and a
named exception to decisions 1 and 8 (B4). Matches decision 6.

**Q11. `draft evidence` is a writer.** The issue's suggested order and
the text of #1269 list it as read-only; it writes an appendix file (#1280
A1: "written path"). Recommended: P7 (regenerable), and #1269's tier
table puts it in tier 2. Likewise `retrieve search --log` writes a log
file; its default run does not, so it stays in P5.
**Decided (owner, 2026-11-30):** as recommended.

**Q12. `chitragupta --version` still says `unknown` from a checkout.**
Recommended: a separate issue; `__main__` must stay free of `core/`
imports (`tests/cli/test_help_imports.py`), and its output is not a
payload.
**Decided (owner, 2026-11-30):** a separate issue.

**Q13. One MINOR for the series.** Recommended G4. Alternative: each of
P1 to P9 MINOR and released.
**Decided (owner, 2026-11-30):** one MINOR, on P9 (also follows from Q1).

**Q14. The envelope in the builder, not `cli/_run.py`.** This departs
from #1280's E. Recommended (B2): a route and a filed document both need
it, and neither goes through `cli/`.
**Decided (owner, 2026-11-30):** in the builder, through the decorator (B2).

**Q15. Schema file paths for modes.** #1276 names
`assets/schemas/<group>/<verb>.schema.json`; a mode has three words.
Recommended for #1276: one directory per word,
`assets/schemas/draft/dossier/status.schema.json`, and
`assets/schemas/doctor.schema.json` for a top-level command, so the path
is the `verb` with spaces as slashes and needs no join rule.
**Decided (owner, 2026-11-30):** one directory per word.

**Q16. Log records in `notes`.** Recommended: not in this issue. B6
keeps them on stderr and shows the `NoteHandler` that moves them in as
an added string, a PATCH, when the webapp first needs a request's
warnings in its response (#1271's job runner is the likely first
reader). Evidence: no one-document command logs to the console today,
and sync's and enrich's records are already on the console beside their
JSON Lines. Alternative: install the handler in P1 and filter the
console handler for the call, at the cost of a second test of every
logged warning's text.
**Decided (owner, 2026-11-30):** not in this issue; log records stay on stderr.

Risks with no question attached:

- **The word "envelope"** means `{"dossiers": [...]}` in
  `draft-reviser`'s `re-grounding.md` ("The envelope is always ...").
  Still true of the list it reads; the skill text is left alone (a skill
  edit needs a bench run) and `docs/CLI.md` defines the term.
- **The plain-text path does more.** The decorator builds `command`
  and reads the version on every run, text included: one `pyproject.toml`
  read or one metadata lookup, cached per process. `draft gate` must stay
  on a bare interpreter: `core/envelope.py`, `results.py` and
  `invocation.py` import the standard library only
  (`test_gate_adds_only_the_stdlib_help_modules`).
- **A caller that read "empty stdout" as failure** now gets a document.
  None in the repository does: the hooks and skills branch on exit codes,
  which do not change, and `style_check_hook` reads `style --json`, which
  has no refusal for a missing file.
- **Refusal sentences on stdout** (`render`, `enrich`, `stamp`, `prune`,
  `check-evidence`, `status`) move to stderr under `--json` only; text
  mode keeps them.
- **Durations are not timestamps.** `sync`'s `parse_elapsed` (and
  enrich's timings, if S4 keeps them) differ between runs; decision 2's
  byte-identity holds for the envelope and for every read-only command.
- **Volume and conflicts.** P6 and P8 touch about 35 files each; any
  open branch on a builder conflicts. Each slice is small in kind (a flag
  and two tests per command), so a rebase is mechanical.
- **Windows.** SIGINT tests skip there; `\r\n` line endings on a console;
  `ensure_ascii` kept on by default for new documents.

### Statements in the issue made stale by #1279 and #1280

For correcting #1275's text:

1. "`review/_emit.py:39` takes `text()` and `payload()`" (Problem
   Statement; also `c1275.md`) and "Additional Context:
   `chitragupta/review/__init__.py`, `chitragupta/review/_emit.py`": the
   files are `chitragupta/core/review/__init__.py` and
   `chitragupta/core/review/_emit.py` since #1281, and #1280's S2c
   deletes `_emit.py` (its printing half becomes `cli/review/_emit.py`).
2. "from a function **below `main()`**" (Proposed Solution, first
   checklist item): after #1280 the function is `build_<verb>()` in
   `core/`, and `main()` is in a different module, `cli/<layer>/<verb>.py`.
3. "A test checks that each payload's `verb` names an existing entry in
   `command_help.HELP` **and an existing schema file**": `HELP` holds 9
   groups and 33 verbs, not the 38 modes, so the test must walk the
   parsers as well; `HELP` is `cli/command_help.py` after #1279's S6; and
   the schema files are generated by #1276, which comes after this issue,
   so that half belongs to #1276's checklist.
4. "Exit codes are unchanged for every command, shown by the existing
   tests passing unmodified": exit-code assertions stay unmodified, but
   P3 edits the assertions that pin today's `command` values (C4).
5. Example 2 (`corpus ledger --json`) lacks the `view` discriminator
   #1280 added, and shows `"ledger": "content/ledger.sqlite"` where
   #1280's B7 keeps the absolute `config.LEDGER_PATH` the text prints.
6. Example 1's `"version": "7.3.0"`: the release this issue cuts is
   7.4.0 (with P0) or 7.5.0.
7. Suggested order, step 2, lists `draft evidence` among the read views;
   it writes a file (Q11).
8. "The old step 5 ... is done by #1280. Where a command's text showed
   more than its JSON, #1280 has already added the missing fields": #1280
   builds them, but only its J prints them; if Q1 is accepted, this
   issue prints them (P0).
9. The count "67 commands and modes, of which 24 accept `--json` and 43
   do not" still holds (68 leaves with `webapp`); of the 43, `init` and
   `install` are excluded, so 41 gain the flag.

Not in #1275 but found on the way: #1276 still names
`chitragupta/discover/_page.py` and `chitragupta/review/__init__.py`
(both under `chitragupta/core/` now).

## Outcome

### P1, envelope on the aids (7.4.3)

Landed in ten commits: the plan, the three core modules with their
tests, the aids decorated, the census and the text-from-JSON check,
the docs, a rewrap of three of the plan's lines, the bump, a pylint
setting, a test tweak and this outcome. Rebased once onto #1344
(7.4.2), whose only overlap was the version line. Every review aid's
`--json` document, printed and filed, gains `verb` right after `aid`
and ends with `notes`; nothing else in any document, text output,
stderr or exit code moves, except `version` (and a verbatim
comparison's `baseline_version`) on an installed wheel, which said
`unknown` and now names the release (B5).

| Command | Printed `--json` | Filed `.json` |
| --- | --- | --- |
| `review provenance`, `coverage`, `synthesis`, `figure`, `uncited`, `quotation`, `support`, `union`, `verbatim scan` | `verb` after `aid`; `notes` last, after `written` | `verb` after `aid`; `notes` last |
| `review agenda` (worklist) | the same; `written` and `accepted_now` before `notes` | the same |
| `review agenda --baseline`, `review digest --baseline` | the comparison: `verb`, then `written`, `notes` | the regenerated report, as the bare command |
| `review digest` | as `agenda` | as `agenda` |
| `review verbatim recheck` | `verb` after `aid`; `notes` last | files nothing |

Differences from the plan, each the smallest change that worked:

- **`command` is still today's value, built in the decorator.** C's
  rule is P3, so `results.command(verb, recorded)` takes, in place of
  an `Invocation`, a function of the bound arguments that calls the
  aid's existing `_command`, `scan_command` or `recheck_command`;
  `verbatim scan`'s reads `overlap_index.DEFAULT_N` for an unset
  `--min-run`, as `scan_findings` does. P3 swaps that argument for the
  module's `INVOCATION` and deletes the functions. `core/invocation.py`
  holds the types only, unread.
- **`review.envelope(draft, aid, command)` keeps its signature.** B1's
  `review.envelope(env, draft, aid)` would have changed about sixty
  test calls that pass `"cmd"` to the payload functions, which C4
  assigns to P3. Instead `review.placed(env, report)` inserts the
  verb after `aid` and refuses a report whose `command` or `version`
  differs from the envelope's, so a wrong `recorded` function fails
  loudly. `header()` is unchanged. The agenda's acceptance file keeps
  today's five fields (C1.6), with the new version reader.
- **The decorator hands each builder only what it declares**:
  `envelope` to a builder that places the fields itself (every aid),
  `notes` to one that files a copy (every aid but `verbatim recheck`).
  A builder with neither is wrapped by `enveloped()` (P2's case,
  tested here on planted builders). Both `enveloped()` and the
  decorator refuse a payload that already holds an envelope key or
  `notes`, so `figure look`'s own `notes` field (#1276's note) fails at
  P7 rather than being overwritten.
- **A filed `.json`'s `notes` are those written before it was filed**;
  the printed document's are every note of the run. On the sample
  project they were equal in every run.
- **`exc.envelope` and `exc.notes` on a raised `Refusal`** are P4's;
  P1 attaches nothing to an exception.
- **Only `notice` events on the `note` channel are notes.** Two stderr
  lines are not: the agenda refresh's `agenda_aid_not_run` (support's
  `not run -- ...`, a typed event `cli/` prints as a refusal) and
  `--accept`'s messages (report notices, already in `accepted_now`).
  For the owner: should the refresh's line be a note too?
- **F1 is two shrinking sets, not one.** `WITHOUT_JSON` (41 leaves,
  P5 to P9) and `NOT_ENVELOPED` (those 41 plus the twelve other
  `--json` commands, P2). F3's census has its own, `NOT_ONE_DICT`: the
  twelve, plus `review figure`, whose text reads `geometry_skipped`
  and `finding_figure`, which its `--json` does not print (J left them
  hidden). F3 has 13 uses, not 24: the fourteen aid shapes less
  `figure`. `verbatim scan`'s text reads `allowlist` (also hidden) only
  when the allowlist suppressed something; the F3 fixture suppresses
  nothing. For the owner: print those three keys (MINOR, additive), or
  keep `figure` exempt.
- **pylint needed `signature-mutators`**: it read the undecorated
  signature and reported every call without `envelope` and `notes`.
  `.pylintrc` names `chitragupta.core.results.command`.
- **The plan's three `Decided` lines for Q2, Q3 and Q10 exceeded
  markdownlint's line length** on the plan branch; rewrapped, words
  unchanged. `docs/TECHNICAL-DEBT.md`'s R11 now names
  `core/envelope.py` as the `pyproject.toml` reader, and
  `docs/ARCHITECTURE.md` lists the three modules.
- **`--help` loads more**: two or three more chitragupta modules
  (`core.envelope`, `core.results`, `core.version`) for every `draft`,
  `review` and `figure` help path, since `core/review/__init__.py`
  imports them; no third-party module, and `chitragupta --help` is
  unchanged.

Tests edited, each because it compared a whole aid document or named
its last key: 12 `with_appended(filed, written=...)` byte comparisons
became `filed_then(...)` (conftest), which puts `written` before the
filed `notes`; nine `list(payload)[-1] == "written"` became
`[-2:] == ["written", "notes"]` (`[-3:]` with `accepted_now`); eight
shown-or-filed equalities now leave `notes` off the shown report;
three `payload == {**report, "written": {}}` place the verb with
`review.placed` and add `"notes": []`; `file_report` takes its notes;
`test_an_unreadable_pyproject_is_not_fatal` became
`test_it_is_the_envelopes_version`, its case now in
`tests/core/test_envelope.py`. No exit-code assertion changed.

Proof, on 406e0c247 and the head before the rebase (969b9b355); the
suite and `check_local.sh` again on the rebased head: 12,082 test IDs
before and 12,133 after (12,137 on the rebased head, the four more
being #1344's); one removed (the version test above) and 52
new. 12,073 passed and 9 skipped before, 12,124 and 9 after, 100% line
and branch on both; for `-m "not slow"` with `coveragerc-windows.toml`,
11,668 and 11,719, 100% on both (12,128 and 11,723 rebased). The
parser dump (149 paths) is byte-identical. The CLI harness of S12
(1,558 invocations) from one
checkout path: 1,462 stdouts byte-identical and 96 `--json` documents
(16 each of `synthesis`, `uncited`, `quotation`, `figure`,
`verbatim scan`, `agenda`) whose added keys are exactly `verb` and
`notes` with no other value changed; every stderr and exit code
identical after the version string. Its filed files: 82 of 106
identical (PDFs by text), the other 24 the aids' `.json` with `verb`
and `notes` alone. From an install of each wheel: 1,558 identical (no
drafts there). On copies of the sample project, 99 commands by both
forms from a checkout and a wheel, two base runs and the head: the
two base runs identical in stdout, stderr and exit code; from a
checkout, 63 stdouts identical and 32 documents with `verb` and
`notes` alone; from a wheel, 31 documents with those two and
`version` from `unknown`, and one `verbatim recheck` with `version`
and `baseline_version` from `unknown` (its baseline was filed by the
head); stderr and exit codes identical everywhere; four merged-stream
runs differ only by the inserted lines. Of the 153 files those runs
write, from a checkout 41 `.json` change by `verb` and `notes` alone
and the rest are identical but for noise two base runs show (the
overlap and retrieval indexes' `mtime_ns`, a snapshot's `taken_at`,
latexdiff's dates); from a wheel, the same 41 with `version` too, and
54 Markdown, TeX and PDF reports whose header line `chitragupta
unknown` now names the version, as does the agenda's acceptance file.
C7 is `p1/c7p1.py`: both parse, nothing removed at any depth, keys
added only at the top level, `verb` right after `aid`, `notes` last,
and head less the added keys, with changed values put back,
re-serialises to the base bytes. Not run: C5 (the suite trace), since
no aid's `main` or `run` changed and the census and F3 tests drive
every aid through `main`.

Lessons for P2:

- Decorate each builder with `results.command(verb, recorded)` and no
  `envelope` parameter: `enveloped()` puts `verb`, `command`,
  `version` first and the decorator appends `notes`. `draft diff`
  files `.diff.json`, so it takes `envelope` and `notes` like an aid
  and must keep its printed document byte-equal to the filed one.
- Move each verb out of `NOT_ENVELOPED` and, with an F3 use, out of
  `NOT_ONE_DICT`; the census fails until both sets match.
- The four `sort_keys` documents put `command`, `notes`, `verb` and
  `version` where they sort; `c7p1.py`'s placement checks skip
  `sort_keys` documents already.
- The harnesses are in the scratchpad's `p1/`: `cap.sh` and
  `helps.py` (S12's, with `content/review` captured and the obsolete
  ratchet step dropped), `c7p1.py`, `cmp_p1.py` (`out` for stdout,
  stderr and exit codes, `files` for filed files, `--wheel` for B5),
  and `smoke/sample_j.py` with `runall.sh`.

### P2, envelope on the rest (7.4.4)

Landed in six commits: `Invocation.command()`, the `dossier status`
exit code (Q10) with F8, the envelope on the twelve documents, the
bump, two docstrings dropped, and this outcome. Every `--json` document
outside the review aids now opens with `verb`, `command` and `version`
and ends with `notes`; `corpus discover` adds `view` (Q9); `dossier
versions` prints an object holding `dossier_versions` (Q2); `dossier
status <draft> --json` exits 1 with no dossier (Q10). Text, stderr and
every other exit code are unchanged.

| Command | Printed `--json` |
| --- | --- |
| `draft dossier status`, `apply-renames`, `draft style`, `draft figures`, `figure check` | `verb`, `command`, `version` first; `notes` last |
| `draft spec align`, `unit contract`, `unit status`, `tldr show` | the same four keys, sorted in with the rest |
| `corpus discover` | the same, and `view` after `version` |
| `draft dossier versions` | `{verb, command, version, dossier_versions, notes}`, was the bare array |
| `draft diff` | the same four keys, in the filed `.diff.json` too, printed and filed byte-equal |

Differences from the plan, each the smallest change that worked:

- **`command` is born canonical.** The twelve had no `command` to keep,
  and G2 wants new documents canonical, so C1's rule is
  `Invocation.command(arguments)` now, and each builder is decorated
  `results.command(X.verb, X.command)` with `X` its module's
  `Invocation`. Three kinds were added: `float`, `words` (nargs: one
  flag, then each value) and `append` (the flag per value). A float is
  written as Python prints it (`--width 500` records `--width 500.0`).
  P3 still owns the aids' `INVOCATION`s, F4 and C2's rows.
- **`exit_code(verb, payload)` keeps `verb`.** A2 drops it once every
  payload has a `verb`, but the 41 commands without `--json` get theirs
  in P5 to P9, and `install`, never enveloped, has a verdict row. The
  mode was in `cli/draft/_dossier_run.py`, not in `exit_code`; with it
  gone, one draft's `--json` payload takes the `no_dossier` view when
  there is no dossier (the view is not printed), so the existing
  verdict exits 1 in both modes.
- **F8 is `tests/cli/test_exit_codes.py`**: an AST scan that fails on a
  `return` under an `if` testing a `json` name anywhere in `cli/`
  (it finds the deleted branch), the shared, dossier and discover
  runners exiting with a planted verdict in both modes, and every
  verdict row being a leaf. "A verb returns non-zero without a verdict
  row" is not checked in general.
- **Two modules split** to stay under 250 code lines:
  `core/corpus/discover/_payload.py` (the eleven view shapes) and
  `core/draft/dossier/_versions_commands.py` (the `snapshot` and
  `versions` builders).
- **`discover --json` prints when the build returns**, not at its
  `discover_shown` event, whose payload is the view before the
  envelope. Text still prints at the event. Nothing is emitted between
  the two, so merged streams keep their order.
- **`draft diff`'s notes are those written before the report was
  filed**: printed equals filed, so a redline's `[pandoc]` note is in
  the returned payload only. One test was edited for it.
- **The payload key is `dossier_versions` in the core too**, so the
  renderer reads it; `draft_name` is kept off the printed object.
- **F3 covers nine of the twelve.** `NOT_ONE_DICT` gains `tldr show`
  (its text reads `requested`, hidden by #1280's J), `dossier status`
  (its `--json` is another view than its text) and `draft diff` (it
  prints the report filed before the redline its text names).
  `assert_same_dict` reaches `figure check`, whose module has no
  `main`, through the layer's front door.
- **The skill bench was not run** (the owner deferred it). The skill
  edit is two sentences of `draft-reviser`'s `re-grounding.md`: R1's
  "the envelope is always `{"dossiers": [...]}`" and R2's "exits 0
  almost unconditionally". R2's `"recorded": false` was left: the
  field is `null`, which predates this PR. For the owner.

Tests edited: five renamed with their assertion (two Q10 cases, the
Q2 array, `align`'s whole-document comparison, now the sorted payload,
and `diff`'s printed-but-the-redline check, now without the redline's
notes); 21 others for the added keys, the wrapped array, the
`no_dossier` view and the moved builders. Exit-code assertions changed
only for Q10: three that pinned 0 now pin 1.

Proof, on 0e9515e22 and the head before its docstring commit
(dc293ce65), the suite and `check_local.sh` again on the final head:
12,137 test IDs before and 12,160 after; five removed, each renamed
above, and 28 new. 12,128 passed and 9 skipped before, 12,151 and 9
after, 100% line and branch on both; for `-m "not slow"` with
`coveragerc-windows.toml`, 11,723 and 11,746, 100% on both. The parser
dump (149 paths) is byte-identical. S12's CLI harness (1,558
invocations), from a checkout and from an installed wheel: 1,520 stdouts
identical and 38 documents changed by the declared keys alone (28 with
the four keys leading and trailing, six sorted, four Q2 wraps); every
stderr identical; every exit code identical but four `dossier status
<draft> --json` runs with no dossier, 0 to 1; its filed files (106 and
46) identical. #1280 J's sample-project script, with 24 commands added
for P2 (123 in all), by both forms from a checkout and a wheel, two base
runs identical once a snapshot's `taken_at` is masked: 81 stdouts
identical, 42 documents with the declared keys alone (22, four sorted,
eleven `discover` with `view`, three Q2 wraps, two merged-stream runs
differing only by the inserted lines); stderr identical; three Q10 exit
codes. Of the 152 or 153 files each root's run writes, only `.diff.json`
changes by the declared keys; the rest are identical but for the noise
two base runs show (index `mtime_ns`, latexdiff); `diff --format pdf
--json` now refiles `.diff.json`, since its `command` names `--format
pdf`. Every printed `diff --json` equals its filed `.diff.json`. C7
(`p2/c7p2.py`, with `cmp_p2.py` and `c7table.py`): both parse, nothing
removed, keys added at the top only, the envelope first, `view` after
it, `notes` last, and head less the added keys re-serialises to the base
bytes; a base array passes only as Q2's wrap. `--help` loads
`core.invocation` on 30 of 39 paths, and `dossier._versions_commands`
too on 26 of them; no third-party module. Not run: C5, the suite trace.

Lessons for P3:

- `Invocation.command()` is C1; P3 declares the aids' invocations,
  passes `X.command` to `results.command`, and deletes `_command`,
  `scan_command` and `recheck_command`.
- The invocations are named per builder where a module holds several
  (`STATUS`, `VERSIONS`, `CONTRACT`, `CHECK`, `SHOW`, ...), so F4
  should reach each through the decorator, not by a module attribute:
  `results.command` could take the `Invocation` itself and keep it
  beside `REGISTRY`.
- F4's non-argument parameters are `envelope`, `notes`, `on_event`,
  and `as_json` (`dossier status`, `dossier versions`), plus the aids'
  `record_json` until P3 deletes it.
- The harnesses are in the scratchpad's `p2/`: P1's, `c7p2.py`,
  `cmp_p2.py` (a snapshot's `taken_at` masked), `c7table.py`,
  `files_smoke.py`, and `smoke/sample_j.py` with the P2 commands.

### P3, canonical command (7.4.5)

Landed in seven commits: the invocation's two new fields, the aids'
invocations, the parser check (F4), the docs, the bump, a Windows
spelling of C2's test paths, and this outcome. Every `--json` document
now records `command` by C1's rule. Only the review aids' values
change; the other twelve were born canonical in P2. Text output,
stderr and exit codes do not move; in every printed and filed
document only the top-level `command` value changes, and a Markdown,
TeX or PDF report only its `Command` line, which `header()` reads from
the same value.

| Aid | Before (examples) | After |
| --- | --- | --- |
| `provenance` | `provenance <d>` (`.md` header always; `--json` in `.json` when printed) | `provenance <d> [--formats F] --json`, the same in both |
| `verbatim scan` | `scan <d> --min-run 8 --gap 1 [--write] [--json]` | `scan <d> --min-run 8 [--write] [--formats F] --json` |
| `coverage` | `coverage <d> --query Q --k 5 [--json] [--write]` | `coverage <d> --query Q [--write] [--formats F] --json` |
| `synthesis`, `figure`, `uncited`, `quotation`, `support`, `union` | `<aid> <d> [--json] [--write]` | `<aid> <d> [--write] [--formats F] --json` |
| `agenda` | `agenda <d> [--json]` | `agenda <d> [--formats F] --json` |
| `agenda --baseline` | `agenda <d> --baseline B --json` | `agenda <d> [--formats F] --baseline B --json` |
| `digest` | `digest <d> [--formats F]` | `digest <d> [--formats F] --json` |
| `digest --baseline` | `digest <d> --baseline B --json` | `digest <d> [--formats F] --baseline B --json` |
| `verbatim recheck` | `recheck <d> --baseline B --json` | unchanged |

`agenda --baseline`'s refresh files each aid at `--formats md`, so the
refreshed reports now say `--write --formats md --json`.

Differences from the plan, each the smallest change that worked:

- **`results.command(invocation)` takes the `Invocation`**, as P2's
  lessons suggested, and keeps one per verb in `results.INVOCATIONS`
  (refusing a second for the same verb); F4 reads it there. P2's
  twelve call sites changed from `(X.verb, X.command)` to `(X)`.
- **`config_default` is a function, not a flag**: the default a run
  resolves when the option is unset, written with the value used. C1
  could not say how a decorator that sees only the bound arguments
  would learn the value. One option is marked: `review verbatim
  scan`'s `--min-run`, resolved by `overlap_index.DEFAULT_N`. **It
  reads no `config.toml` key**: `DEFAULT_N` is a code constant (8), the
  n-gram size the overlap index is built with. It is written always,
  as C2 and C3 show and as `scan_command` did. For the owner: keep it
  so, or treat it as a literal default and leave it out at 8.
- **`Option(recorded=False)`** declares agenda's `--accept`, so F4
  still matches the parser while C1.6 keeps it out of `command`.
- **An argument a builder does not take is unset** in
  `Invocation.command()`, so `build_agenda` (no `baseline`) and
  `build_agenda_recheck` share one invocation; a filed report under
  `--baseline` gets `INVOCATION.command({"draft", "formats"})`.
- **`review.envelope(draft, aid, command)` keeps its signature.** B1's
  Envelope-taking form is not needed for a canonical value, and would
  have changed about sixty test calls; so C4's last bullet (three
  payload-function tests taking an `Envelope`) is not done and those
  tests are untouched. The agenda and digest `recheck_payload`
  functions take `command=` instead of building it.
- **Paths are written as given, through `Path`**: native separators,
  so on Windows a relative path has backslashes and `shlex.join`
  quotes it, as the aids' `command` and `draft` already did. `--baseline`
  and digest's `--formats` are now normalised (`./b.json` reads
  `b.json`, `md, pdf,` reads `md,pdf`), where they were recorded as
  typed.
- **Provenance's Markdown header** built its own bare command; it now
  shows the envelope's, so its `.md` and `.json` agree like the other
  aids' (a test checks it).
- **C2's rows**: coverage and verbatim scan use the real invocations;
  the other five rows (ledger, retrieve search, gate, prune, render)
  use declarations in the test, since those builders are registered
  only in P5 to P8.
- **F4** checks the positionals and flags and their order, an option's
  kind (append, words, store-true) and literal default, and every
  builder parameter outside `envelope`, `notes`, `on_event`, `as_json`
  and `configure_logging`. It does not check `str`, `int`, `float` and
  `path` against argparse's `type`.
- **Not changed**: the five WRITE-A-* guides show a `Command:` line
  without `--json` (the owner's rule keeps them unedited); the sample
  project's committed reports wait for Q3's regeneration PR;
  `REVIEWER-COPY.md` quotes no `command`.

Tests edited (each listed in the PR with before and after): the
assertions on a value the rule changes (support's write-alone,
agenda's filed command, digest's two filed commands and its
`--formats md` ending, coverage's, synthesis' and uncited's
`--json --write` endings, quotation's flag surface, `TestScanCommand`'s
floor), two tests renamed with them (`test_write_alone_still_records_json_and_writes`,
`test_the_command_always_records_json`), the tests of the deleted
helpers moved onto the invocations, and calls that passed
`record_json`, `record_formats` or no `command` to `render_markdown`
and `recheck_payload`. No exit-code assertion changed.

Proof, on 935025477 and 516ab6f30 (the head before its Windows test
commit; the suite and `check_local.sh` again on the final head):
12,160 test IDs before and 12,249 after; two removed, both renamed
above, and 91 new (73 of them F4's, parametrised by the 24 verbs).
12,151 passed and 9 skipped before, 12,240 and 9 after, 100% line and
branch on both; for `-m "not slow"` with `coveragerc-windows.toml`,
11,746 and 11,835, 100% on both. #1280 J's sample-project script (123
commands) by both forms from a checkout and a wheel: two base runs
identical; at head 103 stdouts identical and 20 documents changed in
`command` alone (two of them merged streams, by that one line), stderr
and exit codes identical. Of the 153 files each root's run writes, 21
`.json` change by `command` alone and 32 reports by their `Command`
line alone (20 `.md`, 6 `.tex`, 6 PDFs by text); the rest are
identical but for the noise two base runs show (overlap and retrieval
indexes, latexdiff). The set of files a command changes moves by 35:
a rerun in the other mode now writes the same bytes, and a few reruns
with other `--formats` now record them. C7 is `p3/c7p3.py`: both
parse, the same keys in the same order at every depth, only the
top-level `command` differs, and head with the base's `command` put
back re-serialises to the base bytes. A report filed with the old
command still serves as an agenda or digest baseline (two tests).
S12's CLI harness (1,558 invocations): from a checkout, 1,502 stdouts
identical and 56 documents changed in `command` alone; every stderr
and exit code identical; of its 106 filed files, 24 `.json` change in
`command` and 24 `.md` in their `Command` line alone, the rest
identical. From an installed wheel (no drafts there), all 1,558 and
its 46 files identical. The parser dump (149 paths) and the `--help`
import sets are identical. Not run: C5, the suite trace.

Lessons for P4:

- Declare each new builder's `INVOCATION` beside it and pass it to
  `results.command`; F4 fails until it matches the parser, and its
  builder takes nothing outside it but `envelope`, `notes`,
  `on_event`, `as_json` and `configure_logging`.
- A refusal raised inside a decorated builder can take its `command`
  from the same bound arguments the decorator already has.
- The harnesses are in the scratchpad's `p3/`: P2's, with `c7p3.py`
  and `cmp_p3.py` (`out`, `files`, writing the distinct old and new
  `command` pairs), and the base and head as git worktrees, since a
  `git archive` export fails the suite's git checks.

### P4, refusals under --json (7.4.6)

Landed in eight commits: `verbatim scan`'s default `--min-run` left
out of `command`, the reasons and the envelope on refusals, the
refusal printed as a document, the F5 scan, the docs, the bump, the
dispatcher's exit code, and this outcome. Under `--json`, every
refusal of the 24 commands now prints D1's document on stdout, where
stdout was empty; the sentence stays on stderr with its prefix, and
the exit code does not move. Text output, stderr and exit codes are
unchanged. The one other output change is the owner's (2026-12-01):
`review verbatim scan` at its default floor records no `--min-run`
(`... scan <d> --min-run 8 --json` became `... scan <d> --json`), in
its printed and filed `.json` and its report's `Command` line; any
other floor is still written.

Refusal documents seen on the sample project (both forms, from a
checkout and a wheel; `×n` runs):

| Command | `reason` and exit code |
| --- | --- |
| `corpus discover` | `not_found` 1 ×7 (an unknown citekey, an unresolvable phrase, no graph, no readable ledger); `usage` 1 (`--origins bogus`); `refused` 1 (an unwritable `--html` target) |
| `draft dossier status` | `usage` 2 ×2 (neither or both of a draft and `--all`); `refused` 1 (a file outside the drafts) |
| `draft dossier apply-renames` | `refused` 1 ×4 (no dossier, outside the drafts, a broken or stale ledger) |
| `draft dossier versions` | `refused` 1 (a draft outside the drafts) |
| `draft style` | `usage` 2 ×2 (a malformed `style_exceptions.toml`) |
| `draft spec align` | `outside_project` 1 ×3 (no book, a file outside the drafts) |
| `draft unit contract` | `conflict` 1 ×5 (a unit the spec does not hold, no book) |
| `draft unit status` | `conflict` 1 |
| `draft tldr show` | `unreadable_ledger` 1, `stale_ledger` 1 |
| `draft figures` | `not_found` 1 ×2, `unreadable_ledger` 1, `stale_ledger` 1 |
| `draft diff` | `refused` 1 ×4 (no draft, no snapshot, an unknown `--against`, outside the drafts); `unreadable_ledger` 1, `stale_ledger` 1 |
| `figure check` | `not_found` 2 (no figure); `tool_missing` 2 (no LuaLaTeX) |
| each of the twelve review aids | `not_found` 1 (no draft), `outside_project` 1 (outside `content/`) |
| `review provenance`, `quotation`, `support`, `digest`, `verbatim scan`, `verbatim recheck` | also `unreadable_ledger` 1; `provenance` `stale_ledger` 1 |
| `review verbatim scan`, `verbatim recheck`, `agenda`, `digest` | also `usage` 2 (`--min-run 4`; an unreadable `--baseline`; agenda's unknown `--accept`) |
| `review union` | also `conflict` 1 (a draft that is not an assembled book) |
| `review support` | also `tool_missing` **0** (no `enrich` extra) |

Differences from the plan, each the smallest change that worked:

- **`--min-run` is a literal default** (owner, 2026-12-01). P3 marked
  it `config_default`, but `overlap_index.DEFAULT_N` is a code
  constant. It is declared `Option(default=DEFAULT_N, resolved=True)`:
  `resolved` tells F4 the parser's default is `None` because the
  builder resolves it. `config_default` stays, used by no option
  (C1.3 for a `config.toml` default). C1 to C3 above are edited.
- **`Refusal.envelope` is a `Mapping`, `notes` a tuple**:
  `core/refusals.py` may import only the standard library
  (`test_core_split_imports.py`), so it cannot name `Envelope`.
- **`SpecError` reports `outside_project`**, its #1280 base, so
  `spec align` on a missing book or outside `content/drafts/` is
  `outside_project`, not A1's `conflict`; its problems
  (`SpecProblems`) are `conflict`. `reason` follows the class tree.
- **A refusal raised before the builder runs** (the review aids'
  draft check in `_emit.run`, and `verbatim recheck`'s) gets its
  envelope from `results.refused(exc, built, *args, **kwargs)`: the
  envelope `built` gives the same arguments. So each aid hands
  `_emit.run` a `functools.partial` of its registered builder, where
  it passed a lambda.
- **`NoLedger` left to a dispatcher.** The draft and review
  dispatchers catch it but cannot see `--json`, so under `--json` the
  verb's runner prints it as they would (the `[error]` prefix, stderr, exit 1
  whatever the raise site passed) with its document. The corpus and
  figure dispatchers catch none, so their verbs' `NoLedger` is a
  traceback in both modes, as Q7.
- **F6 is "one document, or leaves as in text mode"**: each of the 24
  builders is replaced by one raising each of the 44 refusal classes
  under `core/`. Where text mode prints the refusal, `--json` prints
  exactly one document with the class's `REASON`, its exit code and
  text mode's sentence on stderr; where a command's narrowed `catch`
  lets a class through (a refusal it never raises), `--json` lets it
  through too, since turning that traceback into a document would
  change stderr. F6's second half (a fixed payload printed as
  `json.dumps(enveloped(...))`) is not written: F3's same-dict uses
  cover the printed result.
- **No second document**: `draft diff --format pdf --json` prints its
  report as an event, so `run(shown_by=REPORT)` prints nothing at the
  end and a failed redline after it prints the sentence alone; the
  aids already keep a failure after the report shown to the sentence.
- **`review support` without the `enrich` extra** prints a
  `tool_missing` document that exits 0, as its text does. For the
  owner: a refusal document with `exit_code` 0 is the only one.
- **F5 is a ratchet**, not yet a ban: 14 modules under `cli/` still
  write a stream (38 calls), registered with their counts in
  `tests/cli/test_one_printing_path.py`; a new write fails, a moved
  one must lower its count.
- **Tracebacks' `_run.py` line numbers move**: `draft references`,
  `evidence` and `render` on a missing draft raise an uncaught
  `FileNotFoundError` through `_run.run` at base and head alike, and
  only the frame's line number differs (a pre-existing bug, for the
  owner).

Tests edited (each in the PR with before and after): eight discover,
figures, figure-check and verbatim-scan tests that pinned an empty
stdout under `--json` now parse a refusal document (five renamed);
support's not-run test is split into its text and its `--json` half;
`TestScanCommand`'s floor test and C2's scan row, for `--min-run`.
No exit-code assertion changed.

Proof, on d79324698 and a7c9d0731 (the code head; the suite and
`check_local.sh` again on the final head): 12,249 test IDs before
and 12,293 after; eight removed, each renamed or split above, and 52
new (25 of them F6's). 12,240 passed and 9 skipped before, 12,284
and 9 after, 100% line and branch on both; for `-m "not slow"` with
`coveragerc-windows.toml`, 11,835 and 11,879, 100% on both. The
parser dump (149 paths) and the `--help` import sets are identical.
S12's CLI harness (1,558 invocations), from a checkout: 1,404 stdouts
identical, 138 empty stdouts now a refusal document, 16 documents
changed only by `--min-run 8` leaving `command`; every exit code
identical; every stderr identical but six tracebacks' `_run.py` line
number; of its 106 filed files, 4 `.json` and 4 `.md` change by
`--min-run 8` alone. From an installed wheel: 1,324 identical, 234
refusal documents, 28 traceback line numbers, its 46 files
identical. #1280 J's sample-project script with 174 refusal
invocations added (297 in all), by both forms from a checkout and a
wheel: two base runs identical; at head 212 stdouts identical, 83
refusal documents and 2 documents changed by `--min-run 8` alone,
stderr and exit codes identical; of the files the runs write, one
`.json` and one `.md` by `--min-run 8`, the rest identical but for
the noise two base runs show (indexes, latexdiff). A second run for
`draft style` (a malformed `style_exceptions.toml`) gave its two
`usage` documents. Every refusal document (`p4/cmp_p4.py`) has the
five keys in order, a declared `reason`, the run's exit code, a
`message` that ends the run's stderr, and a canonical `command`. Not
run: C5, the suite trace.

Lessons for P5:

- A new `--json` verb gets its refusal document by raising inside its
  decorated builder and catching the class in `run(catch=...)`; a
  refusal raised before the builder needs `results.refused(...)` or
  should move into the builder.
- F6's `ARGV` must name each new verb (its census test fails until
  it does), with arguments that reach the builder; F1's
  `WITHOUT_JSON` shrinks with it.
- `draft gate` prints its own refusals (`gate.py`, outside `_run`);
  under `--json` they need `print_refusal(..., as_json=...)`, and its
  write count in F5's register falls if it moves.
- A traceback through `_run.py` changes line number whenever `_run.py`
  changes; mask frame line numbers when comparing stderr.
- The harnesses are in the scratchpad's `p4/`: P3's, with
  `cmp_p4.py` (`out`, `files`; a refusal document checked against
  rc and stderr), `smoke/sample_j.py` with the refusal invocations,
  `smoke/supp_j.py`, and the base and head as git worktrees.

### P5, --json for the webapp's first verbs (7.4.7)

Landed in seven commits: the flag for `corpus ledger`, `corpus
topics`, `draft references` and `doctor`; for `draft retrieve search`
and `evidence`; for `draft gate`; the docs; the bump; the gate's
usage text after review; and this outcome. Each of the seven prints
its builder's payload with `verb`, `command` and `version` first and
`notes` last, and a refusal as D1's document. Without `--json`,
stdout, stderr and exit codes are unchanged, but for the seven
commands' help, which lists the flag, and one stack frame in an
uncaught traceback (below).

| Command | Printed `--json` (top-level keys) |
| --- | --- |
| `corpus ledger` | envelope, `view`, then by view: `summary` `ledger`, `bib_file`, `total`, `counts`, `failures`; `item` `citekey`, `row`; `items` `status`, `collection`, `rows`; `collections` `lines`; `no_ledger` `message`; then `notes` |
| `corpus topics` | envelope, `seed_topics`, `topic`, `recorded`, `known`, `topics`, `n_docs`, `unmatched`, `notes` |
| `draft gate` | envelope, `problem`, `files`, `notes` |
| `draft references` | envelope, `path`, `citekeys`, `notes` |
| `draft retrieve search` | envelope, `query`, `unit`, `collection`, `y_prev_truncated`, `missing_parsed`, `without_sidecar`, `results`, `chars`, `logged`, `log_error`, `notes` |
| `draft retrieve evidence` | envelope, `query`, `citekey`, `passages`, `chars`, `logged`, `log_error`, `notes` |
| `doctor` | envelope, `checks`, `notes` |

Differences from the plan, each the smallest change that worked:

- **The builders were not yet decorated.** G1's "nothing else, the
  payloads exist" held for the payloads, not the envelope: each
  builder now has its `Invocation` and `results.command`, and its
  payload `TypedDict`s inherit `Envelope` and `Noted` (F1 checks
  every shape of `corpus ledger`'s union). Four core tests that
  compared a whole payload gained the envelope keys.
- **The gate parses `--json` by hand**, anywhere among the files, and
  keeps its stdlib-only imports; its hook passes paths alone and is
  untouched. Under `--json` its report lines are not printed, a
  `NoLedger` is printed as its document as the other draft verbs do
  (the dispatcher cannot see the flag), and `-h --json` prints the
  usage. With no file, `--json` is still usage on stderr, exit 2,
  nothing on stdout: A1 lists it as a refusal, but the builder never
  runs, so it is treated as Q6's argparse error. For the owner: a
  file named exactly `--json` can no longer be gated.
- **`doctor`'s `root`**, the directory it runs in, is a builder
  parameter but no argument; F4 names it for `doctor` alone
  (`RUN_DIRECTORY`). The gate has no parser, so F4 checks its
  invocation by a test of its own (`PARSED_BY_HAND`) and F1 checks
  it takes the flag by running it. `doctor` catches no refusal, so
  F6 records it as printing none (`CATCHES_NONE`).
- **`reason` follows the class tree**, as in P4: a ledger needing a
  sync is `stale_ledger`, a damaged one `unreadable_ledger`, for
  `retrieve` and `references`, where A1 has `no_ledger`; the exit
  code is text mode's (1; the gate's and `ledger`'s 3).
- **`retrieve`'s two CLI-written stderr lines** (the missing parsed
  text note and `[not logged]`) stay on stderr in both modes and are
  not `notes`, which are event notes only (B6); the payload already
  holds `missing_parsed` and `log_error`.
- **`print_document`** in `cli/_run.py` prints a document for `run()`
  and for the gate and `retrieve`, which keep their own mains, so
  F5's write counts do not move.
- **A traceback gains one frame.** An uncaught exception inside a
  newly decorated builder now passes `results.py`'s wrapper, so its
  traceback has one more frame: seen for `draft gate` on a directory
  (`IsADirectoryError`) and `draft references` on a missing draft
  (`FileNotFoundError`), both tracebacks at base too. For the owner:
  the gate on a directory is a pre-existing crash.
- **Docs**: `docs/RETRIEVAL.md` lists no output and is unchanged;
  `docs/PACKAGING.md`'s flag tables gain `--json` beside
  `docs/CLI.md`'s rows. `--help` of `corpus ledger` and of `enrich`
  loads three or four more chitragupta modules (the envelope's), no
  third-party one.

Tests edited: the four whole-payload core tests above, and
`test_gate_help_reads_like_click` for the usage's `--json` line. The
census lists changed by the seven verbs' lines alone. No exit-code
assertion changed.

Proof, on 7f588ac87 and 349f207cd (the code head before its review
commit), the suite and `check_local.sh` again on the final code head
71ad7f13c: 12,293 test IDs before and 12,372 after, none removed and
79 new (20 of them F4's, 7 F6's). 12,284 passed and 9 skipped before,
12,363 and 9 after, 100% line and branch on both; for `-m "not slow"`
with `coveragerc-windows.toml`, 11,879 and 11,958, 100% on both. The
parser dump (149 paths): 13 differ, each by an added `--json` action
and the help text that lists it, on the six argparse verbs. S12's CLI
harness (1,558 invocations) from a checkout, head run from a directory
as long as the base's: 1,530 identical; 16 `--help` outputs and 6 gate
usages that list the flag; `retrieve search q --json`, twice, an
unknown flag at base (exit 2) and a `no_ledger` refusal document now
(exit 1); and 4 uncaught tracebacks one frame longer (above). From an
installed wheel, 1,522 identical, the same 22 help texts, the same
two, and 12 tracebacks (`references` on drafts the wheel root lacks).
Its filed files (106 and 46) identical. The harness with a `--json`
twin after each run of the seven (98 twins a root, `P5_TWINS`):
every twin has its text's exit code; each document's text renders
from it, its stderr is the text run's and its notes are on it; each
refusal document's stderr is the text run's stdout and stderr, its
message ends it; 34 and 42 are usage with nothing on stdout. Two
wheel `corpus topics` twins differ from their text by the launcher
name the text prints, which an out-of-process renderer cannot know.
A sample-project script (`smoke/sample_p5.py`: no ledger, a sync,
every mode and view, refusals, a damaged and a stale ledger, merged
streams; 78 text runs and 77 `--json` twins), by both forms from a
checkout and a wheel: two base runs identical once `last_synced` and
index mtimes are masked; at head, every text run identical but the
gate's three usages; every twin as above, 308 in all, none bad. The
gate under `/usr/bin/python3 -S` with an empty environment, with and
without `--json`: exit 0, 1 and 2 as before, a document under
`--json`. Not run: C5, the suite trace.

Lessons for P6 to P8:

- Decorate each builder with its module's `Invocation` and make its
  payload types inherit `Envelope` and `results.Noted`; then grep
  `tests/core/` for whole-payload equalities, which gain the envelope
  keys (`chitragupta.core.envelope.envelope(verb, command)` builds
  them).
- A verb on `run()` needs only `as_json=args.json`. A verb with its
  own `main` needs `render_event(..., as_json=)`, `print_refusal(...,
  as_json=)`, the `dispatched` branch for a `NoLedger` its dispatcher
  would print, and `_run.print_document` rather than its own `print`,
  or F5's count rises.
- F6's `CATCHES_NONE` takes a verb whose `run(catch=())` lets every
  refusal through; F4's `RUN_DIRECTORY` a builder parameter that is
  not an argument.
- S12's harness takes about 40 minutes per root here; run head and
  the `--json` twins (`P5_TWINS`) in parallel copies whose directory
  names are as long as the base's, or pandoc's `...` truncation and
  help wrapping differ by path length. `/tmp/s12-outside` is shared
  with any other harness running at the time.
- The harnesses are in the scratchpad's `p5/`: `cap/`, `cah/` and
  `cap_twins/` (S12's, with `P5_TWINS`), `cmp_p5.py` (`text`,
  `files`, `twins`: each `--json` run against the text run before
  it), `c1_p5.py` (the parser dump less added `--json` actions), and
  `smoke/sample_p5.py` with `runall.sh` (a tag holding `text` drops
  the `--json` runs, so base and head run the same list).

### P6, --json for the read views (7.4.8)

Landed in four commits: the flag on the twelve read views with their
tests, the docs, the bump, and this outcome. `draft dossier sections`,
`outline`, `brief`, `acronyms-suggest`, `check-evidence` and `list`,
`draft spec show` and `status`, `draft registry check` and `excerpt`,
and `review verbatim overlap` and `locate` take `--json`. Each builder
is decorated with `results.command` and an `Invocation` declared beside
it, so each prints its payload between the envelope and `notes`, and a
refusal prints D1's document. Without `--json`, nothing changes.

| Command | Keys between the envelope and `notes` |
| --- | --- |
| `dossier sections` | `draft`, `citekeys`, `sections`, `table`, `written`, `unattributed` |
| `dossier outline` | `outline`, `check`, `sections`, `problems` |
| `dossier brief` | `dossier`, `section`, `evidence`, `check`, `blocks`, `missing` |
| `dossier acronyms-suggest` | `apply`, `path`, `acronyms`, `refused` |
| `dossier check-evidence` | `score`, `duplicates`, `repeated`, `findings` |
| `dossier list` | `dossiers_dir`, `relpath`, `dossiers` |
| `spec show` | `view`, `title`, `author`, `units`, `unit`, `signed_off` |
| `spec status` | `spec`, `title`, `breakdown`, `recorded`, `digest`, `chapters` |
| `registry check` | `accepted`, `skipped`, `findings` |
| `registry excerpt` | `book`, `terms`, `symbols`, `anchors` |
| `verbatim overlap` | `citekey`, `n`, `source_found`, `runs` |
| `verbatim locate` | `citekey`, `pages`, `phrases` |

Differences from the plan, each the smallest change that worked:

- **The book track's new documents are not sorted.** `_book_run` printed
  every mode with `sort_keys`, which reorders `spec status`'s
  `breakdown` (part, chapter, section) so the text no longer renders
  from the document (F3). `Mode.sort_keys` defaults to off; `spec
  align`, `unit contract` and `unit status`, sorted since before #1275,
  set it. The new documents follow B3: envelope, payload order, `notes`.
- **Under `--json`, `sections`, `outline` and `brief` write nothing on
  stderr but a refusal's sentence.** Their text mode writes diagnostics
  there, rendered from the payload (an unattributed citekey, the
  outline's counts and problems, the brief's headers and warnings);
  the dossier runner prints no renderer line under `--json`, as for
  `apply-renames`' `[refused]` lines, and the document holds them.
  `docs/CLI.md` says so. For the owner: write them to stderr as well.
- **Reasons follow the class tree, not A1**: `spec show` and `status` on
  a missing book are `outside_project` (`SpecError`, as P4 found for
  `align`), a malformed outline `conflict` (`SpecProblems`); `registry
  check` and `excerpt` on a missing book are `conflict` (`UnitError`).
  `check-evidence` on a draft outside `content/drafts/` is `refused`
  (`DossierError`). `registry excerpt` with an unknown unit exits 0 with
  empty lists, as its text does.
- **`verbatim overlap` refuses before its builder**, like `recheck`:
  its draft check runs in `cli/`, so both now build a `partial` first
  and hand it to `results.refused` under `--json`.
- **`--json`'s help string** is the layer's existing wording: the
  book track's "Machine-readable, for a skill to read" (now one
  constant per module, `spec align`'s unchanged), and "Print the result
  as JSON instead of as text" for the dossier and verbatim modes.

Tests edited: `test_no_dossiers_is_an_empty_list` now expects the
envelope and `notes` in `build_dossier_list()`'s payload. No exit-code
assertion changed.

Proof, on 7f588ac87 and 3d059a4a0 (the code head; `check_local.sh` on
it, rc 0): 12,293 test IDs before and 12,365 after; none removed, 72
new (48 of them F4's and F6's, parametrised by the twelve verbs).
12,284 passed and 9 skipped before, 12,356 and 9 after, 100% line and
branch on both; for `-m "not slow"` with `coveragerc-windows.toml`,
11,879 and 11,951, 100% on both. The parser dump (149 paths): 119
identical, and the twelve leaves and their parent parsers, both forms,
differ by the `--json` action alone (20 leaf entries, plus `overlap`
and `locate` inside `review verbatim`'s). The `--help` import sets are
identical. S12's CLI harness (1,558 invocations), from a checkout and
from an installed wheel: 1,538 identical, 20 `--help` texts of the
twelve differing by the `--json` line and usage token alone; every
stderr and exit code identical; its filed files (106 and 46) identical,
PDFs by text. A P6 sample-project script (`p6/smoke/sample_p6.py`,
143 invocations, every text run beside its `--json` twin, with
refusals, no dossier, no `outline.md`, a broken and a stale ledger),
by both forms from a checkout and a wheel, two base runs identical but
for the overlap index's rewrite and sync's timing: at head the 70 text
runs identical in stdout, stderr, exit code and files; at base every
`--json` run is argparse's exit 2; at head 42 payload documents whose
`render_text` equals the twin's stdout, with its exit code and a
canonical `command`, and 27 refusal documents (`not_found` 12,
`outside_project` 5, `conflict` 5, `usage` 2, `refused`,
`unreadable_ledger`, `stale_ledger` 1 each) whose stderr is the twin's
stdout and stderr; four merged-stream runs print one document; a
`--json` write (`sections --write`, `acronyms-suggest --apply`) changes
the same files with the same bytes as its twin. Not run: C5, the suite
trace.

Lessons for P7 and P8:

- A book-track mode is unsorted by default now; a new one needs only
  `--json` on its parser.
- A dossier write prints no renderer line under `--json`: `prune` and
  `stamp` print refusals on stdout in text mode, which `print_refusal`
  already moves to stderr under `--json`; their `[refused]` and other
  stderr lines drop, so decide that before P8, with the owner's answer
  above.
- F3 needs a literal verb string in each `assert_same_dict` call: the
  census reads the first argument as an AST constant.
- The harnesses are in the scratchpad's `p6/`: `cmp_p6.py` (a `--json`
  run against its text twin), `cmp_help_p6.py` (`help`, `dump`),
  `cmp_files_p6.py` (P4's `files` with this version pair), and
  `smoke/sample_p6.py` with `SAVE` and `RESTORE` steps.

### P7, --json for the regenerable outputs (7.5.1)

Landed in five commits: `figure look`'s own `notes` field renamed, the
flag on the seven commands with their tests, the docs, the bump, and
this outcome. `draft evidence`, `draft render`, `draft dossier
export`, `draft registry build`, `draft registry index`, `figure sync`
and `figure look` take `--json`. Each builder is decorated with
`results.command` and an `Invocation` declared beside it, so each
prints what it wrote (decision 5) between the envelope and `notes`,
and a refusal prints D1's document. Without `--json`, stdout, stderr,
exit codes and every file written are unchanged, but for the seven
commands' help and two uncaught tracebacks (below).

| Command | Keys between the envelope and `notes` |
| --- | --- |
| `draft evidence` | `input`, `path` (`null` when nothing is quoted) |
| `draft render` | `output`, `format`, `looks` |
| `draft dossier export` | `archive`, `count`, `size` |
| `draft registry build` | `written`, `accepted`, `skipped`, `index`, `pages` |
| `draft registry index` | `entries`, `findings`, `report`, `warnings` |
| `figure sync` | `check`, `outcomes` |
| `figure look` | `figure`, `draft`, `pdf`, `figure_look_lines`, `look`, `page`, `note` |

Differences from the plan, each the smallest change that worked:

- **`figure look`'s own `notes` is `figure_look_lines`** (#1276's
  collision note). The field held the `[figure-look]` lines a draft
  render's look refresh writes; no document printed it and the text
  never read it, so the rename moved no released output. Those lines
  are also notes, so under `--json` they are in both keys; `draft
  render` calls the same lines `looks`, a name `figure look` could not
  take beside its `look`.
- **"Renderer notes leave stdout" meant three kinds of line.** Every
  render note (`[pandoc]`, `[figure-look]`, `[math]`, ...) is already
  a `note` event on stderr, so it is on stderr in both modes and in
  `notes` under `--json`. The lines text mode prints on stdout while a
  write lands are not notes: `registry build`'s `Wrote ...` and
  coverage lines, and `figure look`'s `wrote <pdf>` and a refused
  draft render's `[error]` or `[missing-binary]` line. Under `--json`
  they go to stderr in the same order (the book runner's progress
  writer and two `figure look` handlers take `as_json`), and are not
  in `notes`, which holds note events only (B6). Their content is in
  the document (`written`, `index`, `pages`, `pdf`) except the refused
  render's message: `pdf` is `null` and the reason is on stderr only.
  For the owner: add the message to the payload (additive).
- **`build_render` takes its options as parameters**, not
  `**options`, so the decorator can bind them into `command`. `draft
  render`'s `--no-collapse-citations` is a `store_false` flag, so
  `Flag` gained `negated` (written when the argument is `False`), and
  F4 checks such a flag against `_StoreFalseAction`. C2's render row
  now uses the real invocation.
- **Reasons follow the class tree, not A1**, as in P4 to P6: `registry
  build` on a missing book is `outside_project` (`SpecError`), its
  index problems are `conflict` (`RegistryProblems`); `dossier export`
  matching nothing is `refused` (`DossierError`); a missing pandoc or
  LuaLaTeX is `tool_missing`, exit 1 for `render` and `evidence`, 2 for
  `figure look`.
- **A traceback gains a frame**, as P5 found: `draft evidence` and
  `draft render` on a missing draft raise `FileNotFoundError` through
  the decorator at base and head alike; render's frame also quotes the
  reformatted `render_draft` call.
- **The two registry documents print sorted keys on this branch's
  base**, through the book runner's old `sort_keys`; on P6's
  `Mode.sort_keys`, default off, they follow B3. A trial rebase onto
  P6 had three code conflicts, each a census line or an import line,
  and one in `docs/PACKAGING.md`.

Tests edited: five core tests that compared a whole payload (`build_figure_sync`,
`build_evidence` twice, `build_dossier_export`, `build_render`) now
expect the envelope and `notes`; three that read `figure look`'s
`notes` read `figure_look_lines`. No exit-code assertion changed.

Proof, on 7f588ac87 and 8f2410383 (the code head), both as git
worktrees: 12,293 test IDs before and 12,343 after; none removed, 50
new (28 of them F4's and F6's, parametrised by the seven verbs).
12,284 passed and 9 skipped before, 12,334 and 9 after, 100% line and
branch on both; for `-m "not slow"` with `coveragerc-windows.toml`,
11,879 and 11,929, 100% on both. `check_local.sh` rc 0 and `uv lock
--check` on the head. The parser dump (149 paths): 129 identical, 20
differing by the `--json` action alone (the seven leaves in both
forms, and the `dossier`, `registry` and `figure` parsers). The
`--help` import sets and the wheel's file list are identical. S12's
CLI harness (1,558 invocations), reusing P6's base capture of the same
commit: from a checkout, 1,534 identical, 20 `--help` texts of the
seven differing by the `--json` line and usage token alone (`figure
look --draft=--help` prints render's), and 4 tracebacks differing by
line numbers and the decorator's frame; from an installed wheel, 1,522,
the same 20, and 16 such tracebacks; every exit code identical; its
filed files (106 and 46) identical, PDFs by text. A P7 sample-project
script (`p7/smoke/sample_p7.py`, 157 invocations: 76 text runs and 81
`--json` runs, most straight after their text twin, with refusals,
no LuaLaTeX, no pandoc, an empty `PATH`, and a broken and a stale
ledger), by both forms from a checkout and a wheel, two base runs
identical but for a `.docx`'s `docProps/custom.xml`, the look PDFs'
bytes inside a `--with-rendered` archive and its KiB figure: at head
the 76 text runs identical in stdout, stderr, exit code and files
(PDFs by text, archives by member), but the two tracebacks above; at
base every `--json` run is a usage error; at head 43 payload
documents, 28 refusal documents (`tool_missing` 9, `outside_project`
7, `conflict` 4, `refused` 3, `unreadable_ledger` 2, `stale_ledger` 2,
`not_found` 1), six merged streams each holding one document, two
usage errors and two tracebacks as in text mode. Each document has
its twin's exit code; 40 payloads render the twin's stdout less the
lines moved to stderr (`registry build` 6, `figure look` 4), with
stderr the twin's plus those lines; three are a writer's second run
(`figure sync` and `figure look` report `current` for what the twin
wrote), whose stderr is their notes; each refusal's stderr is the
twin's stdout and stderr. Every `--json` run wrote the same files as
its twin. `registry index` refused on the sample project (no typeset
book); its document is checked by the suite, against a faked
`upmendex`. Not run: C5, the suite trace.

Lessons for P8:

- A writer's `--json` twin run straight after its text run sees what
  the first wrote: compare it with a fresh copy, or expect `current`.
- A line text mode prints on stdout during a build is a progress
  handler's: under `--json` route it to stderr (`_book_run._writer`
  does for the book track, so `unit accept`'s `CHECKED` lines move
  already), and put anything a reader needs into the payload.
- `prune` and `stamp` print refusals on stdout in text mode;
  `print_refusal` already moves them to stderr under `--json`.
- The harnesses are in the scratchpad's `p7/`: P6's `cap.sh` and
  `helps.py` repointed, `cmp_help_p7.py` (`help`, `dump`, reading the
  reused P6 base's checkout path), `cmp_p7.py` (a `--json` run against
  its text twin, merged streams, tracebacks, a writer's second run),
  and `smoke/sample_p7.py` with `runall.sh` and `all.sh`.

### P8, --json for authored content (7.5.2)

Landed in seven commits: the book track's progress lines off stdout
under `--json` (P6's and P7's `_book_run.py` hunks, carried so this
branch stands alone), the flag on the thirteen authored-content
verbs with their tests, the docs, the bump, `spec seed`'s parser in
a function of its own, a test's citekeys, and this outcome. `draft
dossier init`, `mark-revision`, `snapshot`, `stamp`, `prune`,
`set-language` and `restore`, `draft spec init`, `sign` and `seed`,
`draft unit accept`, `draft tldr write` and `figure new` take
`--json`. Each builder is decorated with `results.command` and an
`Invocation`, so each prints its payload between the envelope and
`notes`, and a refusal prints D1's document. Without `--json`,
nothing changes but the thirteen help texts, which list the flag.

| Command | Keys between the envelope and `notes` |
| --- | --- |
| `dossier init` | `dossier`, `created`, `fingerprinted`, `ledger` |
| `dossier mark-revision` | `path`, `label` |
| `dossier snapshot` | `draft`, `snapshot`, `number`, `label` |
| `dossier stamp` | `draft`, `digest` |
| `dossier prune` | `draft`, `apply`, `results` |
| `dossier set-language` | `language`, `scope` |
| `dossier restore` | `archive`, `content_dir`, `performed`, `new`, `overwrite` |
| `spec init` | `path`, `book`, `scaffolded` |
| `spec sign` | `breakdown`, `digest`, `path`, `stamped` |
| `spec seed` | `dry_run`, `chapters` |
| `unit accept` | `unit`, `input_digest`, `path`, `gate` |
| `tldr write` | `path` |
| `figure new` | `layout`, `figure`, `twin`, `twin_written`, `sync` |

Differences from the plan, each the smallest change that worked:

- **`stamp` and `prune` follow P6's stderr rule.** Their text mode
  prints a missing draft or dossier on stdout; under `--json` that
  sentence moves to stderr with the document on stdout, as D2 says,
  and nothing else goes there: their payload lines are stdout lines
  in text mode and are in the document. So the rule P6 wrote for
  `sections`, `outline` and `brief` (under `--json`, a dossier mode
  writes nothing on stderr but a refusal's sentence and its notes)
  holds for every dossier mode, and `docs/CLI.md` says so beside the
  writes. A `mark-revision` warning is a note: on stderr in both
  modes and in `notes`.
- **The book track's progress lines go to stderr under `--json`.**
  `spec init`'s "Wrote ..." line, `spec sign`'s two lines and `unit
  accept`'s gate report are printed as their events arrive, before
  any refusal; under `--json` they are printed on stderr, through
  P7's `_book_run._writer`, carried here in the first commit with
  P6's `Mode.sort_keys`. The document holds each of them, so the
  text still renders from it. Drop that commit on rebase.
- **`tldr write`'s summary is not an argument.** It is read from
  stdin in both modes; `command` leaves it out (C3), and F4 names it
  per verb (`READ_FROM_STDIN`, beside `RUN_DIRECTORY`). Its document
  is not sorted; `tldr show`'s still is.
- **Reasons follow the class tree, not A1**: `dossier init`,
  `mark-revision`, `stamp`, `prune` and `set-language` refuse a
  draft outside `content/drafts/` as `refused` (`DossierError`), and
  `snapshot` a used or all-digit label (`VersionError`);
  `set-language`'s bad tag is `refused` and its missing `scope.md`
  `not_found`; `restore`'s unreadable archive is `refused`
  (`DossierError`), where A1 says `conflict`; `spec init`, `sign` and
  `seed` on a book outside `content/drafts/` are `outside_project`
  (`SpecError`); `unit accept`'s refusals are `conflict`
  (`UnitError`), where A1 says `refused`; `tldr write`'s are
  `refused`; `figure new`'s are `refused` at exit 2. `unit accept`
  and `tldr write` with no ledger print `no_ledger` at exit 1, the
  draft dispatcher's code, as P4's `NoLedger` rule says.
- **F3 for writes**: `assert_same_dict` takes a `between` callable,
  run between its text and its `--json` run. The tests'
  `tests/cli/_authored.py` puts the tree back as it was before the
  text run there, then checks the `--json` run wrote the same bytes.
- **`spec seed`'s parser moved into `_add_seed_parser`.** `spec.py`'s
  `build_parser` is at 25 statements with this branch's flags and
  would be at 27 with P6's `show` and `status` flags (found by a
  trial rebase onto P6); the split is forced by the two PRs' sum.

Tests edited: five core tests in `test_dossier_writes.py`, and one
in each of `test_dossier_reads.py`, `test_figure_builders.py` and
`test_tldr.py`, compared a whole payload and now expect the envelope
and `notes`. The census lists changed by the thirteen verbs' lines
alone. No exit-code assertion changed.

Proof, on 062c31b29 and aa551a372 (the code head before the parser
split), the suite again on 3212a7bb0: 12,372 test IDs before and
12,469 after; none removed, 97 new (45 in the two new test files,
39 F4's and 13 F6's, parametrised by the thirteen verbs). 12,363
passed and 9 skipped before, 12,460 and 9 after (3212a7bb0 the
same), 100% line and branch on each; for `-m "not slow"` with
`coveragerc-windows.toml`, 11,958 and 12,055, 100%. The parser dump
(149 paths): 113 identical, and 36 that differ only by the `--json`
action of the thirteen leaves' parsers, in both forms (26 parsers);
3212a7bb0's dump is aa551a372's. The `--help` import sets are
identical. S12's CLI harness (1,558 invocations), base and head side
by side in directories of equal length: from a checkout, 1,532
identical once the version and the directory name are masked (no
traceback line moved), 26 `--help` texts of the thirteen differing
by the `--json` line alone; every stderr and exit code identical;
its 106 filed files identical. From an installed wheel the same:
1,532 identical, the same 26 help texts, its 46 files identical, and
the wheel's file list identical but for the version. A P8
sample-project script (`p8/smoke/sample_p8.py`: 79 text runs, before
and after a sync, each write's twin started from a copy of the
project as the text run found it, with refusals, existing targets,
a stale outline, a gate failure and six merged-stream twins), by
both forms from a checkout and a wheel, on aa551a372 and 3212a7bb0:
every text run identical to base in stdout, stderr, exit code and
the files it wrote (snapshot `taken_at` and sync's timing masked),
with or without the twins between them; at head 78 twins a root, 41
payload documents whose `render_text` is the twin's stdout and 37
refusal documents (`refused` 16, `not_found` 8, `conflict` 7,
`outside_project` 4, `no_ledger` 2), each with its twin's exit code,
a canonical `command`, its twin's stdout and stderr on stderr and
the files its twin wrote, byte for byte (base ran the text runs
alone). Not run: C5, the suite trace.

Lessons for P9:

- A write's F3 test needs the tree put back between the text and
  the `--json` run: `assert_same_dict(..., between=...)` with
  `tests/cli/_authored.py`'s `Written(root).between`, and
  `Written.changed()` after it.
- Two PRs that each add a parser line can sum past the 25-statement
  limit; a trial rebase onto the PR before shows it.
- The harnesses are in the scratchpad's `p8/`: `cap/` and `cah/`
  (S12's, writing to `/tmp/p8a-outside` and `/tmp/p8h-outside` so
  both can run at once), `cmp_cap.py` (P5's, with this version
  pair), `c1_p8.py`, and `smoke/sample_p8.py` with `runall.sh` and
  `cmp_p8.py` (`text`, `twins`).

### P9, JSON Lines and close (7.6.0)

Landed in six commits: the `progress` events, the decorator's notes
collector and `envelope_of`, the JSON Lines stream with its tests, the
docs, the bump to 7.6.0 (#1275's one MINOR), and this outcome. `corpus
sync --json` and `enrich --json` print JSON Lines through
`cli/_run.run_lines`: a `start` line (`kind`, `verb`, `command`,
`version`) before the lock is taken, each event as `{"kind": ...,
**event}` in one write and a flush, then one terminal line, `result`
(the one-document payload with `kind` first), `refusal` (D1's document
with `kind` first), `interrupted` or `error`. `build_sync` and
`build_enrich` are decorated with `results.command` and an
`Invocation` each, so both payloads carry the envelope and `notes`.
Text mode goes through `_run.run` and prints what it printed before.
F1's `WITHOUT_JSON` and `NOT_ENVELOPED` are removed: every leaf but
`init`, `install` and `webapp` takes `--json` and has a builder.

Differences from the plan, each the smallest change that worked:

- **The decorator wraps `on_event`.** Sync and enrich install their
  caller's sink themselves, below the decorator's, so a note sent there
  never reached the decorator's collector. `results.command` now wraps
  a builder's `on_event` argument in the same collector, so `notes`
  holds those notes too, and the sink still receives every event.
- **`results.envelope_of`** gives the envelope a builder will carry
  before it runs; the `start` line uses it, and `refused` is built on
  it.
- **`progress` events.** Sync's is emitted in `sync_pool._progress`
  beside the `[k/N]` log record (moved out of `_drain_pool`, which the
  event would have taken to 26 statements); text mode renders nothing
  for it. Enrich's docling counter was a `say()` report: it is now a
  `progress` event (`stage`, `done`, `total`, `item`) plus `say()`'s
  file record through `log_only`, and `cli/enrich.py` prints the same
  line from it. `embed`'s counter was already typed (`embed_reached`,
  `embed_done`) and is unchanged. Sync's `outcome` is `parsed`,
  `failed` or `backend_unavailable`.
- **A `KeyboardInterrupt` under `--json` exits 130** wherever it lands,
  as E4 says. In text mode a Ctrl+C during a serial parse or the embed
  stage still ends in the traceback (signal exit and 1, as before), so
  those two cases' exit codes depend on the mode; the pools' guard
  exits 130 in both.
- **Only the refusals a command printed before are a `refusal` line**
  (`REFUSALS`: sync's two, enrich's three). Any other exception,
  `Refusal` or not, writes an `error` line (`Type: message`) and then
  leaves as in text mode, traceback and exit code alike.
- **The refusal's sentence goes to stderr** under `--json`, with its
  prefix, as D2 says; enrich printed it on stdout in text mode.
- **Tests.** F9 is `tests/cli/corpus/test_sync_json_lines.py` and
  `tests/cli/test_enrich_json_lines.py`; their SIGINT tests start a
  child and read its lines, so they are exempt from the `run_python`
  scan (it waits for the child), skip on Windows and reuse fixture
  citekeys. F3 for the two is `assert_same_lines` in
  `tests/cli/_same_dict.py`: the text run's stdout equals the `--json`
  run's events rendered by the verb's `render_event` plus
  `render_text` of its `result` line. F6 runs both verbs, checking the
  `start` and the `refusal` or `error` line.

The checklist of #1275, checked on this branch:

| Item | Status | Evidence |
| --- | --- | --- |
| Every command but `init`, `install`, `webapp` takes `--json`, from a `build_<verb>()` in `core/` | met | `test_json_census.py`: `test_every_leaf_but_the_excluded_takes_json` and `..._has_registered_builders`, both against an empty set |
| A test per command shows text and `--json` come from one dict | partly met | F3 covers every such leaf but `NOT_ONE_DICT`'s four (`review figure`, `draft tldr show`, `draft dossier status`, `draft diff`), whose text reads fields or a view their document does not print; listed since P1 to P6 |
| Every payload carries the envelope and one-document payloads `notes`; `dossier versions` an object; aids keep `notice`, `aid`, `draft`; no timestamp | met | `test_every_registered_payload_declares_the_envelope_and_no_refusal`; P2's `dossier_versions`; P1's aid tests; `test_envelope.py`'s no-clock test (a payload field that records a time, as `snapshot`'s `taken_at`, is the command's data, not the envelope's) |
| A test checks each `verb` names a leaf | met | `test_every_registered_verb_is_a_leaf`; the schema half is #1276's |
| `sync --json` and `enrich --json` print JSON Lines | met | F9, and the sample-project twins below |
| Exit codes unchanged but `dossier status --json`; `command` pins edited | met, with E4's interrupt | No exit-code assertion edited in P9 (nor, per their outcomes, in P1 to P8 but Q10's). Under `--json` an interrupt exits 130 (E4), where text mode's serial-parse and embed interrupts end in a traceback |
| A test walks `HELP` and every parser's modes and fails on a missing `--json` | met | `test_every_leaf_but_the_excluded_takes_json` over `_census.leaves()` |
| `docs/CLI.md` documents the envelope and the two shapes | met | "Structured output (`--json`)" and its new "JSON Lines" subsection |
| Line and branch coverage 100% | met | below |
| No citekey generated, guessed or rewritten; no new gate | met | no code path builds a citekey; the tests reuse fixture keys (`smith_example_2024`, `doe_broken_2023`, `a2024`, `b2025`) |

Proof, on abfb4d35c and dd250bbad (the code head; 2c15504d5, the
final head, differs by `ruff format` alone: one wrapped line, two
blank lines and a joined signature): 12,591 test IDs before and
12,627 after; two removed, F1's two census tests renamed without "and
the listed", and 38 new (13 and 10 in the two F9 files, 6 F4's and 2
F6's parametrised by the two verbs, 1 F1, 3 for the decorator, 1 for
sync's progress events). 12,582 passed and 9 skipped before, 12,618
and 9 after, 100% line and branch on both; for `-m "not slow"` with
`coveragerc-windows.toml`, 12,177 and 12,213, 100%. The touched tests
pass on the final head; `check_local.sh` rc 0 and `uv lock --check`
on it. The parser dump (149 paths): 144 identical, 5 differing only by
the `--json` action (`corpus sync` and `enrich` by both forms, and
`enrich --stages docling`'s module form). S3's sync smoke and S4's
enrich smoke, rerun from `p9/smoke3` and `p9/smoke4` on base twice and
on head, by both forms from a checkout and an installed wheel (46
commands each, 184 per side per smoke): text mode identical in stdout,
stderr, exit code, log lines, project tree, ledger rows and Chroma
records, with the noise two base runs show, but for the tracebacks'
frames (sync: no bib file and an unreadable ledger, 4 per run; enrich:
the embed interrupt, 2 per run), which pass through `_run.run` and the
decorator; enrich's docling interrupt in the checkout module-form run
landed after two documents at head and four at base, the timing noise
its base runs show too. A P9 script (`p9/smoke9/sample9.py`, checked
by `check9.py`), 32 twins by each form from the checkout, each `--json`
run started from a copy of the project its text run started from:
every line parses, opens with `kind`, starts with `start` and ends with
the one terminal line, every event kind is in its verb's union, and
sync's `progress` lines all precede its `parsed` lines. 20 `result`
twins (8 sync, 12 enrich: a clean, a no-op, a `--reparse` and a
four-worker sync, a rename, a prune, every enrich stage on CPU, an
unknown stage, `--target docker`, a draft scope and the whole run)
render the text run's stdout from their events and `result`, with its
exit code, its stderr less the notes and the same files, log lines,
ledger rows and Chroma records, but the docling pool's completion
order; 7 `refusal` lines (`writer_busy` 2, `refused` 2, `no_ledger`,
`conflict`, `unreadable_ledger`) with the text run's exit code and
sentence (on stderr); 4 `interrupted` lines at exit 130 (a four-worker
sync pool and a docling pool, where text mode exits 130 too; a serial
sync and the embed stage, where it ends in a traceback); and one
`error` line, sync on an unreadable ledger, exit 1 as in text mode.
Not run: the S12 CLI harness and C5, the suite trace.

For #1276:

- Each verb's event union is on its builder's module (`SyncEvent`,
  `EnrichEvent`); `ParseProgress` is in `core/corpus/sync_pool.py`
  and `StageProgress` in `core/corpus/enrich/_docling_pool.py`. The
  `start`, `interrupted` and `error` lines are built in
  `cli/_run.py` and have no `TypedDict` yet; a schema for the stream
  needs one for each, or an inline definition.
- Sync's and enrich's `result` lines are their payload types plus
  `kind`; neither payload declares `kind` (F1 checks).
- The 7.5.4 missing-draft fix changes `cli/_run.py` too: a trial
  cherry-pick of this branch's code onto it applied cleanly, and the
  cli and corpus tests and `test_results.py` passed there (3,927).
