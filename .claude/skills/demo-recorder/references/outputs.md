# The recordings: sizes, files and formats

Two sizes, the narrow one exactly half the desktop one:

| Size | Terminal | Webapp |
| --- | --- | --- |
| desktop, 1408x1296 | the 80-column cast drawn by `agg --font-size 28` (1382x1294), padded | a 1408x1296 viewport at device scale 1 |
| narrow, 704x648 | `agg --font-size 14` (691x647), padded | a 704x648 viewport at device scale 2, the webapp's narrow layout; the screencast delivers it at 704x648 |

The terminal stays at 80 columns at both sizes: the README shows the
GIF in a column about 830px wide, and a wider terminal is shrunk until
its text is smaller than the page's.

Each recording `cli-<size>`, `webapp-<size>` and `demo-<size>` (webapp
then terminal) comes as:

- `.master.mp4`: x264 at crf 18, the high-quality master. The MP4 and
  WebM are encoded from it, and `combine.sh` joins the masters.
- `.mp4` (x264 crf 26) and `.webm` (VP9 crf 40), to share.
- `.gif` at 8 frames a second, one `palettegen`/`paletteuse` pass, no
  dither. It is made from lossless sources, never from the master: agg's
  GIF, the webapp's frames, or for a combined demo the two GIFs it
  joins. Made from H.264 it carries the codec's noise and comes out
  three times larger.
- `cli-<size>.svg` only: SVG exists only for the terminal recordings,
  because svg-term draws the cast as text; a webapp SVG would embed
  every raster frame and run to hundreds of MB. Both SVGs are the one
  `svg-term --window` drawing, given the size's width and height.

`tour.cast` and `tour.final.cast` stay as the terminal's source. The
webapp's `frames-<size>/` folders (hundreds of MB of PNG) are deleted
once the combined videos are checked: the masters keep their quality.

`docs/images/demo.gif` is `demo-narrow.gif`. The README embeds it with
an HTML `<img>`, as does `docs/DEMO.md`; the in-app Help drops raw HTML,
so the GIF does not count against its 7,500,000-byte cap. A 7-minute
narrow demo comes out about 12.9 MB; the limit is that size plus 0.5 MB,
13.4 MB. If it grows past that, make it
again from `webapp-narrow.gif` and `cli-narrow.gif` at 6 frames a
second with `palettegen=max_colors=64`; most of its size is the
terminal's scrolling, so fewer colours buy little.
