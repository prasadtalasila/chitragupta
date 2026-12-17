#!/usr/bin/env python3
"""Write frames.txt for a webapp recording without its failed steps.

`frames.json` (written by the tour) holds every frame as {file, at, speed};
`report-<size>.json` holds each step's `first` and `last` frame index and
whether it worked. A frame lasts until the next kept one, and at most
`HOLD` seconds before a cut. Stdlib-only.

Usage:
    trim_frames.py FRAMES.json REPORT.json OUT_frames.txt
"""

import json
import sys

HOLD = 1.0


def kept(frames, steps):
    dropped = {
        at for step in steps if not step["ok"] for at in range(step["first"], step["last"])
    }
    return [at for at in range(len(frames)) if at not in dropped]


def lines(frames, keep):
    out = []
    for place, at in enumerate(keep):
        frame = frames[at]
        following = keep[place + 1] if place + 1 < len(keep) else None
        if following is None:
            span = 2.0
        elif following == at + 1:
            span = frames[following]["at"] - frame["at"]
        else:
            span = min(frames[at + 1]["at"] - frame["at"], HOLD)
        out.append(f"file '{frame['file']}'\nduration {max(0.001, span / frame['speed']):.3f}")
    if keep:
        out.append(f"file '{frames[keep[-1]]['file']}'")
    return out


def main(argv=None):
    frames_json, report, target = (argv if argv is not None else sys.argv[1:])[:3]
    with open(frames_json, encoding="utf-8") as handle:
        frames = json.load(handle)
    with open(report, encoding="utf-8") as handle:
        steps = json.load(handle)["steps"]
    with open(target, "w", encoding="utf-8") as handle:
        handle.write("\n".join(lines(frames, kept(frames, steps))) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
