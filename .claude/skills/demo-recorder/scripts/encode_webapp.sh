#!/usr/bin/env bash
# Encodes a webapp recording's frames, OUT/frames-SIZE/frames.txt, to
# OUT/webapp-SIZE.{master.mp4,mp4,webm,gif}.
#
#   bash encode_webapp.sh desktop|narrow OUT
set -euo pipefail

LAYOUT=${1:?desktop or narrow}
OUT=$(cd "${2:?the recordings folder}" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)
FRAMES="$OUT/frames-$LAYOUT"

ffmpeg -loglevel error -y -f concat -safe 0 -i "$FRAMES/frames.txt" \
  -vf "fps=25,scale=trunc(iw/2)*2:trunc(ih/2)*2,format=yuv420p" \
  -c:v libx264 -crf 18 -preset slow -movflags +faststart "$OUT/webapp-$LAYOUT.master.mp4"
bash "$HERE/encode.sh" "$OUT/webapp-$LAYOUT" "$FRAMES/frames.txt"
