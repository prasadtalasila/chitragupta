# ECE + CS

## Reader
A graduate in electronics or in software engineering. Has written small programs. Neither is sure of the other's ground: one knows signals and circuits, the other knows software design.
Wants: to help connect a real system to a digital twin, and to judge whether its data and its software can be trusted.
Loses patience when: job experience is assumed ("you already know"), or a term from the other field, or from machines, passes unexplained.

## Use freely
- programs with functions, loops, recursion, lists and dictionaries
- reading and writing files
- Boolean logic
- school algebra

## Remind in one clause
- layers that hide the one below
- fetching data from the web
- sorting and searching
- trees and graphs
- the cost of an algorithm

## Explain at first use
### software
- API
- REST
- HTTP methods and status codes
- JSON
- database
- schema
- index
- transaction
- broker
- publish/subscribe
- container
- process
- thread
- data race
- idempotency
- unit test
- version control
- coupling
- contract
- DevOps
### signals and hardware
- sensor
- actuator
- bus
- register
- sampling
- aliasing
- quantisation
- resolution against accuracy
- calibration
### control
- feedback
- gain
- setpoint
- stability
- PID
- transfer function
### machines
- torque
- inertia
- fatigue
- stress
- stiffness
- bearing
- gearbox
- pump curve
- heat flow
- finite elements
- computational fluid dynamics
### mathematics
- rate of change
- differential equation
- matrix
- eigenvalue
- probability distribution
- standard deviation
- confidence interval
- Bayes' rule
- Markov chain
### models
- solver
- step size
- stiff equations
- state-space form
- state machine
- Petri net
- surrogate model
- state estimation
- real-time factor
- digital twin

## Say which meaning is intended
- state: the condition of the machine; not a program's variables
- model: of behaviour; not a data model, a class or a device model
- controller: the computer, or the control law; not the C in MVC
- function, parameter: of a program, or of an equation
- event: a message, a change of mode, or an item in a simulator's queue
- interface, port, bus: software, or electrical
- register: a MODBUS address, or part of a processor
- load: force, electrical power, or data traffic
- mode: operating, or vibration
- mesh, node: finite elements, circuits
- residual: say its sign; model or solver
- drift: of a sensor, a wear rate, or of a configuration
- validation: of input, or of a model against reality
- service: software, not maintenance
- stiff: separated time scales

## Start from
- Value: a program that records readings nobody looks at.
- Plant rig: a small program that reads a value and switches an output.
- Model, shadow, twin: a saved copy, and who may change the original.
- Architecture: layers, each of which talks only to its neighbour.
- Data: a line of text that one program writes and another reads.
- Models: a function that returns the next value from the present one.
- Simulators: a loop that calls that function.

## Wrong beliefs
- a live link or a dashboard makes a digital twin
- if the tests pass or the simulation is right, the machine will behave
- a sensor with more digits is more accurate
- faster polling or a smaller step always gives a better answer
- a failed command can simply be retried
- closing the loop always makes a system more stable
