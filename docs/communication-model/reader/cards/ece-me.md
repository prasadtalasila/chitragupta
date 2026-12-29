# 🪪 Reader card: what electronics and mechanical graduates share

Status: **sample.**

Give this card to a language model together with one chapter.
*Use freely* holds only what every one of these graduates works with.
*Explain* holds what is new to any of them.

```markdown
# READER (whole book)
An engineering graduate, mechanical or electronics. Has written small
programs, in C or in Python, but not large software.
Wants: to help specify, build and question a digital twin of a real
  system.
Loses patience when: software knowledge is assumed ("you already know"),
  or a term from the other branch of engineering passes unexplained.

USE FREELY (both work with these): calculus, ordinary differential
  equations, matrices, eigenvalues; probability, Bayes' theorem, the
  normal distribution; free-body diagrams, moment of inertia; feedback,
  PID, transfer functions, Bode plots; sensors and actuators; reading an
  engineering drawing; small programs with loops, functions and arrays
REMIND IN ONE CLAUSE (both have met these): resonance and damping, time
  constant, voltage, current and resistance, partial differential
  equations, analogue-to-digital conversion, resolution against
  accuracy, microcontroller, computer networks in outline
EXPLAIN AT FIRST USE (new to one of them or to both):
  software: API, REST, HTTP, JSON, database, schema, index, broker,
    publish/subscribe, container, version control, DevOps, and what a
    listing in Python or YAML does
  machines: fatigue, stress, stiffness, bearing, gearbox, pump curve,
    heat transfer, finite elements, computational fluid dynamics
  signals: sampling theorem, aliasing, quantisation, bus, register
  models: stiff equations, Euler's step, state-space form, state machine,
    random process, Markov chain, Petri net, surrogate model, confidence
    interval, state estimation, real-time factor, digital twin

SAY WHICH MEANING IS INTENDED, once per chapter:
  state (the values that fix what happens next, not thermodynamic)
  model (may be equations, code, CAD or a device model)
  controller (the computer, or the control law)
  residual (measured minus predicted or the reverse; model or solver)
  load (force, electrical power, or data traffic)
  mode (operating, or vibration) | mesh, node (finite elements, circuits)
  drift (of a sensor, of a machine, or a mean wear rate)
  calibration (adjusting an instrument, or fitting a model)
  stiff (widely separated time scales, not high stiffness)
  service (software, not maintenance) | register (MODBUS or processor)
  validate (a message, or a model) | plant (living, factory, or process)

# START FROM (examples both know)
1 Value: a machine with sensors whose readings nobody acts on.
2 Plant rig: a controller that reads a sensor and switches a pump.
3 Model, shadow, twin: a room thermostat.
4 Architecture: a motor drive with its sensor, controller and trip.
5 Data: one reading on its way from a sensor to a stored table.
6 Models: a warm body cooling, beside a capacitor discharging.
7 Simulators: stepping that same cooling equation by hand.
For the order of new terms, follow the chapter. Report a term only if it
is used before it is explained.

# WRONG BELIEFS TO CONFRONT
  a live link or a screen of readings makes a digital twin
  a detailed three-dimensional model is a digital twin
  a smaller step or a finer mesh makes the model truer
  a sensor with more digits is more accurate
  closing the loop always makes a system more stable
  if the simulation is right, the hardware will be right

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
When one graduate knows a term and another does not, explain it by
comparison with something all of them know.
The book's main reader is still a software engineer. Prefer adding a
clause or a second example to removing one.
Propose changes only. Alter no claim, number, citation or definition in
the chapter yourself.
```
