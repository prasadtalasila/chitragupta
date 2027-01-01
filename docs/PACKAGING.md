# 📦 Packaging: the installable distribution and its command surface

Status: **reference.**

What `chitragupta-cli` installs and what you type once it is installed.
[CLI.md](CLI.md) has every flag and exit code.

Python 3.12, 3.13 or 3.14 is required. The wheel,
`chitragupta_cli-<version>-py3-none-any.whl`, installs the import
package `chitragupta` and the `chitragupta` and `cg` commands. Only a
major or minor version is released, on GitHub and PyPI together.

## 🏷 Three names, one of them registered

| | Value | Uniqueness enforced by |
| --- | --- | --- |
| Distribution (the PyPI project) | `chitragupta-cli` | **PyPI, globally** |
| Import package (`site-packages/`) | `chitragupta` | nobody: first writer, then overwrite |
| Console scripts (venv `bin/`) | `chitragupta`, `cg` | nobody, same as above |

`pip install chitragupta` does **not** reach this project. That name
belongs to an unrelated package ("Pytest for your prompts"), whose wheel
also declares a `chitragupta` console script and import package. With
both in one environment, each overwrites the other's files, and pip
allows it; `chitragupta doctor` detects the competing distribution and
names it.

```bash
pip install chitragupta-cli
```

If you installed the other project into the same environment, remove
both, then install this one again:

```bash
python -m pip uninstall -y chitragupta chitragupta-cli
python -m pip install chitragupta-cli
```

Shorter repairs do not work. `pip install chitragupta-cli` alone finds
the requirement already satisfied and copies nothing. Uninstalling only
`chitragupta` deletes the files the two share. Adding
`--force-reinstall` leaves the other project installed, so uninstalling
it later breaks this one again.

A coding agent that runs shell commands (Claude Code, Codex, OpenCode)
can do the whole install for you:
[INSTALL-WITH-AN-AGENT.md](INSTALL-WITH-AN-AGENT.md) has the prompt to
give it.

`cg` is a short name for the same program, not a second PyPI project.

## ⌨ The command surface

Each layer is `chitragupta <layer> <verb>`, and
`python -m chitragupta.<layer> <verb>` is the same command.
`chitragupta --help` lists every layer and command, and each command's
own `--help` has its flags. `chitragupta --version` prints the
version of the code that runs: in a checkout, the checkout's own.

### 📦 The package itself

| Command | What it does |
| --- | --- |
| `chitragupta init [DIR] [--force] [--dry-run]` | Scaffold a project directory: `config.toml`, `papers/`, `content/`, `assets/`, the prose docs, and each coding agent's folder with its skills, hooks and the terminal policy ([LLM-AGENTS.md](LLM-AGENTS.md)) |
| `chitragupta doctor` | Report what is missing, and what to type next. Exits 0 on findings; never a gate |
| `chitragupta install os-deps\|enrich\|images` | Install one optional feature. `os-deps` runs the shipped `install_full_pipeline.sh` for the OS packages; `enrich` and `images` pip-install their extra at the running version, then match torch to the GPU driver. `all`, `dev-deps`, `python-deps` and `gpu-torch` are refused, naming the command to use instead |
| `chitragupta figure list` | List a draft's figures, each with its house style's state and its picture |
| `chitragupta figure sync` | Stamp or refresh the house figure-style block in each figure file ([TIKZ-STYLE.md](TIKZ-STYLE.md#-the-house-figure-style)) |
| `chitragupta figure check` | Report every rule one figure breaks ([figure-checks/README.md](figure-checks/README.md)) |
| `chitragupta figure new` | Start a figure from a layout's scaffold |
| `chitragupta figure look` | Set one figure on the page it prints on, as a PDF and a PNG |
| `chitragupta config list` | List every setting, its value and its default ([CONFIG.md](CONFIG.md)) |
| `chitragupta config get` | Show one setting's value and what it does |
| `chitragupta config set` | Change settings: all are saved, or none |
| `chitragupta config wizard` | Answer the common settings one by one |
| `chitragupta webapp` | Serve the webapp on `127.0.0.1` until you stop it ([web/README.md](web/README.md)) |

### 📚 `corpus` -- the deterministic run

`chitragupta corpus` takes `sync`, `ledger`, `topics`, `discover`,
`citations` and `pdf`.

### ✍ `draft` -- work on one draft

| `chitragupta draft ...` | Subcommands |
| --- | --- |
| `gate`, `references`, `evidence`, `render`, `figures`, `paper`, `diff`, `carry` | none; `gate` is the hard gate |
| `style` | none, to check a draft; `fix`, `dismiss` and `restore` act on one finding |
| `retrieve` | `search`, `evidence` |
| `dossier` | `init`, `status`, `mark-revision`, `apply-renames`, `snapshot`, `versions`, `stamp`, `sections`, `prune`, `outline`, `brief`, `skeleton`, `points`, `stage`, `rename-heading`, `drop-pick`, `declare-author`, `set-language`, `set-card`, `acronyms-suggest`, `check-evidence`, `upkeep`, `discover`, `list`, `export`, `backups`, `restore`, `rollback`, `style`, `pick` |
| `spec` | `init`, `show`, `sign`, `status`, `align`, `seed`, `write` |
| `unit` | `contract`, `accept`, `accept-many`, `status` |
| `registry` | `build`, `check`, `excerpt`, `index` |
| `book` | `assemble`, `status` |
| `tldr`, `style-notes` | `write`, `show` |
| `tokens` | `mark`, `show` |
| `query` | `run`, `list`, `show`, `summary`, `delete`, `send` |
| `actions` | `list`, `save`, `delete` |
| `preferences` | `list`, `accept`, `decline`, `remove` |

### 🔍 `review` -- read-only aids, no gate

`chitragupta review` takes the thirteen aids (`provenance`, `coverage`,
`synthesis`, `figure`, `uncited`, `quotation`, `agenda`, `support`,
`union`, `digest`, `authorship`, `reader`, and `verbatim` with its `overlap`,
`scan`, `recheck` and `locate`), the commands that read what the aids
filed (`activity`, `results`, `sources`, `candidates`, `uncited-cards`
and `verbatim-cards`), and `feedback`, which checks an agent's comments on
one section.

### 🪪 `profile` -- who a draft is for, and how it is written

`chitragupta profile card list`, `chitragupta profile card show`,
`chitragupta profile card check`, `chitragupta profile card copy` and
`chitragupta profile card delete`, for the reader cards.
`chitragupta profile author list`, `chitragupta profile author show`,
`chitragupta profile author check`, `chitragupta profile author card`,
`chitragupta profile author copy` and `chitragupta profile author delete`, for
the author profiles. `chitragupta profile technique list` and
`chitragupta profile technique show`, for the catalogue they choose from.

### 🧠 `enrich` -- optional, whole-corpus

`chitragupta enrich` runs all seven stages, or the ones `--stages`
names.

A test walks the live parsers, so a command or verb added without its
name here fails the suite.

`chitragupta/sync.py` looks like a fifth entry point. It is a
**tombstone** that refuses with exit 64 and names the current command,
`chitragupta corpus sync`.

## 🌐 What carries the webapp

`chitragupta webapp` serves a page built from `frontend/`, a Vue 3 app,
into `assets/webapp/app/`. Git ignores the build, so whether you have it
depends on how you got chitragupta:

| Channel | Carries the build | How |
| --- | --- | --- |
| Wheel and sdist, on PyPI | Yes: `assets/webapp/app/`, never `frontend/` | `release.yml` builds the app before `uv build` packs it, and fails if either distribution lacks it |
| Release zip | Yes, the same build | `scripts/release.py` adds it to the git-tracked files ([CLI.md](CLI.md#-scriptsreleasepy)) |
| Toolchain image, `docker/Dockerfile` | No, by decision | The image holds no chitragupta source: mount a checkout and build the app in it |
| Agent image, `docker/Dockerfile.claude` | Whatever the PyPI wheel carries | It installs `chitragupta-cli` from PyPI |
| `pip install git+https://...` | No: not supported for the webapp | pip builds that wheel from a clone, which has no build |
| A git checkout | Once you build it | In `frontend/`, run `npm ci --ignore-scripts && npm run build` with the Node major `frontend/.nvmrc` names, which `bash scripts/install_full_pipeline.sh frontend-deps` installs |

The build carries the licence notices of the npm packages it bundles,
`assets/webapp/app/THIRD-PARTY-LICENSES.txt`;
[THIRD-PARTY-NOTICES.md](https://github.com/prasadtalasila/chitragupta/blob/main/THIRD-PARTY-NOTICES.md#the-built-webapp)
says what they hold.

Without a build, `chitragupta webapp` refuses to start and exits 2, and
`chitragupta doctor` reports the same text as `[missing]`. From a checkout:

```text
the webapp is not built: <checkout>/assets/webapp/app has no index.html. In <checkout>/frontend, run 'npm ci --ignore-scripts && npm run build'
```

From an installed package:

```text
this installed package has no built webapp: <site-packages>/assets/webapp/app has no index.html. Reinstall it from PyPI with pip install --force-reinstall chitragupta-cli; a build from a git URL carries no built app
```

The webapp serves only a build, never a development server;
[SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md#local-webapp)
has why.

The JSON Schemas of the `--json` documents, in `assets/schemas/`
([CLI.md](CLI.md#-schemas)), are committed rather than built, so every
channel carries them.

---

Everything below is for maintainers: why the surface is shaped and
named as it is, and what a shipped name costs to change.

## 💡 The module form, and why it survives

```text
chitragupta <layer> <verb> ...   ==   python -m chitragupta.<layer> <verb> ...
```

Keep both. The console script is for humans. The module form is what
`.claude/hooks/` and the genre skills use: a console script lives in one
venv's `bin/`, while the module form resolves from any interpreter that
can import the package. A hook launcher that does not resolve produces
*nothing at all*, no error and no log entry, so routing the citation gate
through a `PATH` lookup that can silently miss would be worse than not
packaging at all ([CLI.md](CLI.md#-which-interpreter),
[HOOKS.md](HOOKS.md#-the-launcher-contract)).

The hooks also import one module by name, `from chitragupta import
launcher_configs`, and older ones `hook_launchers`. Both live in
`chitragupta/core/`, and `chitragupta/__init__.py` resolves the two
top-level names lazily to the same module objects, so a project
scaffolded by an older release keeps its working hooks. That alias is
kept for good.

The module form has one cost. `python -m` puts its working directory
first on `sys.path`, and a hook's child runs from the project root; in
an `init`-ed project a committed `chitragupta/` would shadow the
installed package. Three things close it: the hooks run the child with
`PYTHONSAFEPATH=1` in an installed-package project ([HOOKS.md](HOOKS.md)
has how, and the one case it cannot close); `chitragupta init` refuses
a directory that already holds `chitragupta/` or `chitragupta.py`, even
with `--force`; and the prose `init` scaffolds says `python -P -m`,
which keeps the working directory off `sys.path`.

## ⚖ What the decision answers

Three rules about the published package still bind:

- **One place a dependency fact is written**, with two front doors onto
  it: `chitragupta install` runs `scripts/install_full_pipeline.sh` or
  pip-installs an extra, and never carries a list of its own.
- **pip cannot pick a wheel index from the GPU driver.** `pip install
  …[enrich]` lands PyPI's default torch wheel, which runs on the CPU,
  silently, on a host whose GPU driver is older than the wheel's CUDA
  build; `chitragupta install enrich` and `chitragupta install images`
  match torch to the driver as their last step, and
  `chitragupta doctor` says when torch cannot see the GPU.
- **Code and project are two roots.** What ships resolves from the
  package, and what is yours from the discovered project directory
  ([CONFIG.md](CONFIG.md#-how-configuration-is-loaded)).

## 🗜 Why the zip ships too

`scripts/release.py` builds the release archive by a **denylist**: every
git-tracked file ships except a named few. `chitragupta init` is an
**allowlist**: a new root-level file is not scaffolded unless someone
adds it. A test pins the two against each other, and the deliberate
differences are one named set both sides read.

A developer-only skill, such as `demo-recorder` or `skill-bench`, is
left out of the zip, the wheel and the scaffold alike. Poetry cannot
exclude a path inside an `include`d folder, so `pyproject.toml` lists
the harness folders entry by entry;
[HARNESS.md](HARNESS.md#developer-only-skills) has the mechanism.

## ⚡ What a shipped command name costs

Once `chitragupta` is in users' `bin/`, a command name also lives in
shell scripts, Makefiles, CI configs and cron jobs, where `git grep`
cannot reach. A verb rename needs a MAJOR bump with a deprecation
window, and breaks somebody's setup anyway, so treat the verb vocabulary
as permanent.
