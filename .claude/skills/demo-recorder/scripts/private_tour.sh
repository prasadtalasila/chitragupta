#!/usr/bin/env bash
# A tour of the pipeline on a real project's own drafts, for private
# recordings (never published). What to show comes from discovery.json
# (discover.py), and every step is tried: a step that fails is printed as
# it failed and listed in the report, so trim_cast.py can cut it out.
# Runs in a throwaway copy of the project's config, bibliography, ledger,
# drafts, dossiers, specs and style files; nothing in the real project changes.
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
cp "$SRC/config.toml" . && sed -i 's#^path = ".*bibliography.bib"#path = "papers/bibliography.bib"#' config.toml && cp "$SRC/papers/bibliography.bib" papers/
cp -R "$SRC/content/drafts" "$SRC/content/dossiers" "$SRC/content/specs" content/
cp "$SRC/content/ledger.sqlite" content/
for f in "$SRC"/content/*.toml "$SRC"/content/topic*.json "$SRC"/content/docling_cache.json; do [[ -f $f ]] && cp "$f" content/; done
[[ -d $SRC/content/style ]] && cp -R "$SRC/content/style" content/
export PYTHONPATH="$REPO" CHITRAGUPTA_PROJECT=. XDG_STATE_HOME="$WORK/state"

get() { "$PY" -c 'import json,sys; v=json.load(open(sys.argv[1])); 
for k in sys.argv[2].split("."): v=(v or {}).get(k)
print(v or "")' "$DISCOVERY" "$1"; }
FOCUS=$(get focus) BOOK=$(get book)
CITEKEY=$(get citekey) FIGURE=$(get figure)
NAME=${FOCUS#content/drafts/}; NAME=${NAME%.*}
CSRC=$(get carry.source) CSECTION=$(get carry.section) CTARGET=$(get carry.target)
UNIT=$(basename "${CTARGET:-}" .md)

pause() { sleep "$(awk -v s="$1" -v k="${PAUSE:-1}" 'BEGIN { print s * k }')"; }
say() { printf '\n\033[1;36m# %s\033[0m\n' "$1"; pause 0.6; }
FAILED='Traceback|^\[error\]|^FAIL|does not parse|^usage:|^Usage:'

# step ID N TITLE AFTER LAYER ARGS...: heading, the command as typed, its
# first lines, and one line in the step list; an empty argument means the
# discovery found nothing to run, which is itself the failure.
step() {
  local id=$1 n=$2 title=$3 after=$4 layer=$5 shown="" arg out module code=0 why="" ok=1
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
    module=chitragupta.$layer
    [[ $layer == chitragupta ]] && module=chitragupta
    out=$(timeout "${STEP_TIMEOUT:-120}" "$PY" -m "$module" "$@" 2>&1 </dev/null | sed -e "s#$REPO#.#g" -e "s#$HOME#~#g")
    code=$?
    [[ $code == "${OK_CODE:-}" ]] && code=0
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
LINES_MAX=14 step authorship 12 "who wrote the draft" 1.5 review authorship "$FOCUS"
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
# Everything below also runs, so that every command is recorded whether it
# works on these drafts or not; the ones that write do so in the copy.
ARCHIVE=$(ls drafts-*.tar.gz 2>/dev/null | head -1)
LINES_MAX=14 step sync 26 "sync the corpus from the bibliography" 2 corpus sync
STEP_TIMEOUT=240 LINES_MAX=14 step enrich 27 "the enrichment layer" 2 enrich --stages embed
LINES_MAX=14 step corpus-discover 28 "which topics claim one paper" 2 corpus discover --paper "$CITEKEY"
LINES_MAX=14 step dossier-list 29 "every draft's dossier" 2 draft dossier list
LINES_MAX=14 step sections 30 "the draft's own structure" 2 draft dossier sections "$FOCUS"
LINES_MAX=10 step acronyms 31 "acronyms to define" 1.5 draft dossier acronyms-suggest "$FOCUS"
LINES_MAX=10 step renames 32 "recorded renames" 1.5 draft dossier apply-renames "$FOCUS"
LINES_MAX=10 step brief 33 "the kept evidence for one source" 1.5 draft dossier brief "$FOCUS" "$CITEKEY"
LINES_MAX=10 step outline 34 "the draft's outline" 1.5 draft dossier outline "$FOCUS"
LINES_MAX=8 step skeleton 35 "an outline from the headings" 1.5 draft dossier skeleton "$FOCUS"
step stamp 36 "stamp the corpus the draft was checked against" 1.5 draft dossier stamp "$FOCUS"
step snapshot 37 "keep a version" 1.5 draft dossier snapshot "$FOCUS" --label demo
LINES_MAX=8 step rollback 38 "return to a version, dry run" 1.5 draft dossier rollback "$FOCUS" 001
LINES_MAX=8 step prune 39 "trim recorded-but-uncited evidence" 1.5 draft dossier prune "$FOCUS"
LINES_MAX=6 step export 40 "a dossier as one archive" 1.5 draft dossier export "$NAME"
ARCHIVE=$(ls drafts-*.tar.gz 2>/dev/null | head -1)
LINES_MAX=8 step restore 41 "read an archive back, dry run" 1.5 draft dossier restore "$ARCHIVE"
step language 42 "set the draft's language" 1.5 draft dossier set-language "$FOCUS" en-GB
LINES_MAX=10 step dossier-style 43 "a style profile from sources" 1.5 draft dossier style "$FOCUS" --from "$CITEKEY"
printf '# A new draft\n' >content/drafts/demo-private.md
LINES_MAX=8 step dossier-init 44 "a new draft's dossier" 1.5 draft dossier init content/drafts/demo-private.md --genre survey
LINES_MAX=10 step pick 45 "the paragraphs picked into an outline" 1.5 draft dossier pick "$FOCUS"
LINES_MAX=10 step evidence 46 "the kept evidence" 1.5 draft evidence "$FOCUS"
LINES_MAX=10 step figures 47 "one source's figures" 1.5 draft figures "$CITEKEY"
LINES_MAX=10 step references 48 "the reference list" 1.5 draft references "$FOCUS" --heading References
LINES_MAX=8 step render 49 "a numbered Markdown copy" 1.5 draft render "$FOCUS" --format md
LINES_MAX=10 step retrieve-evidence 50 "evidence for a query" 1.5 draft retrieve evidence "digital twin" --citekey "$CITEKEY"
LINES_MAX=10 step retrieve-search 51 "search the corpus" 1.5 draft retrieve search "digital twin" --k 5
LINES_MAX=10 step style 52 "dialect and prose-style findings" 1.5 draft style "$FOCUS"
STYLE_ID=$("$PY" -m chitragupta.draft style "$FOCUS" 2>/dev/null | grep -oE 'f[0-9a-f]{6}\.[0-9a-f]+' | head -1)
LINES_MAX=8 step style-fix 53 "one finding's one-step fix" 1.5 draft style fix "$FOCUS" "$STYLE_ID"
LINES_MAX=8 step style-dismiss 54 "dismiss a finding" 1.5 draft style dismiss "$FOCUS" "$STYLE_ID" --reason demo
LINES_MAX=8 step style-restore 55 "restore a dismissed finding" 1.5 draft style restore "$FOCUS" "$STYLE_ID"
LINES_MAX=8 step tldr-show 56 "a source's one-liner" 1.5 draft tldr show "$CITEKEY"
LINES_MAX=8 step tldr-write 57 "write a source's one-liner" 1.5 draft tldr write "$CITEKEY"
LINES_MAX=8 step style-notes-write 58 "write notes on one source" 1.5 draft style-notes write "$CITEKEY"
LINES_MAX=8 step tokens-mark 59 "record an agent session's tokens" 1.5 draft tokens mark "$FOCUS"
LINES_MAX=10 step agenda 60 "every advisory aid, one worklist" 2 review agenda "$FOCUS"
LINES_MAX=10 step coverage 61 "coverage against a query" 1.5 review coverage "$FOCUS" --query "digital twin"
LINES_MAX=8 step review-figure 62 "the figures a draft embeds" 1.5 review figure "$FOCUS"
LINES_MAX=10 step provenance 63 "where each citekey's claims trace to" 1.5 review provenance "$FOCUS"
STEP_TIMEOUT=240 LINES_MAX=10 step support 64 "semantic support scoring" 1.5 review support "$FOCUS"
LINES_MAX=10 step synthesis 65 "claims resting on one source" 1.5 review synthesis "$FOCUS" --unit section
LINES_MAX=10 step quotation 66 "do the quotes appear in the source" 1.5 review quotation "$FOCUS"
STEP_TIMEOUT=240 LINES_MAX=10 step verbatim-scan 67 "near-duplicate phrasing against the corpus" 1.5 review verbatim scan "$FOCUS"
LINES_MAX=10 step verbatim-overlap 68 "the same check against one source" 1.5 review verbatim overlap "$FOCUS" "$CITEKEY"
LINES_MAX=8 step verbatim-locate 69 "find a phrase in a source" 1.5 review verbatim locate "$CITEKEY" "digital twin"
LINES_MAX=8 step verbatim-recheck 70 "recheck a scan" 1.5 review verbatim recheck "$FOCUS" --baseline content/review/baseline.json
LINES_MAX=10 step digest 71 "a verbatim study digest" 1.5 review digest "$FOCUS"
LINES_MAX=10 step spec-show 72 "the book's outline" 1.5 draft spec show "$BOOK"
LINES_MAX=8 step spec-seed 73 "seed chapter dossiers, dry run" 1.5 draft spec seed "$BOOK" --genre textbook-chapter --dry-run
LINES_MAX=8 step spec-init 74 "a new book's outline" 1.5 draft spec init content/drafts/demo-private-book
LINES_MAX=8 step unit-contract 75 "one unit's contract" 1.5 draft unit contract "$BOOK" "$UNIT"
LINES_MAX=10 step registry-excerpt 76 "what one unit may rely on" 1.5 draft registry excerpt "$BOOK" "$UNIT"
LINES_MAX=8 step registry-build 77 "write the registries" 1.5 draft registry build "$BOOK"
LINES_MAX=8 step registry-index 78 "the book's index" 1.5 draft registry index "$BOOK" --idx "$WORK/book.idx"
LINES_MAX=8 step spec-sign 79 "sign the outline (in the copy)" 1.5 draft spec sign "$BOOK" --by "demo copy"
LINES_MAX=8 step unit-accept 80 "accept a unit (in the copy)" 1.5 draft unit accept "$BOOK" "$UNIT"
LINES_MAX=10 step figure-new 81 "a new figure from a scaffold" 2 figure new content/drafts/demo-figures/figures demo-loop --layout pipeline
LINES_MAX=10 step figure-check 82 "check a figure" 2 figure check "$FIGURE"
LINES_MAX=10 step figure-look 83 "render a figure to an image" 2 figure look "$FIGURE"
LINES_MAX=10 step figure-sync 84 "sync a figure's twin" 2 figure sync "$FIGURE"
LINES_MAX=8 step init 85 "scaffold a project" 1.5 init "$WORK/new-project"
HOME="$WORK/home" LINES_MAX=8 step install 86 "install stages a pip install cannot do" 1.5 install python-deps
OK_CODE=124 STEP_TIMEOUT=6 LINES_MAX=6 step webapp 87 "start the webapp" 2 chitragupta webapp --no-browser --agent claude
LINES_MAX=8 step spec-write 88 "replace the outline's text (in the copy)" 1.5 draft spec write "$BOOK"
LINES_MAX=10 step unit-accept-many 89 "accept several units at once (in the copy)" 1.5 draft unit accept-many "$BOOK" "$UNIT"
LINES_MAX=10 step book-assemble 90 "assemble the book (in the copy)" 2 draft book assemble "$BOOK" --no-pdf
LINES_MAX=10 step book-status 91 "what the last assembly built" 1.5 draft book status "$BOOK"
LINES_MAX=14 step citations 92 "the papers the corpus cites and is cited by" 2 corpus citations

say "the real drafts were not touched: this ran on a copy"

"$PY" - "$STEPS" "$REPORT" <<'PYEOF'
import json, sys
steps = []
for line in open(sys.argv[1], encoding="utf-8"):
    id_, marker, ok, why = line.rstrip("\n").split("\t")
    steps.append({"id": id_, "marker": marker, "ok": ok == "1", "reason": why})
json.dump({"steps": steps}, open(sys.argv[2], "w", encoding="utf-8"), indent=2)
PYEOF
