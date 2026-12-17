#!/usr/bin/env bash
# From a recorded OUT (tour.final.cast, frames-SIZE/frames.json and the
# step reports), makes OUT/only-working/: the same recordings with every
# step that failed cut out (trim_cast.py, trim_frames.py), rendered,
# encoded and combined as usual.
#
#   bash only_working.sh OUT
set -euo pipefail

OUT=$(cd "${1:?the recordings folder}" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)
OK="$OUT/only-working"
rm -rf "$OK" && mkdir -p "$OK"

python3 "$HERE/trim_cast.py" "$OUT/tour.final.cast" "$OK/tour.final.cast" "$OUT/report-cli.json"
bash "$HERE/render_cli.sh" "$OK"
for size in desktop narrow; do
  mkdir -p "$OK/frames-$size"
  python3 "$HERE/trim_frames.py" "$OUT/frames-$size/frames.json" "$OUT/report-$size.json" "$OK/frames-$size/frames.txt"
  bash "$HERE/encode_webapp.sh" "$size" "$OK"
done
bash "$HERE/combine.sh" "$OK"
rm -r "$OK"/frames-*
