#!/usr/bin/env bash
# A tour of the pipeline on a real project's own drafts, for private
# recordings (never published). Runs in a throwaway copy of the project's
# config, bibliography, ledger, drafts, dossiers and specs, so nothing in
# the real project changes. Same conventions as tour.sh.
#
# Environment:
#   SRC    the real project (default: /workspace)
#   PY     interpreter to run (default: python3)
#   PAUSE  multiplies every pause (default: 1; 0 for a quick dry run)
set -uo pipefail
export PS1='$ '

REPO=$(cd "$(dirname "$0")" && git rev-parse --show-toplevel)
SRC=${SRC:-/workspace}
PY=${PY:-python3}
WORK=$(mktemp -d)
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/project/papers" "$WORK/project/content"
cd "$WORK/project" || exit 1
cp "$SRC/config.toml" . && cp "$SRC/papers/bibliography.bib" papers/
cp -R "$SRC/content/drafts" "$SRC/content/dossiers" "$SRC/content/specs" content/
cp "$SRC/content/ledger.sqlite" content/
export PYTHONPATH="$REPO" CHITRAGUPTA_PROJECT=.

BOOK=content/drafts/books/digital-twins-for-software-engineers
SURVEY=content/drafts/book-chapters/state-estimator.md
CHAPTER=$BOOK/05-data-for-digital-twins.md

pause() { sleep "$(awk -v s="$1" -v k="${PAUSE:-1}" 'BEGIN { print s * k }')"; }
say() { printf '\n\033[1;36m# %s\033[0m\n' "$1"; pause 0.6; }
show() {
  local after=$1 layer=$2 shown="" arg
  shift 2
  for arg in "$@"; do
    if [[ $arg == *" "* ]]; then shown+=" \"$arg\""; else shown+=" $arg"; fi
  done
  printf '$ chitragupta %s%s\n' "$layer" "$shown"
  "$PY" -m "chitragupta.$layer" "$@" 2>&1 | head -${LINES_MAX:-22}
  pause "$after"
}

clear 2>/dev/null
say "chitragupta on a real project's drafts"
pause 1
say "1. is a draft grounded? the citation gate"
show 2 draft gate "$SURVEY"
say "2. which draft sentences cite nothing"
show 2 review uncited "$SURVEY"
say "3. the dossier of a draft: what it recorded"
show 2 draft dossier status "$SURVEY"
say "4. a book: its outline predates the solutions policy, so say none"
printf '$ sed -i "s/^- reader:/- solutions: none\\n- reader:/" %s/spec.md\n' "${BOOK/drafts/specs}"
sed -i 's/^- reader:/- solutions: none\n- reader:/' "${BOOK/drafts/specs}/spec.md"
pause 1.5
say "5. the book: where each stop stands"
show 2 draft spec status "$BOOK" --pipeline
say "6. does each chapter still match the outline"
show 2 draft spec align "$BOOK"
say "7. every chapter's state"
show 2 draft unit status "$BOOK"
say "8. what the registries disagree on, labels included"
show 3 draft registry check "$BOOK"
say "9. carry a section into a book chapter: the Book part, before any write"
SECTION=$("$PY" - "$SURVEY" <<'PYEOF'
import re, sys
heads = [m.group(1) for line in open(sys.argv[1], encoding="utf-8") if (m := re.match(r"^## (.+)$", line.rstrip()))]
print(heads[1])
PYEOF
)
LINES_MAX=40 show 4 draft carry "$SURVEY" "$CHAPTER" --section "$SECTION"
say "the real drafts were not touched: this ran on a copy"
