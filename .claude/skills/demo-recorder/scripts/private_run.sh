#!/usr/bin/env bash
# Records the private demo on a real project's drafts: discovery, the
# terminal tour, the webapp tour at both sizes, rendering and combining,
# and, with --only-working, the same recordings without the steps that
# failed. Everything goes under OUT (SKILL.md: content/demo-recordings/
# <yyyymmdd>/private).
#
#   bash private_run.sh OUT [--only-working]
#
# Environment: SRC (the real project, default /workspace), PY (the venv
# python with the enrich extra, default .venv-full/bin/python).
set -euo pipefail

OUT=$(mkdir -p "${1:?the private recordings folder}" && cd "$1" && pwd)
HERE=$(cd "$(dirname "$0")" && pwd)
REPO=$(cd "$HERE" && git rev-parse --show-toplevel)
export SRC=${SRC:-/workspace}
PY=${PY:-$REPO/.venv-full/bin/python}
export TERM=${TERM:-xterm-256color}

"$PY" "$HERE/discover.py" "$SRC" --py "$PY" --repo "$REPO" --out "$OUT/discovery.json"
rm -f "$OUT/tour.cast"
DISCOVERY="$OUT/discovery.json" REPORT="$OUT/report-cli.json" PY="$PY" \
  script -qec "asciinema rec --cols 80 --rows 32 --idle-time-limit 2 -c 'bash $HERE/private_tour.sh' $OUT/tour.cast" /dev/null >/dev/null
cp "$OUT/tour.cast" "$OUT/tour.final.cast"
bash "$HERE/render_cli.sh" "$OUT"
for size in desktop narrow; do
  TOUR_DISCOVERY="$OUT/discovery.json" TOUR_SRC="$SRC" CHITRAGUPTA_PYTHON="$PY" \
    bash "$HERE/webapp_private_tour.sh" "$size" "$OUT"
done
bash "$HERE/combine.sh" "$OUT"
[[ ${2:-} == --only-working ]] && bash "$HERE/only_working.sh" "$OUT"
rm -r "$OUT"/frames-* 2>/dev/null || true
