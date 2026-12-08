#!/usr/bin/env bash
# Renders the retimed terminal tour, OUT/tour.final.cast, at both demo
# sizes: cli-desktop (agg at font size 28, padded to 1408x1296) and
# cli-narrow (font size 14, padded to 704x648), each as a master MP4,
# MP4, WebM, GIF and an SVG drawn at that size.
#
#   bash render_cli.sh OUT
set -euo pipefail

OUT=$(cd "${1:?the recordings folder}" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)
CAST="$OUT/tour.final.cast"
[[ -f $CAST ]] || { echo "no $CAST: record and retime first" >&2; exit 1; }
if grep -qF "$HOME" "$CAST"; then echo "$CAST shows $HOME" >&2; exit 1; fi

svg-term --in "$CAST" --out "$OUT/cli.svg" --window
for spec in desktop:28:1408:1296 narrow:14:704:648; do
  IFS=: read -r size font width height <<<"$spec"
  agg --quiet --font-size "$font" "$CAST" "$OUT/cli-$size.agg.gif"
  ffmpeg -loglevel error -y -i "$OUT/cli-$size.agg.gif" \
    -vf "fps=25,pad=$width:$height:(ow-iw)/2:(oh-ih)/2,format=yuv420p" \
    -c:v libx264 -crf 18 -preset slow -movflags +faststart "$OUT/cli-$size.master.mp4"
  bash "$HERE/encode.sh" "$OUT/cli-$size" "$OUT/cli-$size.agg.gif"
  rm "$OUT/cli-$size.agg.gif"
  sed -E "1s/<svg ([^>]*)width=\"([0-9.]+)\" height=\"([0-9.]+)\">/<svg \\1width=\"$width\" height=\"$height\" viewBox=\"0 0 \\2 \\3\">/" \
    "$OUT/cli.svg" >"$OUT/cli-$size.svg"
  printf '%s  %s bytes\n' "$OUT/cli-$size.svg" "$(stat -c %s "$OUT/cli-$size.svg")"
done
rm "$OUT/cli.svg"
