---
name: demo-recorder-opencode
description: Records chitragupta's feature demo for this repository's developers -- a scripted webapp tour in headless Chrome and a numbered CLI tour against a throwaway copy of docs/examples/sample-project (asciinema, retimed), each at a desktop and a narrow size, rendered to GIF, MP4 and WebM (and SVG for the terminal), then joined webapp first into one demo per size, the narrow one becoming docs/images/demo.gif. Also records a private tour of a real project's own drafts (discovery, per-step report, `--only-working`). Triggers when a developer asks to record, re-record or refresh the demo, screencast or feature tour, or to add a command to it. Writes no draft and cites nothing. Developer-only -- no wheel, release zip or `chitragupta init` project carries it.
tags: [developer, demo, recording]
metadata:
  audience: developer
---

# demo-recorder

A developer tool. You are changing or exercising this repository, so
`DEVELOPER-AGENTS.md` governs the session, not `AGENTS.md`. Paths in
this skill are from the project root. The `audience: developer` line
above keeps this skill and its `scripts/` out of every distribution
(see `chitragupta/core/developer_skills.py`). Keep that line, and put any
new recording code under `.claude/skills/demo-recorder/scripts/` so it
is left out with them.

## What you need

asciinema 2.x, agg, svg-term-cli, node/npm and ffmpeg, plus a venv with
the enrich extra (`.venv-full/bin/python`).
`bash .claude/skills/demo-recorder/scripts/install_tools.sh --check`
lists each and exits 1 if one is missing; without `--check` it installs
them with apt and sudo. The webapp tour also needs what
`.claude/skills/demo-recorder/references/webapp-tour.md` lists. Read
`.claude/skills/demo-recorder/references/outputs.md` for the sizes, the
files and why each is made the way it is.

Everything goes into one folder per day under the repository root,
which git ignores: `OUT=content/demo-recordings/$(date +%Y%m%d)` (year,
month, day), then `mkdir -p "$OUT"`. The private recordings (below) go in
`$OUT/private`. Recordings never go into git, except
`docs/images/demo.gif` in step 8.

## Steps

0. **Keep the coverage whole.** Every CLI verb is run by `tour.sh` or
   listed with a reason in `coverage.toml`, and `scripts/tour_features.ts`
   reads the webapp's Corpus views and draft steps from its own sources, so
   `tests/test_demo_recorder_coverage.py` fails for a feature a recording
   would miss. Add the step or the reason when it does.
1. **Read the tour.** `.claude/skills/demo-recorder/scripts/tour.sh`
   runs each step in a temporary copy of the sample project, because
   `corpus sync` and `enrich` rewrite the project they run in. Each
   step's command must be in `docs/CLI.md`, each citekey in
   `docs/examples/sample-project/papers/bibliography.bib`. Keep the
   `# N. ...` headings, which retiming matches.
2. **Dry-run it.** `PAUSE=0 PY=<venv python> bash
   .claude/skills/demo-recorder/scripts/tour.sh`. A traceback, a usage
   error or a host path such as your home folder means fix the tour and
   dry-run again. *Done when* every step prints what its heading
   promises and `git status` shows the sample project unchanged.
3. **Record the terminal**, at 80 columns:

   ```bash
   PY=<venv python> asciinema rec --cols 80 --rows 32 --idle-time-limit 2 \
     -c 'bash .claude/skills/demo-recorder/scripts/tour.sh' "$OUT/tour.cast"
   ```

   Without a terminal, wrap it in `script -qec '...' /dev/null` with
   `TERM=xterm-256color`.
4. **Retime** the `pip install` scroll:

   ```bash
   python3 .claude/skills/demo-recorder/scripts/retime_cast.py \
     "$OUT/tour.cast" "$OUT/tour.final.cast" --start '# 1.' --end '# 2.' --speed-up 4
   ```

5. **Render the terminal** at both sizes and in all four formats:
   `bash .claude/skills/demo-recorder/scripts/render_cli.sh "$OUT"`. It
   refuses a cast that shows your home folder.
6. **Record the webapp** at both sizes, with the frontend built:

   ```bash
   for size in desktop narrow; do CHITRAGUPTA_PYTHON=$PWD/.venv-full/bin/python \
     bash .claude/skills/demo-recorder/scripts/webapp_tour.sh $size "$OUT"; done
   ```

   A run fails if the project's temporary path or your home folder was
   on screen (sightings in `$OUT/frames-<size>/leaks.txt`) or the page
   logged an error.
7. **Combine**, webapp first:
   `bash .claude/skills/demo-recorder/scripts/combine.sh "$OUT"` makes
   `demo-desktop` and `demo-narrow` and writes `$OUT/README.txt`, every
   file with its length and size. Look at a few frames of each combined
   video (`ffmpeg -ss 30 -i "$OUT/demo-narrow.mp4" -frames:v 1 "$OUT/frames-at30.png"`):
   webapp first, nothing cut off. Then `rm -r "$OUT"/frames-*`.
8. **Update the docs.** `cp "$OUT/demo-narrow.gif" docs/images/demo.gif`
   if it is under 13.4 MB; otherwise make a smaller one as
   `.claude/skills/demo-recorder/references/outputs.md` says. Run
   `npm run build` in `frontend/` and report its Help line.
   *Done when* `README.txt` lists every recording and the report names
   each file's length and size.

## Private recordings

The published demo uses the sample project. To record the same kinds of
feature on a real project's own drafts (never published), run
`PY=<venv python> bash .claude/skills/demo-recorder/scripts/private_run.sh
"$OUT/private" [--only-working]`. It discovers what the drafts support,
tries every step, records what failed, and with `--only-working` also
writes `only-working/` without the failed steps. It works on a copy of the
project and never edits or signs the real one. Read
`.claude/skills/demo-recorder/references/private-mode.md` first. *Done when* `$OUT/private/README.txt`
lists every recording and `report-*.json` names each step as ok or failed.
