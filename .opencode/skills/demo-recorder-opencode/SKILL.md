---
name: demo-recorder-opencode
description: Records chitragupta's feature demo for this repository's developers -- a numbered CLI tour against a throwaway copy of docs/examples/sample-project, captured with asciinema, retimed, rendered to GIF and SVG, and encoded to MP4 and WebM with ffmpeg; and a scripted webapp tour in headless Chrome at a desktop and a narrow size, encoded the same way. Triggers when a developer asks to record, re-record or refresh the demo, screencast or feature tour, or to add a command to it. Writes no draft and cites nothing. Developer-only -- no wheel, release zip or `chitragupta init` project carries it.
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

| Tool | For |
| --- | --- |
| a venv with the enrich extra | running the tour; pass its interpreter as `PY` (`.venv-full/bin/python`) |
| asciinema 2.x | recording the terminal. 3.x changed its flags and its default `.cast` format; the scripts read 2.x's |
| agg, svg-term-cli | `.cast` to GIF and to SVG |
| node, npm | installing svg-term-cli |
| ffmpeg | GIF to MP4 and WebM |

`bash .claude/skills/demo-recorder/scripts/install_tools.sh --check`
lists each one and exits 1 if any is missing. Without `--check` it
installs what is missing, system-wide and with sudo: apt packages, agg
into `/usr/local/bin`, and svg-term-cli with `npm install -g`. It needs
apt, so on another system install the table by hand. None of these is a
dependency of this repository. Pick an output folder `OUT` outside the
checkout. Recordings are binaries and never go into git.

## Steps

1. **Read the tour.** `.claude/skills/demo-recorder/scripts/tour.sh`
   copies the sample project to a temporary folder and runs each step
   from there, because `corpus sync` and `enrich` rewrite the project
   they run in and the committed one is pipeline output. To change what
   the demo shows, edit the tour. Each step's command must be in
   `docs/CLI.md`, and each citekey must be one in
   `docs/examples/sample-project/papers/bibliography.bib`. Keep the
   `# N. ...` headings, which the retiming step matches.
   *Done when* the tour names only commands and citekeys that exist.
2. **Dry-run it.** `PAUSE=0 PY=<venv python> bash
   .claude/skills/demo-recorder/scripts/tour.sh`, about a minute. Read
   every step's output. A traceback, a usage error or a host path such
   as your home folder means fix the tour, then dry-run again. *Done
   when* every step prints what its heading promises, and
   `git status` shows the sample project unchanged.
3. **Record.** From the repository root:

   ```bash
   PY=<venv python> asciinema rec --cols 80 --rows 32 --idle-time-limit 2 \
     -c 'bash .claude/skills/demo-recorder/scripts/tour.sh' "$OUT/tour.cast"
   ```

   Without a terminal of your own, wrap it in `script -qec '...' /dev/null`
   with `TERM=xterm-256color` set. Keep 80 columns: the README shows
   `demo.svg` in a column about 830px wide, and a wider terminal is
   shrunk until its text is smaller than the page's.
4. **Retime.** Speed up the `pip install` scroll:

   ```bash
   python3 .claude/skills/demo-recorder/scripts/retime_cast.py \
     "$OUT/tour.cast" "$OUT/tour.final.cast" --start '# 1.' --end '# 2.' --speed-up 4
   ```

   `--tail` stretches everything after the span (a factor above 1
   slows it down). The script prints the old and new length.
5. **Render the terminal.**
   `agg --font-size 14 "$OUT/tour.final.cast" "$OUT/tour.gif"` and
   `svg-term --in "$OUT/tour.final.cast" --out "$OUT/tour.svg" --window`.
6. **Encode.** Pad the GIF (80 columns, about 691x647) to 704x648, so
   the terminal text stays at full size, and make the WebM:

   ```bash
   ffmpeg -y -i "$OUT/tour.gif" -vf "fps=10,pad=704:648:(ow-iw)/2:(oh-ih)/2" \
     -c:v libx264 -crf 28 -pix_fmt yuv420p "$OUT/demo.mp4"
   ffmpeg -y -i "$OUT/demo.mp4" -c:v libvpx-vp9 -b:v 0 -crf 40 "$OUT/demo.webm"
   ```

7. **Check and hand over.** `grep -c "$HOME" "$OUT/tour.final.cast"`
   must print 0. Look at a few frames of `demo.mp4`
   (`ffmpeg -ss 30 -i "$OUT/demo.mp4" -frames:v 1 "$OUT/at30.png"`).
   Report each output's path, length and size. *Done when* `demo.mp4`,
   `demo.webm`, `tour.gif` and `tour.svg` exist, play, and show no host
   path.

## The webapp tour

A separate video of the webapp, at two sizes: `desktop` is a 1408x1296
viewport at device scale 1 (the terminal's 704x648 frame doubled), and
`narrow` is 704x648 at device scale 2, the webapp's narrow layout. Both
come out 1408x1296.

| Tool | For |
| --- | --- |
| `frontend/node_modules` (`npm ci` in `frontend/`) and a built webapp (`npm run build`) | puppeteer-core, vitest and the e2e harness the tour reuses |
| chrome-headless-shell | the browser; `npm run e2e:browser` in `frontend/` installs the pinned one, or pass any as `CHROME_PATH` |
| a venv with the enrich extra | the server and the tour's `enrich --stages embed`; pass it as `CHITRAGUPTA_PYTHON` |
| ffmpeg | frames to MP4, WebM and GIF |

`scripts/webapp_tour.test.ts` is the tour, a vitest file that imports
`frontend/e2e/harness.ts` and `docs-shots.ts`: it starts the webapp on a
temporary copy of the sample project with its papers seeded and a
stand-in Claude Code, builds the embedding index, and drives the
browser through the states `frontend/e2e/docs-screenshots.test.ts`
reaches. It is skipped unless `WEBAPP_TOUR` and `TOUR_OUT` are set, and
`scripts/webapp_tour.config.mjs` is its only config, so the e2e suite
never runs it. A caption and a pointer are drawn into the page through
the CSSOM, never a `style` attribute, which the CSP refuses. Frames come
from the CDP screencast, each held until the next one arrives, so a
still screen costs nothing; waits on the server (a verbatim scan, a
render, a sync) play four times faster and say so in the caption.

```bash
CHITRAGUPTA_PYTHON=$PWD/.venv-full/bin/python \
  bash .claude/skills/demo-recorder/scripts/webapp_tour.sh desktop "$OUT"
CHITRAGUPTA_PYTHON=$PWD/.venv-full/bin/python \
  bash .claude/skills/demo-recorder/scripts/webapp_tour.sh narrow "$OUT"
```

`TOUR_PACE=0.2` shortens every pause for a quick dry run. Each run
writes `$OUT/frames-<size>/` and `$OUT/webapp-<size>.{mp4,webm,gif}`
(the GIF scaled to 704 wide at 6 fps), and prints each file's length and
size. The desktop tour runs about 3.5 minutes; the narrow one, which
covers only what its tabs change, about 1.5.

*Done when* the run passes: it fails if the project's temporary path or
your home folder was on screen at any moment (each sighting is in
`$OUT/frames-<size>/leaks.txt`) or the page logged an error. Commands
that print the project's path run with the console's log hidden and are
cleared after. Look at a few frames before handing the videos over.
