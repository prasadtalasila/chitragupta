# 🪟 Windows: what works, what doesn't, and how to install

Status: **reference.**

For someone running this pipeline on Windows, natively or under WSL2.
The Linux and macOS install is in [CLI.md](CLI.md#-installing). CI runs a
blocking `windows-latest` leg over what is described here.

## ⚡ The short answer

**Use WSL2 with Debian or Ubuntu if you can.** Everything works there,
GPU included, and the install is the ordinary Linux one. Native Windows
works too, but three OS packages have to be installed by hand.

| | Native Windows | WSL2 (Debian/Ubuntu) |
| --- | --- | --- |
| Drafting, the citation gate, the webapp | yes | yes |
| Corpus sync | needs Poppler, or `[parser] backend = "docling"` with the `enrich` extra | yes, via `os-deps` |
| The review layer's thirteen aids | yes, bar one: `figure` runs but reports only four of its nine checks without `lualatex` | yes |
| `draft render` to PDF | needs Pandoc + a TeX distribution installed by hand | yes, via `os-deps` |
| `chitragupta enrich` | yes | yes |
| GPU acceleration | CPU only | yes; see [below](#-gpu-features-under-wsl2) |

## 🧩 The situation

Two things make Windows different. First, a git checkout installs
through a bash script, `scripts/install_full_pipeline.sh`, so a checkout
needs Git Bash. The published package needs only `pip`.

Second, the hooks depend on the launcher's name. Every hook starts as
`python`, which a virtual environment creates on every platform
([HOOKS.md](HOOKS.md#-the-launcher-contract) has why). A hook whose
launcher does not resolve produces **nothing at all**: no error, no log
line. The citation gate is one of those hooks, so drafts would land
ungated. `chitragupta draft gate`, `chitragupta doctor` and the
session-start preflight report it.

If you write a hook of your own, always write `${CLAUDE_PROJECT_DIR}`. An
unbraced `$CLAUDE_PROJECT_DIR` is expanded by the *shell*, and on a
Windows host without Git Bash that shell is PowerShell, where it expands
to nothing.

## 🔧 Installing: native Windows

1. **Install Python 3.12, 3.13 or 3.14** (not 3.14.1) from python.org
   or the Microsoft Store, with "Add to PATH" enabled. Confirm that
   `python --version` finds it.

2. **Install the package** into a venv, in any shell:

   ```console
   python -m venv .venv-full
   .venv-full\Scripts\activate
   pip install chitragupta-cli
   chitragupta init
   ```

   Keep the `-cli` in the name: `chitragupta` on PyPI is a different
   project, and installing it in the same venv breaks this one.
   [PACKAGING.md](PACKAGING.md#-three-names-one-of-them-registered) has
   the two commands that recover from it.

   For a git checkout instead, install Git for Windows, which provides
   Git Bash, and run this in a Git Bash prompt:

   ```bash
   python -m venv .venv-full
   source .venv-full/Scripts/activate
   bash scripts/install_full_pipeline.sh python-deps
   ```

   `os-deps` is apt-only and will not run here; that is expected.

3. **Install the three OS binaries by hand**:

   ```bash
   winget install JohnMacFarlane.Pandoc
   winget install MiKTeX.MiKTeX
   winget install oschwartz10612.Poppler
   ```

   Poppler provides the `pdftotext` that `corpus sync` uses; add its
   `bin` directory to `PATH` yourself, as its package does not. The other
   two are for rendering.

   A book with an [index](book/BOOK-INDEX.md) also needs `upmendex`,
   MiKTeX's `miktex-upmendex-bin-x64` package, from the MiKTeX Console's
   Packages tab.

4. **Check what you have:**

   ```bash
   python -m chitragupta.doctor
   ```

Without step 3, `corpus sync` with the default parser records each paper
but parses none and says so, `draft render` reports a missing binary, and
about 30 of the test suite's render and PDF tests
skip themselves. The citation gate, every genre skill and every review
aid but `figure` need no OS package.

**The `figure` aid is the one to watch**, because it does not refuse:
five of its nine checks need `lualatex`, including node overlap and
content protrusion, so without TeX it runs the other four and names
what it skipped. A green `figure` report on a host without TeX is not a
clean report ([CLI.md](CLI.md#-chitragupta-review-figure)).

## 🐧 Installing: WSL2

Install a Debian or Ubuntu distribution, then follow
[CLI.md](CLI.md#-installing) unchanged: inside WSL2 this is a Linux
host, and `os-deps` works.

**Keep `papers/` and `content/` on the WSL2 filesystem, not under
`/mnt/c/`.** The Windows drives are reached over a 9p mount whose
per-file overhead makes a corpus sync bound by I/O. Put the project in
your WSL2 home directory.

## 🎮 GPU features under WSL2

The whole `enrich` layer works on the GPU: CUDA-on-WSL2 is NVIDIA's
supported configuration. The step that matches torch to the driver reads
the `CUDA Version: X.Y` line of `nvidia-smi`, which WSL2 provides at
`/usr/lib/wsl/lib/nvidia-smi`; it reports the Windows driver's CUDA
ceiling, the right number for choosing a wheel.

**Install the NVIDIA driver on Windows only, never inside WSL.** A Linux
driver installed in the distribution shadows the passthrough and breaks
CUDA.

Native Windows is CPU-only for this pipeline. The `enrich` layer still
runs, more slowly; [PERFORMANCE.md](PERFORMANCE.md) has the numbers.

## 🛑 Stopping a sync or enrich the webapp started

Windows has no SIGINT to send a process group, so the webapp's Stop sends
the job Ctrl-Break, which the command reads as Ctrl-C. The run ends with
its `interrupted` line and exit code 130, keeping every paper parsed
before it. A run in its parse pool stops at once; a serial run stops when
the document it is parsing is done.

If the job is still running 10 s later, or the server has no console to
send the break on, the webapp ends it and every worker it started with
`taskkill /PID <pid> /T /F`, and the job's outcome is `stopped`. Stopping
the webapp runs the same steps first.

The command runs in a Windows job object the webapp holds. When the
command exits, the webapp lets the job object go, and Windows ends any
worker still in it, one that ignored the break included. A webapp that
crashes ends its running job the same way; on Linux and macOS that job
would run on. A process the command started in the instant before it
joined the job object would escape it; the command starts none that
early.

## 🚫 Why there is no PowerShell installer

`DEVELOPER-AGENTS.md` forbids a second install path: there is one place
a dependency fact can be written, so a fix lands once and every target
picks it up. The gap on Windows is three OS packages with no apt behind
them, and scripting `winget` would not close it. What helps is knowing
which binaries matter and what stops working without them, and this page
and `chitragupta doctor` say that.
