# 🪙 Tokens

Status: **reasoning document.**

**Written for** someone deciding where to spend engineering effort on
cost, or reviewing a proposal that claims a saving. **Assumed:**
[ARCHITECTURE.md](ARCHITECTURE.md) for the layers, and
[DRAFT-ITERATION.md](DRAFT-ITERATION.md) for the dossier. **Not covered
here:** how to run anything; this is a reasoning document, not a
reference.

This document covers where a drafting run's tokens go, which of the two
pools each cost lands in, what the dossier does and does not recover, and
how to put a number on any of it without paying for a full seven-phase
run.

The token accounting lives here, in one place.
[DRAFT-ITERATION.md](DRAFT-ITERATION.md) and
[REJECTION.md](REJECTION.md) keep their own subjects (the dossier, and
why a retrieval change was withdrawn) and defer the arithmetic to this
document.

Related reading:

- [DRAFT-ITERATION.md](DRAFT-ITERATION.md): the dossier, what it holds,
  why it is Markdown, and how a draft is revised weeks later.
- [REJECTION.md](REJECTION.md): why turning a source down is the
  load-bearing judgment, and the record of a two-stage retrieval read
  that was built and then withdrawn on the reasoning below.
- [RETRIEVAL.md](RETRIEVAL.md): what a `SearchResult` contains and how
  big a snippet is, which is the input to every estimate here.
- [PERFORMANCE.md](PERFORMANCE.md): **measured** costs, all of them
  wall-clock and disk. Nothing in this document belongs there. Every
  token figure below is an estimate or a derivation, and is labelled.

## 🧭 Table of contents

- [The two pools](#-the-two-pools)
- [The resident multiplier](#-the-resident-multiplier)
- [Where the tokens go](#-where-the-tokens-go)
- [Two worked examples](#-two-worked-examples)
- [What the dossier actually recovers](#-what-the-dossier-actually-recovers)
- [Why deep-research has no lever left](#-why-deep-research-has-no-lever-left)
- [The one lever this repository does not own](#-the-one-lever-this-repository-does-not-own)
- [Who writes a packet down, and when](#-who-writes-a-packet-down-and-when)
- [Measuring this without writing a survey](#-measuring-this-without-writing-a-survey)
- [Measured, derived, and asserted](#-measured-derived-and-asserted)

## 🧩 The two pools

The useful split is not "input versus output". It is **where a token
sits**, because that decides how many times it is billed:

| Pool | Billed | Examples |
| --- | --- | --- |
| **Orchestrator-resident** | once per turn, for every remaining turn of the run | retrieval snippets read inline, returned interview packets, the assembled draft, every tool result |
| **Subagent one-shot** | once | anything read or written inside a dispatched subagent, discarded when it returns |

A subagent's context is destroyed when it hands back its packet. An
orchestrator's is not: it is **append-only between compactions**, and the
whole of it is re-sent on every subsequent turn. So the same 500-character
snippet costs one unit inside a subagent and one unit per remaining turn
in the main run. The turn count, more than the byte count, is what
makes a drafting run expensive.

### 💾 What caching changes, and what it does not

Prompt caching blunts the resident pool without removing it. The
structural ratios (stable across Claude models, and ratios instead of
prices so they do not go stale) are:

| | Multiple of base input |
| --- | --- |
| Uncached input | 1x |
| Cache write (5-minute TTL) | 1.25x |
| Cache read | 0.1x |
| Output | 5x |

A resident token costs roughly a tenth of a fresh one, which is
not zero. Twenty turns of cached residency come to `20 x 0.1` = 2x the
base rate, against 1.25x to put the material in context in the first
place. A long run therefore pays more to keep a snippet than it paid to
fetch it.

But any figure computed as `bytes x turns` overstates the bill about
sixfold if it forgets the 0.1x, which is an easy mistake to make in this
direction.

Output is the expensive direction, at 50x a cached input token.
Anything the orchestrator *writes* (a draft, a dossier entry, a
dispatch prompt pasted full of packet material) is the costliest thing
it does per token. A fix that trades resident input for extra output can
easily lose.

## 📈 The resident multiplier

The quantity that matters is not how many tokens a phase produces but

```text
resident cost = tokens entering context x turns remaining in the run
```

and the second factor is a property of the skill, not of the topic.
`survey-writer` has 19 numbered steps (0-17, plus 2a), of which retrieval is
step 1; `deep-research` has seven phases, and Phase 7 alone mandates a
peer-review dispatch, a reconciliation, an assembly, a provenance write, a
gate run, a references build, three renders, two dossier writes and a
presentation. Neither count changes if you ask about digital twins instead of
runtime verification.

This is why the cheapest place to spend attention is the *earliest* one.
A token that enters context in step 1 is multiplied by everything after
it; a token that enters at the presentation step is billed once.

## ⚡ Where the tokens go

Every figure in this section is an estimate, derived from file sizes
in `content/drafts/` and the defaults documented in the genre skills.
Nothing here counts tokens directly: the closest this repository gets is
`retrieval.md`, which records the *character* payload of each retrieval
call for one draft. Read the ratios, not the absolute numbers.

### 🔎 1. Retrieved candidates that never leave context

`survey-writer` step 1 calls `search(sub_theme, k=15)` for two to four
sub-themes, over-fetching on purpose. Each `SearchResult` carries a
citekey, a title, a score and a 500-character snippet, **an estimated
~150 tokens each**, so 30-60 results is an estimated **4.5k-9k tokens per
retrieval pass**. Step 3 then tells you to reformulate and search again
when a sub-theme comes up thin.

deep-research's `references/report.md` §1 sets "results kept per query ~
top 3" out of fifteen.
**The roughly 80% that get rejected cost exactly what the kept ones cost,
and then stay resident for the rest of the run anyway.**

Rejecting a candidate saves no tokens at all. It only saves you from
citing it. [REJECTION.md](REJECTION.md) is the full argument, including
why a cheaper first read aimed at this cost was built and then
withdrawn.

### 🤖 2. Fan-out results held across phases

`deep-research` Phase 2 dispatches six interviewers and holds their
packets through Phases 3, 4, 5, 6 and 7: the contradiction map, the
outline, the section writers, the polish pass and the peer-review
reconciliation all read them. An estimated ~1k tokens per packet is ~6k
tokens resident across the longest stretch of the run. This is the
fan-out cost, and
["What the dossier actually recovers"](#-what-the-dossier-actually-recovers)
below is careful about which part of it a dossier can and cannot remove.
The half that can be removed is removed: Phase 5 dispatches through
`python -m chitragupta.draft dossier brief` instead of pasting the packets
into four prompts. The residency itself is untouched, and the reason it
cannot be touched from inside a run is the subject of that section.

### ✍ 3. Whole-file rewrites

`content/drafts/digital-twins-for-software-engineers/survey.md` is 18.3
KB, an estimated **~4.6k output tokens to write once**, and output is
the 5x direction. A draft rewritten whole for each revision pays that
every time, including for a gate failure that touches one citekey.

### 🚫 4. No revision path at all

This is the largest cost, and it is what `chitragupta/core/draft/dossier/` plus
the `draft-reviser` skill exist to remove. A genre skill has no branch for
"an existing draft plus a change request", so without a reviser the only
way to alter a paragraph is to run every step again. That is a
**structural** cost (a whole run you should not have had to make), as
opposed to a constant factor on a run you make anyway.

## 📝 Two worked examples

Both are derived, not measured, and both are written in **input-token
equivalents**: a cached resident token counts 0.1, a cache write 1.25, an
output token 5. Multiplying raw token counts by turn counts, without
those weights, is the specific error these examples exist to avoid.

### 📝 Example 1: one rejected paper, followed to the end of the run

A `survey-writer` run on a topic broken into three sub-themes.

| Step | What happens | Tokens |
| --- | --- | --- |
| 1 | `search --k 15` x 3 sub-themes | 45 results x ~150 = ~6.7k |
| 2 | ~3 kept per query, 12 rejected | ~1.4k kept, **~5.4k rejected** |
| 2-18 | eighteen further numbered steps (including 2a), an estimated 20+ orchestrator turns | nothing evicted |

The 5.4k tokens of rejected candidates are the half to follow. Costed
with the weights:

- entering context once: `5.4k x 1.25` = **6.8k equivalents**
- resident across ~20 further turns: `5.4k x 0.1 x 20` = **10.8k**
- total: **~17.6k input-token equivalents, for material cited nowhere.**

The rejected candidates cost **4x what the kept ones
do**, because there are four times as many of them and residency does not
care which is which. **Rejecting harder saves nothing**: the tokens were
spent at retrieval, and a rejection only prevents a citation. And the
naive figure, `5.4k x 20 = 108k`, overstates the bill by about six times;
the right unit is the multiplier, not the raw product.

What *does* help is the subagent boundary. Dispatch one subagent per
sub-theme and the 45 results are read inside three contexts that are then
discarded; only the kept evidence comes back. The same 5.4k of rejects
lands in the one-shot pool at 1.25x once (about **6.8k equivalents,
against 17.6k**), and the saving grows with every turn the run still has
to make.

### 📝 Example 2: six interview packets, from Phase 3 to Phase 7f

A `standard`-depth `deep-research` run: five personas plus the Basic fact
writer, packets estimated at ~1k tokens each.

| | Tokens |
| --- | --- |
| Six packets returning into the orchestrator | ~6k |
| Cache write when they arrive | `6k x 1.25` = 7.5k |
| Resident across an estimated 22 turns of Phases 3-7 | `6k x 0.1 x 22` = 13.2k |
| **Total residency** | **~20.7k equivalents** |

Set beside that the two costs the same packets incur *outside* the
resident pool:

- **Transcription into the dossier.** `SKILL.md` already requires the
  kept claims into `evidence.md` and the discarded citekeys into
  `rejected.md`. Say ~4k output tokens: `4k x 5` = **20k equivalents**,
  as much as the entire residency, paid once, and paid for durability
  and not for speed. It is not a saving and was never billed as one.
- **Phase 5 dispatch prompts.** Handing each section writer "the
  relevant citekeys plus supporting facts" in its prompt means the
  orchestrator emits them as *output*. Four writers x ~800 tokens of
  packet-derived material is
  3.2k output = **16k equivalents**.

That last row is the one the fan-out cost issue could collect, and it is
why the answer is a file instead of better summarising. The pasted
material is the one line
`python -m chitragupta.draft dossier brief <draft> --section "<heading>"`, an
estimated 40 output tokens per writer, ~0.8k equivalents.

That saves an estimated 15k equivalents, in the 5x direction, which is
the same order as the entire resident cost the issue set out to attack,
reached from the opposite side.
[DRAFT-ITERATION.md](DRAFT-ITERATION.md#-dispatching-from-the-dossier) has
the mechanism and why it addresses by section and not by citekey
list.

## 🗂 What the dossier actually recovers

The issue's diagnosis is right about where the cost is, but wrong about
the mechanism, and the mechanism decides what a fix should optimise.

**Residency cannot be undone from inside a run.** The orchestrator's
context is append-only between compactions. Once six packets have been
returned into it, writing them to disk does not remove them, and reading
an extract back *adds* tokens. There is no eviction primitive, so "hold the
extract instead of the packet" is not something a skill can do to a turn
that has already happened.

So of the resident 20.7k in Example 2, a dossier recovers **none** within
that run. What it does recover:

| Effect | Pool | Why it is real | Status |
| --- | --- | --- | --- |
| Phase 5 dispatch prompts shrink to a file reference | output, 5x | The orchestrator stops re-emitting packet material once per writer | **implemented** (`dossier brief`) |
| Subagents read only the rows they need | subagent one-shot | Four writers each receive a command instead of a paste | **implemented** |
| Compaction stops being lossy | resident | A compacted run can recover exact packet detail from disk instead of re-dispatching six interviewers, the single largest cost in the skill | implemented by the transcription |
| The next run skips Phase 2 entirely | structural | `draft-reviser` reads `evidence.md` and `rejected.md`; no interviews at all | implemented by the transcription |

Without the packets on disk, a long
run that hits compaction either loses packet detail silently or pays
six interviewer dispatches to get it back. With them on disk, compaction
becomes a
cheap operation instead of a lossy one, which is a *resident*-pool
effect, though an indirect one.

### ✂ The one way to cut residency, and what it would cost

Residency can only be avoided by **not putting the material in the
orchestrator at all**. That collides with a rule the skill states
deliberately: the main run owns the dossier, and a subagent never writes
it (`.claude/skills/deep-research/SKILL.md`, "The dossier"). The three
subagent definitions enforce it structurally (`tools: Bash, Read, Grep,
Glob`, with no `Write` or `Edit`), and each is told in prose that it
writes no files.

**A proposal, not a plan:** relax that rule for exactly one shape,
**one file per subagent, written once, never read by a sibling**. Each
interviewer writes `content/dossiers/<draft>/interviews/<persona>.md` and
returns a short packet: claims, citekeys, one-line reasons. The long-form
material never enters the orchestrator, so the residency is never
incurred; the orchestrator reads back only what Phase 3 needs to build
the contradiction map.

What it buys is the only remaining reduction of the resident pool. What
it costs is the invariant that makes the dossier trustworthy (one
writer, one record, verifiable by reading one skill file), and it is
the invariant that keeps
[the synchronisation questions below](#-who-writes-a-packet-down-and-when)
answerable. It is written down here so the trade is visible, not because
it is recommended, and it is deliberately not taken: `brief` only
*reads* the dossier, and the three subagent definitions carry no
`Write` tool.

## 💡 Why deep-research has no lever left

The claim that the fan-out payload was the only remaining way to cut
`deep-research`'s token cost was reached by elimination, and the
eliminations are each recorded elsewhere:

| Lever | Status for this skill |
| --- | --- |
| Remove the structural cost (no revision path) | Done: `chitragupta/core/draft/dossier/` plus `draft-reviser` |
| Trim what retrieval returns (two-stage triage) | Withdrawn. See [REJECTION.md](REJECTION.md): `deep-research`'s reads already happen inside subagents, so triage optimises the *cheap* pool, adds an estimated 270 further process starts at standard depth, and discards exactly the qualifying passages contradiction mapping exists to find |
| Move reads behind the subagent boundary | Done: Phases 2, 5 and 7 all dispatch |
| Cut the fan-out payload the orchestrator carries and re-emits | Done: `dossier brief`, an estimated 15k equivalents |
| Cut the residency itself | **Not available** without one file per subagent, and [the trade above](#-the-one-way-to-cut-residency-and-what-it-would-cost) is refused |

The elimination was a real conclusion and not an accident of what was
left: the dispatch payload was the one substantial thing the skill put in
the expensive pool and then re-emitted by hand. With it gone, the
skill's remaining cost is **structural to the genre**: seven phases, a
dozen subagents, and six packets that have to enter the orchestrator for
Phase 3 to compare them against each other. A cheaper multi-perspective
report is a different skill, not a further optimisation of this one;
`survey-writer` is that skill, and `deep-research`'s "When to invoke"
already points users there.

The two halves only work together.
`.claude/skills/deep-research/SKILL.md` requires the Phase 2
transcription (the write half), and Phase 5 dispatches through `brief`
(the read half). A run that skips the transcription finds out at Phase
5, because `brief` exits 1 and names the citekey it has no block for.

## 🚫 The one lever this repository does not own

Everything above is a lever on *what enters context*. There is one lever
on *what the work is priced at*, it belongs to the user and not to
this repository, and a user who wants cheaper subagents needs nothing from
here to get them:

```console
export CLAUDE_CODE_SUBAGENT_MODEL=haiku
```

Claude Code resolves a subagent's model from that environment variable
first, then the per-invocation parameter, then the agent's `model:`
frontmatter, which defaults to `inherit`, the session's model. So the
variable applies to **every** subagent dispatched by every skill here:
`survey-writer` step 2a, and `deep-research` Phases 2, 5 and 7. Nothing in
this repository can override it, and nothing here tries to.

Three points need precision, because the size of the saving is easy to
overstate and its cost is easy to miss.

**It discounts the pool that was already cheap.** A subagent is the
one-shot pool from [the two pools](#-the-two-pools): billed once, discarded
on return. The variable applies a constant factor to that half and does
nothing to residency, which is the multiplier this whole document is
about. It makes an expensive run somewhat cheaper; it does not change
which runs are expensive.

**It is all-or-nothing, and two of the four sites should not be
cheapened.** `survey-writer` step 2a returns the *rejected* list, and
`rejected.md` makes a rejection permanent;
[REJECTION.md](REJECTION.md) and SOUL.md both make that the load-bearing,
irreversible judgment in the pipeline. `draft-reviser` repairing a
citation-gate failure has to choose between correcting a claim and
removing it, and its own text forbids the third option
(`draft-reviser/SKILL.md`: *"never 'fix' a gate failure by inventing a
plausible-looking key -- correct it or remove the claim"*). Setting the
variable downgrades both along with everything else. That is a
legitimate choice, provided it is made knowingly, and this document
exists so that it is.

**Use the aliases, not a pinned model ID.** `haiku`, `sonnet`, `opus` and
`fable` track the recommended version for the provider and move with it; a
full model name pins to one and rots silently as models are renamed and
retired. There is no model reference anywhere in `.claude/` for the same
reason.

*Asserted*, in the sense of ["Measured, derived, and
asserted"](#-measured-derived-and-asserted) below: the resolution order and
the `inherit` default are properties of the harness, and the size of the
saving is unmeasured until the planned
measurement lands.

## ✍ Who writes a packet down, and when

Two questions come up whenever this design is explained, and both have
answers that are properties of the current code, not intentions.

**Do the later phases write the packets to disk?** No. Every write to
`content/dossiers/` is done by the orchestrating run, in the phase that
dispatched the subagent, before that phase closes.

The subagents cannot write. `deep-research-interviewer`,
`deep-research-writer` and `peer-reviewer` each declare
`tools: Bash, Read, Grep, Glob` in their frontmatter. Each is told in
prose that it writes no files, and that anything not in its returned
packet is lost when it exits. `Bash` is a theoretical escape hatch;
nothing instructs them through it.

The failure mode that remains is therefore **loss, not corruption**: an
orchestrator that moves to Phase 3 without transcribing has lost six
packets' worth of rejected citekeys. That is why the skill states the
transcription as a rule and not as a suggestion.

The loss is half-audible. Phase 5 dispatches through `dossier brief`, which exits
1 and names every citekey it has no block for, so a *kept* claim that was
never transcribed surfaces at the moment the section that needs it is
about to be written. A **rejected** citekey still fails silently: nothing
downstream asks for it, which is why it is the expensive half to
lose: the next session re-retrieves and re-judges those papers without
ever knowing it is repeating work. `dossier status` reporting "searched
and recorded nothing it found" remains the only signal there, and it is
after the fact.

**Is there a synchronisation risk?** Not on the current paths, for a
reason narrower than "the module is safe".

- **One writer.** The orchestrator is single-threaded with respect to its
  own tool calls, and it is the only dossier writer. Concurrent
  modification of `evidence.md` or `rejected.md` cannot arise.
- **`init` cannot clobber.** `chitragupta.core.draft.dossier.init` only creates
  files that are missing, so re-running it against a part-filled dossier adds
  what is absent and touches nothing else.
- **No locks, deliberately.** `chitragupta/core/draft/dossier/` takes no lock
  and is not a gate. It must not block behind a `sync` that is mid-run, and a
  bookkeeping write is never allowed to fail the work it was recording.

There is one path that *can* produce concurrent writers. It was found by
writing this document, not by anything failing.
`python -m chitragupta.draft retrieve ... --log <draft>` appends to the
dossier's `retrieval.md`, and subagents can run Bash. Every genre skill
passes `--log`, and so do deep-research's parallel interviewers, so this
path is live.

`log_retrieval` has to survive several writers, and the two obvious
designs both lose data. Both matter, because the second is what the
obvious fix for the first turns into:

- **A stale check.** `if not path.exists(): path.write_text(TEMPLATE)`
  truncates, and the check can go stale between the two calls, so a
  second writer destroys rows the first had already appended.
- **A file published before it is filled in.** Creating with mode `"x"`
  (`O_EXCL`) fixes the check, and introduces a narrower version of the
  same bug: the file becomes visible at zero length and *then* gets its
  template written from offset 0. A second writer that appends a row in
  that window has it overwritten. This one is microseconds wide, which
  means concurrent processes essentially never hit it and a smoke test
  proves nothing; it has to be reproduced by forcing the interleaving.

What the module does is write nothing at an offset: one append-mode
handle, and the template written only when that open finds the file
empty, so every byte lands at whatever the end of the file is at the time
of the write. The residual failure is a *duplicated header* when two
writers both find it empty (observed, at 16 concurrent processes), and
that is left in on purpose. It loses nothing: `retrieval_cost_by_revision`
skips any row whose last cell is not an integer, which the header and its
separator both are, so all 16 rows still total correctly. Guaranteeing
exactly one header would cost a lock or a link-into-place dance, on the
cheapest file in the system.

That is also the general answer to "why not just lock it". A lock fixes
corruption, and the failure this section opened with is *loss*: a
transcription that never happened, which no mutual exclusion can conjure.
It would also have to be skippable on timeout, since a bookkeeping write
may never fail the work it records, and a lock you are willing to skip is
not mutual exclusion. Meanwhile the per-persona-file proposal above
sidesteps the whole question by construction, since one file with one
writer never races, at the price of the single-writer rule everywhere
else.

## 📊 Measuring this without writing a survey

Every figure above is derived. Turning them into numbers is a planned
measurement, and
the obvious way to do it (run a full `standard`-depth `deep-research` on a
real topic, before and after) is also the most expensive experiment
available and the least controlled, since two runs on the same topic do
not take the same number of turns. Four cheaper routes, in increasing
order of what they cost you.

### 📄 Free: the session transcript already has the answer

**Run `tokens show` first.** Every writing and revising skill ends with
`draft tokens mark`, and an end-of-turn hook on each harness adds a
checkpoint, so a session that ran a skill is already counted. A turn in
the webapp's agent pane that ends with a draft bound is marked to that
draft by the webapp itself, with no skill named, unless a skill already
marked it during the turn. Claude Code in the agent pane loads the
project's settings, so its end-of-turn hook runs there too. Codex runs
the project's hooks there only if you trusted them in your own Codex. A
session no hook closes ends on the webapp's mark, and its total is shown
as a lower bound (`≥`), until the next turn's start line shows that nothing
was spent after the mark:

```bash
chitragupta draft tokens show --by session            # one row per session
chitragupta draft tokens show --draft content/drafts/survey.md --by skill
```

[CLI.md](CLI.md#-chitragupta-draft-tokens) has every option and how a
session's total is split between drafts. It works the same on Claude
Code, Codex and OpenCode. What follows is what its Claude Code reader
does, for a session that ran no skill or for checking its numbers by
hand.

Claude Code writes a JSONL transcript per session under
`~/.claude/projects/<slugified-cwd>/<session-id>.jsonl`, and every
assistant entry carries a `usage` object with `input_tokens`,
`cache_read_input_tokens`, `cache_creation_input_tokens` and
`output_tokens`.

**Subagent turns are not in that file.** Every subagent turn lives in
its own file, under
`<session-id>/subagents/agent-<id>.jsonl`, a sibling directory of the
session file and not a line inside it. The two pools still separate
empirically, from a run already paid for; the fix is reading a second
set of files, not a different flag:

```python
import json
import sys
from pathlib import Path

def _pool_usage(paths):
    last = {}
    for path in paths:
        for line in path.open(encoding="utf-8"):
            try:
                entry = json.loads(line)
            except ValueError:
                continue
            message = entry.get("message") or {}
            usage = message.get("usage")
            key = message.get("id") or entry.get("requestId")
            if entry.get("type") == "assistant" and usage and key:
                last[key] = usage             # one message, several entries: keep the last
    tokens_in = sum(u.get("input_tokens", 0)
                    + u.get("cache_read_input_tokens", 0)
                    + u.get("cache_creation_input_tokens", 0) for u in last.values())
    tokens_out = sum(u.get("output_tokens", 0) for u in last.values())
    return len(last), tokens_in, tokens_out

session_file = Path(sys.argv[1])                       # <session-id>.jsonl
subagent_dir = session_file.with_suffix("") / "subagents"
subagent_files = sorted(subagent_dir.glob("*.jsonl")) if subagent_dir.is_dir() else []

for name, (turns, inp, outp) in (
    ("orchestrator", _pool_usage([session_file])),
    ("subagent", _pool_usage(subagent_files)),
):
    print(f"{name:13} turns {turns:4}  input {inp:12,}  output {outp:9,}"
          f"  mean input/turn {inp // max(turns, 1):,}")
```

**Read output from the last entry per message.** Claude Code writes one
assistant message as several entries, one per content block, all with
the same `message.id`, and each carries a `usage`. Only the last one's
`output_tokens` is sure to be the message's full output; the first
entry's can fall short of it. Keeping the first entry per `requestId`,
as an earlier version of this recipe did, can undercount output.

**In a headless run, read `modelUsage`, not `usage`.** `claude -p
--output-format stream-json` ends with a `result` line. Summed over its
models, the last `result` line's `modelUsage` is the whole session,
subagents included, and matches what the recipe above and `tokens show`
report. Its `usage` field counts one turn of the main session and
leaves subagents out.

The reader `tokens mark` uses is this recipe, shipped; the code block
above is still not tooling to run: it reads harness files this project
does not own, and their schema (this directory layout included) is the
harness's to change.

**Which subagent ran the command.** A subagent's shell sees the same
`CLAUDE_CODE_SESSION_ID` as the main agent, so `mark` looks for the one
transcript whose last shell call naming the draft has no result yet:
Claude Code writes the call before it runs it. It records that
subagent's total, with the subagents it dispatched in turn (each
`agent-<id>.meta.json` names its `parentAgentId`), and `show` charges the
draft only that. When that subagent's own descendants are running such a
command too, it is still the caller. Two unrelated such transcripts,
none, or the main session's own leave the mark the whole session's, which
can only overstate the draft's figure
([CLI.md](CLI.md#-chitragupta-draft-tokens)).

On a session with no subagent dispatches, `subagent_dir` doesn't exist
and the split is moot, but the input:output ratio still holds. Run
against the session that wrote this document's original draft (a
documentation session, no drafting, no subagents), it reports 35
orchestrator turns, **1,991,974 input tokens against 14,318 output
tokens** (counted with the earlier first-entry recipe, so the output
figure may be a little low). That ratio, 139 input tokens per output
token, is the resident multiplier measured, not argued, on a session
doing nothing more expensive than reading files and writing prose.
De-duplicating per message matters here too: summing naively inflated
the same session to 56 turns and 3.2M tokens.

On a session that does dispatch subagents, measured on two of this
machine's own multi-agent engineering sessions in this repository (not a
drafting run, but ordinary feature work using the `Agent` tool, the
closest real material available to check the fixed recipe against):

| Session | Orchestrator turns | Orchestrator input | Subagent turns (agents) | Subagent input |
| --- | --- | --- | --- | --- |
| A | 199 | 34,902,281 | 93 (5) | 4,277,676 |
| B | 268 | 66,634,805 | 69 (4) | 3,555,862 |

Orchestrator input outweighs subagent input by roughly 8-19x on these
two. That is the direction [the resident
multiplier](#-the-resident-multiplier) predicts: the orchestrator's
context is append-only and re-billed every turn, while a subagent's is
paid once and discarded. The ratio itself is two data points from
unrelated engineering sessions, not a `deep-research` or
`survey-writer` run, and should not be read as this
skill's own boundary saving. [The dispatch payload, measured on real
material](#-the-dispatch-payload-measured-on-real-material) below is the
number that answers that question, for the one boundary it was measured
on; the rest is the planned measurement.

### 🧪 Cheap: a stub corpus

The turn structure of a genre skill is independent of how big the corpus
is. A synthetic bibliography of five to ten short PDFs syncs in seconds
and exercises every phase: six interviewers still get dispatched, Phase 3
still builds a map, Phase 5 still writes sections, the gate still runs.
What changes is the *content* of each packet, not the count of them or
the number of turns they are resident for.

That makes a stub corpus the right vehicle for the A/B that matters (the
same topic, the same depth, once with packets pasted into dispatch
prompts and once with a file reference), because it is the one
comparison where the difference is the change and not the topic. The
shipped skill *is* the file-reference arm, so the paste arm means
restoring a pasting Phase 5 from the skill's git history, not editing
the current one.
[The dispatch payload, measured on real material](#-the-dispatch-payload-measured-on-real-material)
below is the cheaper half of that comparison, already done.

Its limit: a stub corpus tells you what the *structure* costs, not what
a real run costs. Packet sizes on five toy papers are not packet sizes
on 501.

### 🔢 Free, and needs no run at all: count the turns

The second factor in `bytes x turns` can be read off the skill file. Take
`.claude/skills/deep-research/SKILL.md`, count the mandated steps after
Phase 2 (each named command, each dispatch, each dossier write, each
render), and you have a floor on the multiplier that no topic can change.
Do the same for `survey-writer` after step 1. This is how the "~20 turns"
and "~22 turns" in the examples above were obtained, and it is the part
of the estimate least likely to be wrong, because it is a property of a
file in this repository and not of a model's behaviour.

The first factor, packet size, can be bounded the same way: take one real
packet from any previous run's transcript, count its characters, divide
by four. No new run required.

### 🔬 Already instrumented: `retrieval.md`

`python -m chitragupta.draft retrieve ... --log <draft>` appends one row
per call (mode, query, `k`, results, characters) to the dossier's
`retrieval.md`, and `python -m chitragupta.draft dossier status` totals
it. That is characters, not tokens, and covers retrieval only, but it is
the one number this repository already collects on a real corpus, it is
comparable between runs, and it costs nothing beyond passing a flag.

The gap it leaves is the one this document is about: it measures
what entered context, and not how many turns it stayed there for.

### 📊 The dispatch payload, measured on real material

This is the one number here that is counted and not estimated. It is a
**character count of a payload**, not a token count of a run: the same
unit `retrieval.md` already collects, for the same reason, that
characters are countable without a model in the loop.

Method: the shipped example report
(`content/drafts/digital-twins-for-software-engineers/deep-research.md`,
7 sections, 11 distinct citekeys) with a dossier built from its own
citations: `sections.md` from the citekeys each section cites,
and one `evidence.md` block per citekey whose `support:` line is a real
600-character evidence window pulled from the 501-paper corpus, i.e. the
same `chitragupta.draft retrieve evidence` call an interviewer makes. Then, per
section, `dossier brief --section` on one side and the dispatch line that
replaces it on the other.

| | Characters |
| --- | --- |
| Evidence a Phase 5 dispatch would have pasted, all sections | **15,660** |
| Dispatch lines that replace it (`Your evidence: python -m chitragupta.draft dossier brief ... --section "..."`) | **901** |
| Ratio | **17.4x** |

At the documented conversions (four characters per token, output at 5x
a base input token), that is an estimated 3,915 output tokens against
225, or **~19.6k input-token equivalents against ~1.1k**. It brackets the
15k estimate derived above from the high side instead of contradicting
it: this report's blocks carry a 600-character window each, where the
estimate assumed ~800 tokens of packet-derived material per writer across
four writers.

Two sections contributed nothing, and legitimately so:
"Perspectives assembled" and "Self peer review" cite nothing, so there
was never anything to paste for them. Reproduce it by building a dossier
the same way and diffing the two payloads; nothing about it needs a
drafting run.

What it does **not** measure: any effect on residency (there is none;
see [what the dossier actually recovers](#-what-the-dossier-actually-recovers)),
and the turn counts either side of the change. Those still want the
before/after run in the planned measurement.

**The field contract this measured.** This measurement was built from
a `support:`-only dossier, before the `claim:`/`quote:` split,
each block a raw 600-character retrieval window
([DOSSIER.md](DOSSIER.md#-evidencemds-claimquote-contract-a2)),
the material the split removes from a drafting step's own
context. It says nothing about the payload's *size*: a `claim:` written
in the drafter's own words is not reliably shorter than the window it
replaced. What it removes is the raw source wording inside that payload,
which this character count cannot see either way.

### 📊 The step 2a boundary, measured on real material

The other subagent boundary this document argues for is
[survey-writer step 2a](#-the-one-lever-this-repository-does-not-own), the
one [Example 1](#-example-1-one-rejected-paper-followed-to-the-end-of-the-run)
above derives a saving for from estimated figures (~150 tokens per result,
"3 kept per query, 12 rejected"). It is measured here on real material,
the same way as the Phase 5 payload above: a real character count, not a
token count of a run.

Method: three sub-themes retrieved against the real 501-paper corpus
(`digital twin DevOps continuous integration`, `digital twin
runtime verification synchronization`, `digital twin security threat
model`, a topic this corpus turns out to cover well, chosen for that
reason), `--k 15` each, `--log`ged to a scratch dossier. Every one of the
45 results was read and judged by hand, exactly as `survey-writer` step 2
specifies: kept into `evidence.md` with a `relevance:`/`support:` block,
or turned down into `rejected.md` with a reason. Both files were then
measured against the raw retrieval payload `retrieval.md` already recorded.

| | Characters |
| --- | --- |
| Raw candidate snippets, all 3 sub-themes (`retrieval.md`'s own `chars` total) | **22,280** |
| Judged packet a step 2a subagent returns instead (20 kept + 24 rejected) | **9,084** |
| Ratio | **2.45x** |

This is smaller than Phase 5's 17.4x, for a structural reason and not a
measurement discrepancy. Phase 5's `brief` replaces detailed evidence
with a one-line file reference, discarding nearly all of the payload from
the orchestrator's side. Step 2a's boundary discards nothing: the packet
still carries a `relevance:`/`support:` pair for every kept citekey and a
reason for every rejected one, the full judgment, restructured and not
thrown away. Rejecting harder wouldn't close the gap either,
per Example 1's own point: the tokens are spent at retrieval regardless
of what survives judging.

**This run kept 20 of 45 (44%); Example 1 assumed 3 kept per query, 9 of
45 (20%).** The 2.45x ratio above moves directly with that keep rate,
which is one reader's judgment on one topic, on a sub-theme set chosen
because this corpus covers it unusually well. A stricter keeper, or a
thinner-covered topic, would reject more and push the ratio up. Treat
2.45x as this run's number, not a property of the boundary in general.

**Reconciled against Example 1, on the same slice of material.** Example
1 costs only the rejected share (5.4k of estimated tokens), and its own
text says "only the kept evidence comes back" but then charges nothing
for that return trip, so its with-boundary total (6.8k, against 17.6k, a
~61% saving) is the subagent's one-time read and nothing past it. Here
it is redone on the *measured* rejected share, 24 of 45 candidates: 24/45
of the raw payload (2,971 tokens), and `rejected.md`'s own body (952
tokens). Example 1's exact method comes first, to check the two are
comparable:

| | Input-token equivalents (Example 1's method) |
| --- | --- |
| No boundary | 3,714 + 5,942 = **9,656** |
| With boundary (subagent's one-time read only, as Example 1 counts it) | **3,714** |
| Saving | **61.5%** |

That reproduces Example 1's ~61% almost exactly on real material. The
method is internally consistent, and the gap between the estimate and
this run is measurement noise, not a modelling error.

**Then add the cost Example 1's text describes but its total omits**:
the rejected list re-entering the orchestrator's context, once at 1.25x
and resident for the same ~20 turns as everything else it holds:

| | Input-token equivalents (rejected list costed both ways) |
| --- | --- |
| With boundary, subagent read + `rejected.md` write-back | 3,714 + 1,190 + 1,904 = **6,808** |
| Saving, corrected | **29.5%**, not 61.5% |

The boundary still wins on this slice, since discarding the raw
candidates inside a subagent instead of holding them resident for 20
turns is a real saving, but the earlier ~61% counted the win and not its
cost. Example 1 is left as written, since it is explicitly a worked
derivation of the *method* and this is the reconciliation, not a
retraction.

**The whole-payload figure (kept and rejected together, which Example 1
never computed) is a different, broader number, not a comparison to
Example 1's:**

| | Input-token equivalents (kept + rejected together) |
| --- | --- |
| No boundary: full raw payload enters once, resident 20 turns | 5,570 x 1.25 + 5,570 x 0.1 x 20 = **18,103** |
| With boundary: subagent's one-time read + full judged packet (kept + rejected) enters once, resident 20 turns | 5,570 x 1.25 + 2,271 x 1.25 + 2,271 x 0.1 x 20 = **14,343** |
| Saving | **21%** |

This is lower than the rejects-only 29.5%, because the kept evidence was
always going to enter the orchestrator's context eventually (it is what
gets cited), so folding it into "cost avoided by the boundary" overstates the
boundary's own contribution. The rejects-only figure above is the fairer
one to compare against Example 1; this one is the fairer one to compare
against "what does step 2a save on this run's whole payload."

Reproduce it: run the three searches above with `--log` against a synced
corpus, judge every result the way `survey-writer` step 2 describes, and
diff `retrieval.md`'s total against `evidence.md` + `rejected.md`.
Nothing about it needs a full drafting run: retrieval, judging, and
`dossier status` are the whole cost, and the judging is the same reading
a real drafting session would do regardless of which arm it measures.

What it does **not** measure: whether **the second, un-run arm** (an
orchestrator running steps 1-2 inline, with no subagent at all) differs
from this in any way other than where the read happens. It shouldn't, by
construction: the same 45 candidates get read and judged either way, so
the raw-payload row above already *is* that arm's cost, measured without
a second run. A second run would add confirmation that the turn count
doesn't itself change with the boundary removed (plausible, since
`survey-writer`'s numbered steps are unchanged either way, but unmeasured
here). That is the last piece
the planned measurement
still owns.

**The field contract this measured.** Like the Phase 5 measurement
above, this run judged evidence into `relevance:`/`support:` blocks,
before the `claim:`/`quote:` split that the skills use. The
judged-packet character counts are the subagent boundary's own
measurement and are unaffected by which fields the packet's blocks use;
what moves under the new contract is the *content* of `support:`'s
replacement, not the boundary this section measures.

### 📊 The step 2a boundary, remeasured under `claim:`/`quote:` (A3)

This is the step 2a boundary under the current field contract, built as a
**controlled** rebuild and not a second independent run, because two
different judges on the same 45 candidates would confound the field
contract with keep-rate and prose-length choices that have nothing to do
with the field contract. One judge (this one), the same 42 distinct
citekeys, the same
23 kept / 19 rejected split, and the same `relevance:` line per kept
citekey were serialized twice, once as `relevance:`/`support:` and once
as `relevance:`/`claim:`/`quote:`. `rejected.md` carries no `support:`
or `claim:` field either way, so it is identical, unchanged, and shared
between both arms instead of measured twice.

Method: the identical three sub-themes, `--k 15` each, against the same
501-paper corpus (a `ledger.sqlite` snapshot, so the BM25 index is
unchanged). `retrieval.md` reproduced the same **22,280** raw characters
byte-for-byte, confirming the corpus and the query set didn't drift. Every
one of the 45 results was read and judged by hand. Kept results went into
`claim:`/`quote:` form with a `quote:` line on three of them, where a
specific phrase was worth quoting instead of paraphrasing. A fourth
candidate quote (a keyword list, not a sentence) was dropped, since
nothing about a keyword list is usable "inside quotation marks with an
attribution", which is all `quote:` is for. The rest were turned down into
`rejected.md` with a reason. Three citekeys recurred across sub-themes
(already kept or rejected earlier in the same run) and were judged once,
matching what `evidence.md`'s "one block per citekey" rule already asks a
real orchestrator to do regardless of which packet contract is in force.

The `support:` arm reuses every `relevance:` line verbatim and replaces
`claim:`/`quote:` with the **same underlying evidence** a subagent would
have read to write them: `python -m chitragupta.draft retrieve evidence
"<sub-theme>" --citekey <key>` at its documented defaults (`--chars 600
--windows 2`) for all 23 kept citekeys, which is the literal call
[DOSSIER.md](DOSSIER.md#-evidencemds-claimquote-contract-a2)
names as what `support:` held in practice.

| | Characters |
| --- | --- |
| Raw candidate snippets, all 3 sub-themes | **22,280** |
| `support:` kept side (23 blocks, `relevance:` + two 600-char evidence windows each) | **30,300** |
| `claim:`/`quote:` kept side (same 23 blocks, `relevance:` + `claim:` + `quote:` where captured) | **8,383** |
| Rejected side (19 rows, identical in both arms) | **2,801** |
| `support:` judged packet (kept + rejected) | **33,101** |
| `claim:`/`quote:` judged packet (kept + rejected) | **11,184** |

**The kept side alone: `claim:`/`quote:` is 27.7% the size of `support:`
for the identical 23 judgments.** That isolates the field contract's own
effect, with keep-rate and judge held constant: the controlled
comparison ["The step 2a boundary, measured on real
material"](#-the-step-2a-boundary-measured-on-real-material) above could not
run before a `claim:`/`quote:` dossier existed to rebuild against.

**The raw:judged ratio moves in opposite directions across the two
contracts, and the `support:` arm's own ratio is the sharper result.**
`claim:`/`quote:` gives 22,280/11,184 = **1.99x**, in the same direction and
close to the 2.45x the earlier `support:`-era run measured. Literal
`support:`, rebuilt here at its documented default (two 600-character
windows per kept citekey, not one), gives 22,280/33,101 = **0.67x**, a
judged packet *larger* than the raw candidates it was judged from, because
`retrieve evidence` reads deeper per kept citekey than `retrieve search`'s
500-character snippet does per candidate. In other words, serializing
every kept citekey's full evidence windows costs more than the entire raw
retrieval pass that surfaced them, kept and rejected together.

**This does not fully reconcile with the original 9,084-character
`support:` measurement, and that gap is left open instead of resolved by
assumption.** The earlier run's Method paragraph describes "the same
`chitragupta.draft retrieve evidence` call" this rebuild also used, but
20 kept blocks alone would need to average under 454 characters apiece to
fit inside a 9,084-character total that also holds 24 rejected rows,
well short of even one 600-character window, let alone the two the default
call returns. Two explanations are both consistent with what's on record
and neither is verifiable after the fact, because that dossier was scratch
and is gone: the earlier run may have used `--windows 1` or trimmed what it
pasted, or its `support:` blocks may already have leaned toward paraphrase
despite the field's name. Either way, the number this section reports
is the literal default-call reconstruction, stated as such, not a
correction of the earlier figure.

**What the boundary still removes, independent of any character count.**
The contract's point was never the packet's size on its own. It is that the
packet returned across the subagent boundary carries no raw
retrieval window at all, only
`claim:` lines written in the judge's own words plus a `quote:` span where
one was deliberately captured. *Asserted*, in ["Measured, derived, and
asserted"](#-measured-derived-and-asserted)'s sense: this run's own
`claim:`/`quote:` blocks were written from memory before being typed, per
[the contract](DOSSIER.md#-evidencemds-claimquote-contract-a2),
but the scratch dossier they live in is gitignored and gone, so a later
reader cannot re-open it to check, and can only re-run the method and
judge the new blocks independently. The 27.7%-of-`support:` figure above
is measured; that the words are the judge's own is asserted.

Reproduce it: run the three searches above with `--log` against a synced
corpus, judge every result into `claim:`/`quote:` form the way
`survey-writer` step 2 describes, then run
`retrieve evidence` at its defaults for the same kept citekeys and
serialize their `relevance:` lines a second time against the raw windows
instead. Diff the two `evidence.md` bodies against each other and against
`retrieval.md`'s totals. Nothing about it needs a full drafting run.

## ✅ Measured, derived, and asserted

Kept separate on purpose, in a project where
[PERFORMANCE.md](PERFORMANCE.md) means measured.

**Measured**: five figures, in two different units. The 35 turns /
1,991,974 input / 14,318 output above, from this session's own
transcript, on the machine this was written on: it demonstrates the
ratio, and is not a benchmark of a drafting run. The [199/268
orchestrator turns against 93/69 subagent
turns](#-free-the-session-transcript-already-has-the-answer) from two of
this machine's own multi-agent sessions; this was ordinary engineering
work, not a
drafting run either. The
[15,660 against 901 characters](#-the-dispatch-payload-measured-on-real-material)
of Phase 5 dispatch payload, counted on the shipped example report
against the real corpus: a payload size, not a run. The [22,280
against 9,084 characters](#-the-step-2a-boundary-measured-on-real-material)
of the step 2a boundary under `relevance:`/`support:`, from a real
3-sub-theme, 45-candidate retrieval pass against the real corpus, judged
by hand: also a payload size, not a run, and the one figure here that
corrects an earlier derived estimate (Example 1's implied ~61% saving)
instead of only confirming one. And the pair
[8,383 against 30,300 characters](#-the-step-2a-boundary-remeasured-under-claimquote-a3),
the same 23 kept judgments from the same judge, serialized once as
`claim:`/`quote:` and once as `support:` at its documented default, is
this document's one *controlled* payload comparison: `claim:`/`quote:`
at 27.7% of `support:`'s size, contract held constant on one side of the
comparison and field shape on the other, instead of two independent runs
whose keep-rate and prose length could confound the result.

**Derived**: the turn counts (read off the skill files), the pricing
multipliers (structural ratios of the Claude API, not prices), and every
worked example built from them.

**Estimated**: every token count of a payload: ~150 per
`SearchResult`, ~1k per interview packet, ~4.6k to write an 18.3 KB
draft. All from file sizes and documented defaults, at four characters
per token.

**Asserted**: that the orchestrator's context is append-only between
compactions, that a subagent's is discarded on return, and the
[`CLAUDE_CODE_SUBAGENT_MODEL` resolution order](#-the-one-lever-this-repository-does-not-own)
together with the `inherit` frontmatter default. These are
properties of the harness and not of this repository, and everything
in ["What the dossier actually recovers"](#-what-the-dossier-actually-recovers)
depends on them. If a future harness evicts old tool results, the
residency argument weakens and the dispatch-prompt argument does not.
