# 🚫 Rejection

Status: **reasoning document.**

Turning a source *down* is the judgment the rest of this pipeline rests
on. A two-stage retrieval read built to make rejection cheaper was
withdrawn before it shipped; this page says why, because the mistake is
easy to make twice, and what was kept. It assumes
[RETRIEVAL.md](RETRIEVAL.md) and the two token pools of
[TOKENS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOKENS.md).

Every token figure below is an estimate derived from file sizes and
documented defaults; measured costs are in [PERFORMANCE.md](PERFORMANCE.md).

## 💡 Why rejection and not selection

A genre skill retrieves fifteen candidates per query and keeps about
three. Almost all of its retrieval work is therefore *rejection*, which
has three properties selection does not.

**It is invisible in the output.** A source wrongly kept shows up as a
citation: the gate verifies the citekey, `review provenance` scores the
claim against the source, and a reader can disagree. A source wrongly
rejected leaves no trace in the draft.

**It is sticky.** Rejected candidates are recorded in the dossier's
[`rejected.md`](DOSSIER.md#rejectedmd-the-candidates-turned-down-with-the-reason),
and `draft-reviser` and `corpus-reviser` do not retrieve and re-judge a
candidate listed there with a reason. That makes revision cheap, and
makes a rejection close to permanent: acceptances are revisited every
time the draft is edited, rejections only when something points at one.

- The drift sweep's `reconsider` list names a declined paper the
  dossier's queries still reach, with its reason. Re-grounding re-opens
  it only if that reason has stopped holding
  ([DRAFT-ITERATION.md](DRAFT-ITERATION.md#-re-grounding-after-the-corpus-moves)).
- Carrying text that cites a rejected paper re-opens it in the target
  ([CARRY-TEXT.md](CARRY-TEXT.md#-a-paper-the-target-rejected)).
- A person can move the row back, or **Unreject** one a Coverage card
  wrote.

Conversely, a re-grounding pass may not write an unpursued candidate into
`rejected.md` to tidy a drift report: that would turn a title into a
permanent judgment.

**It propagates into claims.** A survey reports what the corpus does
*not* cover, and `deep-research` reports "blind spots" and may answer
that "no appropriate answer can be formulated from this corpus". A false
rejection therefore omits a source and also manufactures a gap.

## ⚡ What the two-stage read costs

As built, it split retrieval into `triage` (a short window, for ruling
candidates out) and `evidence` (query-scored passages, for the survivors
only). Per sub-theme at `k=15`, in characters of payload reaching the
caller:

| | Payload | vs one-stage |
| --- | --- | --- |
| One-stage `search` | 15 x 500 = **7,500** | -- |
| Two-stage, 3 survive triage | 2,400 + 3 x 1,200 = **6,000** | -20% |
| Two-stage, 5 survive | 2,400 + 5 x 1,200 = **8,400** | +12% |
| Two-stage, 8 survive | 2,400 + 8 x 1,200 = **12,000** | +60% |

**The saving is conditional on rejecting hard.** Models are agreeable, so
the likely failure is passing candidates through, which costs more than
one-stage, and nothing reports it. An earlier default (3 windows of 700
characters) lost to one-stage in *every* scenario, and nobody had
checked.

**The reliable reduction is somewhere else.** Text the orchestrator holds
is re-sent every remaining turn; text a subagent reads is paid for once.
Two-stage reduces *bytes retrieved*; the subagent boundary changes *which
pool those bytes land in*. That effect is larger and more certain, needs
no retrieval change, and works the same for every genre. The other
structural cost, re-running the pipeline to change a paragraph, went with
the dossier.

## 🐛 The bug the split exposed

The original `_snippet` anchored its window on the first occurrence of
whichever query term came out of a Python `set` first. String hashing is
randomised per process, so **the same query on the same document
returned a different snippet from one run to the next** (four hash seeds,
four windows). Once `triage` made a 160-character window the sole basis
for rejection, that meant an **irreproducible rejection**, which
`rejected.md` then entrenched. And `evidence` scored its windows while
`triage` inherited the arbitrary snippet, so the stage whose decision
cannot be undone read the worse evidence.

`search` and `evidence` now share one deterministic, best-covering
chooser
([RETRIEVAL.md](RETRIEVAL.md#-one-window-chooser-shared-and-deterministic)).
Two lessons:

- **Shrinking a window makes the quality of window selection a
  correctness property.**
- **Put the better machinery under the irreversible decision.**

## ⚠ Why it does not generalise across genres

| Genre | Citekeys in the measured example | Fit | Why |
| --- | --- | --- | --- |
| `tutorial-writer` | 1 | **Poor** | Pure overhead on one to three pointers in a closing section |
| `textbook-chapter-writer` | 6 | Neutral | It cites for motivation, which an abstract states, so a short window already suffices |
| `survey-writer` | 36 | **Best** | Over-fetches and keeps few, but a false rejection turns covered ground into a *reported gap*, a wrong claim |
| `thesis-chapter-writer` | 26 | Mixed | The qualifications it needs live in discussion and limitations sections; triage favours sources that state their position early, biasing a chapter toward agreement |
| `deep-research` | 11 | **Worst** | [Below](#-why-deep-research-keeps-the-boundary-alone) |

The counts are from the example drafts measured at the time; the
argument rests on each genre's citation profile, not on any one file.

## ❓ Was it worth building at all?

The split was not; most of what was built alongside it was, and stays:

- **The window chooser**, which serves one-stage `search` too.
- **The retrieval CLI**, `python -m chitragupta.draft retrieve`, which
  replaced ad-hoc `python -c` one-liners whose output varied per skill.
- **`evidence` as a command**: a lookup inside one paper, for deepening
  an acceptance.
- **`--log` and `retrieval.md`**, which record each call's characters.

`triage` as the default path would save an estimated 20% of one cost pool
at best and cost 60% more in the plausible bad case, while adding an
irreversible, entrenched decision made on a third of the evidence and
doubling the retrieval instructions in every skill. Keeping it as an
optional mode was also rejected: an option nobody defaults to is an
option nobody tests, and it is cheap to reinstate from this page if
measurement ever finds a case for it.

## ✍ Recording how a rejection was made

`rejected.md` records *that* a candidate was turned down and *why*, but
not *on what evidence*. Those differ by nearly an order of magnitude:

| Rejection made at | Evidence behind it | Invalidated by |
| --- | --- | --- |
| **scope** ("adoption economics is out of scope") | none needed; it is about the draft, not the paper | a scope change |
| **triage** (removed) | ~160 characters, one window | nothing |
| one-stage `search` | ~500 characters | nothing |
| **evidence** | ~1,200 characters, two query-scored passages | the claim changing |

Recording the stage would let `draft-reviser` never re-fetch a scope
rejection, trust an evidence one, and re-check a weaker one when the
change touches that sub-theme. It would also let a gap analysis say
honestly how many candidates were ruled out unread.

**A skill's rejections carry no stage**, because it is open who would
write the label. A model can fill the column in wrong, and a wrong label
is worse than none because it is trusted. Deriving it by joining
`rejected.md` to `retrieval.md` on the query is fragile, since the query
is free text. A tool writing it is the most reliable, and one row is
written that way today: **Reject** on a Coverage card
(`review coverage --reject`) records the best-ranked query and a dated
`<!-- coverage-card -->` mark, which says who wrote the row and not how
much was read.

## 🤖 Why deep-research keeps the boundary alone

`deep-research` is the worst fit for the split, for four independent
reasons.

**It has already paid for the mechanism that matters.** Its interviewers
run in subagents, so what they read is already one-shot. At standard
depth (6 personas x 3 rounds x up to 3 reformulations, roughly 54 triage
calls), five survivors each means on the order of 270 further process
starts, each also a turn inside a subagent's own context budget.

**Contradiction mapping needs the disagreement that triage discards.**
Disagreement is stated in discussion and limitations sections, not near
a keyword hit. A paper whose abstract agrees and whose discussion
dissents is kept for the wrong reason or dropped unread.

**It turns honest findings into artifacts of the screen.** Under hard
triage, a reported blind spot silently means "nothing survived a
160-character screen".

**Persona diversity is the method.** STORM's measured gain comes from
perspectives finding *different* things; "reject hard at triage" pushes
all six personas toward the same high-scoring core.

The place to cut `deep-research`'s cost is the interview packets held
resident across Phases 3-7. `dossier brief` collects their *re-emission*
into four dispatch prompts
([TOKENS.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOKENS.md#-what-the-dossier-actually-recovers)).

## ⚙ Should any of this be configurable?

No. Do not move the window sizes (`500`, `600` and `2`) into
`config.toml`:

- **They are not independent knobs.** Separate settings invite
  combinations that silently invert the design, as the 3-windows-of-700
  default did, and a config value could not be pinned by a test.
- **The flexibility already exists at a better granularity.** `--chars`,
  `--windows` and `--k` are per-call, and the call's query and payload
  are in `retrieval.md`. Config would make the same choice invisible.
- **`config.toml` is gitignored per-host data.** A dossier's rejections
  would depend on a setting recorded nowhere and differing per machine
  ([ARCHITECTURE.md](ARCHITECTURE.md#-what-is-reproducible-and-what-is-not)).
- **The right regime is genre-dependent**, so one global toggle re-creates
  the mistake.

The size did not matter when it was measured either: over 24 survey runs
on a 638-paper corpus (2026-12-10), windows of 250, 1,000 and 2,000
characters gave drafts no quality measure could separate from the
shipped 500, and models cut much of the extra text before reading it
([`bench/RESULTS.md`](https://github.com/prasadtalasila/chitragupta/blob/main/bench/RESULTS.md)).

### 🔀 On switching regimes between runs

This applies to *any* future setting that changes how much evidence a
rejection rests on.

**A mixed dossier ratchets downward, and the weakest setting wins
permanently.** `rejected.md` accumulates across runs and is trusted by
later revisions, so one light pass's rejections are skipped by every
careful run that follows. That makes
[recording the stage](#-recording-how-a-rejection-was-made) a
prerequisite for configurability. If a dial is ever wanted, make it a
named depth preset, like `deep-research`'s `quick`/`standard`/`deep`,
chosen per genre by default.

## ⚖ What was decided

- **`triage` is removed**, along with `TRIAGE_CHARS`, its CLI subcommand
  and the reject-hard instruction in every skill. `search` plus the
  subagent boundary is the drafting path.
- **The window chooser, the CLI, `evidence` and `--log` stay**, and the
  one chooser serves both commands, so the rejection decision is
  reproducible and reads the best-covering passage.
- **Every drafting genre skill opens a dossier** with `dossier init`,
  which `draft-reviser` reads.
