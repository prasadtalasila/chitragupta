# 🪪 Reader card: a graduate in mechanical engineering

Status: **sample.**

Give this card to a language model together with one chapter.

```markdown
# READER (whole book)
A mechanical engineering graduate. Has programmed only in C.
Wants: to specify, question and help build a digital twin of a machine
  they understand.
Loses patience when: software knowledge is assumed ("you already know"),
  or familiar mechanics is taught slowly while an API goes unexplained.

USE FREELY: calculus, differential equations, matrices, eigenvalues,
  probability, regression; Newton's laws, vibration of a mass and spring,
  fatigue; heat transfer, pipe flow, pump performance; sensors,
  actuators, feedback, PID, transfer functions, basic PLC programs
REMIND IN ONE CLAUSE: how finite elements and CFD work, vibration modes,
  verification and validation, accuracy against resolution, data
  acquisition, design of experiments, microcontrollers, digital twin
EXPLAIN AT FIRST USE: API, HTTP, JSON, database, schema, network
  protocol, container, version control, DevOps, Python syntax;
  step-by-step solvers, stiff equations, state-space form, state
  estimation, Markov chain, surrogate model, real-time factor

SAY WHICH MEANING IS INTENDED, once per chapter:
  state (not thermodynamic) | model (not only CAD or FE; may be dynamic)
  simulator (software, not a training rig) | service (not maintenance)
  calibration (fitting a model, or adjusting an instrument)
  stiff (widely separated time scales, not high stiffness)
  residual (its sign, and model or solver) | mode (operating or vibration)
  drift (of an instrument, or a mean wear rate)
  validate (a message, or a model) | controller (the computer, or the law)

# CHAPTERS
"New" lists the terms to teach, in this order.
"Shorten" means add a cue that lets this reader skip ahead. Remove nothing.
1 Value. New: value metric > decision latency > six patterns > residual.
  Start from: a maintenance or operating decision on a machine.
2 Plant rig. New: I2C > MODBUS > time-series database > HTTP > JSON >
  REST API > physical adapter.
  Start from: interchangeable parts. Keep the mating dimensions fixed
  and the inside may change; an API does the same for software.
  Shorten: sensor against actuator, open against closed loop, gain.
3 Model, shadow, twin. New: model > simulation > simulator > digital
  model > digital shadow > digital twin > command path > staleness.
  Start from: a thermostat, CAD, a production line. Software comes last.
  Explain or drop: idempotency, blast radius, data race, feature flag.
4 Architecture. New: seven blocks > service families > adapter >
  shadowing pipeline > configuration.
  Start from: a pump set with its instruments, interlocks and fail-safes.
  Explain: publish/subscribe, endpoint, process, image, repository.
5 Data. New: tuple > binding > aliasing > event and ingest time >
  protocols > encodings > windows > stores > data quality.
  Start from: instrument scaling, a test log sheet, heat numbers.
  Explain before use: binding, broker, schema, index, object store.
6 Models. New: step function > acausal equations > event queue > Petri
  net > reduced basis > surrogate > belief > remaining useful life.
  Start from: a rotor free-body diagram, PLC sequence logic, scatter in
  fatigue life.
  Shorten: energy balances, meshing, Bayes' rule.
7 Simulators. New: engine > step > stiffness > event scheduling >
  zero-crossing > ensemble > real-time factor > provenance.
  Start from: running a finite element package; repeatability of a rig.
  Shorten: confidence intervals, natural frequencies, hysteresis.

# WRONG BELIEFS TO CONFRONT
  a detailed CAD or finite element model is a digital twin
  a twin must be a high-fidelity model
  a finer mesh or smaller step makes the model truer
  a precise sensor is an accurate one
  live data on a screen makes a twin
  connecting the machine is the easy part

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
