# 🪪 Reader card: a graduate in electronics and communication engineering

Status: **sample.**

Give this card to a language model together with one chapter.

```markdown
# READER (whole book)
An electronics and communication engineering graduate. Programs in
Python and for microcontrollers. Knows little of machines.
Wants: to connect a real system to a digital twin, and to judge whether
  its data and its model can be trusted.
Loses patience when: signals, sampling or feedback are taught slowly,
  while a mechanical or software term passes without explanation.

USE FREELY: calculus, matrices, eigenvalues, ordinary differential
  equations; Euler and Runge-Kutta steps; probability, Bayes' theorem,
  Gaussian, random processes, noise; Fourier and Laplace transforms;
  circuits, RC time constants, resonance; transfer functions, PID,
  Bode plots, stability, state-space models; finite state machines;
  Python functions, lists and dictionaries; timers, interrupts, serial
  ports, sensor interfacing, Raspberry Pi; TCP and UDP
REMIND IN ONE CLAUSE: sampling theorem, quantisation noise, central
  limit theorem, partial differential equations, I2C, the OSI layers,
  the web, cloud storage, the internet of things, NumPy arrays, queues
  ordered by priority
EXPLAIN AT FIRST USE:
  machines: fatigue, stress, stiffness, bearing wear, gearbox, pump
    curve, heat transfer, finite elements, computational fluid dynamics
  software: REST API, JSON, database, schema, publish/subscribe,
    container, version control, DevOps, transaction, Python classes
  models: stiff equations, Markov chain, Petri net, surrogate model,
    confidence interval, state estimation, real-time factor

SAY WHICH MEANING IS INTENDED, once per chapter:
  mesh, node (finite elements, not circuit analysis)
  mode (operating or vibration, not a waveguide mode)
  load (force, power demand or data traffic, not only an impedance)
  register (a MODBUS address, not a processor register)
  port (network or multiplexer, not a two-port network)
  drift (of a sensor, or a mean wear rate, not of charge carriers)
  model (not only a device model) | simulator (not only for circuits)
  plant (the potted plant, or the controlled process)
  controller (the Raspberry Pi, or the control law)
  stiff (widely separated time scales) | residual (say its sign)

# CHAPTERS
"New" lists the terms to teach, in this order.
"Shorten" means add a cue that lets this reader skip ahead. Remove nothing.
1 Value. New: value metric > decision latency > six patterns > residual.
  Start from: a remote sensor node whose readings nobody acts on.
  Explain: fatigue life, condition monitoring, payback on a machine.
2 Plant rig. New: MODBUS > time-series database > HTTP request > JSON >
  REST API > physical adapter.
  Start from: a microcontroller reading a sensor over a bus.
  Shorten: sensor against actuator, I2C addressing, differential pair,
  open against closed loop, gain.
3 Model, shadow, twin. New: model > simulation > simulator > digital
  model > digital shadow > digital twin > command path > staleness.
  Start from: a circuit simulation beside the built circuit, then a
  feedback loop with a delay in it.
  Shorten: what a feedback loop is.
  Explain or drop: idempotency, blast radius, data race, feature flag.
4 Architecture. New: seven blocks > service families > adapter >
  shadowing pipeline > configuration.
  Start from: layers, as in a network protocol stack.
  Explain: pump efficiency and operating point, endpoint, process,
  image, repository.
5 Data. New: tuple > binding > event and ingest time > broker >
  schema > encodings > windows > stores > data quality.
  Start from: a sampled signal and its converter. This is the reader's
  strongest chapter.
  Shorten: aliasing, quantisation, converter arithmetic, 4-20 mA.
  Explain before use: binding, index, object store, bearing vibration.
6 Models. New: step function > acausal equations > event queue > Petri
  net > finite element mesh > reduced basis > surrogate > Markov chain >
  remaining useful life.
  Start from: the battery equivalent circuit, then carry it to the rotor
  and the gearbox oil by the four-domain table.
  Shorten: state-space form, state machines, Bayes' rule, Gaussian.
  Explain: torque balance, gearbox, fatigue, stress at a weld.
7 Simulators. New: engine > stiffness > event scheduling >
  zero-crossing > ensemble > confidence interval > real-time factor >
  provenance.
  Start from: transient analysis in a circuit simulator, and the
  Schmitt trigger for chattering and hysteresis.
  Shorten: Euler's step, natural frequency as an eigenvalue problem.

# WRONG BELIEFS TO CONFRONT
  a live link to the device makes it a twin
  sampling faster always gives a better twin
  more bits in the converter mean a more accurate sensor
  if the simulation is right, the hardware will behave the same way
  closing the loop always makes a system more stable
  a machine needs no more than a transfer function to describe it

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
