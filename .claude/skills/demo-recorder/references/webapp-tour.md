# The webapp tour: tools and how it works

| Tool | For |
| --- | --- |
| `frontend/node_modules` (`npm ci` in `frontend/`) and a built webapp (`npm run build`) | puppeteer-core, vitest and the e2e harness the tour reuses |
| chrome-headless-shell | the browser; `npm run e2e:browser` in `frontend/` installs the pinned one, or pass any as `CHROME_PATH` |
| a venv with the enrich extra | the server and the tour's `enrich --stages embed`; pass it as `CHITRAGUPTA_PYTHON` |
| ffmpeg | frames to the master MP4, MP4, WebM and GIF |

`scripts/webapp_tour.test.ts` is the tour, a vitest file that imports
`frontend/e2e/harness.ts` and `docs-shots.ts`: it starts the webapp on a
temporary copy of the sample project with its papers seeded and a
stand-in Claude Code, builds the embedding index, and drives the
browser through the states `frontend/e2e/docs-screenshots.test.ts`
reaches. It is skipped unless `WEBAPP_TOUR` and `TOUR_OUT` are set, and
`scripts/webapp_tour.config.mjs` is its only config, so the e2e suite
never runs it. `scripts/tour_recorder.ts` holds the recorder, the captions
and the pointer, which the private tour uses too. A caption and a
pointer are drawn into the page through
the CSSOM, never a `style` attribute, which the CSP refuses. Frames come
from the CDP screencast, each held until the next one arrives, so a
still screen costs nothing; waits on the server (a verbatim scan, a
render, a sync) play four times faster and say so in the caption.

`TOUR_PACE=0.2` shortens every pause for a quick dry run. Each run
writes `$OUT/frames-<size>/` and `$OUT/webapp-<size>.master.mp4`, then
`scripts/encode.sh` makes `webapp-<size>.{mp4,webm,gif}` from them and
prints each file's length and size. The desktop tour runs about 3.5
minutes; the narrow one, which covers only what its tabs change, about
1.5.
