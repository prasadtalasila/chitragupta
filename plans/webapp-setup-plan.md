<!-- markdownlint-disable MD013 MD032 -->

# Webapp Setup Mode and `config` Commands Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Edit `config.toml` from a setup-only web page and from `chitragupta config`, both over one settings list.

**Architecture:** New core modules hold the settings list, validation and file writer, and never import `chitragupta.core.config`. The CLI and a second, small FastAPI app call them. The page is a second Vite entry that reuses `HelpArticle`.

**Tech Stack:** Python 3 (`tomllib`, no new dependency), FastAPI, Vue 3 + shadcn-vue, pytest, vitest.

**Spec:** `plans/webapp-setup-design.md`

## Global Constraints

- Read `DEVELOPER-AGENTS.md` and `docs/CODE-STANDARDS.md` first. At most 25 statements per function and 250 code lines per module; frontend coverage is 100% per file.
- No new Python or npm dependency.
- No module reached by setup or `config` may import `chitragupta.core.config`.
- The app rewrites only `config.toml`. `config.toml.example` is written by `init` alone.
- Core functions never print or exit; they raise `Refusal`. Core and webapp never import the CLI.
- No issue numbers in code or docs. No docstrings or full-line comments in tests.
- Never put an invented citekey in a fixture or doc.
- One MINOR version bump (9.59.0) for the whole PR, in the last task.

## Review Focus

- A project that itself lives under a hidden folder: the default `content` must still be accepted (Task 2).
- A value with quotes, backslashes, newlines or non-ASCII text must survive a write and reload unchanged (Task 2).
- `config.toml` edited by hand while the form is open: the save is refused, the hand edit stays (Task 2).
- A setting overridden by an environment variable, including an invalid one: the file is still checked alone and the override is reported (Task 2).
- Wizard with EOF, Ctrl-C or piped input: nothing is written, no traceback (Task 4).

---

### Task 1: Settings list and project root

**Files:**
- Create: `chitragupta/core/project_root.py` (move `discover_project_root`, `PROJECT_MARKER` and `PACKAGE_ROOT` from `core/config.py`, which re-exports them)
- Create: `chitragupta/core/settings/__init__.py`, `spec.py`, `list_core.py`, `list_enrich.py`
- Test: `tests/core/test_settings_list.py`

**Interfaces:**
- Produces:
  - `spec.Kind = Literal["text","path","content_dir","author_id","bool","choice","int","float","workers","seconds_or_off","int_or_off","model"]`
  - `spec.Setting(table: str, key: str, env: str, kind: Kind, default: object, help: str, choices: tuple[str, ...] = (), minimum: float | None = None, maximum: float | None = None, guided: bool = False)`, frozen, with property `name -> "table.key"`
  - `settings.SETTINGS: tuple[Setting, ...]`, `settings.by_name(name: str) -> Setting` (raises `Refusal`)

- [ ] **Step 1: Write the failing tests.** Run each in a subprocess (`tests.conftest.run_python`) so reloads cannot leak.

```python
def test_the_list_holds_exactly_the_settings_the_loader_reads(): ...
    # wrap config_load._raw_setting to record (env, table, key), reload core.config on an empty file
    # assert recorded == {(s.env, s.table, s.key) for s in SETTINGS}
def test_writing_every_default_loads_the_same_configuration(): ...
    # compare every upper-case attribute of core.config: empty file vs a file holding every s.default
def test_choices_match_the_loader(): ...
    # parser.backend == PARSER_BACKENDS, parser.start_method == PARSER_START_METHODS, logging.level == LOG_LEVELS
def test_guided_settings_are_the_five_of_the_design(): ...
    assert [s.name for s in SETTINGS if s.guided] == ["bib.path", "content.dir", "author.id", "style.language", "parser.backend"]
def test_importing_the_list_does_not_load_configuration(): ...
    assert "chitragupta.core.config" not in modules_after("import chitragupta.core.settings")
```

- [ ] **Step 2:** `pytest tests/core/test_settings_list.py -v` fails with `ModuleNotFoundError`.
- [ ] **Step 3: Implement.** Every `_get*` call in `core/config.py` and `core/config_enrich.py` gets one entry, with its default and range. `bib.collections_field` is legacy and left out (exclude it in the first test). Help text is one line taken from `docs/CONFIG.md`. The model kinds' `choices` are the ids `docs/CONFIG.md` names.
- [ ] **Step 4:** Run the new tests and `pytest tests/core -q`; all pass.
- [ ] **Step 5:** Commit `Hold every setting in one list the loader is tested against`.

### Task 2: Read, check and write `config.toml`

**Files:**
- Create: `chitragupta/core/settings/values.py` (parse one value), `file.py` (read, render, write), `checks.py` (refusals and warnings)
- Test: `tests/core/test_settings_values.py`, `tests/core/test_settings_file.py`

**Interfaces:**
- Consumes: Task 1.
- Produces:
  - `values.parse(setting: Setting, text: str) -> object` (raises `Refusal` naming `setting.name`)
  - `file.Current(path: Path, values: dict[str, object], unknown: tuple[str, ...], stamp: str)`
  - `file.read(root: Path) -> Current`: `values` holds every setting, default where absent; `stamp` is the SHA-256 of the bytes, `""` if missing; invalid TOML or UTF-8 raises `Refusal` naming the line
  - `file.render(values: dict[str, object]) -> str`
  - `checks.Change(name: str, old: object, new: object)`
  - `checks.Review(changes: tuple[Change, ...], errors: dict[str, str], warnings: tuple[str, ...])`
  - `checks.review(root: Path, current: Current, edits: dict[str, str]) -> Review`
  - `file.save(root: Path, edits: dict[str, str], stamp: str) -> Review` (raises `Refusal` on any error or a changed stamp; records the save with `security_log.write`, names only)

- [ ] **Step 1: Write the failing tests.**

```python
@pytest.mark.parametrize("name,text", [("retrieval.b","1.5"), ("retrieval.k1","nan"), ("review.check_count","0"),
    ("parser.workers","true"), ("parser.backend","word"), ("author.id","agents"), ("parser.stall_timeout","0")])
def test_a_value_the_loader_would_refuse_is_refused(name, text): ...
def test_only_values_that_differ_from_the_default_are_written(): ...
    # render(defaults) holds no "="; one change gives its table header, "# <help>", "key = value"
@pytest.mark.parametrize("value", ['a "b"', "C:\\papers\\x.bib", "two\nlines", "bibliografía.bib", "a\x7fb"])
def test_a_text_value_survives_a_write_and_reload(value): ...
@pytest.mark.parametrize("value", ["/", "~", "..", ".hidden", "~/.config/x"])
def test_an_unsafe_content_dir_is_an_error(value): ...   # "~" is expanded before the check
def test_default_content_is_accepted_in_a_project_under_a_hidden_folder(tmp_path): ...
def test_a_changed_file_refuses_the_save_and_is_left_alone(tmp_path): ...
def test_the_candidate_is_loaded_without_environment_overrides(tmp_path, monkeypatch): ...
    # RETRIEVAL_B="nonsense": errors == {}, and a warning names RETRIEVAL_B
def test_warnings_name_unknown_keys_a_moved_path_with_a_ledger_and_a_changed_model(tmp_path): ...
```

- [ ] **Step 2:** Run both files; they fail on import.
- [ ] **Step 3: Implement.** Strings are written with `json.dumps(ensure_ascii=False)` plus `\u007f` escaping; write atomically with `core._atomic_write.write_atomically`. The unsafe folder rule: resolved path is the filesystem root, the home folder or an ancestor of it, or has a part starting with `.`; for a path under `root`, only the parts below `root` count. The candidate check writes a temporary file and runs `[sys.executable, "-c", "import chitragupta.core.config"]` with `CONFIG_PATH` set to it, `CHITRAGUPTA_PROJECT=root`, and every `Setting.env` removed.
- [ ] **Step 4:** Run both files; all pass.
- [ ] **Step 5:** Commit `Check and write config.toml from the settings list`.

### Task 3: `config list`, `get`, `set`

**Files:**
- Create: `chitragupta/core/settings/commands.py`, `chitragupta/cli/config/__init__.py`, `list.py`, `get.py`, `set.py` (match the layout of `chitragupta/cli/corpus/`)
- Modify: `chitragupta/cli/main.py` (`LAYERS`), `chitragupta/cli/command_help.py` (`HELP`), `chitragupta/core/policy/rows.py`, `tests/feature-parity/_parity_exclusions.py`, `tests/cli/test_census.py` (117 to 121 after Task 4), `docs/CODE-STANDARDS.md` (the census sentence)
- Test: `tests/cli/test_config.py`, `tests/core/policy/`

**Interfaces:**
- Consumes: Task 2.
- Produces: `commands.build_list(root) / build_get(root, name) / build_set(root, edits, *, confirm: Callable[[Review], bool])`, each returning a payload `TypedDict` like the other builders; `commands.writable_root() -> Path` refusing outside a project, when `CONFIG_PATH` is set, or when `runlock.held(webapp_runtime.folder(root) / webapp_runtime.LOCK_FILE)`.

- [ ] **Step 1: Write the failing tests.**

```python
def test_list_and_get_print_value_default_and_help(project): ...
def test_set_saves_all_pairs_or_none(project): ...      # one bad pair: exit 1, file bytes unchanged
def test_set_asks_and_a_no_writes_nothing(project): ...
def test_set_with_yes_writes_without_asking(project): ...
def test_an_odd_number_of_arguments_is_a_usage_error(project): ...   # exit 2
def test_set_refuses_with_config_path_set_or_a_webapp_running(project): ...
def test_every_config_command_starts_with_a_bad_value_in_the_file(project): ...
def test_an_agent_may_list_and_get_but_not_set(): ...
```

- [ ] **Step 2:** `pytest tests/cli/test_config.py -v` fails: unknown command `config`.
- [ ] **Step 3: Implement.** Add policy rows 129 `config list` and 130 `config get` as read rows, 131 `config set` and 132 `config wizard` as refused (follow how rows 98 and 97 refuse). Add `NO_ROUTE` entries: "configuration is served only by setup mode".
- [ ] **Step 4:** `pytest tests/cli tests/core/policy tests/feature-parity -q` passes, apart from the census count until Task 4.
- [ ] **Step 5:** Commit `Read and change settings with chitragupta config`.

### Task 4: `config wizard`

**Files:**
- Create: `chitragupta/cli/config/wizard.py`
- Modify: `chitragupta/core/settings/commands.py`, `tests/cli/test_census.py`
- Test: `tests/cli/test_config_wizard.py`

**Interfaces:**
- Consumes: Tasks 2 and 3.
- Produces: `commands.build_wizard(root, *, ask: Callable[[Setting, object], str], confirm: Callable[[Review], bool])`; `ask` returns `""` to keep the value and is called again after a parse refusal.

- [ ] **Step 1: Write the failing tests** with scripted `input`: enter keeps every value (no write); one change shows `old -> new` and writes on `y`; `n` writes nothing; a bad value asks the same key again; `EOFError` and `KeyboardInterrupt` write nothing and print no traceback; without a terminal it refuses and names `config set`.
- [ ] **Step 2:** Run; fails: unknown verb `wizard`.
- [ ] **Step 3: Implement** with `input()`; the terminal test is the one in `cli/init.py:confirm`.
- [ ] **Step 4:** `pytest tests/cli -q` passes, census now 121.
- [ ] **Step 5:** Commit `Ask the guided settings in a terminal wizard`.

### Task 5: `init` copies the example

**Files:**
- Modify: `chitragupta/core/init.py` (`TOP_LEVEL`, the scaffold near the `CONFIG_DEST` write)
- Test: `tests/core/test_init.py`

- [ ] **Step 1:** Add `test_init_writes_the_example_beside_config_toml` (both files equal the shipped example) and `test_a_dry_run_lists_both_and_writes_neither`.
- [ ] **Step 2:** Run; the example is missing.
- [ ] **Step 3:** Add one `_write_one` call and the `TOP_LEVEL` entry.
- [ ] **Step 4:** `pytest tests/core/test_init.py -q` passes.
- [ ] **Step 5:** Commit `Leave the commented config example in a new project`.

### Task 6: Setup server and `webapp --setup`

**Files:**
- Create: `chitragupta/webapp/setup/__init__.py`, `app.py`, `serve.py`
- Modify: `chitragupta/cli/webapp.py` (`--setup`, `--reconfigure`), `chitragupta/webapp/_server.py` (add `request_stop() -> None`)
- Test: `tests/webapp/test_setup_app.py`, `tests/webapp/test_setup_serve.py`, `tests/cli/test_webapp.py`

**Interfaces:**
- Consumes: Task 2; `GuardMiddleware`, `_launch`, `_server`.
- Produces:
  - `app.build_setup_app(*, port: int, token: str, static_dir: Path, root: Path, done: Callable[[], None]) -> GuardMiddleware`
  - `GET /api/setup` -> `{stamp, settings: [{name, table, key, kind, choices, help, default, value, guided, override}], unknown}`, all values as strings
  - `POST /api/setup/review` `{edits}` -> `{changes: [{name, old, new}], errors, warnings}`
  - `POST /api/setup/save` `{edits, stamp}` -> the same shape, then `done()`
  - `serve.serve(*, port: int, open_browser: bool, reconfigure: bool) -> int`
  - Marker file: `webapp_runtime.folder(root) / "setup.done"`

- [ ] **Step 1: Write the failing tests.** Only `/`, `/index.html` and the three `/api/setup` routes exist; a tokenless or wrong-`Origin` request is refused; save writes, calls `done` once and writes the marker; a refused save does neither. `serve` refuses (exit 2, message naming the fix) for: an agent call, no project, `CONFIG_PATH` set, invalid TOML, a running webapp, a missing build, and marker-or-ledger without `--reconfigure`. It starts in a folder holding only `config.toml.example`. CLI: `--reconfigure` or `--agent` with the wrong flags is a usage error. Running `webapp --setup` never puts `chitragupta.core.config` in `sys.modules`.
- [ ] **Step 2:** Run; fails on import.
- [ ] **Step 3: Implement.** Follow `webapp/serve.py:_serve_locked`, taking the same lock. Serve `setup.html` at `/` and `/index.html` with the nonce, as `_app._page` does (move `_page` somewhere config-free if importing it loads configuration). `cli/webapp.py:_serve` must branch to setup before importing `chitragupta.webapp.serve`. Call `guard.refuse_always("webapp")` first.
- [ ] **Step 4:** `pytest tests/webapp tests/cli -q` passes.
- [ ] **Step 5:** Commit `Serve a setup-only app that writes config.toml`.

### Task 7: Setup page

**Files:**
- Create: `frontend/setup.html`, `frontend/src/setup/main.ts`, `SetupApp.vue`, `SettingField.vue`, `SetupHelp.vue`
- Modify: `frontend/vite.config.ts` (second input), `frontend/build/bundle-size.ts` only if it counts the new entry against the main budget (measure it separately; do not raise the budget), API types as `frontend/scripts/gen-api.mjs` requires
- Test: `frontend/tests/setup-app.test.ts`, `setup-field.test.ts`, `setup-help.test.ts`

**Interfaces:**
- Consumes: Task 6's three routes; `adoptToken`, `getPayload`, `postJson`, `HelpArticle`.

- [ ] **Step 1: Write the failing tests:** Guided shows five fields and Advanced one collapsible group per table; an edit survives switching tabs and opening Help; choices render as a dropdown, including a current model id outside the list; Review shows old and new, errors sit on their fields; Save is disabled until a clean review and again after any edit; after a save the page says setup has shut down; a refusal from the server is shown.
- [ ] **Step 2:** `npm test -- setup` fails.
- [ ] **Step 3: Implement.** The browser validates nothing; errors come from `/review`. `SetupHelp.vue` is a right-side `Sheet` holding `HelpArticle` for the `config` page, with a one-route memory router so in-page links work.
- [ ] **Step 4:** `npm test && npm run lint && npm run typecheck && npm run build && npm run size` all pass; `assets/webapp/app/setup.html` and `help/config.html` exist.
- [ ] **Step 5:** Open `chitragupta webapp --setup` on a copy of `docs/examples/sample-project` in Chromium, at desktop and 390 px: edit, open Help, review, save, and check the file.
- [ ] **Step 6:** Commit `Add the setup page with guided and advanced tabs`.

### Task 8: Docs and version

**Files:**
- Create: `docs/web/SETUP.md`
- Modify: `mkdocs.yml`, `docs/CLI.md`, `docs/CONFIG.md` (name the two ways to edit), `docs/SECURITY.md` (setup mode under "Local webapp"), `docs/FEATURES.md`, `pyproject.toml`, `uv.lock`
- Test: the docs' own tests

- [ ] **Step 1:** Write `SETUP.md`: starting setup, the two tabs, reconfiguring, what a save drops, each refusal, and the four `config` commands.
- [ ] **Step 2:** Update the other pages and set version 9.59.0 (`uv lock`).
- [ ] **Step 3:** `python scripts/check_local.py` (read its `--help` for the full run) passes, and `npm run build` still passes its help cap.
- [ ] **Step 4:** Commit `Document setup mode and the config commands`.
