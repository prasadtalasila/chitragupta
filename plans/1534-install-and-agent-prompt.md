# #1534: webapp in the base install, install commands, agent prompt

Status: **design, approved by the owner 2026-12-21.** Built with three
changes, recorded at the top of
[the task plan](1534-install-and-agent-prompt-tasks.md).

**Written for** whoever builds #1534. **Assumed:**
[docs/PACKAGING.md](../docs/PACKAGING.md)
and `chitragupta/core/install.py` as they stand at 9.28.1. **Not covered
here:** `uvx`, a first-run setup screen in the webapp, and a
`curl | sh` bootstrap. Each was considered and left out (below).

## Why

A new user should get from nothing installed to an open webapp in as
few steps as possible, and every optional feature should be one
command spelled one way, so that the README, `doctor`, the ai-images
skill and the agent prompt all say the same thing.

## Goals

1. `pip install chitragupta-cli` alone is enough for `chitragupta webapp`.
2. Optional features install as:

   ```text
   chitragupta install os-deps
   chitragupta install enrich
   chitragupta install images
   ```

3. A prompt a user downloads, or names by URL, and gives to a coding
   agent that runs shell commands. The agent does the whole install and
   asks which features to add when the user is there to answer.

## Non-goals and anti-goals

- No change to what the `enrich` or `images` extras contain.
- No new way to install outside `chitragupta install` and the install
  script: `install images` reaches the same pip and `ensure_gpu_torch`
  steps that exist today.
- The prompt never installs an extra the user did not pick. Silence
  means base install plus webapp, nothing else: every extra is large or
  needs root, and all can be added later.

## Decisions

### Webapp in the base install

- `fastapi` and `uvicorn` move from the `webapp` extra into
  `[project].dependencies`, with the same version windows.
- `webapp = []` stays as an empty extra, so `pip install
  'chitragupta-cli[webapp]'` in old docs and scripts installs without
  pip's unknown-extra warning.
- The `chitragupta-cli` wheel does not grow; a user's install gains 14
  packages, 3.5 MB downloaded and about 19 MB on disk (measured
  2026-12-21).
- The import-lightness rules (CODE-STANDARDS, `test_lightness.py`) are
  about what loads at import, not what is installed, and still hold.
- `serve.py`'s missing-module refusal stays as a guard for a broken
  environment; its hint and `webapp_build.py`'s no longer name the
  `webapp` extra.

### Install stages

- `chitragupta install enrich`: pip-installs the extra pinned to the
  running version, then runs the install script's `gpu-torch` stage
  against the running interpreter. Exit code is the first non-zero of
  the two; the GPU step does not run when pip failed.
- `chitragupta install images`: new; the same two steps with the
  `images` extra. Both extras carry the same torch window, so both have
  the same CPU-only-torch risk.
- `chitragupta install gpu-torch`: refused by name, like `python-deps`
  and `all`, naming `chitragupta install enrich` (owner's call: fold it
  into enrich).
- `install images` refuses outside an installed distribution, as
  `install enrich` does, naming the checkout's equivalent
  (`uv sync --inexact --extra images`).
- `doctor`'s fix for CPU-only torch becomes `chitragupta install enrich`.
- The ai-images skill installs with `chitragupta install images`.

### README

The Quickstart's pip-install block becomes the base install, `init`,
`--help`, and three `chitragupta install` lines; the
`pip install '…[extra]'` lines go. One line points to the agent prompt.

### Agent install prompt

- `docs/install-prompt.txt` is the prompt. mkdocs copies non-Markdown
  files verbatim, so it is served raw at
  `https://prasad.talasila.in/chitragupta/install-prompt.txt`, and a
  user can paste one line: *Read that URL and follow it.*
- `docs/INSTALL-WITH-AN-AGENT.md`, in the mkdocs nav, carries the
  download link, the one-line route, and the prompt text.
- The prompt has the agent: check OS and Python 3.12 or newer; pick the
  project folder; create `.venv-full`; `pip install chitragupta-cli`;
  `chitragupta init`; ask about os-deps, enrich and images (purpose,
  size, whether this machine can run it); install what was picked with
  `chitragupta install …`; run `chitragupta doctor`; start
  `chitragupta webapp --agent <its own harness>` and hand over the link.

## Approaches considered

| Approach | Trade-off | Outcome |
| --- | --- | --- |
| Prompt as a docs-site file, served raw | Always current; one URL | **Chosen** |
| Same, plus a frozen copy on each GitHub release | Suits a pinned install; one more thing in `release.py` to keep in step | Not chosen |
| Prompt shipped inside the package | The user has no package yet when they need it | Ruled out |
| `uvx --from chitragupta-cli chitragupta webapp` | One command, no venv; but `init`'s hooks need chitragupta importable from `.venv-full` | Out of scope |

## Release

One issue, one branch, one PR, one MINOR bump: `install images` is new
functionality and the base dependencies change.
`assets/schemas/install.params.json`
gains `images`; it is listed under "Schema changes" in the PR.

## Left to the builder

- Wording of the prompt and the new docs page.
- Which tests move with `gpu-torch`'s refusal.
- Whether the ai-images skill edit needs a skill-bench run before merge
  (the standing rule says it does; ask the owner if it is the only
  blocker).
