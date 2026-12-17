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
for f in "$SRC"/content/*.toml "$SRC"/content/topic*.json "$SRC"/content/docling_cache.json; do [[ -f $f ]] && cp "$f" content/; done
export PYTHONPATH="$REPO" CHITRAGUPTA_PROJECT=. XDG_STATE_HOME="$WORK/state"

get() { "$PY" -c 'import json,sys; v=json.load(open(sys.argv[1])); 
for k in sys.argv[2].split("."): v=(v or {}).get(k)
print(v or "")' "$DISCOVERY" "$1"; }
FOCUS=$(get focus) BOOK=$(get book)
CITEKEY=$(get citekey)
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
    out=$("$PY" -m "chitragupta.$layer" "$@" 2>&1 | sed -e "s#$REPO#.#g")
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
step versions 4 "the snapshots a draft can roll back to" 2 draft dossier versions "$FOCUS"
step check-evidence 5 "the kept evidence against the corpus" 2 draft dossier check-evidence "$FOCUS"
step spec-status 6 "the book: where each stop stands" 2 draft spec status "$BOOK" --pipeline
step spec-align 7 "does each chapter match the outline" 2 draft spec align "$BOOK"
step unit-status 8 "every chapter's state" 2 draft unit status "$BOOK"
step registry 9 "what the registries disagree on" 3 draft registry check "$BOOK"
LINES_MAX=14 step candidates 10 "the retrieval record: candidates" 1.5 review candidates "$FOCUS"
LINES_MAX=14 step sources 11 "the retrieval record: sources" 1.5 review sources "$FOCUS"
LINES_MAX=14 step retention 12 "the retrieval record: retention" 1.5 review retention "$FOCUS"
LINES_MAX=14 step union 13 "the retrieval record: union" 1.5 review union "$CTARGET"
LINES_MAX=14 step uncited-cards 14 "one card per uncited sentence" 2 review uncited-cards "$FOCUS"
LINES_MAX=24 step discover 15 "which papers each draft uses" 2.5 draft dossier discover
step activity 16 "what ran on the project, newest first" 2 review activity
step tokens 17 "what the agent sessions cost" 2 draft tokens show
LINES_MAX=16 step doctor 18 "is the install healthy" 3 doctor
step ledger 19 "the corpus ledger" 2 corpus ledger --status parsed
step topics 20 "the corpus topics" 2 corpus topics
step paper 21 "one source's record and where it is used" 2 draft paper "$CITEKEY"
step mark-revision 22 "snapshot the draft" 2 draft dossier mark-revision "$FOCUS" --label demo
step diff 23 "what changed since the snapshot" 2 draft diff "$FOCUS"
step style-notes 24 "the notes kept on one source" 1.5 draft style-notes show "$CITEKEY"
LINES_MAX=40 step carry 25 "carry a section into a book chapter, before any write" 4 draft carry "${CSRC:-}" "${CTARGET:-}" --section "${CSECTION:-}"
say "the real drafts were not touched: this ran on a copy"

"$PY" - "$STEPS" "$REPORT" <<'PYEOF'
import json, sys
steps = []
for line in open(sys.argv[1], encoding="utf-8"):
    id_, marker, ok, why = line.rstrip("\n").split("\t")
    steps.append({"id": id_, "marker": marker, "ok": ok == "1", "reason": why})
json.dump({"steps": steps}, open(sys.argv[2], "w", encoding="utf-8"), indent=2)
PYEOF
