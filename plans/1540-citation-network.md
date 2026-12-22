# Citations: the importer's citation network in the Corpus pane

Status: **built, pending merge** on branch `1540-citation-network`.
Written 2026-12-21 for issue #1540, against `main` at 4078e388e (9.28.3). The
owner's one change: filters are not hardcoded; the core reads the node
attributes from the GEXF, and hands the resulting filters to the webapp and the
CLI together with the network (Rulings 11 to 15).

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task-by-task. Steps
> use checkbox (`- [ ]`) syntax for tracking.

**Goal:** show `citation-network.gexf`, written by chitragupta-importer, as a
filterable table and graph under a new **Citations** group, and as
`chitragupta corpus citations`.

**Architecture:** the core reads and checks the GEXF, joins corpus nodes to the
ledger, and filters and sorts. The CLI and one read route call the same
builder. The filters, the table's columns and the Details list all follow from
the attributes the file declares, so a new attribute in the importer needs no
change here. The webapp loads the unfiltered network once for the canvas and
Details, and asks again, filtered, for what to show.

**Tech stack:** Python standard library (`xml.etree`, `sqlite3`); argparse;
FastAPI/pydantic read routes; Vue 3, Pinia, cytoscape 3.34.2; vitest and the
Chrome e2e harness. No new dependency.

**Spec:** issue #1540. The file format is chitragupta-importer's
`docs/adr/0010-citation-network-file.md` and
`src/chitragupta_importer/network/gexf.py`, v0.4.0.

**Wireframes:** six boards over the real webapp, on the sample project with
made-up outside papers: `01-table`, `02-filters`, `03-graph`, `04-no-file`,
`05-missing-preset-stale`, `06-phone`
(<https://claude.ai/artifact/86ZAN2TVj2WwfFaWpGDMeF>). Ruling 11 supersedes
two details: the **Papers** picker goes, since `kind` is one more filter in
the panel, and labels are the attribute names, not the boards' wording.

## Global constraints

- **Optional.** Without the file, both surfaces show one message and stop. No
  other command, screen, `doctor` or `sync` mentions the file or changes.
- Works in the base install: no networkx.
- The webapp and CLI never contact OpenAlex and never write.
- An outside paper has an OpenAlex ID, never a citekey. Test fixtures use only
  the sample project's citekeys and `W1000000001`-style IDs.
- An unknown value is absent, never `0`, `""` or `false`.
- **No list of attribute names decides a filter, a column or a Details row**,
  in Python or TypeScript. Names may appear only where Ruling 15 allows.
- Functions stay within 25 statements and modules within 250 lines
  (`docs/CODE-STANDARDS.md`); comments only for binding constraints, none in
  tests; line and branch coverage 100%.
- Initial JS stays under 150,000 B gzipped; the canvas is a lazy chunk.
- One branch `1540-citation-network`, one PR, one MINOR bump, 9.31.0
  (#1544 took 9.29.0 and #1533, built in parallel, has 9.30.0). No AI
  co-author lines.

## Rulings

1. **The menu group is always there**, with or without the file. Hiding it
   would leave nobody a way to learn the feature exists.
2. **No file is a stage, not a fault.** The payload's `view` is `no_network`;
   the CLI prints the message and exits 0, and the route answers 200, as
   `corpus ledger` does for `no_ledger`. Bad options still exit 2 first.
3. **A file that is there but unusable is a refusal** (exit 1, HTTP 422). The
   webapp shows the reason in place of the views.
4. **Location:** `citation-network.gexf` beside `[bib] path`. No config key.
5. **Link counts are to corpus papers only, over the whole network.** The
   column is "Corpus links". Details lists every neighbour and says how many
   are in the corpus, since the two numbers differ for a corpus paper.
6. **The layout is computed once, for the whole network.** A filter change
   toggles a class; no paper moves.
7. **The core owns the presets.** Every `network` payload carries them, and
   the webapp applies those values, so the two surfaces cannot drift.
8. **On the narrow tier** the presets move into the More filters panel.
9. **Filter requests write one brief console line** and never open the
   console. The unfiltered load and the Details reads are not logged.
10. **Details asks the core** with `?paper=`, as Topics does.
11. **The core gives the filters along with the network**, in the same
    payload (`fields`). The webapp and the CLI's text never read the file and
    hold no list of filters; they draw what the payload describes. A field
    is an attribute the GEXF declares, by its GEXF `title` and
    `type`, in the file's order. The core adds three of its own first:
    `corpus_links`, `corpus_cites` and `corpus_cited_by`, which win over an
    attribute of the same name. A label is the name with `_` as spaces and a
    capital first letter.
12. **The kind of control follows from the type and the values:**

    | GEXF type | Kind | Control |
    | --- | --- | --- |
    | `integer`, `long`, `float`, `double` | `range` | from, to |
    | `boolean` | `boolean` | any, yes, no, unknown |
    | any other, few distinct values | `choice` | tick list with counts, and unknown |
    | any other | `text` | contains |

    A string is split on `"; "` into items, the importer's way of writing a
    list. It is a `choice` when it has at most 3 distinct items, or at most
    100 and no more than half as many as the papers that have a value.
13. **One filter grammar, `NAME:VALUE`**, in the CLI (`--filter`, repeatable),
    the route (`filter`, repeated) and the page's URL:

    | VALUE | Means |
    | --- | --- |
    | `10..`, `..20`, `10..20`, `10` | range, ends included |
    | `true`, `false`, `yes`, `no` | boolean |
    | `review` | choice: equal, ignoring case; text: contains |
    | `known`, `unknown` | any kind: the paper has, or lacks, a value |

    Repeating a name means OR; different names mean AND. NAME is the longest
    declared name the expression starts with, so a name may hold a colon.
    There are no flags per attribute: argparse and the committed schemas are
    fixed before any file is read.
14. **Corpus papers' `title`, `authors`, `venue` and `doi`** are filled from the
    ledger when the file declares those attributes, so filtering on them does
    not hide the whole corpus.
15. **Names the code may know** are the format's contract, each used for a
    meaning, never to offer a filter: `kind` (colour, shape, may it be cited),
    `retracted` (the warning mark), `cited_by_count` (node size),
    `maybe_corpus` and the unmatched-paper attributes (the notes in Details),
    `doi` and `openalex` (their links), Ruling 14's four, and the two presets' own
    expressions. All but `kind` may be missing from a file, and then that
    mark, size, note or preset is simply not there.

## The missing-file message

Text mode prints exactly this. `papers` is the bib file's directory, relative
to the project when inside it and shell-quoted in the command:

```text
No citation network yet.
This view is optional. It reads papers/citation-network.gexf, and this project
does not have that file. Everything else works without it.

To build it, run this in your project folder:
    chitragupta-importer network --out papers

It needs chitragupta-importer 0.4.0 or later and a free OpenAlex key in
OPENALEX_API_KEY. A first build takes about 25 minutes for 600 papers.
```

The webapp draws the same content from the payload's `path` and `build`
fields, with a **Check again** button (board 04): no toolbar, table, canvas or
Details, and no further request until the button is pressed.

## Review focus

1. **The importer rewrites the file while the webapp is open.** The next
   request reads the new file, and a selected paper that is gone reads "This
   paper is no longer in the network". (Tasks 1 and 5)
2. **An older bibliography, or no ledger yet.** The network still shows;
   corpus papers missing from the ledger appear by citekey with no reader
   link. (Task 2)
3. **A saved link or preset names an attribute the new file lacks.** The
   toolbar stays, with the core's reason and Clear filters. (Tasks 2 and 6)
4. **Filters that match nothing** say "No paper matches these filters" beside
   Clear filters, not the missing-file message. (Tasks 5 and 6)
5. **Two quick filter changes whose answers arrive out of order:** the last
   change wins. (Task 5)
6. **Hostile or odd text**: markup in a value or an attribute's name, a
   `javascript:` URL. Drawn as text; only `http(s)` is a link. (Task 5)

## File structure

| File | Responsibility |
| --- | --- |
| `chitragupta/core/corpus/citations/__init__.py` | re-exports `build_citations` and the payload types |
| `chitragupta/core/corpus/citations/_gexf.py` | bytes to `Network`: checks, typed attributes, build record, cache |
| `chitragupta/core/corpus/citations/_papers.py` | `Network` + ledger to `Paper` rows: link counts, Ruling 14's fill |
| `chitragupta/core/corpus/citations/_fields.py` | papers to `Field`s: kind, range, choices, labels |
| `chitragupta/core/corpus/citations/_filters.py` | the grammar, matching, unknown counts, sorting, presets |
| `chitragupta/core/corpus/citations/_view.py` | payload types, `INVOCATION`, `build_citations` |
| `chitragupta/cli/corpus/citations.py` | parser and text rendering |
| `chitragupta/webapp/_routes/citation_reads.py` | query model and `ReadRoute` |
| `frontend/src/api/citations.ts`, `frontend/src/stores/citations.ts` | fetch and state |
| `frontend/src/citations/` | `query.ts`, `elements.ts`, `palette.ts`, and the `Citations*` components |

---

### Task 1: Read and check the GEXF

**Files:** create `_gexf.py` and `__init__.py` (above); modify
`chitragupta/core/config.py`, `tests/conftest.py` (its path-override table);
create `tests/fixtures/citations/make_network.py` and `network.gexf`; test
`tests/core/corpus/test_citations_gexf.py`.

**Interfaces, produces:**

```python
config.CITATION_NETWORK_PATH: Path   # BIB_FILE_PATH.parent / "citation-network.gexf"

class CitationNetworkError(Refusal, RuntimeError): ...

@dataclass(frozen=True)
class Network:
    attributes: Mapping[str, str]                                # title -> GEXF type, in file order
    labels: Mapping[str, str]                                    # node id -> label
    nodes: Mapping[str, Mapping[str, str | int | float | bool]]  # node id -> title-keyed values
    edges: tuple[tuple[str, str], ...]                           # (citing, cited)
    built: str | None                                            # <meta lastmodifieddate>
    record: Mapping[str, str]                                    # the description's key=value lines

def read_network(path: Path) -> Network | None: ...              # None: no such file
```

- [ ] **Step 1: The fixture.** `make_network.py` builds the graph with the
  importer's own `build_graph` and `gexf_text`, and says in its docstring how
  to rerun it (`uv run --with chitragupta-importer==0.4.0`). It is not run by
  the suite; `network.gexf` is committed. Contents, which later tasks count on:
  - Corpus: the sample project's five citekeys. `sample_ml_anomaly_2023` is
    unmatched (`no-match`, missing `doi`, no edges); the others are matched.
    `sample_dt_sync_2023` has no `fwci`.
  - Outside, `W1000000001` to `W1000000006`, with the wireframes' values:

    | ID | label | citations | retracted | other |
    | --- | --- | --- | --- | --- |
    | …1 | Holm 2017 | 1840 | false | cited by overview, sync, factory, interop |
    | …2 | Iversen 2019 | 322 | false | cited by overview, sync, interop |
    | …3 | Juul 2018 | 87 | true | cited by overview, sync, factory |
    | …4 | Krogh 2026 | 12 | false | `review`; cites overview, sync, factory, interop |
    | …5 | Lund 2025 | 4 | false | cites overview, factory, interop |
    | …6 | Farah 2023 | 15 | false | `maybe_corpus=sample_ml_anomaly_2023`; cites overview, sync, factory |

  - Corpus edges: overview to sync, factory and interop; sync to interop;
    factory to interop. In all 11 nodes and 25 edges.
  - `bibliography_sha256` is the sample project's `bibliography.bib`.

- [ ] **Step 2: Failing tests**

```python
def test_reads_nodes_edges_and_record():
    net = read_network(FIXTURE)
    assert (len(net.nodes), len(net.edges)) == (11, 25)
    assert net.nodes["W1000000001"]["cited_by_count"] == 1840
    assert net.nodes["W1000000003"]["retracted"] is True
    assert "fwci" not in net.nodes["sample_dt_sync_2023"]
    assert net.record["version"] == "1"
    assert list(net.attributes)[0] == "kind" and net.attributes["fwci"] == "double"

def test_no_file_is_none(tmp_path):
    assert read_network(tmp_path / "none.gexf") is None

def test_attributes_resolve_by_title_not_position(tmp_path):
    assert read_network(renumbered(tmp_path)).nodes == read_network(FIXTURE).nodes

@pytest.mark.parametrize("edit, says", [
    (truncate, "is not valid XML"),
    (add_doctype, "has a DOCTYPE"),
    (not_utf8, "is not UTF-8"),
    (drop_description, "was not written by chitragupta-importer"),
    (version_2, "is format version 2; this chitragupta reads version 1"),
    (year_is_text, "has a bad value for year"),
    (fwci_is_nan, "has a bad value for fwci"),
    (kind_missing, "has a paper with no kind"),
    (attribute_twice, "declares year twice"),
    (edge_to_nowhere, "has a link to a paper it does not list"),
    (oversized, "is larger than 64 MB"),
])
def test_unusable_file_is_refused(tmp_path, edit, says): ...

def test_an_attribute_nobody_has_heard_of_is_read(tmp_path): ...  # `<attribute title="h index" type="integer">`
def test_a_declared_default_fills_nodes_without_a_value(tmp_path): ...
def test_second_read_is_cached_and_a_rewrite_is_not(tmp_path): ...  # parse once; new mtime/size parses again
def test_directory_or_unreadable_file_is_refused(tmp_path): ...
```

- [ ] **Step 3:** Run
  `python -m pytest tests/core/corpus/test_citations_gexf.py -q`.
  Expected: import errors.
- [ ] **Step 4: Implement.** Order matters: `stat` size, read bytes, strict
  UTF-8 decode, refuse any `<!DOCTYPE` in the text (a legitimate `<` is
  escaped, so a search of the whole text cannot misfire, and one that stopped
  at `<gexf` could be fooled by a comment), then `ElementTree.fromstring`.
  Every message starts with the path. Cache one entry, keyed by path,
  `st_mtime_ns` and `st_size`, under a lock: webapp reads run in threads.
- [ ] **Step 5:** Run again. Expected: all pass. Commit.

### Task 2: Papers, fields, filters and the payload

**Files:** create `_papers.py`, `_fields.py`, `_filters.py`, `_view.py`; test
`tests/core/corpus/test_citations_papers.py`, `test_citations_fields.py`,
`test_citations_filters.py`, `test_citations_view.py`.

**Interfaces, consumes:** `read_network`, `Network`, `ledger.read_connection`,
`ledger.NoLedger`, `bib_names`. **Produces:**

```python
Scalar = str | int | float | bool

class Paper(TypedDict):
    id: str
    name: str                          # the file's label
    kind: Literal["corpus", "external"]
    in_ledger: bool
    title: str | None                  # ledger for a corpus paper, else the file
    authors: list[str]
    venue: str | None
    values: dict[str, Scalar | list[str]]   # by field name; an unknown value has no key;
                                            # a string holding "; " is a list

class Choice(TypedDict):
    value: str
    count: int

class Field(TypedDict):
    name: str
    label: str
    kind: Literal["range", "boolean", "choice", "text"]
    known: int                         # papers with a value
    min: int | float | None            # range only
    max: int | float | None
    choices: list[Choice]              # choice only; most frequent first, then by value

class Preset(TypedDict):
    name: Literal["missing", "influential"]
    label: str
    filters: list[str]
    sort: str
    desc: bool

def build_citations(*, filters: Sequence[str] = (), find: str | None = None,
                    missing: bool = False, influential: bool = False,
                    paper: str | None = None, fields: bool = False,
                    sort: str | None = None, desc: bool = False) -> CitationsPayload
```

`CitationsPayload` is one of four views, each an `Envelope` and `Noted`:

| `view` | Fields |
| --- | --- |
| `no_network` | `path`, `build` (the importer command) and `message` (the text above) |
| `network` | `papers: list[Paper]` in sort order, `edges: list[Edge]`, each `{citing, cited}` (both ends kept), `total: int`, `hidden_unknown: list[{name, count}]`, `hidden_unknown_total: int`, `fields: list[Field]` over the whole file, `filters: list[str]` and `find` as resolved, `sort`, `desc`, `presets: list[Preset]`, `built`, `stale: bool`, `build` |
| `fields` | `fields`, `presets`, `total` |
| `paper` | `paper: Paper`, `cites: list[Paper]`, `cited_by: list[Paper]` (all neighbours), `fields`, `advice: list[str]` (what an outside, unmatched or unsynced paper means and how to fix it; both surfaces draw it) |

Presets, offered only when every name but one asked to be `unknown` is a
field (a file with no `maybe_corpus` at all declares no such attribute, and
that clause is then dropped as true of every paper):

| Name | Label | Filters | Sort |
| --- | --- | --- | --- |
| `missing` | Missing from my corpus | `kind:external`, `maybe_corpus:unknown` | `corpus_links`, descending |
| `influential` | Influential in my corpus | `kind:corpus` | `cited_by_count`, descending |

- [ ] **Step 1: Failing tests, papers**

```python
def test_counts_are_corpus_neighbours_only():
    assert counts("sample_dt_overview_2024") == {"corpus_links": 3, "corpus_cites": 3, "corpus_cited_by": 0}
    assert counts("W1000000004") == {"corpus_links": 4, "corpus_cites": 4, "corpus_cited_by": 0}

def test_corpus_paper_takes_title_authors_venue_from_the_ledger(): ...
def test_the_ledger_fills_only_attributes_the_file_declares(): ...
def test_without_a_ledger_every_paper_is_there_and_none_in_ledger(): ...
def test_paper_missing_from_the_ledger_is_named_by_citekey(): ...
def test_outside_paper_is_never_in_ledger_even_if_its_id_is_a_ledger_key(): ...
```

- [ ] **Step 2: Failing tests, fields**

```python
def test_fields_are_the_derived_three_then_the_files_own_in_order(): ...
@pytest.mark.parametrize("name, kind", [
    ("corpus_links", "range"), ("year", "range"), ("fwci", "range"),
    ("retracted", "boolean"), ("matched", "boolean"),
    ("kind", "choice"), ("work_type", "choice"), ("subfield", "choice"),
    ("unmatched_reason", "choice"), ("title", "text"), ("doi", "text"),
])
def test_kind_follows_from_type_and_values(name, kind): ...

def test_a_new_attribute_becomes_a_field_and_a_removed_one_goes(tmp_path):
    names = field_names(with_attribute(tmp_path, "h index", "integer", {"W1000000001": 12}))
    assert "h index" in names
    assert "fwci" not in field_names(without_attribute(tmp_path, "fwci"))

def test_label_of_cited_by_count_is_cited_by_count_in_words(): ...   # "Cited by count"
def test_a_list_value_counts_each_item(): ...                        # "doi; year" -> doi 1, year 1
def test_choice_limits(): ...   # 3 of 3 choice; 4 of 7 text; 4 of 8 choice; 101 of 1000 text
def test_a_files_own_corpus_links_does_not_replace_ours(tmp_path): ...
```

- [ ] **Step 3: Failing tests, filters** (over the fixture, with the sample
  project's five papers in the ledger)

```python
CASES = [
    ([], 11, []),
    (["cited_by_count:10.."], 9, [("cited_by_count", 1)]),
    (["fwci:1.."], 8, [("fwci", 2)]),
    (["kind:external", "maybe_corpus:unknown"], 5, []),
    (["maybe_corpus:known"], 1, []),
    (["corpus_links:4.."], 2, []),
    (["corpus_cites:3.."], 4, []),
    (["retracted:true"], 1, [("retracted", 1)]),
    (["retracted:unknown"], 1, []),
    (["matched:no"], 1, [("matched", 6)]),
    (["year:2024.."], 3, []),
    (["year:..2018"], 2, []),
    (["year:2023"], 3, []),
    (["work_type:review", "work_type:article"], 10, [("work_type", 1)]),
    (["work_type:review", "work_type:unknown"], 3, []),
    (["WORK_TYPE:Review"], None, "no attribute"),
    (["work_type:Review"], 2, [("work_type", 1)]),
    (["title:survey of twin"], 1, []),
]
def test_find_needs_every_word_in_the_id_name_or_any_text_value(): ...   # "TWIN maintenance" -> 1
def test_a_filter_on_an_attribute_added_yesterday_works(tmp_path): ...   # "h index:10.."
def test_the_longest_name_wins_when_a_name_holds_a_colon(tmp_path): ...
def test_a_paper_failing_a_known_filter_is_not_counted_as_unknown(): ...
def test_unknown_in_two_filters_counts_once_in_the_total(): ...
def test_unknown_values_sort_last_both_ways(): ...
def test_default_sort_is_corpus_links_descending_then_name(): ...
def test_sort_takes_any_field_or_name(): ...

@pytest.mark.parametrize("bad", ["year", "year:", "year:abc", "year:2024..2020",
                                 "retracted:maybe", "h_index:3", ":3"])
def test_a_bad_filter_is_a_usage_refusal(bad): ...
    # an unknown name's message lists this file's names
```

- [ ] **Step 4: Failing tests, view**

```python
def test_no_file_stops_before_the_ledger(monkeypatch):
    monkeypatch.setattr(ledger, "read_connection", fail)
    payload = build_citations()
    assert payload["view"] == "no_network"
    assert payload["build"] == "chitragupta-importer network --out papers"

def test_missing_preset():
    assert ids(build_citations(missing=True)) == [
        "W1000000001", "W1000000004", "W1000000002", "W1000000003", "W1000000005"]

def test_influential_preset():
    assert ids(build_citations(influential=True))[0] == "sample_std_interop_2021"

def test_presets_adapt_to_the_file(tmp_path): ...
    # no maybe_corpus: missing keeps kind:external alone; no cited_by_count: influential is not offered,
    # and asking for it is a UsageRefused
def test_a_preset_can_be_narrowed_but_not_contradicted(): ...
    # missing + "year:2020.." works; missing + "kind:corpus", and both presets, are UsageRefused
def test_stale_when_the_bibliography_changed(): ...      # and False when the hash matches
def test_stale_when_the_bibliography_is_gone(): ...
def test_paper_view_lists_every_neighbour(): ...         # overview: cites 6, cited_by 3
def test_unknown_paper_is_not_found(): ...               # NotFound, exit 1, HTTP 404
```

- [ ] **Step 5:** Run the four files; expected: import errors. Implement. A
  paper is counted in `hidden_unknown` only when it fails no filter on a known
  value. With no file, filters cannot be checked, so `no_network` answers
  whatever they say.
- [ ] **Step 6:** Run again; expected: all pass. Commit.

### Task 3: `chitragupta corpus citations`

**Files:** create `chitragupta/cli/corpus/citations.py`; modify
`chitragupta/cli/corpus/__init__.py` (`VERBS` and the docstring's list),
`chitragupta/cli/command_help.py`, `chitragupta/core/policy/rows.py`
(`Row(134, "corpus citations", 1, **_RD)`, or the next free number),
`chitragupta/core/policy/display.py` (all its options); regenerate
`assets/schemas/` with `python scripts/gen_schemas.py`; test
`tests/cli/corpus/test_citations.py`, `tests/cli/test_json_refusals.py`.

**Flags:** `--filter NAME:VALUE` (repeatable), `--find`, `--missing`,
`--influential`, `--fields`, `--paper ID`, `--sort NAME`, `--desc`, `--json`.
`--help` shows the grammar with four examples and points to `--fields`.

- [ ] **Step 1: Failing tests**

```python
def test_missing_file_prints_the_message_and_exits_0(capsys):
    assert citations.main([]) == 0
    assert capsys.readouterr().out == MESSAGE      # the text above, verbatim

def test_missing_file_as_json(capsys): ...         # view == "no_network", exit 0
def test_lists_one_line_per_paper(capsys): ...
    # aligned: ID, name, kind, corpus links, then the sorted-by field if another; unknown prints "-"
def test_fields_prints_what_can_be_filtered(capsys): ...
    # "cited_by_count  range  4..1840  (10 of 11 papers)"; "work_type  choice  article 8, review 2  (10 of 11 papers)"
def test_help_works_without_a_file_or_config(capsys): ...
def test_says_what_was_hidden(capsys): ...
    # last line: "9 of 11 papers. 1 hidden: cited_by_count unknown."
def test_retracted_is_marked(capsys): ...
def test_stale_note_goes_first(capsys): ...
def test_paper_text_says_an_outside_paper_cannot_be_cited(capsys): ...
def test_unmatched_paper_text_gives_the_fix(capsys): ...
def test_bad_file_exits_1_and_bad_option_exits_2(capsys): ...
def test_no_match_says_so(capsys): ...             # "No paper matches these filters."
```

- [ ] **Step 2:** Run; expected: fail. Implement with `run()` from
  `cli/_run.py`, as `cli/corpus/topics.py` does.
- [ ] **Step 3:** Run
  `python -m pytest tests/cli tests/core/test_verdicts.py
  tests/core/test_write_census.py -q`.
  Expected: pass. The parity census fails until Task 4. Commit.

### Task 4: The read route and parity

**Files:** create `chitragupta/webapp/_routes/citation_reads.py`; modify
`_routes/__init__.py`, `_routes/read_views.py`; regenerate `assets/schemas/`;
test `tests/webapp/test_read_views.py`,
`tests/webapp/test_webapp_citations.py`,
`tests/feature-parity/_parity_cases_read.py` and `_parity_project.py`.

**Interfaces, produces:** `GET /api/corpus/citations`, one query field per
builder keyword. `filter` is `Many` and maps to `filters` in the builder and
`--filter` in `read_views.py`.

- [ ] **Step 1: Failing tests**

```python
def test_no_file_is_200_with_the_message(client): ...
def test_filters_reach_the_builder(client): ...      # ?filter=cited_by_count:10.. -> 9 papers
def test_repeated_filters(client): ...               # ?filter=work_type:review&filter=work_type:article
def test_bad_file_is_422_with_the_reason(client): ...
def test_unknown_paper_is_404(client): ...
def test_unknown_attribute_is_400_and_lists_the_names(client): ...
```

  Parity cases, each run on both surfaces and compared: no file; no filter;
  `--filter cited_by_count:10..`; `--missing`; `--influential`; two `--filter
  work_type:…`; `--fields`; `--paper W1000000004`; `--sort year --desc`; an
  unknown attribute; an unusable file.

- [ ] **Step 2:** Run; expected: fail. Implement as `ROUTES` in
  `topic_reads.py` does.
- [ ] **Step 3:** Run `python -m pytest tests/webapp tests/feature-parity -q`;
  expected: pass. Commit.

### Task 5: Menu, store, table, Details and the message

**Files:** modify `frontend/src/corpus/views.ts`, `corpus/CorpusIcons.vue`
(lucide `Quote`), `screens/CorpusScreen.vue`; create `api/citations.ts`,
`stores/citations.ts`, and in `citations/`: `query.ts`, `CitationsView.vue`,
`CitationsTable.vue`, `CitationDetails.vue`, `NoNetwork.vue`; move `loaded()`
from `stores/topics.ts` to `stores/loaded.ts`, where both stores use it; test
`frontend/tests/citations-*.test.ts`, `corpus-screen.test.ts`,
`breadcrumb.test.ts`.

**Interfaces, produces:**

```ts
// views.ts: CorpusGroup and CorpusKind gain "citations"; group label "Citations", after topics
{ id: "citations-table", path: "/corpus/citations/table", runs: ["GET /api/corpus/citations"], citations: "table" }
{ id: "citations-graph", path: "/corpus/citations/graph", runs: [], citations: "graph" }

export interface CitationsSettings { filters: string[]; find: string; sort: string | null; desc: boolean; sel: string | null }
// filters are Ruling 13's expressions as they are; the URL repeats `filter=`
export function parseSettings(query: LocationQuery): CitationsSettings;   // a bad value falls back to its default
export function toSettingsQuery(state: CitationsSettings): LocationQueryRaw;   // defaults left out

useCitationsStore(): { settings, whole, shown, paper, viewport,
                       setFilter(name: string, values: string[]), applyPreset, clearFilters, select, checkAgain }
```

`whole` is the unfiltered answer, `shown` the filtered one, `paper` the Details
answer: each a `Loaded<T>`. `shown` and `paper` are asked for only after
`whole` answers with `view: "network"`. Unlike `topics`, `shown` keeps its old
value while loading, so `loaded()` takes `{ keep: true }`.

- [ ] **Step 1: Failing tests**

```text
menu:     Citations comes right after Topics, with Table and Graph; its icon is in the strip
no file:  draws path, command and Check again; no toolbar, table, canvas or Details;
          exactly one request; Check again asks once more and shows the network if it has arrived
refused:  the core's reason and Try again, nothing else
table:    11 rows in the core's order; after Paper, a column for each range, choice and boolean field, in the
          payload's order, headed by its label; a payload with an extra field gains a column with no code change;
          an unknown value draws "—", never 0;
          a header click asks for that sort; "retracted" and "no OpenAlex match" are words, not only colour
empty:    "No paper matches these filters" with Clear filters
stale:    the note with the build date and command (board 05)
order:    answers for A then B arriving as B, A leave B shown
loading:  the old rows stay while a new answer is on its way
details:  a row for each field the paper has a value for, in the payload's order, by label;
          http(s) values and the DOI are links, "javascript:" and markup are plain text;
          corpus paper links to /paper/<citekey> only when in_ledger;
          the payload's `advice` is drawn as it is, one note per entry, and the page has no advice text of its own;
          "Cited by · 3 (0 in corpus)"; a neighbour is selectable; links open with rel="noopener noreferrer"
gone:     a selected paper the network no longer holds says so
url:      settings survive Table to Graph, a reload and a shared link; leaving Citations drops them
```

- [ ] **Step 2:** Run `npm test` in `frontend/`; expected: fail. Implement
  against boards 01, 04 and 05, with the Topics components' classes and
  `SplitPane`.
- [ ] **Step 3:** Run `npm test && npm run lint && npm run typecheck`;
  expected: pass, 100% coverage. Commit.

### Task 6: The filter toolbar

**Files:** create in `frontend/src/citations/`: `CitationsToolbar.vue`,
`MoreFilters.vue`, `FilterChips.vue`; test
`frontend/tests/citations-filters.test.ts`.

**Interfaces, consumes:** `useCitationsStore` and the payload's `fields`,
`presets`, `hidden_unknown` and `total`.

- [ ] **Step 1: Failing tests**

```text
the panel draws one control per payload field, by its kind, in order: choice, range, boolean, then text; it scrolls
a payload with an extra field gains a working control, and one without fwci has none, with no code change
each kind writes Ruling 13's expression: "10..", "..20", "10..20", "true", one per ticked choice, "unknown"
an expression from a link sets its control; one the controls cannot show still has a chip
a refused filter (an attribute this file lacks) shows the core's reason, with the toolbar and Clear filters
typing waits 250 ms after the last key; a pick or a tick asks at once
"9 of 11 papers" and "1 hidden: Cited by count unknown" match the payload, in a role="status" region
a chip per filtered field, by its label; its × clears that filter alone; Clear filters clears all, keeps sort and selection
a preset applies its payload filters and sort over cleared filters; only offered presets are drawn; it reads pressed only while the settings equal it
a choice list shows each value with its count, and has its own search box above 12 values
narrow tier: presets are inside More filters (board 06); the panel fits 390px with no sideways page scroll
one console line per answer, for example "$ chitragupta corpus citations --filter cited_by_count:10.."; the console stays shut
```

- [ ] **Step 2:** Run; expected: fail. Implement against boards 02 and 06.
- [ ] **Step 3:** Run the three commands of Task 5 Step 3; expected: pass.
  Commit.

### Task 7: The graph

**Files:** create in `frontend/src/citations/`: `elements.ts`, `palette.ts`,
`CitationsCanvas.vue`, `CitationsLegend.vue`; modify
`frontend/src/topics/palette.ts` (export its token reader for both); test
`frontend/tests/citations-elements.test.ts`, `citations-canvas.test.ts`;
create `frontend/e2e/citations.test.ts`.

**Interfaces, produces:**
`elementsFor(whole: NetworkPayload): ElementDefinition[]`, with node IDs
`p:<id>` and edge IDs `e:<index>`, and
`marksFor(whole, shown, selected): Map<string, string>`, element ID to classes.

- [ ] **Step 1: Failing unit tests**

```text
11 nodes and 25 edges; no ID is shared between a node and an edge
an edge's source is the citing paper; arrows are at the cited end
corpus is a circle, outside a square, retracted has its cross: each readable without colour
size grows with cited_by_count; an unknown count gets the smallest size and a dashed border, unlike a known 0;
with no such field in the file every node is one size and the legend drops the line
marksFor hides exactly the papers not in `shown`; selecting dims all but the paper and its neighbours
```

- [ ] **Step 2: Failing e2e tests** (real Chrome, fixture network)

```text
Table and Graph show the same IDs for no filter, cited_by_count:10.., and each preset
every node's position is identical before and after a filter change and after clearing it
zoom and pan survive a visit to the table
no CSP refusal and no <style> added by cytoscape
no serious axe violation on either view, light and dark; no sideways page scroll at 390px
without the file: the message, one request, no console error
```

- [ ] **Step 3:** Run both; expected: fail. Implement, loading
  `CitationsCanvas` with `defineAsyncComponent`. Lay out linked papers with
  `cose`; put unlinked ones in a grid beneath. Hide with `display: none`, so
  cytoscape hides their edges too.
- [ ] **Step 4: Measure** the first layout and one filter redraw in headless
  Chrome with a synthetic 700-paper, 4,000-link file (made in the test's
  scratch directory, not committed). Record both in the PR. If the layout
  takes over 3 s, lower `cose`'s `numIter` until it does not.
- [ ] **Step 5:** Run `npm test`, `npm run build`, `npm run size` and the e2e
  file; expected: pass, initial JS under budget. Commit.

### Task 8: Docs, version, PR

**Files:** `docs/web/EXPLORE.md` (a Citations section with table, graph and
no-file pictures), `docs/CLI.md` (verb, route table, tier list),
`docs/ZOTERO.md` (building the network), `docs/FEATURES.md`,
`docs/ARCHITECTURE.md` (the optional input), `docs/GROBID-CITATION-GRAPH.md`
(a note at the top: the importer's network covers this need, and why GROBID
cannot show who cites a paper), `frontend/e2e/docs-topics-screenshots.test.ts`
or a sibling for the pictures, `pyproject.toml`, `uv.lock`, this plan's Status.

- [ ] **Step 1:** Write the docs. Pictures come from the running app with the
  fixture network, not from the wireframes.
- [ ] **Step 2:** Check by hand on the sample project: no file; fixture file;
  touch the bib file for the stale note; truncate the GEXF for the refusal.
- [ ] **Step 3:** If the owner has a real network, open it and look for
  attributes or values the fixture lacks.
- [ ] **Step 4:** Run `bash scripts/check_local.sh`, the full Python suite and
  the e2e suite. A `.claude/worktrees` checkout needs
  `cp config.toml.example config.toml` first.
- [ ] **Step 5:** Bump the version, open the PR with "Closes #1540", and list
  the measurements and anything skipped.

### Task 9: Links and Open for corpus papers in Details

The owner's addition of 2026-12-22, with wireframes 07 to 10 on the page
above. **Files:** `_papers.py` (the ledger's DOI), `CitationCard.vue`,
`values.ts`, their tests, `docs/web/EXPLORE.md`, `docs/CLI.md`, the pictures.

- A corpus paper's `doi` is filled from the ledger when the file declares that
  attribute, as Ruling 14 does for title, authors and venue. The `doi` filter
  then covers the corpus as well.
- Under the heading, for both kinds: `OpenAlex <id>` and `DOI <doi>`, each a
  link, each only when known. A corpus paper's ID is its `openalex` value, an
  outside paper's is its own ID. The two no longer repeat in the field rows.
  Ruling 15 gains `openalex`, for its link.
- **Open** at the top right, for a corpus paper in the ledger: the paper in the
  existing `PaperOverlay`, whole, from its start. Closing returns the focus to
  Open and leaves the view, the filters and the canvas as they were. An outside
  paper has no Open: its text is not in the corpus.

- [ ] **Step 1: Failing tests**, core: the ledger's DOI fills `doi`; a file
  that does not declare `doi` gains none; the file's own value for an outside
  paper stays; the field's `known` count and `doi:known` cover both kinds.
- [ ] **Step 2: Failing tests**, webapp: both links for both kinds; none for a
  missing or odd ID; an encoded DOI; Open only when `in_ledger`; the overlay
  opens the paper and gives focus back; choosing another paper closes it.
  E2E: open and close over the graph, no node or view moved.
- [ ] **Step 3:** Implement, update the docs and the pictures, run the checks
  of Task 8 Step 4. Commit.

## Out of scope

Running the importer from chitragupta, calling OpenAlex, adding outside papers
to the corpus, Path and cluster views, PageRank, "similar work" edges.
