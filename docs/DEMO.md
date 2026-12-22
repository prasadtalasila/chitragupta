# 🎬 Demo recording

Status: **reference.**

See the pipeline run before reading the rest of the documentation. The
recording is two tours, one after the other, both against the committed
sample project ([docs/examples/](examples/README.md)), so every command
and every citekey in it is real:

1. **The webapp.** A draft opened, read with its citation chips, edited
   side by side and gated; the guided steps, the outline and corpus
   retrieval; the verbatim scan, the review report and a render; a
   snapshot; a draft handed to the Agent pane and taken back; the
   corpus's ledger, search, reader and Topics views; a sync; and the
   Book screen. A stand-in agent replays a scripted turn, so no model is
   called.
2. **The terminal.** Fifty-six numbered steps at 80 columns, from
   `pip install` (a dry run) and `corpus sync` through topic discovery,
   the citation gate, the dossier, the book track and the review aids.

<!-- markdownlint-disable-next-line MD033 -->
<img src="images/demo.gif" alt="Animated recording: the webapp opens
a draft of the sample project, gates it, works its outline, retrieval
and review steps, hands it to an agent, browses the corpus and its
topics, and syncs; then a terminal runs the same pipeline's commands,
from corpus sync and topic discovery to the citation gate and the
review aids." width="704">

This GIF is the narrow recording, 704x648, where the webapp shows one
pane at a time in tabs. A desktop recording at 1408x1296 shows the
webapp's full layout and the same terminal at twice the font size.

## 📦 Where the full-quality recordings are

Recordings are binaries and stay out of git, all but `demo.gif`. Each
run writes one folder, `content/demo-recordings/<yyyymmdd>/`, in the
repository it was made from: the webapp, the terminal and the two
joined, each at both sizes, as MP4, WebM and GIF, with a high-quality
master MP4 and the terminal's asciinema cast. The terminal recordings
also come as animated SVG. A `README.txt` in the folder lists every file
with its length and size.

The terminal tour leaves out the live-LLM genre skills, which need a
model, the slow `docling` stage, and the verbs a person signs with or
that need a compiled figure or book.
A test fails when a new command is in no tour of the recorder's and has
no reason in its `coverage.toml`.
[WRITE-A-BOOK.md](WRITE-A-BOOK.md) walks the signing half of the
book track in prose.

## 🛠 How it is made

The demo-recorder skill, `.claude/skills/demo-recorder/`, makes all of
it. It is developer-only, so no wheel, release archive or `chitragupta
init` project carries it, and its `SKILL.md` has the steps. In short:

- **The terminal**: `asciinema` records a real shell session, 80x32; the
  `pip install` scroll is sped up; `agg` draws both sizes, and
  `svg-term` the SVG.
- **The webapp**: a scripted tour drives headless Chrome at both
  viewport sizes, with its captions drawn into the page.
- **Encoding**: `ffmpeg` joins the two, webapp first, and encodes each
  format.

Both tours run in a temporary copy of the sample project, so neither
touches a real one, and a run fails if the recording machine's own paths
are ever on screen.
