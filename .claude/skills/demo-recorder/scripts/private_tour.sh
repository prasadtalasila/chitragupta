#!/usr/bin/env bash
# A tour of the pipeline on a real project's own drafts, for private
# recordings (never published). What to show comes from discovery.json
# (discover.py), and every step is tried: a step that fails is printed as
# it failed and listed in the report, so trim_cast.py can cut it out.
# Runs in a throwaway copy of the project's config, bibliography, ledger,
# drafts, dossiers and specs; nothing in the real project changes.
#
# Environment:
#   SRC        the real project (default: /workspace)
#   DISCOVERY  discovery.json from discover.py (required)
#   REPORT     where to write the step report (default: ./report-cli.json)
#   PY         interpreter to run (default: python3)
#   PAUSE      multiplies every pause (default: 1; 0 for a quick dry run)
set -uo pipefail
export PS1='$ '

REPO=$(cd "$(dirname "$0")" && git rev-parse --show-toplevel)
SRC=${SRC:-/workspace}
PY=${PY:-python3}
DISCOVERY=$(realpath "${DISCOVERY:?discovery.json from discover.py}")
REPORT=$(realpath -m "${REPORT:-report-cli.json}")
WORK=$(mktemp -d)
STEPS="$WORK/steps.tsv"
trap 'rm -rf "$WORK"' EXIT
mkdir -p "$WORK/project/papers" "$WORK/project/content"
cd "$WORK/project" || exit 1
cp "$SRC/config.toml" . && cp "$SRC/papers/bibliography.bib" papers/
cp -R "$SRC/content/drafts" "$SRC/content/dossiers" "$SRC/content/specs" content/
cp "$SRC/content/ledger.sqlite" content/
export PYTHONPATH="$REPO" CHITRAGUPTA_PROJECT=.

get() { "$PY" -c 'import json,sys; v=json.load(open(sys.argv[1])); 
for k in sys.argv[2].split("."): v=(v or {}).get(k)
print(v or "")' "$DISCOVERY" "$1"; }
FOCUS=$(get focus) BOOK=$(get book)
CSRC=$(get carry.source) CSECTION=$(get carry.section) CTARGET=$(get carry.target)

pause() { sleep "$(awk -v s="$1" -v k="${PAUSE:-1}" 'BEGIN { print s * k }')"; }
say() { printf '\n\033[1;36m# %s\033[0m\n' "$1"; pause 0.6; }
FAILED='Traceback|^\[error\]|^FAIL|does not parse|^usage:|^Usage:'

# step ID N TITLE AFTER LAYER ARGS...: heading, the command as typed, its
# first lines, and one line in the step list; an empty argument means the
# discovery found nothing to run, which is itself the failure.
step() {
  local id=$1 n=$2 title=$3 after=$4 layer=$5 shown="" arg out code=0 why="" ok=1
  shift 5
  say "$n. $title"
  for arg in "$@"; do
    shown+=" $arg"
    [[ -z $arg ]] && code=1
  done
  printf '$ chitragupta %s%s\n' "$layer" "$shown"
  if ((code != 0)); then
    out="nothing in the drafts supports this step"
  else
    out=$("$PY" -m "chitragupta.$layer" "$@" 2>&1)
    code=$?
  fi
  printf '%s\n' "$out" | head -"${LINES_MAX:-22}"
  if ((code != 0)) || grep -Eq "$FAILED" <<<"$out"; then
    ok=0
    why=$(grep -Em1 "$FAILED" <<<"$out" | cut -c1-160)
    why=${why:-$(head -1 <<<"$out" | cut -c1-160)}
  fi
  printf '%s\t%s\t%s\t%s\n' "$id" "# $n. $title" "$ok" "$why" >>"$STEPS"
  pause "$after"
}

clear 2>/dev/null
say "chitragupta on a real project's drafts"
pause 1
step gate 1 "is a draft grounded? the citation gate" 2 draft gate "$FOCUS"
step uncited 2 "which sentences cite nothing" 2 review uncited "$FOCUS"
step dossier 3 "what the draft's dossier recorded" 2 draft dossier status "$FOCUS"
step spec-status 4 "the book: where each stop stands" 2 draft spec status "$BOOK" --pipeline
step spec-align 5 "does each chapter match the outline" 2 draft spec align "$BOOK"
step unit-status 6 "every chapter's state" 2 draft unit status "$BOOK"
step registry 7 "what the registries disagree on" 3 draft registry check "$BOOK"
LINES_MAX=40 step carry 8 "carry a section into a book chapter, before any write" 4 draft carry "${CSRC:-}" "${CTARGET:-}" --section "${CSECTION:-}"
say "the real drafts were not touched: this ran on a copy"

"$PY" - "$STEPS" "$REPORT" <<'PYEOF'
import json, sys
steps = []
for line in open(sys.argv[1], encoding="utf-8"):
    id_, marker, ok, why = line.rstrip("\n").split("\t")
    steps.append({"id": id_, "marker": marker, "ok": ok == "1", "reason": why})
json.dump({"steps": steps}, open(sys.argv[2], "w", encoding="utf-8"), indent=2)
PYEOF
