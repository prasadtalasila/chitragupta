#!/usr/bin/env bash
# The demo's browser half: records webapp_tour.test.ts against a copy of
# the sample project, then encodes its frames (SKILL.md, "The webapp
# tour").
#
#   bash webapp_tour.sh desktop|narrow OUT
#
# Environment:
#   CHITRAGUPTA_PYTHON  interpreter the server runs (a venv with the
#                       enrich extra, e.g. .venv-full/bin/python)
#   CHROME_PATH         chrome-headless-shell (default: the e2e suite's
#                       pinned one under frontend/.cache/puppeteer)
#   TOUR_PACE           multiplies every pause (default: 1)
set -euo pipefail

LAYOUT=${1:?desktop or narrow}
OUT=$(mkdir -p "${2:?the recordings folder}" && cd "$2" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE" && git rev-parse --show-toplevel)
FRAMES="$OUT/frames-$LAYOUT"
NAME="webapp-$LAYOUT"

(cd "$REPO/frontend" && WEBAPP_TOUR=$LAYOUT TOUR_OUT=$OUT npx vitest run --config "$HERE/webapp_private_tour.config.mjs")

ffmpeg -loglevel error -y -f concat -safe 0 -i "$FRAMES/frames.txt" \
  -vf "fps=25,scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p" \
  -c:v libx264 -crf 18 -preset slow -movflags +faststart "$OUT/$NAME.master.mp4"
bash "$HERE/encode.sh" "$OUT/$NAME" "$FRAMES/frames.txt"
