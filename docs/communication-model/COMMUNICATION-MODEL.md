# 🧭 What goes into a draft: a semantic knowledge graph, two profiles and a genre

Status: **discussion.** One part has a first form: the read-through as
the reader, from reader cards that a person or an agent writes
([PROFILES.md](../PROFILES.md)). Nothing else here is built. This page
settles concepts and names only; it proposes no files, commands or schemas.
It is written to be read alone: what it needs from other pages and issues
is restated here, and their addresses are in the References.

## 📎 Chitragupta in brief

Chitragupta turns an author's own library of papers into cited drafts.
It has four layers, and each is defined by what it may not do:

| Layer | What it does | Its limit |
| --- | --- | --- |
| **corpus** | parses the papers the bibliography points at, and keeps the ledger of them | uses no language model; the only layer that writes the ledger |
| **enrichment** | deepens the corpus: layout-aware parses, embeddings, topic clusters, a topic graph | optional; nothing in it is generative; no skill runs it; when its output is missing, skills fall back to the plain corpus |
| **drafting** | the genre skills write: survey, thesis chapter, textbook chapter, tutorial, deep-research report, verbatim digest; others outline, revise and assemble books | generative, so it may be wrong; reads the corpus and nothing outside it |
| **review** | review aids answer questions of judgement over a finished draft | reports evidence to the author; never blocks |

This page proposes a fifth, the **graph layer**, between corpus and
drafting.

Two more terms:

- **The citation gate.** The one rule that blocks: no draft leaves with
  a citation key the ledger does not hold.
- **Dossier and outline.** What was decided about one draft, and why:
  its scope, its reader, its outline, what was rejected.

## 🖼 The model

![Diagram: a semantic knowledge graph holding a reader profile, a set
of targets and a path between them; a technique catalogue with a genre
and an author profile as two overlapping selections from it; these and
the corpus feed chitragupta, which writes a draft that is checked
against a checklist](communication-model.png)

Source: [communication-model.drawio](communication-model.drawio).

An author writes a draft to help readers understand concepts,
techniques and technologies that are new to them. Four things specify
that draft:

1. a **semantic knowledge graph** of the subject;
2. a **reader profile**: what one kind of reader already holds on that
   graph;
3. a **genre**, chosen by the author;
4. an **author profile**: a named way of telling a technical story, which
   the author chooses.

The author also names the **targets**: the part of the graph this draft
must communicate. Chitragupta takes these, with the corpus as its
source of knowledge, and produces a draft that satisfies the
**checklist** they imply.

The model started from this sketch:

![Hand sketch: a blob labelled "concept map / mind map" of a student or
domain expert, a dashed blob labelled "learning journey" that starts
inside it and leaves it, and an arrow to a target labelled "new concept,
new technique, new technology"](learning-journey-sketch.jpg)

## 🏷 The terms

| Term | Meaning |
| --- | --- |
| **element** | one concept, technique or technology |
| **statement** | something said about elements: a claim, a position, a finding or a gap, with its source |
| **semantic knowledge graph** | the elements of a subject and the typed relations between them |
| **reader profile** | one kind of reader: which elements they hold, at one of two grades, and what they are likely to get wrong |
| **targets** | the elements and statements the author sets out to communicate in this draft |
| **path** | the route through the graph from what the reader holds to the targets |
| **technique catalogue** | every technique of narrator, arc, thread, explanation and rhythm there is to choose from |
| **genre** | the kind of document: rules and defaults over the catalogue |
| **author profile** | a named way of writing: a selection from the catalogue. It is not a person |
| **author's habits** | one author's measured style, and the preferences they said yes to |
| **narrative profile** | an author profile learnt from example works, instead of chosen by hand |
| **draft** | the prose that narrates the path, in the genre, as the author would tell it |
| **checklist** | the qualitative and quantitative checks a draft must satisfy |

## 🕸 The semantic knowledge graph

Known and new elements are not a list. A technique applies a concept, a
technology implements a technique, and one concept needs another before
it makes sense. Those relations are what make an order of explanation
right or wrong.

- **Nodes are elements**, of three kinds: concept, technique,
  technology. These are subject matter. They exist in the field whether
  or not anyone writes this draft, and a reader can hold them.
- **Statements are attached to elements.** A claim, a position, a
  finding or a gap is something *said about* elements, and it carries
  its source. "Technique G outperforms technique B on small corpora" is
  a claim about two elements. A statement is argued or reported; a
  reader does not "know of" it as they know of a technique.
- **Relations are typed**: for example *requires*, *applies*,
  *implements*, *part of*. Only *requires* decides order.
- **One graph, many drafts.** The graph describes the subject, not a
  document. Every draft and every reader profile in a project refers
  to the same graph.
- **Not the topic graph.** The topic graph relates *papers and topics*
  by overlap. The semantic knowledge graph relates *ideas* by meaning.

The three element kinds are common to every genre. Which statements a
draft must deliver is genre-specific: a thesis chapter its claim, a
deep-research report the positions, a survey the gaps.

### How the graph is built

**Decided:** one graph for the whole corpus is preferred. Chitragupta
builds it and the author corrects it. It is optional, and it must not
block anything chitragupta does today.

- **Built by a layer of its own**, the graph layer
  ([below](#where-the-graph-is-placed)). Like enrichment, it is
  something the author chooses to run. With no graph, every genre
  behaves as it does today.
- **First build.** Every parsed paper contributes elements, relations
  and statements. This is the expensive step, so it is priced before it
  runs.
- **Incremental after that.** A paper added to the ledger adds its
  contribution. A paper removed, or parsed again, withdraws its old
  contribution first. A relation that no remaining paper supports is
  withdrawn with it, unless the author accepted it by hand.
- **A model may propose relations.** Each is marked as proposed until
  the author accepts it.
- **A draft reads only part of it**: the targets and what they depend
  on.

What feeds the build, ranked by how much it can be trusted:

| Rank | Source | What it gives | What it cannot give |
| --- | --- | --- | --- |
| 1 | **Keywords, topics and section headings** already extracted from the corpus | candidate elements, with no model call | typed relations; overlap cannot say which element requires which |
| 2 | **Extraction from each paper by a model**: entities and relations per document, merged across the corpus, each kept with its paper and passage | typed relations and statements, traceable to a source | certainty; a model wrote it, so it is offered and the author accepts or rejects |
| 3 | **The reference-manager import**: collections, and where the library has them, tags, notes and links between items | the author's own grouping of the field, as seed elements | anything inside a PDF, and so any relation |
| 4 | **The citation graph and publication dates** | hints for *requires*: an idea usually precedes what cites it | a reliable relation; a citation is not a prerequisite |

### Where the graph is placed

**Decided:** in a **graph layer** of its own, between the corpus layer
and the drafting layer. The drafting layer may consult both.

| | The graph layer |
| --- | --- |
| **Reads** | the corpus, and what enrichment produced where that exists |
| **Writes** | the semantic knowledge graph, and nothing else. It never writes the ledger |
| **May use a model** | yes, to propose relations and statements. That is why it cannot be part of the corpus layer, which uses no model, or of enrichment, where nothing is generative |
| **Is read by** | the drafting layer, which reads it as it reads the corpus and does not change it |
| **Is optional** | yes. With no graph, drafting consults the corpus alone |

Three consequences follow.

- **The four layers become five.** The pages that state the layer
  contract need amending when this is built.
- **A generative layer now sits upstream of drafting.** The citation
  gate still stands between every draft and the reader, and the graph
  supplies no citation keys: it names a paper only by the key the
  ledger already holds. The layer also needs a guard of its own. The
  suggestion: it refuses to write a relation whose source passage it
  cannot find, or whose passage does not name both elements. That is a
  build refusing to write a wrong file, not a second gate.
- **How the author accepts many proposed relations** without reading
  each one is part of this layer's design. It is to be learnt from
  prior work on building knowledge graphs, and is not settled here.

Two lessons from retrieval frameworks that use semantic graphs:

- **SemRAG** builds a corpus-wide graph: entities as nodes, relations
  as edges, communities of related nodes arranged in a hierarchy, and a
  model-written summary of each community. Its authors report that
  construction is slow. The hierarchy is worth borrowing: a coarse
  level suits an expert's profile and a fine level a student's. The
  cost is the reason for incremental updates.
- **SeCon-RAG** extracts, for each document, its entities, a
  one-sentence intent and the relations between entity pairs, and uses
  them to drop documents that conflict. The lesson is the conflict
  check: when two papers give incompatible relations for the same
  elements, the graph records the disagreement and shows it to the
  author. It does not pick a side.

Three properties should hold, as they do for the topic graph: every
relation names the papers it rests on; a proposed relation stays marked
until accepted; and the graph is stamped against the corpus, so that it
is never silently out of date.

## 👤 Reader profiles

A reader profile is the graph as one kind of reader holds it, with what
else the writer must know about that reader.

### What it holds

Today a dossier records its reader as free text. A revision cannot tell
from that what the reader is assumed to know, as distinct from what
they want to do. The profile separates them.

| Part | What it records |
| --- | --- |
| **Background** | who this reader is: their field, their year or role |
| **Already knows** | the elements they hold, in two grades: the reader **works with** an element (it can be used without a recap) or **knows of** it (it needs a recap before it is built on). An element not listed is new to them |
| **Wants to do with it** | what they will use the document for |
| **Special needs** | anything that constrains how they read |
| **Diagnostic questions** | two questions this reader should be able to answer. A real reader who cannot is not this reader |
| **Ruled out** | the readers this draft is *not* for, and where they should look instead |
| **Expected misconceptions** | a table: an id, the misconception, and where the draft confronts it |

The four fields, the diagnostic questions and the ruled-out line come
from lesson design (Wilson's learner personas; the Carpentries on
identifying a target audience). With no graph, "already knows" is a
plain list. With one, it is a marking of the graph's elements.

"Reader" is the general word; a learner is the reader of a teaching
genre. "Profile" is preferred to "persona": a persona is a named,
imagined person, which is one way to present a profile.

### How it is used

- **A project has several profiles; a draft has exactly one.** A
  second-year student, a practising engineer and a thesis examiner are
  three profiles over one graph.
- **It sets the start of the path** and decides where a recap or a
  worked example is needed.
- **Misconceptions tell the draft what to confront.** Each row names
  the place that confronts it, so a row with no place is unfinished
  work. In the teaching genres they also suggest wrong answers for
  self-check questions. The existing rule stays: a wrong answer is
  allowed only if a sentence in the same section rebuts it.
- **A read-through as the reader.** On request, a finished draft in any
  genre is read by a model of this reader. Each finding is anchored to
  a sentence and has a stable id, so it can be shown in the margin
  beside the draft and referred to later. Optionally, any of four
  independent reviewers also read it, each with one lens (domain
  accuracy, rigour of method, clarity and completeness, devil's
  advocate) and none seeing another's critique. A read-through is
  advisory: it changes no text, gives no score and blocks nothing.

An example of what a read-through reports:

```text
[reader: 3rd-year mechanical engineering, no control theory]
  §2 ¶3  "state estimator" is used before §4 explains it. I stopped here.
  §5     Exercise 3 needs a Kalman gain; nothing in the chapter derives one.
```

Both findings are about elements: one used before it is introduced, one
never introduced. With a graph, the quantitative checks catch these
before the read-through does, and the read-through is left with what
only a reader can judge.

The read-through rests on a study of trained writers working with
a language model. The model helped most when it critiqued a draft or
rewrote a passage the writer chose, and least as a source of ideas. Its
authors suggest modelling a human reader as the next improvement.

**Two things this page changes, and one it does not.**

- *Changed:* the read-through was proposed as something that reads a
  finished draft and has no say in how drafts are written. Here the
  same profile also shapes the draft, by setting where the path starts.
- *Changed:* the persona and the misconceptions table were proposed for
  textbook chapters only. Here every genre has a reader profile.
- *Not revived:* the persona was first proposed together with
  *backward design*, a drafting order of objectives, then exercises
  with solutions, then worked examples, then prose. The owner declined
  that order on 7 December 2026, and it stays declined.

## ✍ What the author decides

The author makes four choices. Each is set for one draft, or once for a
book and inherited by its units.

1. **Targets**: which elements and statements to communicate.
2. **Reader profile**: who the draft is for.
3. **Genre**: what kind of document carries it.
4. **Preferences for this draft or book**: whether the semantic
   knowledge graph is used, which quantitative and qualitative checks
   apply, and whether the opening, order and ending come from the
   writing standards or from a narrative profile.

The same targets for a different profile give a different draft; so do
the same targets and profile in a different genre.

These preferences are not the author profile. An author profile is a way
of writing that any draft can choose. The preferences say what this
draft or book should use.

## 🧰 The technique catalogue, the genre and the author profile

There is **one catalogue of techniques**, and two selections from it:

| | What it is | How it selects | Whose |
| --- | --- | --- | --- |
| **technique catalogue** | every technique available | does not select | the project's |
| **genre** | rules and defaults over the catalogue | *must*, *must not*, and *unless told otherwise* | the genre's, the same for every author |
| **author profile** | a named way of writing | *prefers* and *avoids*, with a place and a note for each | whoever chooses it; each profile lists the genres it suits |

An author profile is therefore a specific collection drawn from the
catalogue, and [exists today](../AUTHOR-PROFILES.md). How long the
sentences run and how often the reader is addressed are the author's
habits, and are kept apart from it.

**Precedence: genre, then reader profile, then author profile.** The
genre's rules come first. The reader profile then decides what the
reader needs. The author's preferences choose among what is still open.
An author who likes digressions gets none in a tutorial.

### The families of technique

The sketch's labels (story structure, exposition style, narrative
style, communication theory, pedagogy technique) named fields of study.
These names say what can be *observed in a text*. They come from nine
trial narrative profiles made for this project.

| Family | Replaces | What it records | Examples |
| --- | --- | --- | --- |
| **narrator** | narrative style | who speaks (the author, a persona or an invented character), to whom, and by what right | a teacher guiding a newcomer; two authors who say "we" and never "I"; a reader addressed by their future job |
| **arc** | story structure | the order of beats, at the scale of the work, the chapter and the section | hook, question, other thinkers, mechanism, verdict, doubt, hand-over; or need, obvious answer, flaw, repair, price |
| **thread** | story structure | what returns, changed: an example, a person, an image, a word | one small system described six ways across six chapters; a word whose value has changed by the end |
| **way of explaining** | exposition style, pedagogy technique | how one idea is got across | experience, then mechanism, then term; a specimen before its definition; an analogy with its limit stated; a step left open and collected as an exercise |
| **rhythm** | narration style | what can be counted | sentence length, short sentences, questions, "I", "we" and "you" per 1,000 words |

Communication theory is not a family. It is the reasoning behind a
choice among these: what this reader holds decides which narrator, arc
and way of explaining will work.

The teaching genres add one family: **exercises**, meaning how practice
is tied to the text. For example, a problem names the passage it rests
on, and changes one thing in a figure the reader has already studied.

### What a genre fixes

| Genre | Arc | Content density | Mode |
| --- | --- | --- | --- |
| survey | a taxonomy of the field, and its gaps | a citation on every claim | describing and comparing |
| thesis chapter | an argument toward a claim | a citation on every claim | arguing, to an adversarial reader |
| textbook chapter | objectives, explanation, worked examples, exercises | sparse citations; a limit on new terms | explaining; digressions into *why* are welcome |
| tutorial | steps to a working result | citations in the closing section only | guiding; explanation is kept out |
| deep-research report | perspectives set side by side, then reconciled | a citation on every claim | weighing and reconciling |
| verbatim digest | the sources' own words, selected and ordered | a citation on every copied run | none of the author's own |

A genre's **rules** cannot be overridden: citation density, and what
counts as a fault. Its **defaults** are the opening, the order and the
ending it uses when nobody says otherwise.

**Decided:** the writing standards are the default. An author may
choose, as a preference for a draft or book, to take the opening, order
and ending from a narrative profile instead. The genre's rules still
win either way.

## 🖋 Author profiles and narrative profiles

Three things describe a way of writing. An author profile is chosen from the
catalogue, or learnt from example works, and only the first way exists today.
The author's habits are their own, and exist today too.

| What | Learnt from | Holds |
| --- | --- | --- |
| **measured style** | the author's own papers | sentence length, share of passive sentences, "we" per paragraph, heading case |
| **preferences** | the style findings the author dismissed or fixed, counted across drafts, each applied only after a Yes | words to stop reporting, rewrites to prefer |
| **narrative profile**, not built | example works the author names, which may be another writer's | narrator, arcs, threads, ways of explaining, rhythm |

### What a narrative profile is

A description of how a writer structures a technical story, so that a
draft can borrow the structure without copying the wording. It is
optional: with none, every genre behaves as it does today.

1. **Label the beats.** For each example work, a model labels what each
   paragraph or section does. Code counts the sequences.
2. **Compare.** Report which patterns differ from a comparison set,
   such as the rest of the corpus. With no comparison set, say that
   distinctiveness is not established.
3. **Write the profile** in the model's own words: narrator, arcs,
   threads, ways of explaining, rhythm, and where the habits clash with
   the project's writing standards. It is checked for runs of eight
   words copied from the work.
4. **Use it when outlining**, where narrative is decided, and only
   when the author has selected it for the draft or book. It is not a
   sentence-level rewrite.
5. **Compare the draft.** Label the draft the same way and show the
   differences for a person to judge. No score and no gate.

**Decided, about example works:**

- Every example work must be in the ledger: in the bibliography and
  parsed. A book outside the ledger cannot be one.
- A profile needs at least three works from the same area.
- Co-authored works are accepted. The trials show what such a profile
  is evidence of: the work's arcs and threads, not either author's
  habits.

### What the trials taught

| Lesson | Consequence for a profile |
| --- | --- |
| One work is not enough: an opening that looked like the author's habit belonged to one book | Use several works, and keep two layers: habits that recur (narrator, rhythm, use of examples) and choices that vary with purpose (stance, hook, where the claim is placed). The author picks among the second |
| A second author changed the result: dry humour and everyday comparisons were in every book read | State the comparison set, or say there was none |
| Genre, period, length and the number of authors change together | Name a profile after the work, or a kind of work, not after a person |
| Three chapters contradicted what the first chapter suggested | Read the whole work, including code, boxes and exercises |
| A book's announced running example never returned; another did, across six chapters | Count returns. Do not trust the introduction |
| One narrator was an invented character whose opinions were not the author's | Record first who is speaking |
| One book's two halves differed more than any two books did | Count exposition, narration, dialogue, boxes and exercises separately |
| Average sentence length was nearly equal in books that sound nothing alike | Do not rely on it. Small counts, such as sentences opening with "But", separate books better |
| Revised editions leave pointers to text that has gone | Treat such seams as faults to avoid, not habits to copy |
| "Witty" cannot be followed; a list of forms, targets and places can | Describe humour as moves, and mark what is dated |

### What only the author can supply

- **True material.** An anecdote, an opinion, a verdict on a standard,
  a first-hand memory, a prediction. Where a profile calls for one,
  chitragupta asks for it or leaves a marked gap. It never invents one.
- **Open fiction** is different. A plainly invented scene may be
  drafted, if the draft presents it as fiction and no evidence rests on
  it.
- **Standing.** Some effects work only because the narrator has earned
  them: ranking other people's work, or dismissing one's own. A profile
  marks which moves need that, so that a new author does not borrow a
  tone of authority they have not earned. The structure can be
  borrowed; the standing cannot.

## 🛤 The path, and the draft that narrates it

- **The path** is the route through the graph from elements the reader
  holds to the targets. It usually passes through elements that are new
  to the reader but are not targets: the stepping stones.
- **The draft** narrates the path. Each part of the draft introduces
  elements, and each new element rests on one the reader already has
  or one the draft introduced earlier.

A stronger reader profile shortens the path; it does not change the
targets.

## ✅ The checklist

Each input contributes checks. Some are common to every genre and some
are genre-specific.

| Source | Example check | Kind |
| --- | --- | --- |
| graph | no element is used before it is introduced | quantitative |
| graph | every new element rests on a known or earlier one | quantitative |
| targets | every target is communicated | quantitative |
| reader profile | an element the reader only knows of is recapped before use | quantitative |
| reader profile | read as this reader, each target is understood | qualitative |
| genre (specific) | textbook: every objective is exercised, and every section has an exercise; tutorial: the lesson runs; survey: a section draws on more than one source | quantitative |
| genre | the genre's rule on explanation is kept | qualitative |
| author profile | measured habits fall within the author's range | quantitative |
| author profile | every thread the draft announces returns, and every promise of a later treatment is kept | quantitative |
| author profile | no marked gap for the author's own material is left unfilled | quantitative |
| author profile | the draft's beats follow the adopted arc | qualitative |

### Which checks stop a draft

Chitragupta already has a rule for this: *which side a check falls on
is decided by what it is measured against, not by how decidable its
answer is*. The gate measures a citation key against the ledger, which
is ground truth. Every check above is measured against a graph, a
profile or a declared target, each of which can itself be wrong.
**Decided:** three tiers.

| Tier | Which checks | Behaviour |
| --- | --- | --- |
| **gate** | the citation gate, and nothing new | blocks |
| **validator** | the quantitative checks | always run; an unmet check loops back to drafting without asking; whatever is still unmet is named to the author, who repairs it or dismisses it with a reason; three outcomes: met, unmet, unverifiable |
| **sensor** | the qualitative checks | run on request or by the skill; report evidence, feed the review agenda, never block |

So no new check stops a draft. What is guaranteed is that each
validator ran and that its result was seen, not that it was obeyed. A
dismissal is recorded, and one made repeatedly becomes a proposal to
change a profile, as style preferences already do.

Which validators and sensors apply to a draft is the author's
preference, set for the draft or for its book.

## 🏛 Chitragupta as a governed environment

![Diagram: three columns. Modeling lists the ledger, dossier, genre,
semantic knowledge graph, reader profile and targets, and author
profile. Generative work shows genre skills producing a draft.
Alignment lists constraints, the gate, validators, sensors and the
author's accountable decision. A band beneath shows governance
conversion and drift](governed-environment.png)

Source: [governed-environment.drawio](governed-environment.drawio).

Davis's paper on model-based agentic software engineering (MAGE) argues
that trustworthy work by agents depends on the environment around them
more than on their capability. That environment has two halves:
**modeling**, which makes explicit the smallest model that answers a
question, and **alignment**, which gives settled obligations force
through constraints, sensors, validators and gates. Chitragupta is
already such an environment for writing. This page adds models to one
half and checks to the other.

The paper is theory-building, with a research agenda. Its authors say
their reported figures are not causal evidence, so what follows is a
way of organising this proposal, not proof that it will work.

| Lesson from the paper | What it means here |
| --- | --- |
| A model is the *smallest purposeful* reduction that answers a question | Each model names its question (second figure). The graph is corpus-wide, but a draft reads only the part around its targets. Two grades of competence, not five |
| Prompts and skills are guidance; a rule binds only when a constraint, validator, gate or accountable decision gives it consequence | A genre's rules and a profile written only into a skill are advice. Each checklist item must name its tier |
| An obligation is authoritative only when its meaning is settled and evidence can check it | Quantitative checks are validators. Qualitative ones are not settled enough, so they stay sensors and the author decides |
| The *semantic gap*: the distance between where an obligation arises and where it can be judged | "The reader understands the target" arises in a reader's head and is judged only by a read-through. Say so beside each such check |
| *Governance conversion*: recurring judgment becomes a model or a control | Repeated dismissals propose a change to the author profile; repeated read-through failures add a misconception to the reader profile; repeated reordering proposes a *requires* relation |
| *Engineering capital*: structure that lowers later cost through reuse | The graph and the profiles serve every later draft in the project |
| Stale or irrelevant models erode the benefit | The graph follows the corpus and the ledger. When the graph or a profile changes, drafts that used it are marked stale and the revising skills are offered the affected parts |
| More artifacts do not make a better environment | Judge each addition on four counts the paper names: representation quality, obligation coverage, coherence and economy |
| The human keeps authority over consequential decisions and sets acceptance criteria | The author accepts proposed relations, sets the targets and approves both profiles |
| Producing and reviewing can be separate agents | The read-through as the reader is done by an agent that did not write the draft |

**Where to start** follows the paper's matrix of how much work exists
against how settled the intent is:

| | Targets uncertain | Targets settled |
| --- | --- | --- |
| **No draft yet** | explore: a skeleton shows a candidate path | model early: targets and profile before prose |
| **A draft exists** | recover the path from the draft, then explore | recover the path, reconcile it with the graph, then check |

## ⚙ What chitragupta does

Given the semantic knowledge graph, a reader profile, a genre, an
author profile, the targets and the corpus, chitragupta:

1. finds the path from the reader profile to the targets;
2. selects techniques: the genre's rules, then what the reader needs,
   then the author's preferences;
3. writes the draft along the path, drawing its knowledge from the
   corpus and citing only what the ledger holds, and asks the author
   for any material only the author can supply;
4. runs the checklist, revises until the validators are met or names
   the unmet ones to the author, and reports what the sensors found.

This holds for every genre skill. The revising skills re-run step 4
after a change; the skeleton skills stop after step 1 and show the
path; the book skill treats what earlier units communicated as part of
the reader profile for later ones.

### Every part is optional

Nothing here may block what chitragupta does today. Each part adds
something when present and costs nothing when absent.

| Present | What the author gains |
| --- | --- |
| nothing new | today's behaviour, unchanged |
| a reader profile | the read-through as the reader; misconceptions to confront; recaps where the profile asks for them |
| and a semantic knowledge graph, where the author's preferences ask for it | a path, and the checks on order, anchoring and targets |
| and an author profile with a narrative profile | an outline that follows the adopted arc, and the checks on threads and beats |

A check whose input is missing reports *unverifiable*. It is never
counted as unmet.

## 🗳 Decided so far

| Question | Decision |
| --- | --- |
| Element kinds | Three kinds in the graph; claims, positions, findings and gaps are statements attached to elements |
| Building the graph | Corpus-wide is preferred, then incremental with changes in the corpus and the ledger; optional, and never blocking what exists today |
| Placing the graph | A graph layer between the corpus and drafting layers; drafting may consult both |
| Relations proposed by a model | Allowed, in the graph layer, marked as proposed until the author accepts |
| Using the graph and the checks | The author's preference, set for a draft or a book |
| Tiers of check | Gate (the citation gate only), validator, sensor; no new check blocks |
| Genre defaults | The writing standards are the default; a narrative profile may supply the opening, order and ending when the author selects it |
| Example works for a narrative profile | In the ledger; at least three from the same area; co-authored works accepted |
| Grades of competence | Two for now: works with, knows of |
| Reader profiles per draft | One |
| Precedence | Genre, then reader profile, then author profile |
| Technique families | Narrator, arc, thread, way of explaining, rhythm; exercises for teaching genres |
| Earlier proposals folded in | The learner persona and misconceptions table, and the read-through as the reader, become parts of the reader profile; exercises-before-prose stays declined |

## 💬 Why these names

- **semantic knowledge graph**: the accurate name for typed elements
  joined by typed relations, and the term the retrieval literature
  uses. It is distinct from the topic graph (papers and topics, by
  overlap) and the citation graph (papers, by reference).
- **statement**: keeps what is *said about* the subject apart from the
  subject, so that "requires" and the two grades keep one meaning.
- **reader profile**, not persona: it pairs with "author profile".
- **path**, not gap or bridge: it is a route on the graph, it has an
  order, and it can be drawn.
- **technique catalogue**, not repertoire: a catalogue is everything
  available. A repertoire is what one performer draws on.
- **narrator, arc, thread, way of explaining, rhythm**: the words the
  trial narrative profiles settled on, because each names something a
  reader can point to in a text.
- **checklist**, with **gate, validator, sensor** for its tiers: the
  first is the page's own; the three tiers are the MAGE paper's terms
  and match the split chitragupta already has.

Words avoided, because the project already uses them: ground and
grounding (a claim tied to the corpus), passage (a parsed span of a
paper), topic (a node of the topic graph), item (a ledger entry) and
unit (a part of a book).

## ❓ Open questions

1. Is the suggested guard for the graph layer right: no relation is
   written unless its source passage exists and names both elements?
2. Do a draft's preferences override its book's, or only fill in what
   the book left unset?
3. Which checks are on when the author has set no preference: all that
   have their inputs, or none?
4. "Works with" and "knows of" are the two grades for now. What would
   show that a third is needed?

Deferred to the design of the graph layer, to be learnt from prior
work: how an author accepts many proposed relations at the first build.

## 📚 Reading: one book per concept

For the whole idea:

- *How Learning Works* (Lovett et al., 2nd ed.): covers prior
  knowledge, how experts and novices organise knowledge, and goals.
- *Teaching Tech Together* (Greg Wilson): designs lessons from concept
  maps and learner personas, the closest match to the sketch.

One per concept:

- **Concept map:** Novak, *Learning, Creating, and Using Knowledge*
- **Objectives and outcomes:** Anderson & Krathwohl, *A Taxonomy for
  Learning, Teaching, and Assessing*
- **Learning journey:** van Merriënboer & Kirschner, *Ten Steps to
  Complex Learning*
- **Pedagogy technique:** Sweller, Ayres & Kalyuga, *Cognitive Load
  Theory* (its expertise reversal effect is the student/expert split)
- **Story structure:** Olson, *Houston, We Have a Narrative*
- **Exposition style:** Williams & Bizup, *Style: Lessons in Clarity
  and Grace* (old-before-new information flow)
- **Communication theory:** Clark, *Using Language* (common ground,
  which is the overlap of the two blobs)

## 📜 Licence

- **Books and papers.** Only ideas transfer: no verb tables, figures,
  prompts or prose. Wilson's book is CC BY-NC 4.0 in its online
  edition; the non-commercial clause is incompatible with this
  repository's MIT licence. The Carpentries' training is CC BY 4.0,
  which allows reuse with attribution, but nothing is copied from it
  either. The other books are all rights reserved. No code or prompt from
  SemRAG or SeCon-RAG is used, and any later reuse must check each
  project's own licence first.
- **Narrative profiles.** A profile is written in the model's own
  words, is checked for copied eight-word runs, and includes no text
  from its example work. The trial works ranged from public domain,
  through non-commercial and no-derivatives Creative Commons licences,
  to all rights reserved. Whether a description of a work's structure
  may be redistributed under MIT when the work forbids derivatives is a
  legal question that is not settled. Until it is, the repository holds a
  page for four works only: two that are out of copyright where their
  editions say so, and two whose Creative Commons licences allow
  adaptation, one of them for non-commercial use. The profiles of the
  other works stay in the author's own project.
- **Diagrams.** The two diagrams and their draw.io sources are original
  to this page and can ship under the repository's licence. The second
  uses three terms from the MAGE paper and says so.

Each borrowing gets an entry in the project's record of inspirations.

## 🔖 References

Books and papers are cited in full because none is in the ledger, so
none has a citation key. Three books per concept; the first in each
group is the one named above. Editions and publishers are from memory
and should be checked before this page is merged.

### Issues this page draws on

- Backward design, a learner persona and an expected-misconceptions
  table (roadmap item TB-3; closed, not planned).
  <https://github.com/prasadtalasila/chitragupta/issues/1131>
- A read-through of a finished draft by a model of its reader (roadmap
  item CW-8; closed, built with reader cards instead).
  <https://github.com/prasadtalasila/chitragupta/issues/1490>
- Narrative profiles, with nine trial extractions (open).
  <https://github.com/prasadtalasila/chitragupta/issues/1583>

### Papers

- Davis, J. C. *Model-based agentic software engineering (MAGE)*.
  Preprint; exact title, co-authors and year to be checked.
  <https://davisjam.github.io/model-based-agentic-software-engineering/resources/writings/Davis-MAGE-arXiv.pdf>
- Zhong, K., Suleiman, B., Chen, S. and Erradi, A. (2025). *SemRAG:
  Semantic Knowledge-Augmented RAG for Improved Question-Answering*.
  arXiv:2507.21110.
- Si, X., Zhu, M., Qin, S., Yu, L., Zhang, L., Liu, S., Li, X.,
  Duan, R., Liu, Y. and Jia, X. (2025). *SeCon-RAG: A Two-Stage
  Semantic Filtering and Conflict-Free Framework for Trustworthy RAG*.
  NeurIPS 2025.
- Chakrabarty, T., Padmakumar, V., Brahman, F. and Muresan, S. (2024).
  A study of trained writers co-writing with a language model.
  Creativity and Cognition (C&C '24); exact title to be checked. Its
  section 7.3 suggests modelling a human reader.
  <https://doi.org/10.1145/3635636.3656201>

### Lesson design

- Wilson, G. *Teaching Tech Together*, online edition: "A Lesson Design
  Process", "Learner Personas", "Mental Models". CC BY-NC 4.0.
  <https://teachtogether.tech/>
- The Carpentries. *Lesson Development Training*: "Identifying Your
  Target Audience", "Designing Exercises". CC BY 4.0.
  <https://carpentries.github.io/lesson-development-training/>

### Whole idea

- Lovett, M. C., Bridges, M. W., DiPietro, M., Ambrose, S. A. and
  Norman, M. K. (2023). *How Learning Works: Eight Research-Based
  Principles for Smart Teaching* (2nd ed.). Jossey-Bass.
- Wilson, G. (2019). *Teaching Tech Together*. CRC Press.

### Concept map and mind map

- Novak, J. D. (2010). *Learning, Creating, and Using Knowledge:
  Concept Maps as Facilitative Tools in Schools and Corporations*
  (2nd ed.). Routledge.
- Novak, J. D. and Gowin, D. B. (1984). *Learning How to Learn*.
  Cambridge University Press.
- Buzan, T. and Buzan, B. (1993). *The Mind Map Book*. BBC Books.

### Learning objectives and outcomes

- Anderson, L. W. and Krathwohl, D. R. (eds.) (2001). *A Taxonomy for
  Learning, Teaching, and Assessing: A Revision of Bloom's Taxonomy of
  Educational Objectives*. Longman.
- Biggs, J. and Tang, C. (2011). *Teaching for Quality Learning at
  University* (4th ed.). Open University Press.
- Mager, R. F. (1997). *Preparing Instructional Objectives* (3rd ed.).
  Center for Effective Performance.

### Learning journey

- van Merriënboer, J. J. G. and Kirschner, P. A. (2018). *Ten Steps to
  Complex Learning* (3rd ed.). Routledge.
- Wiggins, G. and McTighe, J. (2005). *Understanding by Design*
  (2nd ed.). ASCD. Its backward design is the drafting order this
  project declined; listed for the sequencing argument only.
- Bruner, J. S. (1960). *The Process of Education*. Harvard University
  Press.

### Pedagogy technique

- Sweller, J., Ayres, P. and Kalyuga, S. (2011). *Cognitive Load
  Theory*. Springer.
- Brown, P. C., Roediger, H. L. and McDaniel, M. A. (2014). *Make It
  Stick: The Science of Successful Learning*. Harvard University Press.
- Clark, R. C. and Mayer, R. E. (2016). *e-Learning and the Science of
  Instruction* (4th ed.). Wiley.

### Story structure

- Olson, R. (2015). *Houston, We Have a Narrative: Why Science Needs
  Story*. University of Chicago Press.
- Schimel, J. (2012). *Writing Science: How to Write Papers That Get
  Cited and Proposals That Get Funded*. Oxford University Press.
- McKee, R. (1997). *Story: Substance, Structure, Style and the
  Principles of Screenwriting*. ReganBooks.

### Exposition and narrative style

- Williams, J. M. and Bizup, J. (2017). *Style: Lessons in Clarity and
  Grace* (12th ed.). Pearson.
- Pinker, S. (2014). *The Sense of Style*. Viking.
- Sword, H. (2012). *Stylish Academic Writing*. Harvard University
  Press.

### Communication theory

- Clark, H. H. (1996). *Using Language*. Cambridge University Press.
- Sperber, D. and Wilson, D. (1995). *Relevance: Communication and
  Cognition* (2nd ed.). Blackwell.
- Grice, P. (1989). *Studies in the Way of Words*. Harvard University
  Press.
