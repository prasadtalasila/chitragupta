#!/usr/bin/env bash
# Retakes every picture a docs-*.test.ts takes, then says which ones really changed.
#   retake.sh [part of a test's name, such as "guides"]
set -euo pipefail

here="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
root="$(cd "$here/../../../.." && pwd)"
only="${1:-}"
python="${CHITRAGUPTA_PYTHON:-$root/.venv-full/bin/python}"

fail() { echo "retake: $1" >&2; exit 1; }

[ -x "$python" ] || fail "no Python at $python; set CHITRAGUPTA_PYTHON to the venv's, as a full path"
"$python" -c 'import PIL' 2>/dev/null || fail "$python has no Pillow, which the comparison needs"
command -v pngquant >/dev/null || fail "pngquant is not installed; uncompressed pictures would pass the Help bundle's cap"
[ -f "$root/config.toml" ] || fail "no config.toml; run: cp config.toml.example config.toml"
[ -d "$root/frontend/node_modules" ] || fail "run npm ci in frontend/ first"
[ -z "$(git -C "$root" status --porcelain -- docs/images)" ] || fail "docs/images has uncommitted changes; commit or undo them first"

"$python" "$here/shots.py" list >/dev/null
cd "$root/frontend"
npm run build
npm run e2e:browser
E2E_DOCS_SHOTS=1 CHITRAGUPTA_PYTHON="$python" npx vitest run --config vitest.e2e.config.ts "e2e/docs-$only"
"$python" "$here/shots.py" compare --restore
