#!/usr/bin/env python3
"""Cut the failed steps out of an asciinema v2 `.cast`.

`report-cli.json` lists each step with the heading its output begins with
(`marker`) and whether it worked. A failed step's events run from the first
event holding its marker to the first event holding the next step's marker
(or the cast's end); they are dropped and every later time moves back by
the span. Stdlib-only.

Usage:
    trim_cast.py IN.cast OUT.cast REPORT.json
"""

import json
import sys


def first(events, marker, after=-1):
    for at, (ts, kind, data) in enumerate(events):
        if at > after and kind == "o" and marker in data:
            return at
    return None


def spans(events, steps):
    found = []
    for at, step in enumerate(steps):
        if step["ok"]:
            continue
        start = first(events, step["marker"])
        if start is None:
            continue
        end = len(events)
        for later in steps[at + 1 :]:
            stop = first(events, later["marker"], start)
            if stop is not None:
                end = stop
                break
        found.append((start, end))
    return found


def trim(events, steps):
    cut = spans(events, steps)
    kept, back = [], 0.0
    for at, (ts, kind, data) in enumerate(events):
        span = next((s for s in cut if s[0] <= at < s[1]), None)
        if span is not None:
            if at == span[0]:
                stop = events[span[1]][0] if span[1] < len(events) else events[-1][0]
                back += stop - ts
            continue
        kept.append([round(ts - back, 6), kind, data])
    return kept


def main(argv=None):
    source, target, report = (argv if argv is not None else sys.argv[1:])[:3]
    with open(source, encoding="utf-8") as handle:
        header = json.loads(handle.readline())
        events = [json.loads(line) for line in handle if line.strip()]
    with open(report, encoding="utf-8") as handle:
        steps = json.load(handle)["steps"]
    with open(target, "w", encoding="utf-8") as handle:
        handle.write(json.dumps(header) + "\n")
        for event in trim(events, steps):
            handle.write(json.dumps(event, ensure_ascii=False) + "\n")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
