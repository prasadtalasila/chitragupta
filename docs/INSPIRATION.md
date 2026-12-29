# 💡 Inspiration: what this project borrowed, and from where

Status: **reference.**

Every external idea this project took, what was taken, and, where it
matters, what was deliberately *not* taken. Credit is the first purpose;
the second is that knowing which upstream a design came from is the fastest
way to understand why it has the shape it does.

**Written for** anyone wanting the provenance of a design decision, and
anyone checking this project's licence hygiene.

**Not covered here:** the citation provenance of a *draft*, which is a
different question entirely and belongs to the review layer
([CITATION-PROVENANCE.md](CITATION-PROVENANCE.md)). This file is about
where the *pipeline's own* ideas came from, not where a draft's claims
came from.

## 🧭 Table of contents

- [The drafting layer's method](#-the-drafting-layers-method)
- [The writing standards' sources](#-the-writing-standards-sources)
- [The technical repertoire](#-the-technical-repertoire)
- [Code standards](#-code-standards)
- [Harness engineering](#-harness-engineering)
- [The feature roadmap](#-the-feature-roadmap)
- [Topic discovery](#-topic-discovery)
- [A local wiki builder, read under GPL-3.0](#-a-local-wiki-builder-read-under-gpl-30)
- [A local knowledge graph, read under AGPL-3.0](#-a-local-knowledge-graph-read-under-agpl-30)
- [Image generation](#-image-generation)
- [Co-writing support](#-co-writing-support)
- [The rule on borrowing](#-the-rule-on-borrowing)

## ✍ The drafting layer's method

- **[hadufer/claude-storm](https://github.com/hadufer/claude-storm)** (MIT
  License): the `.claude/skills/deep-research/` skill and its
  `deep-research-interviewer`/`deep-research-writer` subagents adapt its
  7-phase pipeline (perspective discovery, parallel grounded interviews,
  contradiction mapping, outline, cited writing, synthesis, self peer-review).
  Retooled here for a closed, citekey-grounded local corpus instead of live
  web sources; see `references/report.md` in that skill's directory for
  what changed and why.
- **[stanford-oval/storm](https://github.com/stanford-oval/storm)**: the
  original STORM method claude-storm implements: "Assisting in Writing
  Wikipedia-like Articles From Scratch with Large Language Models" (Shao,
  Jiang, Kanell, Xu, Khattab, Lam; NAACL 2024; arXiv:2402.14207).
- Nav Toor's (@heynavtoor) 4-prompt adaptation, fused into claude-storm's
  pipeline and carried through into `deep-research`'s synthesis-briefing
  and single-reviewer (`quick` depth) peer-review phases.
- **[K-Dense-AI/scientific-agent-skills](https://github.com/K-Dense-AI/scientific-agent-skills)**
  (MIT at the repository root, (c) 2025 K-Dense Inc.; **per-skill
  `license:` frontmatter diverges from it**: four skills declare none
  and two are non-commercial, so check the skill rather than the root
  before reusing anything). Read 2026-08-28 as a peer project: a skills
  repository in the same format family as `.claude/skills/`. Three ideas
  are credited to it and none of its text is used.

  - **A numeral in prose is a claim too.** Its writing skill errors on a
    line containing a number with no claim marker. This project's gate
    proves a *citekey* is real; nothing proves a *magnitude* came from
    anywhere, which is the gap
    [FEATURE-ROADMAP.md](FEATURE-ROADMAP.md)'s C4 records.
  - **Missing is not zero.** Its rubric records each criterion as rated,
    missing or not-applicable, refuses to encode a missing one as zero,
    and emits a coverage warning beside any aggregate.
    [REVIEW.md](REVIEW.md) adopts the distinction for this project's
    aids.
  - **Publish a score, then show its fragility.** Its weight-sensitivity
    pass perturbs each weight and reports whether the *ordering* flips:
    a way to let a number exist without it becoming the thing optimised.

  Two things were read and deliberately not taken. Its citation
  verification is a **human attestation** (two booleans in a JSON file
  the agent itself writes, with the reference checker network-free and
  syntax-only by design), so it is an evidence *bookkeeping* system
  where this project has an enforcement one. And its claim hash is
  format-checked but never recomputed from the manuscript, so it cannot
  detect a claim edited after verification: the same
  decays-while-looking-authoritative failure this project refuses for
  author provenance
  ([DESIGN.md](DESIGN.md#-what-happens-to-prose-a-person-supplies)) and
  avoids by regenerating `sections.md` rather than trusting it.
- **ITER-RETGEN**: Shao, Gong, Shen, Huang, Duan and Chen, *"Enhancing
  Retrieval-Augmented Large Language Models with Iterative
  Retrieval-Generation Synergy"*, Findings of EMNLP 2023, pp. 9248-9274.
  The idea behind `draft-reviser`'s hand-edit re-grounding round
  (`chitragupta/core/corpus/retrieval/iterative.py`; [RAG.md](RAG.md)): form the
  next retrieval query by concatenating the previous generation with the
  question, so **no model call is needed to write a query**. Credited as
  a published method rather than a codebase; the adaptation (a person's
  own draft standing in for the generation) is not something the paper
  proposes, and the paper explicitly does not cover long-form generation.
- **[RUC-NLPIR/FlashRAG](https://github.com/RUC-NLPIR/FlashRAG)** (MIT):
  read as a reproduction surface rather than for code. Two mechanisms
  credited: its `IRCoT` pipeline's cross-round document merge (dedupe by
  id, `max(old, new)` on the score, re-sort), which that round adopts
  **with the cap that implementation is missing**, and its habit of writing every
  round's retrieval, prompt and prediction into the record as a
  per-iteration trace. Its evidence on *determinism* is cited in
  [RAG.md](RAG.md) against itself: seeded runs still varied, because
  sampling was on by default, batching was composition-dependent and the
  inference backend changed the result.
- **[run-llama/llama_index](https://github.com/run-llama/llama_index)**
  (MIT core, read at v0.14.24): read only for its response-synthesis
  shapes. `review union`'s citekey-union invariant ([REVIEW.md](REVIEW.md))
  comes from
  the observation that four of its five modes can drop a source with no
  error and no log, and that only the mode keeping one output slot per
  input can say *which* source went missing. The invariant itself is not
  theirs; it is what their failure modes imply.
- **[Imbad0202/academic-research-skills](https://github.com/Imbad0202/academic-research-skills)**:
  the *idea* behind `deep-research`'s `standard`/`deep`-depth peer review
  (an independent multi-reviewer panel including a dedicated adversarial
  reviewer, reconciled against a concession threshold) is credited to that
  project's Stage-3 peer-review design. That project is licensed CC-BY-NC
  4.0; **no text from it was copied**: `.claude/agents/peer-reviewer.md`
  and `.claude/skills/deep-research/references/report.md` §7 are written from
  scratch, adapting only the concept of an independent panel plus a
  Devil's Advocate role, not its implementation.

## 📖 The writing standards' sources

The works behind [WRITING-STANDARDS.md](WRITING-STANDARDS.md) and its
layer files, moved here from that file so its credits sit with the
project's others. A section number below (§4, §12) is one of that
file's.

Three openly licensed works supply the principles of
[WRITING-STANDARDS.md](WRITING-STANDARDS.md), and three more
supply the pedagogy of `textbook-chapter-writer` and the book structure of
`book-assembler`. All six require attribution under their licences; this
section is that attribution. A seventh work, Wilkes's, supplies ideas only
and is credited after them, and so do the two behind §4's habits of
machine-written prose.

1. **Daniele Procida, *Diátaxis: A systematic approach to technical
   documentation authoring***. <https://diataxis.fr/>; source repository
   <https://github.com/evildmp/diataxis-documentation-framework>.
   Licensed CC-BY-SA 4.0.
   Supplies: the four-quadrant genre model (tutorial / how-to / reference /
   explanation); the definition of a tutorial as a lesson in which the
   instructor is responsible for the learner's success; the driving-lesson
   analogy; the diagnosis of explanation-overload in tutorials; the
   narrative-of-expectations technique. `tutorial-writer` is built on this
   source more than any other.

2. **Suzan Last, *Technical Writing Essentials***, University of Victoria /
   BCcampus, 2019.
   <https://pressbooks.bccampus.ca/technicalwriting/>. §7.7 "Writing
   Instructions" is the chapter drawn on most. Licensed CC-BY 4.0. That
   chapter is itself adapted from David McMurrey's *Online Technical
   Writing* (<https://mcmassociates.io/textbook/>, CC-BY 4.0), which is
   therefore credited transitively.
   Supplies: audience and task analysis as a preliminary step; scope and
   assumed-background statements in the introduction; equipment and
   supplies lists; the placement and function of note/warning/caution
   notices; command-verb phrasing and the argument against passive voice in
   instructions; testing instructions on a real member of the audience.

3. **Google, *Technical Writing Courses for Engineers***.
   <https://developers.google.com/tech-writing>. Licensed CC-BY 4.0.
   Supplies: the curse of knowledge as the defining failure mode; defining
   each term once and using it consistently; expanding an acronym at first
   use and then not reverting; short sentences with one idea each; active
   voice with a named actor; leading a paragraph with its point.

4. **Greg Wilson, *Teaching Tech Together***, online edition.
   <https://teachtogether.tech/>; source repository
   <https://github.com/gvwilson/teachtogether.tech>. Licensed
   CC-BY-NC 4.0, not CC-BY: the NonCommercial clause binds copies and
   adaptations of the text, so this pipeline takes the ideas only and none
   of the text.
   Supplies, for `textbook-chapter-writer`: backward design (objectives
   and assessments before content); learner personas; chunking to 7±2,
   or 4±1, items; concept maps; worked examples, then faded ones, with
   labelled subgoals; a formative check every 10 to 15 minutes; the
   catalogue of exercise types; the expertise-reversal effect; concrete
   instances before the general rule ("Expertise and Memory").

5. **The Carpentries, *Lesson Development Training***.
   <https://carpentries.github.io/lesson-development-training/>; source
   repository <https://github.com/carpentries/lesson-development-training>.
   Licensed CC-BY 4.0 ("Materials licensed under CC-BY 4.0 by the
   authors"). It replaces the retired *Curriculum Development Handbook*.
   Supplies, for `textbook-chapter-writer`: the lesson-design procedure;
   objectives written with an observable verb, two to four per episode;
   the questions-and-key-points frame around an episode; a worked example
   before the exercise that practises it; a check after every 15 to 20
   minutes of teaching; the accessibility checks.

6. **Lauri M. Aesoph, *Self-Publishing Guide***, BCcampus, 2018, chapter
   "Textbook Outline".
   <https://opentextbc.ca/selfpublishguide/chapter/textbook-outline/>.
   Licensed CC BY 4.0. The page notes that its front- and back-matter
   tables draw partly on Wikipedia's "Book design" (CC BY-SA 3.0), which
   is therefore credited transitively.
   Supplies, for `book-assembler` and `textbook-chapter-writer`: the
   front-matter, chapter-element and back-matter tables, which are where
   a book's front matter, appendices and back matter come from.

**Ideas, not text, from four scientific-writing references.** Four
books shaped §4's sentence and paragraph rules, §6's reread questions,
and the figure and table captions in §10 and §13. No text from any of
them is quoted or reused; the credit is given because the ideas are
theirs.

- Joseph M. Williams and Joseph Bizup, *Style: Lessons in Clarity and
  Grace*, 12th ed., Pearson, 2017. Supplies: old information before new
  as the first rule of a sentence; topic strings and the subject
  position carrying a paragraph's topic; linking each sentence to the
  last; concision by cutting what adds nothing; affirmative over
  stacked negative statements.
- Joshua Schimel, *Writing Science: How to Write Papers That Get
  Cited and Proposals That Get Funded*, Oxford University Press, 2012.
  Supplies: the problem stated as a condition and its cost; a
  paragraph's point at its start or end; one tense frame; keeping
  data apart from the author's inference; the limitation stated early.
- William Zinsser, *On Writing Well*, 30th anniversary ed., Harper
  Perennial, 2006. Supplies: clutter as the common fault; the closer
  that restates and adds nothing; the unnecessary qualifier; the
  passive allowed where the actor does not matter.
- Kate L. Turabian, *A Manual for Writers of Research Papers, Theses,
  and Dissertations*, 9th ed., University of Chicago Press, 2018.
  Supplies: the reader's question as the start of a problem; the
  objection a reader really holds, answered; captions that describe
  and a scale that does not mislead.

**Ideas, not text, from one further work.** Gareth Wilkes, *A Brief
Guide to Mathematical Writing*, Department of Pure Mathematics and
Mathematical Statistics, University of Cambridge, revised 2023-10-08.
The guide states no licence, so nothing from it is quoted and none of its
examples is reused; the credit is given because the ideas are its.
Supplies, for §12's prose rules in
`.claude/skills-common/references/mathematical-prose.md`:
defining a symbol in its own sentence with a role word, and repeating the
role word on reuse; choosing letters by mnemonic and alphabet region, and
never overloading one (§2 "Notation and definitions"); writing the
"then", keeping the argument linear, checking a result's conditions
before applying it, and keeping diagrams for objects (§1 "General
tips"); stating the claim before a proof and a concluding sentence
after, one step per paragraph (§3 "Formatting and structuring
proofs"). `textbook-chapter-writer` reads that reference for a
maths-heavy chapter, so its symbol-definition and notation discipline is
Wilkes's too.

**Ideas, and short phrase lists, from two more.** Siqi Chen,
*humanizer* v4.0.0, <https://github.com/blader/humanizer>, MIT, which
draws on Wikipedia's "Signs of AI writing"
(<https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing>,
maintained by WikiProject AI Cleanup, CC BY-SA 4.0). Supplies §4's
habits of machine-written prose, written there in its own words,
and the phrase lists of the seven machine-prose rules in
`assets/vale/styles/chitragupta/`, which carry humanizer's licence beside
them. Left out, as wrong for a draft: dashes and curly quotes (the
typesetter's), stock "AI words" (field-blind until a learnt style can calibrate
them), "the table below compares" (§13 asks for that sentence), and
re-explaining what the reader knows (about replies, not drafts).

The prose in `WRITING-STANDARDS.md`, its layer files, every `SKILL.md` and
`.claude/skills-common/references/` is written from scratch: what is
borrowed is the *ideas*, credited here. An 8-word shingle check
(`chitragupta/core/review/verbatim_check/_overlap.py`'s
`build_verbatim_overlap`) against every source in this section reported
**0% overlap** in November 2026; prose
written since, including the genre files' connecting sentences, has not
been rechecked.

## 📖 The technical repertoire

[technical-repertoire/](communication-model/technical-repertoire/README.md)
describes how twelve books tell a technical story. **Taken:** the structure of
the storytelling, described in our own words: the order of the beats, the ways
of explaining, the kinds of exercise, and counts such as sentence length.
**Not taken:** any passage, figure or exercise. A few phrases of up to five
words are quoted, to name a habit or point at a slip. Each page was compared
with its book for shared runs of eight words, and only titles, names and
licence wording matched. Haverbeke, OpenStax, Hardy and Abbott have a page
each. The other eight books are cited by chapter in the tables and have no
page here.

| Book | Rights, as the book states them |
| --- | --- |
| Alread and Leslie, *Design-Tech* | All rights reserved |
| Fox and Patterson, *Engineering Software as a Service* | Personal use only; no redistribution |
| Haverbeke, *Eloquent JavaScript* | CC BY-NC 3.0 |
| Kurose and Ross, *Computer Networking* | All rights reserved |
| Lee and Seshia, *Introduction to Embedded Systems* | CC BY-NC-ND 4.0 |
| OpenStax College, *Precalculus* | CC BY 4.0. Download for free at <http://cnx.org/content/col11667/latest/> |
| Tanenbaum, Feamster and Wetherall, *Computer Networks* | All rights reserved |
| Abbott, *Flatland* | Not protected by copyright in the United States |
| Hardy, *A Mathematician's Apology* | Public domain in Canada, as the edition states |
| Kernighan, *Understanding the Digital World* | All rights reserved |
| Lee, *Plato and the Nerd* | CC BY-NC-ND 4.0 |
| Lee, *The Coevolution* | CC BY-NC-ND 4.0 |

## 🤝 Code standards

- **[wojteklu/clean_code.md](https://gist.github.com/wojteklu/73c6914cc446146b8b533c0988cf8d29)**:
  the widely-circulated summary of Robert C. Martin's *Clean Code:
  A Handbook of Agile Software Craftsmanship* (Prentice Hall, 2008). This
  is the source standard behind [CODE-STANDARDS.md](CODE-STANDARDS.md):
  its section structure (general rules, design, names, functions,
  comments, source structure, tests, code smells) is the checklist that
  document is written against, and the rule-by-rule table there records
  which rules are enforced, which are left to review, and which do not
  apply to a stdlib-heavy Python codebase whose classes are mostly
  dataclasses and exceptions.

  Two of its rules are load-bearing here:

  - Its comment rules (*explain intent*, *clarify*, *warn of
    consequences*) are adopted narrowly here: a comment records only a
    constraint that still binds, which is the canon's *warning of
    consequences*.
    [CODE-STANDARDS.md's comment section](CODE-STANDARDS.md#-the-comment-rules-record-only-what-binds)
    states the rule.
  - Its **code smells** vocabulary (rigidity, fragility, immobility,
    needless complexity, needless repetition, opacity) is adopted
    directly as the review vocabulary, because naming a smell is what
    turns "this feels wrong" into a reviewable claim.

## 🪝 Harness engineering

- **[walkinglabs/awesome-harness-engineering](https://github.com/walkinglabs/awesome-harness-engineering)**:
  a curated list for *harness engineering*: "the practice of shaping
  the environment around AI agents so they can work reliably." That is a
  fair description of what most of this repository is. The
  categories it tracks map onto parts of this project closely enough to be
  worth stating, both as credit and as a reading list for whichever part
  you are about to change:

  | Its category | Where this project does that |
  | --- | --- |
  | Specs, agent files & workflow design | [CLAUDE.md](../CLAUDE.md), [AGENTS.md](../AGENTS.md), `DEVELOPER-AGENTS.md` (git checkout only), `.claude/skills/` |
  | Constraints, guardrails & safe autonomy | The citation gate and its PostToolUse hook; the review layer's rule that it never blocks ([SOUL.md](../SOUL.md)) |
  | Context, memory & working state | The dossier ([DRAFT-ITERATION.md](DRAFT-ITERATION.md)), and [TOKENS.md](TOKENS.md) for what context costs |
  | Evals & observability | The review layer's thirteen aids, including the `agenda` worklist ([AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md)) |
  | Foundations | [SOUL.md](../SOUL.md) and [DESIGN.md](DESIGN.md) |

  The gap that list makes most obvious is **evals**: this project has
  review aids and a gate, and no benchmark suite measuring whether the
  drafting layer is getting better. [PERFORMANCE.md](PERFORMANCE.md)
  measures the deterministic half only, and a parked evaluation-harness
  proposal is the open thread.

- **Four public hook collections**, read together when working out what a
  second `PostToolUse` hook should look like and why the existing
  launcher is not portable, both recorded issues. What each contributed,
  and what was
  refused, is set out in [HOOKS.md](HOOKS.md); in brief:

  | Upstream | Taken | Not taken |
  | --- | --- | --- |
  | [obra/superpowers](https://github.com/obra/superpowers) | The fail-silent contract for a context injection, and the caution that the advisory-context field name differs per host | The polyglot `run-hook.cmd`, which needs shell form and so cannot coexist with exec form |
  | [addyosmani/agent-skills](https://github.com/addyosmani/agent-skills) | The standard-envelope rule, and testing that a hook's payload parses | Its `jq` dependency, against the stdlib-only posture |
  | [shanraisshan/claude-code-best-practice](https://github.com/shanraisshan/claude-code-best-practice) | The survey of hook events, output fields and version-gated options behind this project's `if` and `async` notes | Its per-hook enable/disable config; the gate must not be individually disableable |
  | [affaan-m/ECC](https://github.com/affaan-m/ECC) | The principle that paths are resolved in the interpreter, not in the shell | The dispatcher process, which trades away fault isolation |

  The refusals matter as much as the borrowings. Three of the four are
  fail-silent by design, which is right for what they protect and would be
  a silently inert citation gate if copied across.

### 🪝 Hook architecture as a first-class layer

- **[jcode](https://jcode.sh/docs)**: hooks as shell commands fired at
  turn, session and tool boundaries, alongside skills and memory, rather
  than as an add-on. Read against this repository's own hook layer, it
  surfaced an asymmetry: every registry row was keyed on a write under
  `content/drafts/`, and nothing hooked a change to `chitragupta/`.
  `.claude/hooks/code_standards_hook.py` is the hook that closes it.
  Nothing of jcode's own architecture is adopted: its daemon/client
  split, its semantic skill matching and
  its lane-aware queue all answer questions this project does not have.
- **OpenClaw**: the same observation from the other direction, with hooks on
  gateway events and a four-tier memory stack. Its **heartbeat**, a
  periodic agent turn driven by a checklist, was considered as the
  "driver" the developer loop was said to lack and **rejected on this
  project's own terms**:
  [R3](AUTO-IMPROVEMENT.md#-the-requirements) rules out a mechanism
  aimed at minimising a count, and a timed turn whose job is to find debt
  to pay is a ranked worklist with a clock on it.
  `plans/f-auto-improvement-adoption.md` records why that loop is
  retired.

Both were read as secondary sources (jcode's published documentation,
and third-party write-ups of OpenClaw rather than its own docs), so what
is credited here is the *idea* each made visible, not a claim about
either implementation's detail.

## 🗺 The feature roadmap

Two upstreams behind the synthesis and figure work that
[FEATURE-ROADMAP.md](FEATURE-ROADMAP.md) planned, and two more behind the
figure checks. The first two are Apache-2.0, and **copying from both was
offered and declined**, at a measured cost of roughly one PR. Nothing is
copied from any of them, and every implementation is written here from
scratch.

- **[AkariAsai/OpenScholar](https://github.com/AkariAsai/OpenScholar)**
  (Apache-2.0): "OpenScholar: Synthesizing Scientific Literature with
  Retrieval-Augmented Language Models" (Asai, He, Shao, Shi, Singh,
  Chang, Lo, Soldaini, et al.; arXiv:2411.14199). Four ideas behind the
  roadmap's synthesis half:
  - **Cap passages per source, then truncate**: the ordering is what
    produces source diversity, because dropping one paper's fourth-best
    passage promotes another paper's into the window the drafter sees.
  - **Instruct synthesis across sources explicitly**, rather than a
    paper-by-paper summary, so a paragraph fuses several sources.
  - **A feedback pass before the final artefact**, and the observation
    that its safety guard has to be something other than a length ratio.
  - **Post-hoc citation attribution as a repair pass**: taken chiefly
    as a *negative* result: it is a prompt, not a verifier, which is why
    `review support` is a real entailment check written here rather
    than a port.

  *Not taken:* its positional `[n]` citation numbering, which reorders
  meaning whenever the passage list changes and is the opposite of a
  citekey; its dead code paths; and its import graph, which pulls a GPU
  stack unconditionally.

- **[dwzhu-pku/PaperBanana](https://github.com/dwzhu-pku/PaperBanana)**
  (Apache-2.0), and the Google Research project it forks,
  [PaperVizAgent](https://github.com/google-research/papervizagent):
  a multi-agent framework for academic illustration. Three ideas behind
  the roadmap's figure half:
  - **Commit to a layout metaphor before drawing** (pipeline, layered
    stack, control loop, branching tree, hub-and-spoke), which is the
    idea most likely to fix figure sprawl at its source.
  - **A defect catalogue is more useful than a style guide** for layout.
    Its evaluation rubric, not its style guide, is where the concrete
    layout defects are, and one of them is written for LaTeX
    specifically.
  - **A critique loop's shape**: bounded rounds, a structured payload,
    an explicit "nothing to change" exit, and keeping the last good
    render.

  *Not taken:* image generation itself, and this is the substantive
  refusal. Its own published comparison shows the image route inverting
  a relationship between two series, duplicating a category, and drawing
  a bar taller than its own gridline where the code route was correct
  every time. A generator that draws a bar taller than its value is
  fabricating data, which is the failure this project exists to prevent.
  Its style guide's content is also raster-oriented and does not survive
  translation to TikZ.

- **[cathrynlavery/diagram-design](https://github.com/cathrynlavery/diagram-design)**
  (MIT) and the `update-docs-diagrams` skill in
  [INTO-CPS-Association/DTaaS](https://github.com/INTO-CPS-Association/DTaaS):
  ideas behind the figure checks and the `figure-drawer` skill. What was
  taken from each, and where it landed, is listed in
  [FIGURE-ROADMAP.md](FIGURE-ROADMAP.md#-borrowed-with-attribution).

## 🕸 Topic discovery

Seven upstreams behind [TOPIC-DISCOVERY.md](TOPIC-DISCOVERY.md)'s
design (G5-G9; `plans/g5-topic-discovery.md`). As everywhere in this
file: ideas taken, no text or code copied, and the refusals are as
load-bearing as the borrowings.

- **[HKUDS/MiniRAG](https://github.com/HKUDS/MiniRAG)** (MIT; Fan,
  Wang, Ren and Huang, arXiv:2501.06713): the heterogeneous graph, with
  documents and concepts in one structure so that a single traversal
  answers "which papers" and "which topics relate" together, plus
  topology-based scoring (personalised PageRank from resolved seed
  topics, G7) in place of LLM reasoning at query time. *Not taken:*
  its (S)LM entity extraction at index time (BERTopic and c-TF-IDF
  already supply the concept layer statistically), its LLM
  answer-type prediction at query time, and its Neo4j/PostgreSQL
  backends, all scale or generative machinery a 500-paper corpus does
  not want.
- **[AkariAsai/OpenScholar](https://github.com/AkariAsai/OpenScholar)**
  (Apache-2.0; arXiv:2411.14199), a second borrowing from a repository
  the roadmap section above already credits, this time for its
  *retrieval* half: the bi-encoder-recall-then-cross-encoder-precision
  cascade (G7's rerank tier), candidate-pool union with one scorer as
  the common scale, and capping passages per paper so one long source
  cannot dominate. *Not taken:* its LLM self-feedback loop and post-hoc
  citation attribution (citekeys are structurally guaranteed here, so
  the subsystem solves a problem this project defined away), its
  45M-paper serving infrastructure, and its citation-count prior, which
  needs a live API against a corpus that is deliberately closed.
- **[Marker-Inc-Korea/AutoRAG](https://github.com/Marker-Inc-Korea/AutoRAG)**
  (Apache-2.0), the *archived 1.x tool only*, for the evaluation
  methodology behind G8: a small hand-labelled gold set
  (query -> expected ids), node-wise greedy sweeps, and Recall@k/MRR/
  NDCG per pipeline stage, so every knob change is a measured decision.
  *Not taken:* AutoRAG 2.x entirely (an LLM agent at query time), its
  LLM-generated QA datasets (hand-writing ~40 gold queries is more
  trustworthy at this scale), and the framework itself.
- **[run-llama/llama_index](https://github.com/run-llama/llama_index)**
  (MIT): the fusion-retriever pattern (lexical and dense rankings
  fused by Reciprocal Rank Fusion; Cormack, Clarke and Büttcher, SIGIR
  2009) and the property-graph data model persisted as one JSON store.
  *Not taken:* the framework as a dependency (at this scale RRF and
  the graph store are each a page of code), and every LLM-driven
  retriever beside the borrowed one (synonym expansion, text-to-Cypher,
  multi-query generation).
- **[RUC-NLPIR/FlashRAG](https://github.com/RUC-NLPIR/FlashRAG)** (MIT;
  arXiv:2405.13576): the component taxonomy (retriever / reranker /
  refiner as swappable seams) and, chiefly, the **extractive refiner**:
  compress by *selecting* the most relevant sentences rather than
  generating a summary, which is what `--out`'s verbatim snippets are.
  *Not taken:* every generator, the abstractive and
  perplexity-based refiners, and the iterative LLM pipelines
  (Self-RAG, FLARE, IRCoT).
- **[PrithivirajDamodaran/FlashRank](https://github.com/PrithivirajDamodaran/FlashRank)**
  (Apache-2.0), the licence, so to speak, for G7's precision tier:
  tiny CPU cross-encoders are a legitimate last-mile scorer with no
  generative model and no GPU, and capping the scored pair length is
  the latency lever. *Not taken:* its 7B generative listwise reranker,
  and the package itself: `sentence_transformers.CrossEncoder` is
  already in the enrich group, so borrowing the idea costs zero
  dependencies.
- **[NovaSearch-Team/RAG-Retrieval](https://github.com/NovaSearch-Team/RAG-Retrieval)**
  (MIT): the uniform `score(query, candidates)` seam over
  heterogeneous scorers, and max-score splitting for documents longer
  than an encoder's window (score chunks, pool the best) rather than
  first-512-token truncation. That is a trap the enrich layer had
  already measured and fixed independently
  ([TOPIC-MODELLING.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOPIC-MODELLING.md)
  §4), which is why this
  entry corroborates rather than introduces it. *Not taken:* the whole
  training/distillation stack, since there is no labelled relevance
  data in a personal corpus, and fine-tuning is out of scope.

## 🧱 A local wiki builder, read under GPL-3.0

- **[nashsu/llm_wiki](https://github.com/nashsu/llm_wiki)**: a desktop
  application that ingests documents and builds a linked local wiki from
  them. Read on **2026-09-13** at commit
  **`e8082119649e6a8e1cf85eaf289adcabfdf39d4e`** (2026-08-25), and the
  reading is the reason this entry exists before any of the adaptations
  it lists.

llm_wiki's licence is **GPL-3.0**. GitHub's own
licence detector reports `NOASSERTION` for the repository, which is a
detector artefact rather than a disagreement: the `LICENSE` file is the
GPL-3.0 text with a `Copyright (C) 2024-2026 Yong Su` line prepended, so
it no longer byte-matches the template the detector keys on. Anyone
re-checking this entry will see the mismatch, so it is recorded here
rather than left to be rediscovered as a doubt.

That licence is why this is the most careful entry in the file. This
project is MIT. GPL-3.0 is copyleft, so **no file, function, prompt
string, constant, identifier set or documentation paragraph may move
between the two projects in either direction**, and none has. Every
mechanism below was read as a description of a behaviour and
reimplemented here from scratch, against this project's own artefacts,
tests and layering. Where a borrowed idea arrives with a number attached
upstream, the number is not borrowed with it: this file's standing rule
is that a default is measured on this corpus or it is not a default.

Mechanisms taken **as concept only**:

| Upstream mechanism | Taken here as | Where it is |
| --- | --- | --- |
| A flat title-match bonus added on top of the lexical score | Field-weighted BM25, scoring title and abstract above body | Built; [CONFIG.md](CONFIG.md#-retrieval----bm25s-field-weights-cap-and-floor) |
| Cascade delete: prune a removed source from surviving pages, clean the index, drop dead links | A residue **report** before `sync --remove-stale`'s confirmation prompt: report, never repair | Built; [CLI.md](CLI.md#-what-else-still-references-a-citekey-you-are-about-to-remove) |
| A pure function dividing the context window into named per-section budgets | A deterministic allocator the genre skills call in place of prose budgets | Not built |
| Merging a regenerated page with the existing one | Its *problem*, not its answer: `agenda-reviser` refuses a stale span outright rather than merging into it | Built; R12 in [AUTO-IMPROVEMENT.md](AUTO-IMPROVEMENT.md#-the-requirements) |
| Per-item resolved state, with reopening and a bulk resolve | An acceptance record keyed by an item's existing stable identity, so reopening needs no mechanism of its own | Built; `review agenda --accept` ([CLI.md](CLI.md)) |

Three of those five are adaptations that **invert** what upstream does,
and the inversions are the load-bearing part. Upstream's title bonus is
additive, which does not compose with BM25's scale; the weight here is
multiplicative, so a weight of 1.0 reproduces today's ranking exactly.
Upstream's cascade delete repairs the survivors; pruning a citekey out
of a dossier's `evidence.md` would destroy transcribed evidence, so this
project reports and stops. Upstream merges a regenerated page into an
edited one; a merge has to guess which of two edits wins, and this
project's posture is that the person's own edit wins by default, which
refusal gets for free.

*Not taken, deliberately.* Multi-format ingest (DOCX/EPUB/MOBI/web
clips), the browser clipper, the two-step LLM ingest and deep research
over the open web all break the invariant that a `.bib` export is the
only entrance to this corpus ([SOUL.md](../SOUL.md)). Louvain community
detection is duplication: the merge-tree cut answers the same question
and is already measured
([TOPIC-MODELLING.md](https://github.com/prasadtalasila/chitragupta/blob/main/docs/TOPIC-MODELLING.md)).
Multi-conversation chat and
thinking-block display are interface features for a different product.
A per-task retry counter was declined because `sync_pool`'s
`failure_kind` already encodes the decision a counter would
approximate, and two mechanisms for one question is worse than one.
An **ingest queue persisted to disk**, surviving a restart, was declined
on measurement beside it: the
plan it would restore is re-derived in **0.058s** over this corpus's 642
references, because `ledger_upsert._pdf_identity` trusts an unchanged
`(size, mtime)` rather than re-hashing, and even a worst case that
re-hashes all 497 PDFs costs ~2.2s against the 1h 56m run it was meant to
rescue. A write-once plan also saves nothing at all on the cold
full-corpus parse that motivates it, since the recorded `to_parse` is
then the whole bibliography; and `failure_kind` already governs retry
without it.

*Not from here, despite arriving alongside.* Several retrieval issues
were raised in the same planning
and are **not** llm_wiki adaptations: excluding the reference list
from the index, a passage-level index, caption and table fields, and query
expansion from this corpus's own topic vocabulary. They are recorded
here only so that a later reader does not credit them upstream by
association. Capping passages per paper, which one of them uses, is
already credited above to OpenScholar.

## 🗂 A local knowledge graph, read under AGPL-3.0

- **[basicmachines-co/basic-memory](https://github.com/basicmachines-co/basic-memory)**:
  a local-first memory for LLM agents. It stores plain Markdown notes
  with typed observations and relations, indexes them in SQLite with
  full-text and vector search, and serves them through MCP tools. Its
  README and documentation pages were read on **2026-12-10**, at commit
  **`ad3694e01e547f50ec50cec477b377933471f281`** (2026-12-08). Its
  source code was not read.

Its licence is **AGPL-3.0**, so the llm_wiki rule above applies
unchanged: **no file, function, prompt string, identifier set or
documentation paragraph moves between the two projects**, and every
mechanism below is a concept reimplemented here from scratch.

The finding of the comparison that led here was about scope. A dossier is a
memory of **one** draft, and no surface answered questions across drafts:
where a paper is used, and why one draft kept it while another rejected it.

Mechanisms taken **as concept only**:

| Upstream mechanism | Taken here as | Where it is |
| --- | --- | --- |
| Markdown files stay the source of truth; the index is derived from them | `draft dossier discover` parses every dossier and draft into an in-memory SQLite with FTS5 on each call, then discards it | Built |
| Typed relations between notes | Kept, rejected and cited, read from the dossier's existing `evidence.md`, `rejected.md` and the draft's citations; no new syntax | Built |
| Building context by following a note's relations | The `--paper` and `--draft` views, one hop across every draft | Built |
| MCP tools marked read-only or destructive | Read-only dossier tools for harnesses without hooks | Not built, and not planned |

Two of those are **inversions**. Upstream keeps its index on disk and
runs a file watcher to keep it current. Here the index is rebuilt on
every call: 23 dossiers parse in 0.039 s, so a stored copy would add
staleness, a lock and a rebuild step to save 40 ms. Upstream folds
every relation into one graph and one ranking. Here topic membership
(what the corpus says) and a draft's verdict (what a writer decided)
are never merged into one score, for the same reason the topic graph
keeps its two edge families apart.

*Not taken, deliberately.*

- **Its observation and relation syntax.** Adopting it would mean
  rewriting the dossier format every parser and skill reads, or keeping
  a generated second copy that drifts.
- **Document and conversation import, and cloud sync.** Both break the
  invariant that a `.bib` export is the only entrance to the corpus
  ([SOUL.md](../SOUL.md)).
- **Write tools served over MCP.** They are a second write path that
  the citation gate does not guard ([HARNESS.md](HARNESS.md)).
- **Vector search on by default.** Embeddings stay in the optional
  `enrich` extra, so the default install keeps working without torch.

## 🖼 Image generation

Two upstreams behind the `ai-images` skill and its `gen.py`
(`.claude/skills/ai-images/`). `gen.py` is written from scratch: what
follows is the usage it follows and the model it runs, and no text or
code from either is copied.

- **[huggingface/diffusers](https://github.com/huggingface/diffusers)**
  (Apache-2.0): the calling pattern, which is to load a pipeline by Hub
  id in bfloat16, move it to the device, and call it with a prompt, a
  size and a seeded `torch.Generator`. It is a dependency of the
  `images` extra, never vendored. *Not taken:* its model-specific
  pipeline class (`Flux2KleinPipeline`) in the script itself, because
  `DiffusionPipeline.from_pretrained` resolves it from the Hub id and
  keeps `--model` free to name any diffusers model.
- **[black-forest-labs/FLUX.2-klein-4B](https://huggingface.co/black-forest-labs/FLUX.2-klein-4B)**
  (Apache-2.0, ungated): the default model, and the step-distilled
  settings from its model card's diffusers example, 4 inference steps
  and guidance 1.0, which `gen.py` applies to klein checkpoints that are
  not `base` ones. The weights are fetched at run time into the Hugging
  Face default cache and are not redistributed here. *Not taken:*
  FLUX.2 [dev] and klein 9B, which were gated on 2026-11-26 and whose
  licences differ; the skill names them as needing a token and the
  person's own acceptance, and ships nothing of theirs.

## 🤝 Co-writing support

- **Chakrabarty, Padmakumar, Brahman and Muresan, "Creativity Support in
  the Age of Large Language Models: An Empirical Study Involving
  Professional Writers"** (C&C '24,
  <https://doi.org/10.1145/3635636.3656201>): the co-writing epic
  takes every item from it. **`review retention`** (CW-5, now `review
  authorship`) was the first to ship, the Source cards (CW-4) the second,
  feedback on one section (CW-1) the third, rewriting selected words
  (CW-2) the fourth, style preferences (CW-7) the fifth, and a skeleton
  before the full draft (CW-9) the sixth. The study
  measured how much of the model's text writers kept, first draft and per
  instruction, with Rouge-L recall (§5.3, Fig. 7), and found writers kept
  under 35 % of the first draft in half their stories; its participants
  also felt they went along with the model's narrative rather than
  reinsert themselves (§6.3). Taken: measuring survival of agent text per
  run, and showing a writer where the agent's untouched prose still
  stands.

  *Not taken:* Rouge-L itself. It gives one number per run but cannot
  say which words to tint, and it credits a run with words it inherited.
  `review authorship` records an author for every word as each step
  happens instead, and counts a word as the agent's only when the record
  shows the agent wrote it.

  **The Source cards** (CW-4)
  come from §6.2: a non-fiction writer could not check a fact the model
  generated, because nothing showed where it came from. chitragupta
  already found each citation's passage (`review provenance`) and scored
  it (`review support`), but in reports read away from the text. Taken:
  putting that evidence beside the sentence it supports, in Edit and
  Read view and per line in the CLI, with the cited passage one click
  away and the author's judgement recorded there.

  *Not taken:* a verdict on the citation. The card helps the writer
  check the fact and does not check it for them: it shows the wording
  band and a bare entailment score, never "entailed", and marks the
  lowest scores for a second look rather than failing those under a
  threshold, since `support` is ranked, never banded
  ([REVIEW.md](REVIEW.md#-the-evidence-beside-each-sentence-review-sources)).

  **Feedback on one section** (CW-1)
  comes from §6.1 and §6.2: Get Feedback was the template every writer
  valued, and many wanted it on one section and not the whole story.
  Taken: critique of a section the writer picks, with the writer's own
  words for what to look for, tied to its sentences and acted on in place.

  *Not taken:* free-form feedback as one block of text, and feedback the
  tool keeps. Each comment is a question, a note or a rewrite on one
  sentence, a rewrite may cite only what its section cites, and a comment
  is gone once it is discarded.

  **Rewriting selected words** (CW-2)
  comes from §5.3: nine of the ten outputs writers kept most were rewrites
  of text they had selected. Writers refined them in follow-ups (Table 11)
  and turned the templates into their own (Table 5). Taken: actions on a
  selection, each with an instruction the writer can change or save, and
  follow-ups on the same words.

  *Not taken:* an Elaborate action, which adds text with nothing behind it.
  Add citation cites evidence the draft already keeps instead. A suggestion
  is checked before it is shown, and one that is not accepted is kept
  nowhere.

  **Style preferences** (CW-7) come
  from §7.3, which proposes inferring a writer's preferences from what they
  did before. Taken: counting the style findings a writer dismisses and the
  fixes they apply across drafts, and asking once a choice recurs.

  *Not taken:* applying what was inferred. Nothing holds until the writer
  says Yes, each preference is listed and can be removed, and the writing
  standards win over all of them. No model reads the choices, and the
  rewrites and comments a writer turned down are still kept nowhere.

  **A skeleton before the full draft** (CW-9)
  comes from the same two findings as the measure above: writers kept
  little of a first draft (§5.3), and felt they went along with the
  model's narrative (§6.3). Taken: the author settles which points are
  made, and in what order, before there is prose to go along with.

  *Not taken:* the study's number as a reason to build it. The idea first
  waited for the same measure on this project's own drafts, which was
  never made. Neither does the study test a skeleton: that a stop at the
  points helps rests on one trial, judged by this project's owner.

## 🔑 The rule on borrowing

Stated once, because it is the same rule the pipeline applies to drafts:

**Attribute the idea, and never copy the text.** Where an upstream is
permissively licensed the adaptation is still written from scratch, and
where it is not, as with `academic-research-skills` (CC-BY-NC 4.0),
`llm_wiki` (GPL-3.0) and `basic-memory` (AGPL-3.0), only the concept is
taken and the entry above says so explicitly. The rule held
when it was tested: copying from two permissively-licensed upstreams was
offered for the feature roadmap and declined, at a measured cost of
about one PR. That is
[SOUL.md](../SOUL.md)'s refusal to manufacture support, pointed at this
project's own provenance rather than a draft's.
