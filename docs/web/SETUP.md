# 🛠 Set up a project in the browser

Status: **how-to.**

Change `config.toml` from a page that does nothing else: no agent runs, and
the normal webapp cannot edit configuration.

## 🚀 Start setup

In the project folder:

```bash
chitragupta webapp --setup
```

The page opens in your browser. It stops after one save. A project that has
been saved this way, or that already has a ledger, needs
`--reconfigure`:

```bash
chitragupta webapp --setup --reconfigure
```

## 🗂 The three tabs

- **Guided** has the five common settings: `bib.path`, `content.dir`,
  `author.id`, `style.language` and `parser.backend`.
- **Advanced** has every setting, grouped by table. Select a table to open it.
  A setting that needs something not installed is left out, and the page says
  so.
- **Installation** runs `chitragupta doctor` and lists what needs attention.

**Help**, at the top right, opens the [configuration reference](../CONFIG.md)
beside the form.

## 💾 Review and save

1. Change the fields.
2. Select **Review changes**. It lists old and new values, and any warnings.
3. Select **Save**. The server stops, and you can close the page.

**A save rewrites `config.toml`.** It keeps only the values that differ from
the default, so your own comments and any unknown keys are dropped.
`config.toml.example`, which `chitragupta init` leaves beside it, keeps the
commented copy and is never rewritten.

Changing `bib.path` or `content.dir` moves no files. Changing a model name can
download files the next time it is used.

## ⛔ When setup or a save is refused

| Message is about | What to do |
| --- | --- |
| not a project | Run `chitragupta init` in the folder |
| `CONFIG_PATH` | Unset it, or edit that file by hand |
| invalid TOML | Fix the line it names, then start setup again |
| the webapp is running | Stop it first |
| already set up | Add `--reconfigure` |
| the file changed since it was read | Reload the page |
| `content.dir` | Name a folder that is not the project, your home folder, a folder above either, or a hidden one |

## ⌨ The same from a terminal

| Command | What it does |
| --- | --- |
| `chitragupta config list` | Every setting, its value and default |
| `chitragupta config get parser.backend` | One setting and what it does |
| `chitragupta config set parser.backend docling` | Shows the change, asks, and saves; `--yes` skips the question |
| `chitragupta config wizard` | Asks the five guided settings |

A coding agent may run `list` and `get`, and may not change settings.
