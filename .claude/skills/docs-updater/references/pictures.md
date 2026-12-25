# The pictures

`python3 .claude/skills/docs-updater/scripts/shots.py list` prints every
picture under `docs/images/`, what makes it and which pages show it.

## A webapp screenshot

Each is one `shot(...)` call in `frontend/e2e/docs-*.test.ts`, which runs
on a fresh copy of the sample project. To add one:

1. Put the call in the test whose screen it shows, after the clicks a
   reader would make. `docs-guides-screenshots.test.ts` replays
   `docs/web/TUTORIAL.md`, so change the two together.
2. Reuse a viewport from `frontend/e2e/docs-shots.ts`. A new width also
   goes into `CSS_WIDTHS` in `shots.py`, which uses it to skip the top bar.
3. Clear the console after a command that prints a path: no host path may
   reach a picture.
4. `papers: PAPERS` seeds a ledger made for tests: one paper has a failed
   parse, so its citekeys show as unknown. Set it to parsed, as
   `docs-authorship-screenshots.test.ts` does, or run a real sync, as
   `docs-guides-screenshots.test.ts` does.
5. Give the page alt text that says what the picture shows, for a reader
   who cannot see it.
6. Build the frontend once with a placeholder file at the picture's path,
   since the Help bundle refuses a missing one, then run `retake.sh`.

No GIF over 40 KB. Every picture also goes into the webapp's Help bundle,
so keep each PNG under about 130 KB.

## A diagram

Edit the `mermaid` block in the page, never the `.mmd`. After `--sync`:

```bash
echo '{"args":["--no-sandbox"]}' > /tmp/puppeteer.json
python3 scripts/render_diagrams.py --puppeteer-config /tmp/puppeteer.json <name>
```

An SVG may be at most 920 px wide; `tests/test_diagram_export_width.py`
checks it.

## The figure checks' examples

`docs/figure-checks/README.md` has the two commands that redraw one, under
"The example figures". Redraw one only when its `.tex` changed.

## Made by hand

| Picture | Remake it when | How |
| --- | --- | --- |
| `docs/images/figure-drawer/twin-loop.png` | the control-loop scaffold or the house style changes | draw the example of `docs/FIGURE-DRAWER.md` with the figure skill, then `chitragupta figure look` |
| `docs/images/reviewer-copy/redline-example.png` | the redline's look changes | make the five edits `docs/REVIEWER-COPY.md` lists on a scratch draft, `chitragupta draft diff <draft> --format pdf`, and crop the page |

Tell the developer before you remake one: its page describes the picture
detail by detail.
