# 🪪 Reader card: what all three graduates share

Status: **sample.**

Give this card to a language model together with one chapter.
*Use freely* holds only what every one of these graduates works with.
*Explain* holds what is new to any of them.

```markdown
# READER (whole book)
An engineering or software graduate: mechanical, electronics or software
engineering. The three share little beyond small programs and school
mathematics, so this is the most demanding card.
Wants: to work on a digital twin in a team with the other two.
Loses patience when: any one field is taken for granted, or an equation, a
  machine or a protocol appears without saying what it is for.

USE FREELY (all three work with these): programs with functions, loops,
  recursion, lists or arrays, and text; school algebra; the idea of a
  function of a variable
REMIND IN ONE CLAUSE (all three have met these): sorting and searching,
  the cost of an algorithm
EXPLAIN AT FIRST USE (new to at least one of them):
  software: API, REST, HTTP, JSON, database, schema, index, transaction,
    broker, publish/subscribe, container, process, thread, data race,
    idempotency, unit test, version control, coupling, contract, DevOps,
    and what a listing in Python or YAML does
  signals and hardware: sensor, actuator, bus, register, network
    protocol, sampling, aliasing, quantisation, resolution against
    accuracy, calibration
  control: feedback, gain, setpoint, stability, PID, transfer function
  machines: torque, inertia, vibration, fatigue, stress, stiffness,
    bearing, gearbox, pump curve, heat flow, finite elements,
    computational fluid dynamics
  mathematics: rate of change, differential equation, matrix, eigenvalue,
    probability distribution, standard deviation, confidence interval,
    Bayes' rule, random process, Markov chain
  models: solver, step size, stiff equations, state-space form, state
    machine, Petri net, surrogate model, state estimation, real-time
    factor, digital twin

SAY WHICH MEANING IS INTENDED, once per chapter:
  state (the condition of the machine; not thermodynamic, not a program's
    variables)
  model (of behaviour; not only CAD, a class or a device model)
  simulator (software, not a training rig, and not only for circuits)
  controller (the computer, or the control law; not the C in MVC)
  function, parameter (of a program, or of an equation)
  event (a message, a change of mode, or an item in a simulator's queue)
  interface, port, bus (software, or electrical)
  register (a MODBUS address, or part of a processor)
  load (force, electrical power, or data traffic)
  mode (operating, or vibration) | mesh, node (finite elements, circuits)
  residual (say its sign; model or solver)
  drift (of a sensor, a wear rate, or of a configuration)
  calibration (adjusting an instrument, or fitting a model)
  validation (of input, or of a model against reality)
  plant (living, factory, or controlled process)
  service (software, not maintenance)
  stiff (widely separated time scales, not high stiffness)

# START FROM (examples all three know from daily life)
1 Value: a warning light that nobody acts on.
2 Plant rig: watering a pot when the soil feels dry.
3 Model, shadow, twin: a paper map, a map that shows where the car is,
  and a car that steers by the map.
4 Architecture: a shop with a delivery door, a store room and a counter.
5 Data: a parcel that carries its sender, its contents and two dates.
6 Models: a cup of coffee cooling, one minute at a time.
7 Simulators: repeating that minute in a loop.
For the order of new terms, follow the chapter. Report a term only if it
is used before it is explained. If more than 20 wordings are needed, put
the terms that are new to all three first.

# WRONG BELIEFS TO CONFRONT
  a live link, a dashboard or a detailed 3D model is a digital twin
  if the tests pass or the simulation is right, the machine will behave
  a finer mesh, a smaller step or faster polling makes the answer truer
  a sensor with more digits is more accurate
  a failed command can simply be retried
  closing the loop always makes a system more stable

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
