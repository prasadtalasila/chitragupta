# Author profiles, phase 2: the catalogue as data

> **For agentic workers:** REQUIRED SUB-SKILL: Use
> superpowers:subagent-driven-development (recommended) or
> superpowers:executing-plans to implement this plan task by task. Steps use
> checkbox (`- [ ]`) syntax for tracking.

**Goal:** Ship the technique catalogue as TOML that code can read, and generate
the tables and shapes of its docs pages from it.

**Architecture:** `assets/profiles/writing/catalogue/` holds one TOML file for
each docs page, and `shapes.toml`. A small core package reads and checks them. A
developer script writes them into marked blocks of the docs pages; the prose
around the blocks stays hand-written.

**Tech Stack:** Python standard library (`tomllib`), pytest.

**Spec:** [1723-author-profiles-design.md](1723-author-profiles-design.md), "The
catalogue"

## Global constraints

- No new dependency. 100% line and branch coverage. Modules under 250 lines.
- Tests carry no docstrings and no full-line comments. Other code carries a
  comment only for a binding constraint.
- No issue number in `docs/`, `assets/` or code.
- Core code never prints or exits. It imports nothing from `core/draft`,
  `core/review`, `cli` or `webapp`.
- A citekey is never generated, guessed or rewritten.
- No command, skill or webapp screen changes in this phase.
- The version stays 9.61.0. Commits name no AI co-author.

## Review focus

- **One bad entry in the author's file:** the others still load, and the bad one
  is named (Task 2).
- **The author's file is not TOML, or not UTF-8:** one fault that names the file,
  and the shipped catalogue still loads (Task 2).
- **A value of the wrong type,** such as `name = 3` or `rules = "T5"`: a fault
  that names the id and the key, not a traceback (Task 1).
- **An author's technique that says a genre demands it:** refused, because it
  would add a demand to every card (Task 1).
- **A shape that reaches itself through another shape:** a fault, not an endless
  loop (Task 2).

## The files

| File | Does |
| --- | --- |
| `assets/profiles/writing/catalogue/{arcs,examples,exercises,narrator,pitfalls-and-fallacies,rhythm,threads,ways-of-explaining}.toml` | the entries of the page with the same name, in page order |
| `assets/profiles/writing/catalogue/shapes.toml` | the 18 shapes |
| `assets/profiles/writing/catalogue/mistakes.toml` | the 20 mistakes of the writer, PF11 to PF30 |
| `chitragupta/core/profile/__init__.py` | the package, a docstring only |
| `chitragupta/core/profile/_technique.py` | an entry's form, and its checks |
| `chitragupta/core/profile/_shape.py` | a shape's form, and its checks |
| `chitragupta/core/profile/_mistake.py` | a mistake's form, and its checks |
| `chitragupta/core/profile/catalogue.py` | loads all, adds the author's own, answers what a shape holds and where it does not fit |
| `scripts/render_repertoire.py` | writes the marked blocks |

The reader-cards PR, #1762, also creates `chitragupta/core/profile/__init__.py`
and `tests/core/profile/__init__.py`. When it merges, keep its versions.

## The form of an entry

```toml
[CA3]
name = "Announce the route and keep to it"
does = "Say what comes, in what order and why, and then follow it"
check = "Compare the announced list with the headings"
tier = "validator"
reader = "any"
needs = "nothing"
rules = ["§3"]
strains = [{ rule = "§4.25", when = "it opens \"this chapter discusses\"" }]

[EG6]
# name, does, check, tier, reader and needs as above
rules_note = "nearest T16"
because = "digest file: the drafter's own sentences only compare, contrast or define"
[EG6.fit]
digest = "must not"

[SA3]
name = "A concrete case before the rule"
alias = "EG1"

# shapes.toml
[CS5]
name = "The inquiry"
says = "Open on something that happened. Find the odd question in it. ..."
steps = ["CA1", "CA2", "NA11", "WE9", "CA7", "NA1", "CA10"]
when = "the subject is a question more than a skill"
costs = "The claim comes late. ..."
[CS5.unsuited]
survey = "it holds the claim back"

# mistakes.toml
[PF20]
name = "The comparison without its limit"
compared = "Each comparison that carries weight against a sentence that limits it"
unmet = "A comparison with no limit, where the difference matters"
tier = "sensor"
today = "Nothing"
```

- `rules_note` is the text in brackets after "none": 16 entries have one today.
- `because` is one text for the whole entry, required when `fit` is not empty.
- A mistake is a check on a draft. No profile can select one.
- An alias holds `name` and `alias` and nothing else.
- `unsuited` is set on CS5 and SS7 only, for `survey`, `thesis-chapter` and
  `deep-research`, each with the reason above.

---

### Task 1: Read one file of techniques

**Files:**

- Create: `chitragupta/core/profile/__init__.py`, `_technique.py`
- Test: `tests/core/profile/__init__.py` (empty), `test_technique.py`

**Interfaces — produces**, in `_technique.py`:

```python
GENRES = ("survey", "thesis-chapter", "textbook-chapter", "tutorial", "deep-research", "digest")
TIERS = ("validator", "sensor")
READERS = ("new to them", "one they know of", "one they work with", "any")
NEEDS = ("nothing", "true material", "standing", "open fiction allowed")

class Fault(NamedTuple):    # id is "" when the whole file is at fault
    id: str
    text: str

class Strain(NamedTuple):
    rule: str
    when: str               # "" when it always strains

class Technique(NamedTuple):
    id: str; name: str; does: str; check: str; tier: str; reader: str; needs: str
    rules: tuple[str, ...]; rules_note: str; strains: tuple[Strain, ...]
    fit: Mapping[str, str]  # every genre of GENRES; "may" filled in
    because: str

class Alias(NamedTuple):
    id: str; name: str; target: str

def techniques(raw: Mapping[str, object], *, own: bool = False) -> tuple[dict[str, Technique | Alias], list[Fault]]
```

`raw` is what `tomllib` returned. An entry with a fault is left out of the dict.

- [ ] **Step 1: Write the failing tests.** `GOOD` is a dict with the CA3 entry
  above under `"CA3"`.
  - `test_an_entry_keeps_every_field`: the result equals a `Technique` written
    out in full, with `Strain("§4.25", 'it opens "this chapter discusses"')` and
    `fit == dict.fromkeys(GENRES, "may")`.
  - `test_a_genre_left_out_is_may`: `fit = {"digest": "must not"}` leaves the
    other five `"may"`.
  - `test_an_alias_holds_a_name_and_a_target`.
  - `test_entries_keep_the_order_of_the_file`.
  - `test_a_fault_names_the_entry_and_the_key`, parametrized. Each gives exactly
    one fault with that id, whose text holds the key: missing `name`, `does` or
    `check`; empty `name`; `name = 3`; `rules = "T5"`; `rules = ["T5", 5]`;
    `tier = "gate"`; `reader = "all"`; `needs = "luck"`; `fit = {"novel": "may"}`;
    `fit = {"survey": "perhaps"}`; a `fit` with no `because`; `rules = ["4.8"]`;
    `strains = [{"when": "x"}]`; an unknown key `colour`; an alias with `does`;
    an entry that is a string and not a table.
  - `test_a_faulty_entry_does_not_stop_the_others`.
  - For `own=True`: `X-opening-riddle` with only `name`, `does` and `check` loads
    with tier `sensor`, reader `any`, needs `nothing`. `CA3`, `X-`, `X-Riddle`
    and `X-a--b` give a fault that says "start with X-". `fit = {"survey":
    "must"}` gives a fault that says "only the project's rules". An alias gives
    a fault.
  - For `own=False`: `X-opening-riddle` gives a fault, and so does an entry that
    leaves out `tier`, `reader` or `needs`.
- [ ] **Step 2: Run them.** `python -m pytest tests/core/profile -q`. Expected:
  an import error.
- [ ] **Step 3: Implement `_technique.py`.** Shipped ids match
  `[A-Z]{2}[1-9]\d*`; own ids match `X-[a-z0-9]+(-[a-z0-9]+)*`; rule numbers
  match `§\d+(\.\d+)?|[TC]\d+`. One checker per type of value, driven by a table
  of keys, so that no key has its own branch.
- [ ] **Step 4: Run them again.** Expected: all pass.
- [ ] **Step 5: Commit** "Read a technique of the catalogue from TOML".

### Task 2: The whole catalogue

**Files:**

- Create: `chitragupta/core/profile/_shape.py`, `_mistake.py`, `catalogue.py`
- Modify: `chitragupta/core/config.py`: `CATALOGUE_DIR = shipped("assets",
  "profiles", "writing", "catalogue")` and `OWN_TECHNIQUES_PATH = CONTENT_DIR /
  "profiles" / "writing" / "techniques.toml"`
- Test: `tests/core/profile/test_shape.py`, `test_mistake.py`, `test_catalogue.py`

**Interfaces — consumes** Task 1. **Produces:**

```python
# _shape.py
class Shape(NamedTuple):
    id: str; name: str; says: str; steps: tuple[str, ...]; when: str; costs: str
    unsuited: Mapping[str, str]

def shapes(raw: Mapping[str, object]) -> tuple[dict[str, Shape], list[Fault]]

# _mistake.py
class Mistake(NamedTuple):
    id: str; name: str; compared: str; unmet: str; tier: str; today: str

def mistakes(raw: Mapping[str, object]) -> tuple[dict[str, Mistake], list[Fault]]

# catalogue.py
class CatalogueError(EnvironmentRefused, RuntimeError): ...

class Catalogue(NamedTuple):
    techniques: dict[str, Technique]
    aliases: dict[str, Alias]
    shapes: dict[str, Shape]
    mistakes: dict[str, Mistake]
    pages: dict[str, tuple[str, ...]]   # file stem -> its ids, in order

def load(directory: Path | None = None) -> Catalogue
def with_own(catalogue: Catalogue, path: Path | None = None) -> tuple[Catalogue, list[Fault]]
def technique(catalogue: Catalogue, key: str) -> Technique | None   # follows an alias
def steps(catalogue: Catalogue, shape_id: str) -> tuple[Technique, ...]  # inner shapes opened
def unsuited(catalogue: Catalogue, shape_id: str, genre: str) -> tuple[str, ...]
```

`unsuited` gives one reason for each forbidden step, `"<id> <name>: <because>"`,
and then the shape's own reason. Empty means that the shape fits.

- [ ] **Step 1: Write the failing tests** on small TOML files in `tmp_path`.
  - `shapes`: a full entry; each missing or wrong value gives one fault that
    names id and key; an id outside `CS`, `SS`, `WS`; a genre in `unsuited` that
    is not in `GENRES`; empty `steps`.
  - `mistakes`: a full entry; each missing or wrong value, an unknown key and an
    id that is not `PF` and a number give one fault that names id and key.
  - `load` raises `CatalogueError`, naming the file and the id, for: any fault;
    an id in two files; an alias or a step that points nowhere; an alias of an
    alias; a shape that reaches itself.
  - `with_own`: no file gives the catalogue unchanged and no fault; a good entry
    is added and leaves the given catalogue unchanged; one bad entry of two is
    reported and the other loads; bad TOML and bytes that are not UTF-8 each give
    one fault with id `""` that names the file; a file with a byte order mark and
    CRLF loads; a symlink, and a folder in the file's place, each give one fault
    with id `""`, and nothing outside `content/` is read.
  - `technique`: an id, an alias, and `None` for `PF11` and `ZZ9`.
  - `steps`: a nested shape is opened in place, and an alias is followed.
  - `unsuited`: a forbidden step, a forbidden step inside an inner shape, the
    shape's own reason, both together, and none.
- [ ] **Step 2: Run them.** Expected: an import error.
- [ ] **Step 3: Implement both modules.** Decode the author's file with
  `utf-8-sig`. Use `config.resolves_inside` for the place check.
- [ ] **Step 4: Run them again,** with `tests/test_layer_imports.py`,
  `tests/test_import_direction_scan.py` and `tests/test_code_standards_scan.py`.
  Expected: all pass.
- [ ] **Step 5: Commit** "Load the catalogue with the author's own techniques".

### Task 3: Convert the pages, and generate them

**Files:**

- Create: the ten TOML files; `scripts/render_repertoire.py`
- Modify: the eight pages under
  `docs/communication-model/technical-repertoire/catalogue/`
- Test: `tests/core/profile/test_shipped_catalogue.py`,
  `tests/test_render_repertoire.py`

**Interfaces — consumes** Task 2. **Produces**, in the script:

```python
PAGES = REPO_ROOT / "docs/communication-model/technical-repertoire/catalogue"

def rendered(catalogue: Catalogue, page: str, text: str) -> str   # the page, blocks renewed
def main(argv: Sequence[str] | None = None) -> int                # --check writes nothing, exits 1 if stale
```

A block starts with `<!-- catalogue: <kind> <prefix> -->` and ends with
`<!-- end catalogue -->`, each with a blank line inside it. The kinds are
`techniques`, `rules`, `genres`, `shapes` and `mistakes`, one for each form of
block on today's pages. `arcs.md` has three blocks each for CA and SA, and one `shapes`
block each for CS, SS and WS. Part C of the pitfalls page (PF31 to PF47), on
false beliefs about learning a style, stays hand-written.

- [ ] **Step 1: Write the failing tests of the script** with a small catalogue:
  one test for each kind, comparing the whole block; a link is written only to
  another page; an alias has a row in `techniques` and none in the other two; the
  rules cell reads `T5, T13`, `none`, `none (nearest T16)`, `§3; strains §4.25 if
  it opens …`, and `§4.15; strains it if …` where the rule is already in the
  row; a `|` in a value is escaped; an entry with no `because` shows "no rule
  speaks"; shapes wrap at 80 columns; text outside a block is unchanged; an
  unknown kind, an unknown prefix and a block with no end each stop with a
  message that names the page; `--check` exits 1 and names a stale page, and
  writes nothing.
- [ ] **Step 2: Implement the script.** Shapes wrap with `textwrap.fill(text, 80,
  break_long_words=False, break_on_hyphens=False)`, and two spaces under a
  bullet. This was tried on all 18 shapes, and gives today's lines exactly.
- [ ] **Step 3: Convert.** Write a throwaway converter in `/tmp`, starting from
  the regular expressions in `/tmp/rep-probe/probe.py`. It writes the ten files
  and puts the markers into the pages. Do not commit it.
- [ ] **Step 4: Prove that nothing was lost.** Run
  `python -m scripts.render_repertoire`, then
  `git diff docs/communication-model`. Expected: the marker lines with their
  blank lines, and two changed rows, SA10 and EX10, where "strains …" becomes
  "none; strains …" as in every other row of that kind. Anything else is a fault
  of the converter or the script. Mend it there and never in the page.
- [ ] **Step 5: Write the tests of the shipped data:**
  - 92 techniques, 5 aliases, 18 shapes and 20 mistakes, eight of them of tier
    `sensor`; `technique(…, "PF11")` is `None`;
  - each rule in `rules`, `strains` and `rules_note` is in the tables of
    `writing-standards/rule-numbers.md`;
  - `GENRES` equals `dossier_files.GENRES` without `research-paper`;
  - `TH3` is "must not" in every genre;
  - every shape has a reason in `unsuited` for `survey`; CS6 is the only CS shape
    with none for `thesis-chapter`, and the only one for `deep-research`; SS7
    has one for both;
  - `main(["--check"])` returns 0.
- [ ] **Step 6: Run** both test files and
  `markdownlint-cli2 "docs/**/*.md"`. Expected: all pass. If a shape does not
  match the expected genres, stop and tell the owner; do not change the data to
  fit the test.
- [ ] **Step 7: Commit** "Keep the technique catalogue as TOML and generate its
  tables".

### Task 4: The two new techniques, and the pages about the catalogue

**Files:**

- Modify: `assets/profiles/writing/catalogue/ways-of-explaining.toml`; the
  generated page; its *Notes for use*; `technical-repertoire/README.md`
- Test: `tests/core/profile/test_shipped_catalogue.py`

- [ ] **Step 1: Change the count to 94,** and assert that WE18 and WE19 load.
  Run it. Expected: it fails with 92.
- [ ] **Step 2: Add the entries:**

| | WE18 | WE19 |
| --- | --- | --- |
| name | Set the options side by side, in the same terms | Define a term in plain words, with its limit, before you use it |
| does | Describe each option by the same few questions, in the same order, before you choose | Say what the new term means in everyday words, and what it does not cover, before the text relies on it |
| check | Every option answers the same questions, and none has a point that the others leave out | The first use comes after the definition, and the definition says where it stops |
| tier | sensor | sensor |
| reader | one they know of | new to them |
| needs | nothing | nothing |
| rules | none | §2.2 |
| fit | tutorial: must not | may, in every genre |
| because | tutorial file: one path, no options | – |

- [ ] **Step 3: Run** `python -m scripts.render_repertoire`.
- [ ] **Step 4: Add two notes** to *Notes for use* on the page: that WE18 and
  WE19 come from a trial of our own and not from the books, so no page of marks
  lists them; and that WE9 puts plain words before a formula, while WE19 fixes
  the meaning of a term and says where it stops.
- [ ] **Step 5: Mend the README.** The catalogue is kept in
  `assets/profiles/writing/catalogue/`, and `python -m scripts.render_repertoire`
  writes the tables, so nobody edits them by hand. Two techniques do not come
  from the twelve books. "Nothing in chitragupta reads these pages today" stays
  true and stays.
- [ ] **Step 6: Run** the tests and markdownlint. Expected: all pass.
- [ ] **Step 7: Commit** "Add two techniques that the card trial showed to help".

### Task 5: Prove the phase

- [ ] **Step 1: Full suite** with coverage. Expected: 100% line and branch.
- [ ] **Step 2: `bash scripts/check_local.sh`.** Expected: exit 0.
- [ ] **Step 3: From a built wheel,** installed into an empty folder with
  `--target`: `load()` returns 94 techniques, outside the checkout.
- [ ] **Step 4: Tick phase 2** in `1723-author-profiles.md`, bring the PR's
  description up to date, push, and read CI's result.

## Left for phase 3

A card names the standard beside a technique that strains it. A number such as
§4.25 tells a model nothing, so phase 3 has to decide where the one-line text of
a rule comes from. Today it is only in a docs table.
