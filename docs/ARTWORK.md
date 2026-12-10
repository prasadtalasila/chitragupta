# 🎨 Artwork: covers and illustrations from a prompt or a reference image

Status: **how-to.**

**Written for** an author who wants a picture that is not a figure: a
book cover, title artwork, or an illustration for a slide. **Assumed:**
a project with `.venv-full` and an NVIDIA GPU with about 18 GB free, or
Apple silicon. **Not covered here:** a diagram inside a draft, which is
a TikZ figure drawn by the `figure-drawer` skill
([FIGURE-DRAWER.md](FIGURE-DRAWER.md)), or a figure you sketched by hand
([MANUAL-FIGURE.md](MANUAL-FIGURE.md)).

## 🧭 Table of contents

- [What it is, and what it is not](#-what-it-is-and-what-it-is-not)
- [Making a first picture](#-making-a-first-picture)
- [Repeating a picture exactly](#-repeating-a-picture-exactly)
- [Starting from reference images](#-starting-from-reference-images)
- [Refining a picture in rounds](#-refining-a-picture-in-rounds)
- [A worked example: a book cover](#-a-worked-example-a-book-cover)
- [What it never does](#-what-it-never-does)
- [When something goes wrong](#-when-something-goes-wrong)

## ⚖ What it is, and what it is not

The `ai-images` skill makes one PNG on your own GPU with FLUX.2 klein 4B,
an Apache-2.0 model that needs no token. Ask your agent for a cover, an
illustration or title artwork, and the skill runs its script for you.
The commands below are what it runs, so you can also run them yourself.

A generated picture is decoration. It is never evidence for a claim,
it carries no citekey, and no gate checks it. Keep it out of
`content/` and `papers/` unless you mean to commit it.

## 🖼 Making a first picture

```bash
.venv-full/bin/python .claude/skills/ai-images/scripts/gen.py \
  "a lighthouse at dusk" --out ~/art/lighthouse.png
```

The last line names the file, the model and the seed:

```text
saved /home/you/art/lighthouse.png (model black-forest-labs/FLUX.2-klein-4B, seed 2207391584)
```

Without `--seed N` the seed is random. Below, `gen.py` is short for
`.venv-full/bin/python .claude/skills/ai-images/scripts/gen.py`.

`--width` and `--height` set the size (1024 by default). For an A4
page, 1648 by 2336 is about 200 dpi. The first run downloads about
15 GB of weights into the Hugging Face cache. After that, a picture
takes about 10 to 20 seconds on one A40, model load included.

## 🔁 Repeating a picture exactly

Every PNG the script writes records how it was made, in a text field
named `generation-settings`: the prompt byte for byte, the model, the
seed, the size, the sampler settings, every reference image with its
SHA-256, and the diffusers and torch versions. To make it again:

```bash
gen.py --from ~/art/lighthouse.png --out ~/art/lighthouse-again.png
```

On the same model and library versions, the result is identical pixel
for pixel, on another GPU of the same kind and weeks later. Two things
break that:

- **A changed prompt, even in its whitespace.** Rejoining one wrapped
  line of a prompt gives a different picture. `--from` reads the prompt
  back exactly, so let it, rather than retyping a prompt from notes.
- **Other library versions.** The script warns when diffusers or torch
  differs from the recorded run. The picture may then differ slightly.

To read the record without running anything:

```bash
.venv-full/bin/python -c "from PIL import Image; print(Image.open('lighthouse.png').text['generation-settings'])"
```

## 🧷 Starting from reference images

`--ref <image>` gives the model a picture to keep a subject, a style or
a layout from. It repeats, for several references:

```bash
gen.py "the same lighthouse at night under a starry sky" \
  --ref ~/art/lighthouse.png --out ~/art/lighthouse-night.png
```

This is reference conditioning: the model looks at the references
while it draws, so it is not limited to small changes to one picture.
Some things to know:

- **References outweigh the prompt.** With four references, two of them
  a night scene, a prompt asking for winter snow reached only the rocks.
  Use one or two references when the prompt has to win.
- **Transparency is flattened onto white**, so a PNG with a clear
  background reads as a white one.
- **Memory hardly grows**: 17.3 GiB with one reference, 17.5 GiB with
  four, on an A40. Time does: about 18 seconds with one, 37 with four.

## 🪜 Refining a picture in rounds

`--from` and a flag together repeat a run with that one thing changed.
That is how a picture is refined:

1. Make a first picture, or pick one you like.
2. Copy the prompt round 1 records and edit only what should change.
   The prompt you give replaces the recorded one, so a prompt holding
   only the change loses the rest.
3. Run it with the picture itself as a reference, keeping the seed,
   size and model:

   ```bash
   gen.py "<the whole edited prompt>" --from round1.png --ref round1.png --out round2.png
   ```

   Leave `--ref` out only when you want a new layout or a fresh look.
   Without it, even a one-sentence edit redraws the whole picture: on the
   cover below, the edit without a reference turned two panels into a
   grid of four plants.
4. Repeat from the round you like best. Each round's PNG records its own
   settings, so any round can be made again later.

If a reference file changes after a run, `--from` stops rather than
make a picture that silently differs. A `--ref` given beside `--from`
replaces the recorded references.

## 🌱 A worked example: a book cover

A cover with a photographed basil plant on the left and the same plant
as a green wireframe on the right was made with a 10-line prompt, seed
3572145247, at 1648 by 2336. The prompt was kept in a `prompt.md`
beside the picture.

1. **Repeat it.** The prompt taken verbatim from `prompt.md` with the
   same seed and size made the cover again, identical pixel for pixel,
   nine days later. The same prompt with one wrapped line rejoined made
   a different cover.
2. **Change it.** A sentence was added to the prompt asking for two
   curved arrows that close a loop between the physical plant and its
   virtual twin, and the cover was passed as a reference:

   ```bash
   gen.py "$(cat cycle.txt)" --from cover.png --ref cover.png --out round2.png
   ```

   The plant, pot, wireframe and layout came through unchanged, and
   arrows appeared. Both arrows pointed from the photograph to the
   wireframe, though, so the loop was not closed: that wants another
   round with clearer wording.
3. **Repeat the change.** `gen.py --from round2.png` made round 2 again,
   identical pixel for pixel.

## 🚫 What it never does

- It never writes into a draft or cites anything.
- It never runs on a CPU: with no CUDA or Metal device it stops, since
  one picture would take hours.
- It never accepts a model licence or stores a token for you. A gated
  model such as FLUX.2 [dev] needs `HF_TOKEN` and your own acceptance of
  its licence on the Hugging Face Hub.

## 🩹 When something goes wrong

| You see | Cause | Fix |
| --- | --- | --- |
| `No module named 'diffusers'` | the `images` extra is not installed | `VIRTUAL_ENV="$PWD/.venv-full" uv sync --active --inexact --locked --extra images` in a git checkout, or `.venv-full/bin/python -m pip install 'chitragupta-cli[images]'` in a project made by `chitragupta init` |
| `no CUDA or Metal device` | no usable GPU | run it on a machine with one |
| `records no generation settings` | `--from` was given a PNG this script did not write, or one made before it recorded settings | rerun from the prompt, seed and size you noted, with `--out` |
| `reference ... has changed since the recorded run` | a reference file was edited | restore it, or give `--ref` to use the new one on purpose |
| `recorded with diffusers ..., now ...` | the libraries were upgraded | expect small differences, or install the recorded versions |
| out of memory | another job holds the GPU | free it, or pick a free card with `CUDA_VISIBLE_DEVICES` |
| `401` or `gated repo` | the model needs a token and an accepted licence | accept it on the Hub and set `HF_TOKEN`, or keep the default model |
