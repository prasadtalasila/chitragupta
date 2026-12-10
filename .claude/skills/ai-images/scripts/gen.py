#!/usr/bin/env python3
"""Send one prompt, and any reference images, to a diffusers model and save a PNG.

Run it with the project's `.venv-full`, which has the `images` extra:

    .venv-full/bin/python .claude/skills/ai-images/scripts/gen.py "a lighthouse at dusk" --out lighthouse.png

Each `--ref PATH` is a reference image the model conditions on (FLUX.2
klein takes several); feed an output back as a `--ref` to refine it. The
PNG's `generation-settings` text field holds the settings that repeat it
exactly, and `--from PNG` reads them back: flags given beside it win.

The model is `--model`, else $AI_IMAGES_MODEL, else FLUX.2 klein 4B
(Apache-2.0, ungated). A gated model such as black-forest-labs/FLUX.2-dev
needs HF_TOKEN in the environment and its licence accepted on the Hub.
"""

import argparse
import hashlib
import json
import os
import random
import sys
from pathlib import Path

DEFAULT_MODEL = "black-forest-labs/FLUX.2-klein-4B"
SETTINGS_KEY = "generation-settings"
SAMPLER_KEYS = ("num_inference_steps", "guidance_scale")


def parse_args(argv):
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("prompt", nargs="?")
    parser.add_argument("--from", dest="source", type=Path, help="a PNG this script wrote")
    parser.add_argument("--model")
    parser.add_argument("--out", default="ai-image.png", type=Path)
    parser.add_argument("--seed", type=int, help="random, and printed, when omitted")
    parser.add_argument("--steps", type=int, help="the model's own default when omitted")
    parser.add_argument("--width", type=int)
    parser.add_argument("--height", type=int)
    parser.add_argument(
        "--ref", type=Path, action="append", default=[], help="a reference image; repeatable"
    )
    return parser.parse_args(argv)


def pick_device(torch):
    """CUDA, else Metal; a CPU run of a 4B model is hours, so refuse it."""
    if torch.cuda.is_available():
        return "cuda"
    if torch.backends.mps.is_available():
        return "mps"
    sys.exit("ai-images: no CUDA or Metal device, and a CPU run would take hours")


def sampler_settings(model):
    """The step count and guidance a step-distilled klein is built for.

    The `base` klein checkpoints are not distilled and keep the
    pipeline's own defaults.
    """
    name = model.lower()
    if "klein" in name and "base" not in name:
        return {"num_inference_steps": 4, "guidance_scale": 1.0}
    return {}


def read_record(image_module, path):
    if not path.is_file():
        sys.exit(f"ai-images: no such PNG: {path}")
    text = getattr(image_module.open(path), "text", {}).get(SETTINGS_KEY)
    if text is None:
        sys.exit(f"ai-images: {path} records no generation settings")
    return json.loads(text)


def resolve(args, record):
    """Flags win over the --from record, which wins over the environment and the defaults."""
    prompt = args.prompt if args.prompt is not None else record.get("prompt")
    if prompt is None:
        sys.exit("ai-images: give a prompt, or --from a PNG that records one")
    model = args.model or record.get("model") or os.environ.get("AI_IMAGES_MODEL", DEFAULT_MODEL)
    if record.get("model") == model:
        sampler = {key: record[key] for key in SAMPLER_KEYS if key in record}
    else:
        sampler = sampler_settings(model)
    if args.steps:
        sampler["num_inference_steps"] = args.steps
    if args.ref:
        refs = [(ref, None) for ref in args.ref]
    else:
        refs = [(Path(ref["path"]), ref["sha256"]) for ref in record.get("refs", [])]
    return {
        "prompt": prompt,
        "model": model,
        "seed": args.seed if args.seed is not None else record.get("seed"),
        "width": args.width or record.get("width", 1024),
        "height": args.height or record.get("height", 1024),
        "sampler": sampler,
        "refs": refs,
    }


def describe_refs(refs):
    missing = [str(ref) for ref, _ in refs if not ref.is_file()]
    if missing:
        sys.exit(f"ai-images: no such reference image: {', '.join(missing)}")
    described = []
    for ref, expected in refs:
        digest = hashlib.sha256(ref.read_bytes()).hexdigest()
        if expected is not None and digest != expected:
            sys.exit(f"ai-images: reference {ref} has changed since the recorded run")
        described.append({"path": str(ref.resolve()), "sha256": digest})
    return described


def load_ref(image_module, path):
    """Flattened onto white: dropping an alpha channel would turn clear pixels black."""
    rgba = image_module.open(path).convert("RGBA")
    background = image_module.new("RGBA", rgba.size, "white")
    return image_module.alpha_composite(background, rgba).convert("RGB")


def warn_on_versions(record, versions):
    for name, now in versions.items():
        then = record.get(name, now)
        if then != now:
            print(
                f"ai-images: recorded with {name} {then}, now {now}; the image may differ",
                file=sys.stderr,
            )


def main(argv=None):
    args = parse_args(argv)
    from PIL import Image  # pylint: disable=import-outside-toplevel

    record = read_record(Image, args.source) if args.source else {}
    job = resolve(args, record)
    refs = describe_refs(job["refs"])
    # Imported late so `--help` and an argument error do not wait on torch.
    import diffusers  # pylint: disable=import-outside-toplevel
    import torch  # pylint: disable=import-outside-toplevel
    from PIL.PngImagePlugin import PngInfo  # pylint: disable=import-outside-toplevel

    warn_on_versions(record, {"diffusers": diffusers.__version__, "torch": torch.__version__})
    device = pick_device(torch)
    seed = job["seed"] if job["seed"] is not None else random.SystemRandom().randrange(2**32)
    call = dict(job["sampler"])
    if refs:
        call["image"] = [load_ref(Image, path) for path, _ in job["refs"]]
    pipe = diffusers.DiffusionPipeline.from_pretrained(job["model"], torch_dtype=torch.bfloat16)
    image = pipe.to(device)(
        prompt=job["prompt"],
        width=job["width"],
        height=job["height"],
        generator=torch.Generator(device).manual_seed(seed),
        **call,
    ).images[0]
    record = {
        "prompt": job["prompt"],
        "model": job["model"],
        "seed": seed,
        "width": job["width"],
        "height": job["height"],
        **job["sampler"],
        "refs": refs,
        "diffusers": diffusers.__version__,
        "torch": torch.__version__,
    }
    info = PngInfo()
    info.add_text(SETTINGS_KEY, json.dumps(record))
    args.out.parent.mkdir(parents=True, exist_ok=True)
    image.save(args.out, pnginfo=info)
    print(f"saved {args.out.resolve()} (model {job['model']}, seed {seed})", flush=True)


if __name__ == "__main__":
    main()
