#!/usr/bin/env bash
# Encodes one recording's high-quality master, PREFIX.master.mp4, to the
# shareable PREFIX.mp4 and PREFIX.webm, and makes PREFIX.gif at the
# master's size from SOURCE files joined in order (default: the master).
# Pass lossless sources (agg's GIF, the webapp's frames.txt, other GIFs):
# a GIF made from an H.264 master carries its noise and is three times
# larger. Prints each file's length and size.
#
#   bash encode.sh PREFIX [SOURCE ...]
set -euo pipefail

PREFIX=${1:?the recording, e.g. OUT/cli-narrow}
MASTER="$PREFIX.master.mp4"
shift
[[ -f $MASTER ]] || { echo "no $MASTER" >&2; exit 1; }
[[ $# -gt 0 ]] || set -- "$MASTER"

ffmpeg -loglevel error -y -i "$MASTER" -c:v libx264 -crf 26 -preset slow -pix_fmt yuv420p -movflags +faststart "$PREFIX.mp4"
ffmpeg -loglevel error -y -i "$MASTER" -c:v libvpx-vp9 -b:v 0 -crf 40 -row-mt 1 "$PREFIX.webm"

IFS=x read -r W H < <(ffprobe -v error -select_streams v -show_entries stream=width,height -of csv=s=x:p=0 "$MASTER")
inputs=() graph="" i=0
for source in "$@"; do
  [[ $source == *.txt ]] && inputs+=(-f concat -safe 0)
  inputs+=(-i "$source")
  graph+="[$i:v]fps=8,scale='min($W,iw)':'min($H,ih)':force_original_aspect_ratio=decrease:flags=lanczos,pad=$W:$H:(ow-iw)/2:(oh-ih)/2,setsar=1[v$i];"
  i=$((i + 1))
done
for ((j = 0; j < i; j++)); do graph+="[v$j]"; done
graph+="concat=n=$i:v=1:a=0,split[a][b];[a]palettegen=max_colors=128:stats_mode=diff[p];[b][p]paletteuse=dither=none:diff_mode=rectangle"
ffmpeg -loglevel error -y "${inputs[@]}" -filter_complex "$graph" "$PREFIX.gif"

for file in "$PREFIX".{master.mp4,mp4,webm,gif}; do
  printf '%s  %ss  %s bytes\n' "$file" "$(ffprobe -v error -show_entries format=duration -of csv=p=0 "$file")" "$(stat -c %s "$file")"
done
