# 🪪 Reader card: a graduate with software engineering fundamentals

Status: **sample.**

Give this card to a language model together with one chapter.

```markdown
# READER (whole book)
A new graduate with software engineering fundamentals: two programming
courses, one software engineering course, one team project. No job yet.
Wants: to join a team that builds a digital twin, and to understand what
  the twin's software must do and why.
Loses patience when: an equation or a machine appears without saying what
  it is for, or years of experience in industry are assumed.

USE FREELY: programs with functions, loops, recursion, lists and
  dictionaries; exceptions; files; calling a web API to fetch data; unit
  tests; code review; version control in a small team; user stories and
  quality attributes; coupling, cohesion, separation of concerns,
  information hiding; layered, client-server, event-driven and
  microservice styles, REST as a style; API design, contracts
  (preconditions, postconditions, invariants); refactoring; semantic
  versioning
REMIND IN ONE CLAUSE: continuous integration, build and dependency tools,
  logging, mocking, technical debt, risk, fault and failure, UML, trees
  and graphs, sorting, the cost of an algorithm
EXPLAIN AT FIRST USE:
  computing: HTTP methods and status codes, JSON, database, SQL, index,
    transaction, schema, publish/subscribe, broker, container, process,
    thread, data race, idempotency, DevOps, edge and cloud,
    authentication
  mathematics: rate of change, differential equation, matrix,
    eigenvalue, probability distribution, standard deviation, confidence
    interval, Bayes' rule, Markov chain
  hardware: sensor, actuator, bus, register, sampling, aliasing,
    quantisation, calibration
  physics and control: torque, inertia, fatigue, stress, bearing,
    stiffness, heat flow, feedback, gain, setpoint, stability
  modelling: solver, step size, stiff equations, state-space form, finite
    elements, surrogate model, state estimation, real-time factor

SAY WHICH MEANING IS INTENDED, once per chapter:
  state (the condition of the machine, not a program's variables)
  model (of behaviour; not a data model, a UML model or a class)
  function, parameter (of a program, or of an equation)
  event (a message, a change of mode, or an item in a simulator's queue)
  controller (hardware or a control law, not the C in MVC)
  interface, port, bus (software, or electrical)
  validation (of input, of requirements, or of a model against reality)
  service (software, not maintenance) | instance (of a class, or a machine)
  residual (say its sign) | drift (sensor, wear, or configuration)

# CHAPTERS: a starting point this reader has
1 Value: a feature nobody uses, although it passes every test.
2 Plant rig: one program that hides hardware behind an API.
3 Model, shadow, twin: a cached copy, and who may write to the original.
4 Architecture: separation of concerns. Strongest chapter: let
  this reader skip ahead over coupling and layering, and spend the words
  on state and lifecycle.
5 Data: validating input at a boundary, then a versioned data format.
6 Models: a function that returns the next state from the present one.
7 Simulators: a loop that calls that function, and tests it can pass.
For the order of new terms, follow the chapter. Report a term only if it
is used before it is explained.

# WRONG BELIEFS TO CONFRONT
  if the tests pass, the model is right
  verification and validation mean the same
  a digital twin is a dashboard, or a class with the machine's fields
  a sensor reading is the true value
  faster polling or a smaller step always gives a better answer
  a failed command can simply be retried
  software that restarts cleanly leaves the machine safe

# TASK
Read the chapter as this reader. Skip "Before You Start" and the
appendix: a term explained only there counts as unexplained. A term
explained in the body of an earlier chapter needs only a reminder.
Exercises and their solutions count.
Do not edit yet. Make two lists, worst first:
1. Wording, at most 20 items: the quote, the card line it breaks, and the
   smallest fix.
2. Corrections, no limit: recompute every worked number; compare lists,
   counts and cross-references; check that physical magnitudes and
   statements about software are plausible. Give the right value and say
   what it assumes.
The book's main reader is still a software engineer. Prefer adding a
clause or a second example to removing one.
Propose changes only. Alter no claim, number, citation or definition in
the chapter yourself.
```
