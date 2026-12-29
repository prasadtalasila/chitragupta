# 🪪 Reader card: what electronics and software graduates share

Status: **sample.**

Give this card to a language model together with one chapter.
*Use freely* holds only what every one of these graduates works with.
*Explain* holds what is new to any of them.

```markdown
# READER (whole book)
A graduate in electronics or in software engineering. Has written small
programs. Neither is sure of the other's ground: one knows signals and
circuits, the other knows software design.
Wants: to help connect a real system to a digital twin, and to judge
  whether its data and its software can be trusted.
Loses patience when: job experience is assumed ("you already know"), or a
  term from the other field, or from machines, passes unexplained.

USE FREELY (both work with these): programs with functions, loops,
  recursion, lists and dictionaries; reading and writing files; Boolean
  logic; school algebra
REMIND IN ONE CLAUSE (both have met these): layers that hide the one
  below, fetching data from the web, sorting and searching, trees and
  graphs, the cost of an algorithm
EXPLAIN AT FIRST USE (new to one of them or to both):
  software: API, REST, HTTP methods and status codes, JSON, database,
    schema, index, transaction, broker, publish/subscribe, container,
    process, thread, data race, idempotency, unit test, version control,
    coupling, contract, DevOps
  signals and hardware: sensor, actuator, bus, register, sampling,
    aliasing, quantisation, resolution against accuracy, calibration
  control: feedback, gain, setpoint, stability, PID, transfer function
  machines: torque, inertia, fatigue, stress, stiffness, bearing,
    gearbox, pump curve, heat flow, finite elements, computational fluid
    dynamics
  mathematics: rate of change, differential equation, matrix, eigenvalue,
    probability distribution, standard deviation, confidence interval,
    Bayes' rule, Markov chain
  models: solver, step size, stiff equations, state-space form, state
    machine, Petri net, surrogate model, state estimation, real-time
    factor, digital twin

SAY WHICH MEANING IS INTENDED, once per chapter:
  state (the condition of the machine; not a program's variables)
  model (of behaviour; not a data model, a class or a device model)
  controller (the computer, or the control law; not the C in MVC)
  function, parameter (of a program, or of an equation)
  event (a message, a change of mode, or an item in a simulator's queue)
  interface, port, bus (software, or electrical)
  register (a MODBUS address, or part of a processor)
  load (force, electrical power, or data traffic)
  mode (operating, or vibration) | mesh, node (finite elements, circuits)
  residual (say its sign; model or solver)
  drift (of a sensor, a wear rate, or of a configuration)
  validation (of input, or of a model against reality)
  service (software, not maintenance) | stiff (separated time scales)

# START FROM (examples both know)
1 Value: a program that records readings nobody looks at.
2 Plant rig: a small program that reads a value and switches an output.
3 Model, shadow, twin: a saved copy, and who may change the original.
4 Architecture: layers, each of which talks only to its neighbour.
5 Data: a line of text that one program writes and another reads.
6 Models: a function that returns the next value from the present one.
7 Simulators: a loop that calls that function.
For the order of new terms, follow the chapter. Report a term only if it
is used before it is explained.

# WRONG BELIEFS TO CONFRONT
  a live link or a dashboard makes a digital twin
  if the tests pass or the simulation is right, the machine will behave
  a sensor with more digits is more accurate
  faster polling or a smaller step always gives a better answer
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
