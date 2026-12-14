# 🎬 Demo recording

Status: **reference.**

**Written for** anyone who wants to see the pipeline run before reading
the rest of the documentation. The recording is two tours, one after
the other, both against the committed sample project
([docs/examples/](examples/README.md)), so every command and every
citekey in it is real:

1. **The webapp.** A draft opened, read with its citation chips, edited
   side by side and gated; the guided steps, the outline and corpus
   retrieval; the verbatim scan, the review report and a render; a
   snapshot; a draft handed to the Agent pane and taken back; the
   corpus's ledger, search, reader and Topics views; a sync; and the
   Book screen. A stand-in agent replays a scripted turn, so no model is
   called.
2. **The terminal.** Thirty-six numbered commands at 80 columns, from
   `pip install` (a dry run) and `corpus sync` through topic discovery,
   the citation gate, the dossier, the book track and nine of the twelve
   review aids.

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
run writes one folder, `content/<timestamp>_demo-recordings/`, in the
repository it was made from: the webapp, the terminal and the two
joined, each at both sizes, as MP4, WebM and GIF, with a high-quality
master MP4 and the terminal's asciinema cast. The terminal recordings
also come as animated SVG, which is drawn from the cast as text; the
webapp has no SVG, because it would have to embed every frame as an
image. A `README.txt` in the folder lists every file with its length
and size.

Three groups of commands are absent from the terminal tour on purpose:

- **The verbs that write to the sample project** (`dossier init`, `spec
  sign`, `unit accept`, `tldr write`, `registry build`), because a
  recording that leaves the repository dirty cannot be re-run.
  [WRITE-A-BOOK.md](WRITE-A-BOOK.md) walks that half in prose.
- **`review union`**, which reads an assembled `book.tex`; the sample
  project's `twin-basics` deliberately ships un-assembled.
- **The live-LLM skills and the `docling` stage.** The genre skills need
  a model, and `docling` is the slowest stage with nothing committed
  depending on it. `draft figures` is still shown, reporting that the
  stage has not run.

## 🛠 How it is made

The demo-recorder skill, `.claude/skills/demo-recorder/`, makes all of
it. It is developer-only, so no wheel, release archive or `chitragupta
init` project carries it, and its `SKILL.md` has the steps.

- **The terminal**: `asciinema` records a real shell session, 80x32,
  in a temporary copy of the sample project; the `pip install` scroll
  is sped up; `agg` draws the cast at font size 14 for the narrow size
  and 28 for the desktop one, and `svg-term --window` draws the SVG.
- **The webapp**: a scripted tour drives headless Chrome over CDP
  against a temporary copy of the sample project, at a 1408x1296
  viewport and at the webapp's narrow 704x648 one. Its captions are
  drawn into the page, and the run fails if the project's temporary path
  or the recording machine's home folder is ever on screen.
- **Encoding**: `ffmpeg` makes a crf 18 master of each recording,
  joins the masters webapp first, and encodes the MP4 (x264), the WebM
  (VP9) and the GIF (8 frames a second, one `palettegen`/`paletteuse`
  pass, made from lossless frames rather than the master).

Nothing touches a real project, and a recording is kept only if `git
status` on `docs/examples/sample-project/` comes back empty.
