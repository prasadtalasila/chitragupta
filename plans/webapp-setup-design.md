<!-- markdownlint-disable MD013 MD040 MD060 -->

# Webapp setup mode: design

Status: approved.

## Intent

Advanced users can set up and reconfigure a project from a browser form
instead of editing `config.toml` by hand, without giving the normal
webapp or its agent any way to change configuration.

## Goals

- A setup server that can read and write `config.toml` and do nothing else.
- Two tabs: **Guided** (five common fields) and **Advanced** (every setting).
- Both tabs are built from one settings list in the core.
- `chitragupta init` leaves a commented `config.toml.example` in the project.

## Non-goals

- Editing configuration from the normal webapp.
- Keeping comments or unknown keys in `config.toml`.
- Making the config loader read from the settings list.
- Moving drafts or the ledger when a path changes.
- Setting environment variables.

## Anti-goals

- An agent can run setup or reach its routes.
- A save produces a file that the loader refuses.
- The app rewrites any configuration file other than `config.toml`
  (`init` creating the example copy aside).

## Command

| Command | When it runs | When it refuses |
|---|---|---|
| `chitragupta webapp --setup` | Setup has not been saved and there is no ledger | Otherwise, naming `--reconfigure` |
| `chitragupta webapp --setup --reconfigure` | Any time | |

Both refuse when the folder is not a project (naming `chitragupta init`),
when `CONFIG_PATH` is set, when `config.toml` is not valid TOML or UTF-8
(naming the line to fix), or when that project's webapp is running. A folder
is a project when it holds `config.toml` or `config.toml.example`
(builder's call). Setup holds the same lock as the
webapp while it runs. `--reconfigure` without `--setup` is a usage error.
`--port` and `--no-browser` work as they do today; `--agent` is refused.

`init` already creates `config.toml`, so its presence cannot mean "set up".
A successful save writes a marker in the per-user runtime folder.

## Server

- Loopback only, with the same `Host`, `Origin`, token, body size and
  security header checks as the webapp.
- Routes: page, read state, review changes, save. No agent, corpus, draft
  or job routes are registered.
- It must start when `config.toml` is missing or invalid, so nothing on
  its import path may import `chitragupta.core.config`. Project discovery
  moves to a module that loads no configuration.
- It shuts down after a successful save.

## Settings list

One core module. Each entry has the table, key, environment variable, type,
default, range or choices, help text, and whether it appears in Guided.
A test fails when a key, default or choice differs from the loader, or when
the loader reads a key that the list lacks.

## Page

```
[ Guided ]  [ Advanced ]

Advanced
> Parser
    backend   [ pdftotext v ]   default: pdftotext
    ocr       [ ]               read scanned pages
    workers   [ 1          ]    a number, or "auto"
> Retrieval
> Enrich
                          [ Review changes ]  [ Save ]
```

- **Guided:** `bib.path`, `content.dir`, `author.id`, `style.language`,
  `parser.backend`.
- **Advanced:** every entry, grouped by table, groups collapsible.
- Both tabs edit the same values, so switching tabs keeps edits.
- Settings with a closed set of values are dropdowns. Model ids are dropdowns
  of the ids `docs/CONFIG.md` names, plus the current value if it is another.
- A value the loader would refuse is flagged on its field.
- **Review changes** lists old and new values. Save is enabled only after it.

## Help

A **Help** button opens the same right-side overlay as the webapp's
(`HelpSheet.vue`), showing `docs/CONFIG.md` as bundled at build time. It
opens and closes without losing form edits. Links in the page behave as they
do in the webapp (builder's call). It needs no API route.

## Reading and writing

- Values come from `config.toml`, or from the defaults if it is missing.
- Save writes only values that differ from the code default, each under its
  help text as a comment. The write is atomic.
- Save is refused if the file changed on disk since it was read.
- `config.toml.example` is never written by the app.
- Each save is recorded in `security.jsonl`.

## Validation

Blocks the save:

- a value outside the entry's type, range or choices
- a candidate file that the config loader refuses, run without the
  environment's overrides
- `content.dir` that resolves to `/`, the home directory, an ancestor of
  it, or a hidden directory

Warns, and still allows the save:

- unknown keys that will be dropped
- an environment variable that overrides a value
- `bib.path` or `content.dir` changing when a ledger exists
- a model id changing, because it may download files

## CLI

Uses the same settings list, validation, warnings and writer as the page.

| Command | Does | Agents |
|---|---|---|
| `chitragupta config list` | Every setting, its value and default; `--json` | Allowed |
| `chitragupta config get KEY` | One value and its help; `--json` | Allowed |
| `chitragupta config set KEY VALUE [KEY VALUE ...]` | Validate all, show old and new, ask, write; all or none; `--yes` | Refused |
| `chitragupta config wizard` | Ask the Guided settings; Enter keeps; review, then `Save? [y/N]` | Refused |

`KEY` is `table.key`. `set` and `wizard` have no first-run gate and refuse
while the webapp is running. `wizard` also refuses without a terminal. All
four start when `config.toml` is missing or holds a bad value. A refusal to
write leaves the file unchanged.

## Documentation

- A new page, `docs/web/SETUP.md`, listed in the mkdocs navigation: starting
  setup, the two tabs, reconfiguring, what a save drops, and each refusal.
- `docs/CLI.md` and `--help` describe `--setup`, `--reconfigure` and the
  `config` commands.

## `init`

Copies `config.toml.example` into the project as well as writing
`config.toml` from it. The existing rules for `--force` and `--dry-run`
apply to both.

## Agents

Agents are already refused every `webapp` command (policy row 97 and the
server's own guard). Setup goes through the same guard, with a test.

## Approaches

| Approach | Trade-off |
|---|---|
| Text editor in the browser | Least work and keeps comments; no per-field help, and any value can be typed |
| **Form from a settings list (picked)** | Dropdowns, ranges and help; the file is regenerated, and the list must be kept equal to the loader |
| Hand-built form | Full layout control; every new setting needs two edits |

The form was picked because losing comments in `config.toml` is acceptable
when the commented example stays in the project.

## Left to the builder

Module layout, route names, the marker's file name, the front-end
components, and how the save route runs the loader against a candidate file.
