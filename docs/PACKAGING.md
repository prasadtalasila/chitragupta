# 📦 Packaging: the installable distribution and its command surface

Status: **reference.**

What `chitragupta-cli` installs, what you type once it is installed, and
which of three look-alike names is registered anywhere. It is for anyone
installing without a git checkout, and anyone about to change a command
name. [CLI.md](CLI.md) is the per-flag reference for what each command
does.

`uv build` produces `chitragupta_cli-<version>-py3-none-any.whl`,
which installs the import package `chitragupta` and the `chitragupta`
and `cg` commands. Only a major or minor version is released, on GitHub
and PyPI together.

## 🏷 Three names, one of them registered

Only the first is globally unique; the other two are directories any
distribution may write into.

| | Value | Uniqueness enforced by |
| --- | --- | --- |
| Distribution (the PyPI project) | `chitragupta-cli` | **PyPI, globally** |
| Import package (`site-packages/`) | `chitragupta` | nobody: first writer, then overwrite |
| Console scripts (venv `bin/`) | `chitragupta`, `cg` | nobody, same as above |

`pip install chitragupta` does **not** reach this project. That name
belongs to an unrelated package (`chitragupta` 0.1.1, "Pytest for your
prompts"), whose wheel also declares a `chitragupta` console script and
import package. The command you type stays `chitragupta`, because a
command name is not a PyPI name.

```bash
pip install chitragupta-cli
```

A coding agent that runs shell commands (Claude Code, Codex, OpenCode)
can do the whole install for you: it creates the venv, installs
chitragupta, asks which optional features you want, and gives you
the command that opens the webapp, offering to start it.
[Download the install prompt](install-prompt.txt) and paste it into the
agent, or tell the agent to read
`https://prasad.talasila.in/chitragupta/docs/install-prompt.txt` and
follow it; [INSTALL-WITH-AN-AGENT.md](INSTALL-WITH-AN-AGENT.md) has
more.

`cg` is **not** a second PyPI project. One distribution declares both
executables against one entry point:

```toml
[project.scripts]
chitragupta = "chitragupta.__main__:main"
cg          = "chitragupta.__main__:main"
```

`chitragupta/__main__.py` is a shim that delegates to the command tree
in `chitragupta/cli/main.py`. The entry point names the shim rather than
`cli.main`, so the scripts an older wheel installed, and `python -m
chitragupta`, keep resolving to the same function.

The residual collision is accepted on one condition. Both distributions
in one environment overwrite each other's `site-packages/chitragupta/`
and `bin/chitragupta`, and pip allows it; `chitragupta doctor` detects
the competing distribution and names it. An overwritten command is
survivable; an *undetected* one running the wrong program under the
right name is the failure class
[HOOKS.md](HOOKS.md#-the-launcher-contract) exists to prevent.

## ⌨ The command surface

The four layers `python -m chitragupta.<layer>` exposes, plus commands
that only make sense once the code is installed. Every flag, exit code
and subcommand is the layer's own; the console script adds a front
door and redesigns nothing.

### 📦 The package itself

| Command | What it does |
| --- | --- |
| `chitragupta init [DIR] [--force] [--dry-run]` | Scaffold a project directory: `config.toml`, `.claude/` skills and hooks, `papers/`, `content/`, `assets/`, the prose docs, and Codex's and OpenCode's launchers and copies of each `SKILL.md`, every harness's config carrying the terminal policy ([LLM-AGENTS.md](LLM-AGENTS.md), [HARNESS.md](HARNESS.md)) |
| `chitragupta doctor [--json]` | Probe OS binaries (and the optional `pdflatex` and `ripgrep`), the `enrich` extra, torch against the GPU driver, a competing `chitragupta` distribution, hook launchers that cannot start, the terminal policy, the security log, OpenCode's skill copies, the PDF fonts and the webapp build; with no project yet it says so on one `[project]` line. Exits 0 on findings; never a gate |
| `chitragupta install os-deps\|enrich\|images` | Install one optional feature. `os-deps` runs the shipped `install_full_pipeline.sh` for the OS packages; `enrich` and `images` pip-install their extra at the running version, then match torch to the GPU driver. `all`, `dev-deps`, `python-deps` and `gpu-torch` are refused, naming the command to use instead |
| `chitragupta figure sync [PATH ...] [--check] [--json]` | Stamp or refresh the house figure-style block in each figure file, never touching a hand-edited block ([TIKZ-STYLE.md](TIKZ-STYLE.md#-the-house-figure-style)). Exits 0; `--check` writes nothing and exits 1 if a file is not current; 2 if the installed block cannot be read |
| `chitragupta figure check <figure.tex> [--page article\|book] [--width PT] [--layout NAME] [--json]` | Report every rule one figure breaks, its `% cg-allow:` exceptions, and its size beside its layout's reference ranges ([figure-checks/README.md](figure-checks/README.md)). Exits 0 whatever it finds; 2 on a usage error or with no `lualatex` or `tikz.sty` |
| `chitragupta figure new <figures-dir> <name> --layout ID [--json]` | Start a figure from a layout's scaffold in `assets/tikz/`, never overwriting one ([CLI.md](CLI.md#-chitragupta-figure-new)). Exits 0 once written; 2 on a refusal or an unreadable install |
| `chitragupta figure look <figure.tex> [--draft DRAFT] [--output-dir DIR] [--json]` | Set one figure on the page it prints on, cropped, as a PDF and a 300 dpi PNG under `content/rendered/` or `DIR`; `--draft` also pictures the draft's page that holds it ([CLI.md](CLI.md#-chitragupta-figure-look)). Exits 0 whatever it finds; 2 on an unreadable figure or a missing tool |
| `chitragupta --help` | Every layer and package command with its verbs under it; each command's own `--help` has its flags ([CLI.md](CLI.md#-every-command-and-flag)) |
| `chitragupta --version` | The installed distribution's version, from `importlib.metadata` |

### 📚 `corpus` -- the deterministic run

| Command | Flags |
| --- | --- |
| `chitragupta corpus sync` | `--reparse`, `--remove-stale`, `--json` |
| `chitragupta corpus ledger` | `--list`, `--status`, `--citekey`, `--collection`, `--collections`, `--find`, `--in`, `--author`, `--sort`, `--desc`, `--grouped`, `--limit`, `--json` |
| `chitragupta corpus topics` | `--topic`, `--json` |
| `chitragupta corpus discover` | `[PHRASE ...]`, `--paper CITEKEY`, `--json`, `--out FILE`, `--k`, `--why`, `--groups`, `--compare`, `--hops`, `--clusters`, `--inflation`, `--path`, `--family`, `--origins` |
| `chitragupta corpus citations` | `--filter NAME:VALUE`, `--find`, `--missing`, `--influential`, `--fields`, `--paper ID`, `--sort NAME`, `--desc`, `--json` |

### ✍ `draft` -- work on one draft

| Command | Subcommands / flags |
| --- | --- |
| `chitragupta draft gate <file>...` | `--json` (its only option; this is the hard gate) |
| `chitragupta draft references <file>` | `--heading`, `--json` |
| `chitragupta draft evidence <file>` | `--format`, `--output-dir`, `--json` |
| `chitragupta draft render <file>` | `--format`, `--documentclass`, `--fontsize`, `--papersize`, `--margin`, `--csl`, `--output-dir`, `--fragment`, `--index-terms`, `--omit-solutions`, `--no-collapse-citations`, `--json` |
| `chitragupta draft style <draft>...` | `--language`, `--json` |
| `chitragupta draft retrieve` | `search`, `evidence` |
| `chitragupta draft dossier` | `init`, `status`, `mark-revision`, `apply-renames`, `snapshot`, `versions`, `stamp`, `sections`, `prune`, `outline`, `brief`, `skeleton`, `set-language`, `acronyms-suggest`, `check-evidence`, `discover`, `list`, `export`, `restore`, `rollback`, `style`, `pick` |
| `chitragupta draft spec` | `init`, `show`, `sign`, `status`, `align`, `seed` |
| `chitragupta draft unit` | `contract`, `accept`, `accept-many`, `status` |
| `chitragupta draft registry` | `build`, `check`, `excerpt`, `index` |
| `chitragupta draft book` | `assemble`, `status` |
| `chitragupta draft tldr` | `write`, `show` |
| `chitragupta draft style-notes` | `write`, `show` |
| `chitragupta draft figures <citekey>` | `--draft`, `--section`, `--json` |
| `chitragupta draft paper <citekey>` | `--json` |
| `chitragupta draft diff <draft>` | `--against`, `--format`, `--json` |
| `chitragupta draft tokens` | `mark`, `show` |
| `chitragupta draft carry <source> <target>` | `--section`, `--blocks`, `--after`, `--before`, `--end`, `--move`, `--apply`, `--json` |

### 🔍 `review` -- read-only aids, no gate

| Command | Subcommands / flags |
| --- | --- |
| `chitragupta review provenance <draft>` | `--json`, `--formats`, `--line N`, `--recheck` |
| `chitragupta review verbatim` | `overlap`, `scan` (`--line N`, `--lexical`), `recheck`, `locate` |
| `chitragupta review coverage <draft>` | `--query` (repeatable; the recorded queries when absent), `--k`, `--json`, `--write`, `--section`, `--reject`, `--reason`, `--unreject`, `--formats` |
| `chitragupta review synthesis <draft>` | `--unit`, `--json`, `--write`, `--formats` |
| `chitragupta review figure <draft>` | `--json`, `--write`, `--formats` |
| `chitragupta review uncited <draft>` | `--genre`, `--json`, `--write`, `--formats`, `--line N` |
| `chitragupta review quotation <draft>` | `--json`, `--write`, `--formats` |
| `chitragupta review agenda <draft>` | `--json`, `--formats`, `--accept ID`, `--baseline PATH` |
| `chitragupta review support <draft>` | `--json`, `--write`, `--formats` |
| `chitragupta review union <book>/book.tex` | `--json`, `--write`, `--formats` |
| `chitragupta review digest <draft>` | `--json`, `--formats`, `--baseline PATH` |
| `chitragupta review authorship <draft>` | `--json`, `--write`, `--formats` |
| `chitragupta review activity` | `--since DATE`, `--draft TEXT`, `--stale`, `--limit`, `--json` |
| `chitragupta review sources <draft>` | `--json` |
| `chitragupta review candidates <draft>` | `--json` |
| `chitragupta review uncited-cards <draft>` | `--genre`, `--json` |
| `chitragupta review verbatim-cards <draft>` | `--json` |
| `chitragupta review feedback <draft>` | `--json` |

### 🧠 `enrich` -- optional, whole-corpus

| Command | Flags |
| --- | --- |
| `chitragupta enrich` | `--stages docling,embed,bertopic,extract-keywords,seed-topics,converge,topic-graph`, `--for-draft PATH`, `--target host\|docker` (informational only; the probes decide), `--json` |

That is 4 layers and 42 verbs and aids (5 + 18 + 18 + 1), plus 4
package-level commands, giving **90 invocable leaf commands**: 7 + 5 +
(9 + 47) + (17 + 4) + 1. A test pins these counts by walking the live
parsers, so a verb added without a row here fails the suite.

`chitragupta/sync.py` carries a `__main__` block that looks like a fifth
entry point; it is a **tombstone** that refuses with exit 64 and names
the current command (`chitragupta corpus sync`). This page deliberately
does not spell the refused invocation out:
`tests/test_removed_command_scan.py` fails any document that hands a
reader a command that does not work, and decides by path, not context.

## 🌐 What carries the webapp

`chitragupta webapp` serves a page built from `frontend/`, a Vue 3 app,
into `assets/webapp/app/`. Git ignores the build, so each way of getting
chitragupta either builds the app or goes without it:

| Channel | Carries the build | How |
| --- | --- | --- |
| Wheel and sdist, on PyPI | Yes: `assets/webapp/app/`, never `frontend/` | `release.yml` sets up Node, `scripts/release.py` builds the app, and `uv build` packs it, because poetry-core keeps a gitignored file under the `assets` include. `release.yml` then fails if either distribution lacks `assets/webapp/app/index.html` or holds a `frontend/` path, and `tests/test_wheel_contents.py` pins the backend's behaviour |
| Release zip | Yes, the same build | `scripts/release.py` adds the build to the git-tracked files and leaves `frontend/` out ([CLI.md](CLI.md#-scriptsreleasepy)) |
| Toolchain image, `docker/Dockerfile` | No, by decision | The image holds the toolchain and no chitragupta source. You mount a checkout and build the app in it, as in the last row, so a build stage would have nothing to copy the app into |
| Agent image, `docker/Dockerfile.claude` | Whatever the PyPI wheel carries | It installs `chitragupta-cli` from PyPI, whose base install carries the webapp |
| `pip install git+https://...` | No: not supported for the webapp | pip builds that wheel from a clone, which has no `app/`, and `site-packages` has no `frontend/` to build in |
| A git checkout | Once you build it | In `frontend/`, run `npm ci --ignore-scripts && npm run build` with the Node major `frontend/.nvmrc` names, which `bash scripts/install_full_pipeline.sh frontend-deps` installs |

The build carries the licence notices of the npm packages it bundles,
`assets/webapp/app/THIRD-PARTY-LICENSES.txt`, so every channel that
carries the app carries them too;
[THIRD-PARTY-NOTICES.md](https://github.com/prasadtalasila/chitragupta/blob/main/THIRD-PARTY-NOTICES.md#the-built-webapp)
says what they hold.

Without a build, `chitragupta webapp` refuses to start and exits 2, and
`chitragupta doctor` reports the same text as `[missing]`. The text
depends on whether `frontend/package.json` sits beside the running
package, that is, on whether it runs from a checkout. From a checkout:

```text
the webapp is not built: <checkout>/assets/webapp/app has no index.html. In <checkout>/frontend, run 'npm ci --ignore-scripts && npm run build'
```

From an installed package:

```text
this installed package has no built webapp: <site-packages>/assets/webapp/app has no index.html. Reinstall it from PyPI with pip install --force-reinstall chitragupta-cli; a build from a git URL carries no built app
```

`chitragupta webapp` prints either one after its own name, on stderr.
[SECURITY.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/SECURITY.md#local-webapp)
has why the webapp serves only a build, never a development server.

The JSON Schemas of the `--json` documents, `assets/schemas/`
([CLI.md](CLI.md#-schemas)), and the parameter specs beside them, are
committed rather than built, so the wheel, the sdist, the release zip
and a git checkout all carry them;
`tests/test_wheel_contents.py` fails if the wheel or the sdist lacks
one.

---

Everything below is for maintainers: why the surface is shaped and
named as it is, and what a shipped name costs to change.

## 💡 The module form, and why it survives

Every row above has an exact equivalent:

```text
chitragupta <layer> <verb> ...   ==   python -m chitragupta.<layer> <verb> ...
```

Both are supported deliberately; keep both, neither is redundancy to
tidy away. The console script is for humans. The module form is what
`.claude/hooks/` and the genre skills use: a console script lives in one
venv's `bin/`, while the module form resolves from any interpreter that
can import the package. [CLI.md](CLI.md#-which-interpreter) records why
the gate chain must not be blockable by a broken venv, and
`chitragupta/core/hook_launchers.py` records that a hook launcher that does
not resolve produces *nothing at all*, no error and no log entry.
Routing the citation gate through a `PATH` lookup that can silently miss
would be worse than not packaging at all.

The hooks also import one module by name, `from chitragupta import
launcher_configs`, and older hooks and the installer imported
`hook_launchers` the same way. Both now live in `chitragupta/core/`, and
`chitragupta/__init__.py` resolves those two top-level names lazily to the
same module objects, so a project scaffolded by an older release keeps its
working hooks. That alias is kept for good.

The module form has one cost. `python -m` puts its working directory
first on `sys.path`, and a hook's child runs from the project root; in
an `init`-ed project a committed `chitragupta/` would shadow the
installed package. Three things close it: the hooks run the child with
`PYTHONSAFEPATH=1` in an installed-package project ([HOOKS.md](HOOKS.md)
has how, and the one case it cannot close); `chitragupta init` refuses
a directory that already holds `chitragupta/` or `chitragupta.py`, even
with `--force`; and the prose `init` scaffolds says `python -P -m`,
which keeps the working directory off `sys.path`. That is still the
module form.

## ⚖ What the decision answers

Making this a published package answered a set of objections, three of
which survive.

| The objection | Where it was written | What happened to it |
| --- | --- | --- |
| Needs renaming the `src` layout | `pyproject.toml` header | **Retired by doing it.** A top-level `src` in `site-packages` is unshippable |
| "Don't add a second install path" | `DEVELOPER-AGENTS.md` (git checkout only) | **Survives as an invariant**: one place a dependency fact is written, with two front doors onto it |
| Tier 1 must not be blockable by a broken venv | [CLI.md](CLI.md#-which-interpreter) | **Retired by keeping the module form.** The hooks never move to the console script |
| pip cannot pick a wheel index from the GPU driver | `pyproject.toml`'s torch note | **Survives, reduced.** `pip install …[enrich]` lands CPU-only torch on a CUDA host; `chitragupta install enrich` and `chitragupta install images` match torch to the driver as their last step, and `chitragupta doctor` names `chitragupta install enrich` when torch still cannot see the GPU |
| Command names can be renamed freely | the PR that shipped an early rename | **Survives, sharpened**: see [the last section](#-what-a-shipped-command-name-costs) |
| The deliverable is the docs and skills, not the code | `scripts/release.py`'s docstring | **Retired by `chitragupta init`**, without which a bare wheel would be the wrong shape |
| Everything is anchored to where the *code* lives | `REPO_ROOT`, once in `chitragupta/config.py` | **Retired by splitting it** into a discovered project root and a package-data root |

## 🗜 Why the zip ships too

The release archive stays. `scripts/release.py` builds it by a
**denylist**: every git-tracked file ships except a named few.
`chitragupta init` is an **allowlist**: a new root-level file is not
scaffolded unless someone adds it. A test pins the two against each
other, and the deliberate differences (`bench/`, `tests/`, `.github/`,
and CI config that is wrong outside this repository) are one named set
both sides read.

A developer-only skill, such as `demo-recorder` or `skill-bench`, is
left out of the zip, the wheel and the scaffold alike. Poetry cannot
exclude a path inside an `include`d folder, so `pyproject.toml` lists
the harness folders entry by entry;
[HARNESS.md](HARNESS.md#developer-only-skills) has the mechanism.

## ⚡ What a shipped command name costs

Once `chitragupta` is in users' `bin/`, a command name also lives in
shell scripts, Makefiles, CI configs, cron jobs and muscle memory, where
`git grep` cannot reach. A verb rename becomes a MAJOR bump with a
deprecation window, and breaks somebody's setup anyway. The verb
vocabulary is therefore permanent (the docstring of
`chitragupta/cli/draft/__init__.py` sets out why `retrieve` rather than
`retrieval`).
