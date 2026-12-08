#!/usr/bin/env bash
# Joins each size's webapp recording and terminal recording, webapp
# first, into OUT/demo-desktop and OUT/demo-narrow (master MP4, MP4,
# WebM, GIF), then writes OUT/README.txt listing every file with its
# length and size.
#
#   bash combine.sh OUT
set -euo pipefail

OUT=$(cd "${1:?the recordings folder}" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)

for spec in desktop:1408:1296 narrow:704:648; do
  IFS=: read -r size width height <<<"$spec"
  fit="scale=$width:$height:force_original_aspect_ratio=decrease:flags=lanczos,pad=$width:$height:(ow-iw)/2:(oh-ih)/2,setsar=1,fps=25,format=yuv420p"
  ffmpeg -loglevel error -y -i "$OUT/webapp-$size.master.mp4" -i "$OUT/cli-$size.master.mp4" \
    -filter_complex "[0:v]${fit}[w];[1:v]${fit}[c];[w][c]concat=n=2:v=1:a=0[v]" -map "[v]" \
    -c:v libx264 -crf 18 -preset slow -movflags +faststart "$OUT/demo-$size.master.mp4"
  bash "$HERE/encode.sh" "$OUT/demo-$size" "$OUT/webapp-$size.gif" "$OUT/cli-$size.gif"
done

{
  echo "chitragupta demo recordings: the webapp tour, then the terminal tour."
  echo "*.master.mp4 is the high-quality master (x264 crf 18) each other format comes from."
  echo "SVG exists only for the terminal recordings: it is drawn from the cast as text."
  echo
  for file in "$OUT"/*; do
    name=$(basename "$file")
    [[ $name == README.txt || -d $file ]] && continue
    case $name in
      *.mp4 | *.webm | *.gif) length=$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$file") ;;
      *.cast) length=$(tail -n 1 "$file" | sed -E 's/^\[([0-9.]+),.*/\1/') ;;
      *) length="" ;;
    esac
    printf '%-28s %10s  %12s bytes\n' "$name" "${length:+${length%%.*}s}" "$(stat -c %s "$file")"
  done
} >"$OUT/README.txt"
cat "$OUT/README.txt"
